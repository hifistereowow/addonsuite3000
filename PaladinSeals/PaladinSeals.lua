-- PaladinSeals (core): what the paladin has on, followed through values the game hides in combat.
--
-- The HUD (PaladinSealsUI.lua) shows three things the paladin has on and two helpers:
--   * the active Seal and the time it has left (both specializations),
--   * Holy Shield with its charges (Protection) or Vengeance with its stacks (Retribution),
--   * Hammer of Wrath when the target is in execute range, and reminders for buffs that are missing (out of combat).
-- This file knows nothing about drawing: it follows the buffs and hands the HUD one small state table for each.
--
-- About the buffs: in this game the fields of an aura (its name, time, stacks) are hidden ("secret") values for addons in combat.
-- A hidden value can be shown but not read: no comparing, no arithmetic. So every value read from an aura goes through Readable /
-- Num / Str first, and the time of a buff comes from the first of these that works:
--   "aura"    the aura's own numbers, read as plain numbers (out of combat, or whenever the game lets them be read),
--   "native"  the buff is ours but its numbers are hidden: the game's own duration object (C_UnitAuras.GetAuraDuration) draws the clock
--             and the seconds directly, and the addon never sees a number,
--   "cast"    nothing can be read at all: the time of the cast plus the duration last read from a real aura of that buff (or 30 s).
-- A buff that is bound by its aura instance id also tells us when it ends (UNIT_AURA says which instance was removed). In combat the
-- id is found by asking for the buff by spell id or name (the game may still answer for the player's own buffs) or, failing that, by
-- the one hidden buff of ours that appeared at the moment of the cast.

local _, class = UnitClass("player")
if class ~= "PALADIN" then return end                         -- paladins only: not listed in Addon Suite 3000 for other classes

PaladinSeals = PaladinSeals or {}
local P = PaladinSeals

local abs = math.abs
local GetTime = GetTime

---------------------------------------------------------------- helpers
-- a hidden value must not even be compared with nil: ask first
local function IsSecret(v) return issecretvalue ~= nil and issecretvalue(v) and true or false end
local function Readable(v) return not IsSecret(v) and v ~= nil end
local function Num(v) if Readable(v) and type(v) == "number" then return v end end
local function Str(v) if Readable(v) and type(v) == "string" then return v end end
local function Tbl(v) if Readable(v) and type(v) == "table" then return v end end
local function Bool(v) if Readable(v) and type(v) == "boolean" then return v end end
local function Call(f, ...)
  if type(f) ~= "function" then return end
  local ok, a, b = pcall(f, ...)
  if ok then return a, b end
end
P.IsSecret, P.Readable, P.Num, P.Str, P.Tbl, P.Bool, P.Call = IsSecret, Readable, Num, Str, Tbl, Bool, Call

local function InCombat()
  return (InCombatLockdown and InCombatLockdown()) or (UnitAffectingCombat and UnitAffectingCombat("player")) or false
end
P.InCombat = InCombat

-- are the fields of auras hidden right now?
local function Restricted()
  if C_Secrets and C_Secrets.ShouldAurasBeSecret then
    local ok, r = pcall(C_Secrets.ShouldAurasBeSecret)
    if ok and Readable(r) then return r == true end
  end
  return false
end
P.Restricted = Restricted

-- the settings (PaladinSealsDB holds nothing but these: no names, no accounts)
local DEFAULTS = {
  enabled = true, spec = "auto", scale = 1, side = "right", combatOnly = false, hideIdle = false,
  seal = true, noSeal = true, shield = true, vengeance = true, hammer = true, lowWarn = 5,
  reminders = true, blessing = "auto", aura = "auto", fury = true,
  swing = true, swingText = true, swingW = 170, swingH = 14,
}
P.DEFAULTS = DEFAULTS
function P.Opt(k)
  local v = PaladinSealsDB and PaladinSealsDB[k]
  if v == nil then return DEFAULTS[k] end
  return v
end
function P.InitDB()
  if type(PaladinSealsDB) ~= "table" then PaladinSealsDB = {} end
  local db = PaladinSealsDB
  if type(db.buffDur) ~= "table" then db.buffDur = {} end
  for k, v in pairs(db.buffDur) do                              -- only numbers that make sense are kept
    if type(v) ~= "number" or v <= 0 or v > 7200 then db.buffDur[k] = nil end
  end
  P.db = db
  return db
end
function P.Say(m) print("|cfff58cbaPaladinSeals|r: " .. tostring(m)) end

---------------------------------------------------------------- the game's spell data
local function SpellName(id) return Str(Call(C_Spell and C_Spell.GetSpellName, id)) or Str(Call(_G.GetSpellInfo, id)) end
local function SpellIcon(id)
  local t = Call(C_Spell and C_Spell.GetSpellTexture, id) or Call(_G.GetSpellTexture, id)
  if Readable(t) and (type(t) == "string" or type(t) == "number") then return t end
end
local function KnownId(id)
  if IsPlayerSpell and Bool(Call(IsPlayerSpell, id)) then return true end
  if C_SpellBook and C_SpellBook.IsSpellKnown and Bool(Call(C_SpellBook.IsSpellKnown, id)) then return true end
  if IsSpellKnown and Bool(Call(IsSpellKnown, id)) then return true end
  return false
end
-- is one of these spells known? (the ids are the ranks; the game may list another id for the rank you know, so the name is asked too)
local function KnownAny(ids, name)
  for _, id in ipairs(ids) do if KnownId(id) then return true end end
  if name and C_Spell and C_Spell.GetSpellInfo then
    local info = Tbl(Call(C_Spell.GetSpellInfo, name))
    local id = info and Num(info.spellID)
    if id and KnownId(id) then return true end
  end
  return false
end
-- the highest id of the list that is known (for the icon and the cast), or nil
local function BestKnown(ids)
  local best
  for _, id in ipairs(ids) do if KnownId(id) and (not best or id > best) then best = id end end
  return best
end
P.SpellName, P.SpellIcon, P.KnownId, P.KnownAny, P.BestKnown = SpellName, SpellIcon, KnownId, KnownAny, BestKnown

---------------------------------------------------------------- the buffs
-- ids: the ranks of the spell (a buff is found by its NAME first, taken from this client, so any rank or language works; the ids are
-- the fallback and the way a cast is recognised). color: the HUD's ring.
P.SEALS = {
  { key = "righteousness", en = "Seal of Righteousness", color = { 1.00, 0.80, 0.28 }, fallback = "Interface\\Icons\\Ability_ThunderBolt",
    ids = { 20154, 21084, 20287, 20288, 20289, 20290, 20291, 20292, 20293, 27155 } },
  { key = "command", en = "Seal of Command", color = { 1.00, 0.56, 0.16 }, fallback = "Interface\\Icons\\Ability_Warrior_InnerRage",
    ids = { 20375, 20915, 20918, 20919, 20920, 27170 } },
  { key = "crusader", en = "Seal of the Crusader", color = { 1.00, 0.72, 0.45 }, fallback = "Interface\\Icons\\Spell_Holy_HolySmite",
    ids = { 21082, 20162, 20305, 20306, 20307, 20308, 27158 } },
  { key = "light", en = "Seal of Light", color = { 1.00, 0.94, 0.62 }, fallback = "Interface\\Icons\\Spell_Holy_HealingAura",
    ids = { 20165, 20347, 20348, 20349, 27160 } },
  { key = "wisdom", en = "Seal of Wisdom", color = { 0.30, 0.66, 1.00 }, fallback = "Interface\\Icons\\Spell_Holy_RighteousnessAura",
    ids = { 20166, 20356, 20357, 27166 } },
  { key = "justice", en = "Seal of Justice", color = { 0.80, 0.86, 0.97 }, fallback = "Interface\\Icons\\Spell_Holy_SealOfWrath",
    ids = { 20164, 31895 } },
  { key = "fury", en = "Seal of Fury", color = { 1.00, 0.34, 0.16 }, fallback = "Interface\\Icons\\Spell_Holy_SealOfWrath",
    ids = { 1311649, 1311656 } },
  { key = "martyrdom", en = "Seal of Martyrdom", color = { 0.72, 0.46, 1.00 }, fallback = "Interface\\Icons\\Spell_Holy_SealOfSacrifice",
    ids = { 407798 } },
}
P.SHIELD = { { key = "holyshield", en = "Holy Shield", color = { 1.00, 0.86, 0.40 }, fallback = "Interface\\Icons\\Spell_Holy_BlessingOfProtection",
               ids = { 20925, 20927, 20928, 27179 } } }
P.VENGEANCE = { { key = "vengeance", en = "Vengeance", color = { 1.00, 0.38, 0.20 }, fallback = "Interface\\Icons\\Spell_Holy_Retribution",
                  ids = { 20050 } } }
-- the talent's own spell (its ranks): a passive spell that says the talent is learned
P.VENGEANCE_TALENT = { 20049, 20056, 20057, 20058, 20059 }
P.HAMMER = { ids = { 24275, 24274, 24239 }, en = "Hammer of Wrath", fallback = "Interface\\Icons\\Spell_Holy_SealOfMight", execute = 20 }

local DEFAULT_COLOR = { 1.00, 0.80, 0.28 }

---------------------------------------------------------------- what the player knows and which specialization is meant
function P.SealKnown()
  for _, c in ipairs(P.SEALS) do if KnownAny(c.ids, c.en) then return true end end
  return false
end
function P.ShieldKnown() return KnownAny(P.SHIELD[1].ids, P.SHIELD[1].en) end
function P.VengeanceKnown()
  if P.vengeanceSeen then return true end                      -- (the buff has been on this session: the talent is there)
  return KnownAny(P.VENGEANCE_TALENT) or KnownAny(P.VENGEANCE[1].ids)
end
function P.HammerKnown() return KnownAny(P.HAMMER.ids, P.HAMMER.en) end
function P.HammerIcon() return SpellIcon(BestKnown(P.HAMMER.ids) or P.HAMMER.ids[#P.HAMMER.ids]) or P.HAMMER.fallback end

-- "prot" or "ret": the setting, or by what the player has learned (Holy Shield is a Protection talent)
function P.Spec()
  local v = P.Opt("spec")
  if v == "prot" or v == "ret" then return v end
  return P.ShieldKnown() and "prot" or "ret"
end

---------------------------------------------------------------- reading auras
local function IndexAura(i)
  if C_UnitAuras and C_UnitAuras.GetAuraDataByIndex then return pcall(C_UnitAuras.GetAuraDataByIndex, "player", i, "HELPFUL") end
  local f = _G.UnitBuff or _G.UnitAura
  if not f then return false end
  local ok, name, icon, count, _, duration, expirationTime, _, _, _, spellId = pcall(f, "player", i, "HELPFUL")
  if not ok then return false end
  if name == nil then return true, nil end
  return true, { name = name, icon = icon, applications = count, duration = duration, expirationTime = expirationTime, spellId = spellId }
end

-- the player's buffs as a list, or nil when it could not be read. Out of combat they are walked by index (nothing is hidden). In combat
-- the whole list is asked for at once (some of it may be readable).
local function AuraList()
  if Restricted() then
    local f = C_UnitAuras and C_UnitAuras.GetUnitAuras
    if not f then return end
    local ok, all = pcall(f, "player", "HELPFUL")
    if not ok or not Tbl(all) then return end
    return all
  end
  local list = {}
  for i = 1, 80 do
    local ok, a = IndexAura(i)
    if not ok then return end
    if a == nil then break end
    if not Tbl(a) then return end
    list[#list + 1] = a
  end
  return list
end

-- is one of these buff names on the player? true / false, or nil when that can not be told (the game hides the names)
function P.HasBuff(names)
  local list = AuraList()
  if not list then return nil end
  local hidden
  for _, a in ipairs(list) do
    if Tbl(a) then
      local n = Str(a.name)
      if n then
        if names[n] then return true end
      else
        hidden = true
      end
    else
      hidden = true
    end
  end
  if hidden then return nil end
  return false
end

-- the game's own timer for an aura (never read, only drawn), or nil
local function DurationObject(iid)
  local f = C_UnitAuras and C_UnitAuras.GetAuraDuration
  if not (f and iid) then return end
  local ok, o = pcall(f, "player", iid)
  if ok and not IsSecret(o) and (type(o) == "table" or type(o) == "userdata") then return o end
end

-- plain numbers out of a duration object, when the game lets them be read and they make sense
local function ObjectTiming(o)
  local ok, e, d = pcall(function() return o:GetEndTime(), o:GetTotalDuration() end)
  e, d = ok and Num(e), ok and Num(d)
  if e and d and d > 0 and d <= 7200 then
    local left = e - GetTime()
    if left > 0 and left <= d + 1 then return e, d end
  end
end

local function CanDrawObject(o)
  local ok, f = pcall(function() return o.GetRemainingDuration end)
  return ok and type(f) == "function"
end

-- the stacks of an aura as the game's own text (a hidden string that only goes into a font string), or nil
local function StackText(iid)
  local f = C_UnitAuras and C_UnitAuras.GetAuraApplicationDisplayCount
  if not (f and iid) then return end
  local ok, t = pcall(f, "player", iid, 1, 99)
  if ok and (type(t) == "string" or IsSecret(t)) then return t end
end

local function IsOwnBuff(iid)
  local f = C_UnitAuras and C_UnitAuras.IsAuraFilteredOutByInstanceID
  if not f then return false end
  local ok, out = pcall(f, "player", iid, "HELPFUL|PLAYER")
  return ok and Readable(out) and out == false
end

---------------------------------------------------------------- the game's own maths (curves) for values that stay hidden
-- A curve is handed to the game, which evaluates it at a hidden value (a health share, the seconds left) and answers with a hidden
-- number. That number is only ever put into a widget (an alpha): never compared, never added.
local engine = { curves = {}, n = 0 }
P.engine = engine

function P.EngineOK()
  return C_CurveUtil ~= nil and C_CurveUtil.CreateCurve ~= nil and Enum ~= nil and Enum.LuaCurveType ~= nil
end

-- pts = { x1, y1, x2, y2, ... }: a step curve (the answer jumps at each x)
function P.MakeCurve(key, pts)
  local c = engine.curves[key]
  if c then return c end
  if not P.EngineOK() then return nil end
  local ok, made = pcall(function()
    local cv = C_CurveUtil.CreateCurve()
    if Enum.LuaCurveType.Step == nil then error("no step curves here") end
    cv:SetType(Enum.LuaCurveType.Step)
    for i = 1, #pts, 2 do cv:AddPoint(pts[i], pts[i + 1]) end
    return cv
  end)
  if not ok then return nil end
  if engine.n >= 60 then engine.curves, engine.n = {}, 0 end
  engine.curves[key] = made; engine.n = engine.n + 1
  return made
end

-- the answer (plain or hidden) becomes the alpha of the frame. A plain marker alpha is set first: if it is still there afterwards, the
-- game ignored the hidden answer; that is remembered (engine.gateBroken) and the HUD then does without it.
local MARK = 0.4375
function P.SetAlphaFrom(frame, v)
  if engine.gateBroken and IsSecret(v) then return false end
  if not (IsSecret(v) or type(v) == "number") then return false end
  if IsSecret(v) then pcall(frame.SetAlpha, frame, MARK) end
  if not pcall(frame.SetAlpha, frame, v) then engine.gateBroken = true; return false end
  if IsSecret(v) then
    local readable, a = pcall(frame.GetAlpha, frame)
    if readable and not IsSecret(a) and a == MARK then engine.gateBroken = true; return false end
  end
  return true
end

-- the health of the unit in percent (0 to 100) as a plain number, or nil when the game hides it
function P.HealthPercent(unit)
  local ok, hp, max = pcall(function() return UnitHealth(unit), UnitHealthMax(unit) end)
  if ok and not IsSecret(hp) and not IsSecret(max) and type(hp) == "number" and type(max) == "number" and max > 0 then
    return hp / max * 100
  end
  if UnitHealthPercent and CurveConstants and CurveConstants.ScaleTo100 then
    local ok2, p = pcall(UnitHealthPercent, unit, false, CurveConstants.ScaleTo100)
    if ok2 and not IsSecret(p) and type(p) == "number" then return p end
  end
  return nil
end

-- the game's answer for "is this unit's health below `percent`": 1 or 0 (hidden), or nil when the game can not do that
function P.HealthBelow(unit, percent)
  if not (UnitHealthPercent and P.EngineOK()) then return nil end
  local curve = P.MakeCurve("hp" .. percent, { 0, 1, percent / 100 + 0.0005, 0 })
  if not curve then return nil end
  local ok, v = pcall(UnitHealthPercent, unit, false, curve)
  if ok and (IsSecret(v) or type(v) == "number") then return v end
end

-- the game's answer for "are there `seconds` or fewer left on this aura": 1 or 0 (hidden), or nil
function P.TimeBelow(obj, seconds)
  if not (obj and P.EngineOK()) then return nil end
  local curve = P.MakeCurve("t" .. seconds, { 0, 1, seconds, 0 })
  if not curve then return nil end
  local ok, v = pcall(function() return obj:EvaluateRemainingDuration(curve) end)
  if ok and (IsSecret(v) or type(v) == "number") then return v end
end

---------------------------------------------------------------- following one kind of buff
-- def.cands: the buffs it can be ({ key, en, ids, color, fallback }); def.pattern: any buff whose name matches counts too (a Seal that
-- the list above does not know); def.duration: the time to assume for a cast that can not be read; def.stacks: show its stacks.
-- The state table T.s is changed in place (the HUD keeps it); T.rev goes up on every change. T.none is true when the game has told
-- us that none of its buffs is up (not just that we do not know).
function P.NewTrack(def)
  local T = { def = def, cands = def.cands, byName = {}, byID = {}, s = {}, rev = 0 }
  local s = T.s
  local lastCast                 -- { cand, at }: the last cast of one of its buffs
  local pending = {}             -- unreadable buffs of ours that just appeared: { id, at }
  local sig, askAllAt = nil, -10

  local function Sig()
    local st = s.stackText
    return table.concat({ tostring(s.key), tostring(s.src), tostring(s.expires), tostring(s.duration), tostring(s.instance), tostring(s.stack),
      st == nil and "-" or (IsSecret(st) and "h" or tostring(st)), tostring(s.permanent), tostring(s.obj), tostring(s.icon), tostring(T.none) }, "|")
  end
  local function Touch()
    local now = Sig()
    if now ~= sig then sig = now; T.rev = T.rev + 1 end
  end
  local function Wipe() for k in pairs(s) do s[k] = nil end end

  -- names and icons as this client has them
  function T.Register()
    for _, c in ipairs(T.cands) do
      local seed
      c.name = nil
      for _, id in ipairs(c.ids) do
        local n = SpellName(id)
        if n and n ~= "" then
          if n == c.en then c.name, seed = n, id break end
          if not c.name then c.name, seed = n, id end
        end
      end
      c.name = c.name or c.en
      c.icon = (seed and SpellIcon(seed)) or c.fallback
      T.byName[c.name] = c
      for _, id in ipairs(c.ids) do T.byID[id] = c end
    end
  end

  local function Dynamic(name, icon)
    local c = T.byName[name]
    if c then return c end
    c = { key = name, en = name, name = name, ids = {}, color = DEFAULT_COLOR, icon = icon, fallback = icon, dynamic = true }
    T.byName[name] = c
    return c
  end

  -- the buff an aura is (by its name, else its spell id)
  function T.CandOf(a)
    local name = Str(a.name)
    if name then
      local c = T.byName[name]
      if c then return c end
      if def.pattern and name:find(def.pattern) then
        local icon = a.icon
        return Dynamic(name, Readable(icon) and icon or nil)
      end
    end
    local id = Num(a.spellId)
    return id and T.byID[id] or nil
  end

  -- the buff a cast started: by the id, else by a name that matches the pattern for a spell the player knows
  function T.CastCand(spellID)
    local c = T.byID[spellID]
    if c then return c end
    if def.pattern then
      local name = SpellName(spellID)
      if name and name:find(def.pattern) and KnownId(spellID) then return T.byName[name] or Dynamic(name, SpellIcon(spellID)) end
    end
  end

  local function Clear(certain)
    Wipe()
    T.none = certain and true or false
    Touch()
  end

  function T.Reset() Wipe(); T.none = nil; lastCast = nil; for i = #pending, 1, -1 do pending[i] = nil end; Touch() end
  function T.Died() Clear(true); lastCast = nil end

  local function NoTiming()
    s.src, s.expires, s.duration, s.obj, s.permanent, s.castKnown = nil, nil, nil, nil, nil, nil
  end

  local function Remember(c, d)
    if P.db and d and d > 0 and d <= 7200 then P.db.buffDur[c.key] = d end
  end

  -- take an aura as the buff that is up
  local function Adopt(c, a, bound)
    local now = GetTime()
    local iid = Num(a.auraInstanceID)
    local e, d = Num(a.expirationTime), Num(a.duration)
    local expires, duration, permanent, obj
    if e and d then
      if d > 0 and e > 0 then expires, duration = e, d
      elseif d == 0 and e == 0 then permanent = true end
    end
    if not (expires or permanent) and iid then
      obj = DurationObject(iid)
      if obj then
        local oe, od = ObjectTiming(obj)
        if oe then expires, duration, obj = oe, od, nil end
      end
    end
    -- just after a cast the game can still hand out the buff from before: another Seal that is about to go, or this one with the
    -- numbers it had before the refresh
    if lastCast and not bound and now - lastCast.at < 0.75 then
      if c ~= lastCast.cand then return false end
      if expires and (expires - duration) < lastCast.at - 0.5 then expires, duration, obj = nil, nil, nil end
    end
    local switched = s.key ~= c.key
    if switched then Wipe() end
    T.none = false
    s.key, s.cand = c.key, c
    local icon = a.icon
    s.icon = (Readable(icon) and icon) or s.icon or c.icon
    s.instance = iid or (not switched and s.instance) or nil
    -- stacks: the number, else the game's own text for it
    s.stack, s.stackText = nil, nil
    if def.stacks then
      s.stack = Num(a.applications)
      if not s.stack and iid then s.stackText = StackText(iid) end
    end
    if expires then
      s.src, s.expires, s.duration, s.obj, s.permanent, s.castKnown = "aura", expires, duration, nil, nil, nil
      Remember(c, duration)
    elseif permanent then
      s.src, s.expires, s.duration, s.obj, s.permanent, s.castKnown = "aura", nil, nil, nil, true, nil
    elseif obj and CanDrawObject(obj) then
      s.src, s.expires, s.duration, s.obj, s.permanent, s.castKnown = "native", nil, nil, obj, nil, nil
    elseif not (s.src == "cast" and s.expires and s.expires > now) then
      NoTiming()                                  -- hidden, and no cast estimate to fall back on
    end
    s.at = now
    if c.key == "vengeance" then P.vengeanceSeen = true end
    Touch()
    return true
  end

  -- ask the game for one buff by its name and spell ids (in combat it may still answer for the player's own buffs)
  local function Ask(c)
    local byName = C_UnitAuras and C_UnitAuras.GetAuraDataBySpellName
    if byName and c.name then
      local ok, a = pcall(byName, "player", c.name, "HELPFUL")
      if ok and Tbl(a) then return a end
    end
    local byID = C_UnitAuras and C_UnitAuras.GetPlayerAuraBySpellID
    if byID then
      for _, id in ipairs(c.ids) do
        local ok, a = pcall(byID, id)
        if ok and Tbl(a) then return a end
      end
    end
  end

  -- look for the buff. Returns aura, cand, certain: the buff found; or nothing and true when it is known not to be up (every name was
  -- readable); or nothing and false when that can not be told (hidden names).
  local function Find(prefer)
    local list = AuraList()
    if list then
      local best, bestCand, bestAt, partial
      for _, a in ipairs(list) do
        if Tbl(a) and (Str(a.name) or Num(a.spellId)) then
          local c = T.CandOf(a)
          if c then
            local e, d = Num(a.expirationTime), Num(a.duration)
            local at = (e and d and e > 0) and (e - d) or 0
            if not best or at >= bestAt then best, bestCand, bestAt = a, c, at end
          end
        else
          partial = true
        end
      end
      if best then return best, bestCand, true end
      if not partial then return nil, nil, true end
    end
    -- hidden: ask for the buff itself (the one we think is up first; every one of them at most once a second)
    if prefer then
      local a = Ask(prefer)
      if a then return a, prefer, true end
    else
      local now = GetTime()
      if now - askAllAt >= 1 then
        askAllAt = now
        for _, c in ipairs(T.cands) do
          local a = Ask(c)
          if a then return a, c, true end
        end
      end
    end
    return nil, nil, false
  end

  -- a buff of ours that appeared while its fields were hidden, at the moment of the cast: that is the buff of the cast. It is decided
  -- a moment after the cast (so that a second buff arriving at the same time is seen) and only when exactly one buff fits.
  local function Correlate()
    local now = GetTime()
    for i = #pending, 1, -1 do if now - pending[i].at > 2 then table.remove(pending, i) end end
    if not lastCast or s.key ~= lastCast.cand.key or s.instance then return end
    local age = now - lastCast.at
    if age < 0.2 or age > 1.0 then return end
    local hit, count = nil, 0
    for _, p in ipairs(pending) do
      local d = p.at - lastCast.at
      if d >= -0.3 and d <= 0.8 then hit, count = p, count + 1 end
    end
    if count ~= 1 then return end
    if Adopt(lastCast.cand, { auraInstanceID = hit.id }, true) then
      for i = #pending, 1, -1 do pending[i] = nil end
    end
  end

  -- the news of a UNIT_AURA event (cheap: it is only about the instance ids; T.Sync reads the buffs)
  function T.Feed(info)
    if not Tbl(info) then return end
    local now = GetTime()
    local removed = Tbl(info.removedAuraInstanceIDs)
    if removed and s.instance then
      for _, id in ipairs(removed) do
        if Num(id) == s.instance then                          -- (the old aura of a refresh is not ours any more: a cast lets go of it)
          Clear(true)
          break
        end
      end
    end
    local added = Tbl(info.addedAuras)
    if added then
      for _, a in ipairs(added) do
        if Tbl(a) then
          local c = T.CandOf(a)
          if c then
            Adopt(c, a)
          else
            local iid = Num(a.auraInstanceID)
            if iid and not Str(a.name) and IsOwnBuff(iid) then pending[#pending + 1] = { id = iid, at = now } end
          end
        end
      end
    end
    local updated = Tbl(info.updatedAuraInstanceIDs)
    if s.instance and updated then
      for _, id in ipairs(updated) do
        if Num(id) == s.instance then
          local obj = DurationObject(s.instance)
          local oe, od
          if obj then oe, od = ObjectTiming(obj) end
          if oe then s.src, s.expires, s.duration, s.obj, s.permanent, s.castKnown = "aura", oe, od, nil, nil, nil; Remember(s.cand, od)
          elseif obj and CanDrawObject(obj) then s.src, s.obj, s.expires, s.duration, s.permanent, s.castKnown = "native", obj, nil, nil, nil, nil end
          if def.stacks and not s.stack then s.stackText = StackText(s.instance) end
          Touch()
          break
        end
      end
    end
    Correlate()
  end

  -- look at the buffs again (an event, the safety net, the end of a timer, the end of combat)
  function T.Sync()
    local a, c, certain = Find(s.cand)
    if a then Adopt(c, a); return end
    if certain then
      if lastCast and s.key == lastCast.cand.key and GetTime() - lastCast.at < 0.75 then return end    -- (the aura of this cast may not be there yet)
      Clear(true)
      return
    end
    Correlate()
    -- the numbers are not known yet: ask for this buff by id or name, it may answer
    if s.key and s.src ~= "aura" and s.cand then
      local b = Ask(s.cand)
      if b then Adopt(s.cand, b, true) end
    end
  end

  -- how long a cast lasts when the aura can not be read: the duration last read from a real aura of that buff, else what the spell
  -- says, else the default of this kind of buff (the second answer says whether it is a number we have reason to trust)
  local function CastDuration(c, spellID)
    local d = P.db and P.db.buffDur[c.key]
    if d then return d, true end
    local text = Str(Call(C_Spell and C_Spell.GetSpellDescription, spellID))
    if text then
      text = text:lower()
      text = text:match("^(.-)unleashing") or text            -- (a Seal's text goes on to describe its Judgement)
      local n = tonumber(text:match("for (%d+) sec"))
      if n and n > 0 and n <= 7200 then return n, true end
      n = tonumber(text:match("for (%d+) min"))
      if n and n > 0 and n <= 120 then return n * 60, true end
    end
    return def.duration or 30, false
  end

  -- a cast of one of the buffs
  function T.OnCast(spellID)
    spellID = Num(spellID)
    local c = spellID and T.CastCand(spellID)
    if not c then return false end
    local now = GetTime()
    lastCast = { cand = c, at = now }
    local switched = s.key ~= c.key
    if switched then Wipe() end
    T.none = false
    s.key, s.cand = c.key, c
    s.icon = SpellIcon(spellID) or s.icon or c.icon
    s.castID = spellID
    -- numbers that already describe this cast (the aura event came first) are kept; older ones describe the aura before it was refreshed
    local fresh = s.src == "aura" and s.expires and s.duration and abs(s.expires - (now + s.duration)) < 0.6
    if not fresh then
      local d, known = CastDuration(c, spellID)
      s.src, s.expires, s.duration, s.obj, s.permanent, s.castKnown = "cast", now + d, d, nil, nil, known
      s.instance = nil
    end
    s.stack, s.stackText = nil, nil
    Touch()
    Correlate()
    T.Sync()
    return true
  end

  -- the timer ran out without the game saying so: look again; nothing newer found means it is gone
  function T.Tick(now)
    if lastCast and not s.instance then Correlate() end
    if not (s.key and s.expires and now > s.expires + 0.3) then return end
    T.Sync()
    if not (s.key and s.expires and now > s.expires + 0.3) then return end
    if s.src == "aura" and s.instance and InCombat() then      -- a refresh that could not be read: still up, time unknown
      NoTiming(); Touch()
    else
      Clear(s.src == "aura" or s.castKnown == true)
    end
  end

  -- a few plain facts for the debug report
  function T.Info()
    local o = { key = s.key, src = s.src, instance = s.instance, none = T.none, rev = T.rev }
    if s.expires then o.left = s.expires - GetTime(); o.duration = s.duration end
    o.permanent = s.permanent
    o.hasObj = s.obj ~= nil
    o.stack = s.stack
    o.hiddenStack = s.stackText ~= nil
    return o
  end

  return T
end
