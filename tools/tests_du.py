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

# before / after: the Miami and Plain looks must not change. Needs a copy of the earlier DungeonUpgrades.lua
# (set DU_BEFORE to its path); without it this part is skipped.
old = os.environ.get('DU_BEFORE', '/tmp/DungeonUpgrades_before.lua')
if os.path.exists(old):
    for style, db, name in (('miami', '', 'Miami'), ('firstclass', ', theme = false', 'Plain')):
        a = build(style=style, db=db, du=old); show(a); ia, _ = a.dump(); ca = a.render(window(a), items=ia)
        b = build(style=style, db=db); show(b); ib, _ = b.dump(); cb = b.render(window(b), items=ib)
        ok &= check('%s look pixel identical to the previous version' % name, ca.shape == cb.shape and float(abs(ca - cb).max()) == 0.0, float(abs(ca - cb).max()))
else:
    print('SKIP before/after comparison (no file at %s, set DU_BEFORE)' % old)

# no MageSuite at all (DungeonUpgrades alone)
sim4 = Sim(bundle='2.4.0')
sim4.run(STUBS)
sim4.run("DungeonUpgradesDB = {}")
sim4.load(ROOT + '/DungeonUpgrades/DungeonUpgradesData.lua')
n0 = int(sim4.run("return #ALL"))
sim4.load(ROOT + '/DungeonUpgrades/DungeonUpgrades.lua')
sim4.run("""for i = %d + 1, #ALL do local f = ALL[i]; if f._scripts and f._scripts.OnEvent then f:Fire('OnEvent', 'PLAYER_LOGIN') end end""" % n0)
show(sim4)
ok &= check('standalone (no Addon Suite 3000): window builds', sim4.run("return DungeonUpgradesFrame ~= nil") is True)
print('ALL OK' if ok else 'SOME FAILED')
