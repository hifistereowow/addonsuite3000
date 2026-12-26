"""Mage Scrolls: the button and the list in a fight, and the new look.

The game refuses to show, hide or move a protected frame from an addon while you are in combat. The scroll list holds secure item
buttons (so it is protected itself), and it used to be opened by a plain button: in a fight the click did nothing. Now
  * the button is a secure handler button and its snippet shows / hides the list (a secure frame) inside the game's own code,
  * the rows are secure item buttons made before the fight; in the fight only their texts and colours change,
  * everything that moves or resizes waits for the end of the fight.
These checks run the addon in the widget simulation with the game's protection rules (secure_sim.py): every protected call in combat
is refused and written down, and a click runs the snippet like the game does.

    python tools/tests_scrolls.py
"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wowsim import *
import ms_sim
from ms_sim import build, view

passed = failed = 0


def check(name, cond, extra=''):
    global passed, failed
    if cond:
        passed += 1
    else:
        failed += 1
    print(('PASS ' if cond else 'FAIL ') + name + (' ' + str(extra) if (extra and not cond) else ''))
    return cond


def lua(sim, code):
    return sim.run(code)


def viol(sim):
    return tolua(sim.run("return VIOLATIONS")) or []


def hard(sim):          # the calls the game itself would have refused
    return [v for v in viol(sim) if not v.startswith('note ')]


def errs(sim):
    return tolua(sim.run("return SNIPPET_ERRORS")) or []


def rect(sim, expr):
    r = sim.run("return RECT(%s)" % expr)
    return tuple(r) if r and r[0] is not None else None


def names(sim):
    return [r['name'] for r in view(sim)['rows']]


def chips(sim):
    return {r['name']: (r['c1'], r['c2']) for r in view(sim)['rows']}


def chat(sim):
    return tolua(sim.run("return CHAT")) or []


def ran(sim):
    return tolua(sim.run("return RAN")) or []


# ================================================================================================= A. what is built
for style in ('miami', 'plain'):
    sim = build(style=style)
    tag = 'Scrolls [%s]' % style
    check(tag + ': set up without an error', not any('setup error' in l for l in chat(sim)), chat(sim))
    check(tag + ': the button is a secure handler button', sim.run("return MageScrollsButton._prot == true and MageScrollsButton._handler == true") is True)
    check(tag + ': the list is a secure frame (the game itself can show and hide it in a fight)',
          sim.run("return MageScrollsFrame._prot == true and MageScrollsFrame._handler == true") is True)
    check(tag + ': the 14 rows are secure item buttons made up front', sim.run("local n = 0; for i = 1, 14 do local r = _G['MageScrollsRow' .. i]; if r and r._prot and r._template == 'SecureActionButtonTemplate' then n = n + 1 end end return n") == 14)
    check(tag + ': the button knows the list and has a click snippet',
          sim.run("return MageScrollsButton._refs.menu == MageScrollsFrame and MageScrollsButton._attr._onclick:find('GetFrameRef', 1, true) ~= nil") is True)
    check(tag + ': nothing was refused or broken while setting up', not hard(sim) and not errs(sim), (viol(sim), errs(sim)))
    check(tag + ': the secure frames are made from the secure template ALONE (a second template can take its setup away: this broke v2.14.0)',
          sim.run("return MageScrollsButton._template == 'SecureHandlerClickTemplate' and MageScrollsFrame._template == 'SecureHandlerBaseTemplate'") is True,
          sim.run("return tostring(MageScrollsButton._template) .. ' / ' .. tostring(MageScrollsFrame._template)"))
    check(tag + ': no secure handler frame of the addon is made from several templates',
          sim.run("local n = 0; for _, g in ipairs(ALL) do if g._handler and g._template and g._template:find(',') then n = n + 1 end end return n") == 0)
    check(tag + ': the link to the list is made with the frame\'s own method, and nothing is reported', not any('setup' in l for l in chat(sim)), chat(sim))
    check(tag + ': the button and the list are drawn with textures: background and four border strips each',
          sim.run("return #MageScrollsButton.panelEdge == 4 and #MageScrollsFrame.panelEdge == 4 and MageScrollsButton.panelBg ~= nil and MageScrollsFrame.panelBg ~= nil") is True)
    check(tag + ': five rows in the list, ready ones first', names(sim) == ['Scroll of Cat Familiar', 'Scroll of Greater Cryoblast', 'Scroll of Liminal Passage', 'Scroll: WYND RAVE', 'Scroll: KEEP CLEF FOCI'], names(sim))
    check(tag + ': counts on the button: 16 ready, 3 to decipher', (view(sim)['ready'], view(sim)['cipher']) == ('16', '3'), (view(sim)['ready'], view(sim)['cipher']))
    c = chips(sim)
    check(tag + ': chips: x5, x6 with "1 over", x5; ciphers x1 [10] and x2 [25]',
          c == {'Scroll of Cat Familiar': ('x5', ''), 'Scroll of Greater Cryoblast': ('x6', '1 over'), 'Scroll of Liminal Passage': ('x5', ''),
                'Scroll: WYND RAVE': ('x1', '[10]'), 'Scroll: KEEP CLEF FOCI': ('x2', '[25]')}, c)
    check(tag + ': a click on a ready row uses the item, on a cipher row it casts Comprehend Scroll',
          [r['macro'] for r in view(sim)['rows']][0] == '/use item:5001' and 'Comprehend Scroll' in [r['macro'] for r in view(sim)['rows']][3])
    check(tag + ': the key frame for Escape is a plain frame (not protected)', sim.run("local kb; for _, f in ipairs(ALL) do if f._scripts and f._scripts.OnKeyDown then kb = f end end return kb ~= nil and not IS_PROTECTED(kb)") is True)

# ================================================================================================= B. out of combat
sim = build()
sim.run("SECURE_RESET(); SCLICK(MageScrollsButton)")
check('open: a click on the button opens the list (the snippet ran once)', view(sim)['list'] is True and sim.run("return SNIPPET_RUNS") == 1, sim.run("return SNIPPET_RUNS"))
sim.run("SCLICK(MageScrollsButton)")
check('open: the next click closes it', view(sim)['list'] is False)
check('open: no refused call, no snippet error', not viol(sim) and not errs(sim), (viol(sim), errs(sim)))
sim.run("SHOWHIDE_EVENTS = true; SCLICK(MageScrollsButton)")
check('open: with show/hide events on, the ring is lit when the list shows', sim.run("return MageScrollsButton.ring[1]._alpha") == 1)
sim.run("SCLICK(MageScrollsButton)")
check('open: ... and off when it hides', sim.run("return MageScrollsButton.ring[1]._alpha") == 0)
sim.run("SHOWHIDE_EVENTS = false")

# the safety net: if the game's toggle did not happen out of combat, the click still works, once
sim = build()
sim.run("SNIPPET_DISABLED = true; SCLICK(MageScrollsButton)")
check('safety net: snippet not run: the click opens the list anyway', view(sim)['list'] is True)
sim.run("SCLICK(MageScrollsButton)")
check('safety net: ... and closes it again', view(sim)['list'] is False)
sim.run("COMBAT(true); SECURE_RESET(); SCLICK(MageScrollsButton)")
check('safety net: in a fight it does nothing at all (no refused call)', view(sim)['list'] is False and not viol(sim), viol(sim))
sim = build()
sim.run("SCLICK(MageScrollsButton)")
check('safety net: with the snippet working, one click is one toggle (no double toggle)', view(sim)['list'] is True)

# ================================================================================================= C. in a fight
sim = build()
sim.run("COMBAT(true); SECURE_RESET()")
sim.run("SCLICK(MageScrollsButton)")
check('combat: the closed list opens with a click on the button', view(sim)['list'] is True and sim.run("return SNIPPET_RUNS") == 1, (view(sim)['list'], sim.run("return SNIPPET_RUNS")))
check('combat: ... no call the game would refuse, no snippet error', not hard(sim) and not errs(sim), (viol(sim), errs(sim)))
check('combat: ... and the addon touched nothing of the secure frames (not even a note)', not viol(sim), viol(sim))
sim.run("SCLICK(_G.MageScrollsRow2)")
check('combat: a click on a row runs its macro (/use item:5002)', ran(sim) == [{'frame': 'MageScrollsRow2', 'button': 'LeftButton', 'text': '/use item:5002'}], ran(sim))
sim.run("SCLICK(_G.MageScrollsRow4)")
check('combat: a cipher row casts Comprehend Scroll on its bag slot', ran(sim)[-1]['text'] == "/cast Comprehend Scroll\n/use 0 6", ran(sim))
check('combat: clicking rows refuses nothing', not viol(sim), viol(sim))
sim.run("SCLICK(MageScrollsButton)")
check('combat: the next click on the button closes the list', view(sim)['list'] is False)
sim.run("SCLICK(MageScrollsButton)")
check('combat: ... and it opens again', view(sim)['list'] is True)
check('combat: still nothing refused', not viol(sim) and not errs(sim), (viol(sim), errs(sim)))

# list opened before the fight stays clickable
sim = build()
sim.run("SCLICK(MageScrollsButton); COMBAT(true); SECURE_RESET(); SCLICK(_G.MageScrollsRow1)")
check('combat: a list opened before the fight stays open and its rows work', view(sim)['list'] is True and ran(sim)[0]['text'] == '/use item:5001', ran(sim))
sim.run("SCLICK(_G.MageScrollsRow1, 'RightButton')")
check('combat: right click on a row is the hide action (the game runs an empty macro)', ran(sim)[-1]['text'] == '' and ran(sim)[-1]['button'] == 'RightButton', ran(sim))

# the key binding clicks the same button
sim = build()
sim.run("COMBAT(true); SECURE_RESET(); _G.MageScrollsButton:Click('LeftButton')")
check('combat: the key binding (a click on the button) opens the list', view(sim)['list'] is True and not viol(sim), (view(sim)['list'], viol(sim)))

# the list keeps its size when the fight starts (the hint changes, the room for it is reserved)
sim = build()
sim.run("SCLICK(MageScrollsButton)")
calm = rect(sim, "MageScrollsFrame")
sim.run("COMBAT(true)")
check('combat: the list is as big in a fight as out of one', rect(sim, "MageScrollsFrame") == calm, (calm, rect(sim, "MageScrollsFrame")))
sim.run("COMBAT(false); TICK()")
check('combat: ... and after it', rect(sim, "MageScrollsFrame") == calm, (calm, rect(sim, "MageScrollsFrame")))

# the bags change in the fight: only numbers move
sim = build()
sim.run("SCLICK(MageScrollsButton); COMBAT(true); SECURE_RESET()")
before = tolua(sim.run("return { R(MageScrollsFrame), R(MageScrollsRow1), R(MageScrollsRow2), R(MageScrollsRow3) }"))
sim.run("USE_ONE(5001); USE_ONE(5001); FIRE('BAG_UPDATE_DELAYED'); TICK()")
v = view(sim)
check('combat: a scroll used up in the fight: its row follows the bags (x3)', chips(sim)['Scroll of Cat Familiar'] == ('x3', ''), chips(sim))
check('combat: ... and the number on the button too (14 ready)', v['ready'] == '14' and v['cipher'] == '3', (v['ready'], v['cipher']))
sim.run("SETCOUNT(5003, 0); FIRE('BAG_UPDATE_DELAYED'); TICK()")
v = view(sim)
check('combat: the last of a kind: the row stays, says "used up", x0', chips(sim)['Scroll of Liminal Passage'] == ('x0', 'used up'), chips(sim))
check('combat: ... the button counts 9 ready', v['ready'] == '9', v['ready'])
sim.run("SETCOUNT(5002, 4); FIRE('BAG_UPDATE_DELAYED'); TICK()")
check('combat: a stack that falls under the limit loses its "over" chip', chips(sim)['Scroll of Greater Cryoblast'] == ('x4', ''), chips(sim))
sim.run("SETCOUNT(5002, 9); FIRE('BAG_UPDATE_DELAYED'); TICK()")
check('combat: ... and gets it back with the right number', chips(sim)['Scroll of Greater Cryoblast'] == ('x9', '4 over'), chips(sim))
after = tolua(sim.run("return { R(MageScrollsFrame), R(MageScrollsRow1), R(MageScrollsRow2), R(MageScrollsRow3) }"))
check('combat: no row, no frame moved or changed its size', before == after, (before, after))
check('combat: nothing refused, not even a layout call on a part of the secure frames', not viol(sim), viol(sim))
check('combat: the same rows are shown (nothing added, nothing taken away)', len(view(sim)['rows']) == 5)
check('combat: the macro of a row is still the one made before the fight', [r['macro'] for r in view(sim)['rows']][0] == '/use item:5001')
check('combat: the list says what it does in a fight', 'In combat' in view(sim)['hint'], view(sim)['hint'])
sim.run("PUT(0, 3, 5003, 5); COMBAT(false); TICK()")
v = view(sim)
check('after combat: the hint is the normal one again', 'Right-click' in v['hint'], v['hint'])
check('after combat: the list is rebuilt from the bags (ready: 3 + 9 + 5)', v['ready'] == '17' and chips(sim)['Scroll of Liminal Passage'] == ('x5', ''), (v['ready'], chips(sim)))
check('after combat: nothing refused', not viol(sim), viol(sim))
sim.run("COMBAT(true); SETCOUNT(5001, 0); SETCOUNT(5002, 0); SETCOUNT(5003, 0); FIRE('BAG_UPDATE_DELAYED'); TICK(); COMBAT(false); TICK()")
check('after combat: scrolls that are gone leave the list', names(sim) == ['Scroll: WYND RAVE', 'Scroll: KEEP CLEF FOCI'], names(sim))
check('after combat: ... and the button shows only the cipher count', (view(sim)['ready'], view(sim)['cipher']) == ('', '3'), (view(sim)['ready'], view(sim)['cipher']))

# right click in a fight: marked, hidden after the fight
sim = build()
sim.run("SCLICK(MageScrollsButton); COMBAT(true); SECURE_RESET(); CHAT = {}; SCLICK(_G.MageScrollsRow3, 'RightButton')")
check('combat: right click hides a scroll type: saved, the row says "hidden"', sim.run("return MageScrollsDB.ignored[5003]") is True and chips(sim)['Scroll of Liminal Passage'][1] == 'hidden', chips(sim))
check('combat: ... the list keeps its rows until the fight ends, nothing refused', len(view(sim)['rows']) == 5 and not viol(sim), viol(sim))
sim.run("COMBAT(false); TICK()")
check('after combat: ... then the row is gone', 'Scroll of Liminal Passage' not in names(sim), names(sim))
check('after combat: ... and the "Not shown" line counts it (the 5 Liminal Passage)', '5 hidden by you or by the filters' in sim.run("return MageScrollsFrame.hid._text"), sim.run("return MageScrollsFrame.hid._text"))

# "close after use" works out of combat; in a fight the list stays
sim = build(saved='{ closeAfterUse = true }')
sim.run("SCLICK(MageScrollsButton); SCLICK(_G.MageScrollsRow1)")
check('close after use: out of combat the list closes after a click on a scroll', view(sim)['list'] is False)
sim.run("SCLICK(MageScrollsButton); COMBAT(true); SECURE_RESET(); SCLICK(_G.MageScrollsRow1)")
check('close after use: in a fight it stays open (and nothing is refused)', view(sim)['list'] is True and not viol(sim), viol(sim))

# /scrolls in a fight
sim = build()
sim.run("COMBAT(true); SECURE_RESET(); CHAT = {}; SlashCmdList.MAGESCROLLS('')")
check('/scrolls in a fight: says to use the button, refuses nothing, opens nothing', any('scroll button' in l for l in chat(sim)) and not viol(sim) and view(sim)['list'] is False, (chat(sim), viol(sim)))
sim.run("COMBAT(false); TICK(); SlashCmdList.MAGESCROLLS('')")
check('/scrolls out of combat opens the list', view(sim)['list'] is True)
sim.run("SlashCmdList.MAGESCROLLS('')")
check('/scrolls again closes it', view(sim)['list'] is False)

# /scrolls debug says whether the game treats the button and the list as protected
sim = build()
sim.run("CHAT = {}; SlashCmdList.MAGESCROLLS('debug')")
line = [l for l in chat(sim) if 'click snippet' in l]
check('/scrolls debug: one line about the secure state (button and list protected, snippet set, 14 rows, not in a fight)',
      len(line) == 1 and 'button: protected' in line[0] and 'list: protected' in line[0] and 'click snippet: set' in line[0] and 'rows: 14' in line[0] and 'in a fight: no' in line[0], line)
sim.run("COMBAT(true); SECURE_RESET(); CHAT = {}; SlashCmdList.MAGESCROLLS('debug')")
line = [l for l in chat(sim) if 'click snippet' in l]
check('/scrolls debug in a fight: the same line, says "in a fight: yes", refuses nothing', len(line) == 1 and 'in a fight: yes' in line[0] and not hard(sim), (line, viol(sim)))
sim.run("COMBAT(false)")

# options in a fight wait for the end of the fight
sim = build()
sim.run("COMBAT(true); SECURE_RESET(); local o = MageSuite.registry.MageScrolls.options; for _, e in ipairs(o) do if e.label == 'Button size' then e.set(150) end end")
check('options: "Button size" in a fight: nothing is refused, nothing changes yet', not hard(sim) and sim.run("return MageScrollsButton._scale") in (None, 1), (viol(sim), sim.run("return MageScrollsButton._scale")))
sim.run("COMBAT(false); TICK()")
check('options: ... after the fight the button has the new size', sim.run("return MageScrollsButton._scale") == 1.5, sim.run("return MageScrollsButton._scale"))
sim.run("MageScrollsDB.pos = { 'TOPLEFT', 'TOPLEFT', 100, -100 }; COMBAT(true); SECURE_RESET(); local o = MageSuite.registry.MageScrolls.options; for _, e in ipairs(o) do if e.label == 'Reset position' then e.func() end end")
check('options: "Reset position" in a fight: refused nothing', not hard(sim), viol(sim))
sim.run("COMBAT(false); TICK()")
check('options: ... after the fight the button is back at the default place', sim.run("local p = MageScrollsButton._points[1]; return p.point == 'CENTER' and p.y == -230") is True, sim.run("return MageScrollsButton._points[1].point"))
sim.run("COMBAT(true); SECURE_RESET(); local o = MageSuite.registry.MageScrolls.options; for _, e in ipairs(o) do if e.label:find('Hide the button when') then e.set(false) end end")
check('options: "Hide the button when there are no scrolls" in a fight: refused nothing', not hard(sim), viol(sim))
sim.run("COMBAT(false); TICK()")

# switch off / on in a fight (the existing rule: it applies when the fight ends)
sim = build()
sim.run("SCLICK(MageScrollsButton); COMBAT(true); SECURE_RESET(); MageSuite.registry.MageScrolls.switch.set(false)")
check('switch: OFF in a fight: nothing refused, still there until the fight ends', not hard(sim) and view(sim)['btn'] is True and view(sim)['list'] is True, (viol(sim), view(sim)['btn']))
sim.run("COMBAT(false); TICK()")
check('switch: ... after the fight button and list are hidden', view(sim)['btn'] is False and view(sim)['list'] is False)

# logging in in the middle of a fight: the secure frames are made after it
sim = build(login=False, extra="IN_COMBAT = true")
sim.run("FIRE('PLAYER_LOGIN'); TICK()")
check('login in combat: no frames made yet, nothing refused', sim.run("return MageScrollsButton == nil and MageScrollsFrame == nil") is True and not viol(sim), viol(sim))
sim.run("COMBAT(false); TICK()")
check('login in combat: after the fight the button and list exist and show the scrolls', sim.run("return MageScrollsButton ~= nil") is True and view(sim)['ready'] == '16' and not viol(sim), (viol(sim), chat(sim)))

# ================================================================================================= D. layout: nothing overlaps, nothing is cut short
def geometry(sim, tag):
    ok = True
    f = rect(sim, "MageScrollsFrame")
    b = rect(sim, "MageScrollsButton")
    check(tag + ': the list has a size and sits next to the button', f is not None and b is not None and (f[3] <= b[1] or f[1] >= b[3]), (f, b))
    w = f[2] - f[0]
    check(tag + ': the list is between 300 and 440 wide', 300 <= w <= 440, w)
    rows = [i for i in range(1, 15) if sim.run("return _G.MageScrollsRow%d:IsShown()" % i)]
    prev = None
    bad = []
    for i in rows:
        rr = "MageScrollsRow%d" % i
        R_ = rect(sim, rr)
        name, c1, c2, icon = rect(sim, rr + ".name"), rect(sim, rr + ".c1.fs"), rect(sim, rr + ".c2.fs"), rect(sim, rr + ".icon")
        txt = sim.run("return %s.name._text" % rr)
        tw = sim.run("return %s.name:GetStringWidth()" % rr)
        c1t, c2t = sim.run("return %s.c1.fs._text" % rr), sim.run("return %s.c2.fs._text" % rr)
        c1w, c2w = sim.run("return %s.c1.fs:GetStringWidth()" % rr), sim.run("return %s.c2.fs:GetStringWidth()" % rr)
        if not (R_[0] >= f[0] and R_[2] <= f[2] and R_[1] >= f[1] and R_[3] <= f[3]):
            bad.append((rr, 'row outside the list'))
        if prev and R_[1] < prev[3]:
            bad.append((rr, 'rows overlap'))
        if not (icon[0] >= R_[0] and icon[2] <= R_[2] and icon[1] >= R_[1] and icon[3] <= R_[3]):
            bad.append((rr, 'icon outside the row'))
        if name[2] > c2[0] + 0.01 or name[2] > c1[0] + 0.01:
            bad.append((rr, 'name runs into a chip'))
        if name[0] < icon[2]:
            bad.append((rr, 'name over the icon'))
        if c2t and c2[2] > c1[0] - 4:
            bad.append((rr, 'chips touch'))
        if c1[2] > R_[2] - 4:
            bad.append((rr, 'chip at the edge'))
        if (name[2] - name[0]) + 0.5 < tw:
            bad.append((rr, 'name cut short (%s: %.0f of %.0f)' % (txt, name[2] - name[0], tw)))
        prev = R_
    check(tag + ': rows inside the list, in order, icon inside, name never over a chip or a chip over a chip, names whole', not bad, bad)
    # the sections
    for k in ('ready', 'cipher'):
        pass
    last = prev[3] if prev else 0
    check(tag + ': the list is tall enough for everything', f[3] - 4 >= last, (f, last))


for style in ('miami', 'plain'):
    sim = build(style=style)
    sim.run("SCLICK(MageScrollsButton)")
    geometry(sim, 'layout [%s]' % style)

# a long name and big numbers: the list grows, never over 440, the name is cut instead of running into the chips
sim = build(extra="ITEM(5301, 'Scroll of Polymorph: Wonderfully Long Named Creature of the Deep', { 'Classes: Mage' }); PUT(0, 8, 5301, 120)")
sim.run("MageScrollsDB.hideKinds = { polymorph = false }; FIRE('BAG_UPDATE_DELAYED'); TICK(); SCLICK(MageScrollsButton)")
w = rect(sim, "MageScrollsFrame"); w = w[2] - w[0]
check('layout: a very long name widens the list to its limit (440)', 439 <= w <= 441, w)
geometry_ok = True
bad = []
for i in range(1, 15):
    if sim.run("return _G.MageScrollsRow%d:IsShown()" % i):
        rr = "MageScrollsRow%d" % i
        name, c1, c2 = rect(sim, rr + ".name"), rect(sim, rr + ".c1.fs"), rect(sim, rr + ".c2.fs")
        if name[2] > min(c1[0], c2[0]) + 0.01:
            bad.append(rr)
check('layout: ... and no name runs into its chips even when it is cut', not bad, bad)
check('layout: ... the long row shows "x120" and "115 over"', ('x120', '115 over') in [(r['c1'], r['c2']) for r in view(sim)['rows']], [(r['c1'], r['c2']) for r in view(sim)['rows']])

# the list opens above the button, or below it when the button is high on the screen
sim = build()
f, b = rect(sim, "MageScrollsFrame"), rect(sim, "MageScrollsButton")
check('place: button low on the screen: the list is above it', f[3] <= b[1], (f, b))
sim = build(saved="{ pos = { 'TOP', 'TOP', 0, -60 } }")
f, b = rect(sim, "MageScrollsFrame"), rect(sim, "MageScrollsButton")
check('place: button high on the screen: the list is below it', f[1] >= b[3], (f, b))

# ================================================================================================= E. things that worked before still do
sim = build(extra="ITEM(5201, 'Scroll of Imbue Frost', { 'Classes: Mage', 'Imbue a staff with frost magic.' }); PUT(0, 9, 5201, 2); PUT(0, 10, 5202, 1); PUT(0, 11, 5401, 3)")
sim.run("FIRE('BAG_UPDATE_DELAYED'); TICK()")
check('weapon filter: imbue scrolls for a weapon you do not hold are not listed', 'Scroll of Imbue Frost' not in names(sim) and 'Scroll of Imbue Chillknife' not in names(sim), names(sim))
check('weapon filter: ... the list says how many (3) are for another weapon', '3 for another weapon' in sim.run("return MageScrollsFrame.hid._text"), sim.run("return MageScrollsFrame.hid._text"))
sim.run("WEAPON_ID = 1234; WEAPON_SUB = 10; FIRE('PLAYER_EQUIPMENT_CHANGED'); TICK()")
check('weapon filter: holding a staff brings the staff scroll in', 'Scroll of Imbue Frost' in names(sim) and 'Scroll of Imbue Chillknife' not in names(sim), names(sim))
check('a scroll for another class is never listed', 'Scroll of Strength' not in names(sim))

sim = build(extra="KNOWS = false")
check('Comprehend Scroll not learned: the list says so', 'Comprehend Scroll yet' in view(sim)['note'], view(sim)['note'])
sim = build(extra="CLEARBAGS()")
check('no scrolls: the button is hidden and the list says so', view(sim)['btn'] is False and 'No mage scrolls' in view(sim)['empty'], (view(sim)['btn'], view(sim)['empty']))
sim = build(extra="CLEARBAGS()", saved="{ hideWhenNone = false }")
sim.run("SCLICK(MageScrollsButton)")
check('no scrolls, "hide the button" off: the button shows, the list opens with the empty note', view(sim)['btn'] is True and view(sim)['list'] is True and 'No mage scrolls' in view(sim)['empty'])
sim = build()
sim.run("SCLICK(MageScrollsButton); SCLICK(_G.MageScrollsRow2, 'RightButton'); TICK()")
check('right click out of combat: the scroll leaves the list at once', 'Scroll of Greater Cryoblast' not in names(sim) and sim.run("return MageScrollsDB.ignored[5002]") is True, names(sim))
check('saved variables hold no names of characters or realms', sim.run("local s = ''; for k, v in pairs(MageScrollsDB) do s = s .. tostring(k) end return s:find('Testchar') == nil and s:find('Testrealm') == nil") is True)

# every row beyond 14 is simply left out
extra = "for i = 1, 18 do ITEM(7000 + i, 'Scroll of Test ' .. string.char(64 + i), { 'Classes: Mage' }); PUT(1, i, 7000 + i, 1) end"
sim = build(extra=extra)
check('more than 14 kinds: 14 rows', len(view(sim)['rows']) == 14, len(view(sim)['rows']))

# ================================================================================================= F. setup steps the game refuses
# In the real game one of the setup steps of the button failed (the list was left without its texts, the button without its click) and
# switching the addon on or off gave "attempt to index field 'note' (a nil value)". Each step is now isolated: whatever the game
# refuses, the rest of the setup happens, the click still works out of combat, nothing throws, and the problem is shown once.
FAULTS = {
    'frame link (method missing, the game function exists)': ("getmetatable(UIParent).SetFrameRef = function() error('attempt to call method SetFrameRef (a nil value)', 2) end", None, True),
    'frame link (method fails, the game function works)': ("getmetatable(UIParent).SetFrameRef = function() error('boom') end", None, True),
    'frame link (method and function fail)': ("getmetatable(UIParent).SetFrameRef = function() error('boom') end; SecureHandlerSetFrameRef = function() error('bang') end", 'click (frame link)', False),
    'frame link (method missing, no function)': ("getmetatable(UIParent).SetFrameRef = function() error('attempt to call method SetFrameRef (a nil value)', 2) end; SecureHandlerSetFrameRef = nil", 'click (frame link)', False),
    'click snippet (SetAttribute of _onclick fails)': ("local F = getmetatable(UIParent); local o = F.SetAttribute; F.SetAttribute = function(self, k, v) if k == '_onclick' then error('no snippet') end return o(self, k, v) end", 'click (snippet)', False),
    'open mark and Escape (HookScript fails on the list)': ("local F = getmetatable(UIParent); local o = F.HookScript; F.HookScript = function(self, ...) if self._name == 'MageScrollsFrame' then error('no hook') end return o(self, ...) end", 'list (open mark)', False),
    'Escape key (SetPropagateKeyboardInput fails)': ("getmetatable(UIParent).SetPropagateKeyboardInput = function() error('no keys') end", 'list (Escape key)', False),
    'secure frames refused (a plain list and button are made)': ("local o = CreateFrame; CreateFrame = function(kind, name, parent, template) if template and template:find('SecureHandler') then error('not allowed') end return o(kind, name, parent, template) end", 'MageScrollsFrame', False),
}
def chat(sim):
    return [str(v) for v in (list(sim.run("return CHAT").values()) if sim.run("return CHAT") else [])]
for label, (inject, step, fully) in FAULTS.items():
    try:
        sim = build(login=False, extra=inject)
        sim.run("CHAT = {}; FIRE('PLAYER_LOGIN'); TICK()")
        crashed = None
    except Exception as e:
        crashed = str(e).split('\n')[0]
    check('[%s] logging in throws nothing' % label, crashed is None, crashed)
    if crashed:
        continue
    lines = [l for l in chat(sim) if 'setup' in l]
    if fully:
        check('[%s] ... nothing to report, the game toggle is set' % label, not lines and 'click snippet: set' in (lambda: (sim.run("CHAT = {}; SlashCmdList.MAGESCROLLS('debug')"), ' '.join(chat(sim)))[1])(), lines)
    else:
        check('[%s] ... the problem is shown once, naming the step' % label, len(lines) == 1 and step in lines[0], lines)
    sim.run("FIRE('BAG_UPDATE_DELAYED'); TICK()")
    sim.run("SCLICK(MageScrollsButton)")
    check('[%s] a click opens the list (out of combat)' % label, view(sim)['list'] is True and len(view(sim)['rows']) == 5, view(sim)['list'])
    sim.run("SCLICK(MageScrollsButton)")
    check('[%s] ... and the next click closes it' % label, view(sim)['list'] is False)
    # the switch of the menu, as the suite page does it: off, on, no complaint
    sim.run("CHAT = {}")
    ok1 = sim.run("return MageSuite.SetSwitch('MageScrolls', false)")
    off = (view(sim)['btn'], view(sim)['list'])
    ok2 = sim.run("return MageSuite.SetSwitch('MageScrolls', true)")
    sim.run("TICK()")
    complaints = [l for l in chat(sim) if 'could not be switched' in l]
    check('[%s] the menu switch: off hides the button, on brings it back, no error' % label, ok1 is True and ok2 is True and off == (False, False) and view(sim)['btn'] is True and not complaints, (ok1, ok2, off, view(sim)['btn'], complaints))
    sim.run("SCLICK(MageScrollsButton)")
    check('[%s] ... and the click works after switching on' % label, view(sim)['list'] is True)
    sim.run("SCLICK(MageScrollsButton)")
    # in a fight: nothing the game would refuse, whatever the setup was
    sim.run("SECURE_RESET(); IN_COMBAT = true; FIRE('PLAYER_REGEN_DISABLED'); SCLICK(MageScrollsButton); FIRE('BAG_UPDATE_DELAYED'); TICK()")
    check('[%s] in a fight: no call the game would refuse' % label, not hard(sim), hard(sim))
    if fully:
        check('[%s] in a fight: the game toggle opens the list' % label, view(sim)['list'] is True, view(sim)['list'])
    sim.run("IN_COMBAT = false; FIRE('PLAYER_REGEN_ENABLED'); TICK()")
    if not fully:
        sim.run("CHAT = {}; SlashCmdList.MAGESCROLLS('debug')")
        dbg = ' '.join(chat(sim))
        check('[%s] /scrolls debug names the problem' % label, step in dbg, dbg[:200])

# the list is only published when it is whole: a setup that fails in its texts leaves nothing half-built to trip over
sim = build(login=False, extra="local o = getmetatable(UIParent).CreateFontString; getmetatable(UIParent).CreateFontString = function(self, ...) if self._name == 'MageScrollsFrame' then error('no text') end return o(self, ...) end")
sim.run("CHAT = {}; FIRE('PLAYER_LOGIN'); TICK()")
check('texts of the list fail: one "setup error" line, and nothing throws', len([l for l in chat(sim) if 'setup error' in l]) == 1, chat(sim))
sim.run("FIRE('BAG_UPDATE_DELAYED'); TICK(); MageSuite.SetSwitch('MageScrolls', false); MageSuite.SetSwitch('MageScrolls', true); TICK(); SlashCmdList.MAGESCROLLS('scan'); SlashCmdList.MAGESCROLLS('')")
check('... bag changes, the menu switch and the slash commands still throw nothing', True)

miss = sim.missing()
check('no unknown widget methods', not miss, miss)

print('\n%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
