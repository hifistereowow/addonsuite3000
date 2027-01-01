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
-- A buff that is bound by its aura instance id also tells us when it ends (UNIT_AURA says which instance was removed), and the instance
-- is asked for again many times a second (its stacks and its time change with every refresh). The id is found by asking for the buff by
-- spell id or name (the game may still answer for the player's own buffs), by the one hidden buff of ours that appeared at the moment of
-- the cast, or, for a buff that is not cast (Vengeance), by the game's Cooldown Manager icon or by what the new buffs of a fight look like.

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

-- the settings (PaladinSealsDB holds nothing but these and a short written record of what the game let the addon read: no names, no accounts)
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
  if type(db.log) ~= "table" then db.log = nil
  else                                                          -- (the written record: lines of text, the last 60)
    for i = #db.log, 1, -1 do if type(db.log[i]) ~= "string" then table.remove(db.log, i) end end
    while #db.log > 60 do table.remove(db.log, 1) end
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

-- what the game answers for ONE aura instance (the id is a plain number even while everything else about the buff is hidden):
-- a table (the aura: its fields are plain, or hidden values), or nothing. The second answer says what happened: "data", "nothing" (the game
-- gave no aura: the buff may be gone, or the game may simply not hand out a buff whose fields it hides, so this is NEVER a reason to drop
-- a buff), "error", "hidden" (the whole answer was a hidden value) or "none" (the game has no such call).
local function AuraOf(iid)
  local f = C_UnitAuras and C_UnitAuras.GetAuraDataByAuraInstanceID
  if not (f and iid) then return nil, "none" end
  local ok, a = pcall(f, "player", iid)
  if not ok then return nil, "error" end
  if IsSecret(a) then return nil, "hidden" end
  if a == nil then return nil, "nothing" end
  local tbl = Tbl(a)
  if tbl then return tbl, "data" end
  return nil, "nothing"
end

-- the instance ids of the player's own buffs: plain numbers, in a fight too (the names, times and stacks are what the game hides), or nil
local function OwnIDs()
  local f = C_UnitAuras and C_UnitAuras.GetUnitAuraInstanceIDs
  if not f then return nil end
  local ok, list = pcall(f, "player", "HELPFUL|PLAYER")
  if ok and Tbl(list) then return list end
end

-- does the game hide the fields of this aura instance? true / false, or nil when that can not be told
local function InstanceHidden(iid)
  local f = C_Secrets and C_Secrets.ShouldUnitAuraInstanceBeSecret
  if f then
    local ok, r = pcall(f, "player", iid)
    if ok and Readable(r) and type(r) == "boolean" then return r end
  end
  local a = AuraOf(iid)
  if a then return Str(a.name) == nil end
  return nil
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

-- the game's answer for "is the whole time of this aura about `seconds`": 1 or 0 (hidden), or nil when the game can not do that
function P.TotalNear(obj, seconds)
  if not (obj and P.EngineOK()) then return nil end
  local curve = P.MakeCurve("n" .. seconds, { 0, 0, seconds - 1, 1, seconds + 1, 0 })
  if not curve then return nil end
  local ok, v = pcall(function() return obj:EvaluateTotalDuration(curve) end)
  if ok and (IsSecret(v) or type(v) == "number") then return v end
end

---------------------------------------------------------------- what the addon saw (for a problem report)
-- A short written record (words and numbers only, no names) in the saved variables: what the game let the addon read about a buff that
-- comes without a cast, and how it was found. /pseal log shows it.
local LOG_MAX = 60
local logStart = GetTime()
function P.Log(text)
  local db = P.db
  if not db then return end
  if type(db.log) ~= "table" then db.log = {} end
  local log = db.log
  log[#log + 1] = ("%d %s %s"):format(math.floor(GetTime() - logStart), InCombat() and "fight" or "calm", text)
  while #log > LOG_MAX do table.remove(log, 1) end
end

-- One gauge's code failing (the game may answer in a way nobody expected) must not stop the other gauges or the drawing. Every call the
-- events and the clock make goes through this: a failure is written to the log (once per place and kind, as a few plain words: the kind
-- of error and the line of this addon's code, never the game's own text) and handed to the game's error window once, and the next call goes
-- on as usual.
local ERROR_KINDS = { { "compare", "compare" }, { "index", "index" }, { "call", "call" }, { "arithmetic", "arithmetic" }, { "concatenate", "concatenate" },
                      { "secret", "secret value" }, { "bad argument", "argument" }, { "taint", "taint" }, { "forbidden", "forbidden" },
                      { "not allowed", "not allowed" }, { "overflow", "overflow" } }
local failedSeen, failedKinds = {}, 0
P.failures = 0
function P.Try(where, fn, ...)
  local ok, a, b = pcall(fn, ...)
  if ok then return a, b end
  P.failures = P.failures + 1
  local raw = tostring(a)
  local low = raw:lower()
  local kind = "other"
  for _, k in ipairs(ERROR_KINDS) do if low:find(k[1], 1, true) then kind = k[2]; break end end
  local file, line = low:match("(paladinseals%w*)%.lua:(%d+):")
  local place = file and (("%s.lua line %s"):format(file, line)) or "no place"
  local key = where .. kind .. place
  if not failedSeen[key] and failedKinds < 20 then
    failedSeen[key] = true; failedKinds = failedKinds + 1
    P.Log(("error in %s: %s, %s"):format(where, kind, place))
    local h = geterrorhandler and geterrorhandler()
    if type(h) == "function" then pcall(h, ("PaladinSeals (%s): %s"):format(where, raw)) end
  end
end

-- what the game says about a spell's aura: "NeverSecret", "AlwaysSecret", "ContextuallySecret" (or "?")
function P.Secrecy(id)
  local f = C_Secrets and C_Secrets.GetSpellAuraSecrecy
  if not f then return "?" end
  local ok, r = pcall(f, id)
  if not (ok and Readable(r)) then return "?" end
  local levels = Enum and Enum.SecrecyLevel
  if type(levels) == "table" then
    for name, value in pairs(levels) do if value == r then return name end end
  end
  return tostring(r)
end

---------------------------------------------------------------- the game's Cooldown Manager
-- A buff the player put into Tracked Buffs has an icon there, and the icon knows which aura instance it follows (also in a fight). The icon
-- is only looked at, never changed. Returns the instance id (nil when it can not be read) and whether the icon is there.
local cdm = { at = -100, ids = {}, key = "" }
function P.CDMInstance(spellIds)
  local api = C_CooldownViewer
  if not (api and api.GetCooldownViewerCategorySet and api.GetCooldownViewerCooldownInfo) then return nil, false end
  local now = GetTime()
  local key = table.concat(spellIds, ",")
  if cdm.key ~= key or now - cdm.at > 10 then
    cdm.key, cdm.at, cdm.ids = key, now, {}
    local want = {}
    for _, id in ipairs(spellIds) do want[id] = true end
    local cats = Enum and Enum.CooldownViewerCategory
    for _, cat in pairs(type(cats) == "table" and cats or {}) do
      local ok, list = pcall(api.GetCooldownViewerCategorySet, cat, true)
      if ok and Tbl(list) then
        for _, cid in ipairs(list) do
          local ok2, info = pcall(api.GetCooldownViewerCooldownInfo, cid)
          info = ok2 and Tbl(info) or nil
          if info then
            local hit = want[Num(info.spellID) or 0] or want[Num(info.overrideSpellID) or 0]
            local linked = Tbl(info.linkedSpellIDs)
            if not hit and linked then
              for _, l in ipairs(linked) do if want[Num(l) or 0] then hit = true; break end end
            end
            if hit and Num(cid) then cdm.ids[Num(cid)] = true end
          end
        end
      end
    end
  end
  if next(cdm.ids) == nil then return nil, false end
  for _, name in ipairs({ "BuffIconCooldownViewer", "BuffBarCooldownViewer" }) do
    local v = _G[name]
    local ok, kids = pcall(function() return { v:GetChildren() } end)
    if ok then
      for _, it in ipairs(kids) do
        local cid = Tbl(it) and Num(it.cooldownID)
        if cid and cdm.ids[cid] then
          local iid = Num(it.auraInstanceID)
          if not iid and type(it.GetAuraSpellInstanceID) == "function" then iid = Num(Call(it.GetAuraSpellInstanceID, it)) end
          return iid, true
        end
      end
    end
  end
  return nil, false
end

---------------------------------------------------------------- following one kind of buff
-- def.cands: the buffs it can be ({ key, en, ids, color, fallback }); def.pattern: any buff whose name matches counts too (a Seal that
-- the list above does not know); def.duration: the time to assume for a cast that can not be read; def.stacks: show its stacks;
-- def.live: how often (seconds) the buff that is followed is asked for by its instance id; def.proc: the buff comes from a proc, not from a
-- cast (Vengeance), so that nothing but what it looks like can tell it from the other buffs; def.known: says whether the player has it.
-- The state table T.s is changed in place (the HUD keeps it); T.rev goes up on every change. T.none is true when the game has told
-- us that none of its buffs is up (not just that we do not know).
local tracks = {}                  -- every track: they share what they know about the buffs of ours
local claims = {}                  -- instance id -> the track that follows it
local castAt = -10                 -- when a tracked spell was cast last (by any track)

function P.NewTrack(def)
  local T = { def = def, cands = def.cands, byName = {}, byID = {}, s = {}, rev = 0, seen = {} }
  local s = T.s
  local lastCast                 -- { cand, at }: the last cast of one of its buffs
  local pending = {}             -- unreadable buffs of ours that just appeared: { id, at }
  local sig, askAllAt = nil, -10
  local liveAt, missed, objAt, discoverAt, cdmAt, knownAt, knownV, wasFight = -10, 0, -10, -10, -10, -10, false, false
  local askKind                  -- what the game answered the last time this buff was asked for by its instance id (see AuraOf)
  local logged = {}
  local liveEvery = def.live or 0.2
  tracks[#tracks + 1] = T

  local function Sig()
    local st = s.stackText
    return table.concat({ tostring(s.key), tostring(s.src), tostring(s.expires), tostring(s.duration), tostring(s.instance), tostring(s.stack),
      st == nil and "-" or (IsSecret(st) and "h" or tostring(st)), tostring(s.permanent), tostring(s.obj), tostring(s.icon), tostring(T.none),
      tostring(s.how) }, "|")
  end
  local function Touch()
    local now = Sig()
    if now ~= sig then sig = now; T.rev = T.rev + 1 end
  end
  local function Release()
    local iid = s.instance
    if iid and claims[iid] == T then claims[iid] = nil end
  end
  local function Wipe() Release(); for k in pairs(s) do s[k] = nil end end
  local function Log(kind, text)                                -- (only what a proc buff does: that is what can not be read in a fight)
    if not def.proc or logged[kind] == text then return end
    logged[kind] = text
    P.Log(text)
  end

  -- names and icons as this client has them
  function T.Register()
    knownAt = -10                                         -- (spells or talents changed: whether this buff is for this player is asked again)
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

  function T.Reset()
    knownAt = -10
    Wipe(); T.none = nil; lastCast = nil
    for i = #pending, 1, -1 do pending[i] = nil end
    for k in pairs(T.seen) do T.seen[k] = nil end
    Touch()
  end
  function T.Died() Clear(true); lastCast = nil end

  local function NoTiming()
    s.src, s.expires, s.duration, s.obj, s.permanent, s.castKnown = nil, nil, nil, nil, nil, nil
  end

  local function Remember(c, d)
    if P.db and d and d > 0 and d <= 7200 then P.db.buffDur[c.key] = d end
  end

  -- take an aura as the buff that is up. a: its data (the fields may be hidden, or missing); bound: we know that it is the buff (an instance
  -- that is followed, or found by its cast); how: where we learned which instance it is ("read", "cast", "guess", "cdm"); iid: the instance id
  -- when `a` does not carry one that can be read
  local function Adopt(c, a, bound, how, iidGiven)
    local now = GetTime()
    local iid = Num(a.auraInstanceID) or iidGiven
    local e, d = Num(a.expirationTime), Num(a.duration)
    local expires, duration, permanent, obj
    if e and d then
      if d > 0 and e > 0 then expires, duration = e, d
      elseif d == 0 and e == 0 then permanent = true end
    end
    if not (expires or permanent) and iid then
      if s.obj and s.src == "native" and s.instance == iid and not T.objStale and now - objAt < 0.5 then
        obj = s.obj                                   -- (the timer of a moment ago: a new one is asked for after an update event)
      else
        obj = DurationObject(iid)
        if obj then
          objAt, T.objStale = now, false
          local oe, od = ObjectTiming(obj)
          if oe then expires, duration, obj = oe, od, nil end
        end
      end
    end
    -- just after a cast the game can still hand out the buff from before: another Seal that is about to go, or this one with the
    -- numbers it had before the refresh
    if lastCast and not bound and now - lastCast.at < 0.75 then
      if c ~= lastCast.cand then return false end
      if expires and (expires - duration) < lastCast.at - 0.5 then expires, duration, obj = nil, nil, nil end
    end
    local switched = s.key ~= c.key
    local same = (not switched) and iid ~= nil and s.instance == iid          -- (the very buff that was followed a moment ago)
    if switched then Wipe() end
    T.none = false
    s.key, s.cand = c.key, c
    local icon = a.icon
    s.icon = (Readable(icon) and icon) or s.icon or c.icon
    if iid and iid ~= s.instance then Release() end
    s.instance = iid or (not switched and s.instance) or nil
    if s.instance then claims[s.instance] = T end
    s.how = how or (not switched and s.how) or "read"
    -- stacks: the number, else the game's own text for it (both are asked again every time: a stack can change without the time changing)
    s.stack, s.stackText = nil, nil
    if def.stacks then
      s.stack = Num(a.applications)
      if s.stack and s.stack < 1 then s.stack = 1 end          -- (a buff that is up has at least one)
      if not s.stack and s.instance then s.stackText = StackText(s.instance) end
    end
    if expires then
      s.src, s.expires, s.duration, s.obj, s.permanent, s.castKnown = "aura", expires, duration, nil, nil, nil
      Remember(c, duration)
    elseif permanent then
      s.src, s.expires, s.duration, s.obj, s.permanent, s.castKnown = "aura", nil, nil, nil, true, nil
    elseif obj and CanDrawObject(obj) then
      s.src, s.expires, s.duration, s.obj, s.permanent, s.castKnown = "native", nil, nil, obj, nil, nil
    elseif same and ((s.src == "aura" and s.expires and s.expires > now) or (s.src == "native" and s.obj) or s.permanent) then
      -- nothing newer could be read this time: what is known about this very buff stays (an answer that is missing is not news)
    elseif not (s.src == "cast" and s.expires and s.expires > now) then
      NoTiming()                                  -- hidden, and no cast estimate to fall back on
    end
    s.at = now
    if c.key == "vengeance" then P.vengeanceSeen = true end
    if def.proc then                              -- what the game lets be read about this buff (n: name, t: time, s: stacks) and how it was found
      Log("adopt", ("%s %s id %s reads %s%s%s"):format(c.key, s.how, tostring(s.instance), Str(a.name) and "n" or "-", (e and d) and "t" or "-", Num(a.applications) and "s" or "-"))
    end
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
    if Adopt(lastCast.cand, { auraInstanceID = hit.id }, true, "cast", hit.id) then
      for i = #pending, 1, -1 do pending[i] = nil end
    end
  end

  ------------------------------------------------ the buff of a proc (no cast tells which one it is)
  -- The new buffs of ours that the game hides are written down as they appear (T.seen: id -> { at, upd (updates seen), old (on before the
  -- fight), explained (a cast of a tracked spell came with it) }). The one that fits is the buff: new in this fight, not claimed by
  -- another track, not explained by a cast, the one with the most updates (a proc that keeps coming). Whatever is decided here is shown
  -- through a gate the game itself evaluates (see T.Gate), so that a wrong guess stays invisible.
  local function InFight() return InCombat() or Restricted() end

  local function Bind(iid, how)
    local c = T.cands[1]
    if not (c and iid) then return false end
    if claims[iid] and claims[iid] ~= T then return false end   -- (a buff that another gauge follows is not this one)
    T.objStale = true
    return Adopt(c, { auraInstanceID = iid }, true, how, iid)
  end

  local function Notice(id, now, old)
    local e = T.seen[id]
    if e then return e end
    e = { at = now, upd = 0, old = old and true or false }
    if not e.old and now - castAt >= -0.05 and now - castAt <= 1.0 then e.explained = true end   -- a seal was cast just now
    T.seen[id] = e
    return e
  end

  local function Known(now)
    if not def.known then return true end
    if now - knownAt > 0.5 then knownAt, knownV = now, def.known() and true or false end
    return knownV
  end

  -- a fight begins (or the game hands out new ids): what is on now is not new
  function T.Mark(now)
    for k in pairs(T.seen) do T.seen[k] = nil end
    wasFight = InFight()
    if not def.proc or not Known(now) then return end
    local ids = OwnIDs()
    if not ids then return end
    for i = 1, #ids do
      local id = Num(ids[i])
      if id then T.seen[id] = { at = now, upd = 0, old = true } end
    end
  end

  -- a tracked spell was cast: a new buff that came with it is that spell's, not a proc
  function T.NoteCast(now)
    if not def.proc then return end
    for _, e in pairs(T.seen) do
      if not e.old and now - e.at <= 0.3 then e.explained = true end
    end
    if s.how == "guess" and s.instance then
      local e = T.seen[s.instance]
      if e and now - e.at <= 0.3 then Log("end", ("%s let go of id %s (a cast explains it)"):format(s.key or "?", tostring(s.instance))); Clear(false) end
    end
  end

  function T.Discover(now)
    if not def.proc or not Known(now) then return end         -- (nothing to look for when the gauge is not for this specialization)
    local fight = InFight()
    if fight and not wasFight then T.Mark(now) elseif not fight then wasFight = false end     -- (a fight that began without the event being seen)
    local ids = OwnIDs()
    if not ids then return end
    local present = {}
    for i = 1, #ids do
      local id = Num(ids[i])
      if id then present[id] = true end
    end
    for id in pairs(T.seen) do if not present[id] then T.seen[id] = nil end end
    if s.instance and (s.how == "guess" or s.how == "cdm") then          -- (the list of ids is what found it, so the list says when it is gone)
      if present[s.instance] then
        missed = 0
      else
        missed = missed + 1
        if missed >= 2 then
          missed = 0
          Log("end", ("%s id %s is not there any more"):format(s.key or "?", tostring(s.instance)))
          Clear(true)
        end
      end
    else
      missed = 0
    end
    local best, bestE
    for id in pairs(present) do
      local e = Notice(id, now, not fight)
      if fight and not e.old and not claims[id] and (not e.explained or e.upd >= 1) and InstanceHidden(id) ~= false then
        if not bestE or e.upd > bestE.upd or (e.upd == bestE.upd and e.at > bestE.at) then best, bestE = id, e end
      end
    end
    if not fight then return end
    -- the game's own Cooldown Manager, when the player tracks the buff there: it knows the instance exactly
    if s.how ~= "cdm" and now - cdmAt >= 0.5 then
      cdmAt = now
      local iid, found = P.CDMInstance(T.cands[1].ids)
      Log("cdm", ("%s cooldown manager icon %s instance %s"):format(T.cands[1].key, found and "found" or "missing", iid and "known" or "hidden"))
      if iid and present[iid] then Bind(iid, "cdm"); return end
    end
    if not best then return end
    if s.instance then
      if s.how ~= "guess" or best == s.instance then return end
      local cur = T.seen[s.instance]
      if not (cur and bestE.upd > cur.upd) then return end
    end
    Bind(best, "guess")
  end

  -- the news of a UNIT_AURA event (cheap: it is only about the instance ids; T.Sync reads the buffs)
  function T.Feed(info)
    if not Tbl(info) then return end
    local now = GetTime()
    if Bool(info.isFullUpdate) == true then                   -- (everything may be new, the instance ids too)
      T.objStale = true
      T.Mark(now)
      T.Sync()
      T.Live(now)
    end
    local removed = Tbl(info.removedAuraInstanceIDs)
    if removed then
      for _, id in ipairs(removed) do
        id = Num(id)
        if id then
          T.seen[id] = nil
          if id == s.instance then                              -- (the old aura of a refresh is not ours any more: a cast lets go of it)
            Log("end", ("%s id %d went"):format(s.key or "?", id))
            Clear(true)
          end
        end
      end
    end
    local added = Tbl(info.addedAuras)
    if added then
      for _, a in ipairs(added) do
        if Tbl(a) then
          local c = T.CandOf(a)
          if c then
            Adopt(c, a, nil, "read")
          else
            local iid = Num(a.auraInstanceID)
            if iid and not Str(a.name) and IsOwnBuff(iid) then
              pending[#pending + 1] = { id = iid, at = now }
              if def.proc and InFight() then Notice(iid, now, false) end
            end
          end
        end
      end
    end
    local updated = Tbl(info.updatedAuraInstanceIDs)
    if updated then
      for _, id in ipairs(updated) do
        id = Num(id)
        if id then
          local e = T.seen[id]
          if e then e.upd = e.upd + 1 end
          if id == s.instance then T.objStale = true; T.Live(now) end      -- (a refresh or a new stack: asked for again at once)
        end
      end
    end
    Correlate()
    if def.proc and InFight() then T.Discover(now) end
  end

  -- the buff that is followed, asked for by its instance id (no list, no names): its numbers when the game lets them be read, else its own
  -- timer and its text for the stacks. Done many times a second while the buff is up, and at once for an update event. This only ever
  -- REFRESHES: the game answering nothing (it may hide a buff's aura from addons) is not "the buff is gone"; that is told by the game's
  -- events, by the list of the buffs, by the end of the time and (for a buff found among the new ones) by the list of instance ids.
  function T.Live(now)
    local iid = s.instance
    if not iid then return end
    liveAt = now
    if claims[iid] and claims[iid] ~= T then              -- (another gauge follows this buff: a guessed buff gives way, a known one stays)
      if def.proc and s.how ~= "read" and s.how ~= "cast" then Clear(false) end
      return
    end
    local a, kind = AuraOf(iid)
    if kind ~= askKind then
      askKind = kind
      if def.proc then Log("ask", ("%s instance call %s"):format(s.key or "?", kind)) end
    end
    if a then
      local got = Num(a.auraInstanceID)
      if got and got ~= iid then return end                                   -- (the answer is about another aura)
      if (Str(a.name) or Num(a.spellId)) and T.CandOf(a) ~= s.cand then return end    -- (this id is another buff's now: the events and the next look at the list sort it out)
    else
      a = {}                                              -- (no aura given: its timer and its text, asked for by the id, may still answer)
    end
    Adopt(s.cand, a, true, s.how, iid)
  end

  -- look at the buffs again (an event, the safety net, the end of a timer, the end of combat)
  function T.Sync()
    local a, c, certain = Find(s.cand)
    if a then Adopt(c, a, nil, "read"); return end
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
    castAt = now
    for _, t in ipairs(tracks) do t.NoteCast(now) end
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
      Release()
      s.instance, s.how = nil, "cast"
    end
    s.stack, s.stackText = nil, nil
    Touch()
    Correlate()
    T.Sync()
    return true
  end

  -- the clock: the buff that is followed is asked for again (for its stacks and its time); the timer ran out without the game saying so:
  -- look again; nothing newer found means it is gone
  function T.Tick(now)
    if lastCast and not s.instance then Correlate() end
    if s.instance and now - liveAt >= liveEvery then T.Live(now) end
    if def.proc and now - discoverAt >= (InFight() and 0.1 or 1) then discoverAt = now; T.Discover(now) end
    if not (s.key and s.expires and now > s.expires + 0.3) then return end
    T.Sync()
    if not (s.key and s.expires and now > s.expires + 0.3) then return end
    if s.src == "aura" and s.instance and InCombat() then      -- a refresh that could not be read: still up, time unknown
      NoTiming(); Touch()
    else
      Clear(s.src == "aura" or s.castKnown == true)
    end
  end

  -- a buff that was only guessed (a proc found among the new buffs) is drawn through this: the game's answer (hidden) for "is the whole time
  -- of this aura what the buff has", 1 or 0, which becomes the alpha of the gauge. Nothing to check it with: 0.
  function T.Gate()
    if s.how ~= "guess" then return nil end
    local want = (P.db and P.db.buffDur and P.db.buffDur[s.key]) or def.duration or 30
    local g = s.obj and P.TotalNear(s.obj, want)
    if g == nil then return 0 end
    return g
  end

  -- a few plain facts for the debug report
  function T.Info()
    local o = { key = s.key, src = s.src, instance = s.instance, none = T.none, rev = T.rev, how = s.how, ask = askKind }
    if s.expires then o.left = s.expires - GetTime(); o.duration = s.duration end
    o.permanent = s.permanent
    o.hasObj = s.obj ~= nil
    o.stack = s.stack
    o.hiddenStack = s.stackText ~= nil
    o.age = s.at and (GetTime() - s.at) or nil
    if def.proc then
      local n, u = 0, 0
      for _, e in pairs(T.seen) do if not e.old then n = n + 1; u = u + e.upd end end
      o.fresh, o.updates = n, u
    end
    return o
  end

  return T
end
