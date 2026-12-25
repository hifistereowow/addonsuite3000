import sys
"""Mana Gems with the player's mana hidden, like in WoW Forever: which gem the button casts, what it shows, and that nothing ever touches the hidden value.

  A. the button at 2000 / 4000 mana (the game answers "can I cast it?" in plain booleans)
  B. the gem follows the mana: a sweep over every mana value, boundaries included
  C. the game gives no answer about the spell (nothing / hidden / blocked): the game's curve maths draws the state, the gem stays the best one
  D. no curve maths at all: the old "mana unreadable" text
  E. the curve call forms (argument order, plain answers, numbers that are not hidden)
  F. combat: the secure button is never touched, the colours follow, the gem is chosen again when combat ends
  G. a click looks at the mana once more (out of combat), "choose the gem by my mana" off, bags, level-up, throttle, tooltip, /mg debug

    python tools/tests_gems.py
"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wowsim import *
from gems_sim import build, view, violations, chat

passed = failed = 0


def check(name, cond, extra=''):
    global passed, failed
    if cond:
        passed += 1
    else:
        failed += 1
    print(('PASS ' if cond else 'FAIL ') + name + (' ' + str(extra) if extra and not cond else ''))
    return cond


COST = {'Ruby': 900, 'Citrine': 700, 'Jade': 500, 'Agate': 300}
ORDER = ['Ruby', 'Citrine', 'Jade', 'Agate']          # best first (Emerald is not known in this world)
TOTAL = sum(COST.values())


def gem_of(spell):
    return (spell or '').replace('Conjure Mana ', '')


def expect(m, missing=ORDER):
    """what the button should cast at mana m: the best missing gem that m pays for, else the cheapest"""
    for g in missing:
        if COST[g] <= m:
            return g
    return min(missing, key=lambda g: COST[g])


def mint(sim):
    return tolua(sim.run("return MageSuite.Theme.mint"))


def pink(sim):
    return tolua(sim.run("return MageSuite.Theme.pink"))


def cyan(sim):
    return tolua(sim.run("return MageSuite.Theme.cyan"))


def same(c, ref):
    return c is not None and all(abs(c[i] - ref[i]) < 0.01 for i in range(3))


def num(text):
    """the first whole number in a text (colour codes removed)"""
    import re
    t = re.sub(r'\|c[0-9a-fA-F]{8}|\|r', '', text or '')
    m = re.search(r'(\d+)', t)
    return int(m.group(1)) if m else None


def plain(text):
    import re
    return re.sub(r'\|c[0-9a-fA-F]{8}|\|r', '', text or '')


# ====================================================================================================== A. at 2000 / 4000 mana
sim = build()
v = view(sim)
check('A: the button shows and casts the best missing gem the mana pays for', v['shown'] and v['type'] == 'spell' and v['spell'] == 'Conjure Mana Ruby', (v['shown'], v['spell']))
check('A: Emerald (not known) is not offered', 'Emerald' not in json.dumps(v))
check('A: the icon is the gem it casts', v['icon'] == 'Interface\\Icons\\gem10054', v['icon'])
check('A: count and first line say how many are missing', v['count'] == '4' and v['line1'] == '4 gems missing', (v['count'], v['line1']))
check('A: second line: ready, with the gem and its cost', 'Ready' in plain(v['line2']) and 'Ruby (900 mana)' in plain(v['line2']), v['line2'])
check('A: green border, icon in colour, no missing-mana number, no dark layer', same(v['border'], mint(sim)) and v['desat'] is False and v['need'] == '' and v['shade'] == 0, v)
check('A: the mana bar holds the hidden value (read back in the simulation)', v['barValue'] == 2000 and v['barMax'] == 4000 and v['barShown'], (v['barValue'], v['barMax']))
check('A: the bar text is the percentage the game scaled (50%)', v['barText'] == '50%', v['barText'])
xs = [t['x'] for t in v['ticks']]
check('A: one mark per missing gem on the bar, where its cost lies', xs == [int(COST[g] / 4000 * 46) for g in ORDER], xs)
check('A: the mark of the gem that is cast is green, the others white', same(v['ticks'][0]['col'], mint(sim)) and v['ticks'][1]['col'][:3] == [1, 1, 1], v['ticks'])
check('A: "All 4" line: the total and what is missing, from the game\'s curve (2400 - 2000)', 'All 4: 2400 mana' in plain(v['line3']) and 'need 400 more' in plain(v['line3']), v['line3'])
check('A: ... the red text is shown, the green "ok" text is faded out', v['line3Alpha'] == 1 and v['line3okAlpha'] == 0, (v['line3Alpha'], v['line3okAlpha']))
check('A: the text backdrop is wide enough for the longest of them (measured with plain digits)', v['bgw'] >= v['line3w'] + 10 and v['line3w'] > 100, (v['bgw'], v['line3w']))
check('A: no protected call on the secure button, no widget method missing', violations(sim) == [] and not {k: x for k, x in sim.missing().items() if k not in ('SetStatusBarTexture', 'SetStatusBarColor')}, (violations(sim), sim.missing()))
check('A: the hidden mana really is hidden here (a comparison errors)', sim.run("local ok = pcall(function() return UnitPower('player', 0) >= 5 end); return ok") is False)
check('A: nothing is stored about the character in the saved variables', sim.run("local s = ''; for k in pairs(MageGemsDB) do s = s .. tostring(k) end; return s") == '')

# ====================================================================================================== B. the gem follows the mana
bad = []
for m in list(range(0, 4001, 50)) + [299, 300, 301, 499, 500, 501, 699, 700, 701, 899, 900, 901, 2399, 2400, 2401]:
    sim.run("SETMANA(%d)" % m)
    v = view(sim)
    g = gem_of(v['spell'])
    if g != expect(m):
        bad.append((m, g, expect(m)))
check('B: at every mana from 0 to 4000 the button casts the best missing gem the mana pays for (else the cheapest)', not bad, bad[:6])
check('B: ... and the secure button was only touched out of combat', violations(sim) == [])

rows = []
for m in (0, 150, 299, 300, 450, 499, 500, 650, 699, 700, 850, 899, 900, 1500, 2399, 2400, 3000, 4000):
    sim.run("SETMANA(%d)" % m)
    v = view(sim)
    g = gem_of(v['spell'])
    pay = COST[g] <= m
    l2, l3 = plain(v['line2']), plain(v['line3'])
    ok = True
    why = []
    if pay:
        if 'Ready' not in l2: ok = False; why.append('line2 ' + l2)
        if not same(v['border'], mint(sim)) or v['desat'] or v['need'] != '': ok = False; why.append('look')
        better = [x for x in ORDER if COST[x] > COST[g]]
        if better:                                                # the next better gem is named, with what is missing for it
            up = [x for x in ORDER if COST[x] > COST[g]][-1]
            if not (l3.startswith(up + ': need') and num(l3.split(':')[1]) == COST[up] - m): ok = False; why.append('line3 ' + l3)
        else:                                                     # best gem: the total for all of them
            if m < TOTAL:
                if not ('need %d more' % (TOTAL - m) in l3 and v['line3Alpha'] == 1 and v['line3okAlpha'] == 0): ok = False; why.append('all ' + l3)
            else:
                if not (v['line3Alpha'] == 0 and v['line3okAlpha'] == 1 and 'ok' in plain(v['line3ok'])): ok = False; why.append('all-ok')
    else:
        if 'Not enough mana' not in l2: ok = False; why.append('line2 ' + l2)
        if not same(v['border'], pink(sim)) or not v['desat'] or v['need'] != str(COST[g] - m): ok = False; why.append('look %s %s' % (v['need'], COST[g] - m))
    if not ok:
        rows.append((m, g, why))
check('B: the lines, colours and the missing-mana number are right at 18 mana values (pay / short / next gem up / all)', not rows, rows[:4])

# the three outcomes at some mana values, written out
sim.run("SETMANA(750)"); v = view(sim)
check('B: 750 mana: Ruby (900) is too dear, Citrine (700) is cast, the line says what Ruby still needs', gem_of(v['spell']) == 'Citrine' and 'Ruby: need 150 more' in plain(v['line3']), (v['spell'], v['line3']))
sim.run("SETMANA(560)"); v = view(sim)
check('B: 560 mana: Jade is cast and the next gem up (Citrine, 700) is named, not Ruby', gem_of(v['spell']) == 'Jade' and 'Citrine: need 140 more' in plain(v['line3']), (v['spell'], v['line3']))
sim.run("SETMANA(120)"); v = view(sim)
check('B: 120 mana: no gem is paid for: the cheapest (Agate) waits, 180 are missing for it, icon grey, red border', gem_of(v['spell']) == 'Agate' and v['need'] == '180' and v['desat'] and same(v['border'], pink(sim)), v)
sim.run("SETMANA(300)"); v = view(sim)
check('B: exactly 300 mana pays for Agate (the cost itself counts)', gem_of(v['spell']) == 'Agate' and 'Ready' in plain(v['line2']) and v['need'] == '', (v['spell'], v['line2'], v['need']))
sim.run("SETMANA(299)"); v = view(sim)
check('B: 299 mana does not (one short)', 'Not enough mana' in plain(v['line2']) and v['need'] == '1', (v['line2'], v['need']))
sim.run("SETMANA(0)"); v = view(sim)
check('B: empty mana: Agate waits, 300 missing, the bar is empty', v['need'] == '300' and v['barValue'] == 0 and v['barText'] == '0%', (v['need'], v['barValue'], v['barText']))
sim.run("SETMANA(4000)"); v = view(sim)
check('B: full mana: Ruby, the bar at 100%, "All 4 ... ok" shown', gem_of(v['spell']) == 'Ruby' and v['barText'] == '100%' and v['line3okAlpha'] == 1 and v['line3Alpha'] == 0, v)
ticks = sim.run("return CURVES_MADE")
sim.run("for m = 0, 4000, 10 do SETMANA(m) end")
check('B: the game\'s curves are made once and kept (no new curve at every mana change)', sim.run("return CURVES_MADE") - ticks <= 3, sim.run("return CURVES_MADE") - ticks)
check('B: the sweep never touched the secure button in combat, never errored', violations(sim) == [])

# ====================================================================================================== C. the game gives no answer about the spell
for mode in ('none', 'secret', 'blocked'):
    sim = build()
    sim.run("USABLE = '%s'; SETMANA(2000)" % mode)
    sim.run("FIRE('BAG_UPDATE_DELAYED'); TICK()")
    v = view(sim)
    check('C [%s]: no answer: the button casts the best missing gem (like before)' % mode, gem_of(v['spell']) == 'Ruby', v['spell'])
    bad = []
    for m in (0, 400, 899, 900, 901, 2000, 4000):
        sim.run("SETMANA(%d)" % m)
        v = view(sim)
        short = m < 900
        want_need = str(900 - m) if short else ''
        # the game's curve decides what is visible: the missing mana and the dark layer fade in below the cost
        if gem_of(v['spell']) != 'Ruby' or v['shade'] != (0.55 if short else 0) or v['needAlpha'] != (1 if short else 0) or (short and v['need'] != want_need):
            bad.append((m, v['spell'], v['shade'], v['needAlpha'], v['need']))
        if not same(v['border'], cyan(sim)) or v['desat']:
            bad.append((m, 'border'))
    check('C [%s]: the missing mana, the dark layer on the icon and the number fade in and out by the game\'s curve' % mode, not bad, bad[:4])
    v = view(sim)
    check('C [%s]: the lines state the cost, not "unreadable", and the "All" line still works' % mode,
          'unreadable' not in v['line2'] and '900 mana' in plain(v['line2']) and 'All 4: 2400 mana' in plain(v['line3']), (v['line2'], v['line3']))
    check('C [%s]: nothing touched the button in combat' % mode, violations(sim) == [])

# ====================================================================================================== D. no curve maths at all
sim = build(world_extra="USABLE = 'none'; UnitPowerPercent = nil; C_CurveUtil = nil; CurveConstants = nil")
v = view(sim)
check('D: no answer and no curves: the old text (cost, mana unreadable) and the cost in the icon', 'cost 900 (current mana unreadable)' in plain(v['line2']) and v['need'] == '900', (v['line2'], v['need']))
check('D: the best missing gem is cast, the bar still shows the hidden value', gem_of(v['spell']) == 'Ruby' and v['barValue'] == 2000 and v['barText'] == '', (v['spell'], v['barValue'], v['barText']))
sim = build(world_extra="UnitPowerPercent = nil; C_CurveUtil = nil; CurveConstants = nil")
bad = []
for m in (0, 250, 650, 2000, 4000):
    sim.run("SETMANA(%d)" % m)
    v = view(sim)
    if gem_of(v['spell']) != expect(m): bad.append((m, v['spell']))
check('D: the game\'s own answer alone is enough to choose the gem (no curves)', not bad, bad)
sim.run("SETMANA(120)"); v = view(sim)
check('D: ... and the missing-mana spot shows the gem\'s cost instead of the missing mana', v['need'] == '300' and 'Not enough mana' in plain(v['line2']), (v['need'], v['line2']))
sim.run("SETMANA(1000)"); v = view(sim)
check('D: ... Ruby is cast at 1000 mana and the "All" line is the plain total', gem_of(v['spell']) == 'Ruby' and plain(v['line3']) == 'All 4: 2400 mana', (v['spell'], v['line3']))
sim.run("SETMANA(750)"); v = view(sim)
check('D: ... at 750: Citrine, and the next gem up is named with its cost (no missing amount without the curves)', gem_of(v['spell']) == 'Citrine' and plain(v['line3']) == 'Ruby: cost 900', (v['spell'], v['line3']))

# ====================================================================================================== E. the curve call forms
sim = build(world_extra="FORM1 = false; FORM2 = true")
sim.run("SETMANA(750)"); v = view(sim)
check('E: only the second argument order works: it is found and remembered', v['barText'] == '19%' and 'Ruby: need 150 more' in plain(v['line3']), (v['barText'], v['line3']))
check('E: ... (the debug line names the order)', 'argument order 2' in (sim.run("CHAT = {}; SlashCmdList.MAGEGEMS('debug'); return table.concat(CHAT, '\\n')")))
sim = build(world_extra="FORM1 = false; FORM2 = false")
sim.run("SETMANA(750)"); v = view(sim)
check('E: neither order works: no error, no mana text, the game\'s own answer still chooses the gem', gem_of(v['spell']) == 'Citrine' and v['barText'] == '' and v['barValue'] == 750, (v['spell'], v['barText']))
sim = build(world_extra="PERCENT_PLAIN = true")
sim.run("SETMANA(750)"); v = view(sim)
check('E: the game answers a curve with a plain number: the same texts and fades', v['barText'] == '19%' and 'Ruby: need 150 more' in plain(v['line3']), (v['barText'], v['line3']))
sim = build(world_extra="NO_FORMATTED = true")
sim.run("SETMANA(750)"); v = view(sim)
check('E: SetFormattedText refuses a hidden number: the text is made with string.format and set instead (same texts)', v['barText'] == '19%' and 'Ruby: need 150 more' in plain(v['line3']), (v['barText'], v['line3']))
sim.run("SETMANA(100)"); v = view(sim)
check('E: ... also the number in the icon', v['need'] == '200', v['need'])
sim = build(world_extra="SECRET_MANA = false; PERCENT_PLAIN = true")
bad = []
for m in (0, 299, 300, 699, 700, 899, 900, 2399, 2400, 4000):
    sim.run("SETMANA(%d)" % m)
    if gem_of(view(sim)['spell']) != expect(m): bad.append(m)
check('E: older clients (the mana is a plain number): same choices', not bad, bad)

# ====================================================================================================== F. combat
sim = build()
sim.run("SETMANA(2000)")
before = view(sim)
sim.run("COMBAT(true)")
sim.run("SETMANA(100)")
v = view(sim)
check('F: in combat the button keeps its spell (the secure button can not change)', v['spell'] == 'Conjure Mana Ruby' and v['shown'], v['spell'])
check('F: ... but what it shows follows the mana: Ruby is not paid for, 800 missing, grey, red', 'Not enough mana' in plain(v['line2']) and v['need'] == '800' and v['desat'] and same(v['border'], pink(sim)), (v['line2'], v['need']))
sim.run("SETMANA(950)")
v = view(sim)
check('F: ... and when the mana is back it is green again', 'Ready' in plain(v['line2']) and not v['desat'], v['line2'])
sim.run("SETMANA(100); CLICK(MageGemsButton)")
check('F: a click in combat does not touch the button', gem_of(view(sim)['spell']) == 'Ruby')
sim.run("COMBAT(false); TICK()")
v = view(sim)
check('F: combat ends: the gem is chosen again (100 mana: the cheapest, Agate)', gem_of(v['spell']) == 'Agate' and v['need'] == '200', (v['spell'], v['need']))
check('F: not one protected call on the secure button during combat', violations(sim) == [], violations(sim))
sim.run("SETMANA(2000); COMBAT(true); SETMANA(5)")
sim.run("MageSuite.registry.MageGems.switch.set(false)")
check('F: OFF in combat: nothing touched, the button stays until combat ends', violations(sim) == [] and view(sim)['shown'])
sim.run("COMBAT(false); TICK()")
check('F: ... then it hides', view(sim)['shown'] is False and violations(sim) == [])
# the game answers nothing in combat (the spell is blocked there): the colours go to the curves
sim = build()
sim.run("SETMANA(2000); COMBAT(true); USABLE = 'secret'; SETMANA(400)")
v = view(sim)
check('F: in combat the answer turns hidden: the curves take over (dark layer, 500 missing)', v['shade'] == 0.55 and v['need'] == '500' and v['needAlpha'] == 1 and gem_of(v['spell']) == 'Ruby', v)
sim.run("USABLE = 'plain'; COMBAT(false); TICK()")
check('F: ... after combat the answer is plain again and the gem follows the mana', gem_of(view(sim)['spell']) == 'Agate', view(sim)['spell'])

# ====================================================================================================== G. the rest
sim = build()
sim.run("SETMANA(2000)")
sim.run("MANA_NOW = 750")                                     # the mana moved and no event has been handled yet
check('G: (before the click) the button still holds the old gem', gem_of(view(sim)['spell']) == 'Ruby')
sim.run("CLICK(MageGemsButton)")
check('G: a click looks at the mana once more: Citrine is cast now', gem_of(view(sim)['spell']) == 'Citrine')
sim.run("COMBAT(true); MANA_NOW = 5; CLICK(MageGemsButton)")
check('G: ... in combat it can not, and does not try', gem_of(view(sim)['spell']) == 'Citrine' and violations(sim) == [])
sim.run("COMBAT(false); TICK()")

sim = build()
sim.run("SETMANA(750)")
sim.run("SlashCmdList.MAGEGEMS('pick off')")
check('G: "choose the gem by my mana" OFF: the best missing gem again, whatever the mana', gem_of(view(sim)['spell']) == 'Ruby' and sim.run("return MageGemsDB.pick") is False, view(sim)['spell'])
v = view(sim)
check('G: ... the look still follows the mana (Ruby is not paid for)', 'Not enough mana' in plain(v['line2']) and v['need'] == '150', (v['line2'], v['need']))
sim.run("SETMANA(300)"); check('G: ... and it stays Ruby at 300 mana', gem_of(view(sim)['spell']) == 'Ruby')
sim.run("SlashCmdList.MAGEGEMS('pick on')")
check('G: ... ON: the gem follows the mana again', gem_of(view(sim)['spell']) == 'Agate' and sim.run("return MageGemsDB.pick") is True, view(sim)['spell'])
opts = tolua(sim.run("local o = {}; for _, x in ipairs(MageSuite.registry.MageGems.options) do o[#o + 1] = (x.type or '') .. ':' .. (x.label or '') end; return o"))
check('G: the page has the toggle for it', 'toggle:Choose the gem by my mana' in opts, opts)
sim.run("MageSuite.registry.MageGems.options[2].set(false)")
check('G: ... and the toggle works like the command', sim.run("return MageGemsDB.pick") is False)
sim.run("MageSuite.registry.MageGems.options[2].set(true)")

sim = build()
sim.run("SETMANA(4000)")
sim.run("ITEMS[8008] = 1; FIRE('BAG_UPDATE_DELAYED'); TICK()")
v = view(sim)
check('G: Ruby conjured (in the bags now): three gems missing, Citrine is next, the marks are three', gem_of(v['spell']) == 'Citrine' and v['count'] == '3' and len(v['ticks']) == 3, (v['spell'], v['count'], len(v['ticks'])))
sim.run("SETMANA(400)")
check('G: ... and at 400 mana Agate', gem_of(view(sim)['spell']) == 'Agate')
sim.run("ITEMS[8007] = 1; ITEMS[5513] = 1; ITEMS[5514] = 1; FIRE('BAG_UPDATE_DELAYED'); TICK()")
check('G: every gem in the bags: hidden', view(sim)['shown'] is False)
sim.run("ITEMS[5514] = nil; FIRE('BAG_UPDATE_DELAYED'); TICK()")
v = view(sim)
check('G: one gone: back, with the one that is missing', v['shown'] and gem_of(v['spell']) == 'Agate' and v['count'] == '1' and v['line1'] == '1 gem missing', (v['shown'], v['spell'], v['line1']))
check('G: one gem missing: no "All" line', plain(v['line3']) == '' or v['line3Alpha'] == 0 or 'All' not in plain(v['line3']), v['line3'])

sim = build()
sim.run("SETMANA(2000)")
sim.run("MANA_MAX = 5000; FIRE('UNIT_MAXPOWER', 'player', 'MANA'); TICK()")
v = view(sim)
xs = [t['x'] for t in v['ticks']]
check('G: more mana at a level-up: the marks move, the numbers follow the new maximum', xs == [int(COST[g] / 5000 * 46) for g in ORDER] and v['barMax'] == 5000 and 'need 400 more' in plain(v['line3']), (xs, v['barMax'], v['line3']))
sim.run("MANA_NOW = 1000; FIRE('UNIT_POWER_UPDATE', 'player', 'MANA'); TICK()")
check('G: ... also at the new maximum (1000 / 5000: Ruby)', gem_of(view(sim)['spell']) == 'Ruby' and view(sim)['barText'] == '20%', (view(sim)['spell'], view(sim)['barText']))

sim = build()
sim.run("TICK()")
sim.run("for i = 1, 12 do FIRE('UNIT_POWER_UPDATE', 'player', 'MANA') end")
check('G: twelve power events in one moment: at most one look is waiting', sim.run("return #TIMERS") <= 1, sim.run("return #TIMERS"))
sim.run("FIRE('UNIT_POWER_UPDATE', 'player', 'ENERGY'); TICK()")
sim.run("MageSuite.registry.MageGems.switch.set(false); TICK()")
n0 = sim.run("return ASKS")
sim.run("for i = 1, 5 do FIRE('UNIT_POWER_UPDATE', 'player', 'MANA'); FIRE('SPELL_UPDATE_USABLE') end; TICK()")
check('G: switched OFF: mana events do nothing (the game is not asked)', sim.run("return ASKS") == n0)

sim = build()
sim.run("SETMANA(750)")
sim.run("TIPLINES = {}; GameTooltip.SetOwner = function() TIPLINES = {} end; GameTooltip.SetText = function(_, t) TIPLINES[#TIPLINES + 1] = t end; GameTooltip.AddLine = function(_, t) TIPLINES[#TIPLINES + 1] = t end")
sim.run("MageGemsButton:Fire('OnEnter')")
tip = [plain(x) for x in tolua(sim.run("return TIPLINES"))]
check('G: the tooltip lists every missing gem with its cost and whether the mana pays for it, and marks the cast one',
      any(l.startswith('Mana Ruby') and 'not enough mana' in l for l in tip) and any(l.startswith('Mana Citrine') and 'enough mana' in l and l.endswith('<') for l in tip)
      and any('conjure Mana Citrine' in l for l in tip), tip)

sim = build()
sim.run("SETMANA(750); CHAT = {}; SlashCmdList.MAGEGEMS('debug')")
lines = [plain(x) for x in chat(sim)]
check('G: /mg debug: the game\'s answer and the cost of every gem, the mana is called hidden', any('mana is hidden=true' in l for l in lines) and any('Mana Ruby' in l and 'mana cost=900' in l and 'enough mana=no' in l for l in lines)
      and any('Mana Citrine' in l and 'enough mana=yes' in l for l in lines), lines)
sim.run("CHAT = {}; SlashCmdList.MAGEGEMS('')")
lines = [plain(x) for x in chat(sim)]
check('G: /mg: says what the button conjures and why', any('the button conjures: Mana Citrine' in l for l in lines) and any('missing: Mana Ruby, Mana Citrine, Mana Jade, Mana Agate' in l for l in lines), lines)
sim.run("CHAT = {}; USABLE = 'none'; SlashCmdList.MAGEGEMS('debug')")
check('G: /mg debug: "no answer" when the game says nothing', any('enough mana=no answer' in plain(x) for x in chat(sim)))

# a hidden item count (the game could hide it): no error, the gem counts as carried
sim = build()
sim.run("C_Item.GetItemCount = function(id) return SECRET(0) end; FIRE('BAG_UPDATE_DELAYED'); TICK()")
check('G: a hidden item count does not raise an error and does not nag (the button hides)', view(sim)['shown'] is False)

# the other window styles load it too
for st in ('plain', 'firstclass'):
    sim = build(style=st)
    sim.run("SETMANA(750)")
    v = view(sim)
    check('G [%s]: the button works in this window style as well' % st, v['shown'] and gem_of(v['spell']) == 'Citrine' and 'Ruby: need 150 more' in plain(v['line3']), (v['shown'], v['spell'], v['line3']))

# ====================================================================================================== H. random play
# a long random mix of mana moves, fights, bag changes, switches and changes of the game's answers: the same rules hold after every step
import random
ITEM = {'Ruby': 8008, 'Citrine': 8007, 'Jade': 5513, 'Agate': 5514}
rng = random.Random(3000)
sim = build()
bad = []
spell_in_fight = None
state = {'combat': False, 'on': True, 'pick': True, 'usable': 'plain', 'items': set()}
for step in range(600):
    r = rng.random()
    what = None
    if r < 0.45:
        m = rng.choice([rng.randint(0, 4000), rng.choice([0, 299, 300, 499, 500, 699, 700, 899, 900, 4000])])
        sim.run("SETMANA(%d)" % m); what = 'mana %d' % m
    elif r < 0.58:
        state['combat'] = not state['combat']
        sim.run("COMBAT(%s); TICK()" % ('true' if state['combat'] else 'false')); what = 'combat %s' % state['combat']
        if state['combat']:
            spell_in_fight = view(sim)['spell'] if view(sim)['shown'] else None
    elif r < 0.72:
        g = rng.choice(list(ITEM))
        if g in state['items']: state['items'].discard(g); sim.run("ITEMS[%d] = nil" % ITEM[g])
        else: state['items'].add(g); sim.run("ITEMS[%d] = 1" % ITEM[g])
        sim.run("FIRE('BAG_UPDATE_DELAYED'); TICK()"); what = 'bags %s' % sorted(state['items'])
    elif r < 0.80:
        state['usable'] = rng.choice(['plain', 'plain', 'secret', 'none', 'blocked'])
        sim.run("USABLE = '%s'; FIRE('SPELL_UPDATE_USABLE'); TICK()" % state['usable']); what = 'usable %s' % state['usable']
    elif r < 0.86:
        state['on'] = not state['on']
        sim.run("MageSuite.registry.MageGems.switch.set(%s); TICK()" % ('true' if state['on'] else 'false')); what = 'switch %s' % state['on']
    elif r < 0.91:
        state['pick'] = not state['pick']
        sim.run("SlashCmdList.MAGEGEMS('pick %s'); TICK()" % ('on' if state['pick'] else 'off')); what = 'pick %s' % state['pick']
    elif r < 0.97:
        sim.run("CLICK(MageGemsButton)"); what = 'click'
    else:
        mx = rng.choice([3000, 4000, 5000])
        sim.run("MANA_MAX = %d; FIRE('UNIT_MAXPOWER', 'player', 'MANA'); TICK()" % mx); what = 'max %d' % mx
    v = view(sim)
    if violations(sim):
        bad.append((step, what, 'violation', violations(sim))); break
    missing = [g for g in ORDER if g not in state['items']]
    if state['combat']:
        if v['shown'] and spell_in_fight is not None and v['spell'] != spell_in_fight and what in ('mana', 'click') :
            bad.append((step, what, 'spell changed in combat', spell_in_fight, v['spell'])); break
        continue
    if not state['on'] or not missing:
        if v['shown']: bad.append((step, what, 'should be hidden')); break
        continue
    if not v['shown']:
        bad.append((step, what, 'should be shown')); break
    mana = int(sim.run("return MANA_NOW"))
    if state['usable'] == 'plain' and state['pick']:
        want = expect(mana, missing)
    else:
        want = missing[0]
    if gem_of(v['spell']) != want:
        bad.append((step, what, 'gem', v['spell'], 'want', want, 'mana', mana, state)); break
    if v['count'] != str(len(missing)):
        bad.append((step, what, 'count', v['count'], len(missing))); break
check('H: 600 random steps (mana, fights, bags, answers of the game, switches, clicks): the gem is always the right one, the secure button is never touched in combat, nothing errors', not bad, bad[:1])

# the events it listens to
sim = build()
check('G: it listens to the mana, the "usable" events of the game and the end of combat', all(sim.run("return LISTENS('%s')" % e) is True for e in ('UNIT_POWER_UPDATE', 'UNIT_MAXPOWER', 'SPELL_UPDATE_USABLE', 'ACTIONBAR_UPDATE_USABLE', 'PLAYER_REGEN_ENABLED', 'BAG_UPDATE_DELAYED')))
sim.run("USABLE = 'none'; MANA_NOW = 100; FIRE('ACTIONBAR_UPDATE_USABLE'); TICK()")
check('G: the older "usable" event also makes it look again', view(sim)['shade'] == 0.55 and view(sim)['need'] == '800', (view(sim)['shade'], view(sim)['need']))

# the textbg width does not depend on a hidden text being measured
sim = build()
bad = []
for m in (0, 750, 2000, 4000):
    sim.run("SETMANA(%d)" % m)
    v = view(sim)
    if not (isinstance(v['bgw'], (int, float)) and v['bgw'] >= 60): bad.append((m, v['bgw']))
check('G: the text backdrop keeps a sane width at every mana (hidden texts are never measured)', not bad, bad)

print('\n%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
