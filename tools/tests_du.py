import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from du_preview import *

LUAHELP = """
function BTEXT(f)
  if f._fs then return f._fs._text end
  for _, r in ipairs(f._regions) do if r._type == 'FontString' then return r._text end end
end
"""

def check(name, cond, extra=''):
    print(('PASS ' if cond else 'FAIL ') + name + (' ' + str(extra) if extra else ''))
    return cond

def click_text(sim, text):
    sim.run(LUAHELP)
    return sim.run("""
      local n = 0
      for _, f in ipairs(ALL) do
        if (f._type == 'Button' or f._type == 'CheckButton') and BTEXT(f) == %r and f:IsVisible() then f:Click(); n = n + 1 end
      end
      return n""" % text)

def snap(sim, path):
    items, ties = sim.dump()
    save(sim.render(window(sim), items=items), path)
    return items, ties

ok = True
# 1. First Class window
sim = build()
show(sim)
items, ties = sim.dump()
ok &= check('First Class window built', sim.run("return MageSuite.FirstClass.duUI ~= nil") is True)
ok &= check('no missing widget methods', not sim.missing(), sim.missing())
ok &= check('no equal-level overlaps', not ties, ties[:5])
ok &= check('no unstyled template art', not [i for i in items if i.get('tpl')])
ok &= check('window size 860 x 650', tuple(round(v) for v in (lambda w: (w[2] - w[0], w[3] - w[1]))(window(sim))) == (860, 650), window(sim))
ok &= check('16 rows on screen', sim.run("local n = 0; for _, r in ipairs(DungeonUpgradesFrame.rows) do if r:IsShown() then n = n + 1 end end return n") == 16)
ok &= check('stock title hidden / not created', sim.run("for _, f in ipairs(REG) do if f._type=='FontString' and f._text=='Dungeon Upgrades' then return false end end return true") is True)
snap(sim, '/tmp/du_items.png')

# 2. tabs
ok &= check('Dungeons button found', click_text(sim, 'Dungeons') == 1)
ok &= check('dungeons tab: header changed', sim.run("for _, f in ipairs(REG) do if f._type=='FontString' and f._text=='VALUE PER RUN' and f:IsVisible() then return true end end return false") is True)
ok &= check('dungeons tab: expand button hidden', sim.run("for _, f in ipairs(ALL) do if f._type=='Button' and BTEXT(f)=='Expand all' then return f:IsShown() end end") is False)
_, ties = snap(sim, '/tmp/du_dungeons.png')
ok &= check('dungeons tab: no ties', not ties, ties[:3])
click_text(sim, 'By slot')
ok &= check('back on items', sim.run("for _, f in ipairs(REG) do if f._type=='FontString' and f._text=='DROPPED BY' and f:IsVisible() then return true end end return false") is True)

# 3. sort cycles
before = sim.run("for _, f in ipairs(ALL) do if f._type=='Button' and BTEXT(f) and BTEXT(f):find('^Sort') then return BTEXT(f) end end")
click_text(sim, before)
after = sim.run("for _, f in ipairs(ALL) do if f._type=='Button' and BTEXT(f) and BTEXT(f):find('^Sort') then return BTEXT(f) end end")
ok &= check('sort button cycles', before != after, (before, after))

# 4. expand all + scroll
click_text(sim, 'Expand all')
sim.run("DungeonUpgradesFrame:Fire('OnMouseWheel', -1)")
sim.run("DungeonUpgradesFrame:Fire('OnMouseWheel', -1)")
_, ties = snap(sim, '/tmp/du_scrolled.png')
ok &= check('scrolled: no ties', not ties)
ok &= check('scroll indicator visible', sim.run("local sb; for _, f in ipairs(ALL) do if f._type=='Frame' and f._w==3 and f._h==352 then sb = f end end return sb and sb:IsShown() or false") is True)

# 5. opacity
for _ in range(5):
    click_text(sim, '-')
a = sim.run("return DungeonUpgradesDB.cfg.alpha")
ok &= check('opacity steps down to 50 %', abs(a - 0.5) < 1e-6, a)
ok &= check('picture fades with the opacity (scene, glass, border)', all(abs(sim.run("local u = MageSuite.FirstClass.duUI; return u.made[%d]._alpha or 1" % k) - v) < 1e-6 for k, v in ((1, 0.5), (2, 0.5))), [sim.run("return MageSuite.FirstClass.duUI.made[%d]._alpha" % k) for k in (1, 2)])
ok &= check('texts and buttons keep full opacity', sim.run("local f = DungeonUpgradesFrame; return (f._alpha or 1)") == 1 and all((r._alpha or 1) == 1 for r in sim.lua.eval("DungeonUpgradesFrame.rows").values()))
snap(sim, '/tmp/du_alpha.png')
for _ in range(9):
    click_text(sim, '-')
ok &= check('opacity stops at 20 %', abs(sim.run("return DungeonUpgradesDB.cfg.alpha") - 0.2) < 1e-6, sim.run("return DungeonUpgradesDB.cfg.alpha"))
for _ in range(9):
    click_text(sim, '+')
ok &= check('opacity back to 100 %', abs(sim.run("return DungeonUpgradesDB.cfg.alpha") - 1.0) < 1e-6)

# 6. animation
for t in (0.0, 0.9, 2.2, 5.3, 9.1, 33.7):
    sim.run("MageSuite.FirstClass.duUI.Animate(%f)" % t)
items, ties = snap(sim, '/tmp/du_anim.png')
ok &= check('animation runs without errors / missing methods', not sim.missing(), sim.missing())
sim.run("MageSuite.Theme.SetAnimated(false)")
ok &= check('animation switch stops the driver', sim.run("return MageSuite.FirstClass.duUI.driver:IsShown()") is False)
sim.run("MageSuite.Theme.SetAnimated(true)")
ok &= check('animation switch starts the driver', sim.run("return MageSuite.FirstClass.duUI.driver:IsShown()") is True)

# 7. fallbacks
for style, db, name in (('miami', '', 'miami'), ('firstclass', ', theme = false', 'plain')):
    s2 = build(style=style, db=db)
    show(s2)
    ok &= check('style %s: no First Class scene' % name, s2.run("return MageSuite.FirstClass.duUI") is None)
    ok &= check('style %s: 19 rows' % name, s2.run("local n = 0; for _, r in ipairs(DungeonUpgradesFrame.rows) do if r:IsShown() then n = n + 1 end end return n") == 19)
    items, ties = s2.dump()
    save(s2.render(window(s2), items=items), '/tmp/du_%s.png' % name)

# broken pictures -> message + Miami look
s3 = build(drop="MageSuite.FCData.du_title = nil")
show(s3)
ok &= check('missing picture: falls back to Miami (no First Class scene)', s3.run("return MageSuite.FirstClass.duUI") is None)
ok &= check('missing picture: window is 860 wide classic', abs((lambda w: w[2] - w[0])(window(s3)) - 860) < 1)
ok &= check('missing picture: 19 rows', s3.run("local n = 0; for _, r in ipairs(DungeonUpgradesFrame.rows) do if r:IsShown() then n = n + 1 end end return n") == 19)
items, ties = s3.dump(); save(s3.render(window(s3), items=items), '/tmp/du_fallback.png')

# 8. readability: the item names (blue = rare, purple = epic) sit on a dark base in the First Class look
import numpy as np

def lin(v): return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
def lum(rgb): r, g, b = (lin(float(c)) for c in rgb); return 0.2126 * r + 0.7152 * g + 0.0722 * b
def contrast(a, b):
    la, lb = lum(a), lum(b)
    la, lb = max(la, lb), min(la, lb)
    return (la + 0.05) / (lb + 0.05)
RARE, EPIC = (0, 0x70 / 255, 0xdd / 255), (0xa3 / 255, 0x35 / 255, 0xee / 255)       # the game's colours of rare and epic items

TABS = r"""
function BTN(text) for _, f in ipairs(ALL) do if f._type == 'Button' and BTEXT(f) == text then return f end end end
function CLICKROW(i, button) local r = DungeonUpgradesFrame.rows[i]; r._scripts.OnClick(r, button or 'LeftButton') end
"""

def fresh(**kw):
    s_ = build(**kw)
    show(s_)
    s_.run(LUAHELP); s_.run(TABS)
    return s_

def under_names(s_):
    """the colour of the picture behind the name and the 'best item' column of every line that is not a group head, drawn without any text"""
    s_.run("for _, r in ipairs(REG) do if r._type == 'FontString' then r:Hide() end end")
    items_, _ = s_.dump()
    win = window(s_)
    cv = s_.render(win, items=items_)
    out = []
    for i in range(1, int(s_.run("return #DungeonUpgradesFrame.rows")) + 1):
        if not s_.run("local r = DungeonUpgradesFrame.rows[%d]; return r:IsShown() and not r.bg:IsShown()" % i):
            continue
        rl, rt, rr, rb = s_.run("return RECT(DungeonUpgradesFrame.rows[%d])" % i)
        for col in ('name', 'src'):
            l, t, r_, b = s_.run("return RECT(DungeonUpgradesFrame.rows[%d].%s)" % (i, col))
            x0, x1 = int((l - win[0]) * 2) + 4, int((min(r_, l + 220) - win[0]) * 2) - 4
            y0, y1 = int((rt - win[1]) * 2) + 6, int((rb - win[1]) * 2) - 6
            out.append(cv[y0:y1, x0:x1].reshape(-1, 3).mean(0))
    return out

def worst(colors):
    return min(min(contrast(RARE, c), contrast(EPIC, c)) for c in colors)

PAGES = (('by slot', [], 3.6), ('dungeons', ["BTN('Dungeons'):Click()"], 3.6), ('Top 5, dungeons', ["BTN('Top 5'):Click()"], 3.0),
         ('Top 5, bosses', ["BTN('Top 5'):Click()", "CLICKROW(1)"], 3.0), ('Top 5, items', ["BTN('Top 5'):Click()", "CLICKROW(1)", "CLICKROW(1)"], 3.0))
for label, steps, need in PAGES:
    sr = fresh()
    for st in steps: sr.run(st)
    cols = under_names(sr)
    w = worst(cols)
    ok &= check('First Class %s: blue and purple names keep a contrast of %.1f:1 on every line (worst %.2f, %d places)' % (label, need, w, len(cols)), len(cols) >= 10 and w >= need, round(w, 2))

sr = fresh()
rows_ = int(sr.run("return #DungeonUpgradesFrame.rows"))
shown = [i for i in range(1, rows_ + 1) if sr.run("return DungeonUpgradesFrame.rows[%d]:IsShown()" % i)]
heads = [i for i in shown if sr.run("return DungeonUpgradesFrame.rows[%d].bg:IsShown()" % i)]
ok &= check('dark base: every line has a plate, a group head shows none, every other line shows it', len(heads) >= 1 and all(sr.run("return DungeonUpgradesFrame.rows[%d].plate ~= nil" % i) for i in range(1, rows_ + 1)) and
            all((sr.run("return DungeonUpgradesFrame.rows[%d].plate:IsShown()" % i) is True) == (i not in heads) for i in shown), (len(shown), heads))
pr, pg, pb, pa = (sr.run("return DungeonUpgradesFrame.rows[%d].plate._color and DungeonUpgradesFrame.rows[%d].plate._color[%d]" % (shown[1], shown[1], k)) or 0 for k in (1, 2, 3, 4))
ok &= check('dark base: near black and mostly opaque (plate colour %.2f %.2f %.2f, opacity %.2f)' % (pr, pg, pb, pa), lum((pr, pg, pb)) < 0.01 and pa >= 0.8)
for lvl, name in ((0.5, '50 %'), (0.2, '20 %'), (1.0, '100 %')):
    sr.run("DungeonUpgradesDB.cfg.alpha = %s; DungeonUpgradesFrame.ApplyAlpha()" % lvl)
    al = [sr.run("return DungeonUpgradesFrame.rows[%d].plate._alpha or 1" % i) for i in shown if i not in heads]
    ok &= check('dark base follows the window opacity (%s)' % name, all(abs(a - lvl) < 1e-6 for a in al), set(al))
for style, db, name in (('miami', '', 'Miami'), ('firstclass', ', theme = false', 'Plain')):
    s2 = fresh(style=style, db=db)
    ok &= check('%s look: no plates (the window is dark already)' % name, all(s2.run("return DungeonUpgradesFrame.rows[%d].plate == nil" % i) for i in range(1, 20)))

# the Top 5 tab is covered by tests_top5.py (levels, sorting, switch, parts of Dire Maul and co.)
ok &= check('First Class window: Top 5 button next to the other tabs',
            sim.run("for _, f in ipairs(ALL) do if f._type=='Button' and BTEXT(f)=='Top 5' then return f:IsShown() end end return false") is True)

# no MageSuite at all (DungeonUpgrades alone)
sim4 = Sim(bundle=BUNDLE)
sim4.run(STUBS)
sim4.run("DungeonUpgradesDB = {}")
sim4.load(ROOT + '/DungeonUpgrades/DungeonUpgradesData.lua')
n0 = int(sim4.run("return #ALL"))
sim4.load(ROOT + '/DungeonUpgrades/DungeonUpgrades.lua')
sim4.run("""for i = %d + 1, #ALL do local f = ALL[i]; if f._scripts and f._scripts.OnEvent then f:Fire('OnEvent', 'PLAYER_LOGIN') end end""" % n0)
show(sim4)
ok &= check('standalone (no Addon Suite 3000): window builds', sim4.run("return DungeonUpgradesFrame ~= nil") is True)
print('ALL OK' if ok else 'SOME FAILED')
