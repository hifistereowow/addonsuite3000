"""Build the Dungeon Upgrades window in the widget simulation with made-up item data and draw it."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wowsim import *

BUNDLE = json.load(open(ROOT + '/versions.json'))['bundle']     # (the version the simulation pretends to run)

STUBS = r'''
local NAMES = { "Robe of the Arcane Flame", "Mantle of Whispers", "Bracers of the Old Mage", "Girdle of Quiet Thought", "Ring of the Ember",
  "Staff of the Moon", "Cowl of Prophecy", "Pendant of the Deep", "Cloak of Shifting Sands", "Gloves of the Frost Weaver", "Leggings of Dawn",
  "Sandals of the Wind", "Wand of Sparks", "Idol of the Sun", "Dagger of Ruin" }
local LOCS = { "INVTYPE_HEAD", "INVTYPE_SHOULDER", "INVTYPE_WRIST", "INVTYPE_WAIST", "INVTYPE_FINGER", "INVTYPE_2HWEAPON", "INVTYPE_HEAD", "INVTYPE_NECK",
  "INVTYPE_CLOAK", "INVTYPE_HAND", "INVTYPE_LEGS", "INVTYPE_FEET", "INVTYPE_RANGEDRIGHT", "INVTYPE_TRINKET", "INVTYPE_WEAPON", "INVTYPE_CHEST" }
local ARMOR = { INVTYPE_HEAD = 1, INVTYPE_SHOULDER = 1, INVTYPE_WRIST = 1, INVTYPE_WAIST = 1, INVTYPE_HAND = 1, INVTYPE_LEGS = 1, INVTYPE_FEET = 1, INVTYPE_CHEST = 1 }
local COLORS = { "ff1eff00", "ff0070dd", "ffa335ee" }
local function fake(id)
  if id >= 900000 then
    local slot = id - 900000
    return { name = "Worn Item " .. slot, ilvl = 12, req = 1, loc = "INVTYPE_HEAD", cid = 4, sid = 1, q = 1, stats = { ITEM_MOD_INTELLECT_SHORT = 2, ITEM_MOD_STAMINA_SHORT = 3 } }
  end
  local loc = LOCS[(id * 7) % #LOCS + 1]
  local cid, sid = 4, 0
  if ARMOR[loc] then sid = (id % 5 == 0) and 2 or 1
  elseif loc == "INVTYPE_2HWEAPON" then cid, sid = 2, 10
  elseif loc == "INVTYPE_WEAPON" then cid, sid = 2, 15
  elseif loc == "INVTYPE_RANGEDRIGHT" then cid, sid = 2, 19 end
  local q = id % 3 + 1
  local ilvl = 18 + (id * 13) % 42
  return { name = NAMES[id % #NAMES + 1], ilvl = ilvl, req = math.max(1, ilvl - 8), loc = loc, cid = cid, sid = sid, q = q,
           stats = { ITEM_MOD_INTELLECT_SHORT = 3 + (id * 3) % 9 + math.floor(ilvl / 8), ITEM_MOD_STAMINA_SHORT = 2 + id % 7, ITEM_MOD_SPELL_POWER_SHORT = (id * 5) % 11 + math.floor(ilvl / 6),
                    ITEM_MOD_CRIT_RATING_SHORT = (id % 4 == 0) and 6 or nil } }
end
local function idOf(link) return tonumber(tostring(link):match("item:(%d+)")) end
function GetItemInfo(id)
  if type(id) == "string" then id = idOf(id) end
  local d = fake(id)
  local link = "|c" .. COLORS[d.q] .. "|Hitem:" .. id .. "::::::::::::|h[" .. d.name .. "]|h|r"
  return d.name, link, d.q + 1, d.ilvl, d.req, "Armor", "Cloth", 1, d.loc, 134400, 100, d.cid, d.sid
end
function GetItemStats(link) return fake(idOf(link)).stats end
C_Item = { GetItemInfo = nil, GetItemStats = nil,
  GetItemInfoInstant = function(id) local d = fake(id); return id, "Armor", "Cloth", d.loc, 134400, d.cid, d.sid end,
  GetItemIconByID = function() return "Interface\\Icons\\INV_Misc_QuestionMark" end,
  IsItemDataCachedByID = function() return true end, RequestLoadItemDataByID = function() end }
function GetInventoryItemLink(unit, slot) return "|cffffffff|Hitem:" .. (900000 + slot) .. "::::::::::::|h[Worn Item " .. slot .. "]|h|r" end
function UnitLevel() return 60 end
function IsModifiedClick() return false end
function ChatEdit_InsertLink() end
C_Timer.NewTicker = function() return { Cancel = function() end } end
'''


def build(style='firstclass', db='', ddb='', du=None, drop=None):
    sim = Sim(bundle=BUNDLE)
    sim.run("MageSuiteDB = { style = '%s'%s }" % (style, db))
    for f in ['Theme', 'ThemeFCData', 'ThemeFC', 'ChangelogData', 'MageSuite']:
        sim.load(ROOT + '/MageSuite/%s.lua' % f)
    sim.run(STUBS)
    if drop:
        sim.run(drop)
    sim.run("DungeonUpgradesDB = { %s }" % ddb)
    sim.load(ROOT + '/DungeonUpgrades/DungeonUpgradesData.lua')
    n0 = int(sim.run("return #ALL"))
    sim.run("DU_N0 = %d" % n0)                                  # (frames above this index belong to Dungeon Upgrades)
    sim.load(du or os.environ.get('DU_LUA') or (ROOT + '/DungeonUpgrades/DungeonUpgrades.lua'))      # (DU_LUA: run the tests on another copy of the file)
    sim.run("""for i = %d + 1, #ALL do local f = ALL[i]; if f._scripts and f._scripts.OnEvent then f:Fire('OnEvent', 'PLAYER_LOGIN') end end""" % n0)
    return sim


def show(sim):
    sim.run("DungeonUpgradesFrame:Show(); DungeonUpgradesFrame:Fire('OnShow')")


def window(sim):
    l, t, r, b = sim.run("local l,t,r,b = RECT(DungeonUpgradesFrame); return {l,t,r,b}").values()
    return (l, t, r, b)


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else '/tmp/du.png'
    t = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
    sim = build()
    show(sim)
    if t:
        sim.run("MageSuite.FirstClass.duUI.Animate(%f)" % t)
    items, ties = sim.dump()
    win = window(sim)
    print('window', win, 'items', len(items), 'ties', ties[:10])
    print('missing methods', sim.missing())
    cv = sim.render(win, items=items)
    save(cv, out)
