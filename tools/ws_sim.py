"""A game for Warlock Stones: a warlock whose mana is hidden, with Soul Shards, stone ranks and the stones in the bags.

  * UnitPower gives a hidden ("secret") value: it can not be compared, added, joined or turned into a string; it only goes into widgets
    (a frame's alpha, a text, a status bar). A test that touches one the wrong way gets a Lua error, like the game would give.
  * UnitPowerPercent(unit, power, false, curve) evaluates the curve at the real mana share and answers with a hidden number.
  * C_Spell.IsSpellUsable answers per spell: plain, hidden, nothing at all, or "blocked" (usable = false for another reason). A stone's
    spell takes a Soul Shard: with none in the bags the game says "not usable, and not for lack of mana" (SHARDS = 0).
  * the bags: ITEMS[id] counts for the stones (every rank, the improved variants), the Soul Shard (6265) and, by name, NAMED[name].
  * the secure button: every protected call on it during combat is written to VIOLATIONS. The same goes for every layout call (anchors, size,
    show / hide) on a part of its card: the card is laid out out of combat only.
  * the game may not take a hidden number as the alpha of a frame (ALPHA_IGNORES_SECRET / ALPHA_ERRORS_ON_SECRET): then the card has to
    manage without the game's fades.

    from ws_sim import build, view
    sim = build()                      # a level 60 warlock, logged in, 2000 / 4000 mana, 5 Soul Shards, no stone in the bags
    sim.run("SETMANA(950)")            # moves the mana, sends the events, lets the timers run
    view(sim)                          # what the button shows

Used by tests_stones.py and ws_preview.py.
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
ALPHA_IGNORES_SECRET = false      -- true: the game takes no hidden value as an alpha (the alpha stays what it was)
ALPHA_ERRORS_ON_SECRET = false    -- true: SetAlpha refuses a hidden value with an error
function Region:SetAlpha(a)
  if SECRETS[a] then
    if ALPHA_ERRORS_ON_SECRET then error("SetAlpha: a secret value is not accepted here", 2) end
    if ALPHA_IGNORES_SECRET then return end
    self._alpha = SECRETS[a].v; self._alphaHidden = true
  else self._alpha = a; self._alphaHidden = nil end
end
function Region:GetAlpha() if self._alphaHidden then return SECRET(self._alpha) end return self._alpha or 1 end
-- a status bar draws its fill (a texture as wide as the share it holds); a test or the preview can see it
function Frame:SetStatusBarTexture(t)
  self._sbTex = t
  if not self._fill then
    local f = self:CreateTexture(nil, "ARTWORK")
    f:SetPoint("TOPLEFT", self, "TOPLEFT", 0, 0); f:SetPoint("BOTTOMLEFT", self, "BOTTOMLEFT", 0, 0)
    f._w_ = function(me)
      local bar = me._parent
      local frac = ((bar._max or 0) > 0) and math.max(0, math.min(1, (bar._value or 0) / bar._max)) or 0
      return frac * (bar._w or 0)
    end
    self._fill = f
    local c = self._sbColor or { 1, 1, 1, 1 }
    f:SetColorTexture(c[1], c[2], c[3], c[4])
  end
end
function Frame:SetStatusBarColor(r, g, b, a)
  self._sbColor = { r, g, b, a or 1 }
  if self._fill then self._fill:SetColorTexture(r, g, b, a or 1) end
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
  Frame[name] = function(self, ...) if IN_COMBAT and self._name == "WarlockStonesButton" then VIOLATIONS[#VIOLATIONS + 1] = name end return orig(self, ...) end
end
local function underButton(o) while o do if o._name == "WarlockStonesButton" then return true end o = o._parent end return false end
for _, name in ipairs({ "Show", "Hide", "SetShown", "SetPoint", "ClearAllPoints", "SetSize", "SetWidth", "SetHeight" }) do
  local orig = Region[name]
  Region[name] = function(self, ...)
    if IN_COMBAT and underButton(self) then VIOLATIONS[#VIOLATIONS + 1] = (self._name == "WarlockStonesButton") and name or (name .. " (card)") end
    return orig(self, ...)
  end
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
ALLCURVES = {}
C_CurveUtil = { CreateCurve = function() CURVES_MADE = CURVES_MADE + 1; local c = setmetatable({ pts = {}, type = Enum.LuaCurveType.Linear }, Curve); ALLCURVES[#ALLCURVES + 1] = c; return c end }
function CURVE_MIN_POINTS() local m = 99; for _, c in ipairs(ALLCURVES) do m = math.min(m, #c.pts) end return m end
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
-- the numbers are test numbers, not the real costs. Healthstone: 11730 Major, 11729 Greater, 5699, 6202 Lesser, 6201 Minor;
-- Soulstone: 20757 Major, 20756 Greater, 20755, 20752 Lesser, 693 Minor. The default warlock knows every rank of both.
COST = { [11730] = 900, [11729] = 700, [5699] = 500, [6202] = 300, [6201] = 100,
         [20757] = 700, [20756] = 600, [20755] = 500, [20752] = 300, [693] = 200 }
KNOWN = { [11730] = true, [11729] = true, [5699] = true, [6202] = true, [6201] = true,
          [20757] = true, [20756] = true, [20755] = true, [20752] = true, [693] = true }
NAMES = { [11730] = "Create Healthstone", [11729] = "Create Healthstone", [5699] = "Create Healthstone", [6202] = "Create Healthstone", [6201] = "Create Healthstone",
          [20757] = "Create Soulstone", [20756] = "Create Soulstone", [20755] = "Create Soulstone", [20752] = "Create Soulstone", [693] = "Create Soulstone" }
ITEMS = {}                        -- item id -> how many are in the bags
NAMED = {}                        -- item name -> how many (the addon asks by name when the ids found nothing)
SHARDS = 5                        -- the Soul Shards in the bags (item 6265); nil: the game says nothing; "secret": a hidden count
ITEMS_SECRET = false              -- true: every count in the bags is a hidden value
USABLE = "plain"                  -- the game's answer to "can I cast it?": plain | secret | none | blocked
LOCALIZED = nil                   -- a table id -> name: the game's own (translated) spell names
C_Spell = {
  GetSpellInfo = function(x)
    if type(x) == "number" then
      if not NAMES[x] then return nil end
      return { name = (LOCALIZED and LOCALIZED[x]) or NAMES[x], spellID = x }
    end
    for id, n in pairs(NAMES) do if n == x or (LOCALIZED and LOCALIZED[id] == x) then if KNOWN[id] then return { name = n, spellID = id } end end end
    return nil
  end,
  GetSpellPowerCost = function(id) return COST[id] and { { type = 0, cost = COST[id] } } or {} end,
  GetSpellTexture = function(id) return "Interface\\Icons\\stone" .. id end,
  IsSpellUsable = function(id)
    if USABLE == "none" then return end
    if USABLE == "blocked" then return false, false end
    if SHARDS == 0 then return false, false end                  -- no Soul Shard: not usable, and not for lack of mana
    local short = MANA_NOW < (COST[id] or 0)
    if USABLE == "secret" then return SECRET(not short), SECRET(short) end
    return not short, short
  end,
}
function IsPlayerSpell(id) return KNOWN[id] == true end
local function bagCount(x)
  local n
  if x == 6265 then n = SHARDS elseif type(x) == "number" then n = ITEMS[x] or 0 else n = NAMED[x] or 0 end
  if n == "secret" or ITEMS_SECRET then return SECRET(type(n) == "number" and n or 1) end
  return n
end
C_Item = { GetItemCount = bagCount, GetItemIconByID = function(id) return "Interface\\Icons\\item" .. id end }
GetItemCount = bagCount
STANDARD_TEXT_FONT = "Fonts\\FRIZQT__.TTF"

-- moves the mana the way the game does: the events, then the timers (the addon looks at most four times a second)
function SETMANA(n, quiet)
  MANA_NOW = n
  if not quiet then FIRE("UNIT_POWER_UPDATE", "player", "MANA"); FIRE("SPELL_UPDATE_USABLE") end
  TICK()
end

-- what the button shows, as plain values
local function barOf(b) for _, k in ipairs(b._kids) do if k.ticks then return k end end end
function GEMVIEW()
  local b = WarlockStonesButton
  local c, g = b.card, b.gates
  local function t(fs) return fs._text or "" end
  local function al(f) return f._alpha or 1 end
  local barf = barOf(b)
  local ticks = {}
  for _, tk in ipairs(barf and barf.ticks or {}) do
    if tk._shown ~= false then ticks[#ticks + 1] = { x = tk._points[1] and tk._points[1].x or -1, col = tk._color } end
  end
  local allTick = barf and barf.allTick and barf.allTick._shown ~= false and (barf.allTick._points[1] and barf.allTick._points[1].x) or nil
  local bl, bt, br, bb = nil, nil, nil, nil
  if barf then bl, bt, br, bb = RECT(barf) end
  return {
    barShown = barf and barf._shown ~= false, barValue = barf and barf._value, barMax = barf and barf._max, barW = barf and barf._w or 0,
    ticks = ticks, allTick = allTick,
    shown = b:IsShown(), type = b:GetAttribute("type"), spell = b:GetAttribute("spell"), icon = b.icon._file, desat = b.icon._desat or false,
    border = b._bbc, count = t(b.count),
    title = t(c.title), pct = t(c.pct), l2 = t(c.l2), c2 = t(c.c2), l3 = t(c.l3), need = t(c.need), ok = t(c.ok), iconNeed = t(b.need),
    c2col = c.c2._color, needCol = c.need._color, okCol = c.ok._color,
    aNeed = al(g.need), aOk = al(g.ok), aIcon = al(g.icon), aShade = al(g.shade) * al(b.shade),
    pulsing = b.pulse:IsPlaying(), ringCol = g.ring and #g.ring.pieces > 0 and g.ring.pieces[1]._color or nil,
    shards = t(b.shards), shardsCol = b.shards._color, plateA = al(b.plates.shard), plateIconA = al(b.shardIcon), shardTex = b.shardIcon._file,
  }
end

-- where every text of the card is (for the checks that nothing lies on anything else): only texts that have a text
function GEMRECTS()
  local b = WarlockStonesButton
  local c = b.card
  local out = { texts = {} }
  local l, t, r, bt = RECT(c.bg); out.card = { l, t, r, bt }
  l, t, r, bt = RECT(b); out.icon = { l, t, r, bt }
  local barf = barOf(b)
  if barf and barf._shown ~= false then l, t, r, bt = RECT(barf); if l then out.bar = { l, t, r, bt } end end
  for _, k in ipairs({ "title", "pct", "l2", "c2", "l3", "need", "ok" }) do
    local fs = c[k]
    if (fs._text or "") ~= "" then
      l, t, r, bt = RECT(fs)
      out.texts[#out.texts + 1] = { name = k, l = l, t = t, r = r, b = bt }
    end
  end
  if (b.need._text or "") ~= "" then l, t, r, bt = RECT(b.need); out.texts[#out.texts + 1] = { name = "iconNeed", l = l, t = t, r = r, b = bt, inIcon = true } end
  if (b.count._text or "") ~= "" then l, t, r, bt = RECT(b.count); out.texts[#out.texts + 1] = { name = "count", l = l, t = t, r = r, b = bt, inIcon = true } end
  if (b.shards._text or "") ~= "" then l, t, r, bt = RECT(b.shards); out.texts[#out.texts + 1] = { name = "shards", l = l, t = t, r = r, b = bt, inIcon = true } end
  l, t, r, bt = RECT(b.plates.count); out.countPlate = { l, t, r, bt }
  l, t, r, bt = RECT(b.plates.shard); out.shardPlate = { l, t, r, bt }
  l, t, r, bt = RECT(b.shardIcon); out.shardIcon = { l, t, r, bt }
  return out
end
'''


def build(style='miami', saved='nil', world_extra='', klass='WARLOCK'):
    sim = sw_sim.build(style)
    sim.run("CLASSFILE = '%s'; CLASSNAME = '%s'" % (klass, klass.capitalize()))
    sim.run(WORLD)
    if world_extra:
        sim.run(world_extra)
    sim.run("WarlockStonesDB = %s" % saved)
    sim.load(ROOT + '/WarlockStones/WarlockStones.lua')
    sim.run("FIRE('PLAYER_LOGIN'); TICK()")
    return sim


def view(sim):
    return tolua(sim.run("return GEMVIEW()"))


def rects(sim):
    """the card, the icon, the bar and every text that holds a text, as plain numbers"""
    return tolua(sim.run("return GEMRECTS()"))


def violations(sim):
    return tolua(sim.run("return VIOLATIONS")) or []


def chat(sim):
    return tolua(sim.run("return CHAT")) or []
