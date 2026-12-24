"""Build the Mage Library window in the widget simulation with made-up quests, bags and map data (shared by ml_preview.py and tests_library.py)."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wowsim import *

BUNDLE = json.load(open(ROOT + '/versions.json'))['bundle']     # (the version the simulation pretends to run)

STUBS = r'''
-- timers wait until a test lets them run (TICK), like the game's own
TIMERS = {}
C_Timer.After = function(_, fn) TIMERS[#TIMERS + 1] = fn end
function TICK(n)
  local rounds = 0
  for i = 1, (n or 60) do
    local t = TIMERS; TIMERS = {}
    if #t == 0 then return rounds end
    rounds = rounds + 1
    for _, fn in ipairs(t) do fn() end
  end
  return rounds
end
NOW = 0
function GetTime() return NOW end

-- quests: DONE = completed quest ids, TITLE = what the game would answer, CACHE = titles the client already has
DONE, TITLE, CACHE, REQUESTED = {}, {}, {}, {}
C_QuestLog = {
  GetAllCompletedQuestIDs = function() local t = {}; for id in pairs(DONE) do t[#t + 1] = id end; table.sort(t, function(a, b) return a > b end); return t end,
  IsQuestFlaggedCompleted = function(id) return DONE[id] == true end,
  GetTitleForQuestID = function(id) return CACHE[id] end,
  RequestLoadQuestByID = function(id) REQUESTED[id] = (REQUESTED[id] or 0) + 1 end,
}
-- the client answers every request (the test calls ANSWER to let it happen)
function ANSWER(fireEvent)
  local n = 0
  for id in pairs(REQUESTED) do
    if TITLE[id] and not CACHE[id] then CACHE[id] = TITLE[id]; n = n + 1; if fireEvent then FIRE("QUEST_DATA_LOAD_RESULT", id, true) end end
  end
  return n
end

-- events: send one to every frame that listens
function FIRE(e, ...)
  for i = LIB_N0 + 1, #ALL do local f = ALL[i]; if f._scripts and f._scripts.OnEvent then f:Fire("OnEvent", e, ...) end end
end

-- bags: BAGS[bag][slot] = { itemID, name }
BAGS = { [0] = {} }
C_Container = {
  GetContainerNumSlots = function(bag) return BAGS[bag] and (BAGS[bag].n or 16) or 0 end,
  GetContainerItemInfo = function(bag, slot)
    local it = BAGS[bag] and BAGS[bag][slot]
    if not it then return nil end
    return { itemID = it[1], stackCount = it[3] or 1, hyperlink = "|cffffffff|Hitem:" .. it[1] .. "::::::::|h[" .. it[2] .. "]|h|r" }
  end,
}
C_Item = { GetItemIconByID = function(id) return "Interface\\Icons\\INV_Misc_Book_09" end }

-- maps: where each map sits in the world (yards): CONT[map] = continent, ORIGIN[map] = x, y of its top left corner; every map is 2500 wide and 2000 high
CONT, ORIGIN = {}, {}
for _, m in ipairs({ 1413, 1439, 1441, 1442, 1443, 1444, 1445, 1446, 1447, 1448, 1452, 1454 }) do CONT[m] = 1 end
local EK = { [1429] = { 0, 0 }, [1436] = { -2600, 300 }, [1431] = { 200, 2100 }, [1432] = { 2600, -1800 }, [1437] = { 2400, -3800 }, [1455] = { 2600, -2600 },
             [1420] = { -3000, -9800 }, [1421] = { -3200, -7600 }, [1422] = { -500, -11800 }, [1423] = { 1800, -11800 }, [1453] = { -400, 600 },
             [1458] = { -3000, -9800 } }
for m, p in pairs(EK) do ORIGIN[m] = p end
local i = 0
for _, m in ipairs({ 1413, 1439, 1441, 1442, 1443, 1444, 1445, 1446, 1447, 1448, 1452, 1454 }) do ORIGIN[m] = { (i % 4) * 2600, math.floor(i / 4) * 2100 }; i = i + 1 end
local n = 0
for _, m in ipairs({ 1416, 1417, 1418, 1419, 1425, 1427, 1428, 1434, 1435 }) do ORIGIN[m] = { 6000 + (n % 3) * 2600, (math.floor(n / 3)) * 2100 }; n = n + 1 end
PLAYER = { map = 1429, x = 0.5, y = 0.5 }                     -- where the player stands (a test moves it)
local function V(x, y) return { x = x, y = y, GetXY = function(s) return s.x, s.y end } end
function CreateVector2D(x, y) return V(x, y) end
C_Map = {
  GetBestMapForUnit = function() return PLAYER.map end,
  GetPlayerMapPosition = function(m) if PLAYER.off then return nil end return V(PLAYER.x, PLAYER.y) end,
  GetWorldPosFromMapPos = function(m, v)
    local o = ORIGIN[m]; if not o then return nil end
    return CONT[m] or 0, V(o[1] + v.x * 2500, o[2] + v.y * 2000)
  end,
  GetMapInfo = function(m) return nil end,
  CanSetUserWaypointOnMap = function(m) return true end,
  SetUserWaypoint = function(p) WAYPOINT = p end,
}
UiMapPoint = { CreateFromCoordinates = function(m, x, y) return { uiMapID = m, x = x, y = y } end }
C_SuperTrack = { SetSuperTrackedUserWaypoint = function(on) SUPER = on end }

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

# the hand-in quests of the books handed in: id -> title
def book_quests(sim, names, base=80000):
    for i, n in enumerate(names):
        sim.run("DONE[%d] = true; TITLE[%d] = %s" % (base + i, base + i, lua_str(n)))

def lua_str(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'

def build(style='firstclass', db='', ldb='', faction='Alliance', level=60, filler=0):
    """the suite plus the library, logged in. filler = number of unrelated completed quests (some old, some new)"""
    sim = Sim(bundle=BUNDLE)
    sim.run("MageSuiteDB = { style = '%s'%s }" % (style, db))
    for f in ['Theme', 'ThemeFCData', 'ThemeFC', 'ChangelogData', 'MageSuite']:
        sim.load(ROOT + '/MageSuite/%s.lua' % f)
    sim.run("LIB_N0 = #ALL")
    sim.run(STUBS)
    sim.run("FACTION = %r; PLAYER_LEVEL = %d" % (faction, level))
    for i in range(filler):
        sim.run("DONE[%d] = true; TITLE[%d] = 'Some Quest %d'" % (1000 + i * 7, 1000 + i * 7, i))
        sim.run("DONE[%d] = true; TITLE[%d] = 'A New Quest %d'" % (70000 + i, 70000 + i, i))
    sim.run("MageLibraryDB = { %s }" % ldb)
    return sim

def load_lib(sim):
    sim.load(ROOT + '/MageLibrary/MageLibraryData.lua')
    sim.load(ROOT + '/MageLibrary/MageLibrary.lua')
    sim.run("FIRE('PLAYER_LOGIN')")
    sim.run("SHOWHIDE_EVENTS = true")                 # (from here on, showing a window runs its OnShow, like the game)

def window(sim):
    l, t, r, b = sim.run("local l,t,r,b = RECT(MageLibraryFrame); return {l,t,r,b}").values()
    return (l, t, r, b)

def book_names(sim):
    return [str(b['n']) for b in tolua(sim.run("return MageLibrary.Books")).values()] if False else \
        list(sim.run("local t = {}; for i, b in ipairs(MageLibrary.Books) do t[i] = b.n end; return t").values())

def snapshot(sim, path, items=None):
    items, ties = sim.dump() if items is None else (items, [])
    cv = sim.render(window(sim), items=items)
    save(cv, path)
    return items, ties
