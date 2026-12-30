"""A game for Mage Trade: a mage with conjured water and food in the bags, a trade window, the mouse and the game's trade functions.

  * the bags: BAG[bag][slot] = { id, n, locked }; SETBAGS({ {id, count[, bag, slot]}, ... }) fills them; ITEMDB[id] has the name, the icon, the level
    and the item class (a conjured gem is not a consumable). An item in the trade window stays in its bag, locked, until TRADE_DONE().
  * the trade: TRADE[1..6]; ClickTradeButton puts the item on the cursor into a slot; TRADE_DONE() / TRADE_CANCEL() end it.
  * the mouse: MOUSE is the frame under it. HOVER(frame) moves it, and the game tells the frame it left and the one it entered (a parent gets
    "left" when the mouse moves onto its child); Frame:IsMouseOver() is true for the frame and for every parent of the frame under the mouse.
  * PRESS(button, "LeftButton") is a click on the secure button (it answers to the press, not the release); CLICKROW(row, "RightButton") one on a
    line of the list. The tooltip remembers its owner, its anchor, its link and its lines (TIP).
  * the secure buttons: every protected call on them during combat is written to VIOLATIONS (BARCALLS: the same on the bar they sit on).
  * events reach only the frames that registered for them (FIRE), so an event the addon never asked for does nothing, as in the game.

    from mt_sim import build, view
    sim = build()                       # a mage with Conjured Water, Spring Water, Crystal Water, a Muffin, Pumpernickel and a Tough Hunk of Bread
    sim.run("FIRE('TRADE_SHOW'); TICK()")
    view(sim)                           # what the two buttons and the lists show

Used by tests_trade.py and mt_preview.py.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wowsim import *
import sw_sim

WORLD = r'''
---------------------------------------------------------------- the trade window
TradeFrame = CreateFrame("Frame", "TradeFrame", UIParent)
TradeFrame:SetSize(340, 440); TradeFrame:SetPoint("TOPLEFT", UIParent, "TOPLEFT", 120, -200)

---------------------------------------------------------------- the items the game knows
ITEMDB = {}
local function item(id, name, icon, level, class) ITEMDB[id] = { name = name, icon = icon, level = level, class = class or 0 } end
item(5350, "Conjured Water", 101, 5);            item(2288, "Conjured Fresh Water", 102, 15);      item(2136, "Conjured Purified Water", 103, 25)
item(3772, "Conjured Spring Water", 104, 35);    item(8077, "Conjured Mineral Water", 105, 45);    item(8078, "Conjured Sparkling Water", 106, 55)
item(8079, "Conjured Crystal Water", 107, 60)
item(5349, "Conjured Muffin", 201, 5);           item(1113, "Conjured Bread", 202, 15);            item(1114, "Conjured Rye", 203, 25)
item(1487, "Conjured Pumpernickel", 204, 35);    item(8075, "Conjured Sourdough", 205, 45);        item(8076, "Conjured Sweet Roll", 206, 55)
item(22895, "Conjured Cinnamon Roll", 207, 60)
item(90001, "Conjured Moonwell Water", 150, 40)      -- a name the addon does not know: it is ranked by its level
item(90003, "Conjured Brook Water", 151, 40)        -- the same level: the order must not depend on chance
item(4540, "Tough Hunk of Bread", 301, 1);       item(159, "Refreshing Spring Water", 302, 1)
item(90002, "Conjured Water Gem", 303, 60, 3)       -- conjured, but not a consumable
item(90004, "Conjured Dewdrop Water", 152, 50)      -- (a test marks it UNCACHED: the game has not told us its level yet)
item(90005, "Conjured Mist Water", 153, 0)          -- needs no level

---------------------------------------------------------------- the bags and the cursor
BAG, TRADE, CURSOR, LOG = {}, {}, nil, {}
BAGSLOTS = { [0] = 24, [1] = 24 }
NUM_BAG_SLOTS = 4
function SETBAGS(list)
  BAG = {}
  local fill = {}
  for _, e in ipairs(list) do
    local bag, slot = e[3] or 0, e[4]
    if not slot then fill[bag] = (fill[bag] or 0) + 1; slot = fill[bag] end
    BAG[bag] = BAG[bag] or {}
    BAG[bag][slot] = { id = e[1], n = e[2], locked = false }
  end
end
SCANS = 0                                                   -- how many times the addon read the bags (it asks for the first bag once per read)
C_Container = {
  GetContainerNumSlots = function(b) if b == 0 then SCANS = SCANS + 1 end return BAGSLOTS[b] or 0 end,
  GetContainerItemInfo = function(b, s)
    local e = BAG[b] and BAG[b][s]
    if not e then return nil end
    local d = ITEMDB[e.id]
    return { itemID = e.id, stackCount = e.n, iconFileID = d.icon, itemName = d.name, isLocked = e.locked,
             hyperlink = "|cffffffff|Hitem:" .. e.id .. "|h[" .. d.name .. "]|h|r" }
  end,
  PickupContainerItem = function(b, s)
    local e = BAG[b] and BAG[b][s]
    if e and not e.locked and not CURSOR then CURSOR = { bag = b, slot = s }; e.locked = true end
  end,
}
function CursorHasItem() return CURSOR ~= nil end
function ClearCursor() if CURSOR then local e = BAG[CURSOR.bag][CURSOR.slot]; if e then e.locked = false end CURSOR = nil end end
function GetTradePlayerItemInfo(i) local t = TRADE[i]; if t then return ITEMDB[t.id].name, 1, t.n end return nil end
function ClickTradeButton(i)
  if not CURSOR then return end
  local e = BAG[CURSOR.bag][CURSOR.slot]
  TRADE[i] = { id = e.id, n = e.n, bag = CURSOR.bag, slot = CURSOR.slot }
  LOG[#LOG + 1] = { slot = i, id = e.id, n = e.n, bag = CURSOR.bag, from = CURSOR.slot }
  CURSOR = nil                                              -- (the item stays in its bag slot, locked, until the trade is done)
end
function TRADE_DONE() for i, t in pairs(TRADE) do BAG[t.bag][t.slot] = nil end TRADE = {}; FIRE("TRADE_CLOSED"); FIRE("BAG_UPDATE_DELAYED") end
function TRADE_CANCEL() for i, t in pairs(TRADE) do BAG[t.bag][t.slot].locked = false end TRADE = {}; FIRE("TRADE_CLOSED"); FIRE("BAG_UPDATE_DELAYED") end

UNCACHED, REQUESTED = {}, {}                              -- items the game has not told us about yet; the ones we asked for
C_Item = {
  GetItemInfoInstant = function(id) local d = ITEMDB[id]; return id, "Consumable", "Food & Drink", "", d and d.icon, d and d.class end,
  -- (name, link, quality, item level, level needed ...: the item level is made different from the level needed, so a mix-up shows)
  GetItemInfo = function(id) local d = ITEMDB[id]; if not d or UNCACHED[id] then return nil end return d.name, "|Hitem:" .. id .. "|h", 1, d.level + 1, d.level end,
  RequestLoadItemDataByID = function(id) REQUESTED[#REQUESTED + 1] = id end,
}
function LOADED(id) UNCACHED[id] = nil; FIRE("GET_ITEM_INFO_RECEIVED", id, true); TICK() end      -- the game answers a request
KNOWN = { ["Conjure Water"] = 501, ["Conjure Food"] = 502 }
C_Spell = { GetSpellInfo = function(n) if KNOWN[n] then return { name = n, iconID = KNOWN[n] } end end }

---------------------------------------------------------------- the tooltip
TIP = { lines = {}, shown = false }
function GameTooltip:SetOwner(o, a) TIP.owner, TIP.anchor, TIP.lines, TIP.link, TIP.shown = o, a, {}, nil, false end
function GameTooltip:SetText(t) TIP.lines[#TIP.lines + 1] = t end
function GameTooltip:SetHyperlink(l) TIP.link = l; TIP.lines[#TIP.lines + 1] = "<" .. l .. ">"; return true end
function GameTooltip:AddLine(t) TIP.lines[#TIP.lines + 1] = t end
function GameTooltip:Show() TIP.shown = true end
function GameTooltip:Hide() TIP.shown = false; TIP.owner = nil end
function TIPTEXT() return table.concat(TIP.lines, " | ") end

---------------------------------------------------------------- events: only to a frame that asked for them (the game does the same)
function FIRE(e, ...)
  for i = LIB_N0 + 1, #ALL do
    local f = ALL[i]
    if f._ev and f._ev[e] and f._scripts and f._scripts.OnEvent then f:Fire("OnEvent", e, ...) end
  end
end

---------------------------------------------------------------- the mouse
local Frame = getmetatable(UIParent)
local Region = getmetatable(Frame).__index
function Frame.__index:EnableMouse(on) self._mouse = (on ~= false) end                     -- (remembered: a list that takes the mouse)
function Frame.__index:SetClampedToScreen(on) self._clamped = (on ~= false) end
function Frame.__index:RegisterForClicks(...) self._clicks = { ... } end
local baseAfter = C_Timer.After
DELAYS = {}
C_Timer.After = function(d, fn) DELAYS[#DELAYS + 1] = d; return baseAfter(d, fn) end        -- (the delays asked for are written down)
MOUSE = nil
function Frame:IsMouseOver() local o = MOUSE; while o do if o == self then return true end o = o._parent end return false end
function HOVER(f)
  local old = MOUSE
  if old == f then return end
  MOUSE = f
  if old then old:Fire("OnLeave") end
  if f then f:Fire("OnEnter") end
end
function PRESS(f, btn)                                      -- a click on the secure button: the press, then the release
  NOW = NOW + 0.2
  f:Fire("OnClick", btn or "LeftButton", true)
  f:Fire("OnClick", btn or "LeftButton", false)
end
function CLICKROW(r, btn) r:Fire("OnClick", btn or "LeftButton", false) end

---------------------------------------------------------------- what the addon built
function BTN(kind) return _G["MageTradeButton" .. kind] end
function MENU(kind) return _G["MageTradeMenu" .. kind] end
function ROWINFO(kind)
  local m, out = MENU(kind), {}
  if not m then return out end
  for i, r in ipairs(m.rows) do
    if r:IsShown() then out[#out + 1] = { name = r.name:GetText(), level = r.level:GetText(), count = r.count:GetText(), selected = r.selected and true or false,
                                          id = r.entry and r.entry.id, check = r.check:IsShown() } end
  end
  return out
end
function MENUSHOWN(kind) local m = MENU(kind); return (m and m:IsShown() and m:IsVisible()) and true or false end

---------------------------------------------------------------- protected calls on the secure buttons during combat
VIOLATIONS, BARCALLS = {}, {}
local function isButton(o) return o and (o._name == "MageTradeButtonwater" or o._name == "MageTradeButtonfood") end
for _, name in ipairs({ "SetAttribute", "SetScale" }) do
  local orig = Frame.__index[name]
  Frame.__index[name] = function(self, ...)
    if IN_COMBAT and isButton(self) then VIOLATIONS[#VIOLATIONS + 1] = name end
    if IN_COMBAT and self._name == "MageTradeBar" then BARCALLS[#BARCALLS + 1] = name end
    return orig(self, ...)
  end
end
for _, name in ipairs({ "Show", "Hide", "SetShown", "SetPoint", "ClearAllPoints", "SetSize", "SetWidth", "SetHeight" }) do
  local orig = Region[name]
  Region[name] = function(self, ...)
    if IN_COMBAT and isButton(self) then VIOLATIONS[#VIOLATIONS + 1] = name end
    if IN_COMBAT and self._name == "MageTradeBar" then BARCALLS[#BARCALLS + 1] = name end
    return orig(self, ...)
  end
end
'''

LUA = os.environ.get('MT_LUA') or (ROOT + '/MageTrade/MageTrade.lua')       # (MT_LUA points the run at a changed copy of MageTrade.lua)
DEFAULT_BAGS = "{ {5350,20}, {3772,20}, {8079,20}, {5349,20}, {1487,20}, {4540,5}, {159,5}, {90002,1} }"


def build(saved='nil', bags=DEFAULT_BAGS, world_extra=''):
    """a mage who is logged in, no trade window open yet"""
    sim = sw_sim.build()
    sim.run(WORLD)
    if world_extra:
        sim.run(world_extra)
    sim.run("MageTradeDB = %s" % saved)
    sim.run("SETBAGS(%s)" % bags)
    sim.load(LUA)
    sim.run("FIRE('PLAYER_LOGIN'); TICK()")
    return sim


def open_trade(sim):
    sim.run("FIRE('TRADE_SHOW'); TICK()")


def set_bags(sim, bags):
    """change the bags and tell the addon, the way the game does"""
    sim.run("SETBAGS(%s); FIRE('BAG_UPDATE_DELAYED'); TICK()" % bags)


def rows(sim, kind):
    return tolua(sim.run("return ROWINFO('%s')" % kind)) or []


def names(sim, kind):
    return [r['name'] for r in rows(sim, kind)]


def shown(sim, kind):
    return sim.run("return MENUSHOWN('%s')" % kind) is True


def hover(sim, what):
    """move the mouse onto a frame: 'water', 'food' (the buttons), 'menu water', 'row water 2' or 'nothing'"""
    p = what.split()
    if what == 'nothing':
        code = "HOVER(nil)"
    elif p[0] in ('water', 'food') and len(p) == 1:
        code = "HOVER(BTN('%s'))" % p[0]
    elif p[0] == 'menu':
        code = "HOVER(MENU('%s'))" % p[1]
    elif p[0] == 'row':
        code = "HOVER(MENU('%s').rows[%d])" % (p[1], int(p[2]))
    else:
        raise ValueError(what)
    sim.run(code)


def rect(sim, expr):
    return tolua(sim.run("local l, t, r, b = RECT(%s); return { l, t, r, b }" % expr))


def violations(sim):
    return tolua(sim.run("return VIOLATIONS")) or []


def barcalls(sim):
    return tolua(sim.run("return BARCALLS")) or []


def tip(sim):
    return tolua(sim.run("""return { owner = TIP.owner and TIP.owner._name, kind = TIP.owner and TIP.owner.kind, index = TIP.owner and TIP.owner.index,
                            anchor = TIP.anchor, link = TIP.link, shown = TIP.shown, text = TIPTEXT() }"""))


def log(sim):
    return tolua(sim.run("return LOG")) or []


def chat(sim):
    return tolua(sim.run("return CHAT")) or []


def view(sim):
    """what the two buttons show and which lists are open"""
    out = {}
    for k in ('water', 'food'):
        out[k] = tolua(sim.run("""
          local b = BTN('%s')
          if not b then return nil end
          return { count = b.count:GetText(), tag = b.tag:GetText(), icon = b.icon:GetTexture(), grey = b.icon:IsDesaturated(), type2 = b:GetAttribute('type2'),
                   spell2 = b:GetAttribute('spell2'), menu = MENUSHOWN('%s') }""" % (k, k)))
    out['bar'] = sim.run("return MageTradeBar ~= nil and MageTradeBar:IsShown() or false") is True
    return out
