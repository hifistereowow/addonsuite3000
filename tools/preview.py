import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wowsim import *

PAGES = r'''
local Suite = MageSuite
Suite.Register("DungeonUpgrades", { title = "Dungeon Upgrades", icon = "Interface\\Icons\\INV_Misc_Gear_01", version = "3.5", notes = "Shows upgrade tracks for dungeon gear.", options = {} })
Suite.Register("MageGems", { title = "Mage Gems", icon = "Interface\\Icons\\INV_Misc_Gem_01", version = "1.7", notes = "Mana gem helper.", options = {} })
local grp = {}
for i = 1, 8 do local on = i <= 3; grp[i] = { label = "Group " .. i, get = function() return on end, set = function(v) on = v end } end
local flt, warn, mins = true, true, 5
Suite.Register("MageIntel", { title = "Intellect Buffs", icon = "Interface\\Icons\\Spell_Holy_MagicalSentry", version = "1.5",
  notes = "Shows who is missing Arcane Intellect, with a one-click buff button.",
  open = function() end,
  commands = { "/mi", "/mi groups 1 2 3", "/mi debug" },
  options = {
    { type = "header", label = "Raid groups" },
    { type = "toggle", label = "Only track the groups ticked below", get = function() return flt end, set = function(v) flt = v end },
    { type = "chips", items = grp, perRow = 8 },
    { type = "header", label = "Warnings" },
    { type = "toggle", label = "Warn when a buff has less than", get = function() return warn end, set = function(v) warn = v end },
    { type = "stepper", label = "Rebuff when under (minutes)", min = 0, max = 15, step = 1, fmt = "%d min", get = function() return mins end, set = function(v) mins = v end },
    { type = "choice", label = "Side of the window", values = { "left", "right" }, get = function() return "right" end, set = function() end },
    { type = "button", label = "Reset groups", func = function() end },
    { type = "button", label = "Check now", primary = true, func = function() end },
    { type = "text", label = "Click a group to switch it on or off." },
  } })
Suite.Register("MageScrolls", { title = "Mage Scrolls", icon = "Interface\\Icons\\INV_Scroll_01", version = "1.9.1", notes = "Scroll helper.", options = {} })
Suite.Register("MageSheepFocus", { title = "Sheep Focus", icon = "Interface\\Icons\\Spell_Nature_Polymorph", version = "2.1", notes = "x", options = {} })
Suite.Register("MageTrade", { title = "Trade Food and Water", icon = "Interface\\Icons\\INV_Misc_Food_73CinnamonRoll", version = "1.1.1", notes = "x", options = {} })
Suite.Register("MageWand", { title = "Mage Wand", icon = "Interface\\Icons\\INV_Wand_07", version = "1.1", notes = "x", options = {} })
'''

def build(style='firstclass', page='MageIntel', t=None, db='', bundle='2.3.0'):
    sim = Sim(bundle=bundle)
    sim.run("MageSuiteDB = { style = '%s'%s }" % (style, db))
    for f in ['Theme', 'ThemeFCData', 'ThemeFC', 'ChangelogData', 'MageSuite']:
        sim.load(ROOT + '/MageSuite/%s.lua' % f)
    sim.run(PAGES)
    sim.run("MageSuite.Open('%s')" % page)
    if t is not None:
        sim.run("MageSuite.FirstClass.ui.Animate(%f)" % t)
    return sim

def window(sim):
    l, t, r, b = sim.run("local l,t,r,b = RECT(MageSuiteFrame); return {l,t,r,b}").values()
    return (l, t, r, b)

if __name__ == '__main__':
    page = sys.argv[1] if len(sys.argv) > 1 else 'MageIntel'
    t = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
    out = sys.argv[3] if len(sys.argv) > 3 else '/tmp/preview.png'
    sim = build(page=page, t=t)
    items, ties = sim.dump()
    win = window(sim)
    print('window', win, 'items', len(items), 'ties', ties[:20])
    print('missing methods', sim.missing())
    cv = sim.render(win, items=items)
    save(cv, out)
