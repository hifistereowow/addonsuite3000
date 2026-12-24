"""The status dot in the addon list of the suite window: green while an addon is switched on, grey when it is switched off.

An addon says so with  active = function() return true | false, "why" end  when it registers. The dot follows at once when an
option of the open page is used, twice a second for anything that is switched somewhere else (a slash command, a button in
the addon's own window), and when the window opens. A tooltip on the row says Active or Switched off and why.
Looks at all three window styles (First Class, Miami, Plain), and at the five real addons that have such a switch.

    python tools/tests_status.py
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wowsim import Sim, ROOT

passed = failed = 0


def check(name, cond, extra=''):
    global passed, failed
    if cond:
        passed += 1
    else:
        failed += 1
    print(('PASS ' if cond else 'FAIL ') + name + (' ' + str(extra) if extra and not cond else ''))
    return cond


ADDONS = r'''
FLAG = { b = true, c = false, f = true }
local Suite = MageSuite
local function reg(id, title, def)
  def.title = title; def.icon = "Interface\\Icons\\INV_Misc_Gear_01"; def.version = "1"; def.notes = "n"; def.options = def.options or {}
  Suite.Register(id, def)
end
reg("AddonA", "A no switch", {})
reg("AddonB", "B on", { active = function() return FLAG.b end })
reg("AddonC", "C off", { active = function() return FLAG.c, "Switched off for a test." end })
reg("AddonD", "D nil", { active = function() return nil end })
reg("AddonE", "E broken", { active = function() error("boom") end })
reg("AddonF", "F with switch", { active = function() return FLAG.f, "Tick Enabled on its page." end,
  options = { { type = "toggle", label = "Enabled", get = function() return FLAG.f end, set = function(v) FLAG.f = v end } } })

function ROW(title) for _, b in ipairs({ MageSuite.listArea:GetChildren() }) do if b.text and b.text:GetText() == title then return b end end end
function DOT(title)                          -- "green" | "grey", plus the glow of the First Class dot
  local b = ROW(title)
  local fc = b.fc
  local t = (fc and fc.dot) or b.dot
  local c = t._vc
  local kind = (c[2] > 0.8 and c[1] < 0.5) and "green" or ((math.abs(c[1] - c[2]) < 0.06 and c[1] > 0.4 and c[1] < 0.55) and "grey" or "other")
  if fc and fc.glow then kind = kind .. (fc.glow:IsShown() and "+glow" or "+noglow") end
  return kind
end
TIPLINES = {}
GameTooltip.SetOwner = function() TIPLINES = {} end
GameTooltip.SetText = function(_, t) TIPLINES[#TIPLINES + 1] = t end
GameTooltip.AddLine = function(_, t) TIPLINES[#TIPLINES + 1] = t end
HIDES = 0
GameTooltip.Hide = function() HIDES = HIDES + 1 end
function TIP(title) TIPLINES = {}; ROW(title):Fire('OnEnter'); return table.concat(TIPLINES, " | ") end
function TICKER_RUN(dt) for _, ch in ipairs({ MageSuiteFrame:GetChildren() }) do if ch._scripts and ch._scripts.OnUpdate then ch._scripts.OnUpdate(ch, dt) end end end
'''


def make(style='firstclass', db=''):
    sim = Sim(bundle='2.9.1')
    sim.run("MageSuiteDB = { style = '%s'%s }" % (style, db))
    for f in ['Theme', 'ThemeFCData', 'ThemeFC', 'ChangelogData', 'MageSuite']:
        sim.load(ROOT + '/MageSuite/%s.lua' % f)
    sim.run(ADDONS)
    sim.run("MageSuite.Open('AddonF')")
    return sim


def dots(sim, *titles):
    return [sim.run("return DOT(%r)" % t.replace("'", "\\'")).replace('+glow', '').replace('+noglow', '') for t in titles]


def missing(sim):
    return {k: v for k, v in sim.missing().items() if k != 'SetSelected'}      # (a feature probe of the classic rows, see tests_escape.py)


for style, db, label in (('firstclass', '', 'First Class'), ('miami', '', 'Miami'), ('firstclass', ', theme = false', 'Plain')):
    sim = make(style, db)
    fc = label == 'First Class'
    check('[%s] the window builds, no missing widget methods' % label, not missing(sim), missing(sim))
    check('[%s] an addon without a switch is green' % label, dots(sim, 'A no switch') == ['green'])
    check('[%s] an addon that is on is green' % label, dots(sim, 'B on') == ['green'])
    check('[%s] an addon that is off is grey' % label, dots(sim, 'C off') == ['grey'], dots(sim, 'C off'))
    check('[%s] an answer of nil counts as on' % label, dots(sim, 'D nil') == ['green'])
    check('[%s] a switch that fails counts as on (never greys an addon by mistake)' % label, dots(sim, 'E broken') == ['green'])
    check('[%s] the Suite settings row stays green' % label, dots(sim, 'Suite settings') == ['green'])
    if fc:
        check('[First Class] the green dot glows, the grey one does not',
              sim.run("return DOT('B on')") == 'green+glow' and sim.run("return DOT('C off')") == 'grey+noglow', (sim.run("return DOT('B on')"), sim.run("return DOT('C off')")))
    items, ties = sim.dump()
    check('[%s] nothing overlaps' % label, not ties, ties[:3])

    # a switch used somewhere else shows within half a second
    sim.run("FLAG.b = false; FLAG.c = true")
    check('[%s] nothing changes by itself before the next look' % label, dots(sim, 'B on', 'C off') == ['green', 'grey'])
    sim.run("TICKER_RUN(0.2)")
    check('[%s] 0.2 seconds are too early' % label, dots(sim, 'B on', 'C off') == ['green', 'grey'])
    sim.run("TICKER_RUN(0.4)")
    check('[%s] after half a second the dots follow' % label, dots(sim, 'B on', 'C off') == ['grey', 'green'], dots(sim, 'B on', 'C off'))
    if fc:
        check('[First Class] ... glow with them', sim.run("return DOT('B on')") == 'grey+noglow' and sim.run("return DOT('C off')") == 'green+glow')
    sim.run("FLAG.b = true; FLAG.c = false; MageSuite.RefreshStatus()")
    check('[%s] RefreshStatus repaints at once' % label, dots(sim, 'B on', 'C off') == ['green', 'grey'])

    # opening the window paints again
    sim.run("FLAG.b = false; MageSuiteFrame._scripts.OnShow(MageSuiteFrame)")
    check('[%s] opening the window repaints' % label, dots(sim, 'B on') == ['grey'])
    sim.run("FLAG.b = true; MageSuite.RefreshStatus()")

    # an option of the open page: the dot follows at once
    cb = sim.run("for i, f in ipairs(ALL) do if f._type == 'CheckButton' and f:IsShown() and f._scripts and f._scripts.OnClick then return i end end")
    check('[%s] the page of F has its Enabled box' % label, cb is not None)
    sim.run("local f = ALL[%d]; f:SetChecked(false); f._scripts.OnClick(f)" % cb)
    check('[%s] unticking Enabled turns the dot grey at once' % label, sim.run("return FLAG.f") is False and dots(sim, 'F with switch') == ['grey'], dots(sim, 'F with switch'))
    sim.run("local f = ALL[%d]; f:SetChecked(true); f._scripts.OnClick(f)" % cb)
    check('[%s] ticking it turns the dot green again' % label, sim.run("return FLAG.f") is True and dots(sim, 'F with switch') == ['green'])

    # tooltips
    check('[%s] tooltip: no switch' % label, sim.run("return TIP('A no switch')") == 'A no switch | Active | This addon has no on/off switch.', sim.run("return TIP('A no switch')"))
    check('[%s] tooltip: on' % label, sim.run("return TIP('B on')") == 'B on | Active', sim.run("return TIP('B on')"))
    check('[%s] tooltip: off, with the reason' % label, sim.run("return TIP('C off')") == 'C off | Switched off | Switched off for a test.', sim.run("return TIP('C off')"))
    check('[%s] tooltip: a failing switch is simply active' % label, sim.run("return TIP('E broken')") == 'E broken | Active', sim.run("return TIP('E broken')"))
    check('[%s] tooltip: none for the Suite settings row' % label, sim.run("return TIP('Suite settings')") == '')
    check('[%s] leaving a row hides the tooltip' % label, sim.run("HIDES = 0; ROW('B on'):Fire('OnLeave'); return HIDES") == 1)

    # a new addon registers while the window exists: the rows are rebuilt and painted
    sim.run('MageSuite.Register("AddonG", { title = "G late", icon = "x", version = "1", notes = "n", options = {}, active = function() return false, "late and off" end })')
    check('[%s] an addon that registers later gets its dot' % label, dots(sim, 'G late') == ['grey'] and dots(sim, 'B on', 'C off', 'A no switch') == ['green', 'grey', 'green'], dots(sim, 'G late', 'B on', 'C off', 'A no switch'))

    # the API
    r = sim.run("local a, b = MageSuite.IsActive('AddonC'); local c = MageSuite.IsActive('AddonB'); local d = MageSuite.IsActive('Nobody'); local e = MageSuite.IsActive('AddonE'); return { a, b, c, d, e }")
    check('[%s] IsActive: answers and reason, unknown ids and failures count as on' % label, r[1] is False and r[2] == 'Switched off for a test.' and r[3] is True and r[4] is True and r[5] is True, dict(r))
    check('[%s] still no missing widget methods' % label, not missing(sim), missing(sim))

# the status code is safe before any window exists
sim = Sim(bundle='2.9.1')
sim.run("MageSuiteDB = { style = 'miami' }")
for f in ['Theme', 'ThemeFCData', 'ThemeFC', 'ChangelogData', 'MageSuite']:
    sim.load(ROOT + '/MageSuite/%s.lua' % f)
sim.run('MageSuite.Register("Early", { title = "Early", icon = "x", version = "1", notes = "n", options = {}, active = function() return false end })')
check('no window yet: RefreshStatus and IsActive work', sim.run("MageSuite.RefreshStatus(); local on = MageSuite.IsActive('Early'); return on") is False)

# the files: no private data, documented
src = open(ROOT + '/MageSuite/MageSuite.lua', encoding='utf-8').read()
check('the Register notes at the top of MageSuite.lua mention active and RefreshStatus', 'active  = function() return true end' in src and 'MageSuite.RefreshStatus()' in src)

# ---------------------------------------------------------------- the real addons that have a switch
# (their own test files check the switch itself; here: each one registers an active() that follows it)
for name, folder in (('MageWand', 'MageWand'), ('MageIntel', 'MageIntel'), ('MageTrade', 'MageTrade'), ('MageReagents', 'MageReagents'), ('MagePortals', 'MagePortals')):
    text = open(ROOT + '/%s/%s.lua' % (folder, name if name != 'MagePortals' else 'MagePortalsUI'), encoding='utf-8').read()
    check('%s registers an active() with a reason for the tooltip' % name, 'active = function()' in text and ('on its page' in text or 'switched off' in text.lower() or 'Not watching' in text))

# MageTrade has no test file of its own: load it with the hub
sim = Sim(bundle='2.9.1')
sim.run("MageSuiteDB = { style = 'miami' }")
for f in ['Theme', 'ThemeFCData', 'ThemeFC', 'ChangelogData', 'MageSuite']:
    sim.load(ROOT + '/MageSuite/%s.lua' % f)
sim.run('''
function UnitClass() return "Mage", "MAGE" end
function InCombatLockdown() return false end
MageTradeDB = {}
''')
try:
    sim.load(ROOT + '/MageTrade/MageTrade.lua')
    sim.run("MageTrade_RegisterSuite()")
    r = sim.run("local def = MageSuite.registry.MageTrade; local on1 = MageSuite.IsActive('MageTrade'); MageTradeDB.enabled = false; local on2, why = MageSuite.IsActive('MageTrade'); MageTradeDB.enabled = true; local on3 = MageSuite.IsActive('MageTrade'); return { on1, on2, why, on3 }")
    check('MageTrade: on by default, grey when "Show the buttons" is off, green again', r[1] is True and r[2] is False and r[4] is True and 'Show the buttons while trading' in r[3], dict(r))
except Exception as e:                                                                          # pragma: no cover
    check('MageTrade loads in the simulation', False, repr(e)[:200])

print('\n%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
