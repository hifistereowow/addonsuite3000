"""The addon list of the suite window scrolls: mouse wheel over the list moves it by one row, a thin indicator shows where you are,
the selected page is always scrolled into view, and a list that fits leaves the wheel to the options page.
Looks at all three window styles (First Class, Miami, Plain)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from preview import *

def check(name, cond, extra=''):
    print(('PASS ' if cond else 'FAIL ') + name + (' ' + str(extra) if extra else ''))
    return cond

LIB = ('MageSuite.Register("MageLibrary", { title = "Mage Library", icon = "Interface\\\\Icons\\\\INV_Misc_Book_09", '
       'version = "1.0", notes = "Bookcase.", options = {} })')

HELP = r'''
function ROWS()      -- shown rows: "index:title:top" relative to the window, in list order
  local kids = { MageSuite.listArea:GetChildren() }
  local wl, wt = RECT(MageSuiteFrame)
  local out = {}
  for i, b in ipairs(kids) do
    if b:IsShown() then
      local l, t, r, bt = RECT(b)
      out[#out + 1] = i .. ":" .. b.text:GetText() .. ":" .. math.floor(t - wt + 0.5) .. ":" .. math.floor(bt - wt + 0.5)
    end
  end
  return table.concat(out, "|")
end
function BAR()       -- scroll indicator: shown, thumb top and bottom relative to the track
  local bar = MageSuite.listBar
  if not bar then return "none" end
  if not bar:IsShown() then return "hidden" end
  local l, t, r, b = RECT(bar)
  local tl, tt, tr, tb = RECT(bar.thumb)
  return math.floor(tt - t + 0.5) .. ":" .. math.floor(b - tb + 0.5) .. ":" .. math.floor(tb - tt + 0.5)
end
function WHEEL(delta) MageSuite.listArea._scripts.OnMouseWheel(MageSuite.listArea, delta) end
function PANEWHEEL(delta) MageSuiteFrame._scripts.OnMouseWheel(MageSuiteFrame, delta) end
function ST() local s = MageSuite.ScrollState(); return s.pane .. ":" .. s.list .. ":" .. s.rows end
'''

def make(style='firstclass', db='', extra=0, page='MageIntel', library=True):
    sim = Sim(bundle='2.7.0')
    sim.run("MageSuiteDB = { style = '%s'%s }" % (style, db))
    for f in ['Theme', 'ThemeFCData', 'ThemeFC', 'ChangelogData', 'MageSuite']:
        sim.load(ROOT + '/MageSuite/%s.lua' % f)
    sim.run(PAGES)
    if library:
        sim.run(LIB)
    for i in range(extra):
        sim.run('MageSuite.Register("Extra%d", { title = "Extra Addon %d", version = "1.0", notes = "x", options = {} })' % (i + 1, i + 1))
    sim.run("MageSuite.Open('%s')" % page)
    sim.run(HELP)
    return sim

def rows(sim):
    s = sim.run("return ROWS()")
    out = []
    for part in s.split('|') if s else []:
        i, name, top, bot = part.split(':')
        out.append((int(i), name, int(top), int(bot)))
    return out

def idx(sim): return [r[0] for r in rows(sim)]
def st(sim):
    p, l, n = sim.run("return ST()").split(':'); return float(p), int(l), int(n)

ok = True

# ------------------------------------------------------------------ First Class, 9 rows (8 fit)
sim = make()
ok &= check('FC: no missing widget methods', not sim.missing(), sim.missing())
r = rows(sim)
ok &= check('FC: 9 addons, 8 rows visible, the last one is hidden', idx(sim) == list(range(1, 9)) and st(sim)[2] == 9, (idx(sim), st(sim)))
panel = sim.run("local l, t, r, b = RECT(MageSuite.FirstClass.ui.listPanel); local wl, wt = RECT(MageSuiteFrame); return math.floor(t - wt + 0.5) .. ':' .. math.floor(b - wt + 0.5)")
pt, pb = [int(x) for x in panel.split(':')]
ok &= check('FC: every visible row lies inside the glass panel', all(pt <= x[2] and x[3] <= pb for x in r), (pt, pb, [(x[2], x[3]) for x in r]))
ok &= check('FC: rows start at the old place (y 97) and keep their 35 px steps', r[0][2] == 97 and all(r[i + 1][2] - r[i][2] == 35 for i in range(len(r) - 1)), [x[2] for x in r])
b = sim.run("return BAR()")
ok &= check('FC: the scroll indicator shows, thumb at the top', b.startswith('0:'), b)
items, ties = sim.dump()
ok &= check('FC: no equal-level overlaps', not ties, ties[:5])
save(sim.render(window(sim), items=items), '/tmp/sl_fc_top.png')

sim.run("WHEEL(-1)")
r = rows(sim)
ok &= check('FC: wheel down moves the list by one row: rows 2-9, Suite settings visible', idx(sim) == list(range(2, 10)) and r[-1][1] == 'Suite settings', (idx(sim), r[-1]))
ok &= check('FC: after the move the rows sit in the same places', r[0][2] == 97 and r[-1][3] <= pb, [(x[2], x[3]) for x in r])
b = sim.run("return BAR()")
ok &= check('FC: thumb at the bottom of its track', b.split(':')[1] == '0', b)
items, ties = sim.dump()
ok &= check('FC: no equal-level overlaps when scrolled', not ties, ties[:5])
save(sim.render(window(sim), items=items), '/tmp/sl_fc_down.png')
sim.run("WHEEL(-1)"); sim.run("WHEEL(-3)")
ok &= check('FC: wheel down at the end stays at the end', idx(sim) == list(range(2, 10)), idx(sim))
sim.run("WHEEL(1)")
ok &= check('FC: wheel up moves back one row', idx(sim) == list(range(1, 9)), idx(sim))
sim.run("WHEEL(5)")
ok &= check('FC: wheel up at the top stays at the top', idx(sim) == list(range(1, 9)), idx(sim))

# the wheel on the list moves the list only, on the options page only the page
before = st(sim)
sim.run("PANEWHEEL(-1)")
after = st(sim)
ok &= check('FC: wheel over the options page scrolls the page and leaves the list alone', after[0] > before[0] and after[1] == before[1], (before, after))
sim.run("PANEWHEEL(1)")
sim.run("WHEEL(-1)")
ok &= check('FC: wheel over the list leaves the options page alone', st(sim)[0] == before[0] and st(sim)[1] == 2, st(sim))
sim.run("WHEEL(1)")

# a selected page is always in view
sim.run("MageSuite.Open('_suite')")
ok &= check('FC: opening Suite settings scrolls it into view', 9 in idx(sim) and st(sim)[1] == 2, (idx(sim), st(sim)))
sim.run("MageSuite.Open('DungeonUpgrades')")
ok &= check('FC: opening the first addon scrolls back up', idx(sim) == list(range(1, 9)) and st(sim)[1] == 1, (idx(sim), st(sim)))
sim.run("MageSuite.Open('MageLibrary')")
ok &= check('FC: a page that is already visible does not move the list', st(sim)[1] == 1, st(sim))
sim.run("MageSuite.Open('_suite')"); sim.run("MageSuite.Open('MageWand')")
ok &= check('FC: opening a page just above the visible rows moves by as little as possible', st(sim)[1] == 2 and 7 in idx(sim), (idx(sim), st(sim)))

# clicking a visible row selects it (its page is shown)
sim.run("MageSuite.Open('MageScrolls')")
sim.run("local b = ({ MageSuite.listArea:GetChildren() })[5]; b:Click()")
sel = sim.run("return MageSuiteDB.selected")
ok &= check('FC: clicking a row selects its page', sel == 'MageSheepFocus', sel)

# the window can still be dragged from the list
sim.run("MOVES = 0; MageSuiteFrame.StartMoving = function() MOVES = MOVES + 1 end; MageSuiteFrame.StopMovingOrSizing = function() MOVES = MOVES + 10 end")
sim.run("MageSuite.listArea._scripts.OnDragStart(MageSuite.listArea); MageSuite.listArea._scripts.OnDragStop(MageSuite.listArea)")
ok &= check('FC: dragging on the list moves the window', sim.run("return MOVES") == 11, sim.run("return MOVES"))

# an addon that registers later (the window already exists)
sim.run("MageSuite.Open('DungeonUpgrades')")
sim.run('MageSuite.Register("LateOne", { title = "Late One", version = "1", notes = "x", options = {} })')
sim.run('MageSuite.Register("LateTwo", { title = "Late Two", version = "1", notes = "x", options = {} })')
ok &= check('FC: addons that register later join the list (11 rows, 8 visible)', st(sim)[2] == 11 and len(idx(sim)) == 8, (st(sim), idx(sim)))
b1 = sim.run("return BAR()").split(':')
sim.run("WHEEL(-9)")
ok &= check('FC: now three more rows to scroll: last row visible at the end', st(sim)[1] == 4 and idx(sim)[-1] == 11, (st(sim), idx(sim)))
b2 = sim.run("return BAR()").split(':')
ok &= check('FC: thumb is shorter with more rows and sits at the bottom at the end', int(b1[2]) == int(b2[2]) and b2[1] == '0' and int(b1[2]) < 277 * 8 // 9, (b1, b2))
sim.run("MageSuite.Open('LateTwo')")
ok &= check('FC: opening the newest addon shows it', 11 in idx(sim) and st(sim)[1] == 4, (idx(sim), st(sim)))

# ------------------------------------------------------------------ First Class, a short list (no scrolling)
sim = make(library=False)
ok &= check('FC short list: 8 rows, all visible, no indicator', idx(sim) == list(range(1, 9)) and sim.run("return BAR()") == 'hidden', (idx(sim), sim.run("return BAR()")))
before = st(sim)
sim.run("WHEEL(-1)")
ok &= check('FC short list: the wheel over the list goes to the options page', st(sim)[0] > before[0] and st(sim)[1] == 1, (before, st(sim)))

# ------------------------------------------------------------------ Miami and Plain: 12 rows fit
for style, db, tag in (('miami', '', 'Miami'), ('firstclass', ', theme = false', 'Plain')):
    sim = make(style=style, db=db, extra=5)          # 7 + Library + 5 + Suite settings = 14 rows
    ok &= check('%s: no First Class scene' % tag, sim.run("return MageSuite.FirstClass.ui") is None)
    ok &= check('%s: 14 addons, 12 rows visible' % tag, st(sim)[2] == 14 and idx(sim) == list(range(1, 13)), (st(sim), idx(sim)))
    r = rows(sim)
    ok &= check('%s: rows at the old places (y 52, 34 px steps)' % tag, r[0][2] == 52 and all(r[i + 1][2] - r[i][2] == 34 for i in range(len(r) - 1)), [x[2] for x in r])
    ok &= check('%s: rows end above the bottom edge of the window' % tag, r[-1][3] <= 500 - 20, r[-1])
    b = sim.run("return BAR()")
    ok &= check('%s: indicator shows, thumb at the top' % tag, b.startswith('0:'), b)
    items, ties = sim.dump()
    ok &= check('%s: no equal-level overlaps' % tag, not ties, ties[:5])
    save(sim.render(window(sim), items=items), '/tmp/sl_%s_top.png' % tag.lower())
    sim.run("WHEEL(-1)")
    ok &= check('%s: wheel down: rows 2-13' % tag, idx(sim) == list(range(2, 14)), idx(sim))
    sim.run("WHEEL(-9)")
    ok &= check('%s: at the end the last row (Suite settings) is visible' % tag, idx(sim) == list(range(3, 15)) and rows(sim)[-1][1] == 'Suite settings', (idx(sim), rows(sim)[-1]))
    ok &= check('%s: thumb at the bottom' % tag, sim.run("return BAR()").split(':')[1] == '0', sim.run("return BAR()"))
    items, ties = sim.dump()
    save(sim.render(window(sim), items=items), '/tmp/sl_%s_end.png' % tag.lower())
    sim.run("MageSuite.Open('MageGems')")
    ok &= check('%s: opening a page above scrolls up to it' % tag, st(sim)[1] == 2 and 2 in idx(sim), (idx(sim), st(sim)))
    sim.run("MageSuite.Open('DungeonUpgrades')")
    ok &= check('%s: and to the top' % tag, st(sim)[1] == 1, st(sim))
    before = st(sim)
    sim.run("PANEWHEEL(-1)")
    ok &= check('%s: wheel over the options page does not move the list' % tag, st(sim)[1] == 1, (before, st(sim)))

    sim = make(style=style, db=db)                    # 9 rows: everything fits
    ok &= check('%s short list: 9 rows, no indicator' % tag, idx(sim) == list(range(1, 10)) and sim.run("return BAR()") == 'hidden', (idx(sim), sim.run("return BAR()")))
    before = st(sim)
    sim.run("WHEEL(-1)")
    ok &= check('%s short list: wheel over the list goes to the options page' % tag, st(sim)[0] > before[0] and st(sim)[1] == 1, (before, st(sim)))
    items, ties = sim.dump()
    save(sim.render(window(sim), items=items), '/tmp/sl_%s_short.png' % tag.lower())

print()
print('ALL PASSED' if ok else 'SOME FAILED')
sys.exit(0 if ok else 1)
