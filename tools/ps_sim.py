"""A game for Paladin Seals: a paladin whose buffs, target health and timer values the game can hide, with real combat rules for the reminders.

  * the player's buffs (AURAS) are served the way the game serves them: out of combat every field is plain. In combat (RESTRICTED, set by
    PCOMBAT(true)) the fields of an aura are hidden ("secret") values: they go into widgets but can not be compared, added or joined; the
    instance id stays readable. Knobs say which calls still answer in a fight: ASK_BY_NAME / ASK_BY_ID (GetAuraDataBySpellName,
    GetPlayerAuraBySpellID), LIST_WORKS (GetUnitAuras), DURATION_WORKS (GetAuraDuration), COUNT_WORKS (GetAuraApplicationDisplayCount).
  * a duration object (GetAuraDuration) answers GetRemainingDuration / GetEndTime / GetTotalDuration / EvaluateRemainingDuration(curve),
    hidden while RESTRICTED. A Cooldown frame draws from numbers (SetCooldown) or from such an object (SetCooldownFromDurationObject).
  * the target: TARGET = { exists, attackable, dead, hp, max }; HEALTH_SECRET hides UnitHealth, UnitHealthPercent answers a curve (hidden or
    plain, PERCENT_PLAIN) with the game's own maths.
  * a state driver "[combat] hide; show" on the reminder row hides it in combat; a protected frame (the reminder buttons and their row) refuses
    every protected call in combat and writes it to VIOLATIONS (secure_sim).
  * the swing: the main hand has a speed (WEAPON.speed, printed on it; HASTE percent on top), UnitAttackSpeed tells it (hidden in a fight unless
    SPEED_PLAIN, or gone with KNOB_NO_ATTACK_SPEED), its tooltip has a "Speed 3.60" line (C_TooltipInfo, TOOLTIP_WORKS / TOOLTIP_SECRET /
    TOOLTIP_COMMA), PL_SWING(length, hand) sends PLAYER_SWING to the frames that asked for it (UNKNOWN_EVENTS.PLAYER_SWING = true: the client
    does not know the event and RegisterEvent fails).
  * the world moves with PL_STEP(dt) / PL_RUN(seconds): the clock, the buffs that run out (with the game's UNIT_AURA event), the timers, the
    addon's own ticker and the OnUpdate of its frames.

    from ps_sim import build, view
    sim = build()                          # a level 60 paladin with Seal of Righteousness, Holy Shield, Hammer of Wrath, Kings, Might ...
    sim.run("PL_CAST_SEAL('righteousness')")
    view(sim)

Used by tests_paladin.py and ps_preview.py.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wowsim import *
import sw_sim
import ws_sim
import secure_sim

_W = ws_sim.WORLD
_i_secure = _W.index("-- the secure button: protected calls in combat are written down")
_i_curves = _W.index("---------------------------------------------------------------- curves")
_i_mana = _W.index("---------------------------------------------------------------- the player's mana")
PRELUDE = _W[:_i_secure] + _W[_i_curves:_i_mana]            # hidden values, widgets that take them, curves (not the warlock's button)

WORLD = r'''
---------------------------------------------------------------- the spells (ids and names as the game has them)
SPELLDATA, DESCR = {}, {}
local function add(ids, name, descr) for _, id in ipairs(ids) do SPELLDATA[id] = name; DESCR[id] = descr end end
local SEALTEXT = "Fills the Paladin with holy power for 30 sec, causing each melee attack to deal additional Holy damage. Unleashing this Seal's energy will judge an enemy, instantly causing 25 Holy damage. Judgement lasts 10 sec."
add({ 20154, 21084, 20287, 20288, 20289, 20290, 20291, 20292, 20293, 27155 }, "Seal of Righteousness", SEALTEXT)
add({ 20375, 20915, 20918, 20919, 20920, 27170 }, "Seal of Command", SEALTEXT)
add({ 21082, 20162, 20305, 20306, 20307, 20308, 27158 }, "Seal of the Crusader", SEALTEXT)
add({ 20165, 20347, 20348, 20349, 27160 }, "Seal of Light", SEALTEXT)
add({ 20166, 20356, 20357, 27166 }, "Seal of Wisdom", SEALTEXT)
add({ 20164, 31895 }, "Seal of Justice", SEALTEXT)
add({ 1311649, 1311656 }, "Seal of Fury", SEALTEXT)
add({ 407798 }, "Seal of Martyrdom", SEALTEXT)
add({ 20925, 20927, 20928, 27179 }, "Holy Shield", "Increases your chance to block by 30% for 10 sec and deals 59 Holy damage for each attack blocked while the shield holds. Lasts 4 charges.")
add({ 20050 }, "Vengeance", "Gives you a chance to ... stacks up to 5 times, lasts 30 sec.")
add({ 20049, 20056, 20057, 20058, 20059 }, "Vengeance", "Talent.")
add({ 24275, 24274, 24239 }, "Hammer of Wrath", "Hurls a hammer that strikes an enemy for Holy damage. Only usable on enemies that have 20% or less health.")
add({ 19740, 19834, 19835, 19836, 19837, 19838, 25291 }, "Blessing of Might", "+ attack power for 5 min.")
add({ 25782, 25916 }, "Greater Blessing of Might", "+ attack power for 15 min.")
add({ 20217 }, "Blessing of Kings", "+10% stats for 5 min.")
add({ 25898 }, "Greater Blessing of Kings", "+10% stats for 15 min.")
add({ 19742, 19850, 19852, 19853, 19854, 25290 }, "Blessing of Wisdom", "mana")
add({ 25894, 25918 }, "Greater Blessing of Wisdom", "mana")
add({ 1038 }, "Blessing of Salvation", "threat")
add({ 19977, 19978, 19979 }, "Blessing of Light", "healing")
add({ 20911, 20912, 20913 }, "Blessing of Sanctuary", "block")
add({ 7294, 10298, 10299, 10300, 10301 }, "Retribution Aura", "damage to attackers")
add({ 465, 10290, 643, 10291, 1032, 10292, 10293 }, "Devotion Aura", "armor")
add({ 19746 }, "Concentration Aura", "pushback")
add({ 20218 }, "Sanctity Aura", "holy damage")
add({ 25780 }, "Righteous Fury", "threat")
add({ 99999 }, "Bloodlust", "haste")                 -- (some other buff)
add({ 99998 }, "Arcane Intellect", "intellect")
add({ 99997 }, "Holy Strength", "strength for 15 sec")        -- (a weapon enchant's proc)
add({ 99996 }, "Reckoning", "an extra attack")

KNOWN = {}
LOCALIZED = nil
function LEARN(ids) for _, id in ipairs(ids) do KNOWN[id] = true end end
function FORGET(ids) for _, id in ipairs(ids) do KNOWN[id] = nil end end
SEAL_IDS = { righteousness = 20154, command = 20375, crusader = 21082, light = 20165, wisdom = 20166, justice = 20164, fury = 1311649, martyrdom = 407798 }
C_Spell = {
  GetSpellName = function(id) if LOCALIZED and LOCALIZED[id] then return LOCALIZED[id] end return SPELLDATA[id] end,
  GetSpellInfo = function(x)
    if type(x) == "number" then
      if not SPELLDATA[x] then return nil end
      return { name = (LOCALIZED and LOCALIZED[x]) or SPELLDATA[x], spellID = x, iconID = 100000 + x }
    end
    for id, n in pairs(SPELLDATA) do if (n == x or (LOCALIZED and LOCALIZED[id] == x)) and KNOWN[id] then return { name = n, spellID = id, iconID = 100000 + id } end end
    return nil
  end,
  GetSpellTexture = function(id) if SPELLDATA[id] then return 100000 + id end end,
  GetSpellDescription = function(id) return DESCR[id] end,
}
function IsPlayerSpell(id) return KNOWN[id] == true end

---------------------------------------------------------------- the player's buffs
AURAS = {}
NEXT_IID = 500
RESTRICTED = false              -- the game hides the fields of auras (what C_Secrets.ShouldAurasBeSecret says)
HIDE_FIELDS = true              -- while RESTRICTED: the fields are hidden values (false: they stay readable)
ASK_BY_NAME, ASK_BY_ID, LIST_WORKS, DURATION_WORKS, COUNT_WORKS = true, true, true, true, true
INDEX_WORKS = true
ASKS = { name = 0, id = 0, list = 0, index = 0, duration = 0 }
Enum = Enum or {}
Enum.SecrecyLevel = { NeverSecret = 0, AlwaysSecret = 1, ContextuallySecret = 2 }
AURA_SECRECY = 2
C_Secrets = {
  ShouldAurasBeSecret = function() return RESTRICTED end,
  GetSpellAuraSecrecy = function(id) return AURA_SECRECY end,
  ShouldUnitAuraInstanceBeSecret = function(unit, iid) return (RESTRICTED and HIDE_FIELDS) and true or false end,
}

local function now() return NOW end
local function live(a) return a.dur == 0 or a.start + a.dur > now() end
local function data(a)
  local hide = RESTRICTED and HIDE_FIELDS
  local d = { auraInstanceID = a.iid, isHelpful = true, sourceUnit = a.mine and "player" or "party1" }
  local function f(v) if hide then return SECRET(v) end return v end
  d.name, d.icon, d.spellId, d.applications = f(a.name), f(a.icon), f(a.id), f(a.stacks)
  d.duration, d.expirationTime = f(a.dur), f(a.dur == 0 and 0 or a.start + a.dur)
  return d
end
AURADATA = data

local DObj = {}
DObj.__index = DObj
local function remaining(o) if o.dur == 0 then return 0 end return math.max(0, o.start + o.dur - now()) end
local function out(v) if RESTRICTED then return SECRET(v) end return v end
function DObj:GetRemainingDuration() return out(remaining(self)) end
function DObj:GetEndTime() return out(self.start + self.dur) end
function DObj:GetTotalDuration() return out(self.dur) end
function DObj:EvaluateRemainingDuration(curve) return out(curve:Evaluate(remaining(self))) end
function DObj:EvaluateTotalDuration(curve) return out(curve:Evaluate(self.dur)) end
function DObj:EvaluateRemainingPercent(curve) return out(curve:Evaluate(self.dur > 0 and remaining(self) / self.dur or 0)) end
local function newObj(a) return setmetatable({ start = a.start, dur = a.dur, iid = a.iid, made = now() }, DObj) end
function REAL_REMAINING(o) return remaining(o) end

local function byIid(iid) for _, a in ipairs(AURAS) do if a.iid == iid and live(a) then return a end end end
C_UnitAuras = {
  GetAuraDataByIndex = function(unit, i, filter)
    ASKS.index = ASKS.index + 1
    if not INDEX_WORKS then return nil end
    local n = 0
    for _, a in ipairs(AURAS) do if live(a) then n = n + 1; if n == i then return data(a) end end end
  end,
  GetUnitAuras = function(unit, filter)
    ASKS.list = ASKS.list + 1
    if RESTRICTED and not LIST_WORKS then return nil end
    local list = {}
    for _, a in ipairs(AURAS) do if live(a) then list[#list + 1] = data(a) end end
    return list
  end,
  GetAuraDataBySpellName = function(unit, name, filter)
    ASKS.name = ASKS.name + 1
    if RESTRICTED and not ASK_BY_NAME then return nil end
    for _, a in ipairs(AURAS) do if live(a) and a.name == name then return data(a) end end
  end,
  GetPlayerAuraBySpellID = function(id)
    ASKS.id = ASKS.id + 1
    if RESTRICTED and not ASK_BY_ID then return nil end
    for _, a in ipairs(AURAS) do if live(a) and a.id == id then return data(a) end end
  end,
  IsAuraFilteredOutByInstanceID = function(unit, iid, filter)
    local a = byIid(iid)
    if not a then return true end
    return not a.mine
  end,
}
C_UnitAuras.GetAuraDuration = function(unit, iid)
  ASKS.duration = ASKS.duration + 1
  if not DURATION_WORKS then return nil end
  local a = byIid(iid)
  if not a then return nil end
  return newObj(a)
end
C_UnitAuras.GetAuraApplicationDisplayCount = function(unit, iid, minc, maxc)
  if not COUNT_WORKS then return nil end
  local a = byIid(iid)
  if not a then return "" end
  local s = (a.stacks >= (minc or 1)) and tostring(a.stacks) or ""
  if RESTRICTED then return SECRET(s) end
  return s
end
-- the game's window for Lua errors: what reaches it is written down here
ERRORS = {}
function geterrorhandler() return function(msg) ERRORS[#ERRORS + 1] = tostring(msg) end end
-- what the game answers to the call for a whole aura by its instance id. "data": the aura (its fields are hidden values in a fight); "nothing_hidden":
-- nothing for an aura whose fields are hidden; "nothing": nothing for every aura; "error_hidden" / "error": the game raises an error instead;
-- "wrong": the aura of another buff (Blessing of Might) for every id, "wrong_noid": the same, without the instance id in it
INSTANCE_MODE = "data"
C_UnitAuras.GetAuraDataByAuraInstanceID = function(unit, iid)
  ASKS.instance = (ASKS.instance or 0) + 1
  local hidden = RESTRICTED and HIDE_FIELDS
  if INSTANCE_MODE == "nothing" or (INSTANCE_MODE == "nothing_hidden" and hidden) then return nil end
  if INSTANCE_MODE == "error" or (INSTANCE_MODE == "error_hidden" and hidden) then error("Auras cannot be accessed when secret while tainted") end
  if INSTANCE_MODE == "wrong" or INSTANCE_MODE == "wrong_noid" then        -- the game answers with another buff's aura (without its id: "wrong_noid")
    for _, o in ipairs(AURAS) do
      if live(o) and o.iid ~= iid and o.id == 19740 then
        local d = data(o)
        if INSTANCE_MODE == "wrong_noid" then d.auraInstanceID = nil end
        return d
      end
    end
    return nil
  end
  local a = byIid(iid)
  if not a then return nil end
  return data(a)
end
-- the list of the player's own instance ids (plain numbers, in a fight too). IDS_MODE: "list" (the ids), "empty" (an empty list), "error"
IDS_MODE = "list"
C_UnitAuras.GetUnitAuraInstanceIDs = function(unit, filter)
  ASKS.ids = (ASKS.ids or 0) + 1
  if IDS_MODE == "error" then error("not allowed") end
  local list = {}
  if IDS_MODE == "empty" then return list end
  for _, a in ipairs(AURAS) do
    if live(a) and (not tostring(filter or ""):find("PLAYER") or a.mine) then list[#list + 1] = a.iid end
  end
  return list
end
function KNOB_NO_INSTANCE_API() C_UnitAuras.GetAuraDataByAuraInstanceID = nil end
function KNOB_NO_IDS_API() C_UnitAuras.GetUnitAuraInstanceIDs = nil end
function KNOB_NO_COUNT_API() C_UnitAuras.GetAuraApplicationDisplayCount = nil end
function KNOB_NO_DURATION_API() C_UnitAuras.GetAuraDuration = nil end
function KNOB_NO_BYID_API() C_UnitAuras.GetPlayerAuraBySpellID = nil end
function KNOB_NO_BYNAME_API() C_UnitAuras.GetAuraDataBySpellName = nil end
function KNOB_NO_LIST_API() C_UnitAuras.GetUnitAuras = nil end

-- the game's Cooldown Manager: Vengeance among the Tracked Buffs (CDM_TRACKED), its icon's aura instance readable or hidden (CDM_INSTANCE)
Enum.CooldownViewerCategory = { Essential = 0, Utility = 1, TrackedBuff = 2, TrackedBar = 3 }
CDM_TRACKED = false
CDM_INSTANCE = true
C_CooldownViewer = {
  GetCooldownViewerCategorySet = function(cat, allowUnlearned)
    if cat == Enum.CooldownViewerCategory.TrackedBuff and CDM_TRACKED then return { 901 } end
    return {}
  end,
  GetCooldownViewerCooldownInfo = function(cid)
    if cid == 901 then return { cooldownID = 901, spellID = 20050, linkedSpellIDs = {}, category = 2, hasAura = true } end
  end,
}
do
  local item = setmetatable({ cooldownID = 901 }, { __index = function(t, k)
    if k == "auraInstanceID" and CDM_INSTANCE then local a = PL_FIND(type(CDM_INSTANCE) == "string" and CDM_INSTANCE or "Vengeance"); return a and a.iid end
  end })
  BuffIconCooldownViewer = { GetChildren = function() if CDM_TRACKED then return item end end }
end

-- an own buff of the player, as the game would apply it. o: dur, stacks, mine (false = another paladin's), quiet (no event)
function PL_AURA(id, o)
  o = o or {}
  NEXT_IID = NEXT_IID + 1
  local a = { iid = NEXT_IID, id = id, name = o.name or SPELLDATA[id], icon = 100000 + id, start = now(), dur = o.dur or 30, stacks = o.stacks or 0, mine = (o.mine ~= false) }
  AURAS[#AURAS + 1] = a
  if not o.quiet then FIRE("UNIT_AURA", "player", { addedAuras = { data(a) } }) end
  return a
end
function PL_REMOVE(a, quiet)
  for i, x in ipairs(AURAS) do if x == a then table.remove(AURAS, i); break end end
  if not quiet then FIRE("UNIT_AURA", "player", { removedAuraInstanceIDs = { a.iid } }) end
end
function PL_UPDATE(a, o, quiet)                  -- o: stacks, restart (true: the time starts again), dur
  if o.stacks then a.stacks = o.stacks end
  if o.restart then a.start = now() end
  if o.dur then a.dur = o.dur end
  if not quiet then FIRE("UNIT_AURA", "player", { updatedAuraInstanceIDs = { a.iid } }) end
end
function PL_FIND(name) for _, a in ipairs(AURAS) do if a.name == name and live(a) then return a end end end
function PL_CLEAR_AURAS() AURAS = {} end
function PL_CAST(id) FIRE("UNIT_SPELLCAST_SUCCEEDED", "player", "cast-guid", id) end

-- a seal as the game does it. order "cast_first" (the cast event, then the aura) or "aura_first"; refresh = "update" (the same aura gets new
-- time) or "replace" (the old aura goes, a new one comes); the other seal is removed. Returns the aura.
function PL_CAST_SEAL(key, o)
  o = o or {}
  local id = SEAL_IDS[key]
  local old
  for _, a in ipairs(AURAS) do if a.name and a.name:find("^Seal of") and live(a) then old = a end end
  local same = old and old.id == id
  local a
  if same and (o.refresh or "update") == "update" then
    if o.order == "aura_first" then PL_UPDATE(old, { restart = true }); PL_CAST(id) else PL_CAST(id); PL_UPDATE(old, { restart = true }) end
    return old
  end
  if o.order == "aura_first" then
    if old then PL_REMOVE(old) end
    a = PL_AURA(id, { dur = o.dur or 30 }); PL_CAST(id)
  else
    PL_CAST(id)
    if old then PL_REMOVE(old) end
    a = PL_AURA(id, { dur = o.dur or 30 })
  end
  return a
end

-- the time: the buffs that run out go with the game's event, then the addon's timers and its clock
function PL_STEP(dt)
  NOW = NOW + dt
  for i = #AURAS, 1, -1 do
    local a = AURAS[i]
    if a.dur ~= 0 and a.start + a.dur <= now() then table.remove(AURAS, i); FIRE("UNIT_AURA", "player", { removedAuraInstanceIDs = { a.iid } }) end
  end
  local t = TIMERS; TIMERS = {}
  for _, fn in ipairs(t) do fn() end
  TICKERS_RUN()
  UPDATES_RUN(dt)
end
function PL_RUN(seconds, dt)
  dt = dt or 0.1
  local n = math.floor(seconds / dt + 0.5)
  for i = 1, n do PL_STEP(dt) end
end

-- combat: the hidden fields come and go with it
function PCOMBAT(on)
  RESTRICTED = on and RESTRICT_IN_COMBAT
  IN_COMBAT = on
  for _, f in ipairs(ALL) do if f._driver == "[combat] hide; show" then f._shown = not on end end
  FIRE(on and "PLAYER_REGEN_DISABLED" or "PLAYER_REGEN_ENABLED")
end
RESTRICT_IN_COMBAT = true
function UnitAffectingCombat() return IN_COMBAT == true end
function RegisterStateDriver(frame, state, cond)
  frame._driver = (state == "visibility") and cond or nil
  if frame._driver == "[combat] hide; show" then frame._shown = not IN_COMBAT end
end

---------------------------------------------------------------- the target
TARGET = { exists = false, attackable = true, dead = false, hp = 100, max = 100 }
HEALTH_SECRET = false
PERCENT_PLAIN = false
function SET_TARGET(hp, o)
  o = o or {}
  TARGET.exists = true
  TARGET.hp, TARGET.max = hp, o.max or 100
  TARGET.attackable = (o.attackable ~= false)
  TARGET.dead = (o.dead == true)
  FIRE("PLAYER_TARGET_CHANGED")
end
function SET_TARGET_HP(hp) TARGET.hp = hp; FIRE("UNIT_HEALTH", "target") end
function CLEAR_TARGET() TARGET.exists = false; FIRE("PLAYER_TARGET_CHANGED") end
function UnitExists(u) if u == "target" then return TARGET.exists end return u == "player" end
function UnitCanAttack(a, b) return b == "target" and TARGET.exists and TARGET.attackable end
function UnitIsDead(u) return u == "target" and TARGET.exists and TARGET.dead end
function UnitHealth(u) if HEALTH_SECRET then return SECRET(TARGET.hp) end return TARGET.hp end
function UnitHealthMax(u) return TARGET.max end
function UnitHealthPercent(unit, usePredicted, curve)
  local f = TARGET.hp / TARGET.max
  local v = curve and curve:Evaluate(f) or f
  if HEALTH_SECRET and not PERCENT_PLAIN then return SECRET(v) end
  return v
end
function KNOB_NO_HEALTH_PERCENT() UnitHealthPercent = nil end

---------------------------------------------------------------- the swing
Enum = Enum or {}
Enum.PlayerSwingType = { MainHand = 0, OffHand = 1, Ranged = 2 }
WEAPON_SPEED = "Speed"
WEAPON = { id = 12345, speed = 3.6 }          -- what is in the main hand (id nil: nothing), its speed as printed on it
HASTE = 0                                     -- melee haste in percent
SPEED_PLAIN = false                           -- true: the game tells the attack speed in a fight too
TOOLTIP_WORKS, TOOLTIP_SECRET, TOOLTIP_COMMA = true, false, false
local function attackSpeed() return WEAPON.speed / (1 + HASTE / 100) end
function UnitAttackSpeed(unit)
  local v = attackSpeed()
  if RESTRICTED and not SPEED_PLAIN then return SECRET(v) end
  return v
end
function KNOB_NO_ATTACK_SPEED() UnitAttackSpeed = nil end
function GetInventoryItemID(unit, slot) if unit == "player" and slot == 16 then return WEAPON.id end end
function GetMeleeHaste() return HASTE end
C_TooltipInfo = {
  GetInventoryItem = function(unit, slot)
    if not TOOLTIP_WORKS or unit ~= "player" or slot ~= 16 or not WEAPON.id then return nil end
    local sp = string.format("%.2f", WEAPON.speed)
    if TOOLTIP_COMMA then sp = sp:gsub("%.", ",") end
    local function t(x) if TOOLTIP_SECRET then return SECRET(x) end return x end
    return { lines = { { leftText = t("Mace of Test") }, { leftText = t("Two-Hand"), rightText = t("Mace") },
                       { leftText = t("180 - 270 Damage"), rightText = t(WEAPON_SPEED .. " " .. sp) }, { leftText = t("(62.5 damage per second)") } } }
  end,
}
UNKNOWN_EVENTS = {}
do
  local FM = getmetatable(UIParent).__index
  local base = FM.RegisterEvent
  function FM:RegisterEvent(e)
    if UNKNOWN_EVENTS[e] then error('Frame:RegisterEvent(): Attempt to register unknown event "' .. e .. '"', 2) end
    return base(self, e)
  end
end
function SEND(e, ...)                          -- an event, to the frames that registered for it
  for i = LIB_N0 + 1, #ALL do
    local f = ALL[i]
    if f._ev and f._ev[e] and f._scripts and f._scripts.OnEvent then f:Fire("OnEvent", e, ...) end
  end
end
function PL_SWING(len, hand) SEND("PLAYER_SWING", len, hand or 0) end
function UPDATES_RUN(dt)                       -- the OnUpdate of the addon's own frames that are on screen
  for i = LIB_N0 + 1, #ALL do
    local f = ALL[i]
    if f._name and f._name:find("^PaladinSeals") and f._scripts and f._scripts.OnUpdate and f:IsVisible() then f._scripts.OnUpdate(f, dt) end
  end
end

---------------------------------------------------------------- cooldown frames: what they were told to draw
local Frame = getmetatable(UIParent)
function Frame:SetCooldown(s, d) self._cd = { start = s, dur = d }; self._cdObj = nil; self._cdCalls = (self._cdCalls or 0) + 1 end
function Frame:SetCooldownFromDurationObject(o) if o == nil then error("no duration object") end self._cdObj = o; self._cd = nil; self._objCalls = (self._objCalls or 0) + 1 end
function Frame:Clear() self._cd = nil; self._cdObj = nil end
function Frame:SetSwipeTexture(t) self._swipeTex = t end
function Frame:SetSwipeColor(r, g, b, a) self._swipeColor = { r, g, b, a } end
function Frame:SetReverse(v) self._reverse = v end
function Frame:SetDrawEdge(v) self._drawEdge = v end
function Frame:SetDrawBling(v) self._drawBling = v end
function Frame:SetDrawSwipe(v) self._drawSwipe = v end
function Frame:SetHideCountdownNumbers(v) self._hideNumbers = v end
do                                                                -- (remember whether a frame takes the mouse)
  local base = Frame.EnableMouse
  function Frame:EnableMouse(on) self._mouse = (on ~= false); return base(self, on) end
end

---------------------------------------------------------------- what the gauges show, as plain values
local function plain(v) if issecretvalue(v) then return REAL(v) end return v end
local function fsText(fs) if fs._textHidden then return REAL(fs._text) end return fs._text end
local function alphaOf(o) return o._alpha or 1 end
local function ringOf(g)
  local cd = g.cd
  if cd._cd then return { mode = "time", left = cd._cd.start + cd._cd.dur - NOW, total = cd._cd.dur } end
  if cd._cdObj then return { mode = "obj", left = REAL_REMAINING(cd._cdObj), total = cd._cdObj.dur } end
  return { mode = "none" }
end
local function gview(g)
  if not g then return nil end
  return {
    shown = g.f._shown ~= false, icon = g.icon._file, desat = g.icon._desat or false, iconAlpha = alphaOf(g.icon),
    ring = ringOf(g), full = g.full._shown ~= false, color = g.color,
    num = fsText(g.num), stack = fsText(g.stack), label = fsText(g.label),
    warn = g.warnF._alphaHidden and REAL(g.warnF._alpha) or alphaOf(g.warnF), warnHidden = g.warnF._alphaHidden and true or false,
    alpha = g.f._alphaHidden and REAL(g.f._alpha) or alphaOf(g.f), alphaHidden = g.f._alphaHidden and true or false,
  }
end
function SVIEW()
  local b = PaladinSealsSwing
  local pt = b._points[1]
  local h = PaladinSeals.Swing.handle
  return {
    shown = b._shown ~= false, fillW = b.fill._w, fillShown = b.fill._shown ~= false, sparkShown = b.spark._shown ~= false,
    text = fsText(b.text), w = b._w, h = b._h, scale = b._scale or 1, color = b.fill._color,
    point = pt and { point = pt.point, rel = (pt.rel == UIParent) and "UIParent" or (pt.rel and pt.rel._name), relPoint = pt.relPoint, x = pt.x, y = pt.y } or nil,
    handle = h._shown ~= false, handleMouse = h._mouse and true or false, listens = LISTENS("PLAYER_SWING"),
  }
end
function PVIEW()
  local P = PaladinSeals
  local v = { hud = PaladinSealsHUD._shown ~= false, seal = gview(P.gauges.seal), spec = gview(P.gauges.spec), hammer = gview(P.gauges.hammer), guess = gview(P.gauges.guess),
              hammerState = P.S.hammer, buttons = {}, remShown = PaladinSealsReminders._shown ~= false }
  for i = 1, 8 do
    local b = _G["PaladinSealsReminder" .. i]
    if not b then break end
    if b._shown ~= false then v.buttons[#v.buttons + 1] = { spell = b:GetAttribute("spell"), icon = b.icon._file, i = i, title = b.title } end
  end
  return v
end
'''


def build(klass='PALADIN', saved='nil', world_extra='', learn=True, style='miami'):
    sim = sw_sim.build(style)
    sim.run("CLASSFILE = '%s'; CLASSNAME = '%s'" % (klass, klass.capitalize()))
    sim.run(PRELUDE)
    secure_sim.install(sim)
    sim.run(WORLD)
    # (the paladin's spellbook: every seal, Holy Shield, Hammer of Wrath, the blessings and auras he is likely to have, Righteous Fury; no Vengeance yet)
    if learn:
        sim.run("""
          LEARN({ 20154, 20375, 21082, 20165, 20166, 20164, 20925, 24275, 19740, 20217, 19742, 1038, 7294, 465, 20218, 25780 })
          KNOWN[20218] = nil
        """)
    if world_extra:
        sim.run(world_extra)
    sim.run("PaladinSealsDB = %s" % saved)
    sim.load(ROOT + '/PaladinSeals/PaladinSeals.lua')
    sim.load(ROOT + '/PaladinSeals/PaladinSealsUI.lua')
    sim.load(ROOT + '/PaladinSeals/PaladinSealsSwing.lua')
    sim.run("FIRE('PLAYER_LOGIN'); FIRE('PLAYER_ENTERING_WORLD'); PL_RUN(0.5)")
    return sim


def view(sim):
    return tolua(sim.run("return PVIEW()"))


def violations(sim):
    return tolua(sim.run("return VIOLATIONS")) or []


def chat(sim):
    return tolua(sim.run("return CHAT")) or []
