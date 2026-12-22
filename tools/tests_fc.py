import os, sys, io, contextlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from preview import *

LUAHELP = """
function BTEXT(f)
  if f._fs then return f._fs._text end
  for _, r in ipairs(f._regions) do if r._type == 'FontString' then return r._text end end
end
"""
def click_text(sim, text):
    sim.run(LUAHELP)
    n = sim.run("""
      local n = 0
      for _, f in ipairs(ALL) do
        if (f._type == 'Button' or f._type == 'CheckButton') and BTEXT(f) == %r and f:IsVisible() then f:Click(); n = n + 1 end
      end
      return n""" % text)
    return n

def check(name, cond, extra=''):
    print(('PASS ' if cond else 'FAIL ') + name + (' ' + str(extra) if extra else ''))
    return cond

ok = True
# 1. default build
sim = build(page='MageIntel', t=0)
ok &= check('window built, first class active', sim.run("return MageSuite.FirstClass.ui ~= nil") is True)
ok &= check('no missing widget methods', not sim.missing(), sim.missing())
items, ties = sim.dump()
ok &= check('no equal-level overlaps', not ties, ties[:5])
# leftovers of the stock templates (bright green placeholder = unstyled template art)
left = [i for i in items if i.get('tpl')]
ok &= check('no unstyled template art visible', not left, [(i.get('owner'), round(i['l']), round(i['t']), round(i['r']-i['l']), round(i['b']-i['t'])) for i in left])

# 2. interactions
grp4 = sim.run("return nil")
n = click_text(sim, 'Group 4')
ok &= check('click Group 4 chip found', n == 1, n)
# verify with the rendering of selected state: read through the page function via registry
sel = sim.run("local d = MageSuite.registry['MageIntel']; local o = d.options; for _, x in ipairs(o) do if x.type=='chips' then return x.items[4].get() end end")
ok &= check('Group 4 switched on', sel is True, sel)
click_text(sim, 'Group 4')
sel = sim.run("local d = MageSuite.registry['MageIntel']; for _, x in ipairs(d.options) do if x.type=='chips' then return x.items[4].get() end end")
ok &= check('Group 4 switched off again', sel is False, sel)

# stepper plus
ok &= check('stepper + button found', click_text(sim, '+') == 1)
v = sim.run("""for _, f in ipairs(REG) do if f._type=='FontString' and f._text=='6 min' and f:IsVisible() then return true end end return false""")
ok &= check('stepper + increments to 6 min', v is True, v)

# open another page, scrolls
sim.run("MageSuite.Open('MageScrolls')")
sim.run("MageSuite.Open('_suite')")
items, ties = sim.dump()
ok &= check('suite page: no ties', not ties, ties[:3])
save(sim.render(window(sim), items=items), '/tmp/pv_suite.png')

# changelog overlay
sim.run("MageSuite.ShowChangelog(true)")
items, ties = sim.dump()
save(sim.render(window(sim), items=items), '/tmp/pv_clog.png')
sim.run("MageSuite.ShowChangelog(false)")

# style cycling: footer pill click
before = sim.run("return MageSuiteDB.style")
sim.run(LUAHELP)
sim.run("""for _, f in ipairs(ALL) do if f._type=='Button' and BTEXT(f) and BTEXT(f):find('First Class') and f:IsVisible() then f:Click() end end""")
after = sim.run("return MageSuiteDB.style")
popup = sim.run("return CALLS.popup")
ok &= check('footer pill cycles style', before != after or popup is not None, (before, after, popup))

# 3. fallbacks
for style, db in (('miami', ''), ('firstclass', ', theme = false')):
    sim2 = build(style=style, page='MageIntel', db=db)
    ui = sim2.run("return MageSuite.FirstClass.ui")
    ok &= check('style %s%s -> no First Class scene' % (style, db), ui is None, ui)
    items, ties = sim2.dump()
    save(sim2.render(window(sim2), items=items), '/tmp/pv_%s.png' % ('plain' if db else style))

# failing build -> Miami look
sim3 = Sim()
sim3.run("MageSuiteDB = { style = 'firstclass' }")
for f in ['Theme', 'ThemeFCData', 'ThemeFC', 'ChangelogData']:
    sim3.load(ROOT + '/MageSuite/%s.lua' % f)
sim3.run("MageSuite.FCData.bg_top = nil")
buf = io.StringIO()
sim3.load(ROOT + '/MageSuite/MageSuite.lua')
sim3.run(PAGES)
sim3.run("MageSuite.Open('MageIntel')")
ui = sim3.run("return MageSuite.FirstClass.ui")
ok &= check('broken scene data -> fallback, window still opens', ui is None and sim3.run("return MageSuiteFrame:IsShown()") is True, ui)
items, ties = sim3.dump()
save(sim3.render(window(sim3), items=items), '/tmp/pv_fallback.png')
print('ALL OK' if ok else 'SOME FAILED')
