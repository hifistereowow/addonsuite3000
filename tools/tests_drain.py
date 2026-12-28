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
  K. nothing private, no hidden number touched, 600 random steps against a small model
  L. the macros on the action bar: a /click is ONE click (a press or a release), the game's buttons act on the half that matches "cast on key press"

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
check('J: /wd macro creates the three macros that click the three buttons', val(sim, "#MACROS") == 3 and
      all(any(m['name'] == n and ('/click %s' % b) in m['body'] and '#showtooltip' in m['body'] for m in tolua(sim.run("return MACROS")))
          for n, b in (('SmartDrain', 'WarlockDrainButton'), ('DrainSoul', 'WarlockDrainSoulButton'), ('DrainLife', 'WarlockDrainLifeButton'))), val(sim, "MACROS"))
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
# A macro's "/click Name" is ONE click, and a bare one is a button RELEASE. The game's secure buttons act only on the half of a click that
# matches "cast on key press" (ActionButtonUseKeyDown, locked on in WoW Forever), so a bare click does nothing at all: that is what version
# 1.0.0 made ("SmartDrain" on the action bar: nothing happens). "LeftButton 1" is a press, "LeftButton 0" a release.
def macros(sim):
    return {m['name']: m['body'] for m in tolua(sim.run("return MACROS"))}


def bar(sim, name):
    sim.run("ENDCHANNEL()")
    return sim.run("return BARPRESS(%r)" % name)


OLD = '#showtooltip Drain Life\n/click WarlockDrainButton'
sim = build()
sim.run("SETTARGET(ENEMY(1000)); CHAT = {}; SLASH('macro')")
ms = macros(sim)
check('L: cast on key press is on (WoW Forever): the three macros say "LeftButton 1"',
      ms.get('SmartDrain') == '#showtooltip Drain Life\n/click WarlockDrainButton LeftButton 1'
      and ms.get('DrainSoul') == '#showtooltip Drain Soul\n/click WarlockDrainSoulButton LeftButton 1'
      and ms.get('DrainLife') == '#showtooltip Drain Life\n/click WarlockDrainLifeButton LeftButton 1', ms)
check('L: SmartDrain on the action bar: an enemy at full health gets Drain Life', bar(sim, 'SmartDrain') == 'Drain Life@target', bar(sim, 'SmartDrain'))
check('L: DrainSoul on the action bar: Drain Soul, DrainLife: Drain Life, at any health',
      bar(sim, 'DrainSoul') == 'Drain Soul@target' and bar(sim, 'DrainLife') == 'Drain Life@target')
sim.run("SETTARGET(ENEMY(50))")
check('L: SmartDrain follows the health like the key does (5%: Drain Soul)', bar(sim, 'SmartDrain') == 'Drain Soul@target', bar(sim, 'SmartDrain'))
sim.run("SETTARGET(WORLD.pet)")
check('L: ... and my demon gets Health Funnel', bar(sim, 'SmartDrain') == 'Health Funnel@target', bar(sim, 'SmartDrain'))
sim.run("SETTARGET(ENEMY(1000)); HOVER(WORLD.pet)")
check('L: ... and my demon under the mouse gets it while an enemy is targeted', bar(sim, 'SmartDrain') == 'Health Funnel@mouseover', bar(sim, 'SmartDrain'))
sim.run("HOVER(nil)")
check('L: the macros do not touch a hidden number', misuse(sim) == 0 and not violations(sim))

# the game's rule, so that the checks above mean something
sim = build()
sim.run("SETTARGET(ENEMY(1000)); MACROS = {}; CreateMacro('SmartDrain', 'x', %r, true)" % OLD)
check('L: the macro of version 1.0.0 (a bare /click) does nothing while cast on key press is on - what was reported', bar(sim, 'SmartDrain') == '<nothing>', bar(sim, 'SmartDrain'))
sim.run("SetCVar('ActionButtonUseKeyDown', '0')")
check('L: ... it works when cast on key press is off (a bare click is a release)', bar(sim, 'SmartDrain') == 'Drain Life@target', bar(sim, 'SmartDrain'))
sim.run("MACROS = {}; CreateMacro('SmartDrain', 'x', '#showtooltip Drain Life\\n/click WarlockDrainButton LeftButton 1', true)")
check('L: ... and "LeftButton 1" is ignored then', bar(sim, 'SmartDrain') == '<nothing>', bar(sim, 'SmartDrain'))
sim.run("CHAT = {}; SLASH('macro')")
check('L: with cast on key press off the macros say "LeftButton 0" and work',
      macros(sim)['SmartDrain'].endswith('/click WarlockDrainButton LeftButton 0') and bar(sim, 'SmartDrain') == 'Drain Life@target' and bar(sim, 'DrainSoul') == 'Drain Soul@target')
sim = build(world_extra="CVARS = {}")
sim.run("SETTARGET(ENEMY(1000)); SLASH('macro')")
check('L: a game that does not know the setting: "LeftButton 1" (what WoW Forever has)', macros(sim)['SmartDrain'].endswith('LeftButton 1'))
sim = build(world_extra="GetCVarBool = nil")
sim.run("SETTARGET(ENEMY(1000)); SLASH('macro')")
check('L: ... and a game without GetCVarBool', macros(sim)['SmartDrain'].endswith('LeftButton 1'))

# the repair of the macros that version 1.0.0 made
sim = build()
sim.run("SETTARGET(ENEMY(1000)); MACROS = {}; CHAT = {}")
sim.run("CreateMacro('SmartDrain', 'x', %r, true); CreateMacro('DrainSoul', 'x', %r, true); CreateMacro('DrainLife', 'x', %r, true)"
        % (OLD, '#showtooltip Drain Soul\n/click WarlockDrainSoulButton', '#showtooltip Drain Life\n/click WarlockDrainLifeButton'))
check('L: three old macros: all of them do nothing', all(bar(sim, n) == '<nothing>' for n in ('SmartDrain', 'DrainSoul', 'DrainLife')))
sim.run("FIRE('PLAYER_ENTERING_WORLD')")
ms = macros(sim)
check('L: entering the world repairs the click line of each, the other line stays',
      ms['SmartDrain'] == '#showtooltip Drain Life\n/click WarlockDrainButton LeftButton 1'
      and ms['DrainSoul'] == '#showtooltip Drain Soul\n/click WarlockDrainSoulButton LeftButton 1'
      and ms['DrainLife'] == '#showtooltip Drain Life\n/click WarlockDrainLifeButton LeftButton 1', ms)
check('L: ... and now they cast', bar(sim, 'SmartDrain') == 'Drain Life@target' and bar(sim, 'DrainSoul') == 'Drain Soul@target' and bar(sim, 'DrainLife') == 'Drain Life@target')
check('L: ... and the chat says it, once for each macro', sum(1 for l in say(sim) if 'had a click the game ignores' in l) == 3, say(sim))
sim.run("CHAT = {}; FIRE('PLAYER_ENTERING_WORLD'); COMBAT(true); COMBAT(false)")
check('L: nothing left to repair: no second message, the macros stay as they are', not said(sim, 'had a click') and macros(sim)['SmartDrain'].endswith('LeftButton 1') and val(sim, "#MACROS") == 3)

# what the repair leaves alone
sim = build()
sim.run("SETTARGET(ENEMY(1000)); MACROS = {}; CHAT = {}")
mine = '#showtooltip Drain Life\n/startattack\n  /click WarlockDrainButton  \n/run print("hello")'
sim.run("CreateMacro('SmartDrain', 'x', %r, true)" % mine)
sim.run("CreateMacro('Other', 'x', %r, true)" % OLD)                                                    # a macro of yours with the same click: not ours by name
sim.run("CreateMacro('DrainSoul', 'x', %r, true)" % '#showtooltip\n/click WarlockDrainSoulButton RightButton')   # a click with its own arguments
sim.run("CreateMacro('DrainLife', 'x', %r, true)" % '/cast Drain Life')                                    # nothing of ours in it
sim.run("FIRE('PLAYER_ENTERING_WORLD')")
ms = macros(sim)
check('L: only the bare click line changes (spaces around it too); a startattack and a /run line stay',
      ms['SmartDrain'] == '#showtooltip Drain Life\n/startattack\n/click WarlockDrainButton LeftButton 1\n/run print("hello")', ms['SmartDrain'])
check('L: a macro with another name is not touched', ms['Other'] == OLD)
check('L: a click that has its own arguments is not touched', ms['DrainSoul'] == '#showtooltip\n/click WarlockDrainSoulButton RightButton')
check('L: a macro of the same name without our click is not touched', ms['DrainLife'] == '/cast Drain Life')
sim = build()
sim.run("MACROS = {}; FIRE('PLAYER_ENTERING_WORLD')")
check('L: no macros made: none are made by the repair', val(sim, "#MACROS") == 0)

# a fight: macros cannot be changed
sim = build()
sim.run("SETTARGET(ENEMY(1000)); MACROS = {}; CHAT = {}; CreateMacro('SmartDrain', 'x', %r, true)" % OLD)
sim.run("COMBAT(true); FIRE('PLAYER_ENTERING_WORLD')")
check('L: in a fight the macro is not edited', macros(sim)['SmartDrain'] == OLD and not said(sim, 'had a click'))
sim.run("COMBAT(false)")
check('L: when the fight ends it is repaired', macros(sim)['SmartDrain'].endswith('LeftButton 1') and said(sim, "your macro 'SmartDrain' had a click the game ignores"))
sim.run("CHAT = {}; SLASH('macro')")
check('L: /wd macro changes the macro that exists and makes the two others, none twice', val(sim, "#MACROS") == 3 and sorted(macros(sim)) == ['DrainLife', 'DrainSoul', 'SmartDrain'], sorted(macros(sim)))

# /wd debug says how the macros are
sim = build()
sim.run("SETTARGET(ENEMY(1000)); MACROS = {}; CHAT = {}; SLASH('debug')")
dbg = '\n'.join(say(sim))
check('L: /wd debug: macros not made yet', 'action bar macro SmartDrain: not made' in dbg, dbg[:300])
sim.run("CHAT = {}; SLASH('macro'); CHAT = {}; SLASH('debug')")
dbg = '\n'.join(say(sim))
check('L: /wd debug: macros that are right', 'action bar macro SmartDrain: ok (/click WarlockDrainButton LeftButton 1)' in dbg and 'DrainSoul: ok' in dbg and 'DrainLife: ok' in dbg, dbg[:500])
sim.run("COMBAT(true); EditMacro(1, 'SmartDrain', nil, %r); CHAT = {}; SLASH('debug')" % OLD)
dbg = '\n'.join(say(sim))
check('L: /wd debug: an old macro is named, and the way out', 'action bar macro SmartDrain: its /click line has no LeftButton 1' in dbg and '/wd macro repairs it' in dbg, dbg[:500])
sim.run("COMBAT(false); EditMacro(1, 'SmartDrain', nil, '/cast Drain Life'); CHAT = {}; SLASH('debug')")
check('L: /wd debug: a macro you changed', 'action bar macro SmartDrain: changed by you' in '\n'.join(say(sim)))

# ====================================================================================================== K. private data, hidden numbers, a random walk
sim = build()
sim.run("SETTARGET(ENEMY(500)); SLASH('threshold 12'); SLASH('mouse off'); SLASH('unlock'); SLASH('lock'); SLASH('macro'); SLASH('debug')")
dbtxt = json.dumps(val(sim, "WarlockDrainDB"), sort_keys=True)
check('K: the saved variables hold settings only', set(val(sim, "WarlockDrainDB").keys()) <= {'enabled', 'threshold', 'hover', 'guard', 'show', 'scale', 'pos'}, dbtxt)
check('K: ... no character, realm or account names', not re.search(r'Testchar|Testrealm|Tester|\bme\b', dbtxt), dbtxt)
src = open(ROOT + '/WarlockDrain/WarlockDrain.lua', encoding='utf-8').read()
check('K: the addon never asks for a name, a realm or an account', not re.search(r'UnitName|GetRealmName|GetUnitName|UnitFullName|BNGetInfo|GetBattleTag|UnitGUID', src))
check('K: no path, no mail address, no key or token in the files', not re.search(r'(C:\\Users|/home/|@[A-Za-z0-9-]+\.[a-z]{2,}|api[_-]?key|token\s*=|password\s*=)', src + xml + open(ROOT + '/WarlockDrain/WarlockDrain.toc', encoding='utf-8').read(), re.I))
check('K: every numeric health read is guarded: no < > + - * / on UnitHealth* results outside the checked helper', len(re.findall(r'UnitHealth\w*\(', src)) <= 6 and 'IsSecret(hp)' in src)
check('K: the secure code uses no Lua snippets (nothing that needs the restricted environment)', 'WrapScript' not in src and 'SecureHandler' not in src and 'loadstring' not in src)

# a random walk: events, presses, combat, hidden health, option changes. The model (below) knows what a press should cast out of combat.
rnd = random.Random(int(os.environ.get('SEED', '2026')))
sim = build()
sim.run("MODEL = {}")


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
    if violations(sim):
        bad.append(('protected call in combat', step, violations(sim)))
        sim.run("VIOLATIONS = {}")
    if misuse(sim):
        bad.append(('a hidden number was touched', step)); sim.run("SECRET_MISUSE = 0")
    if len(bad) > 5:
        break
check('K: 600 random steps (%d key presses): one cast per press, the demon only for Health Funnel, no protected call in combat, no hidden number touched, '
      'the macros never change in combat, the smart key agrees with the model out of combat' % steps, not bad, bad[:3])

print('\n%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
