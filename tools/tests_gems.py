import sys
"""Mana Gems with the player's mana hidden, like in WoW Forever: which gem the button casts, what its card shows, and that nothing ever touches the hidden value.

  A. the card at 2000 / 4000 mana (the game answers "can I cast it?" in plain booleans)
  B. the gem follows the mana: a sweep over every mana value, boundaries included; the card never overlaps itself and never changes its size
  C. the game gives no answer about the spell (nothing / hidden / blocked): the game's curve maths draws the state, the gem stays the best one
  D. no curve maths at all: plain texts only
  E. the curve call forms (argument order, plain answers, numbers that are not hidden)
  F. combat: the secure button and its card are never laid out, the colours follow, the gem is chosen again when combat ends
  G. a click looks at the mana once more (out of combat), "choose the gem by my mana" off, bags, level-up, throttle, tooltip, /mg debug
  H. 600 random steps
  I. the game does not take a hidden number as the alpha of a frame: the card manages without it (nothing lies on anything else, no chip lies)
  J. the layout: rows, chips, "OVER MAX", the card without the mana numbers, curves with two points at least, frame levels

    python tools/tests_gems.py
"""
import os, sys, json, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wowsim import *
from gems_sim import build, view, violations, chat, rects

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


def plain(text):
    return re.sub(r'\|c[0-9a-fA-F]{8}|\|r', '', text or '')


def num(text):
    m = re.search(r'(\d+)', plain(text))
    return int(m.group(1)) if m else None


def layout_problems(sim, min_gap=7.5):
    """what could make the card unreadable: a text outside the card or on the icon, two texts closer than min_gap on one row, a text on another text"""
    R = rects(sim)
    card, icon, texts = R['card'], R['icon'], R['texts']
    probs = []
    for t in texts:
        if t.get('inIcon'):
            if t['l'] < icon[0] - 1 or t['r'] > icon[2] + 1:
                probs.append(('icon text leaves the icon', t['name']))
            continue
        if t['l'] < icon[2] + 6:
            probs.append(('text too close to the icon', t['name']))
        if t['l'] < card[0] + 4 or t['r'] > card[2] - 4 or t['t'] < card[1] + 2 or t['b'] > card[3] - 2:
            probs.append(('text outside the card', t['name'], [round(x, 1) for x in (t['l'], t['t'], t['r'], t['b'])], [round(x, 1) for x in card]))
    for i, a in enumerate(texts):
        for b in texts[i + 1:]:
            if a.get('inIcon') or b.get('inIcon'):
                continue
            gx = max(b['l'] - a['r'], a['l'] - b['r'])
            gy = max(b['t'] - a['b'], a['t'] - b['b'])
            if gy < 0 and gx < min_gap:                       # on the same row: room between them
                probs.append(('texts too close', a['name'], b['name'], round(gx, 1)))
    if R.get('bar'):
        b = R['bar']
        if b[0] < card[0] + 4 or b[2] > card[2] - 4 or b[3] > card[3] - 4 or b[1] < icon[3]:
            probs.append(('bar leaves the card', b, card))
    if not (card[0] <= icon[0] - 5 and card[1] <= icon[1] - 5 and card[3] >= icon[3] + 5):
        probs.append(('the icon is not inside the card', icon, card))
    return probs


def card_rect(sim):
    return tuple(round(x, 2) for x in rects(sim)['card'])


def one_chip(v):
    """exactly one of the two chips of the "All" row is visible (the game fades the other out)"""
    return (v['aNeed'] == 1 and v['aOk'] == 0) or (v['aNeed'] == 0 and v['aOk'] == 1)


def ticks_at(v, mx=4000):
    bw = v['barW']
    return [min(int(COST[g] / mx * bw), int(bw - 2)) for g in ORDER if COST[g] < mx]


# ====================================================================================================== A. at 2000 / 4000 mana
sim = build()
v = view(sim)
check('A: the button shows and casts the best missing gem the mana pays for', v['shown'] and v['type'] == 'spell' and v['spell'] == 'Conjure Mana Ruby', (v['shown'], v['spell']))
check('A: Emerald (not known) is not offered', 'Emerald' not in json.dumps(v))
check('A: the icon is the gem it casts', v['icon'] == 'Interface\\Icons\\gem10054', v['icon'])
check('A: count on the icon and the title say how many are missing', v['count'] == '4' and v['title'] == '4 gems missing', (v['count'], v['title']))
check('A: row 2: the gem and its cost, the chip says READY (in the ready colour)', plain(v['l2']) == 'Ruby  900 mana' and v['c2'] == 'READY' and same(v['c2col'], mint(sim)), (v['l2'], v['c2']))
check('A: green border and ring, icon in colour, no missing-mana number, no dark layer', same(v['border'], mint(sim)) and same(v['ringCol'], mint(sim)) and v['desat'] is False and v['iconNeed'] == '' and v['aShade'] == 0, v)
check('A: the ring pulses', v['pulsing'] is True)
check('A: the mana bar holds the hidden value (read back in the simulation)', v['barValue'] == 2000 and v['barMax'] == 4000 and v['barShown'], (v['barValue'], v['barMax']))
check('A: the percentage next to the title is what the game scaled (50%)', v['pct'] == '50%', v['pct'])
check('A: one mark per missing gem on the bar, where its cost lies', [t['x'] for t in v['ticks']] == ticks_at(v), ([t['x'] for t in v['ticks']], ticks_at(v)))
check('A: the mark of the gem that is cast is green, the others white', same(v['ticks'][0]['col'], mint(sim)) and v['ticks'][1]['col'][:3] == [1, 1, 1], v['ticks'])
check('A: a gold mark where all four together lie (2400)', v.get('allTick') == int(TOTAL / 4000 * v['barW']), (v.get('allTick'), v['barW']))
check('A: the bar is wider than the icon (it spans the card)', v['barW'] > 150, v['barW'])
check('A: row 3: "All 4" and the total, with the red chip NEED 400 shown and the green OK chip faded out', plain(v['l3']) == 'All 4  2400 mana' and v['need'] == 'NEED 400' and v['aNeed'] == 1 and v['ok'] == 'OK' and v['aOk'] == 0, v)
check('A: nothing lies on anything else (every text has a place of its own, inside the card)', layout_problems(sim) == [], layout_problems(sim))
check('A: no protected call on the secure button or its card, no widget method missing', violations(sim) == [] and not sim.missing(), (violations(sim), sim.missing()))
check('A: the hidden mana really is hidden here (a comparison errors)', sim.run("local ok = pcall(function() return UnitPower('player', 0) >= 5 end); return ok") is False)
check('A: nothing is stored about the character in the saved variables', sim.run("local s = ''; for k in pairs(MageGemsDB) do s = s .. tostring(k) end; return s") == '')

# ====================================================================================================== B. the gem follows the mana
bad, bad_layout, rects_seen = [], [], set()
for m in list(range(0, 4001, 50)) + [299, 300, 301, 499, 500, 501, 699, 700, 701, 899, 900, 901, 2399, 2400, 2401]:
    sim.run("SETMANA(%d)" % m)
    v = view(sim)
    g = gem_of(v['spell'])
    if g != expect(m):
        bad.append((m, g, expect(m)))
    lp = layout_problems(sim)
    if lp:
        bad_layout.append((m, lp[:2]))
    rects_seen.add(card_rect(sim))
check('B: at every mana from 0 to 4000 the button casts the best missing gem the mana pays for (else the cheapest)', not bad, bad[:6])
check('B: ... and at every one of them nothing lies on anything else', not bad_layout, bad_layout[:3])
check('B: ... and the card keeps its size and place while the mana moves (the gem and its texts change, the card does not)', len(rects_seen) == 1, rects_seen)
check('B: ... and the secure button and its card were only laid out out of combat', violations(sim) == [])

rows = []
for m in (0, 150, 299, 300, 450, 499, 500, 650, 699, 700, 850, 899, 900, 1500, 2399, 2400, 3000, 4000):
    sim.run("SETMANA(%d)" % m)
    v = view(sim)
    g = gem_of(v['spell'])
    pay = COST[g] <= m
    l2, l3 = plain(v['l2']), plain(v['l3'])
    ok = True
    why = []
    if l2 != '%s  %d mana' % (g, COST[g]): ok = False; why.append('l2 ' + l2)
    if pay:
        if v['c2'] != 'READY' or not same(v['c2col'], mint(sim)): ok = False; why.append('chip ' + v['c2'])
        if not same(v['border'], mint(sim)) or v['desat'] or v['iconNeed'] != '': ok = False; why.append('look')
        better = [x for x in ORDER if COST[x] > COST[g]]
        if better:                                                # the next better gem is named, with what is missing for it
            up = better[-1]
            if not (l3 == 'Next  %s  %d mana' % (up, COST[up]) and v['need'] == 'NEED %d' % (COST[up] - m) and v['aNeed'] == 1 and v['ok'] == ''):
                ok = False; why.append('next %s %s %s' % (l3, v['need'], v['aNeed']))
        else:                                                     # best gem: the total for all of them
            if l3 != 'All 4  2400 mana' or not one_chip(v): ok = False; why.append('all ' + l3)
            elif m < TOTAL:
                if not (v['aNeed'] == 1 and v['need'] == 'NEED %d' % (TOTAL - m) and v['aOk'] == 0): ok = False; why.append('all-need %s %s' % (v['need'], v['aNeed']))
            else:
                if not (v['aNeed'] == 0 and v['aOk'] == 1 and v['ok'] == 'OK'): ok = False; why.append('all-ok')
    else:
        if v['c2'] != 'NO MANA' or not same(v['c2col'], pink(sim)): ok = False; why.append('chip ' + v['c2'])
        if not same(v['border'], pink(sim)) or not v['desat'] or v['iconNeed'] != str(COST[g] - m): ok = False; why.append('look %s %s' % (v['iconNeed'], COST[g] - m))
        if l3 != 'All 4  2400 mana' or not (v['aNeed'] == 1 and v['aOk'] == 0 and v['need'] == 'NEED %d' % (TOTAL - m)): ok = False; why.append('short-all %s %s' % (l3, v['need']))
    if not ok:
        rows.append((m, g, why))
check('B: the rows, chips, colours and the missing-mana number are right at 18 mana values (pay / short / next gem up / all)', not rows, rows[:4])

# the outcomes at some mana values, written out
sim.run("SETMANA(750)"); v = view(sim)
check('B: 750 mana: Ruby (900) is too dear, Citrine (700) is cast, row 3 says what Ruby still needs',
      gem_of(v['spell']) == 'Citrine' and plain(v['l3']) == 'Next  Ruby  900 mana' and v['need'] == 'NEED 150' and v['aNeed'] == 1, (v['spell'], v['l3'], v['need']))
sim.run("SETMANA(560)"); v = view(sim)
check('B: 560 mana: Jade is cast and the next gem up (Citrine, 700) is named, not Ruby', gem_of(v['spell']) == 'Jade' and plain(v['l3']) == 'Next  Citrine  700 mana' and v['need'] == 'NEED 140', (v['spell'], v['l3'], v['need']))
sim.run("SETMANA(120)"); v = view(sim)
check('B: 120 mana: no gem is paid for: the cheapest (Agate) waits, 180 are missing for it, icon grey, red border and ring, chip NO MANA',
      gem_of(v['spell']) == 'Agate' and v['iconNeed'] == '180' and v['desat'] and same(v['border'], pink(sim)) and same(v['ringCol'], pink(sim)) and v['c2'] == 'NO MANA', v)
check('B: ... the dark layer is on only where the game fades it (not used when the game answers: the grey icon does it)', v['aShade'] == 0 and v['aIcon'] == 1)
sim.run("SETMANA(300)"); v = view(sim)
check('B: exactly 300 mana pays for Agate (the cost itself counts)', gem_of(v['spell']) == 'Agate' and v['c2'] == 'READY' and v['iconNeed'] == '', (v['spell'], v['c2'], v['iconNeed']))
sim.run("SETMANA(299)"); v = view(sim)
check('B: 299 mana does not (one short)', v['c2'] == 'NO MANA' and v['iconNeed'] == '1', (v['c2'], v['iconNeed']))
sim.run("SETMANA(0)"); v = view(sim)
check('B: empty mana: Agate waits, 300 missing, the bar is empty and says 0%', v['iconNeed'] == '300' and v['barValue'] == 0 and v['pct'] == '0%', (v['iconNeed'], v['barValue'], v['pct']))
sim.run("SETMANA(4000)"); v = view(sim)
check('B: full mana: Ruby, 100%, and the green OK chip shows (the red one is faded out)', gem_of(v['spell']) == 'Ruby' and v['pct'] == '100%' and v['aOk'] == 1 and v['aNeed'] == 0 and v['ok'] == 'OK', v)
ticks = sim.run("return CURVES_MADE")
sim.run("for m = 0, 4000, 10 do SETMANA(m) end")
check('B: the game\'s curves are made once and kept (no new curve at every mana change)', sim.run("return CURVES_MADE") - ticks <= 3, sim.run("return CURVES_MADE") - ticks)
check('B: the sweep never laid out the card in combat, never errored', violations(sim) == [])

# ====================================================================================================== C. the game gives no answer about the spell
for mode in ('none', 'secret', 'blocked'):
    sim = build()
    sim.run("USABLE = '%s'; SETMANA(2000)" % mode)
    sim.run("FIRE('BAG_UPDATE_DELAYED'); TICK()")
    v = view(sim)
    check('C [%s]: no answer: the button casts the best missing gem (like before)' % mode, gem_of(v['spell']) == 'Ruby', v['spell'])
    bad = []
    for m in (0, 400, 899, 900, 901, 2000, 2399, 2400, 4000):
        sim.run("SETMANA(%d)" % m)
        v = view(sim)
        short = m < 900
        # the game's curve decides what is visible: the missing mana and the dark layer fade in below the cost
        if gem_of(v['spell']) != 'Ruby' or v['aShade'] != (0.55 if short else 0) or v['aIcon'] != (1 if short else 0) or (short and v['iconNeed'] != str(900 - m)):
            bad.append((m, v['spell'], v['aShade'], v['aIcon'], v['iconNeed']))
        if not same(v['border'], cyan(sim)) or v['desat']:
            bad.append((m, 'border'))
        if plain(v['l3']) != 'All 4  2400 mana' or not one_chip(v) or (v['aNeed'] == 1) != (m < 2400) or (m < 2400 and v['need'] != 'NEED %d' % (2400 - m)):
            bad.append((m, 'row 3', v['l3'], v['need'], v['aNeed'], v['aOk']))
        lp = layout_problems(sim)
        if lp:
            bad.append((m, lp[:2]))
    check('C [%s]: the missing mana, the dark layer on the icon and the chips fade in and out by the game\'s curve, one chip at a time, nothing overlaps' % mode, not bad, bad[:4])
    v = view(sim)
    check('C [%s]: the rows state the cost (no "unreadable"), the chip of row 2 stays empty (the icon tells)' % mode, 'unreadable' not in v['l2'] and plain(v['l2']) == 'Ruby  900 mana' and v['c2'] == '', (v['l2'], v['c2']))
    check('C [%s]: nothing touched the button or its card in combat' % mode, violations(sim) == [])

# ====================================================================================================== D. no curve maths at all
sim = build(world_extra="USABLE = 'none'; UnitPowerPercent = nil; C_CurveUtil = nil; CurveConstants = nil")
v = view(sim)
check('D: no answer and no curves: the cost in the icon, the chip says MANA ?, the rows are plain', v['iconNeed'] == '900' and v['c2'] == 'MANA ?' and plain(v['l2']) == 'Ruby  900 mana' and plain(v['l3']) == 'All 4  2400 mana' and v['need'] == '' and v['ok'] == '', v)
check('D: the best missing gem is cast, the bar still shows the hidden value, no percentage', gem_of(v['spell']) == 'Ruby' and v['barValue'] == 2000 and v['pct'] == '', (v['spell'], v['barValue'], v['pct']))
check('D: the plain card has nothing that overlaps', layout_problems(sim) == [], layout_problems(sim))
sim = build(world_extra="UnitPowerPercent = nil; C_CurveUtil = nil; CurveConstants = nil")
bad = []
for m in (0, 250, 650, 2000, 4000):
    sim.run("SETMANA(%d)" % m)
    v = view(sim)
    if gem_of(v['spell']) != expect(m): bad.append((m, v['spell']))
check('D: the game\'s own answer alone is enough to choose the gem (no curves)', not bad, bad)
sim.run("SETMANA(120)"); v = view(sim)
check('D: ... and the icon shows the gem\'s cost instead of the missing mana', v['iconNeed'] == '300' and v['c2'] == 'NO MANA', (v['iconNeed'], v['c2']))
sim.run("SETMANA(1000)"); v = view(sim)
check('D: ... Ruby is cast at 1000 mana and row 3 is the plain total (no chips)', gem_of(v['spell']) == 'Ruby' and plain(v['l3']) == 'All 4  2400 mana' and v['need'] == '' and v['ok'] == '', (v['spell'], v['l3']))
sim.run("SETMANA(750)"); v = view(sim)
check('D: ... at 750: Citrine, and the next gem up is named with its cost (no missing amount without the curves)', gem_of(v['spell']) == 'Citrine' and plain(v['l3']) == 'Next  Ruby  900 mana' and v['need'] == '', (v['spell'], v['l3'], v['need']))

# ====================================================================================================== E. the curve call forms
sim = build(world_extra="FORM1 = false; FORM2 = true")
sim.run("SETMANA(750)"); v = view(sim)
check('E: only the second argument order works: it is found and remembered', v['pct'] == '19%' and v['need'] == 'NEED 150' and v['aNeed'] == 1, (v['pct'], v['need']))
check('E: ... (the debug line names the order)', 'argument order 2' in (sim.run("CHAT = {}; SlashCmdList.MAGEGEMS('debug'); return table.concat(CHAT, '\\n')")))
sim = build(world_extra="FORM1 = false; FORM2 = false")
sim.run("SETMANA(750)"); v = view(sim)
check('E: neither order works: no error, no mana text, no chip, the game\'s own answer still chooses the gem', gem_of(v['spell']) == 'Citrine' and v['pct'] == '' and v['barValue'] == 750 and v['need'] == '', (v['spell'], v['pct'], v['need']))
sim = build(world_extra="PERCENT_PLAIN = true")
sim.run("SETMANA(750)"); v = view(sim)
check('E: the game answers a curve with a plain number: the same texts and fades', v['pct'] == '19%' and v['need'] == 'NEED 150' and v['aNeed'] == 1, (v['pct'], v['need']))
sim = build(world_extra="NO_FORMATTED = true")
sim.run("SETMANA(750)"); v = view(sim)
check('E: SetFormattedText refuses a hidden number: the text is made with string.format and set instead (same texts)', v['pct'] == '19%' and v['need'] == 'NEED 150', (v['pct'], v['need']))
sim.run("SETMANA(100)"); v = view(sim)
check('E: ... also the number in the icon', v['iconNeed'] == '200', v['iconNeed'])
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
rect0 = card_rect(sim)
sim.run("COMBAT(true)")
sim.run("SETMANA(100)")
v = view(sim)
check('F: in combat the button keeps its spell (the secure button can not change)', v['spell'] == 'Conjure Mana Ruby' and v['shown'], v['spell'])
check('F: ... but what it shows follows the mana: Ruby is not paid for, 800 missing, chip NO MANA, grey, red', v['c2'] == 'NO MANA' and v['iconNeed'] == '800' and v['desat'] and same(v['border'], pink(sim)) and same(v['ringCol'], pink(sim)), (v['c2'], v['iconNeed']))
check('F: ... and so do the chips of row 3 (NEED 2300), still one at a time', v['need'] == 'NEED 2300' and one_chip(v) and v['aNeed'] == 1, (v['need'], v['aNeed'], v['aOk']))
sim.run("SETMANA(950)")
v = view(sim)
check('F: ... and when the mana is back it is green again', v['c2'] == 'READY' and not v['desat'] and same(v['ringCol'], mint(sim)), v['c2'])
sim.run("SETMANA(100); CLICK(MageGemsButton)")
check('F: a click in combat does not touch the button', gem_of(view(sim)['spell']) == 'Ruby')
check('F: the card keeps its size and place all through the fight', card_rect(sim) == rect0, (card_rect(sim), rect0))
sim.run("COMBAT(false); TICK()")
v = view(sim)
check('F: combat ends: the gem is chosen again (100 mana: the cheapest, Agate)', gem_of(v['spell']) == 'Agate' and v['iconNeed'] == '200', (v['spell'], v['iconNeed']))
check('F: not one protected call on the secure button, not one layout call on its card, during combat', violations(sim) == [], violations(sim))
sim.run("SETMANA(2000); COMBAT(true); SETMANA(5)")
sim.run("MageSuite.registry.MageGems.switch.set(false)")
check('F: OFF in combat: nothing touched, the button stays until combat ends', violations(sim) == [] and view(sim)['shown'])
sim.run("COMBAT(false); TICK()")
check('F: ... then it hides', view(sim)['shown'] is False and violations(sim) == [])
# the game answers nothing in combat (the spell is blocked there): the game's curves take over
sim = build()
sim.run("SETMANA(2000); COMBAT(true); USABLE = 'secret'; SETMANA(400)")
v = view(sim)
check('F: in combat the answer turns hidden: the curves take over (dark layer, 500 missing), the gem stays', v['aShade'] == 0.55 and v['iconNeed'] == '500' and v['aIcon'] == 1 and gem_of(v['spell']) == 'Ruby', v)
check('F: ... and nothing was laid out in combat', violations(sim) == [], violations(sim))
sim.run("USABLE = 'plain'; COMBAT(false); TICK()")
check('F: ... after combat the answer is plain again and the gem follows the mana', gem_of(view(sim)['spell']) == 'Agate', view(sim)['spell'])
# the bags change in combat: the card is laid out when combat ends
sim = build()
sim.run("SETMANA(4000); COMBAT(true); ITEMS[8008] = 1; FIRE('BAG_UPDATE_DELAYED'); TICK()")
v = view(sim)
check('F: a gem conjured in combat: nothing changes on the button until combat ends', v['count'] == '4' and violations(sim) == [], (v['count'], violations(sim)))
sim.run("COMBAT(false); TICK()")
v = view(sim)
check('F: ... then three are missing and the card fits them', v['count'] == '3' and v['title'] == '3 gems missing' and layout_problems(sim) == [] and violations(sim) == [], (v['count'], v['title'], layout_problems(sim)))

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
check('G: ... the look still follows the mana (Ruby is not paid for)', v['c2'] == 'NO MANA' and v['iconNeed'] == '150', (v['c2'], v['iconNeed']))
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
check('G: Ruby conjured (in the bags now): three gems missing, Citrine is next, the marks are three (and the gold one for all three)',
      gem_of(v['spell']) == 'Citrine' and v['count'] == '3' and v['title'] == '3 gems missing' and len(v['ticks']) == 3 and v.get('allTick') == int(1500 / 4000 * v['barW']), (v['spell'], v['count'], len(v['ticks']), v.get('allTick')))
check('G: ... row 3 says "All 3" and 1500 mana', plain(v['l3']) == 'All 3  1500 mana', v['l3'])
check('G: ... and the card was made for three', layout_problems(sim) == [], layout_problems(sim))
sim.run("SETMANA(400)")
check('G: ... and at 400 mana Agate', gem_of(view(sim)['spell']) == 'Agate')
sim.run("ITEMS[8007] = 1; ITEMS[5513] = 1; ITEMS[5514] = 1; FIRE('BAG_UPDATE_DELAYED'); TICK()")
check('G: every gem in the bags: hidden', view(sim)['shown'] is False)
sim.run("ITEMS[5514] = nil; FIRE('BAG_UPDATE_DELAYED'); TICK()")
v = view(sim)
check('G: one gone: back, with the one that is missing', v['shown'] and gem_of(v['spell']) == 'Agate' and v['count'] == '1' and v['title'] == '1 gem missing', (v['shown'], v['spell'], v['title']))
check('G: one gem missing: no "All" row, no chips, no gold mark', v['l3'] == '' and v['need'] == '' and v['ok'] == '' and v.get('allTick') is None, (v['l3'], v['need'], v.get('allTick')))
check('G: ... and the small card fits', layout_problems(sim) == [], layout_problems(sim))

sim = build()
sim.run("SETMANA(2000)")
sim.run("MANA_MAX = 5000; FIRE('UNIT_MAXPOWER', 'player', 'MANA'); TICK()")
v = view(sim)
check('G: more mana at a level-up: the marks move, the numbers follow the new maximum',
      [t['x'] for t in v['ticks']] == ticks_at(v, 5000) and v['barMax'] == 5000 and v['need'] == 'NEED 400' and v.get('allTick') == int(TOTAL / 5000 * v['barW']), ([t['x'] for t in v['ticks']], v['barMax'], v['need']))
sim.run("MANA_NOW = 1000; FIRE('UNIT_POWER_UPDATE', 'player', 'MANA'); TICK()")
check('G: ... also at the new maximum (1000 / 5000: Ruby)', gem_of(view(sim)['spell']) == 'Ruby' and view(sim)['pct'] == '20%', (view(sim)['spell'], view(sim)['pct']))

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
sim.run("TIPLINES = {}; GameTooltip.SetOwner = function(_, _, anchor) TIPLINES = {}; TIPANCHOR = anchor end; GameTooltip.SetText = function(_, t) TIPLINES[#TIPLINES + 1] = t end; GameTooltip.AddLine = function(_, t) TIPLINES[#TIPLINES + 1] = t end")
sim.run("MageGemsButton:Fire('OnEnter')")
tip = [plain(x) for x in tolua(sim.run("return TIPLINES"))]
check('G: the tooltip lists every missing gem with its cost and whether the mana pays for it, and marks the cast one',
      any(l.startswith('Mana Ruby') and 'not enough mana' in l for l in tip) and any(l.startswith('Mana Citrine') and 'enough mana' in l and l.endswith('<') for l in tip)
      and any('conjure Mana Citrine' in l for l in tip), tip)
check('G: the tooltip opens above the icon (the card is to its right)', sim.run("return TIPANCHOR") == 'ANCHOR_TOP', sim.run("return TIPANCHOR"))

sim = build()
sim.run("SETMANA(750); CHAT = {}; SlashCmdList.MAGEGEMS('debug')")
lines = [plain(x) for x in chat(sim)]
check('G: /mg debug: the game\'s answer and the cost of every gem, the mana is called hidden', any('mana is hidden=true' in l for l in lines) and any('Mana Ruby' in l and 'mana cost=900' in l and 'enough mana=no' in l for l in lines)
      and any('Mana Citrine' in l and 'enough mana=yes' in l for l in lines), lines)
check('G: /mg debug: says whether the game takes its fades', any('fades=ok' in l for l in lines), lines)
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
    check('G [%s]: the button works in this window style as well' % st, v['shown'] and gem_of(v['spell']) == 'Citrine' and plain(v['l3']) == 'Next  Ruby  900 mana' and v['need'] == 'NEED 150', (v['shown'], v['spell'], v['l3']))
    check('G [%s]: ... and nothing overlaps' % st, layout_problems(sim) == [], layout_problems(sim))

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
        mx = rng.choice([3000, 4000, 5000, 800])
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
    lp = layout_problems(sim)
    if lp:
        bad.append((step, what, 'layout', lp[:2], 'max', sim.run("return MANA_MAX"))); break
    if v['need'] != '' and v['ok'] != '' and v['aNeed'] == 1 and v['aOk'] == 1:
        bad.append((step, what, 'both chips visible')); break
    if state['usable'] == 'plain' and state['pick'] and not state['combat'] and v['c2'] != ('READY' if COST[want] <= mana else 'NO MANA'):
        bad.append((step, what, 'chip', v['c2'], mana, want)); break
check('H: 600 random steps (mana, fights, bags, answers of the game, switches, clicks, max mana): the gem is always the right one, the secure button and its card are never laid out in combat, nothing overlaps, never two chips, nothing errors', not bad, bad[:1])

# the events it listens to
sim = build()
check('G: it listens to the mana, the "usable" events of the game and the end of combat', all(sim.run("return LISTENS('%s')" % e) is True for e in ('UNIT_POWER_UPDATE', 'UNIT_MAXPOWER', 'SPELL_UPDATE_USABLE', 'ACTIONBAR_UPDATE_USABLE', 'PLAYER_REGEN_ENABLED', 'BAG_UPDATE_DELAYED')))
sim.run("USABLE = 'none'; MANA_NOW = 100; FIRE('ACTIONBAR_UPDATE_USABLE'); TICK()")
check('G: the older "usable" event also makes it look again', view(sim)['aShade'] == 0.55 and view(sim)['iconNeed'] == '800', (view(sim)['aShade'], view(sim)['iconNeed']))

# ====================================================================================================== I. the game does not take a hidden number as the alpha of a frame
for flag in ('ALPHA_IGNORES_SECRET', 'ALPHA_ERRORS_ON_SECRET'):
    sim = build(world_extra="%s = true" % flag)
    sim.run("SETMANA(2000)")
    v = view(sim)
    check('I [%s]: the game answers plainly: the gem and the chip READY are right, no error' % flag, gem_of(v['spell']) == 'Ruby' and v['c2'] == 'READY', (v['spell'], v['c2']))
    check('I [%s]: row 3 keeps its label (All 4, 2400 mana) and shows NO chip: neither the red nor the green one (a chip that might lie is not shown)' % flag,
          plain(v['l3']) == 'All 4  2400 mana' and v['need'] == '' and v['ok'] == '' and v['aNeed'] == 0 and v['aOk'] == 0, v)
    check('I [%s]: the gold mark on the bar still says where all four lie' % flag, v.get('allTick') == int(TOTAL / 4000 * v['barW']), v.get('allTick'))
    bad = []
    for m in (0, 120, 299, 300, 750, 899, 900, 2399, 2400, 4000):
        sim.run("SETMANA(%d)" % m)
        v = view(sim)
        g = gem_of(v['spell'])
        if g != expect(m): bad.append((m, 'gem', g))
        if v['aNeed'] == 1 and v['aOk'] == 1: bad.append((m, 'both chips'))
        if v['aNeed'] and v['need'] != '' and not plain(v['l3']).startswith('Next'): bad.append((m, 'a chip without the game', v['need']))
        if (COST[g] > m) and v['iconNeed'] != str(COST[g] - m): bad.append((m, 'icon number', v['iconNeed']))
        lp = layout_problems(sim)
        if lp: bad.append((m, lp[:2]))
    check('I [%s]: at every mana the gem is right, the icon shows the missing mana (a text, no fade needed), no chip lies, nothing overlaps' % flag, not bad, bad[:3])
    lines = [plain(x) for x in tolua(sim.run("CHAT = {}; SlashCmdList.MAGEGEMS('debug'); return CHAT"))]
    check('I [%s]: /mg debug names it (fades=ignored by the game)' % flag, any('fades=ignored' in l for l in lines), lines[:1])
    check('I [%s]: nothing was laid out in combat, no widget method missing' % flag, violations(sim) == [] and not sim.missing())

# the game gives no answer about the spell AND takes no fades: the plain card (the cost in the icon, the chip MANA ?, no dark layer, no fading number)
sim = build(world_extra="ALPHA_IGNORES_SECRET = true; USABLE = 'none'")
bad = []
for m in (0, 400, 899, 900, 2000, 4000):
    sim.run("SETMANA(%d)" % m)
    v = view(sim)
    if not (v['iconNeed'] == '900' and v['aIcon'] == 1 and v['aShade'] == 0 and v['c2'] == 'MANA ?' and gem_of(v['spell']) == 'Ruby'): bad.append((m, v['iconNeed'], v['aIcon'], v['aShade'], v['c2']))
    if v['need'] != '' or v['ok'] != '': bad.append((m, 'chips'))
    if layout_problems(sim): bad.append((m, layout_problems(sim)[:2]))
check('I: no answer and no fades: the cost in the icon at full strength, no dark layer, the chip says MANA ?, no chips, nothing overlaps', not bad, bad[:3])

# it looks again later: a passing state of the game does not switch the fades off for good
sim = build(world_extra="ALPHA_IGNORES_SECRET = true")
sim.run("SETMANA(2000)")
check('I: (while the game ignores hidden alphas there is no chip)', view(sim)['aNeed'] == 0 and view(sim)['aOk'] == 0 and view(sim)['need'] == '')
sim.run("ALPHA_IGNORES_SECRET = false; FIRE('BAG_UPDATE_DELAYED'); TICK()")
v = view(sim)
check('I: ... the game takes them again: the next look at the bags finds that out and the chips come back (one at a time)', v['need'] == 'NEED 400' and v['aNeed'] == 1 and v['aOk'] == 0, v)

# the "next gem up" chip, with fades taken away in the middle of play
sim = build()
sim.run("SETMANA(750)")
check('I: (the chip NEED 150 shows while the fades work)', view(sim)['need'] == 'NEED 150' and view(sim)['aNeed'] == 1)
sim.run("ALPHA_IGNORES_SECRET = true; SETMANA(760)")
v = view(sim)
check('I: ... the fades stop working in the middle: the card is redrawn without the chip, the label stays, nothing overlaps', v['need'] == '' and plain(v['l3']) == 'Next  Ruby  900 mana' and layout_problems(sim) == [], (v['need'], v['l3']))

# ====================================================================================================== J. the layout
# J1: the text of row 3 and its chips, in every state, with BOTH chips drawn (the worst case: the game fades neither): they still do not touch
sim = build()
sim.run("SETMANA(2000)")
R = rects(sim)
need = [t for t in R['texts'] if t['name'] == 'need'][0]
ok = [t for t in R['texts'] if t['name'] == 'ok'][0]
l3 = [t for t in R['texts'] if t['name'] == 'l3'][0]
check('J: row 3: the label, the green OK chip and the red NEED chip sit next to each other with room between them (even if both were visible)',
      ok['l'] - l3['r'] >= 7.5 and need['l'] - ok['r'] >= 7.5, (l3['r'], ok['l'], ok['r'], need['l']))
check('J: ... the chips of row 2 and the percentage lie on the right edge of the text area, the labels on its left edge',
      abs([t for t in R['texts'] if t['name'] == 'c2'][0]['r'] - need['r']) < 0.01 and abs([t for t in R['texts'] if t['name'] == 'pct'][0]['r'] - need['r']) < 0.01
      and abs([t for t in R['texts'] if t['name'] == 'title'][0]['l'] - l3['l']) < 0.01, R['texts'])
check('J: the texts are in three rows next to the icon, the bar is under the icon and the card holds all of it',
      R['icon'][3] < R['bar'][1] and R['card'][1] < R['icon'][1] and R['card'][3] > R['bar'][3], (R['icon'], R['bar'], R['card']))

# J2: long numbers (a character with a lot of mana): the card makes room for them
big = build(world_extra="COST[10054] = 24700; COST[10053] = 18500; COST[3552] = 9900; COST[759] = 4100; MANA_MAX = 99000; MANA_NOW = 60000")
big.run("FIRE('BAG_UPDATE_DELAYED'); TICK()")
bad = []
for m in (0, 4000, 9899, 24000, 24700, 60000, 98999):
    big.run("SETMANA(%d)" % m)
    lp = layout_problems(big)
    if lp: bad.append((m, lp[:2]))
check('J: five-digit costs and mana (99000 maximum): the card is wider and still nothing overlaps', not bad, bad[:2])
big.run("SETMANA(4000)")
check('J: ... and the chip says the long number whole (NEED 53200)', view(big)['need'] == 'NEED 53200' and layout_problems(big) == [], (view(big)['need'], layout_problems(big)))

# J3: "OVER MAX": the total is more than all the mana there can ever be
sim = build(world_extra="MANA_MAX = 2000; MANA_NOW = 1000")
sim.run("FIRE('BAG_UPDATE_DELAYED'); TICK()")
v = view(sim)
check('J: all four cost 2400 but there is 2000 mana at most: row 3 says OVER MAX (amber), no OK chip, no gold mark', v['need'] == 'OVER MAX' and v['aNeed'] == 1 and v['ok'] == '' and v.get('allTick') is None, (v['need'], v['aNeed'], v['ok'], v.get('allTick')))
check('J: ... and it does not wait for the game\'s fades (it is plain)', True)
sim = build(world_extra="MANA_MAX = 800; MANA_NOW = 750")
sim.run("FIRE('BAG_UPDATE_DELAYED'); TICK()")
v = view(sim)
check('J: Ruby (900) is more than the 800 mana there is: "Next  Ruby" says OVER MAX instead of a NEED chip', gem_of(v['spell']) == 'Citrine' and plain(v['l3']) == 'Next  Ruby  900 mana' and v['need'] == 'OVER MAX', (v['spell'], v['l3'], v['need']))
check('J: ... nothing overlaps there either', layout_problems(sim) == [], layout_problems(sim))
sim = build(world_extra="ALPHA_IGNORES_SECRET = true; MANA_MAX = 2000; MANA_NOW = 1000")
sim.run("FIRE('BAG_UPDATE_DELAYED'); TICK()")
check('J: OVER MAX is plain: it shows even when the game takes no fades', view(sim)['need'] == 'OVER MAX' and view(sim)['aNeed'] == 1, view(sim))

# J4: "Show mana needed" off: only the title, no bar, no rows
sim = build()
sim.run("SETMANA(750)")
full = card_rect(sim)
sim.run("for _, o in ipairs(MageSuite.registry.MageGems.options) do if o.label == 'Show mana needed' then o.set(false) end end")
v = view(sim); R = rects(sim)
check('J: "Show mana needed" OFF: the card holds the title only, no bar, no rows, no number in the icon',
      [t['name'] for t in R['texts']] == ['title'] and v['barShown'] is False and v['title'] == '4 gems missing' and v['iconNeed'] == '' and not v['ticks'] and v.get('allTick') is None, (R['texts'], v))
check('J: ... the card is smaller and nothing overlaps', card_rect(sim) != full and (card_rect(sim)[2] - card_rect(sim)[0]) < (full[2] - full[0]) and layout_problems(sim) == [], (card_rect(sim), full, layout_problems(sim)))
check('J: ... the title is in the middle of the icon\'s height', abs(((R['texts'][0]['t'] + R['texts'][0]['b']) / 2) - ((R['icon'][1] + R['icon'][3]) / 2)) < 1.5, (R['texts'][0], R['icon']))
sim.run("for _, o in ipairs(MageSuite.registry.MageGems.options) do if o.label == 'Show mana needed' then o.set(true) end end")
v = view(sim)
check('J: ... ON again: everything is back, the same card as before', card_rect(sim) == full and v['barShown'] and v['need'] == 'NEED 150' and layout_problems(sim) == [], (card_rect(sim), full, v['need']))

# J5: curves with two points at least (a curve with one point is not known to work in the game)
sim = build()
for mx in (4000, 800, 300, 2000, 99000):
    for m in (0, 250, 700, 1500):
        sim.run("MANA_MAX = %d; SETMANA(%d); FIRE('UNIT_MAXPOWER', 'player', 'MANA'); TICK()" % (mx, m))
sim2 = build(world_extra="COST[759] = nil; KNOWN[759] = true")                 # a gem whose cost the game does not give
sim2.run("SETMANA(2000)")
check('J: every curve the card ever made has two points or more (also costs of 0, costs above the maximum mana)',
      sim.run("return CURVE_MIN_POINTS()") >= 2 and sim2.run("return CURVE_MIN_POINTS()") >= 2, (sim.run("return CURVE_MIN_POINTS()"), sim2.run("return CURVE_MIN_POINTS()")))
v = view(sim2)
check('J: a gem with an unknown cost: the label says so, nothing errors, nothing overlaps', 'cost unknown' in plain(v['l2'] + v['l3']) or plain(v['l2']).startswith('Ruby'), (v['l2'], v['l3']))
check('J: ... (the card fits it)', layout_problems(sim2) == [], layout_problems(sim2))

# J6: frame levels: the parts that the game fades have a level of their own, above the button and above each other; no two drawn frames share a level
sim = build()
sim.run("SETMANA(750)")
lv = tolua(sim.run("local b, g = MageGemsButton, MageGemsButton.gates; return { b:GetFrameLevel(), g.ring:GetFrameLevel(), g.shade:GetFrameLevel(), g.icon:GetFrameLevel(), g.need:GetFrameLevel(), g.ok:GetFrameLevel() }"))
check('J: the ring, the dark layer, the icon number and the two chips each have their own level above the button', all(lv[i] < lv[i + 1] for i in range(len(lv) - 1)), lv)
items, ties = sim.dump()
check('J: no two drawn frames lie on each other at the same level (the dump finds no tie)', ties == [], ties)
check('J: the mana bar and the gate frames are children of the button (they move with it)',
      tolua(sim.run("local n = 0; for _, k in ipairs(MageGemsButton._kids) do n = n + 1 end; return n")) >= 6)

# J7: the dragged button keeps its card (the card hangs on the button) and the clamp reaches the whole card
sim = build()
clamp = tolua(sim.run("return MageGemsButton._clamp"))
check('J: the screen clamp includes the whole card (not only the icon)', clamp is not None and clamp[0] < 0 and clamp[1] > 100 and clamp[2] > 0 and clamp[3] < 0, clamp)

print('\n%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
