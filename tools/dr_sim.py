"""A game for Warlock Drain: a warlock with a demon, enemies, friendly units, hidden health, a combat switch and the game's macro rules.

  * units: target / mouseover / pet / player are records (an enemy with health, your own demon, a friendly unit that may be in your group).
    UnitExists, UnitIsDead, UnitIsUnit, UnitCanAttack, UnitCanAssist, UnitHealth, UnitHealthMax and UnitHealthPercent answer from them.
  * health can be hidden ("secret"): UnitHealth / UnitHealthMax / UnitHealthPercent then answer with a hidden value that can not be
    compared, added, joined or turned into text. Every attempt to do that is counted in SECRET_MISUSE (also when the addon catches the
    error), and a hidden answer to a curve goes only into the alpha of a frame.
  * UnitHealthPercent(unit, usePredicted, curve) evaluates a curve at the real health share and answers with a hidden number.
  * SecureCmdOptionParse(text) and RUNMACRO(text) are the game's macro rules for the conditions this addon uses: @unit, harm, help, dead,
    nodead, exists, party, raid, channeling[:spell], nochanneling[:spell], mod:shift, with the no- forms; "/cast [conditions] spell" and
    "/stopmacro [conditions]". RUNMACRO answers with the casts the game was asked for (ATTEMPTS: spell and unit) and whether the game
    would accept each one (Drain Life and Drain Soul need an enemy, Health Funnel needs your own demon, one cast per press).
  * PRESS(frame, button, prefix) is a click or key press on a secure button: the attribute lookup of the game (modifier prefix, button
    number), then RUNMACRO on the macro text it finds.
  * BARPRESS(name) is a press on an action bar button that holds the macro of that name. A "/click Name" in a macro that reaches a button
    which runs a macro does nothing (MACRO_CHAIN = false, the rule of WoW Forever): that is what version 1.0.x of the addon made, and what
    the player saw ("nothing happens"). EditMacro refuses in combat and a macro of more than 255 characters; both say UPDATE_MACROS.

    from dr_sim import build
    sim = build()           # a warlock who knows the three spells, logged in
Used by tests_drain.py.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wowsim import *
import sw_sim
import secure_sim

WORLD = r'''
---------------------------------------------------------------- hidden values
local SECRETS = setmetatable({}, { __mode = "k" })
SECRET_MISUSE = 0
local function deny(what) return function() SECRET_MISUSE = SECRET_MISUSE + 1; error("attempt to " .. what .. " a secret value", 2) end end
local SMT = {
  __add = deny("do arithmetic on"), __sub = deny("do arithmetic on"), __mul = deny("do arithmetic on"), __div = deny("do arithmetic on"),
  __mod = deny("do arithmetic on"), __pow = deny("do arithmetic on"), __unm = deny("do arithmetic on"), __concat = deny("concatenate"),
  __len = deny("get the length of"), __lt = deny("compare"), __le = deny("compare"), __tostring = deny("convert to a string"),
  __call = deny("call"), __index = deny("index"), __newindex = deny("index"),
}
function SECRET(v) local s = setmetatable({}, SMT); SECRETS[s] = { v = v }; return s end
function REAL(s) local e = SECRETS[s]; if e then return e.v end return s end
function issecretvalue(v) return SECRETS[v] ~= nil end

local Frame = getmetatable(UIParent)
local Region = getmetatable(Frame).__index
ALPHA_IGNORES_SECRET = false
function Region:SetAlpha(a)
  if SECRETS[a] then
    if ALPHA_IGNORES_SECRET then return end
    self._alpha = SECRETS[a].v; self._alphaHidden = true
  else self._alpha = a; self._alphaHidden = nil end
end
function Region:GetAlpha() if self._alphaHidden then return SECRET(self._alpha) end return self._alpha or 1 end
function REALALPHA(f) return f._alpha or 1 end

---------------------------------------------------------------- curves
Enum = Enum or {}
Enum.LuaCurveType = { Linear = 0, Cosine = 1, Step = 2 }
local Curve = {}; Curve.__index = Curve
function Curve:SetType(t) self.type = t end
function Curve:AddPoint(x, y)
  if type(x) ~= "number" or type(y) ~= "number" then error("curve points are numbers") end
  self.pts[#self.pts + 1] = { x = x, y = y }
  table.sort(self.pts, function(a, b) return a.x < b.x end)
end
function Curve:Evaluate(x)
  local p = self.pts
  if #p == 0 then return 0 end
  if x <= p[1].x then return p[1].y end
  if x >= p[#p].x then return p[#p].y end
  for i = 1, #p - 1 do
    if x >= p[i].x and x < p[i + 1].x then
      if self.type == Enum.LuaCurveType.Step then return p[i].y end
      local t = (x - p[i].x) / (p[i + 1].x - p[i].x)
      return p[i].y + (p[i + 1].y - p[i].y) * t
    end
  end
end
CURVES_MADE = 0
ALLCURVES = {}
C_CurveUtil = { CreateCurve = function() CURVES_MADE = CURVES_MADE + 1; local c = setmetatable({ pts = {}, type = Enum.LuaCurveType.Linear }, Curve); ALLCURVES[#ALLCURVES + 1] = c; return c end }
function CURVE_MIN_POINTS() local m = 99; for _, c in ipairs(ALLCURVES) do m = math.min(m, #c.pts) end return m end
CurveConstants = { ScaleTo100 = C_CurveUtil.CreateCurve() }
CurveConstants.ScaleTo100:AddPoint(0, 0); CurveConstants.ScaleTo100:AddPoint(1, 100)
CURVES_MADE = 0

---------------------------------------------------------------- units
WORLD = { target = nil, mouseover = nil, pet = nil, channel = nil, mods = {}, guard_checks = 0 }
PLAYER = { kind = "player", name = "me", hp = 3000, max = 3000 }
function ENEMY(hp, max) return { kind = "enemy", hp = hp, max = max or 1000 } end
function FRIEND(party) return { kind = "friend", hp = 800, max = 1000, party = party and true or false } end
function PETREC(hp, max) return { kind = "pet", hp = hp or 400, max = max or 400 } end
local function U(tok)
  if tok == "player" then return PLAYER end
  if tok == "pet" or tok == "target" or tok == "mouseover" then return WORLD[tok] end
end
HEALTH_HIDDEN = false             -- true: the health of every unit is hidden from the addon
PERCENT_HIDDEN = nil              -- nil: follows HEALTH_HIDDEN
UNITHEALTH_NIL = false            -- true: UnitHealth answers nothing at all
function UnitExists(t) return U(t) ~= nil end
function UnitIsDead(t) local u = U(t); return (u and u.dead) and true or false end
function UnitIsUnit(a, b) local x, y = U(a), U(b); return x ~= nil and x == y end
function UnitCanAttack(a, b) local u = U(b); return u ~= nil and u.kind == "enemy" end
function UnitCanAssist(a, b) local u = U(b); return u ~= nil and u.kind ~= "enemy" end
function UnitHealth(t)
  local u = U(t); if not u or UNITHEALTH_NIL then return nil end
  if HEALTH_HIDDEN then return SECRET(u.hp) end
  return u.hp
end
function UnitHealthMax(t)
  local u = U(t); if not u or UNITHEALTH_NIL then return nil end
  if HEALTH_HIDDEN then return SECRET(u.max) end
  return u.max
end
PERCENT_ASKS, CURVE_ASKS = 0, 0                   -- (CURVE_ASKS: the questions that hand over a curve of the addon, not the game's own ScaleTo100)
function UnitHealthPercent(unit, usePredicted, curve)
  PERCENT_ASKS = PERCENT_ASKS + 1
  if curve and curve ~= CurveConstants.ScaleTo100 then CURVE_ASKS = CURVE_ASKS + 1 end
  local u = U(unit)
  if not u then return nil end
  if usePredicted ~= false and usePredicted ~= true and usePredicted ~= nil then error("bad argument #2: a boolean is expected") end
  local f = u.hp / u.max
  local v = curve and curve:Evaluate(f) or f
  local hidden = PERCENT_HIDDEN; if hidden == nil then hidden = HEALTH_HIDDEN end
  if hidden then return SECRET(v) end
  return v
end

---------------------------------------------------------------- spells
-- the three drains, then the curses of WoW Forever (Curse of Agony / Doom are Banes there; Curse of Shadow is gone) and Corruption
NAMES = { life = "Drain Life", soul = "Drain Soul", funnel = "Health Funnel",
          agony = "Bane of Agony", weakness = "Curse of Weakness", recklessness = "Curse of Recklessness", elements = "Curse of the Elements",
          tongues = "Curse of Tongues", doom = "Bane of Doom", exhaustion = "Curse of Exhaustion", havoc = "Bane of Havoc", corruption = "Corruption" }
local RANKS = { life = { 689, 699, 709, 7651, 11699, 11700 }, soul = { 1120, 8288, 8289, 11675 }, funnel = { 755, 3698, 3699, 3700, 11693, 11694, 11695 },
                agony = { 980, 1014, 6217, 11711, 11712, 11713 }, weakness = { 702, 1108, 6205, 7646, 11707, 11708 }, recklessness = { 704, 7658, 7659, 11717 },
                elements = { 1490, 11721, 11722 }, tongues = { 1714, 11719 }, doom = { 603 }, exhaustion = { 18223 }, havoc = { 700100 },
                corruption = { 172, 6222, 6223, 7648, 11671, 11672, 25311 } }
KNOWN = { life = true, soul = true, funnel = true,                   -- which spells the warlock has learned (every rank id counts)
          agony = true, weakness = true, recklessness = true, elements = true, tongues = true, doom = true, exhaustion = true, havoc = true, corruption = true }
KNOWN_RANK = nil                                                     -- { life = 11700 }: only that id is in the spellbook
NEWID = {}                                                           -- { elements = 700001 }: the warlock knows that spell under an id that no list of the addon has (a new rank): only its name finds it
local function keyOf(id)
  for k, ids in pairs(RANKS) do for _, i in ipairs(ids) do if i == id then return k end end end
  for k, n in pairs(NEWID) do if n == id then return k end end
end
local function known(id)
  local k = keyOf(id)
  if not k or not KNOWN[k] then return false end
  if NEWID[k] then return id == NEWID[k] end
  if KNOWN_RANK and KNOWN_RANK[k] then return KNOWN_RANK[k] == id end
  return true
end
function IsPlayerSpell(id) return known(id) end
C_SpellBook = { IsSpellKnown = function(id) return false end }
function IsSpellKnown(id) return false end
local function info(id, name) return { name = name, spellID = id, iconID = 100000 + id } end
C_Spell = {
  GetSpellInfo = function(x)
    if type(x) == "number" then local k = keyOf(x); if k then return info(x, NAMES[k]) end return nil end
    for k, n in pairs(NAMES) do
      if n == x and KNOWN[k] then
        local id = NEWID[k] or (KNOWN_RANK and KNOWN_RANK[k]) or RANKS[k][1]
        return info(id, n)
      end
    end
    return nil
  end,
  GetSpellTexture = function(id) return "Interface\\Icons\\spell" .. id end,
}
STANDARD_TEXT_FONT = "Fonts\\FRIZQT__.TTF"

---------------------------------------------------------------- the game's macro rules
PET_COUNTS_AS_PARTY = false       -- true: the game counts your demon as a member of your group when you are in one
NO_PARTY_COND = false             -- true: the game does not know the conditions party / raid
UNKNOWN_COND = {}
local function cond(c, unit)
  local neg, name, arg = false, c:match("^(%a+):?(.*)$")
  if not name then return nil end
  local base = name
  if base:sub(1, 2) == "no" then neg = true; base = base:sub(3) end
  local u = U(unit)
  local r
  if base == "dead" then r = (u ~= nil and u.dead == true)
  elseif base == "harm" then r = UnitCanAttack("player", unit)
  elseif base == "help" then r = UnitCanAssist("player", unit)
  elseif base == "exists" then r = (u ~= nil)
  elseif base == "party" or base == "raid" then
    if NO_PARTY_COND then UNKNOWN_COND[base] = true; return nil end
    r = (u ~= nil) and ((u.party == true and base == "party") or (u.kind == "pet" and PET_COUNTS_AS_PARTY and base == "party")) or false
  elseif base == "channeling" then
    if arg ~= "" then r = (WORLD.channel == arg) else r = (WORLD.channel ~= nil) end
  elseif base == "mod" then r = (WORLD.mods[arg] == true)
  else UNKNOWN_COND[base] = true; return nil end
  if neg then return not r end
  return r and true or false
end
local function parse(s)
  for clause in (s .. ";"):gmatch("([^;]*);") do
    local rest = clause:gsub("^%s+", "")
    local groups = {}
    while rest:sub(1, 1) == "[" do
      local g, after = rest:match("^%[([^%]]*)%](.*)$")
      if not g then break end
      groups[#groups + 1] = g; rest = after
    end
    rest = rest:gsub("^%s+", ""):gsub("%s+$", "")
    if #groups == 0 then
      if rest ~= "" then return rest end
    else
      for _, g in ipairs(groups) do
        local unit, ok, bad = nil, true, false
        local list = {}
        for c in (g .. ","):gmatch("%s*([^,]*),") do list[#list + 1] = c end
        for _, c in ipairs(list) do
          local at = c:match("^@(%a+)$") or c:match("^target=(%a+)$")
          if at then unit = at end
        end
        for _, c in ipairs(list) do
          if c ~= "" and not (c:match("^@") or c:match("^target=")) then
            local r = cond(c, unit or "target")
            if r == nil then bad = true; break end
            if not r then ok = false; break end
          end
        end
        if ok and not bad then return rest, unit end
      end
    end
  end
  return nil
end

SecureCmdOptionParse = parse
ATTEMPTS = {}                     -- every cast the game was asked for: { spell, unit, ok, why }
MACRO_CHAIN = false               -- true: a macro may click a button that runs a macro (the game does not allow it: such a /click does nothing, without a word)
CHAIN_BLOCKED = 0                 -- how many /click lines the game dropped for that reason
local function validate(spell, unit)
  local u = U(unit or "target")
  local key
  for k, n in pairs(NAMES) do if n == spell then key = k end end
  if not key or not KNOWN[key] then return false, "spell not learned" end
  if not u then return false, "no target" end
  if u.dead then return false, "dead" end
  if key == "funnel" then if u ~= WORLD.pet then return false, "invalid target" end
  else if u.kind ~= "enemy" then return false, "invalid target" end end
  return true
end
function RUNMACRO(text)
  local mine, busy, channel = {}, false, nil
  for line in (text .. "\n"):gmatch("([^\n]*)\n") do
    local cmd, rest = line:match("^/(%a+)%s*(.*)$")
    if cmd == "cast" then
      local spell, unit = parse(rest)
      if spell and spell ~= "" then
        local ok, why = validate(spell, unit)
        if ok and busy then ok, why = false, "not ready" end
        local a = { spell = spell, unit = unit or "target", ok = ok, why = why }
        mine[#mine + 1] = a; ATTEMPTS[#ATTEMPTS + 1] = a
        if ok then busy = true; channel = spell end
      end
    elseif cmd == "stopmacro" then
      if parse(rest) then break end
    elseif cmd == "click" then                      -- /click Name [MouseButton [Down]]: one click; Down >= 1 is a press, anything else a release
      local name, btn, down = rest:match("^(%S+)%s*(%S*)%s*(%S*)")
      local f = name and _G[name]
      if f then
        local n = #RAN
        SCLICKDIR(f, btn ~= "" and btn or "LeftButton", (tonumber(down) or 0) >= 1)
        if #RAN > n then
          if MACRO_CHAIN then for _, a in ipairs(RUNMACRO(RAN[#RAN].text)) do mine[#mine + 1] = a end
          else RAN[#RAN] = nil; CHAIN_BLOCKED = CHAIN_BLOCKED + 1 end       -- (WoW Forever, like the game since 11.0: a macro can not run another macro through /click)
        end
      end
    end
  end
  if channel then WORLD.channel = channel end
  return mine
end
-- a click or key press on a secure button; answers the casts the game was asked for (nil when the button did nothing)
function PRESS(frame, button, prefix)                  -- a key press on the button (a key binding clicks a hidden button too)
  local n = #RAN
  SKEY(frame, button or "LeftButton", prefix)
  if #RAN > n then return RUNMACRO(RAN[#RAN].text) end
  return nil
end

---------------------------------------------------------------- macros, the world's events
MACROS = {}
function GetMacroIndexByName(n) for i, m in ipairs(MACROS) do if m.name == n then return i end end return 0 end
function GetNumMacros() return 0, #MACROS end
EDITS = 0                                           -- how many times the addon wrote a macro (EditMacro / CreateMacro)
COMBAT_EDITS = 0                                    -- how many times a macro was written in combat (the game refuses; that is a mistake of the addon)
MACRO_EVENTS = true                                 -- the game says UPDATE_MACROS while a macro is made or edited
function CreateMacro(n, icon, body, perChar)
  if #body > 255 then error("macro too long") end
  if #n > 16 then error("macro name too long") end
  if #MACROS >= (MAX_MACROS or 138) then error("no free macro slot") end
  MACROS[#MACROS + 1] = { name = n, body = body, perChar = perChar }
  EDITS = EDITS + 1
  if MACRO_EVENTS then FIRE("UPDATE_MACROS") end
  return #MACROS
end
function EditMacro(i, n, icon, body)
  if IN_COMBAT then COMBAT_EDITS = COMBAT_EDITS + 1; error("EditMacro: not in combat") end
  if #body > 255 then error("macro too long") end
  MACROS[i].body = body
  EDITS = EDITS + 1
  if MACRO_EVENTS then FIRE("UPDATE_MACROS") end
end
function GetMacroInfo(i) local m = MACROS[i]; if m then return m.name, "Interface\\Icons\\INV_Misc_QuestionMark", m.body end end
function GetMacroBody(i) local m = MACROS[i]; return m and m.body end
CVARS = { ActionButtonUseKeyDown = "1" }            -- WoW Forever: cast on key press is locked on
function GetCVar(n) return CVARS[n] end
function GetCVarBool(n) local v = CVARS[n]; if v == nil then return nil end return v == "1" or v == 1 or v == true end
function SetCVar(n, v) CVARS[n] = tostring(v) end
function BARPRESS(name)                             -- a press on an action bar button that holds the macro of that name: "Drain Life@target", "" or "<nothing>"
  local i = GetMacroIndexByName(name)
  if i == 0 then return "<missing>" end
  local n = #RAN
  local r = RUNMACRO(MACROS[i].body)
  if #r == 0 and #RAN == n then return "<nothing>" end
  return SPELLED(r)
end

function SETTARGET(rec) WORLD.target = rec; FIRE("PLAYER_TARGET_CHANGED") end
function HOVER(rec) WORLD.mouseover = rec; FIRE("UPDATE_MOUSEOVER_UNIT") end
function SETPET(rec) WORLD.pet = rec; FIRE("UNIT_PET", "player") end
function SETHP(rec, hp)                             -- the health moves; the events say it for the tokens that hold the unit
  rec.hp = hp
  if WORLD.target == rec then FIRE("UNIT_HEALTH", "target") end
  if WORLD.mouseover == rec then FIRE("UNIT_HEALTH", "mouseover") end
end
function ONUPDATE(dt, n)                            -- the addon's own frames only (made after DR_N0)
  for _ = 1, n or 1 do
    for i = DR_N0 + 1, #ALL do local f = ALL[i]; if f._scripts and f._scripts.OnUpdate then f._scripts.OnUpdate(f, dt) end end
  end
end
function PRESSED(frame, button, prefix)                -- what a press casts, as text: "Drain Life@target", "" (a macro that casts nothing) or "<nothing>" (the button did not act)
  local r = PRESS(frame, button, prefix)
  if r == nil then return "<nothing>" end
  return SPELLED(r)
end
function ENDCHANNEL() WORLD.channel = nil end
function SLASH(msg) SlashCmdList.WARLOCKDRAIN(msg) end
function SPELLED(a) local out = {}; for _, x in ipairs(a or {}) do out[#out + 1] = x.spell .. "@" .. x.unit .. (x.ok and "" or ("!" .. tostring(x.why))) end return table.concat(out, ",") end
'''


def build(style='miami', saved='nil', world_extra='', klass='WARLOCK', login=True, load=True, db='', pet=True):
    sim = sw_sim.build(style, db)
    if klass:
        sim.run("CLASSFILE = '%s'; CLASSNAME = '%s'" % (klass, klass.capitalize()))
    else:
        sim.run("CLASSFILE = nil; CLASSNAME = nil")
    secure_sim.install(sim)
    sim.run(WORLD)
    if world_extra:
        sim.run(world_extra)
    if pet:
        sim.run("WORLD.pet = PETREC()")
    sim.run("WarlockDrainDB = %s" % saved)
    sim.run("DR_N0 = #ALL")
    if load:
        sim.load(ROOT + '/WarlockDrain/WarlockDrain.lua')
        if login:
            sim.run("FIRE('PLAYER_LOGIN'); TICK()")
    return sim


def val(sim, expr):
    return tolua(sim.run("return " + expr))
