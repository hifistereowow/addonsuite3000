"""A game for Mana Gems where the player's mana is hidden, like in WoW Forever.

  * UnitPower gives a hidden ("secret") value: it can not be compared, added, joined or turned into a string; it only goes into widgets
    (a frame's alpha, a text, a status bar). A test that touches one the wrong way gets a Lua error, like the game would give.
  * UnitPowerPercent(unit, power, false, curve) evaluates the curve at the real mana share and answers with a hidden number.
  * C_Spell.IsSpellUsable answers per spell: plain, hidden, nothing at all, or "blocked" (usable = false for another reason).
  * the secure button: every protected call on it during combat is written to VIOLATIONS.

    from gems_sim import build, view
    sim = build()                      # logged in, 2000 / 4000 mana, Ruby / Citrine / Jade / Agate missing
    sim.run("SETMANA(950)")            # moves the mana, sends the events, lets the timers run
    view(sim)                          # what the button shows

Used by tests_gems.py and gems_preview.py.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wowsim import *
import sw_sim

WORLD = r'''
---------------------------------------------------------------- hidden values
local SECRETS = setmetatable({}, { __mode = "k" })
local function deny(what) return function() error("attempt to " .. what .. " a secret value", 2) end end
local SMT = {
  __add = deny("do arithmetic on"), __sub = deny("do arithmetic on"), __mul = deny("do arithmetic on"), __div = deny("do arithmetic on"),
  __mod = deny("do arithmetic on"), __pow = deny("do arithmetic on"), __unm = deny("do arithmetic on"), __concat = deny("concatenate"),
  __len = deny("get the length of"), __lt = deny("compare"), __le = deny("compare"), __tostring = deny("convert to a string"),
  __call = deny("call"), __index = deny("index"), __newindex = deny("index"),
}
function SECRET(v) local s = setmetatable({}, SMT); SECRETS[s] = { v = v }; return s end
function REAL(s) local e = SECRETS[s]; if e then return e.v end return s end
function issecretvalue(v) return SECRETS[v] ~= nil end

local sformat = string.format
string.format = function(fmt, ...)                    -- a hidden number in, a hidden text out
  local n, hidden = select("#", ...), false
  local args = { ... }
  for i = 1, n do if SECRETS[args[i]] then args[i] = SECRETS[args[i]].v; hidden = true end end
  local out = sformat(fmt, unpack(args, 1, n))
  if hidden then return SECRET(out) end
  return out
end

---------------------------------------------------------------- widgets that take hidden values
local Frame = getmetatable(UIParent)
local Region = getmetatable(Frame).__index
local FS = getmetatable(UIParent:CreateFontString(nil, "OVERLAY"))
local function plainStrip(s) return (tostring(s or ""):gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")) end
function Region:SetAlpha(a)
  if SECRETS[a] then self._alpha = SECRETS[a].v; self._alphaHidden = true else self._alpha = a; self._alphaHidden = nil end
end
function FS:SetText(s)
  if SECRETS[s] then self._text = SECRETS[s].v; self._textHidden = true
  else self._text = (s == nil) and "" or tostring(s); self._textHidden = nil end
end
NO_FORMATTED = false              -- true: SetFormattedText refuses (the text is made with string.format instead)
function FS:SetFormattedText(fmt, ...) if NO_FORMATTED then error('SetFormattedText: not with hidden values') end self:SetText(string.format(fmt, ...)) end
function FS:GetText() if self._textHidden then return SECRET(self._text) end return self._text end
function FS:GetStringWidth()
  local w = PY_MEASURE(plainStrip(self._text), self._size or 12, self._flags or "")
  if self._textHidden then return SECRET(w) end
  return w
end
function FS:_w_()                                      -- the game's own layout can measure a hidden text; the addon can not
  if self._w and self._w > 0 then return self._w end
  return PY_MEASURE(plainStrip(self._text), self._size or 12, self._flags or "")
end
function Frame:SetValue(v) if SECRETS[v] then self._value = SECRETS[v].v; self._valueHidden = true else self._value = v; self._valueHidden = nil end end
function Frame:GetValue() if self._valueHidden then return SECRET(self._value) end return self._value or 0 end
function Frame:SetMinMaxValues(a, b) self._min, self._max = REAL(a), REAL(b) end

-- the secure button: protected calls in combat are written down
VIOLATIONS = {}
for _, name in ipairs({ "SetAttribute", "SetScale" }) do
  local orig = Frame[name]
  Frame[name] = function(self, ...) if IN_COMBAT and self._name == "MageGemsButton" then VIOLATIONS[#VIOLATIONS + 1] = name end return orig(self, ...) end
end
for _, name in ipairs({ "Show", "Hide", "SetShown", "SetPoint", "ClearAllPoints" }) do
  local orig = Region[name]
  Region[name] = function(self, ...) if IN_COMBAT and self._name == "MageGemsButton" then VIOLATIONS[#VIOLATIONS + 1] = name end return orig(self, ...) end
end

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
C_CurveUtil = { CreateCurve = function() CURVES_MADE = CURVES_MADE + 1; return setmetatable({ pts = {}, type = Enum.LuaCurveType.Linear }, Curve) end }
CurveConstants = { ScaleTo100 = C_CurveUtil.CreateCurve() }
CurveConstants.ScaleTo100:AddPoint(0, 0); CurveConstants.ScaleTo100:AddPoint(1, 100)
CURVES_MADE = 0

---------------------------------------------------------------- the player's mana
MANA_NOW, MANA_MAX = 2000, 4000
SECRET_MANA = true                -- false: the game hands out the number (older clients)
FORM1, FORM2 = true, false        -- which argument orders UnitPowerPercent takes: (unit, power, false, curve) / (unit, power, curve)
PERCENT_PLAIN = false             -- true: the answer to a curve is a plain number
ASKS = 0
function UnitPower(unit, p) if SECRET_MANA then return SECRET(MANA_NOW) end return MANA_NOW end
function UnitPowerMax() return MANA_MAX end
function UnitPowerPercent(unit, power, a, b)
  ASKS = ASKS + 1
  local curve
  if a == false or a == true then
    if not FORM1 then error("bad argument") end
    curve = b
  elseif type(a) == "table" then
    if not FORM2 then error("bad argument") end
    curve = a
  end
  local f = MANA_NOW / MANA_MAX
  local v = curve and curve:Evaluate(f) or f
  if SECRET_MANA and not PERCENT_PLAIN then return SECRET(v) end
  return v
end

---------------------------------------------------------------- spells
COST = { [27101] = 1100, [10054] = 900, [10053] = 700, [3552] = 500, [759] = 300 }          -- (test numbers, not the real costs)
KNOWN = { [10054] = true, [10053] = true, [3552] = true, [759] = true }
ITEMS = {}
USABLE = "plain"                  -- the game's answer to "can I cast it?": plain | secret | none | blocked
C_Spell = {
  GetSpellInfo = function() return nil end,
  GetSpellPowerCost = function(id) return COST[id] and { { type = 0, cost = COST[id] } } or {} end,
  GetSpellTexture = function(id) return "Interface\\Icons\\gem" .. id end,
  IsSpellUsable = function(id)
    if USABLE == "none" then return end
    if USABLE == "blocked" then return false, false end
    local short = MANA_NOW < (COST[id] or 0)
    if USABLE == "secret" then return SECRET(not short), SECRET(short) end
    return not short, short
  end,
}
function IsPlayerSpell(id) return KNOWN[id] == true end
C_Item = { GetItemCount = function(id) return ITEMS[id] or 0 end }
STANDARD_TEXT_FONT = "Fonts\\FRIZQT__.TTF"

-- moves the mana the way the game does: the events, then the timers (the addon looks at most four times a second)
function SETMANA(n, quiet)
  MANA_NOW = n
  if not quiet then FIRE("UNIT_POWER_UPDATE", "player", "MANA"); FIRE("SPELL_UPDATE_USABLE") end
  TICK()
end

-- what the button shows, as plain values
function GEMVIEW()
  local b = MageGemsButton
  local function t(fs) return fs._text or "" end
  local barf
  for _, k in ipairs(b._kids) do if k.ticks then barf = k end end
  local ticks = {}
  for _, tk in ipairs(barf and barf.ticks or {}) do
    if tk._shown ~= false then ticks[#ticks + 1] = { x = tk._points[1] and tk._points[1].x or -1, col = tk._color } end
  end
  return {
    barShown = barf and barf._shown ~= false, barValue = barf and barf._value, barMax = barf and barf._max, barText = barf and barf.text._text or "", ticks = ticks,
    shown = b:IsShown(), type = b:GetAttribute("type"), spell = b:GetAttribute("spell"), icon = b.icon._file, desat = b.icon._desat or false,
    border = b._bbc, count = t(b.count), need = t(b.need), needAlpha = b.need._alpha or 1, shade = b.shade._alpha or 0,
    line1 = t(b.line1), line2 = t(b.line2), line3 = t(b.line3), line3Alpha = b.line3._alpha or 1, line3ok = t(b.line3ok), line3okAlpha = b.line3ok._alpha or 1,
    line3w = b.line3.textW or 0, bgw = b.textbg._w or 0,
  }
end
'''


def build(style='miami', saved='nil', world_extra=''):
    sim = sw_sim.build(style)
    sim.run(WORLD)
    if world_extra:
        sim.run(world_extra)
    sim.run("MageGemsDB = %s" % saved)
    sim.load(ROOT + '/MageGems/MageGems.lua')
    sim.run("FIRE('PLAYER_LOGIN'); TICK()")
    return sim


def view(sim):
    return tolua(sim.run("return GEMVIEW()"))


def violations(sim):
    return tolua(sim.run("return VIOLATIONS")) or []


def chat(sim):
    return tolua(sim.run("return CHAT")) or []
