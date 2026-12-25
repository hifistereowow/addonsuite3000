"""Checks for the Intellect (Mage Intel) window: the First Class look, the Miami and plain looks, the fallbacks, the cast button,
the states (many, one, nobody, nobody in range), moving, animation switch, and that the pictures and the numbers in the code agree."""
import os, re, sys, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mi_preview import *
sys.path.insert(0, ROOT + '/art')

OLD = os.environ.get('MI_OLD', '/tmp/mi_old.lua')            # the window of the version before (optional): Miami / plain must stay the same

LUAHELP = """
function TEXTS(pattern)
  local n = 0
  for _, r in ipairs(REG) do if r._type == 'FontString' and r._text ~= '' and r:IsVisible() and r._text:find(pattern) then n = n + 1 end end
  return n
end
function VC(tex) return tex._vc end
"""

ok = True
count = [0, 0]


def check(name, cond, extra=''):
    global ok
    count[0 if cond else 1] += 1
    print(('PASS ' if cond else 'FAIL ') + name + (' ' + str(extra).replace('\n', ' / ') if extra and not cond else ''))
    ok &= bool(cond)
    return cond


def rect(sim, expr):
    r = sim.run("local l,t,r,b = RECT(%s); if not l then return nil end; return {l,t,r,b}" % expr)
    return tuple(r.values()) if r else None


def size(sim, expr):
    r = rect(sim, expr)
    return (round(r[2] - r[0], 2), round(r[3] - r[1], 2)) if r else None


def inside(a, b, tol=0.6):
    return a[0] >= b[0] - tol and a[1] >= b[1] - tol and a[2] <= b[2] + tol and a[3] <= b[3] + tol


def new(style='firstclass', **kw):
    db = kw.pop('db', '')
    if style == 'plain':
        style, db = 'miami', ', theme = false' + db
    sim = build(style, db=db, **kw)
    sim.run(LUAHELP)
    return sim


def update(sim):
    sim.run("SlashCmdList.MAGEINTEL('check')")
    settle(sim)


def group(sim, members, raid=False):
    sim.run(lua_group(members, raid))
    update(sim)


def said(sim):
    return [str(x) for x in sim.run("return SAID").values()]


def textures_ok(items):
    bad = []
    for it in items:
        f = it.get('file')
        if isinstance(f, str) and 'MageSuite' in f and 'Media' in f:
            p = MEDIA + f.replace('\\', '/').split('Media/')[-1]
            if not (os.path.exists(p) or os.path.exists(p + '.tga')):
                bad.append(f)
    return bad


PRIEST_ONLY = [("Arcanus", "MAGE", True, None), ("Holyshot", "PRIEST", False, None), ("Treehugger", "DRUID", True, 1000)]
ALL_OK = [("Arcanus", "MAGE", True, None), ("Holyshot", "PRIEST", True, 1500), ("Treehugger", "DRUID", True, 1000)]
FAR = [("Arcanus", "MAGE", True, None), ("Holyshot", "PRIEST", False, None, True, False)]

# ------------------------------------------------------------------------------------------------ 1. the First Class window
print('== First Class look')
sim = new()
ok &= check('window built in the First Class look', sim.run("return MageSuite.FirstClass.miUI ~= nil") is True)
ok &= check('window is shown (someone is missing)', sim.run("return MageIntelFrame:IsShown()") is True)
items, ties = sim.dump()
win = window(sim)
ok &= check('no missing widget methods', not sim.missing(), sim.missing())
ok &= check('no equal-level overlaps', not ties, ties[:5])
ok &= check('no unstyled template art', not [i for i in items if i.get('tpl')])
ok &= check('window size 300 x 210', size(sim, 'MageIntelFrame') == (300, 210), size(sim, 'MageIntelFrame'))
ok &= check('every picture file exists', not textures_ok(items), textures_ok(items))
ok &= check('the stock title is not created (the sign is part of the picture)',
            sim.run("for _, r in ipairs(REG) do if r._type == 'FontString' and r._text == 'Intellect' then return false end end return true") is True)
ok &= check('the neon sign picture is used', any(isinstance(i.get('file'), str) and i['file'].endswith('fc_mi_title.tga') for i in items))
ok &= check('the glass picture is used', any(isinstance(i.get('file'), str) and i['file'].endswith('fc_mi_glass.tga') for i in items))
ok &= check('Miami skin not applied', sim.run("return MageIntelFrame.themed == nil") is True)
ok &= check('no loose Miami art', sim.run("return MageIntelFrame.art == nil") is True)

# no holes: the background pictures must cover the whole window (a hole would show the game behind it)
cv_ = sim.render(win, scale=2, bg=(0.0, 1.0, 0.0), items=items)
holes = int(((cv_[..., 1] > 0.9) & (cv_[..., 0] < 0.2) & (cv_[..., 2] < 0.2)).sum())
ok &= check('the background covers the whole window (no holes)', holes == 0, '%d pixels show through' % holes)

# layout: panel, button, names, info
panel, btn = rect(sim, 'MageSuite.FirstClass.miUI.panel'), rect(sim, 'MageIntelButton')
names, info = rect(sim, 'MageIntelFrame.names'), rect(sim, 'MageIntelFrame.info')
rel = lambda r: tuple(round(v - win[i % 2], 1) for i, v in enumerate(r))
ok &= check('panel at 12,50 size 276 x 108', rel(panel) == (12, 50, 288, 158), rel(panel))
ok &= check('button inside the panel', inside(btn, panel), (rel(btn), rel(panel)))
ok &= check('button 44 x 44', size(sim, 'MageIntelButton') == (44, 44))
ok &= check('names inside the panel', inside(names, panel), (rel(names), rel(panel)))
ok &= check('info inside the panel', inside(info, panel), (rel(info), rel(panel)))
ok &= check('names right of the button', names[0] > btn[2], (names[0], btn[2]))
ok &= check('names end above the info line (5 lines)', names[3] < info[1], (rel(names), rel(info)))
ok &= check('names text: 4 names and "+2 more"', sim.run("return MageIntelFrame.names:GetText()") ==
            "|cffffffffHolyshot|r\n|cffff7c0aTreehugger|r |cffffb333" + "2m|r\n|cff8788eeSoulsip|r\n|cff0070ddShockwave|r |cffffb333" + "1m|r\n|cffaaaaaa+2 more|r",
            sim.run("return MageIntelFrame.names:GetText()"))
ok &= check('names font 12 with shadow, info font 10', sim.run("return MageIntelFrame.names._size == 12 and MageIntelFrame.info._size == 10") is True)
ok &= check('info: one line, does not wrap', sim.run("return MageIntelFrame.info._wrap == false") is True)
ok &= check('info says what a click does', 'Arcane Brilliance' in sim.run("return MageIntelFrame.info:GetText()"), sim.run("return MageIntelFrame.info:GetText()"))
ok &= check('count shows 6', sim.run("return MageIntelButton.count:GetText()") == '6')
# text is on top of the art
lvl = sim.run("return { MageIntelFrame.names._parent._level, MageSuite.FirstClass.miUI.level, MageIntelButton._level, MageSuite.FirstClass.miUI.panel._level }")
ok &= check('texts and button are above the glass', lvl[1] > lvl[4] and lvl[2] >= lvl[1] and lvl[3] > lvl[4], list(lvl.values()))

# the secure button
ok &= check('button is the global MageIntelButton, child of the window', sim.run("return MageIntelButton._parent == MageIntelFrame and MageIntelButton:GetName() == 'MageIntelButton'") is True)
ok &= check('button type is macro', sim.run("return MageIntelButton:GetAttribute('type')") == 'macro')
ok &= check('6 in range and powder: casts Arcane Brilliance', sim.run("return MageIntelButton:GetAttribute('macrotext')") == '/cast Arcane Brilliance',
            sim.run("return MageIntelButton:GetAttribute('macrotext')"))
src = open(ROOT + '/MageIntel/MageIntel.lua', encoding='utf-8').read()
ok &= check('source: secure template, named MageIntelButton, clicks', 'CreateFrame("Button", "MageIntelButton", f, "SecureActionButtonTemplate")' in src and 'b:RegisterForClicks("AnyUp", "AnyDown")' in src)
ok &= check('source: the binding name for the button is unchanged', '"BINDING_NAME_CLICK MageIntelButton:LeftButton"' in src or 'BINDING_NAME_CLICK MageIntelButton:LeftButton' in src)
ring = sim.run("return MageIntelButton.fc.ring.p[1]._vc")
ok &= check('ring is mint when a cast is possible', abs(ring[1] - 0.2) < 1e-6 and abs(ring[2] - 1) < 1e-6 and abs(ring[3] - 0.75) < 1e-6, list(ring.values()))
ok &= check('icon in colour when a cast is possible', sim.run("return MageIntelButton.icon._desat") is False)

# one person: Arcane Intellect on that person
group(sim, PRIEST_ONLY)
ok &= check('one missing: macro is Arcane Intellect on that unit', sim.run("return MageIntelButton:GetAttribute('macrotext')") == '/cast [@party1,help,nodead] Arcane Intellect',
            sim.run("return MageIntelButton:GetAttribute('macrotext')"))
ok &= check('one missing: no count', sim.run("return MageIntelButton.count:GetText()") == '')
ok &= check('one missing: one name, no "more"', sim.run("return MageIntelFrame.names:GetText()") == '|cffffffffHolyshot|r')
_, ties = snap(sim, '/tmp/mi_one.png')
ok &= check('one missing: no ties', not ties, ties[:3])

# nobody in range: grey icon, pink ring, no macro
group(sim, FAR)
ok &= check('nobody in range: macro empty', sim.run("return MageIntelButton:GetAttribute('macrotext')") == '')
ok &= check('nobody in range: icon grey', sim.run("return MageIntelButton.icon._desat") is True)
ring = sim.run("return MageIntelButton.fc.ring.p[1]._vc")
ok &= check('nobody in range: ring is pink', abs(ring[1] - 1) < 1e-6 and abs(ring[2] - 0.25) < 1e-6 and abs(ring[3] - 0.5) < 1e-6, list(ring.values()))
ok &= check('nobody in range: info says so', 'Nobody in range' in sim.run("return MageIntelFrame.info:GetText()"), sim.run("return MageIntelFrame.info:GetText()"))
ok &= check('nobody in range: name is marked (far)', '(far)' in sim.run("return MageIntelFrame.names:GetText()"))
snap(sim, '/tmp/mi_far.png')

# everyone buffed: hidden by default, shown with the setting off
group(sim, ALL_OK)
ok &= check('everyone buffed: window hidden', sim.run("return MageIntelFrame:IsShown()") is False)
sim2 = new(members=ALL_OK, idb='hideWhenOk = false')
ok &= check('everyone buffed + setting off: window shown with the message', sim2.run("return MageIntelFrame:IsShown()") is True and
            'Everyone is buffed' in sim2.run("return MageIntelFrame.names:GetText()"))
ok &= check('everyone buffed: icon picture set and grey', sim2.run("return MageIntelButton.icon._file ~= nil and MageIntelButton.icon._desat") is True)
_, ties = snap(sim2, '/tmp/mi_ok.png')
ok &= check('everyone buffed: no ties', not ties, ties[:3])
sim3 = new(idb='enabled = false')
ok &= check('disabled in the options: window hidden', sim3.run("return MageIntelFrame:IsShown()") is False)

# a raid: members are named raid1.. and the list still fits
raid = [("Arcanus", "MAGE", True, None)] + [("Raider%d" % i, ["PRIEST", "DRUID", "WARLOCK", "SHAMAN", "HUNTER", "PALADIN"][i % 6], False, None) for i in range(1, 15)]
sim4 = new(members=raid, raid=True)
n = sim4.run("return MageIntelFrame.names:GetText()")
ok &= check('raid: 4 names and "+10 more"', n.count('\n') == 4 and '+10 more' in n, n)
ok &= check('raid: count shows 14', sim4.run("return MageIntelButton.count:GetText()") == '14')
a, b = rect(sim4, 'MageIntelFrame.names'), rect(sim4, 'MageIntelFrame.info')
ok &= check('raid: names end above the info line', a[3] < b[1], (a, b))

# long texts of the info line fit in one line (the real font is about 15 % wider than the stand-in)
for label, powder, members in (('12 in range, 120 powder', 120, [("Arcanus", "MAGE", True, None)] + [("Raider%d" % i, "PRIEST", False, None) for i in range(1, 13)]),
                               ('nobody in range, long name', 5, [("Arcanus", "MAGE", True, None), ("Averylongname", "PRIEST", False, None, True, False)])):
    s = new(members=members, raid=len(members) > 5)
    s.run("POWDER = %d" % powder)
    update(s)
    w = s.run("return MageIntelFrame.info:GetStringWidth()")
    ok &= check('info fits (%s): %.0f px' % (label, w), w * 1.15 <= 256, s.run("return MageIntelFrame.info:GetText()"))

# ------------------------------------------------------------------------------------------------ 2. moving and position
print('== moving')
sim = new()
sim.run("MOVED = 0; MageIntelFrame.StartMoving = function() MOVED = MOVED + 1 end")
sim.run("SHIFT = false; MageIntelFrame:Fire('OnDragStart')")
ok &= check('drag without shift does not move the window', sim.run("return MOVED") == 0)
sim.run("SHIFT = true; MageIntelFrame:Fire('OnDragStart')")
ok &= check('shift + drag moves it', sim.run("return MOVED") == 1)
sim.run("MageIntelFrame:Fire('OnDragStop')")
ok &= check('the position is saved', sim.run("return type(MageIntelDB.pos) == 'table' and #MageIntelDB.pos == 4") is True)
sim = new(idb="pos = { 'TOPLEFT', 'TOPLEFT', 100, -200 }")
r = rect(sim, 'MageIntelFrame')
ok &= check('a saved position is applied', (round(r[0]), round(r[1])) == (100, 200), r)
sim = new()
# the hub's "Reset position" button (the registration is run again with a stand-in that keeps the button's function)
sim.run("MageIntelDB.pos = { 'TOPLEFT', 'TOPLEFT', 5, -5 }")
reset = sim.run("""
  local fn
  local orig = MageSuite.Register
  MageSuite.Register = function(id, def) if id == 'MageIntel' then for _, o in ipairs(def.options) do if o.label == 'Reset position' then fn = o.func end end end end
  MageIntel_RegisterSuite()
  MageSuite.Register = orig
  fn()
  return MageIntelDB.pos == nil""")
ok &= check('"Reset position" in the options clears the saved position', reset is True)
p = sim.run("return { MageIntelFrame:GetPoint() }")
ok &= check('... and puts the window back (centre, 140 up)', list(p.values())[0] == 'CENTER' and list(p.values())[4] == 140, list(p.values()))

# the ON/OFF switch of the page and the status dot of the suite list: green while tracking is on, grey when it is switched off
sim = new()
r = sim.run("local on, why = MageSuite.IsActive('MageIntel'); return { on, why }")
ok &= check('suite dot: tracking on = green', r[1] is True, dict(r))
ok &= check('the page has no "Enabled" box any more (the ON/OFF button replaces it)',
            sim.run("for _, o in ipairs(MageSuite.registry.MageIntel.options) do if o.label == 'Enabled' then return false end end return true") is True)
sim.run("MageSuite.registry.MageIntel.switch.set(false)")
r = sim.run("local on, why = MageSuite.IsActive('MageIntel'); return { on, why }")
ok &= check('suite dot: switched off = grey, with the reason', r[1] is False and 'switched off' in r[2] and 'Buff tracking' in r[2], dict(r))
ok &= check('... the window is hidden', sim.run("return MageIntelFrame:IsShown()") is False)
sim.run("MageSuite.registry.MageIntel.switch.set(true)")
ok &= check('suite dot: switched on again = green', sim.run("local on = MageSuite.IsActive('MageIntel'); return on") is True)
sim.run("SlashCmdList.MAGEINTEL('off')")
ok &= check('/mi off switches it off', sim.run("local on = MageSuite.IsActive('MageIntel'); return on") is False)
sim.run("SlashCmdList.MAGEINTEL('on')")
ok &= check('/mi on switches it on', sim.run("local on = MageSuite.IsActive('MageIntel'); return on") is True)

# ------------------------------------------------------------------------------------------------ 3. new warning once, then quiet
print('== warning')
sim = new(members=[("Arcanus", "MAGE", True, None), ("Holyshot", "PRIEST", True, 1500)])
ok &= check('start: nobody missing, no sound', sim.run("return SOUNDS") == 0)
sim.run(lua_group([("Arcanus", "MAGE", True, None), ("Holyshot", "PRIEST", False, None), ("Soulsip", "WARLOCK", False, None)]))
sim.run("SlashCmdList.MAGEINTEL('check')"); sim.run("FLUSH(3)")          # (the buff has to stay missing for 2.5 seconds)
ok &= check('two people lose the buff: one sound', sim.run("return SOUNDS") == 1, sim.run("return SOUNDS"))
ok &= check('the alert names them', sim.run("return TEXTS('^INTELLECT: Holyshot, Soulsip')") == 1)
update(sim)
ok &= check('the next check is quiet', sim.run("return SOUNDS") == 1)
sim.run("FLUSH(5)")
ok &= check('the alert goes away after 3 seconds', sim.run("return TEXTS('^INTELLECT')") == 0)

# combat: the secure button's macro is left alone
print('== combat')
sim = new()
before = sim.run("return MageIntelButton:GetAttribute('macrotext')")
sim.run("IN_COMBAT = true")
sim.run(lua_group([("Arcanus", "MAGE", True, None), ("Holyshot", "PRIEST", False, None)]))
sim.run("SlashCmdList.MAGEINTEL('check')"); settle(sim)
ok &= check('in combat the macro is not changed', sim.run("return MageIntelButton:GetAttribute('macrotext')") == before)
ok &= check('in combat the window text is not rebuilt', sim.run("return MageIntelFrame.names:GetText()"). count('\n') == 4)
sim.run("IN_COMBAT = false")
update(sim)
ok &= check('after combat it follows again', sim.run("return MageIntelButton:GetAttribute('macrotext')") == '/cast [@party1,help,nodead] Arcane Intellect',
            sim.run("return MageIntelButton:GetAttribute('macrotext')"))

# ------------------------------------------------------------------------------------------------ 4. animation
print('== animation')
sim = new()
ui = "MageSuite.FirstClass.miUI"
ok &= check('animation runs by default', sim.run("return %s.driver:IsShown()" % ui) is True)
for t in (0.4, 1.7, 3.3, 7.9, 12.5):
    sim.run("%s.Animate(%s)" % (ui, t))
    its, ties = sim.dump()
    wl, wt, wr, wb = win
    stray = [i for i in its if isinstance(i.get('file'), str) and 'fc_' in i['file'] and (i['r'] < wl - 40 or i['l'] > wr + 40 or i['b'] < wt - 40 or i['t'] > wb + 40)]
    bad = [i for i in its if i['k'] == 'tex' and i.get('tc') and any(v != v for v in i['tc'])]
    ok &= check('t = %s: no stray pictures, no broken texture coordinates, no ties' % t, not stray and not bad and not ties, (len(stray), len(bad), ties[:2]))
sim.run("MageSuite.Theme.SetAnimated(false)")
ok &= check('animation off: the driver stops', sim.run("return %s.driver:IsShown()" % ui) is False)
sim.run("MageSuite.Theme.SetAnimated(true)")
ok &= check('animation on again', sim.run("return %s.driver:IsShown()" % ui) is True)
sim = new(db=', animate = false')
ok &= check('saved "animation off" is respected at the start', sim.run("return %s.driver:IsShown()" % ui) is False)
sim.run("%s.Animate(0)" % ui)
ok &= check('... and the scene stands still', sim.run("return MageIntelFrame:IsShown()") is True)
snap(sim, '/tmp/mi_still.png')

# the driver only runs while the window shows (it is a child of the window)
ok &= check('the driver is a child of the window', sim.run("return %s.driver._parent == MageIntelFrame" % ui) is True)
src_fc = open(ROOT + '/MageSuite/ThemeFC.lua', encoding='utf-8').read()

# ------------------------------------------------------------------------------------------------ 5. Miami and plain
print('== Miami and plain')
for label, style in (('Miami', 'miami'), ('plain', 'plain')):
    sim = new(style)
    its, ties = sim.dump()
    ok &= check('%s: no First Class parts' % label, sim.run("return MageSuite.FirstClass.miUI == nil") is True and
                not [i for i in its if isinstance(i.get('file'), str) and 'fc_mi' in i['file']])
    ok &= check('%s: window 250 x 134' % label, size(sim, 'MageIntelFrame') == (250, 134), size(sim, 'MageIntelFrame'))
    ok &= check('%s: title "Intellect" is there' % label, sim.run("return MageIntelFrame.title ~= nil and MageIntelFrame.title:GetText() == 'Intellect'") is True)
    ok &= check('%s: button 44 x 44 at 14, 34' % label, size(sim, 'MageIntelButton') == (44, 44) and
                tuple(round(v - rect(sim, 'MageIntelFrame')[i]) for i, v in enumerate(rect(sim, 'MageIntelButton')[:2])) == (14, 34))
    ok &= check('%s: names and info exist and nothing overlaps' % label, rect(sim, 'MageIntelFrame.names')[3] < rect(sim, 'MageIntelFrame.info')[1],
                (rect(sim, 'MageIntelFrame.names'), rect(sim, 'MageIntelFrame.info')))
    ok &= check('%s: skinned like before' % label, sim.run("return (MageIntelFrame.themed == true) == %s" % ('true' if style == 'miami' and label == 'Miami' else 'false')) is True)
    ok &= check('%s: no missing widget methods, no ties' % label, not sim.missing() and not ties, (sim.missing(), ties[:3]))
    ring = sim.run("return MageIntelButton.border._bbc")
    ok &= check('%s: classic coloured border' % label, ring is not None and abs(ring[2] - 1) < 1e-6)
    snap(sim, '/tmp/mi_%s.png' % label.lower())

if os.path.exists(OLD):
    print('== compared with the window of the version before')
    for label, style in (('Miami', 'miami'), ('plain', 'plain')):
        a, b = new(style), new(style, intel=OLD)
        for what in ('MageIntelButton', 'MageIntelFrame.names', 'MageIntelFrame.title'):
            ra, rb = rect(a, what), rect(b, what)
            wa, wb = rect(a, 'MageIntelFrame'), rect(b, 'MageIntelFrame')
            ok &= check('%s: %s is at the same place in the window' % (label, what),
                        tuple(round(ra[i] - wa[i % 2], 1) for i in range(4)) == tuple(round(rb[i] - wb[i % 2], 1) for i in range(4)), (ra, rb))
        ok &= check('%s: same width, same text' % label, size(a, 'MageIntelFrame')[0] == size(b, 'MageIntelFrame')[0] and
                    a.run("return MageIntelFrame.names:GetText()") == b.run("return MageIntelFrame.names:GetText()") and
                    a.run("return MageIntelFrame.info:GetText()") == b.run("return MageIntelFrame.info:GetText()"))
        ok &= check('%s: same macro' % label, a.run("return MageIntelButton:GetAttribute('macrotext')") == b.run("return MageIntelButton:GetAttribute('macrotext')"))
else:
    print('SKIP comparison with the previous version (no file at %s)' % OLD)

# ------------------------------------------------------------------------------------------------ 6. fallbacks
print('== fallbacks')
sim = new(fc_pictures=False)
ok &= check('pictures missing: the Miami window is built', sim.run("return MageSuite.FirstClass.miUI == nil and MageIntelFrame.themed == true") is True)
ok &= check('pictures missing: size back to 250 x 134', size(sim, 'MageIntelFrame') == (250, 134), size(sim, 'MageIntelFrame'))
msg = [m for m in said(sim) if 'First Class look could not be built' in m]
ok &= check('pictures missing: a message says why', len(msg) == 1 and 'mi_bg_top' in msg[0] or len(msg) == 1 and 'picture' in msg[0], msg)
ok &= check('pictures missing: Miami look in use', 'Using the Miami look' in (msg[0] if msg else ''))
its, ties = sim.dump()
ok &= check('pictures missing: nothing of the First Class window is drawn', not [i for i in its if isinstance(i.get('file'), str) and 'fc_mi' in i['file']])
ok &= check('pictures missing: the button still works', sim.run("return MageIntelButton:GetAttribute('macrotext')") == '/cast Arcane Brilliance')
ok &= check('pictures missing: the window is fine', not ties and not sim.missing(), (ties[:3], sim.missing()))

# an error in the middle of the build (the sign picture has no file name): what was drawn so far is hidden
sim = new(login=False)
sim.run("MageSuite.FCData.mi_title.file = nil")
sim.run("""for i = MI_N0 + 1, #ALL do local f = ALL[i]; if f._scripts and f._scripts.OnEvent then f:Fire('OnEvent', 'PLAYER_LOGIN') end end""")
settle(sim)
ok &= check('error half way: Miami window built', sim.run("return MageSuite.FirstClass.miUI == nil and MageIntelFrame.themed == true") is True)
ok &= check('error half way: the error text is kept', 'mi_title' in (sim.run("return tostring(MageSuite.FirstClass.miError)") or '') or 'concatenate' in (sim.run("return tostring(MageSuite.FirstClass.miError)") or '') or sim.run("return MageSuite.FirstClass.miError ~= nil") is True)
its, ties = sim.dump()
ok &= check('error half way: nothing of the half built scene is visible', not [i for i in its if isinstance(i.get('file'), str) and 'fc_' in i['file'] and i['k'] == 'tex'],
            [i['file'] for i in its if isinstance(i.get('file'), str) and 'fc_' in i['file']][:4])
ok &= check('error half way: window back to 250 x 134', size(sim, 'MageIntelFrame') == (250, 134), size(sim, 'MageIntelFrame'))

sim = new(suite=False)
ok &= check('without Addon Suite 3000: plain window, works', sim.run("return MageIntelFrame ~= nil and MageIntelFrame:IsShown()") is True and size(sim, 'MageIntelFrame') == (250, 134))
ok &= check('without Addon Suite 3000: button macro set', sim.run("return MageIntelButton:GetAttribute('macrotext')") == '/cast Arcane Brilliance')
ok &= check('without Addon Suite 3000: no errors in the log', not [m for m in said(sim) if 'error' in m.lower()], said(sim))

sim = new('miami')
ok &= check('style "miami" chosen: Miami window, no message', not [m for m in said(sim) if 'could not be built' in m])

# ------------------------------------------------------------------------------------------------ 7. pictures and numbers
print('== pictures and numbers')
import mi_layout as ML
sim = new()
D = sim.run("return MageSuite.FCData")
for key, want in (('mi_bg_top', (0, 0, ML.W, 56)), ('mi_bg_mid', (0, 56, ML.W, 92)), ('mi_bg_bot', (0, 148, ML.W, ML.H - 148)), ('mi_glass', ML.PANEL), ('mi_title', ((ML.W - 256) / 2, 0, 256, 64))):
    d = D[key]
    got = (d['x'], d['y'], d['w'], d['h'])
    ok &= check('data %s is where the layout says' % key, all(abs(a - b) < 1e-6 for a, b in zip(got, want)), (got, want))
mi = re.search(r"FC\.MI = \{\s*W = (\d+), H = (\d+),\s*panel = \{ x = (\d+), y = (\d+), w = (\d+), h = (\d+) \},\s*line = (\d+),.*?hz = (\d+),", src_fc, re.S)
ok &= check('ThemeFC.lua: FC.MI size, panel and horizon equal mi_layout.py', mi and tuple(map(int, mi.groups()[:6])) == (ML.W, ML.H) + tuple(ML.PANEL) and int(mi.group(8)) == ML.HZ, mi and mi.groups())
car = re.search(r"local K, CX, CT = ([\d.]+), (\d+), (\d+)", src_fc[src_fc.index('local function BuildMI'):])
ok &= check('ThemeFC.lua: car scale and place equal mi_layout.py', car and (float(car.group(1)), int(car.group(2)), int(car.group(3))) == (ML.CAR_K, ML.CAR_CX, ML.CAR_TOP), car and car.groups())
ok &= check('ThemeFC.lua: palms as tall as the window (PALM_K = H / 600)', 'local PK = M.H / 600' in src_fc and abs(ML.PALM_K - ML.H / 600.0) < 1e-9)
ok &= check('the panel of the Lua metrics equals the glass picture', tuple(round(v) for v in (sim.run("return MageSuite.FirstClass.MI.panel.x"), sim.run("return MageSuite.FirstClass.MI.panel.y"),
            sim.run("return MageSuite.FirstClass.MI.panel.w"), sim.run("return MageSuite.FirstClass.MI.panel.h"))) == tuple(ML.PANEL))

# the new texture files: 32 bit, uncompressed, power of two
sizes = 0
for name in ('fc_mi_bg_top', 'fc_mi_bg_mid', 'fc_mi_bg_bot', 'fc_mi_glass', 'fc_mi_title'):
    path = MEDIA + name + '.tga'
    with open(path, 'rb') as fh:
        h = fh.read(18)
    w, hh = struct.unpack('<HH', h[12:16])
    pot = lambda n: n > 0 and (n & (n - 1)) == 0
    ok &= check('%s.tga is 32 bit, uncompressed, %d x %d (power of two)' % (name, w, hh), h[2] == 2 and h[16] == 32 and pot(w) and pot(hh))
    sizes += os.path.getsize(path)
ok &= check('the five new pictures take %.2f MB' % (sizes / 1048576.0), sizes < 1.5 * 1048576)

print('\n%d checks passed, %d failed' % tuple(count))
print('ALL OK' if ok else 'SOME CHECKS FAILED')
sys.exit(0 if ok else 1)
