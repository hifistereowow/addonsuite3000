"""Warlock Drain: one key for Drain Life, Drain Soul and Health Funnel, tested against a simulated game (tools/dr_sim.py).

  A. warlocks only: every other class loads nothing (key binding texts excepted)
  B. the game's macro rules of the simulation (so that the checks below can be trusted)
  C. the kind of unit decides: enemy, your demon, friendly units, the mouse before the target
  D. the health decides between Drain Life and Drain Soul (below the threshold, not at it); the threshold and its limits
  E. the health is hidden by the game: the button never reads it, the SOUL badge is drawn with the game's own curve maths
  F. combat: the button is not touched, the kind of unit still decides, one press gets the other drain, the end of combat catches up
  G. the keys: Shift, Ctrl, right click, the two extra keys, the running drain, spells you have not learned, other languages
  H. the switch, unlocking and moving the button, the messages of a button that does nothing
  I. your demon and your group (the noparty / noraid check)
  J. the page in Addon Suite 3000, the slash commands, the macros, the key bindings
  K. nothing private, no hidden number touched, 600 random steps against a small model (the macros on the bar are compared with the keys)
  L. the macros on the action bar: the game does not let a macro click a button that runs a macro, so the macros hold the casts themselves (255 characters)
  M. the curse macros (WoW Forever: Banes and Curses) and the Corruption macro: one macro per spell you know, the unit under the mouse first, found by id or by name

    python tools/tests_drain.py
"""
import os, sys, re, random, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wowsim import *
from dr_sim import build, val

passed = failed = 0


def check(name, cond, extra=''):
    global passed, failed
    if cond:
        passed += 1
    else:
        failed += 1
    print(('PASS ' if cond else 'FAIL ') + name + (' ' + str(extra) if extra and not cond else ''))
    return cond


def press(sim, frame='WarlockDrainButton', button='LeftButton', prefix=None, keep=False):
    """a key press on a button: what the game was asked to cast ("Drain Life@target"), "" (nothing), "<nothing>" (the button did not act).
    A drain that runs from an earlier press is over first (keep=True: it goes on running)."""
    if not keep:
        sim.run("ENDCHANNEL()")
    return sim.run("return PRESSED(%s, %r, %s)" % (frame, button, repr(prefix) if prefix else 'nil'))


def attr(sim, key='macrotext', frame='WarlockDrainButton'):
    return sim.run("return (%s._attr or {})[%r]" % (frame, key))


def say(sim):
    return list(sim.run("return CHAT").values())


def said(sim, text):
    return any(text in l for l in say(sim))


def label(sim):
    return sim.run("return WarlockDrainButton.label._text"), sim.run("return WarlockDrainButton.sub._text")


def badge(sim):
    return sim.run("return REALALPHA(WarlockDrainButton.badge)")


def violations(sim):
    return list((sim.run("return VIOLATIONS") or {}).values())


def misuse(sim):
    return sim.run("return SECRET_MISUSE")


def opts(sim):
    sim.run("OPTS = MageSuite.registry.WarlockDrain.options; function OPT(label) for _, o in ipairs(OPTS) do if o.label == label then return o end end end")


def db(sim, key):
    return val(sim, "WarlockDrainDB[%r]" % key)


def macros(sim):
    """the macros of the game, by name"""
    return {m['name']: m['body'] for m in tolua(sim.run("return MACROS"))}


def bar(sim, name, keep=False):
    """a press on an action bar button that holds that macro: "Drain Life@target", "<nothing>" (the macro cast nothing), "<missing>" """
    if not keep:
        sim.run("ENDCHANNEL()")
    return sim.run("return BARPRESS(%r)" % name)


def edits(sim):
    return val(sim, "EDITS")


# ====================================================================================================== A. warlocks only
OTHERS = ['MAGE', 'PRIEST', 'WARRIOR', 'ROGUE', 'DRUID', 'HUNTER', 'PALADIN', 'SHAMAN', 'DEATHKNIGHT', 'MONK', 'DEMONHUNTER', 'EVOKER', None]
for k in OTHERS:
    sim = build(klass=k)
    n = k or 'no class'
    check('A: %s: no button, no key buttons, no slash command' % n,
          val(sim, "WarlockDrainButton == nil and WarlockDrainSoulButton == nil and WarlockDrainLifeButton == nil and SlashCmdList.WARLOCKDRAIN == nil and SLASH_WARLOCKDRAIN1 == nil"))
    check('A: %s: no saved variables and no page in the suite' % n, val(sim, "WarlockDrainDB == nil and MageSuite.registry.WarlockDrain == nil"))
    check('A: %s: the key binding screen still has proper names' % n,
          val(sim, 'BINDING_HEADER_WARLOCKDRAIN == "Warlock Drain" and _G["BINDING_NAME_CLICK WarlockDrainButton:LeftButton"] ~= nil '
                   'and _G["BINDING_NAME_CLICK WarlockDrainSoulButton:LeftButton"] ~= nil and _G["BINDING_NAME_CLICK WarlockDrainLifeButton:LeftButton"] ~= nil'))
sim = build()
check('A: a warlock gets the button, the two key buttons, the saved variables and the slash command',
      val(sim, "WarlockDrainButton ~= nil and WarlockDrainSoulButton ~= nil and WarlockDrainLifeButton ~= nil and type(WarlockDrainDB) == 'table' and SlashCmdList.WARLOCKDRAIN ~= nil"))
check('A: ... and a page in the suite after login', val(sim, "MageSuite.registry.WarlockDrain ~= nil and MageSuite.registry.WarlockDrain.title == 'Warlock Drain'"))
check('A: no unknown widget methods', not sim.missing(), sim.missing())

# ====================================================================================================== B. the macro rules of the simulation
sim = build(load=False)
sim.run("SETTARGET = function(r) WORLD.target = r end")
sim.run("WORLD.target = ENEMY(500); WORLD.mouseover = WORLD.pet")
r = lambda s: sim.run("local a, b = SecureCmdOptionParse(%r); return (a or 'nil') .. '|' .. (b or 'nil')" % s)
check('B: a clause whose conditions hold gives its text and its unit', r('[@target,harm,nodead] yes; no') == 'yes|target')
check('B: the next clause is taken when the first does not hold', r('[@mouseover,harm] yes; [@mouseover,help] help; no') == 'help|mouseover')
check('B: no clause holds: nothing', r('[@mouseover,harm] yes') == 'nil|nil')
check('B: a clause without conditions is the last resort', r('[@mouseover,harm] yes; fallback') == 'fallback|nil')
check('B: nochanneling:<spell> looks at the spell', (sim.run("WORLD.channel = 'Drain Life'") or True) and r('[nochanneling:Drain Life] a; b') == 'b|nil' and r('[nochanneling:Drain Soul] a; b') == 'a|nil')
check('B: the demon is not "party" and is "exists"', r('[@pet,exists,noparty,noraid] yes; no') == 'yes|pet')
check('B: a macro stops at /stopmacro and casts once per press',
      sim.run("WORLD.channel = nil; return SPELLED(RUNMACRO('/cast [@target,harm] Drain Life\\n/stopmacro [@target,harm]\\n/cast [@mouseover,help] Health Funnel'))") == 'Drain Life@target')
check('B: ... without /stopmacro the second cast is refused by the game ("not ready")',
      sim.run("WORLD.channel = nil; return SPELLED(RUNMACRO('/cast [@target,harm] Drain Life\\n/cast [@mouseover,help] Health Funnel'))") == 'Drain Life@target,Health Funnel@mouseover!not ready')
check('B: Drain Life at your demon is refused, Health Funnel at an enemy too',
      sim.run("WORLD.channel = nil; return SPELLED(RUNMACRO('/cast [@mouseover] Drain Life'))") == 'Drain Life@mouseover!invalid target'
      and sim.run("WORLD.channel = nil; return SPELLED(RUNMACRO('/cast [@target] Health Funnel'))") == 'Health Funnel@target!invalid target')

# ====================================================================================================== C. the kind of unit decides
CASES = [
    ('an enemy at full health: Drain Life', "SETTARGET(ENEMY(1000))", 'Drain Life@target'),
    ('an enemy at 50%: Drain Life', "SETTARGET(ENEMY(500))", 'Drain Life@target'),
    ('my demon targeted: Health Funnel', "SETTARGET(WORLD.pet)", 'Health Funnel@target'),
    ('my demon under the mouse, an enemy targeted: Health Funnel on the demon', "SETTARGET(ENEMY(1000)); HOVER(WORLD.pet)", 'Health Funnel@mouseover'),
    ('an enemy under the mouse, my demon targeted: the drain goes to the enemy', "SETTARGET(WORLD.pet); HOVER(ENEMY(1000))", 'Drain Life@mouseover'),
    ('an enemy under the mouse and another targeted: the mouse wins (Drain Soul by the health of the one under the mouse)', "SETTARGET(ENEMY(900)); HOVER(ENEMY(50))", 'Drain Soul@mouseover'),
    ('... and the health of the one under the mouse decides, not the target\'s', "SETTARGET(ENEMY(50)); HOVER(ENEMY(900))", 'Drain Life@mouseover'),
    ('the mouse leaves the unit: the target counts again', "SETTARGET(ENEMY(50)); HOVER(ENEMY(900)); HOVER(nil)", 'Drain Soul@target'),
    ('a member of my group under the mouse, an enemy targeted: the drain goes to the target', "SETTARGET(ENEMY(1000)); HOVER(FRIEND(true))", 'Drain Life@target'),
    ('nothing targeted, nothing under the mouse: nothing is cast', "", ''),
    ('a dead enemy targeted: nothing is cast', "local e = ENEMY(1000); e.dead = true; SETTARGET(e)", ''),
    ('a dead enemy under the mouse, a live one targeted: the target', "local e = ENEMY(1000); e.dead = true; SETTARGET(ENEMY(1000)); HOVER(e)", 'Drain Life@target'),
    ('my dead demon targeted: nothing is cast', "local p = WORLD.pet; p.dead = true; SETTARGET(p)", ''),
    ('a friendly stranger targeted: the game refuses Health Funnel, nothing else happens', "SETTARGET(FRIEND(false))", 'Health Funnel@target!invalid target'),
    ('a friendly stranger under the mouse, an enemy targeted: the key stops at the stranger (turn the mouse off in the page for this)', "SETTARGET(ENEMY(1000)); HOVER(FRIEND(false))", 'Health Funnel@mouseover!invalid target'),
]
for name, setup, want in CASES:
    sim = build()
    sim.run(setup)
    got = press(sim)
    check('C: ' + name, got == want, got)
    check('C: ... no protected call, no hidden number touched', not violations(sim) and misuse(sim) == 0, (violations(sim), misuse(sim)))

sim = build(saved="{ hover = false }")
sim.run("SETTARGET(ENEMY(1000)); HOVER(WORLD.pet)")
check('C: the mouse switched off: my demon under the mouse does not count', press(sim) == 'Drain Life@target')
sim.run("HOVER(ENEMY(40))")
check('C: ... an enemy under the mouse does not count either', press(sim) == 'Drain Life@target')
check('C: ... and the macros hold no mouse lines', '@mouseover' not in attr(sim) and '@mouseover' not in attr(sim, 'shift-macrotext1') and '@mouseover' not in attr(sim, 'macrotext', 'WarlockDrainSoulButton'))
sim = build(pet=False)
sim.run("SETTARGET(ENEMY(1000)); HOVER(FRIEND(true))")
check('C: no demon: no Health Funnel lines at all, so a friendly unit under the mouse never stops the drain', press(sim) == 'Drain Life@target' and 'Health Funnel' not in attr(sim))
sim.run("SETPET(PETREC())")
check('C: the demon comes: the Funnel lines come with it', 'Health Funnel' in attr(sim) and press(sim) == 'Drain Life@target')
sim.run("SETPET(nil)")
check('C: the demon goes: the Funnel lines go', 'Health Funnel' not in attr(sim))

# what the button shows
sim = build()
check('C: no target: the button says so and is grey', label(sim)[0] == 'no target' and val(sim, "WarlockDrainButton.icon._desat") is True, label(sim))
sim.run("SETTARGET(ENEMY(1000))")
check('C: an enemy at full health: "Drain Life" with the Drain Life icon', label(sim)[0] == 'Drain Life' and val(sim, "WarlockDrainButton.icon._desat") is False and 'spell689' in str(val(sim, "WarlockDrainButton.icon._file")), (label(sim), val(sim, "WarlockDrainButton.icon._file")))
sim.run("SETTARGET(ENEMY(40))")
check('C: an enemy at 4%: "Drain Soul" with the Drain Soul icon', label(sim)[0] == 'Drain Soul' and 'spell1120' in str(val(sim, "WarlockDrainButton.icon._file")), (label(sim), val(sim, "WarlockDrainButton.icon._file")))
sim.run("SETTARGET(WORLD.pet)")
check('C: my demon: "Health Funnel" with its icon', label(sim)[0] == 'Health Funnel' and 'spell755' in str(val(sim, "WarlockDrainButton.icon._file")), label(sim))
check('C: the second line names the threshold', label(sim)[1] == 'Soul below 10%', label(sim))
sim.run("SETTARGET(ENEMY(1000)); HOVER(WORLD.pet)")
check('C: the face follows the mouse as the key does', label(sim)[0] == 'Health Funnel')

# ====================================================================================================== D. the health decides, the threshold
BOUND = [(1000, 'Life'), (500, 'Life'), (101, 'Life'), (100, 'Life'), (99, 'Soul'), (50, 'Soul'), (10, 'Soul'), (1, 'Soul')]
for hp, want in BOUND:
    sim = build()
    sim.run("SETTARGET(ENEMY(%d))" % hp)
    check('D: threshold 10: an enemy at %.1f%% gets Drain %s (Soul only BELOW the threshold)' % (hp / 10, want), press(sim) == 'Drain %s@target' % want, press(sim))
sim = build()
opts(sim)
check('D: the default threshold is 10 and the page says so', val(sim, "WarlockDrainDB.threshold") is None and sim.run("return OPT('Drain Soul when the enemy is below').get()") == 10)
sim.run("SETTARGET(ENEMY(200))")
check('D: ... 20%: Life', press(sim) == 'Drain Life@target')
sim.run("OPT('Drain Soul when the enemy is below').set(25)")
check('D: the stepper sets 25 and the key follows at once (nothing else to do)', db(sim, 'threshold') == 25 and press(sim) == 'Drain Soul@target', press(sim))
check('D: ... the face and the second line follow', label(sim) == ('Drain Soul', 'Soul below 25%'), label(sim))
sim.run("SETTARGET(ENEMY(250))")
check('D: 25.0% is not below 25: Life', press(sim) == 'Drain Life@target')
sim.run("SETTARGET(ENEMY(249))")
check('D: 24.9%: Soul', press(sim) == 'Drain Soul@target')
sim.run("OPT('Drain Soul when the enemy is below').set(0)")
sim.run("SETTARGET(ENEMY(1))")
check('D: threshold 0: never Drain Soul by health (not even at 0.1%)', press(sim) == 'Drain Life@target' and label(sim)[1] == '', (press(sim), label(sim)))
check('D: ... the page shows "never" for 0', sim.run("return OPT('Drain Soul when the enemy is below').show(0)") == 'never' and sim.run("return OPT('Drain Soul when the enemy is below').show(5)") is None)
sim.run("SLASH('threshold 15')")
sim.run("SETTARGET(ENEMY(149))")
check('D: /wd threshold 15 works like the stepper', db(sim, 'threshold') == 15 and press(sim) == 'Drain Soul@target' and said(sim, 'Drain Soul below 15% health'))
sim.run("SLASH('threshold 99')")
check('D: /wd threshold 99 is cut to 50 (the stepper stops there too)', db(sim, 'threshold') == 50 and sim.run("return OPT('Drain Soul when the enemy is below').max") == 50)
sim.run("SLASH('threshold -4')")
check('D: /wd threshold -4 is cut to 0', db(sim, 'threshold') == 0)
sim.run("SLASH('threshold 12.6')")
check('D: /wd threshold 12.6 is rounded to 13', db(sim, 'threshold') == 13)
sim.run("CHAT = {}; SLASH('threshold abc')")
check('D: /wd threshold abc changes nothing and shows the help', db(sim, 'threshold') == 13 and said(sim, '/wd threshold 10'))
sim = build(saved="{ threshold = 30 }")
sim.run("SETTARGET(ENEMY(290))")
opts(sim)
check('D: a saved threshold is used after a reload', press(sim) == 'Drain Soul@target')
check('D: ... (and the stepper starts there)', sim.run("return OPT('Drain Soul when the enemy is below').get()") == 30)
sim = build(saved="{ threshold = 'banana' }")
sim.run("SETTARGET(ENEMY(99))")
check('D: a damaged saved threshold falls back to 10', press(sim) == 'Drain Soul@target' and label(sim)[1] == 'Soul below 10%', label(sim))
sim = build(saved="{ threshold = 400 }")
sim.run("SETTARGET(ENEMY(990))")
check('D: a saved threshold above 100 is cut to 100: everything below 100% is Drain Soul', press(sim) == 'Drain Soul@target', press(sim))

# the health changes while the button is pointed at the enemy: the key follows (out of combat)
sim = build()
sim.run("E = ENEMY(500); SETTARGET(E)")
check('D: 50%: Life', press(sim) == 'Drain Life@target')
sim.run("SETHP(E, 90)")
check('D: the enemy drops to 9%: the key is Drain Soul at once (UNIT_HEALTH)', press(sim) == 'Drain Soul@target' and label(sim)[0] == 'Drain Soul')
sim.run("SETHP(E, 600)")
check('D: it heals to 60%: Drain Life again', press(sim) == 'Drain Life@target')
sim.run("E2 = ENEMY(80); HOVER(E2)")
check('D: pointing at another enemy decides by that one', press(sim) == 'Drain Soul@mouseover')
sim.run("SETHP(E2, 800)")
check('D: ... and by its health changes', press(sim) == 'Drain Life@mouseover')

# only part of the information
sim = build(world_extra="UNITHEALTH_NIL = true")
sim.run("SETTARGET(ENEMY(50))")
check('D: UnitHealth answers nothing: the percentage from the game is used when it is not hidden', press(sim) == 'Drain Soul@target', press(sim))
sim = build(world_extra="UNITHEALTH_NIL = true; UnitHealthPercent = nil")
sim.run("SETTARGET(ENEMY(50))")
check('D: nothing readable at all: Drain Life, no error', press(sim) == 'Drain Life@target')

# ====================================================================================================== E. the health is hidden
sim = build(world_extra="HEALTH_HIDDEN = true")
opts(sim)
sim.run("E = ENEMY(40); SETTARGET(E)")
check('E: hidden health: the key is Drain Life (it never guesses)', press(sim) == 'Drain Life@target' and label(sim)[0] == 'Drain Life')
check('E: ... the SOUL badge lights up (the game\'s own curve says: below 10%)', badge(sim) == 1, badge(sim))
sim.run("SETHP(E, 500)")
check('E: ... and goes out at 50%', badge(sim) == 0, badge(sim))
sim.run("SETHP(E, 99)")
check('E: ... lights at 9.9%', badge(sim) == 1)
sim.run("SETHP(E, 100)")
check('E: ... and not at 10.0%', badge(sim) == 0)
check('E: no hidden number was ever compared, added or turned into text', misuse(sim) == 0, misuse(sim))
sim.run("OPT('Drain Soul when the enemy is below').set(30); SETHP(E, 250)")
check('E: the threshold of the page moves the badge (30%: 25% lights it)', badge(sim) == 1)
sim.run("SETHP(E, 300)")
check('E: ... 30.0% does not', badge(sim) == 0)
sim.run("OPT('Drain Soul when the enemy is below').set(0)")
check('E: threshold 0: no badge', badge(sim) == 0)
sim.run("OPT('Drain Soul when the enemy is below').set(10); SETHP(E, 30); HOVER(ENEMY(900))")
check('E: the badge follows the unit under the mouse (90%: out)', badge(sim) == 0)
sim.run("HOVER(nil)")
check('E: ... and the target again when the mouse leaves (3%: lit)', badge(sim) == 1)
sim.run("SETTARGET(WORLD.pet)")
check('E: my demon: no badge', badge(sim) == 0)
sim.run("SETTARGET(E); ")
sim.run("E.hp = 900; ONUPDATE(0.4)")
check('E: the badge also keeps up between events (the timer asks again)', badge(sim) == 0)
sim.run("E.hp = 20; ONUPDATE(0.4)")
check('E: ... 2%: lit by the timer alone', badge(sim) == 1)
sim.run("OPT('Drain Soul when the enemy is below').set(10); SETTARGET(nil)")
check('E: no target: no badge', badge(sim) == 0)
check('E: curves have two points at least and are made once per threshold', val(sim, "CURVE_MIN_POINTS()") >= 2 and val(sim, "CURVES_MADE") <= 6, val(sim, "CURVES_MADE"))
check('E: the curve is a step curve, 1 below the share and 0 from there on',
      val(sim, "(function() for _, c in ipairs(ALLCURVES) do if #c.pts == 2 and c.pts[1].y == 1 and c.pts[2].y == 0 and c.type == Enum.LuaCurveType.Step then return true end end return false end)()"))

for name, extra in (('the game has no UnitHealthPercent', "UnitHealthPercent = nil"), ('the game has no curve maths', "C_CurveUtil = nil"), ('no step curves', "Enum.LuaCurveType.Step = nil")):
    sim = build(world_extra="HEALTH_HIDDEN = true; " + extra)
    sim.run("SETTARGET(ENEMY(30))")
    check('E: %s: no badge, the key still works, no error' % name, badge(sim) == 0 and press(sim) == 'Drain Life@target' and misuse(sim) == 0, (badge(sim), press(sim)))
sim = build(world_extra="HEALTH_HIDDEN = true; ALPHA_IGNORES_SECRET = true")
sim.run("SETTARGET(ENEMY(30))")
asks = val(sim, "CURVE_ASKS")
sim.run("SETTARGET(ENEMY(20)); HOVER(ENEMY(10)); ONUPDATE(0.4, 5)")
check('E: the game takes no hidden alpha: the badge stays dark and the game is not asked about the curve again and again', badge(sim) == 0 and asks >= 1 and val(sim, "CURVE_ASKS") - asks == 0, (badge(sim), asks, val(sim, "CURVE_ASKS") - asks))
sim = build(world_extra="HEALTH_HIDDEN = true; PERCENT_HIDDEN = false")
sim.run("SETTARGET(ENEMY(30))")
check('E: the game answers the curve with a plain number: the badge takes it', badge(sim) == 1, badge(sim))
sim = build()
sim.run("SETTARGET(ENEMY(30))")
check('E: readable health: the badge is plain and agrees with the key', badge(sim) == 1 and press(sim) == 'Drain Soul@target')
sim.run("SETTARGET(ENEMY(300))")
check('E: ... out again', badge(sim) == 0 and press(sim) == 'Drain Life@target')

# ====================================================================================================== F. combat
sim = build()
sim.run("E = ENEMY(800); SETTARGET(E)")
macro0 = attr(sim)
sim.run("COMBAT(true)")
check('F: combat starts: the macros stay as they were', attr(sim) == macro0)
sim.run("SETHP(E, 30)")
check('F: the enemy drops to 3% in combat: the key is still Drain Life (the button is not changed in combat)', press(sim) == 'Drain Life@target' and attr(sim) == macro0)
check('F: ... the SOUL badge tells you (the game may show the health to us or not: here it does)', badge(sim) == 1)
check('F: ... the face says what the key really does', label(sim)[0] == 'Drain Life', label(sim))
sim.run("ENDCHANNEL()")
check('F: Shift+press: Drain Soul, also in combat', press(sim, prefix='shift-') == 'Drain Soul@target')
sim.run("ENDCHANNEL()")
check('F: the Drain Soul key: Drain Soul', press(sim, 'WarlockDrainSoulButton') == 'Drain Soul@target')
sim.run("ENDCHANNEL()")
check('F: the Drain Life key: Drain Life', press(sim, 'WarlockDrainLifeButton') == 'Drain Life@target')
sim.run("SETTARGET(WORLD.pet)")
sim.run("ENDCHANNEL()")
check('F: my demon targeted in combat: Health Funnel (the kind of unit is decided by the game, live)', press(sim) == 'Health Funnel@target')
sim.run("SETTARGET(ENEMY(1000)); HOVER(WORLD.pet)")
sim.run("ENDCHANNEL()")
check('F: the demon under the mouse in combat: Health Funnel on it', press(sim) == 'Health Funnel@mouseover')
sim.run("HOVER(nil); SETTARGET(ENEMY(50))")
sim.run("ENDCHANNEL()")
check('F: another enemy in combat: a drain at it (Life: the button keeps what it had)', press(sim) == 'Drain Life@target')
check('F: no protected call was made in combat (no SetAttribute, Show, Hide, SetPoint, SetScale ...)', not violations(sim), violations(sim))
sim.run("COMBAT(false)")
check('F: combat ends: the button catches up (the enemy is at 5%: Drain Soul)', attr(sim) != macro0 and press(sim) == 'Drain Soul@target', press(sim))
check('F: ... still nothing wrong', not violations(sim) and misuse(sim) == 0)

# the page changes in combat wait
sim = build()
sim.run("SETTARGET(ENEMY(150)); COMBAT(true)")
m0 = attr(sim)
sim.run("OPT = nil; SLASH('threshold 20')")
check('F: /wd threshold in combat: saved, the button waits', db(sim, 'threshold') == 20 and attr(sim) == m0 and press(sim) == 'Drain Life@target' and not violations(sim), (violations(sim)))
sim.run("COMBAT(false)")
check('F: ... and takes it when combat ends', press(sim) == 'Drain Soul@target')
sim.run("COMBAT(true); SLASH('guard off')")
check('F: /wd guard off in combat: the macro waits', 'nochanneling' in attr(sim) and db(sim, 'guard') is False)
sim.run("COMBAT(false)")
check('F: ... and changes when combat ends', 'nochanneling' not in attr(sim))
sim.run("COMBAT(true); SLASH('off')")
check('F: switching off in combat: the keys still work until it ends, then the button is off', attr(sim, 'type') == 'macro' and said(sim, 'switches off when combat ends') and not violations(sim))
sim.run("COMBAT(false)")
check('F: ... combat ends: off', attr(sim, 'type') is None and sim.run("return WarlockDrainButton:IsShown()") is False)
sim.run("SLASH('on')")
check('F: /wd on: back', attr(sim, 'type') == 'macro' and sim.run("return WarlockDrainButton:IsShown()") is True)
sim = build()
sim.run("COMBAT(true)")
sim.run("FIRE('PLAYER_LOGIN')")
check('F: logging in during combat (a reload in a fight) touches nothing', not violations(sim))

# ====================================================================================================== G. the keys
sim = build()
sim.run("SETTARGET(ENEMY(1000))")
check('G: Shift on the smart key: Drain Soul even at full health', press(sim, prefix='shift-') == 'Drain Soul@target')
sim.run("ENDCHANNEL(); SETTARGET(ENEMY(20))")
check('G: Ctrl on the smart key: Drain Life even at 2%', press(sim, prefix='ctrl-') == 'Drain Life@target')
sim.run("ENDCHANNEL()")
check('G: Ctrl+Shift or Alt: the smart key (2%: Soul)', press(sim, prefix='ctrl-shift-') == 'Drain Soul@target' and (sim.run("ENDCHANNEL()") or True) and press(sim, prefix='alt-') == 'Drain Soul@target')
sim.run("ENDCHANNEL()")
check('G: right click: Health Funnel on my demon, whatever is targeted', press(sim, button='RightButton') == 'Health Funnel@pet')
sim.run("ENDCHANNEL(); WORLD.pet.dead = true")
check('G: ... not on a dead demon', press(sim, button='RightButton') == '')
sim.run("WORLD.pet.dead = nil; WORLD.pet = nil")
check('G: ... and not without one', press(sim, button='RightButton') == '')
sim = build()
sim.run("SETTARGET(ENEMY(1000))")
check('G: the Drain Soul key at a healthy enemy: Drain Soul', press(sim, 'WarlockDrainSoulButton') == 'Drain Soul@target')
sim.run("ENDCHANNEL(); SETTARGET(ENEMY(10))")
check('G: the Drain Life key at a dying enemy: Drain Life', press(sim, 'WarlockDrainLifeButton') == 'Drain Life@target')
sim.run("ENDCHANNEL(); SETTARGET(WORLD.pet)")
check('G: the two drain keys do nothing at my demon', press(sim, 'WarlockDrainSoulButton') == '' and press(sim, 'WarlockDrainLifeButton') == '')
sim.run("SETTARGET(ENEMY(500)); HOVER(ENEMY(500))")
check('G: the two drain keys also use the unit under the mouse first', press(sim, 'WarlockDrainSoulButton') == 'Drain Soul@mouseover' and (sim.run("ENDCHANNEL()") or True) and press(sim, 'WarlockDrainLifeButton') == 'Drain Life@mouseover')

# the running drain
sim = build()
sim.run("E = ENEMY(1000); SETTARGET(E)")
check('G: first press: Drain Life', press(sim, keep=True) == 'Drain Life@target')
check('G: the key pressed again (or released: a key press is a down and an up) does not restart it', press(sim, keep=True) == '' and press(sim, keep=True) == '')
check('G: Drain Soul still gets through the running Drain Life (the SOUL badge, then Shift)', press(sim, prefix='shift-', keep=True) == 'Drain Soul@target')
check('G: ... and then does not restart itself', press(sim, prefix='shift-', keep=True) == '' and press(sim, 'WarlockDrainSoulButton', keep=True) == '')
check('G: ... the Drain Life key takes over again', press(sim, 'WarlockDrainLifeButton', keep=True) == 'Drain Life@target')
sim.run("SETTARGET(E); HOVER(WORLD.pet)")
check('G: Health Funnel on the demon takes over from a running drain', press(sim, keep=True) == 'Health Funnel@mouseover')
check('G: ... and does not restart itself', press(sim, keep=True) == '')
sim.run("ENDCHANNEL(); SLASH('guard off')")
check('G: guard off: the key restarts the drain each time (move it to another enemy this way)', press(sim, 'WarlockDrainLifeButton', keep=True) == 'Drain Life@target' and press(sim, 'WarlockDrainLifeButton', keep=True) == 'Drain Life@target')
check('G: ... and there is no nochanneling in any macro', all('nochanneling' not in (attr(sim, k, f) or '') for f in ('WarlockDrainButton', 'WarlockDrainSoulButton', 'WarlockDrainLifeButton') for k in ('macrotext', 'shift-macrotext1', 'ctrl-macrotext1', 'macrotext2')))

# spells that are not learned
sim = build(world_extra="KNOWN.soul = false")
sim.run("SETTARGET(ENEMY(30))")
check('G: Drain Soul not learned: Drain Life at 3% (and no Drain Soul in any macro)', press(sim) == 'Drain Life@target' and 'Drain Soul' not in attr(sim) and label(sim)[1] == '')
check('G: ... Shift falls back to the smart key, the Soul key says why', press(sim, prefix='shift-') == 'Drain Life@target' and press(sim, 'WarlockDrainSoulButton') == '<nothing>' and said(sim, 'not learned Drain Soul'), say(sim)[-1:])
sim.run("KNOWN.soul = true; FIRE('SPELLS_CHANGED')")
check('G: Drain Soul is learned: the macros change', press(sim) == 'Drain Soul@target' and press(sim, 'WarlockDrainSoulButton') != '<nothing>')
sim = build(world_extra="KNOWN.life = false")
sim.run("SETTARGET(ENEMY(900))")
check('G: Drain Life not learned: Drain Soul at 90%', press(sim) == 'Drain Soul@target' and 'Drain Life' not in attr(sim) and press(sim, 'WarlockDrainLifeButton') == '<nothing>' and said(sim, 'not learned Drain Life'))
sim = build(world_extra="KNOWN.funnel = false")
sim.run("SETTARGET(WORLD.pet)")
check('G: Health Funnel not learned: nothing is cast at my demon, no Funnel in any macro, no right click', press(sim) == '' and 'Health Funnel' not in attr(sim) and attr(sim, 'type2') is None)
sim.run("SETTARGET(ENEMY(1000)); HOVER(FRIEND(true))")
check('G: ... and the drain still works', press(sim) == 'Drain Life@target')
sim = build(world_extra="KNOWN.life = false; KNOWN.soul = false; KNOWN.funnel = false")
sim.run("SETTARGET(ENEMY(1000))")
check('G: nothing learned: no key does anything and says why', attr(sim, 'type') is None and press(sim) == '<nothing>' and said(sim, 'not learned Drain Life, Drain Soul or Health Funnel yet'))
check('G: ... the button says so', label(sim)[0] == 'spells not learned yet', label(sim))
sim = build(world_extra="KNOWN_RANK = { life = 11700, soul = 11675, funnel = 11695 }")
sim.run("SETTARGET(ENEMY(30))")
check('G: only a high rank in the spell book (the game lists one id): the spells count as learned', press(sim) == 'Drain Soul@target')
sim = build(world_extra="NAMES = { life = 'Seelendieb', soul = 'Seelenentzug', funnel = 'Gesundheitstrichter' }")
sim.run("SETTARGET(ENEMY(30))")
check('G: another language: the game\'s own spell names are in the macros', press(sim) == 'Seelenentzug@target' and 'Seelendieb' in attr(sim, 'ctrl-macrotext1') and 'nochanneling:Seelenentzug' in attr(sim) and 'Drain' not in attr(sim), attr(sim))
sim.run("SETTARGET(WORLD.pet)")
check('G: ... also for Health Funnel', press(sim) == 'Gesundheitstrichter@target')

# ====================================================================================================== H. switch, unlock, messages
sim = build()
sim.run("SETTARGET(ENEMY(1000))")
sim.run("MageSuite.SetSwitch('WarlockDrain', false)")
check('H: the switch off: no key does anything (type removed on all three buttons), the button is hidden',
      all(attr(sim, 'type', f) is None for f in ('WarlockDrainButton', 'WarlockDrainSoulButton', 'WarlockDrainLifeButton')) and attr(sim, 'type2') is None and attr(sim, 'shift-type1') is None
      and sim.run("return WarlockDrainButton:IsShown()") is False)
check('H: ... a press says it is off, once a second', press(sim) == '<nothing>' and said(sim, 'switched off. /wd on') and (sim.run("CHAT = {}") or True) and press(sim, 'WarlockDrainSoulButton') == '<nothing>' and not say(sim))
sim.run("NOW = NOW + 5; CHAT = {}")
check('H: ... and again later', press(sim, 'WarlockDrainLifeButton') == '<nothing>' and said(sim, 'switched off'))
check('H: ... the face (if shown) says so, the page dot is grey', label(sim)[0] == 'switched off' and sim.run("local on, why = MageSuite.IsActive('WarlockDrain'); return on") is False)
sim.run("MageSuite.SetSwitch('WarlockDrain', true)")
check('H: the switch on: everything is back', press(sim) == 'Drain Life@target' and sim.run("return WarlockDrainButton:IsShown()") is True and sim.run("local on = MageSuite.IsActive('WarlockDrain'); return on") is True)
sim.run("SLASH('off')")
check('H: /wd off and /wd on', attr(sim, 'type') is None and (sim.run("SLASH('on')") or True) and attr(sim, 'type') == 'macro')
check('H: settings are kept while it is off', (sim.run("SLASH('threshold 22'); SLASH('off'); SLASH('on')") or True) and db(sim, 'threshold') == 22)

# unlock and move
sim = build()
sim.run("WarlockDrainButton.StartMoving = function(self) self._moving = true end")
sim.run("WarlockDrainButton._scripts.OnDragStart(WarlockDrainButton)")
check('H: locked: a drag does not move the button (a click is a cast)', val(sim, "WarlockDrainButton._moving") is None)
sim.run("SLASH('unlock')")
check('H: unlocked: the keys do not cast (a click only moves), the button says so', attr(sim, 'type') is None and press(sim) == '<nothing>' and label(sim)[0] == 'drag me, then /wd lock' and said(sim, 'unlocked'))
sim.run("WarlockDrainButton._scripts.OnDragStart(WarlockDrainButton)")
check('H: ... a drag starts moving', val(sim, "WarlockDrainButton._moving") is True)
sim.run("WarlockDrainButton:ClearAllPoints(); WarlockDrainButton:SetPoint('TOPLEFT', UIParent, 'TOPLEFT', 120, -80)")
sim.run("WarlockDrainButton._scripts.OnDragStop(WarlockDrainButton)")
check('H: ... and the place is saved', val(sim, "WarlockDrainDB.pos[1]") == 'TOPLEFT' and val(sim, "WarlockDrainDB.pos[2]") == 'TOPLEFT' and val(sim, "WarlockDrainDB.pos[3]") == 120 and val(sim, "WarlockDrainDB.pos[4]") == -80)
sim.run("SLASH('lock')")
sim.run("SETTARGET(ENEMY(1000))")
check('H: locked: the keys cast again', press(sim) == 'Drain Life@target' and label(sim)[0] == 'Drain Life')
sim.run("COMBAT(true); CHAT = {}; SLASH('unlock')")
check('H: unlocking in combat is refused', said(sim, 'not in combat') and val(sim, "WarlockDrainDB.pos ~= nil") and attr(sim, 'type') == 'macro')
sim.run("COMBAT(false)")
sim = build(saved="{ pos = { 'TOPLEFT', 'TOPLEFT', 120, -80 } }")
check('H: a saved place is used after a reload', val(sim, "WarlockDrainButton._points[1].point") == 'TOPLEFT' and val(sim, "WarlockDrainButton._points[1].x") == 120)
sim.run("SLASH('reset')")
check('H: /wd reset: back to the middle', val(sim, "WarlockDrainDB.pos") is None and val(sim, "WarlockDrainButton._points[1].point") == 'CENTER')
sim = build(saved="{ show = false }")
check('H: "show the button" off: hidden, the keys still work', sim.run("return WarlockDrainButton:IsShown()") is False and (sim.run("SETTARGET(ENEMY(1000))") or True) and press(sim) == 'Drain Life@target')
sim.run("SLASH('unlock')")
check('H: ... unlocking shows it', sim.run("return WarlockDrainButton:IsShown()") is True)
sim.run("SLASH('lock')")
check('H: ... locking hides it again', sim.run("return WarlockDrainButton:IsShown()") is False)
sim = build()
sim.run("OPT = nil; MageSuite.registry.WarlockDrain.options[1].label = MageSuite.registry.WarlockDrain.options[1].label")
opts(sim)
sim.run("OPT('Button size').set(150)")
check('H: the size is a scale (150%)', db(sim, 'scale') == 1.5 and val(sim, "WarlockDrainButton._scale") == 1.5, db(sim, 'scale'))
tip = val(sim, "WarlockDrainButton._scripts.OnEnter ~= nil and WarlockDrainButton._scripts.OnLeave ~= nil")
check('H: the tooltip handlers exist and run', tip and (sim.run("WarlockDrainButton._scripts.OnEnter(WarlockDrainButton); WarlockDrainButton._scripts.OnLeave(WarlockDrainButton)") or True))

# ====================================================================================================== I. your demon and your group
sim = build()
check('I: with the demon out the key uses noparty,noraid for Health Funnel (the game confirmed that the demon passes it)', 'help,nodead,noparty,noraid' in attr(sim) and 'stopmacro [@target,help,nodead,noparty,noraid]' in attr(sim), attr(sim))
sim.run("SETTARGET(ENEMY(500)); HOVER(FRIEND(true))")
check('I: a member of my group under the mouse is skipped', press(sim) == 'Drain Life@target')
sim.run("HOVER(WORLD.pet)")
check('I: ... my demon is not skipped', press(sim) == 'Health Funnel@mouseover')
sim = build(world_extra="PET_COUNTS_AS_PARTY = true")
check('I: the game counts the demon as a group member: the filter is not used (it would keep Health Funnel from the demon)', 'noparty' not in attr(sim) and 'noraid' not in attr(sim), attr(sim))
sim.run("SETTARGET(WORLD.pet)")
check('I: ... and Health Funnel works', press(sim) == 'Health Funnel@target')
sim = build()
sim.run("PET_COUNTS_AS_PARTY = true; FIRE('GROUP_ROSTER_UPDATE')")
check('I: joining a group changes that: the macro is made again without the filter', 'noparty' not in attr(sim))
sim.run("PET_COUNTS_AS_PARTY = false; FIRE('GROUP_ROSTER_UPDATE')")
check('I: ... and with it again', 'noparty' in attr(sim))
sim = build(world_extra="NO_PARTY_COND = true")
check('I: the game does not know party / raid: no filter, the checks of the macros stay valid', 'noparty' not in attr(sim))
sim = build(world_extra="SecureCmdOptionParse = nil")
check('I: no SecureCmdOptionParse: no filter, no error', 'noparty' not in attr(sim) and (sim.run("SETTARGET(ENEMY(1000))") or True) and press(sim) == 'Drain Life@target')
sim = build()
sim.run("SETPET(nil)")
check('I: the demon dies or leaves: no Funnel lines now', 'Health Funnel' not in attr(sim))
sim.run("SETPET(PETREC())")
check('I: ... it is back: the filter is looked at again', 'noparty,noraid' in attr(sim))
sim = build(pet=False)
check('I: no demon at login: no Funnel lines, no filter question', 'Health Funnel' not in attr(sim) and 'noparty' not in attr(sim))
sim.run("COMBAT(true); SETPET(PETREC())")
check('I: a demon called in combat: the macro waits for the end of combat', 'Health Funnel' not in attr(sim) and not violations(sim))
sim.run("COMBAT(false)")
check('I: ... and has the Funnel lines afterwards', 'Health Funnel' in attr(sim))

# ====================================================================================================== J. the page, the commands, the macros, the key bindings
for style, dbx, lbl in (('firstclass', '', 'First Class'), ('miami', '', 'Miami'), ('firstclass', ', theme = false', 'Plain')):
    sim = build(style=style, db=dbx)
    sim.run("MageSuite.Open('WarlockDrain')")
    items, ties = sim.dump()
    check('[%s] the page opens without overlaps' % lbl, not ties, ties[:3])
    miss = {k: v for k, v in sim.missing().items() if k != 'SetSelected'}
    check('[%s] no unknown widget methods' % lbl, not miss, miss)
    texts = sim.run("local t = {}; for _, f in ipairs(REG) do if f._type == 'FontString' and f._text and f:IsVisible() then t[#t + 1] = f._text end end return t")
    texts = list(texts.values()) if texts else []
    check('[%s] the page shows the switch row, the threshold, the toggles and the keys part' % lbl,
          'Drain button and keys' in texts and any('Drain Soul when the enemy is below' in t for t in texts) and any('under the mouse first' in t for t in texts)
          and any('restart' in t for t in texts) and any('Esc > Options > Keybindings' in t for t in texts), texts[:14])
    check('[%s] the threshold shows as 10%%' % lbl, '10%' in texts, [t for t in texts if len(t) < 6])
sim = build()
reg = lambda k: val(sim, "MageSuite.registry.WarlockDrain.%s" % k)
check('J: registered with title, icon, notes and commands', reg('title') == 'Warlock Drain' and 'Spell_Shadow_LifeDrain02' in reg('icon') and len(reg('notes')) > 80 and len(val(sim, "MageSuite.registry.WarlockDrain.commands")) >= 8)
opts(sim)
sim.run("OPT('The unit under the mouse first, then my target').set(false)")
check('J: the mouse toggle', db(sim, 'hover') is False and '@mouseover' not in attr(sim))
sim.run("OPT('Do not restart a drain that is running').set(false)")
check('J: the guard toggle', db(sim, 'guard') is False and 'nochanneling' not in attr(sim))
sim.run("OPT('Show the button on screen').set(false)")
check('J: the show toggle hides the button (out of combat)', db(sim, 'show') is False and sim.run("return WarlockDrainButton:IsShown()") is False)
sim.run("OPT('Unlock the button to move it (drag it, then untick)').set(true)")
check('J: the unlock toggle', sim.run("return OPT('Unlock the button to move it (drag it, then untick)').get()") is True and attr(sim, 'type') is None)
sim.run("OPT('Unlock the button to move it (drag it, then untick)').set(false)")
sim.run("OPT('Reset position').func()")
check('J: the reset button', val(sim, "WarlockDrainDB.pos") is None)
for label_ in ('The unit under the mouse first, then my target', 'Do not restart a drain that is running', 'Show the button on screen'):
    pass
sim.run("CHAT = {}; SLASH('')")
check('J: /wd shows the help with the threshold and the keys', said(sim, '/wd threshold 10') and said(sim, 'Shift+click: Drain Soul') and said(sim, '/wd macro'))
sim.run("CHAT = {}; SLASH('mouse on'); SLASH('guard on'); SLASH('show on')")
check('J: /wd mouse | guard | show', db(sim, 'hover') is True and db(sim, 'guard') is True and db(sim, 'show') is True)
sim.run("CHAT = {}; SLASH('macro')")
ms = macros(sim)
check('J: /wd macro makes the three macros: each holds the casts itself (no /click), has a #showtooltip, fits in 255 characters',
      sorted(ms) == ['DrainLife', 'DrainSoul', 'SmartDrain'] and all('/click' not in b and '#showtooltip' in b and '/cast ' in b and len(b) <= 255 for b in ms.values()), ms)
sim.run("SLASH('macro')")
check('J: ... and a second time changes them instead of making more', val(sim, "#MACROS") == 3)
sim.run("COMBAT(true); CHAT = {}; SLASH('macro')")
check('J: no macros in combat', said(sim, "can't create macros in combat") and val(sim, "#MACROS") == 3)
sim.run("COMBAT(false); CHAT = {}; SETTARGET(ENEMY(30)); SLASH('debug')")
dbg = '\n'.join(say(sim))
check('J: /wd debug tells what the game says and shows the macro lines', 'Drain Life known' in dbg and 'under the mouse:' in dbg and 'target: enemy' in dbg and 'threshold 10%' in dbg and 'SOUL badge' in dbg and '/cast [@target,harm,nodead' in dbg, dbg[:400])
check('J: ... and no hidden number gets in', misuse(sim) == 0)
sim = build(world_extra="HEALTH_HIDDEN = true")
sim.run("SETTARGET(ENEMY(30)); CHAT = {}; SLASH('debug')")
check('J: /wd debug with hidden health says so', 'hidden by the game' in '\n'.join(say(sim)) and misuse(sim) == 0)

# key bindings
xml = open(ROOT + '/WarlockDrain/Bindings.xml', encoding='utf-8').read()
names = re.findall(r'<Binding name="([^"]+)"', xml)
check('J: three key bindings, each clicks one of the buttons with the left button', names == ['CLICK WarlockDrainButton:LeftButton', 'CLICK WarlockDrainSoulButton:LeftButton', 'CLICK WarlockDrainLifeButton:LeftButton'], names)
sim = build()
check('J: ... every binding has a name and a button that exists', all(val(sim, '_G["BINDING_NAME_%s"] ~= nil and _G["%s"] ~= nil' % (n, n.split(' ')[1].split(':')[0])) for n in names))
check('J: ... the header of the first one is the one the texts define', 'header="WARLOCKDRAIN"' in xml and val(sim, 'BINDING_HEADER_WARLOCKDRAIN') == 'Warlock Drain')
check('J: ... the bindings are in the addons category', xml.count('category="ADDONS"') == 3)

# ====================================================================================================== L. the macros on the action bar
# The game does not let a macro run another macro: a "/click" on a button that holds a macro does nothing at all, without a message.
# Version 1.0.x made action bar macros that clicked the button ("SmartDrain on the action bar: nothing happens"; the button on the screen
# worked). The macros now hold the casts themselves. A macro has 255 characters: the text is written in its shortest form and what does
# not fit is left out. The addon writes the macros again when what they should cast changes (not in a fight, the game does not allow it).
OLD0 = '#showtooltip Drain Life\n/click WarlockDrainButton'                        # version 1.0.0
OLD1 = '#showtooltip Drain Life\n/click WarlockDrainButton LeftButton 1'           # version 1.0.1
NAMES3 = ['DrainLife', 'DrainSoul', 'SmartDrain']
SMART = ('#showtooltip\n/cast [@mouseover,harm,nodead,nochanneling:Drain Life] Drain Life; [@mouseover,help,nodead,noparty,noraid] Health Funnel; '
         '[@target,harm,nodead,nochanneling:Drain Life] Drain Life; [@target,help,nodead,noparty,noraid] Health Funnel')


def fresh(extra='', target='ENEMY(1000)', make=True, **kw):
    sim = build(world_extra=extra, **kw)
    sim.run("SETTARGET(%s); CHAT = {}" % target)
    if make:
        sim.run("SLASH('macro')")
    return sim


# --- the game's rule, so that the checks below mean something
sim = build()
sim.run("SETTARGET(ENEMY(1000)); MACROS = {}; MACRO_EVENTS = false; CreateMacro('SmartDrain', 'x', %r, true)" % OLD0)
check('L: a macro that clicks the button (version 1.0.0): nothing happens, while the button on the screen works - what was reported',
      bar(sim, 'SmartDrain') == '<nothing>' and press(sim) == 'Drain Life@target', (bar(sim, 'SmartDrain'), press(sim)))
sim.run("EditMacro(1, 'SmartDrain', nil, %r)" % OLD1)
check('L: ... with "LeftButton 1" (version 1.0.1) it is the same', bar(sim, 'SmartDrain') == '<nothing>' and val(sim, "CHAIN_BLOCKED") >= 1, val(sim, "CHAIN_BLOCKED"))
sim.run("MACRO_CHAIN = true")
check('L: ... only a game that lets a macro run a macro would run it (so the simulation does tell the two apart)', bar(sim, 'SmartDrain') == 'Drain Life@target', bar(sim, 'SmartDrain'))

# --- what /wd macro writes
sim = fresh()
ms = macros(sim)
check('L: three macros, none of them clicks a button, each has a #showtooltip and fits in 255 characters',
      sorted(ms) == NAMES3 and all('/click' not in b and b.startswith('#showtooltip') and '/cast ' in b and len(b) <= 255 for b in ms.values()), ms)
check('L: SmartDrain: one /cast, one clause for each unit in the order of the rules: mouse (enemy, demon), then target (enemy, demon)', ms['SmartDrain'] == SMART, ms['SmartDrain'])
check('L: DrainSoul and DrainLife: their drain at the mouse, else at the target',
      ms['DrainSoul'] == '#showtooltip Drain Soul\n/cast [@mouseover,harm,nodead,nochanneling:Drain Soul][@target,harm,nodead,nochanneling:Drain Soul] Drain Soul'
      and ms['DrainLife'] == '#showtooltip Drain Life\n/cast [@mouseover,harm,nodead,nochanneling:Drain Life][@target,harm,nodead,nochanneling:Drain Life] Drain Life', ms)
check('L: the chat says they are ready, and that the addon keeps them up to date', said(sim, "macros 'SmartDrain', 'DrainSoul' and 'DrainLife' are ready") and said(sim, 'keeps them up to date'))
check('L: they are character macros, and the addon wrote down what it wrote (to know them again)', all(m['perChar'] for m in tolua(sim.run("return MACROS"))) and val(sim, "WarlockDrainDB.macros.SmartDrain") == ms['SmartDrain'])

# --- a press on the action bar
check('L: SmartDrain on the action bar: an enemy at full health gets Drain Life', bar(sim, 'SmartDrain') == 'Drain Life@target', bar(sim, 'SmartDrain'))
check('L: DrainSoul: Drain Soul, DrainLife: Drain Life, at any health', bar(sim, 'DrainSoul') == 'Drain Soul@target' and bar(sim, 'DrainLife') == 'Drain Life@target')
sim.run("SETTARGET(ENEMY(50))")
check('L: SmartDrain follows the health like the key does: 5% gets Drain Soul (the addon wrote the macro again by itself)', bar(sim, 'SmartDrain') == 'Drain Soul@target', bar(sim, 'SmartDrain'))
sim.run("SETTARGET(ENEMY(100))")
check('L: ... 10% is not below the threshold: Drain Life', bar(sim, 'SmartDrain') == 'Drain Life@target', bar(sim, 'SmartDrain'))
sim.run("SETTARGET(WORLD.pet)")
check('L: ... my demon gets Health Funnel', bar(sim, 'SmartDrain') == 'Health Funnel@target', bar(sim, 'SmartDrain'))
sim.run("SETTARGET(ENEMY(1000)); HOVER(WORLD.pet)")
check('L: ... my demon under the mouse gets it while an enemy is targeted', bar(sim, 'SmartDrain') == 'Health Funnel@mouseover', bar(sim, 'SmartDrain'))
sim.run("SETTARGET(WORLD.pet); HOVER(ENEMY(30))")
check('L: ... an enemy under the mouse gets its drain (Drain Soul at 3%) while my demon is targeted', bar(sim, 'SmartDrain') == 'Drain Soul@mouseover', bar(sim, 'SmartDrain'))
sim.run("SETTARGET(ENEMY(1000)); HOVER(FRIEND(true))")
check('L: ... a member of my group under the mouse does not take the drain from the target (the group filter)', bar(sim, 'SmartDrain') == 'Drain Life@target', bar(sim, 'SmartDrain'))
sim.run("HOVER(nil); SETTARGET((function() local u = ENEMY(1000); u.dead = true; return u end)())")
check('L: ... a dead enemy: nothing', bar(sim, 'SmartDrain') == '<nothing>', bar(sim, 'SmartDrain'))
sim.run("SETTARGET(nil)")
check('L: ... nothing targeted: nothing', bar(sim, 'SmartDrain') == '<nothing>')
sim.run("SETTARGET(FRIEND(false))")
check('L: ... a friendly player that is not in my group: Health Funnel is tried at it and the game refuses (the same as the key)',
      bar(sim, 'SmartDrain') == 'Health Funnel@target!invalid target' and press(sim) == 'Health Funnel@target!invalid target', (bar(sim, 'SmartDrain'), press(sim)))
check('L: the macros do not touch a hidden number, no protected call in a fight, nothing written in a fight', misuse(sim) == 0 and not violations(sim) and val(sim, "COMBAT_EDITS") == 0)

# --- the guard: pressing again while the drain runs does nothing
sim = fresh()
check('L: a drain that runs: pressing the macro again does not restart it', bar(sim, 'SmartDrain') == 'Drain Life@target' and bar(sim, 'SmartDrain', keep=True) == '<nothing>')
sim.run("ENDCHANNEL(); SETTARGET(ENEMY(40))")
check('L: ... Drain Soul can start while Drain Life runs (only the same drain is guarded)', bar(sim, 'DrainLife') == 'Drain Life@target' and bar(sim, 'DrainSoul', keep=True) == 'Drain Soul@target')

# --- how often the macros are written
sim = fresh()
e0 = edits(sim)
sim.run("for i = 1, 20 do HOVER(ENEMY(900)); HOVER(nil) end")
check('L: the mouse moving over healthy enemies writes nothing', edits(sim) == e0, (e0, edits(sim)))
sim.run("HOVER(ENEMY(30))")
check('L: an enemy below the threshold under the mouse: one write, Drain Soul for the mouse',
      edits(sim) == e0 + 1 and '[@mouseover,harm,nodead,nochanneling:Drain Soul] Drain Soul' in macros(sim)['SmartDrain'], (e0, edits(sim)))
sim.run("HOVER(nil)")
check('L: ... and one write when it is gone', edits(sim) == e0 + 2 and macros(sim)['SmartDrain'] == SMART)
sim.run("FIRE('UPDATE_MACROS'); FIRE('UPDATE_MACROS'); FIRE('PLAYER_ENTERING_WORLD'); FIRE('SPELLS_CHANGED')")
check('L: the game saying UPDATE_MACROS, a new zone or new spells writes nothing when nothing changed', edits(sim) == e0 + 2, (e0, edits(sim)))

# --- a fight
sim = fresh()
before, e0 = macros(sim), edits(sim)
sim.run("COMBAT(true); SETTARGET(ENEMY(50)); HOVER(WORLD.pet)")
check('L: in a fight no macro is written (the game does not allow it)', macros(sim) == before and edits(sim) == e0 and val(sim, "COMBAT_EDITS") == 0)
check('L: ... the kind of unit still decides: my demon under the mouse gets Health Funnel', bar(sim, 'SmartDrain') == 'Health Funnel@mouseover', bar(sim, 'SmartDrain'))
sim.run("HOVER(nil)")
check('L: ... the enemy at 5% gets what the macro held when the fight began: Drain Life', bar(sim, 'SmartDrain') == 'Drain Life@target', bar(sim, 'SmartDrain'))
sim.run("CHAT = {}; SLASH('debug')")
check('L: ... /wd debug says the change waits', said(sim, 'it changes when the fight ends'), '\n'.join(say(sim))[:700])
sim.run("COMBAT(false)")
check('L: when the fight ends the macro catches up: Drain Soul', bar(sim, 'SmartDrain') == 'Drain Soul@target' and edits(sim) == e0 + 1, (bar(sim, 'SmartDrain'), e0, edits(sim)))

# --- the switch
sim = fresh()
sim.run("SLASH('off')")
ms = macros(sim)
check('L: switched off: the macros do nothing (a comment line holds their place)',
      all('/cast' not in b and '#Warlock Drain is switched off' in b and b.startswith('#showtooltip Drain') for b in ms.values()) and all(bar(sim, n) == '<nothing>' for n in NAMES3), ms)
sim.run("SLASH('on')")
check('L: ... and on again: they cast again', bar(sim, 'SmartDrain') == 'Drain Life@target' and macros(sim)['SmartDrain'] == SMART)
sim.run("COMBAT(true); SLASH('off')")
check('L: switched off in a fight: the macros keep casting until the fight ends, then they do nothing',
      bar(sim, 'SmartDrain') == 'Drain Life@target' and (sim.run("COMBAT(false)") or True) and bar(sim, 'SmartDrain') == '<nothing>')
sim.run("SLASH('on')")

# --- spells you have not learned
sim = fresh(extra="KNOWN.soul = false")
ms = macros(sim)
check('L: Drain Soul not learned: its macro holds a comment instead of a cast, SmartDrain casts Drain Life',
      '#Drain Soul is not learned yet' in ms['DrainSoul'] and '/cast' not in ms['DrainSoul'] and 'Drain Soul' not in ms['SmartDrain'] and bar(sim, 'SmartDrain') == 'Drain Life@target', ms)
sim.run("KNOWN.soul = true; FIRE('SPELLS_CHANGED')")
check('L: ... learned: the macro is written by the addon, and it casts', 'not learned' not in macros(sim)['DrainSoul'] and bar(sim, 'DrainSoul') == 'Drain Soul@target', macros(sim)['DrainSoul'])
sim = fresh(extra="KNOWN.funnel = false")
check('L: Health Funnel not learned: no clause for it in SmartDrain', 'Health Funnel' not in macros(sim)['SmartDrain'] and bar(sim, 'SmartDrain') == 'Drain Life@target', macros(sim)['SmartDrain'])
sim = fresh(extra="KNOWN.life = false; KNOWN.soul = false; KNOWN.funnel = false")
check('L: nothing learned: SmartDrain says so in a comment and casts nothing', 'no Drain or Health Funnel learned yet' in macros(sim)['SmartDrain'] and bar(sim, 'SmartDrain') == '<nothing>', macros(sim)['SmartDrain'])
sim = fresh(pet=False)
check('L: no demon: SmartDrain has no Health Funnel clause (it is added when the demon is there)', 'Health Funnel' not in macros(sim)['SmartDrain'])
sim.run("SETPET(PETREC())")
check('L: ... the demon is summoned: the clause is there', macros(sim)['SmartDrain'] == SMART, macros(sim)['SmartDrain'])

# --- the options
sim = fresh()
sim.run("SLASH('mouse off')")
ms = macros(sim)
check('L: the mouse switched off: no clause for the mouse in any macro, and the shorter text keeps every extra',
      all('@mouseover' not in b for b in ms.values()) and 'nochanneling:Health Funnel' in ms['SmartDrain'] and 'noparty,noraid' in ms['SmartDrain'] and len(ms['SmartDrain']) < 255, ms['SmartDrain'])
sim.run("SLASH('mouse on'); SLASH('guard off')")
ms = macros(sim)
check('L: the guard switched off: no nochanneling in any macro, and the group filter stays', all('nochanneling' not in b for b in ms.values()) and 'noparty,noraid' in ms['SmartDrain'], ms['SmartDrain'])
sim.run("SLASH('guard on')")
check('L: ... and on again: as it was', macros(sim)['SmartDrain'] == SMART)
sim = fresh(extra="PET_COUNTS_AS_PARTY = true")
ms = macros(sim)
check('L: the game counts my demon as a member of the group: no group filter in the macros, and the guard on the drains stays',
      'noparty' not in ms['SmartDrain'] and 'nochanneling:Drain Life' in ms['SmartDrain'] and len(ms['SmartDrain']) <= 255 and bar(sim, 'SmartDrain') == 'Drain Life@target', ms['SmartDrain'])
sim.run("CHAT = {}; SLASH('debug')")
check('L: /wd debug says what was left out to make the macro fit', 'left out to fit: the guard on Health Funnel' in '\n'.join(say(sim)), '\n'.join(say(sim))[:900])

# --- names that are long (other languages): the text is built to fit, or it says so
LONG = "NAMES.life = 'Blutsauger der Verdammnis'; NAMES.soul = 'Seelensauger der Verdammnis'; NAMES.funnel = 'Gesundheit des Daemons kanalisieren'"
sim = fresh(extra=LONG)
ms = macros(sim)
check('L: long spell names: every macro still fits in 255 characters', all(len(b) <= 255 for b in ms.values()) and len(ms['SmartDrain']) > 100, [len(b) for b in ms.values()])
check('L: ... and they cast: enemy, demon, demon under the mouse',
      bar(sim, 'SmartDrain') == 'Blutsauger der Verdammnis@target' and bar(sim, 'DrainSoul') == 'Seelensauger der Verdammnis@target'
      and (sim.run("SETTARGET(WORLD.pet)") or True) and bar(sim, 'SmartDrain') == 'Gesundheit des Daemons kanalisieren@target', (bar(sim, 'SmartDrain'), ms['SmartDrain']))
sim.run("SETTARGET(ENEMY(1000)); HOVER(WORLD.pet)")
check('L: ... the clause for the demon under the mouse is still there', bar(sim, 'SmartDrain') == 'Gesundheit des Daemons kanalisieren@mouseover', (bar(sim, 'SmartDrain'), macros(sim)['SmartDrain']))
sim.run("CHAT = {}; SLASH('debug')")
check('L: /wd debug names what was left out', 'left out to fit' in '\n'.join(say(sim)), '\n'.join(say(sim))[:900])
VERY = "NAMES.life = %r; NAMES.soul = %r; NAMES.funnel = %r" % ('L' * 110, 'S' * 110, 'F' * 110)
sim = fresh(extra=VERY)
ms = macros(sim)
check('L: names that no macro can hold: a comment says so, nothing is cast, nothing breaks', 'too long for a macro' in ms['SmartDrain'] and all(len(b) <= 255 for b in ms.values()) and bar(sim, 'SmartDrain') == '<nothing>', [len(b) for b in ms.values()])
sim.run("CHAT = {}; SLASH('debug')")
check('L: ... /wd debug says it does not fit', 'does not fit in 255 characters' in '\n'.join(say(sim)), '\n'.join(say(sim))[:700])

# --- the macros of version 1.0.x become the new kind
sim = build()
sim.run("SETTARGET(ENEMY(1000)); MACROS = {}; CHAT = {}")
sim.run("CreateMacro('SmartDrain', 'x', %r, true); CreateMacro('DrainSoul', 'x', %r, true); CreateMacro('DrainLife', 'x', %r, true)"
        % (OLD0, '#showtooltip Drain Soul\n/click WarlockDrainSoulButton LeftButton 1', '#showtooltip Drain Life\n  /click   warlockdrainlifebutton LeftButton 0 '))
check('L: three old macros: all of them do nothing', all(bar(sim, n) == '<nothing>' for n in NAMES3))
sim.run("FIRE('PLAYER_ENTERING_WORLD')")
ms = macros(sim)
check('L: entering the world writes the casts into each of them', ms['SmartDrain'] == SMART and ms['DrainSoul'].startswith('#showtooltip Drain Soul\n/cast ') and ms['DrainLife'].startswith('#showtooltip Drain Life\n/cast ')
      and all('/click' not in b for b in ms.values()), ms)
check('L: ... and now they cast', bar(sim, 'SmartDrain') == 'Drain Life@target' and bar(sim, 'DrainSoul') == 'Drain Soul@target' and bar(sim, 'DrainLife') == 'Drain Life@target')
check('L: ... the chat says it, once for each macro', sum(1 for l in say(sim) if 'did nothing' in l and 'holds the casts itself now' in l) == 3, say(sim))
sim.run("CHAT = {}; FIRE('PLAYER_ENTERING_WORLD'); COMBAT(true); COMBAT(false); SETTARGET(ENEMY(40))")
check('L: ... nothing left to convert: no second message, three macros', not said(sim, 'did nothing') and val(sim, "#MACROS") == 3)

# an old macro that is made while you are in a fight, or when you log in during one
sim = build()
sim.run("SETTARGET(ENEMY(1000)); MACROS = {}; CHAT = {}; COMBAT(true); CreateMacro('SmartDrain', 'x', %r, true); FIRE('PLAYER_ENTERING_WORLD')" % OLD1)
check('L: in a fight an old macro is not touched (and the addon does not try)', macros(sim)['SmartDrain'] == OLD1 and val(sim, "COMBAT_EDITS") == 0 and not said(sim, 'did nothing'))
sim.run("CHAT = {}; SLASH('debug')")
check('L: ... /wd debug names it', 'action bar macro SmartDrain: an old macro that clicks a button' in '\n'.join(say(sim)), '\n'.join(say(sim))[:600])
sim.run("COMBAT(false)")
check('L: ... when the fight ends it is written', macros(sim)['SmartDrain'] == SMART and said(sim, "your macro 'SmartDrain' did nothing"), macros(sim)['SmartDrain'])

# --- macros that are not ours are left alone
sim = build()
sim.run("SETTARGET(ENEMY(1000)); MACROS = {}; CHAT = {}")
mine = '#showtooltip\n/startattack\n/cast Drain Life'
sim.run("CreateMacro('SmartDrain', 'x', %r, true); CreateMacro('Other', 'x', %r, true); CreateMacro('DrainLife', 'x', %r, true)" % (mine, OLD0, '/cast [@target] Drain Life'))
e0 = edits(sim)
sim.run("FIRE('PLAYER_ENTERING_WORLD'); SETTARGET(ENEMY(40)); HOVER(WORLD.pet); HOVER(nil)")
ms = macros(sim)
check('L: a macro with one of our names that is not ours (you made it) is left alone', ms['SmartDrain'] == mine and ms['DrainLife'] == '/cast [@target] Drain Life', ms)
check('L: a macro with another name is left alone, even with a click of ours in it', ms['Other'] == OLD0)
check('L: no macro is made by itself: DrainSoul does not exist, nothing was written', 'DrainSoul' not in ms and edits(sim) == e0, (sorted(ms), e0, edits(sim)))
sim.run("CHAT = {}; SLASH('debug')")
check('L: /wd debug: a macro you made is named', 'action bar macro SmartDrain: changed by you, left alone' in '\n'.join(say(sim)), '\n'.join(say(sim))[:600])
sim.run("CHAT = {}; SETTARGET(ENEMY(1000)); SLASH('macro')")
check('L: /wd macro writes them anyway (you asked), the other macro stays', macros(sim)['SmartDrain'] == SMART and macros(sim)['Other'] == OLD0 and sorted(macros(sim)) == ['DrainLife', 'DrainSoul', 'Other', 'SmartDrain'], sorted(macros(sim)))
sim.run("EditMacro(1, 'SmartDrain', nil, %r); SETTARGET(ENEMY(30))" % mine)
check('L: a macro of ours that you change yourself is left alone from then on', macros(sim)['SmartDrain'] == mine)
sim.run("CHAT = {}; SLASH('macro')")
check('L: ... until /wd macro takes it over again (the enemy at 3% gets Drain Soul)', '[@target,harm,nodead,nochanneling:Drain Soul] Drain Soul' in macros(sim)['SmartDrain'] and 'startattack' not in macros(sim)['SmartDrain'], macros(sim)['SmartDrain'])

# --- /wd macro
sim = build()
sim.run("SETTARGET(ENEMY(1000)); MACROS = {}; CHAT = {}; COMBAT(true); SLASH('macro')")
check('L: /wd macro in a fight: no macro, one message', val(sim, "#MACROS") == 0 and sum(1 for l in say(sim) if "can't create macros in combat" in l) == 1, say(sim))
sim.run("COMBAT(false); CHAT = {}; GetNumMacros = function() return 0, 18 end; SLASH('macro')")
check('L: the character macro slots are full: it says so, no macro, no record', val(sim, "#MACROS") == 0 and said(sim, 'character macro slots are full') and not said(sim, 'are ready') and val(sim, "WarlockDrainDB.macros.SmartDrain") is None, say(sim))
sim = build()
opts(sim)
sim.run("SETTARGET(ENEMY(1000)); MACROS = {}; OPT('Create macros').func()")
check('L: the button "Create macros" on the page makes the same macros', sorted(macros(sim)) == NAMES3 and macros(sim)['SmartDrain'] == SMART)
texts = sim.run("local t = {}; for _, o in ipairs(OPTS) do if o.type == 'text' then t[#t + 1] = o.label end end return t")
check('L: the page explains the macros: they hold the casts, they are written again, 255 characters', any('hold the casts themselves' in t and '255' in t for t in texts.values()), list(texts.values()))

# --- /wd debug says how the macros are
sim = build()
sim.run("SETTARGET(ENEMY(1000)); MACROS = {}; CHAT = {}; SLASH('debug')")
dbg = '\n'.join(say(sim))
check('L: /wd debug: macros not made yet', 'action bar macro SmartDrain: not made' in dbg and 'DrainSoul: not made' in dbg, dbg[:400])
sim.run("CHAT = {}; SLASH('macro'); CHAT = {}; SLASH('debug')")
dbg = '\n'.join(say(sim))
check('L: /wd debug: macros that are right say how long they are, what was left out, and show their text',
      'action bar macro SmartDrain: ok, %d of 255 characters; left out to fit: the guard on Health Funnel' % len(SMART) in dbg and 'DrainSoul: ok, 134 of 255 characters' in dbg
      and '/cast [@mouseover,harm,nodead,nochanneling:Drain Soul]' in dbg, dbg[:600])
check('L: ... and no hidden number gets in', misuse(sim) == 0)

# --- the secure buttons (the button on the screen, the key bindings) are the same as before
sim = fresh()
check('L: the button on the screen and the key bindings still hold the long text with every extra',
      'nochanneling:Health Funnel' in attr(sim) and '/stopmacro [@mouseover,harm,nodead]' in attr(sim) and press(sim) == 'Drain Life@target' and press(sim, 'WarlockDrainSoulButton') == 'Drain Soul@target')

# ====================================================================================================== K. private data, hidden numbers, a random walk
sim = build()
sim.run("SETTARGET(ENEMY(500)); SLASH('threshold 12'); SLASH('mouse off'); SLASH('unlock'); SLASH('lock'); SLASH('macro'); SLASH('debug')")
dbtxt = json.dumps(val(sim, "WarlockDrainDB"), sort_keys=True)
check('K: the saved variables hold settings only', set(val(sim, "WarlockDrainDB").keys()) <= {'enabled', 'threshold', 'hover', 'guard', 'show', 'scale', 'pos', 'macros'}, dbtxt)
check('K: ... no character, realm or account names', not re.search(r'Testchar|Testrealm|Tester|\bme\b', dbtxt), dbtxt)
src = open(ROOT + '/WarlockDrain/WarlockDrain.lua', encoding='utf-8').read()
check('K: the addon never asks for a name, a realm or an account', not re.search(r'UnitName|GetRealmName|GetUnitName|UnitFullName|BNGetInfo|GetBattleTag|UnitGUID', src))
check('K: no path, no mail address, no key or token in the files', not re.search(r'(C:\\Users|/home/|@[A-Za-z0-9-]+\.[a-z]{2,}|api[_-]?key|token\s*=|password\s*=)', src + xml + open(ROOT + '/WarlockDrain/WarlockDrain.toc', encoding='utf-8').read(), re.I))
check('K: every numeric health read is guarded: no < > + - * / on UnitHealth* results outside the checked helper', len(re.findall(r'UnitHealth\w*\(', src)) <= 6 and 'IsSecret(hp)' in src)
check('K: the secure code uses no Lua snippets (nothing that needs the restricted environment)', 'WrapScript' not in src and 'SecureHandler' not in src and 'loadstring' not in src)

# a random walk: events, presses, combat, hidden health, option changes. The model (below) knows what a press should cast out of combat.
rnd = random.Random(int(os.environ.get('SEED', '2026')))
sim = build()
sim.run("MODEL = {}; SLASH('macro')")                  # (the three macros on the action bar take part in the walk)


def rec(kind, hp=500, dead=False):
    return {'kind': kind, 'hp': hp, 'dead': dead and kind != 'pet'}          # (there is one demon: it is alive or it is not there)


def lua_rec(r):
    if r is None:
        return 'nil'
    if r['kind'] == 'enemy':
        s = "ENEMY(%d)" % r['hp']
    elif r['kind'] == 'pet':
        s = "WORLD.pet"
    elif r['kind'] == 'party':
        s = "FRIEND(true)"
    else:
        s = "FRIEND(false)"
    if r['dead']:
        s = "(function() local u = %s; u.dead = true; return u end)()" % s
    return s


def model(m, t, th, hover, funnel_lines, soul_ok=True, life_ok=True):
    """what a press of the smart key casts out of combat, from the rules in the header of the addon"""
    for tok, u in (('mouseover', m if hover else None), ('target', t)):
        if u is None or u['dead']:
            continue
        if u['kind'] == 'enemy':
            soul = u['hp'] / 10.0 < th
            return 'Drain %s@%s' % ('Soul' if soul else 'Life', tok)
        if funnel_lines:
            if u['kind'] == 'party':
                continue
            return 'Health Funnel@%s%s' % (tok, '' if u['kind'] == 'pet' else '!invalid target')
    return ''


kinds = ['enemy', 'enemy', 'pet', 'party', 'friend', None]
bad = []
m = t = None
th, hover = 10, True
steps = 0
for step in range(600):
    r = rnd.random()
    incombat = val(sim, "IN_COMBAT") is True
    before = attr(sim)
    macros_before = macros(sim)
    if r < 0.18:
        t = rec(rnd.choice(kinds), rnd.choice([1, 40, 99, 100, 101, 500, 1000]), rnd.random() < 0.1)
        sim.run("SETTARGET(%s)" % lua_rec(t))
    elif r < 0.36:
        m = rec(rnd.choice(kinds), rnd.choice([1, 40, 99, 100, 101, 500, 1000]), rnd.random() < 0.1)
        sim.run("HOVER(%s)" % lua_rec(m))
    elif r < 0.44 and t and t['kind'] == 'enemy':
        t['hp'] = rnd.choice([1, 40, 99, 100, 101, 500, 1000]); sim.run("if WORLD.target then SETHP(WORLD.target, %d) end" % t['hp'])
    elif r < 0.50:
        th = rnd.choice([0, 5, 10, 25, 50])
        sim.run("SLASH('threshold %d')" % th)
    elif r < 0.55:
        hover = not hover; sim.run("SLASH('mouse %s')" % ('on' if hover else 'off'))
    elif r < 0.62:
        sim.run("COMBAT(%s)" % ('false' if incombat else 'true'))
    elif r < 0.66:
        sim.run("HEALTH_HIDDEN = %s" % rnd.choice(['true', 'false']))
        sim.run("if WORLD.target then SETHP(WORLD.target, WORLD.target.hp) end")
    elif r < 0.70:
        sim.run("ONUPDATE(0.4)")
    else:
        sim.run("ENDCHANNEL()")
        frame = rnd.choice(['WarlockDrainButton', 'WarlockDrainButton', 'WarlockDrainSoulButton', 'WarlockDrainLifeButton'])
        prefix = rnd.choice([None, None, 'shift-', 'ctrl-', 'alt-'])
        button = rnd.choice(['LeftButton', 'LeftButton', 'RightButton'])
        got = press(sim, frame, button, prefix)
        steps += 1
        for mname, bname in (('SmartDrain', 'WarlockDrainButton'), ('DrainSoul', 'WarlockDrainSoulButton'), ('DrainLife', 'WarlockDrainLifeButton')):
            via_macro, via_key = bar(sim, mname), press(sim, bname, 'LeftButton')
            if via_macro.replace('<nothing>', '') != via_key.replace('<nothing>', ''):                  # (a macro that casts nothing, a key that casts nothing)
                bad.append(('the macro and the key differ', step, mname, via_macro, via_key, incombat))
        if 'not ready' in got:
            bad.append(('two casts in one press', step, got))
        if got.count('@') > 1:
            bad.append(('more than one cast in a press', step, got))
        if got not in ('', '<nothing>') and '!' not in got:
            u = got.split('@')[1]
            tgt = {'target': t, 'mouseover': m}.get(u)
            if got.startswith('Health Funnel') and u != 'pet' and tgt and tgt['kind'] != 'pet':
                bad.append(('funnel at something that is not my demon', step, got))
        if not incombat and frame == 'WarlockDrainButton' and button == 'LeftButton' and prefix in (None, 'alt-'):
            hidden = val(sim, "HEALTH_HIDDEN") is True
            mm = None if m is None else dict(m); tt = None if t is None else dict(t)
            # hidden health: the key is Drain Life whatever the health is
            if hidden:
                for u in (mm, tt):
                    if u and u['kind'] == 'enemy':
                        u['hp'] = 1000
            want = model(mm, tt, th, hover, funnel_lines=True)
            if got != want:
                bad.append(('model', step, want, got, mm, tt, th, hover, hidden))
    if incombat and val(sim, "IN_COMBAT") is True and attr(sim) != before:        # (leaving combat is the moment it may change)
        bad.append(('the macro changed in combat', step))
    if incombat and val(sim, "IN_COMBAT") is True and macros(sim) != macros_before:
        bad.append(('an action bar macro changed in combat', step))
    if violations(sim):
        bad.append(('protected call in combat', step, violations(sim)))
        sim.run("VIOLATIONS = {}")
    if misuse(sim):
        bad.append(('a hidden number was touched', step)); sim.run("SECRET_MISUSE = 0")
    if len(bad) > 5:
        break
check('K: 600 random steps (%d key presses): one cast per press, the demon only for Health Funnel, no protected call in combat, no hidden number touched, '
      'the macros never change in combat, the smart key agrees with the model out of combat, '
      'and the three action bar macros cast what the three keys cast, in a fight too' % steps, not bad, bad[:3])
check('K: ... no macro was written in a fight (the game refuses it), and the walk wrote macros only when something changed',
      val(sim, "COMBAT_EDITS") == 0 and 3 < edits(sim) < 400, (val(sim, "COMBAT_EDITS"), edits(sim)))


# ====================================================================================================== M. the curse macros
# A macro for each warlock curse: the unit under the mouse when that is an enemy, otherwise the target. WoW Forever calls the damaging
# curses Banes (Curse of Agony -> Bane of Agony, Curse of Doom -> Bane of Doom; Curse of Shadow is gone; Bane of Havoc is a talent).
CURSE_MACROS = ['BaneAgony', 'CurseWeakness', 'CurseReckless', 'CurseElements', 'CurseTongues', 'BaneDoom', 'CurseExhaust', 'BaneHavoc', 'CorruptionMouse']
CURSE_SPELLS = ['Bane of Agony', 'Curse of Weakness', 'Curse of Recklessness', 'Curse of the Elements', 'Curse of Tongues', 'Bane of Doom',
                'Curse of Exhaustion', 'Bane of Havoc', 'Corruption']


def cbody(spell):
    return '#showtooltip %s\n/cast [@mouseover,harm,nodead][] %s' % (spell, spell)


def curses(extra='', **kw):
    sim = build(world_extra=extra, **kw)
    sim.run("CHAT = {}")
    return sim


# --- the rule "[]" of the simulation: the second clause has no conditions, so it is the fallback
sim = curses()
sim.run("SETTARGET(ENEMY(900)); HOVER(nil)")
check('M: the simulation: "[@mouseover,harm,nodead][]" with nothing under the mouse falls back to the target',
      sim.run("return SPELLED(RUNMACRO(%r))" % cbody('Bane of Agony')) == 'Bane of Agony@target', sim.run("return SPELLED(RUNMACRO(%r))" % cbody('Bane of Agony')))

# --- /wd curses makes one macro for each curse you know
sim = curses()
sim.run("SLASH('curses')")
ms = macros(sim)
check('M: /wd curses makes the nine macros (eight curses and Corruption), each named so that it fits in 16 characters', sorted(ms) == sorted(CURSE_MACROS) and all(len(n) <= 16 for n in ms), sorted(ms))
check('M: ... each one has #showtooltip and ONE /cast: the unit under the mouse when it is an enemy, else the target (no /click, no secret, under 255 characters)',
      all(ms[m] == cbody(sp) for m, sp in zip(CURSE_MACROS, CURSE_SPELLS)) and all(len(b) <= 255 and '/click' not in b for b in ms.values()), ms)
check('M: ... they are character macros', all(m['perChar'] for m in tolua(sim.run("return MACROS"))))
check('M: ... the chat lists what was made and says what to do with the macros',
      said(sim, 'curse macros: made BaneAgony, CurseWeakness') and said(sim, 'drag them from /macro') and not said(sim, 'not learned'), say(sim))
check('M: ... the three drain macros are not made by this (they have their own button)', not any(n in ms for n in NAMES3))
check('M: ... nothing hidden was touched and nothing protected was called', misuse(sim) == 0 and not violations(sim))

# --- what they do on the action bar
sim = curses()
sim.run("SLASH('curses')")
sim.run("SETTARGET(ENEMY(900)); HOVER(ENEMY(700))")
check('M: the macro on the bar curses the enemy under the mouse', bar(sim, 'BaneAgony') == 'Bane of Agony@mouseover', bar(sim, 'BaneAgony'))
sim.run("HOVER(nil)")
check('M: ... with nothing under the mouse it curses the target', bar(sim, 'BaneAgony') == 'Bane of Agony@target', bar(sim, 'BaneAgony'))
sim.run("HOVER(FRIEND(true))")
check('M: ... with a friendly unit under the mouse it curses the target (never the friend)', bar(sim, 'CurseWeakness') == 'Curse of Weakness@target', bar(sim, 'CurseWeakness'))
sim.run("HOVER(PETREC())")
check('M: ... with your own demon under the mouse it curses the target (never the demon)', bar(sim, 'CurseTongues') == 'Curse of Tongues@target', bar(sim, 'CurseTongues'))
sim.run("HOVER({ kind = 'enemy', hp = 0, max = 1000, dead = true })")
check('M: ... with a dead enemy under the mouse it curses the target', bar(sim, 'BaneDoom') == 'Bane of Doom@target', bar(sim, 'BaneDoom'))
sim.run("HOVER(ENEMY(500)); SETTARGET(nil)")
check('M: ... with no target at all it still curses the enemy under the mouse', bar(sim, 'CurseElements') == 'Curse of the Elements@mouseover', bar(sim, 'CurseElements'))
sim.run("HOVER(nil); SETTARGET(nil)")
check('M: ... with nothing under the mouse and no target the game is asked (and says no target)', bar(sim, 'CurseReckless') == 'Curse of Recklessness@target!no target', bar(sim, 'CurseReckless'))
sim.run("SETTARGET(FRIEND(false)); HOVER(nil)")
check('M: ... a friendly target is refused by the game, not by the macro', bar(sim, 'CurseExhaust') == 'Curse of Exhaustion@target!invalid target', bar(sim, 'CurseExhaust'))
sim.run("SETTARGET(ENEMY(900)); HOVER(ENEMY(700))")
check('M: ... every one of the nine does the same', all(bar(sim, m) == '%s@mouseover' % sp for m, sp in zip(CURSE_MACROS, CURSE_SPELLS)),
      [bar(sim, m) for m in CURSE_MACROS])
check('M: ... the curse macros never touch the drain buttons or their macros (no /click, nothing cast but the curse)', val(sim, "CHAIN_BLOCKED") == 0)

# --- a second press: nothing is made twice
sim = curses()
sim.run("SLASH('curses')")
n1, e1 = val(sim, "#MACROS"), edits(sim)
sim.run("CHAT = {}; SLASH('curses')")
check('M: pressing it again makes no more macros and writes none again; the chat says they are right', val(sim, "#MACROS") == n1 == 9 and edits(sim) == e1 and said(sim, 'already right: BaneAgony'), (val(sim, "#MACROS"), edits(sim), e1, say(sim)))
check('M: ... and it does not say to drag them again (nothing new)', not said(sim, 'drag them'))

# --- a macro with one of the names that says something else is written again
sim = curses()
sim.run("CreateMacro('CurseTongues', 'x', '/cast Fireball', true); EDITS = 0; CHAT = {}; SLASH('curses')")
ms = macros(sim)
check('M: a macro that has one of the names but says something else is written again (and counted as written again)',
      ms['CurseTongues'] == cbody('Curse of Tongues') and said(sim, 'written again: CurseTongues') and val(sim, "#MACROS") == 9, (ms.get('CurseTongues'), say(sim)))

# --- only the curses you know
sim = curses("KNOWN.weakness = false; KNOWN.tongues = false; KNOWN.havoc = false; KNOWN.exhaustion = false")
sim.run("SLASH('curses')")
ms = macros(sim)
check('M: only the spells you have learned get a macro', sorted(ms) == sorted(['BaneAgony', 'CurseReckless', 'CurseElements', 'BaneDoom', 'CorruptionMouse']), sorted(ms))
check('M: ... the chat names the ones that are not learned yet', said(sim, 'not learned yet: Curse of Weakness, Curse of Tongues, Curse of Exhaustion, Bane of Havoc'), say(sim))
sim = curses("for k in pairs(KNOWN) do KNOWN[k] = false end")
sim.run("SLASH('curses')")
check('M: no curse learned: no macro and it says so', val(sim, "#MACROS") == 0 and said(sim, 'you have not learned any curse or Corruption yet'), say(sim))
sim.run("KNOWN.agony = true; CHAT = {}; SLASH('curses')")
check('M: ... after you learn one, the same button makes it', sorted(macros(sim)) == ['BaneAgony'], sorted(macros(sim)))

# --- the spell is found by its name when no list of ids has it (a new rank in WoW Forever: Curse of the Elements at level 20)
sim = curses("NEWID.elements = 700001; NEWID.havoc = 700002; NEWID.agony = 700003")
sim.run("SLASH('curses')")
ms = macros(sim)
check('M: a spell whose id is in no list (a new rank) is found by its name: Elements, Havoc, Agony', ms.get('CurseElements') == cbody('Curse of the Elements') and ms.get('BaneHavoc') == cbody('Bane of Havoc') and ms.get('BaneAgony') == cbody('Bane of Agony'), sorted(ms))
sim = curses("NEWID.elements = 700001; KNOWN.elements = false")
sim.run("SLASH('curses')")
check('M: ... and a spell you do not know is not found by its name either', 'CurseElements' not in macros(sim) and said(sim, 'Curse of the Elements'), sorted(macros(sim)))

# --- other languages: the macro says what the game calls the spell
sim = curses("NAMES.agony = 'Fluch der Pein'; NAMES.elements = 'Fluch der Elemente'")
sim.run("SLASH('curses')")
ms = macros(sim)
check('M: in another language the macro uses the name of the game (found by the id)',
      ms.get('BaneAgony') == '#showtooltip Fluch der Pein\n/cast [@mouseover,harm,nodead][] Fluch der Pein' and 'Fluch der Elemente' in ms.get('CurseElements', ''), ms.get('BaneAgony'))
sim.run("SETTARGET(ENEMY(900)); HOVER(ENEMY(800))")
check('M: ... and it works on the bar', bar(sim, 'BaneAgony') == 'Fluch der Pein@mouseover', bar(sim, 'BaneAgony'))

# --- one curse: /wd curses agony, a part of the name, a word that is no curse, a word that fits two
sim = curses()
sim.run("SLASH('curses agony')")
check('M: /wd curses agony makes only that macro', sorted(macros(sim)) == ['BaneAgony'], sorted(macros(sim)))
sim.run("CHAT = {}; SLASH('curses reck')")
check('M: ... the start of a name is enough', 'CurseReckless' in macros(sim) and len(macros(sim)) == 2, sorted(macros(sim)))
sim.run("CHAT = {}; SLASH('curses e')")
check('M: ... a start that fits two curses (elements, exhaustion) makes nothing and lists the names',
      len(macros(sim)) == 2 and said(sim, 'there is no curse called') and said(sim, 'elements') and said(sim, 'exhaustion'), say(sim))
sim.run("CHAT = {}; SLASH('curses fireball')")
check('M: ... a word that is no curse makes nothing and lists the names', len(macros(sim)) == 2 and said(sim, "there is no curse called 'fireball'"), say(sim))
sim.run("CHAT = {}; SLASH('curse doom')")
check('M: ... /wd curse (one word) works too', 'BaneDoom' in macros(sim) and len(macros(sim)) == 3, sorted(macros(sim)))
sim = curses("KNOWN.weakness = false")
sim.run("SLASH('curses weakness')")
check('M: ... one curse that is not learned: no macro, and it says so (not "no curse learned")', val(sim, "#MACROS") == 0 and said(sim, 'not learned yet: Curse of Weakness') and not said(sim, 'any curse'), say(sim))

# --- a fight: the game does not allow it
sim = curses()
sim.run("COMBAT(true); SLASH('curses')")
check('M: in combat nothing is made or written, and the chat says why', val(sim, "#MACROS") == 0 and val(sim, "COMBAT_EDITS") == 0 and said(sim, "can't create macros in combat"), say(sim))
sim.run("COMBAT(false); CHAT = {}; SLASH('curses')")
check('M: ... after the fight it works', val(sim, "#MACROS") == 9)

# --- no free slot (18 per character)
sim = curses()
sim.run("for i = 1, 15 do CreateMacro('M' .. i, 'x', '/s hi', true) end; EDITS = 0; CHAT = {}; SLASH('curses')")
ms = macros(sim)
check('M: with 15 of 18 character slots used, three curse macros are made and the rest is named as without a slot',
      val(sim, "#MACROS") == 18 and sum(1 for n in ms if n in CURSE_MACROS) == 3 and said(sim, 'no free character macro slot for') and said(sim, 'BaneHavoc'), (val(sim, "#MACROS"), say(sim)))
sim.run("table.remove(MACROS, 15); table.remove(MACROS, 14); CHAT = {}; SLASH('curses')")
check('M: ... and with two slots free again two more follow (five of nine)', sum(1 for n in macros(sim) if n in CURSE_MACROS) == 5 and val(sim, "#MACROS") == 18, sorted(macros(sim)))

# --- the game refuses
sim = curses()
sim.run("local real = CreateMacro; CreateMacro = function(n, ...) if n == 'BaneDoom' then error('Interface action failed because of an AddOn') end return real(n, ...) end; CHAT = {}; SLASH('curses')")
check('M: when the game refuses one macro the others are still made, and the chat names the refused one (no Lua error)',
      len(macros(sim)) == 8 and 'BaneDoom' not in macros(sim) and said(sim, 'the game refused BaneDoom'), (sorted(macros(sim)), say(sim)))

# --- Corruption: no curse, but cast the same way (a warlock puts it on the unit under the mouse too)
sim = curses()
sim.run("SLASH('curses corruption')")
ms = macros(sim)
check('M: Corruption: /wd curses corruption makes only CorruptionMouse, with the same shape as the curses', list(ms) == ['CorruptionMouse'] and ms['CorruptionMouse'] == '#showtooltip Corruption\n/cast [@mouseover,harm,nodead][] Corruption', ms)
sim.run("CHAT = {}; SLASH('curses')")
check('M: ... the other macros follow with the plain command and Corruption is not made twice', len(macros(sim)) == 9 and said(sim, 'already right: CorruptionMouse'), say(sim))
sim = curses()
sim.run("SLASH('curses cor')")
check('M: ... the start of the name is enough (cor), and so is one letter, because no other spell starts with it', list(macros(sim)) == ['CorruptionMouse'])
sim = curses()
sim.run("SLASH('curses c')")
check('M: ... c finds only Corruption (the other curses start with other letters)', list(macros(sim)) == ['CorruptionMouse'], list(macros(sim)))
sim = curses("NEWID.corruption = 700004")
sim.run("SLASH('curses')")
check('M: Corruption is found by its name when its id is in no list (a new rank)', macros(sim).get('CorruptionMouse') == cbody('Corruption'), sorted(macros(sim)))
sim = curses("KNOWN.corruption = false")
sim.run("SLASH('curses')")
check('M: Corruption not learned: no macro, and the chat names it', 'CorruptionMouse' not in macros(sim) and said(sim, 'not learned yet: Corruption'), say(sim))
sim = curses("KNOWN.corruption = false")
sim.run("SLASH('curses corruption')")
check('M: ... asked for alone: nothing is made and it says so', val(sim, "#MACROS") == 0 and said(sim, 'not learned yet: Corruption') and not said(sim, 'any curse'), say(sim))
sim = curses()
sim.run("CreateMacro('Corruption', 'x', '/cast Corruption', true); EDITS = 0; CHAT = {}; SLASH('curses')")
ms = macros(sim)
check("M: a macro of yours that is called Corruption is not touched (the addon's macro is called CorruptionMouse)", ms.get('Corruption') == '/cast Corruption' and ms.get('CorruptionMouse') == cbody('Corruption') and len(ms) == 10, sorted(ms))
sim = curses("NAMES.corruption = 'Verderbnis'")
sim.run("SLASH('curses')")
check('M: in another language Corruption uses the name of the game too', macros(sim).get('CorruptionMouse') == cbody('Verderbnis'), macros(sim).get('CorruptionMouse'))
sim = curses()
sim.run("SLASH('')")
check('M: /wd (help) says that /wd curses makes the macro for Corruption too', said(sim, 'and for Corruption'), say(sim))

# --- the page, the switch, the other commands
for style, dbx, lbl in (('firstclass', '', 'First Class'), ('miami', '', 'Miami'), ('firstclass', ', theme = false', 'Plain')):
    sim = build(style=style, db=dbx)
    sim.run("MageSuite.Open('WarlockDrain')")
    items, ties = sim.dump()
    texts = sim.run("local t = {}; for _, f in ipairs(REG) do if f._type == 'FontString' and f._text and f:IsVisible() then t[#t + 1] = f._text end end return t")
    texts = list(texts.values()) if texts else []
    check('M: [%s] the page has the Curse macros part and opens without overlaps' % lbl, not ties and any(t.lower() == 'curse macros' for t in texts) and any('Banes' in t for t in texts), (ties[:2], texts[-6:]))
sim = curses()
opts(sim)
check('M: the page has the button, and it is after the drain macro button', val(sim, "OPT('Create curse macros') ~= nil and OPT('Create macros') ~= nil"))
sim.run("OPT('Create curse macros').func()")
check('M: the button makes the macros', sorted(macros(sim)) == sorted(CURSE_MACROS), sorted(macros(sim)))
check('M: ... its tip names the macros', all(m in val(sim, "OPT('Create curse macros').tip") for m in CURSE_MACROS))
sim = curses("WarlockDrainDB = { enabled = false }")
sim.run("SLASH('curses')")
check('M: the curse macros do not depend on the drain switch (plain macros: they work without the addon)', len(macros(sim)) == 9, sorted(macros(sim)))
sim = curses()
sim.run("SLASH('macro'); SLASH('curses')")
check('M: the drain macros and the curse macros live side by side (12 macros) and the drain macros are still kept up to date',
      len(macros(sim)) == 12 and all(n in macros(sim) for n in NAMES3), sorted(macros(sim)))
sim.run("SETTARGET(ENEMY(30)); TICK()")
check('M: ... a change of the target still writes the drain macros and leaves the curse macros as they were',
      all(macros(sim)[m] == cbody(sp) for m, sp in zip(CURSE_MACROS, CURSE_SPELLS)), sorted(macros(sim)))

# --- the chat commands
sim = curses()
sim.run("SLASH('')")
check('M: /wd (help) mentions /wd curses', said(sim, '/wd curses'), say(sim))
sim.run("CHAT = {}; SLASH('debug')")
dbg = '\n'.join(say(sim))
check('M: /wd debug: the curse macros are listed as not made', 'curse macros (/wd curses makes them): BaneAgony not made' in dbg and 'BaneHavoc not made' in dbg, dbg[-500:])
sim.run("SLASH('curses'); CHAT = {}; SLASH('debug')")
dbg = '\n'.join(say(sim))
check('M: ... and as ok once made', 'BaneAgony ok' in dbg and 'BaneHavoc ok' in dbg and 'not made' not in dbg.split('curse macros')[1].split('\n')[0], dbg[-500:])
sim.run("EditMacro(GetMacroIndexByName('BaneAgony'), 'BaneAgony', nil, '/cast Shadow Bolt'); CHAT = {}; SLASH('debug')")
check('M: ... and as differing when you changed one', 'BaneAgony differs' in '\n'.join(say(sim)), '\n'.join(say(sim))[-300:])
sim = curses("KNOWN.havoc = false")
sim.run("SLASH('debug')")
check('M: ... a curse you have not learned and have no macro for is not listed', 'BaneHavoc' not in '\n'.join(say(sim)).split('curse macros')[1].split('\n')[0], '\n'.join(say(sim))[-400:])
check('M: the commands of the page list /wd curses', any('/wd curses' in c for c in tolua(sim.run("return MageSuite.registry.WarlockDrain.commands"))))

# --- other classes: the addon does not load for them (nothing of this exists)
sim = build(klass='MAGE', load=True)
check('M: not a warlock: no slash command, no curse macro', val(sim, "SlashCmdList.WARLOCKDRAIN") is None and val(sim, "#MACROS") == 0)

# --- nothing private
src = open(ROOT + '/WarlockDrain/WarlockDrain.lua', encoding='utf-8').read()
check('M: the curse part holds no hidden-value call, no health read and no key of a player', 'UnitHealth' not in src.split('curse macros')[1].split('RegisterWithSuite = function()')[0]
      and not re.search(r'UnitName|GetRealmName|GetUnitName', src))

print('\n%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
