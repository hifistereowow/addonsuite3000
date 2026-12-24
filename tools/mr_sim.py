"""Build the Mage Reagents window in the widget simulation with a made-up vendor, bags and purse (shared by mr_preview.py and tests_reagents.py)."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wowsim import *

BUNDLE = json.load(open(ROOT + '/versions.json'))['bundle']     # (the version the simulation pretends to run)

STUBS = r'''
-- timers wait until a test lets them run (TICK), like the game's own; every round is a quarter of a second
TIMERS = {}
C_Timer.After = function(_, fn) TIMERS[#TIMERS + 1] = fn end
NOW = 0
function GetTime() return NOW end
function TICK(n)
  local rounds = 0
  for i = 1, (n or 200) do
    local t = TIMERS; TIMERS = {}
    if #t == 0 then return rounds end
    rounds = rounds + 1
    NOW = NOW + 0.25
    for _, fn in ipairs(t) do fn() end
  end
  return rounds
end

-- events: send one to every frame that listens (only the addon's frames: the ones made after the suite was loaded)
function FIRE(e, ...)
  for i = LIB_N0 + 1, #ALL do local f = ALL[i]; if f._scripts and f._scripts.OnEvent then f:Fire("OnEvent", e, ...) end end
end

CLASSNAME, CLASSFILE = "Mage", "MAGE"
function UnitClass() return CLASSNAME, CLASSFILE end
RAID_CLASS_COLORS = { MAGE = { r = 0.25, g = 0.78, b = 0.92 }, PALADIN = { r = 0.96, g = 0.55, b = 0.73 }, ROGUE = { r = 1, g = 0.96, b = 0.41 },
                      DRUID = { r = 1, g = 0.49, b = 0.04 }, PRIEST = { r = 1, g = 1, b = 1 }, HUNTER = { r = 0.67, g = 0.83, b = 0.45 } }
NUM_BAG_SLOTS = 4
ERR_INV_FULL, ERR_NOT_ENOUGH_MONEY, ERR_ITEM_MAX_COUNT = "Inventory is full.", "You don't have enough money.", "You can't carry any more of those items."

-- every item the world knows: ITEMS[id] = { name, stack }
ITEMS, CACHED = {}, {}
function ITEM(id, name, stack) ITEMS[id] = { name = name, stack = stack or 20 }; CACHED[id] = true end
ITEM(17020, "Arcane Powder", 20); ITEM(17031, "Rune of Teleportation", 10); ITEM(17032, "Rune of Portals", 10)
ITEM(21177, "Symbol of Kings", 100); ITEM(17033, "Symbol of Divinity", 5); ITEM(3371, "Empty Vial", 20); ITEM(5140, "Flash Powder", 20)
ITEM(5060, "Thieves' Tools", 1); ITEM(17028, "Holy Candle", 20); ITEM(17029, "Sacred Candle", 20); ITEM(2589, "Linen Cloth", 20)
ITEM(2512, "Rough Arrow", 200); ITEM(17030, "Ankh", 5)

-- bags: BAGS[bag] = { size = n, fam = kind of bag (0 = ordinary, 1 = quiver ...), [slot] = { id = , count = } }
-- FAMILY[id] = the kind of bag an item must go into (0 / nil = any)
BAGS, FAMILY, LIMIT_ITEMS = {}, {}, nil
function SETBAGS(sizes, fams) BAGS = {}; for b = 0, 4 do BAGS[b] = { size = sizes[b + 1] or 0, fam = fams and fams[b + 1] or 0 } end end
SETBAGS({ 16, 0, 0, 0, 0 })
local function shares(a, b) while a > 0 and b > 0 do if a % 2 == 1 and b % 2 == 1 then return true end; a, b = math.floor(a / 2), math.floor(b / 2) end return false end
local function fits(bag, fam) if BAGS[bag].fam == 0 then return true end return fam ~= 0 and shares(BAGS[bag].fam, fam) end
function GIVE(id, n)                       -- puts n items into the bags the way the game does; returns how many fitted
  local stack = ITEMS[id] and ITEMS[id].stack or 20
  local fam = FAMILY[id] or 0
  local left = n
  if LIMIT_ITEMS then left = math.min(left, LIMIT_ITEMS) end
  local want = left
  for b = 0, 4 do if fits(b, fam) then for s = 1, BAGS[b].size do
    local it = BAGS[b][s]
    if left > 0 and it and it.id == id and it.count < stack then local k = math.min(left, stack - it.count); it.count = it.count + k; left = left - k end
  end end end
  for pass = 1, 2 do                      -- special bags first, then the ordinary ones
    for b = 0, 4 do if fits(b, fam) and ((pass == 1) == (BAGS[b].fam ~= 0)) then for s = 1, BAGS[b].size do
      if left > 0 and not BAGS[b][s] then local k = math.min(left, stack); BAGS[b][s] = { id = id, count = k }; left = left - k end
    end end end
  end
  local placed = want - left
  if LIMIT_ITEMS then LIMIT_ITEMS = LIMIT_ITEMS - placed end
  return placed
end
function FILL(n, id)                        -- fills n slots (ordinary bags first) with something else
  id = id or 2589; local c = 0
  for b = 0, 4 do if BAGS[b].fam == 0 then for s = 1, BAGS[b].size do if c < n and not BAGS[b][s] then BAGS[b][s] = { id = id, count = 1 }; c = c + 1 end end end end
end
function HAVE(id) local c = 0; for b = 0, 4 do for s = 1, BAGS[b].size do local it = BAGS[b][s]; if it and it.id == id then c = c + it.count end end end; return c end
C_Container = {
  GetContainerNumSlots = function(b) return BAGS[b] and BAGS[b].size or 0 end,
  GetContainerNumFreeSlots = function(b)
    if not BAGS[b] then return 0, 0 end
    local f = 0; for s = 1, BAGS[b].size do if not BAGS[b][s] then f = f + 1 end end
    return f, BAGS[b].fam
  end,
  GetContainerItemInfo = function(b, s)
    local it = BAGS[b] and BAGS[b][s]; if not it then return nil end
    return { itemID = it.id, stackCount = it.count }
  end,
}
C_Item = {
  GetItemCount = function(id) return HAVE(id) end,
  GetItemNameByID = function(id) if CACHED[id] and ITEMS[id] then return ITEMS[id].name end return nil end,
  GetItemInfo = function(id) if CACHED[id] and ITEMS[id] then return ITEMS[id].name, "link", 1, 1, 1, "Reagent", "Reagent", ITEMS[id].stack end return nil end,
  GetItemIconByID = function(id) return "Interface\\Icons\\INV_Misc_Dust_02" end,
  GetItemMaxStackSizeByID = function(id) return ITEMS[id] and ITEMS[id].stack or nil end,
  GetItemFamily = function(id) return FAMILY[id] or 0 end,
  IsItemDataCachedByID = function(id) return CACHED[id] == true end,
  RequestLoadItemDataByID = function(id) REQUESTED = REQUESTED or {}; REQUESTED[#REQUESTED + 1] = id end,
}
MONEY = 100 * 10000
function GetMoney() return MONEY end
function UnitName() return 'Testchar' end
function GetRealmName() return 'Testrealm' end
function GetNormalizedRealmName() return 'Testrealm' end

-- the vendor: MERCHANT.items[i] = { id, price (copper for ONE purchase), pack (items per purchase), avail (-1 = unlimited), ext }
MERCHANT = { open = false, items = {} }
BUYLOG, SEMANTICS = {}, "items"             -- SEMANTICS: "items" = quantity counts items (the current game); "packs" = quantity counts purchases (the old game)
function GetMerchantNumItems() return #MERCHANT.items end
function GetMerchantItemID(i) local it = MERCHANT.items[i]; return it and it.id or nil end
function GetMerchantItemLink(i) local it = MERCHANT.items[i]; if not it then return nil end return "|cffffffff|Hitem:" .. it.id .. "::::::::|h[" .. ITEMS[it.id].name .. "]|h|r" end
C_MerchantFrame = {
  GetItemInfo = function(i)
    local it = MERCHANT.items[i]; if not it then return nil end
    return { name = ITEMS[it.id].name, texture = 1, price = it.price, stackCount = it.pack or 1, numAvailable = it.avail or -1, isPurchasable = true,
             isUsable = true, hasExtendedCost = it.ext or false }
  end,
}
function GetMerchantItemMaxStack(i) local it = MERCHANT.items[i]; return it and ITEMS[it.id].stack or 1 end
function BuyMerchantItem(i, q)
  local it = MERCHANT.items[i]
  BUYLOG[#BUYLOG + 1] = { index = i, id = it and it.id, q = q }
  if not it or not MERCHANT.open then return end
  local pack = it.pack or 1
  local items
  if q == nil then items = pack elseif SEMANTICS == "items" then items = q else items = q * pack end
  if items > ITEMS[it.id].stack or items % pack ~= 0 then BUYLOG[#BUYLOG].bad = true; return end      -- the game refuses more than a stack per call
  local cost = items / pack * it.price
  if MONEY < cost then TIMERS[#TIMERS + 1] = function() FIRE("UI_ERROR_MESSAGE", 0, ERR_NOT_ENOUGH_MONEY) end; return end
  local placed = GIVE(it.id, items)
  MONEY = MONEY - math.floor(placed / pack) * it.price
  if placed < items then TIMERS[#TIMERS + 1] = function() FIRE("UI_ERROR_MESSAGE", 0, ERR_INV_FULL) end end
  TIMERS[#TIMERS + 1] = function() FIRE("BAG_UPDATE_DELAYED") end
end
function VENDOR(list) MERCHANT.items = list; MERCHANT.open = true; FIRE("MERCHANT_SHOW") end
function LEAVE() MERCHANT.open = false; FIRE("MERCHANT_CLOSED") end

CURSOR = nil
function GetCursorInfo() if CURSOR then return CURSOR[1], CURSOR[2] end end
function ClearCursor() CURSOR = nil end

-- the tooltip: remembers what it was given
TIP = { lines = {} }
function GameTooltip:SetOwner(o) TIP.owner = o; TIP.lines = {}; TIP.shown = true end
function GameTooltip:SetText(t) TIP.lines[#TIP.lines + 1] = t end
function GameTooltip:AddLine(t) TIP.lines[#TIP.lines + 1] = t end
function GameTooltip:Show() TIP.shown = true end
function GameTooltip:Hide() TIP.shown = false end
CHAT = {}
print = function(...) local t = {}; for i = 1, select("#", ...) do t[#t + 1] = tostring((select(i, ...))) end; CHAT[#CHAT + 1] = table.concat(t, " ") end
'''

# a vendor that sells all the mage reagents (prices in copper per purchase)
MAGE_VENDOR = "{ { id = 17020, price = 1000 }, { id = 17031, price = 1000 }, { id = 17032, price = 2000 }, { id = 2589, price = 50 } }"


def build(style='firstclass', db='', cls=('Mage', 'MAGE')):
    """the suite plus Mage Reagents' world, not yet logged in"""
    sim = Sim(bundle=BUNDLE)
    sim.run("MageSuiteDB = { style = '%s'%s }" % (style, db))
    for f in ['Theme', 'ThemeFCData', 'ThemeFC', 'ChangelogData', 'MageSuite']:
        sim.load(ROOT + '/MageSuite/%s.lua' % f)
    sim.run("LIB_N0 = #ALL")
    sim.run(STUBS)
    sim.run("CLASSNAME, CLASSFILE = %r, %r" % cls)
    sim.run("NILREADS = {}; setmetatable(_G, { __index = function(t, k) NILREADS[k] = (NILREADS[k] or 0) + 1 end })")      # which unknown globals does the addon read?
    return sim


def load_reg(sim, saved=''):
    sim.run("MageReagentsDB = %s" % (saved or "nil"))
    sim.load(ROOT + '/MageReagents/MageReagentsData.lua')
    sim.load(ROOT + '/MageReagents/MageReagents.lua')
    sim.run("FIRE('PLAYER_LOGIN')")
    sim.run("SHOWHIDE_EVENTS = true")                 # (from here on, showing a window runs its OnShow, like the game)


def window(sim):
    l, t, r, b = sim.run("local l,t,r,b = RECT(MageReagentsFrame); return {l,t,r,b}").values()
    return (l, t, r, b)


def make(style='firstclass', db='', cls=('Mage', 'MAGE'), saved=''):
    sim = build(style, db, cls)
    load_reg(sim, saved)
    sim.run("TICK()")
    return sim


def chat(sim):
    return list(sim.run("return CHAT").values())
