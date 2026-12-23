"""Build the Intellect (Mage Intel) window in the widget simulation with a made-up group and draw it."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wowsim import *

BUNDLE = json.load(open(ROOT + '/versions.json'))['bundle']     # (the version the simulation pretends to run)

STUBS = r'''
IN_COMBAT, SHIFT, TIME, RAID, NUM = false, false, 100, false, 1
SOUNDS = 0
SAID = {}                                   -- what the addons print to the chat window
function print(...)
  local t = {}
  for i = 1, select('#', ...) do t[#t + 1] = tostring((select(i, ...))) end
  SAID[#SAID + 1] = table.concat(t, ' ')
end
function GetTime() return TIME end
function InCombatLockdown() return IN_COMBAT end
function IsShiftKeyDown() return SHIFT end
function PlaySound() SOUNDS = SOUNDS + 1 end
function IsInRaid() return RAID end
function GetNumGroupMembers() return NUM end
function GetRaidRosterInfo() return nil end
RAID_CLASS_COLORS = {
  MAGE = { colorStr = "ff3fc7eb" }, PRIEST = { colorStr = "ffffffff" }, WARLOCK = { colorStr = "ff8788ee" }, DRUID = { colorStr = "ffff7c0a" },
  PALADIN = { colorStr = "fff48cba" }, SHAMAN = { colorStr = "ff0070dd" }, HUNTER = { colorStr = "ffaad372" }, WARRIOR = { colorStr = "ffc69b6d" },
  ROGUE = { colorStr = "fffff468" }, DEATHKNIGHT = { colorStr = "ffc41e3a" },
}
-- a made-up group: GROUP[unit] = { name, class, buff (has the buff), remain (seconds left), here (same area), range }
GROUP = {}
local function U(u) return GROUP[u] end
function UnitExists(u) return GROUP[u] ~= nil end
function UnitName(u) return GROUP[u] and GROUP[u].name end
function UnitClass(u) local g = GROUP[u or "player"]; if not g then return nil end return g.class:sub(1, 1) .. g.class:sub(2):lower(), g.class end
function UnitIsConnected(u) return GROUP[u] ~= nil and GROUP[u].online ~= false end
function UnitIsDeadOrGhost(u) return GROUP[u] ~= nil and GROUP[u].dead == true end
function UnitIsUnit(a, b) if a == b then return true end return GROUP[a] ~= nil and GROUP[b] ~= nil and GROUP[a].name == GROUP[b].name end
function UnitIsVisible(u) return GROUP[u] ~= nil and GROUP[u].here ~= false end
function UnitInRange(u) return GROUP[u] ~= nil and GROUP[u].range ~= false end
function UnitGUID(u) return GROUP[u] and ("Player-1-" .. GROUP[u].name) end
local IDS = { [27126] = "Arcane Intellect", [27127] = "Arcane Brilliance" }
function IsPlayerSpell(id) return IDS[id] ~= nil end
C_Spell = { GetSpellName = function(id) return IDS[id] end, IsSpellInRange = function(_, u) return GROUP[u] ~= nil and GROUP[u].range ~= false end,
            GetSpellInfo = function() return nil end }
C_UnitAuras = { GetAuraDataBySpellName = function(u, name)
  local g = GROUP[u]
  if g and g.buff and (name == "Arcane Intellect" or name == "Arcane Brilliance") then
    return { name = name, expirationTime = g.remain and (TIME + g.remain) or 0 }
  end
end }
POWDER = 12
C_Item = { GetItemCount = function() return POWDER end }
-- timers are queued: FLUSH(seconds) moves the clock and runs what is due
PENDING, TICKERS = {}, {}
C_Timer.After = function(d, fn) PENDING[#PENDING + 1] = { at = TIME + (d or 0), fn = fn } end
C_Timer.NewTicker = function(d, fn) TICKERS[#TICKERS + 1] = fn; return { Cancel = function() end } end
function FLUSH(dt)
  TIME = TIME + (dt or 0)
  for _ = 1, 20 do
    local due, rest = {}, {}
    for _, p in ipairs(PENDING) do if p.at <= TIME then due[#due + 1] = p else rest[#rest + 1] = p end end
    PENDING = rest
    if #due == 0 then break end
    for _, p in ipairs(due) do p.fn() end
  end
end
-- GROUP from a compact list: { {name, class, buff, remain, here, range}, ... }; the first entry is you
function SETGROUP(list, raid)
  GROUP = {}
  RAID = raid and true or false
  NUM = #list
  for i, m in ipairs(list) do
    local u = (i == 1) and "player" or ((raid and "raid" or "party") .. (raid and i or (i - 1)))
    if raid and i > 1 then u = "raid" .. i end
    GROUP[u] = { name = m[1], class = m[2], buff = m[3], remain = m[4], here = m[5] ~= false, range = m[6] ~= false }
  end
end
'''

# names, classes, has the buff, seconds left, same area, in range
MANY = [("Arcanus", "MAGE", True, None), ("Holyshot", "PRIEST", False, None), ("Stabby", "ROGUE", False, None),
        ("Treehugger", "DRUID", True, 100), ("Soulsip", "WARLOCK", False, None), ("Shockwave", "SHAMAN", True, 50),
        ("Pewpew", "HUNTER", False, None), ("Lightbringer", "PALADIN", False, None), ("Bonkmaster", "WARRIOR", False, None)]


def lua_group(members, raid=False):
    rows = []
    for m in members:
        name, cls, buff, remain = m[:4]
        here = m[4] if len(m) > 4 else True
        rng = m[5] if len(m) > 5 else True
        rows.append('{ "%s", "%s", %s, %s, %s, %s }' % (name, cls, 'true' if buff else 'false', 'nil' if remain is None else remain,
                                                       'true' if here else 'false', 'true' if rng else 'false'))
    return 'SETGROUP({ %s }, %s)' % (', '.join(rows), 'true' if raid else 'false')


def build(style='firstclass', db='', idb='', members=None, raid=False, fc_pictures=True, suite=True, intel=None, login=True):
    """members: see MANY.  style: firstclass / miami / plain.  fc_pictures False = leave the new pictures out (older Media folder).
    suite False = Mage Intel on its own (no Addon Suite 3000)."""
    sim = Sim(bundle=BUNDLE)
    sim.run(STUBS)
    if suite:
        sim.run("MageSuiteDB = { style = '%s'%s }" % (style, db))
        for f in ['Theme', 'ThemeFCData', 'ThemeFC', 'ChangelogData', 'MageSuite']:
            sim.load(ROOT + '/MageSuite/%s.lua' % f)
        if not fc_pictures:
            sim.run("for _, k in ipairs({ 'mi_bg_top', 'mi_bg_mid', 'mi_bg_bot', 'mi_glass', 'mi_title' }) do MageSuite.FCData[k] = nil end")
    sim.run(lua_group(members if members is not None else MANY, raid))
    sim.run("MageIntelDB = { %s }" % idb)
    n0 = int(sim.run("return #ALL"))
    sim.run("MI_N0 = %d" % n0)
    sim.load(intel or (ROOT + '/MageIntel/MageIntel.lua'))
    if login:
        sim.run("""for i = %d + 1, #ALL do local f = ALL[i]; if f._scripts and f._scripts.OnEvent then f:Fire('OnEvent', 'PLAYER_LOGIN') end end""" % n0)
        settle(sim)
    return sim


def settle(sim, n=3):
    """let the timers run: a missing buff counts after 2.5 seconds"""
    for _ in range(n):
        sim.run("FLUSH(3)")


def window(sim):
    l, t, r, b = sim.run("local l,t,r,b = RECT(MageIntelFrame); return {l,t,r,b}").values()
    return (l, t, r, b)


def snap(sim, path, scale=3):
    items, ties = sim.dump()
    save(sim.render(window(sim), scale=scale, items=items), path)
    return items, ties


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else '/tmp/mi.png'
    style = sys.argv[2] if len(sys.argv) > 2 else 'firstclass'
    t = float(sys.argv[3]) if len(sys.argv) > 3 else 0.0
    sim = build(style)
    if t:
        sim.run("MageSuite.FirstClass.miUI.Animate(%f)" % t)
    items, ties = sim.dump()
    win = window(sim)
    print('window', win, 'items', len(items), 'ties', ties[:10])
    print('shown', sim.run("return MageIntelFrame:IsShown()"), 'missing methods', sim.missing())
    save(sim.render(win, scale=3, items=items), out)
