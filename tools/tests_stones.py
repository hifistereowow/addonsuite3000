import sys
"""Warlock Stones with the player's mana hidden, like in WoW Forever: which stone the button creates, what its card shows, the Soul Shards,
the ranks and the stones in the bags, and that nothing ever touches the hidden value.

  A. the card at 2000 / 4000 mana (the game answers "can I cast it?" in plain booleans)
  B. the stone follows the mana: a sweep over every mana value, boundaries included; the card never overlaps itself and never changes its size
  C. the game gives no answer about the spell (nothing / hidden / blocked): the game's curve maths draws the state, the first stone stays
  D. no curve maths at all: plain texts only
  E. the curve call forms (argument order, plain answers, numbers that are not hidden)
  F. combat: the secure button and its card are never laid out, the colours follow, the stone is chosen again when combat ends
  G. a click looks at the mana once more (out of combat), "choose the stone by my mana" off, bags, level-up, throttle, tooltip, /wst debug
  H. 700 random steps
  I. the game does not take a hidden number as the alpha of a frame: the card manages without it (nothing lies on anything else, no chip lies)
  J. the layout: rows, chips, "OVER MAX", the card without the mana numbers, curves with two points at least, frame levels, the Soul Shard plate
  K. what is new next to Mana Gems: stone ranks, stones of every rank in the bags (and the option that only the highest rank counts), Soul Shards
     (NO SHARD, the plate), watching one stone only, warlocks only, the suite page, the key binding, the saved variables

    python tools/tests_stones.py
"""
import os, sys, json, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wowsim import *
from ws_sim import build, view, violations, chat, rects

passed = failed = 0


def check(name, cond, extra=''):
    global passed, failed
    if cond:
        passed += 1
    else:
        failed += 1
    print(('PASS ' if cond else 'FAIL ') + name + (' ' + str(extra) if extra and not cond else ''))
    return cond


COST = {'Healthstone': 900, 'Soulstone': 700}
ORDER = ['Healthstone', 'Soulstone']                  # the order the button takes them
TOTAL = sum(COST.values())
ITEM = {'Healthstone': 9421, 'Soulstone': 16896}      # Major Healthstone, Major Soulstone
SPELLID = {'Healthstone': 11730, 'Soulstone': 20757}
SHARD = 6265


def stone_of(spell):
    return (spell or '').replace('Create ', '')


def expect(m, missing=ORDER):
    """what the button should create at mana m: the first missing stone that m pays for, else the cheapest"""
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


def meet(a, b):
    """do two rectangles (l, t, r, b) share any area"""
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def layout_problems(sim, min_gap=7.5):
    """what could make the card unreadable: a text outside the card or on the icon, two texts closer than min_gap on one row, a text on another text,
    the Soul Shard plate or its number somewhere it should not be"""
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
    # the two plates in the icon's corners
    cp, sp = R['countPlate'], R['shardPlate']
    if meet(cp, sp):
        probs.append(('the count plate and the Soul Shard plate meet', cp, sp))
    for name, pl in (('count plate', cp), ('Soul Shard plate', sp)):
        if pl[0] < icon[0] - 0.5 or pl[2] > icon[2] + 0.5 or pl[1] < icon[1] - 0.5 or pl[3] > icon[3] + 0.5:
            probs.append((name + ' leaves the icon', pl, icon))
    for t in texts:
        if t['name'] == 'shards':
            if t['l'] < sp[0] - 0.5 or t['r'] > sp[2] + 0.5 or t['t'] < sp[1] - 1 or t['b'] > sp[3] + 1:
                probs.append(('the Soul Shard number leaves its plate', [round(x, 1) for x in (t['l'], t['t'], t['r'], t['b'])], sp))
            if meet((t['l'], t['t'], t['r'], t['b']), R['shardIcon']):
                probs.append(('the Soul Shard number lies on its icon',))
        if t['name'] == 'count' and (t['l'] < cp[0] - 0.5 or t['r'] > cp[2] + 0.5):
            probs.append(('the count leaves its plate', t['name']))
        if t['name'] == 'iconNeed' and meet((t['l'], t['t'], t['r'], t['b']), sp) and R.get('shardOn'):
            probs.append(('the missing mana lies on the Soul Shard plate',))
    return probs


def card_rect(sim):
    return tuple(round(x, 2) for x in rects(sim)['card'])


def one_chip(v):
    """exactly one of the two chips of the "All" row is visible (the game fades the other out)"""
    return (v['aNeed'] == 1 and v['aOk'] == 0) or (v['aNeed'] == 0 and v['aOk'] == 1)


def ticks_at(v, mx=4000):
    bw = v['barW']
    return [min(int(COST[g] / mx * bw), int(bw - 2)) for g in ORDER if COST[g] < mx]


def lines_of(sim, cmd):
    sim.run("CHAT = {}; SlashCmdList.WARLOCKSTONES('%s')" % cmd)
    return [plain(x).replace('WarlockStones: ', '', 1) for x in chat(sim)]


def option(sim, label):
    return "for _, o in ipairs(MageSuite.registry.WarlockStones.options) do if o.label == '%s' then o.%%s end end" % label


def set_option(sim, label, value):
    sim.run("for _, o in ipairs(MageSuite.registry.WarlockStones.options) do if o.label == '%s' and o.set then o.set(%s) end end" % (label, value))


# ====================================================================================================== A. at 2000 / 4000 mana
sim = build()
v = view(sim)
check('A: the button shows and creates the first missing stone the mana pays for (the Healthstone)', v['shown'] and v['type'] == 'spell' and v['spell'] == 'Create Healthstone', (v['shown'], v['spell']))
check('A: the icon is the spell it casts', v['icon'] == 'Interface\\Icons\\stone11730', v['icon'])
check('A: count on the icon and the title say how many are missing', v['count'] == '2' and v['title'] == '2 stones missing', (v['count'], v['title']))
check('A: row 2: the stone and its cost, the chip says READY (in the ready colour)', plain(v['l2']) == 'Major Healthstone  900 mana' and v['c2'] == 'READY' and same(v['c2col'], mint(sim)), (v['l2'], v['c2']))
check('A: green border and ring, icon in colour, no missing-mana number, no dark layer', same(v['border'], mint(sim)) and same(v['ringCol'], mint(sim)) and v['desat'] is False and v['iconNeed'] == '' and v['aShade'] == 0, v)
check('A: the ring pulses', v['pulsing'] is True)
check('A: the mana bar holds the hidden value (read back in the simulation)', v['barValue'] == 2000 and v['barMax'] == 4000 and v['barShown'], (v['barValue'], v['barMax']))
check('A: the percentage next to the title is what the game scaled (50%)', v['pct'] == '50%', v['pct'])
check('A: one mark per missing stone on the bar, where its cost lies', [t['x'] for t in v['ticks']] == ticks_at(v), ([t['x'] for t in v['ticks']], ticks_at(v)))
check('A: the mark of the stone that is created is green, the other is white', same(v['ticks'][0]['col'], mint(sim)) and v['ticks'][1]['col'][:3] == [1, 1, 1], v['ticks'])
check('A: a gold mark where both together lie (1600)', v.get('allTick') == int(TOTAL / 4000 * v['barW']), (v.get('allTick'), v['barW']))
check('A: the bar is wider than the icon (it spans the card)', v['barW'] > 150, v['barW'])
check('A: row 3: "All 2" and the total; the mana pays for both: the green OK chip shows and the red NEED chip is faded out',
      plain(v['l3']) == 'All 2  1600 mana' and v['ok'] == 'OK' and v['aOk'] == 1 and v['aNeed'] == 0, v)
check('A: the Soul Shard plate: five shards in the bags, in the shard colour, with the shard\'s icon', v['shards'] == '5' and v['plateA'] == 1 and v['plateIconA'] == 1
      and same(v['shardsCol'], [0.78, 0.62, 1]) and v['shardTex'] == 'Interface\\Icons\\item6265', (v['shards'], v['plateA'], v['shardsCol'], v['shardTex']))
check('A: nothing lies on anything else (every text has a place of its own, inside the card)', layout_problems(sim) == [], layout_problems(sim))
check('A: no protected call on the secure button or its card, no widget method missing', violations(sim) == [] and not sim.missing(), (violations(sim), sim.missing()))
check('A: the hidden mana really is hidden here (a comparison errors)', sim.run("local ok = pcall(function() return UnitPower('player', 0) >= 5 end); return ok") is False)
check('A: nothing is stored about the character in the saved variables', sim.run("local s = ''; for k in pairs(WarlockStonesDB) do s = s .. tostring(k) end; return s") == '')
sim.run("SETMANA(1200)")
v = view(sim)
check('A: at 1200: the Healthstone is ready, both together still need 400 (the red chip shows, the green one is faded out)',
      v['spell'] == 'Create Healthstone' and v['need'] == 'NEED 400' and v['aNeed'] == 1 and v['aOk'] == 0, (v['spell'], v['need'], v['aNeed'], v['aOk']))

# ====================================================================================================== B. the stone follows the mana
sim = build()
bad, bad_layout, rects_seen = [], [], set()
for m in list(range(0, 4001, 50)) + [299, 300, 301, 699, 700, 701, 899, 900, 901, 1599, 1600, 1601]:
    sim.run("SETMANA(%d)" % m)
    v = view(sim)
    g = stone_of(v['spell'])
    if g != expect(m):
        bad.append((m, g, expect(m)))
    lp = layout_problems(sim)
    if lp:
        bad_layout.append((m, lp[:2]))
    rects_seen.add(card_rect(sim))
check('B: at every mana from 0 to 4000 the button creates the first missing stone the mana pays for (else the cheapest)', not bad, bad[:6])
check('B: ... and at every one of them nothing lies on anything else', not bad_layout, bad_layout[:3])
check('B: ... and the card keeps its size and place while the mana moves (the stone and its texts change, the card does not)', len(rects_seen) == 1, rects_seen)
check('B: ... and the secure button and its card were only laid out out of combat', violations(sim) == [])

rows = []
for m in (0, 100, 150, 299, 300, 450, 600, 699, 700, 800, 899, 900, 1200, 1599, 1600, 2000, 3000, 4000):
    sim.run("SETMANA(%d)" % m)
    v = view(sim)
    g = stone_of(v['spell'])
    pay = COST[g] <= m
    l2, l3 = plain(v['l2']), plain(v['l3'])
    ok = True
    why = []
    if l2 != 'Major %s  %d mana' % (g, COST[g]): ok = False; why.append('l2 ' + l2)
    if pay:
        if v['c2'] != 'READY' or not same(v['c2col'], mint(sim)): ok = False; why.append('chip ' + v['c2'])
        if not same(v['border'], mint(sim)) or v['desat'] or v['iconNeed'] != '': ok = False; why.append('look')
        before = ORDER[:ORDER.index(g)]
        if before:                                                # a stone before this one is missing and not paid for: it is named, with what is missing for it
            up = before[-1]
            if not (l3 == 'Next  Major %s  %d mana' % (up, COST[up]) and v['need'] == 'NEED %d' % (COST[up] - m) and v['aNeed'] == 1 and v['ok'] == ''):
                ok = False; why.append('next %s %s %s' % (l3, v['need'], v['aNeed']))
        else:                                                     # the first stone: the total for both
            if l3 != 'All 2  1600 mana' or not one_chip(v): ok = False; why.append('all ' + l3)
            elif m < TOTAL:
                if not (v['aNeed'] == 1 and v['need'] == 'NEED %d' % (TOTAL - m) and v['aOk'] == 0): ok = False; why.append('all-need %s %s' % (v['need'], v['aNeed']))
            else:
                if not (v['aNeed'] == 0 and v['aOk'] == 1 and v['ok'] == 'OK'): ok = False; why.append('all-ok')
    else:
        if v['c2'] != 'NO MANA' or not same(v['c2col'], pink(sim)): ok = False; why.append('chip ' + v['c2'])
        if not same(v['border'], pink(sim)) or not v['desat'] or v['iconNeed'] != str(COST[g] - m): ok = False; why.append('look %s %s' % (v['iconNeed'], COST[g] - m))
        if l3 != 'All 2  1600 mana' or not (v['aNeed'] == 1 and v['aOk'] == 0 and v['need'] == 'NEED %d' % (TOTAL - m)): ok = False; why.append('short-all %s %s' % (l3, v['need']))
    if not ok:
        rows.append((m, g, why))
check('B: the rows, chips, colours and the missing-mana number are right at 18 mana values (pay / short / next stone / all)', not rows, rows[:4])

sim.run("SETMANA(800)"); v = view(sim)
check('B: 800 mana: the Healthstone (900) is too dear, the Soulstone (700) is created, row 3 says what the Healthstone still needs',
      stone_of(v['spell']) == 'Soulstone' and plain(v['l3']) == 'Next  Major Healthstone  900 mana' and v['need'] == 'NEED 100' and v['aNeed'] == 1, (v['spell'], v['l3'], v['need']))
check('B: ... the mark of the Soulstone (the one created) is green, the Healthstone\'s is white', same(v['ticks'][1]['col'], mint(sim)) and v['ticks'][0]['col'][:3] == [1, 1, 1], v['ticks'])
sim.run("SETMANA(120)"); v = view(sim)
check('B: 120 mana: neither stone is paid for: the cheapest (the Soulstone) waits, 580 are missing for it, icon grey, red border and ring, chip NO MANA',
      stone_of(v['spell']) == 'Soulstone' and v['iconNeed'] == '580' and v['desat'] and same(v['border'], pink(sim)) and same(v['ringCol'], pink(sim)) and v['c2'] == 'NO MANA', v)
check('B: ... the dark layer is on only where the game fades it (not used when the game answers: the grey icon does it)', v['aShade'] == 0 and v['aIcon'] == 1)
sim.run("SETMANA(700)"); v = view(sim)
check('B: exactly 700 mana pays for the Soulstone (the cost itself counts)', stone_of(v['spell']) == 'Soulstone' and v['c2'] == 'READY' and v['iconNeed'] == '', (v['spell'], v['c2'], v['iconNeed']))
sim.run("SETMANA(699)"); v = view(sim)
check('B: 699 mana does not (one short)', v['c2'] == 'NO MANA' and v['iconNeed'] == '1', (v['c2'], v['iconNeed']))
sim.run("SETMANA(0)"); v = view(sim)
check('B: empty mana: the Soulstone waits, 700 missing, the bar is empty and says 0%', v['iconNeed'] == '700' and v['barValue'] == 0 and v['pct'] == '0%', (v['iconNeed'], v['barValue'], v['pct']))
sim.run("SETMANA(4000)"); v = view(sim)
check('B: full mana: the Healthstone, 100%, and the green OK chip shows (the red one is faded out)', stone_of(v['spell']) == 'Healthstone' and v['pct'] == '100%' and v['aOk'] == 1 and v['aNeed'] == 0 and v['ok'] == 'OK', v)
before_n = sim.run("return CURVES_MADE")
sim.run("for m = 0, 4000, 10 do SETMANA(m) end")
made = sim.run("return CURVES_MADE") - before_n
check('B: the game\'s curves are made once and kept (no new curve at every mana change: 401 values, a handful of curves)', made <= 8, made)
check('B: the sweep never laid out the card in combat, never errored', violations(sim) == [])

# ====================================================================================================== C. the game gives no answer about the spell
for mode in ('none', 'secret', 'blocked'):
    sim = build()
    sim.run("USABLE = '%s'; SETMANA(2000)" % mode)
    sim.run("FIRE('BAG_UPDATE_DELAYED'); TICK()")
    v = view(sim)
    check('C [%s]: no answer: the button creates the first missing stone (the Healthstone)' % mode, stone_of(v['spell']) == 'Healthstone', v['spell'])
    bad = []
    for m in (0, 400, 899, 900, 901, 1599, 1600, 2000, 4000):
        sim.run("SETMANA(%d)" % m)
        v = view(sim)
        short = m < 900
        # the game's curve decides what is visible: the missing mana and the dark layer fade in below the cost
        if stone_of(v['spell']) != 'Healthstone' or v['aShade'] != (0.55 if short else 0) or v['aIcon'] != (1 if short else 0) or (short and v['iconNeed'] != str(900 - m)):
            bad.append((m, v['spell'], v['aShade'], v['aIcon'], v['iconNeed']))
        if not same(v['border'], cyan(sim)) or v['desat']:
            bad.append((m, 'border'))
        if plain(v['l3']) != 'All 2  1600 mana' or not one_chip(v) or (v['aNeed'] == 1) != (m < 1600) or (m < 1600 and v['need'] != 'NEED %d' % (1600 - m)):
            bad.append((m, 'row 3', v['l3'], v['need'], v['aNeed'], v['aOk']))
        lp = layout_problems(sim)
        if lp:
            bad.append((m, lp[:2]))
    check('C [%s]: the missing mana, the dark layer on the icon and the chips fade in and out by the game\'s curve, one chip at a time, nothing overlaps' % mode, not bad, bad[:4])
    v = view(sim)
    check('C [%s]: the rows state the cost (no "unreadable"), the chip of row 2 stays empty (the icon tells)' % mode, 'unreadable' not in v['l2'] and plain(v['l2']) == 'Major Healthstone  900 mana' and v['c2'] == '', (v['l2'], v['c2']))
    check('C [%s]: nothing touched the button or its card in combat' % mode, violations(sim) == [])
    sim.run("SHARDS = 0; FIRE('BAG_UPDATE_DELAYED'); TICK()")
    v = view(sim)
    check('C [%s]: no Soul Shard: the bags say so even when the game says nothing about the spell: NO SHARD' % mode, v['c2'] == 'NO SHARD' and v['desat'] and same(v['border'], pink(sim)), (v['c2'], v['desat']))

# ====================================================================================================== D. no curve maths at all
sim = build(world_extra="USABLE = 'none'; UnitPowerPercent = nil; C_CurveUtil = nil; CurveConstants = nil")
v = view(sim)
check('D: no answer and no curves: the cost in the icon, the chip says MANA ?, the rows are plain', v['iconNeed'] == '900' and v['c2'] == 'MANA ?' and plain(v['l2']) == 'Major Healthstone  900 mana' and plain(v['l3']) == 'All 2  1600 mana' and v['need'] == '' and v['ok'] == '', v)
check('D: the first missing stone is created, the bar still shows the hidden value, no percentage', stone_of(v['spell']) == 'Healthstone' and v['barValue'] == 2000 and v['pct'] == '', (v['spell'], v['barValue'], v['pct']))
check('D: the plain card has nothing that overlaps', layout_problems(sim) == [], layout_problems(sim))
sim = build(world_extra="UnitPowerPercent = nil; C_CurveUtil = nil; CurveConstants = nil")
bad = []
for m in (0, 250, 650, 800, 2000, 4000):
    sim.run("SETMANA(%d)" % m)
    v = view(sim)
    if stone_of(v['spell']) != expect(m): bad.append((m, v['spell']))
check('D: the game\'s own answer alone is enough to choose the stone (no curves)', not bad, bad)
sim.run("SETMANA(120)"); v = view(sim)
check('D: ... and the icon shows the stone\'s cost instead of the missing mana', v['iconNeed'] == '700' and v['c2'] == 'NO MANA', (v['iconNeed'], v['c2']))
sim.run("SETMANA(1000)"); v = view(sim)
check('D: ... the Healthstone is created at 1000 mana and row 3 is the plain total (no chips)', stone_of(v['spell']) == 'Healthstone' and plain(v['l3']) == 'All 2  1600 mana' and v['need'] == '' and v['ok'] == '', (v['spell'], v['l3']))
sim.run("SETMANA(800)"); v = view(sim)
check('D: ... at 800: the Soulstone, and the next stone is named with its cost (no missing amount without the curves)', stone_of(v['spell']) == 'Soulstone' and plain(v['l3']) == 'Next  Major Healthstone  900 mana' and v['need'] == '', (v['spell'], v['l3'], v['need']))

# ====================================================================================================== E. the curve call forms
sim = build(world_extra="FORM1 = false; FORM2 = true")
sim.run("SETMANA(750)"); v = view(sim)
check('E: only the second argument order works: it is found and remembered', v['pct'] == '19%' and v['need'] == 'NEED 150' and v['aNeed'] == 1, (v['pct'], v['need']))
check('E: ... (the debug line names the order)', any('argument order 2' in l for l in lines_of(sim, 'debug')))
sim = build(world_extra="FORM1 = false; FORM2 = false")
sim.run("SETMANA(750)"); v = view(sim)
check('E: neither order works: no error, no mana text, no chip, the game\'s own answer still chooses the stone', stone_of(v['spell']) == 'Soulstone' and v['pct'] == '' and v['barValue'] == 750 and v['need'] == '', (v['spell'], v['pct'], v['need']))
sim = build(world_extra="PERCENT_PLAIN = true")
sim.run("SETMANA(750)"); v = view(sim)
check('E: the game answers a curve with a plain number: the same texts and fades', v['pct'] == '19%' and v['need'] == 'NEED 150' and v['aNeed'] == 1, (v['pct'], v['need']))
sim = build(world_extra="NO_FORMATTED = true")
sim.run("SETMANA(750)"); v = view(sim)
check('E: SetFormattedText refuses a hidden number: the text is made with string.format and set instead (same texts)', v['pct'] == '19%' and v['need'] == 'NEED 150', (v['pct'], v['need']))
sim.run("SETMANA(100)"); v = view(sim)
check('E: ... also the number in the icon', v['iconNeed'] == '600', v['iconNeed'])
sim = build(world_extra="SECRET_MANA = false; PERCENT_PLAIN = true")
bad = []
for m in (0, 299, 300, 699, 700, 899, 900, 1599, 1600, 4000):
    sim.run("SETMANA(%d)" % m)
    if stone_of(view(sim)['spell']) != expect(m): bad.append(m)
check('E: older clients (the mana is a plain number): same choices', not bad, bad)

# ====================================================================================================== F. combat
sim = build()
sim.run("SETMANA(2000)")
rect0 = card_rect(sim)
sim.run("COMBAT(true)")
sim.run("SETMANA(100)")
v = view(sim)
check('F: in combat the button keeps its spell (the secure button can not change)', v['spell'] == 'Create Healthstone' and v['shown'], v['spell'])
check('F: ... but what it shows follows the mana: the Healthstone is not paid for, 800 missing, chip NO MANA, grey, red', v['c2'] == 'NO MANA' and v['iconNeed'] == '800' and v['desat'] and same(v['border'], pink(sim)) and same(v['ringCol'], pink(sim)), (v['c2'], v['iconNeed']))
check('F: ... and so do the chips of row 3 (NEED 1500), still one at a time', v['need'] == 'NEED 1500' and one_chip(v) and v['aNeed'] == 1, (v['need'], v['aNeed'], v['aOk']))
sim.run("SETMANA(950)")
v = view(sim)
check('F: ... and when the mana is back it is green again', v['c2'] == 'READY' and not v['desat'] and same(v['ringCol'], mint(sim)), v['c2'])
sim.run("SETMANA(100); CLICK(WarlockStonesButton)")
check('F: a click in combat does not touch the button', stone_of(view(sim)['spell']) == 'Healthstone')
check('F: the card keeps its size and place all through the fight', card_rect(sim) == rect0, (card_rect(sim), rect0))
sim.run("COMBAT(false); TICK()")
v = view(sim)
check('F: combat ends: the stone is chosen again (100 mana: the cheapest, the Soulstone)', stone_of(v['spell']) == 'Soulstone' and v['iconNeed'] == '600', (v['spell'], v['iconNeed']))
check('F: not one protected call on the secure button, not one layout call on its card, during combat', violations(sim) == [], violations(sim))
sim.run("SETMANA(2000); COMBAT(true); SETMANA(5)")
sim.run("MageSuite.registry.WarlockStones.switch.set(false)")
check('F: OFF in combat: nothing touched, the button stays until combat ends', violations(sim) == [] and view(sim)['shown'])
sim.run("COMBAT(false); TICK()")
check('F: ... then it hides', view(sim)['shown'] is False and violations(sim) == [])
# the game answers nothing in combat (the spell is blocked there): the game's curves take over
sim = build()
sim.run("SETMANA(2000); COMBAT(true); USABLE = 'secret'; SETMANA(400)")
v = view(sim)
check('F: in combat the answer turns hidden: the curves take over (dark layer, 500 missing), the stone stays', v['aShade'] == 0.55 and v['iconNeed'] == '500' and v['aIcon'] == 1 and stone_of(v['spell']) == 'Healthstone', v)
check('F: ... and nothing was laid out in combat', violations(sim) == [], violations(sim))
sim.run("USABLE = 'plain'; COMBAT(false); TICK()")
check('F: ... after combat the answer is plain again and the stone follows the mana', stone_of(view(sim)['spell']) == 'Soulstone', view(sim)['spell'])
# the bags change in combat: the card is laid out when combat ends
sim = build()
sim.run("SETMANA(4000); COMBAT(true); ITEMS[9421] = 1; FIRE('BAG_UPDATE_DELAYED'); TICK()")
v = view(sim)
check('F: a stone created in combat: nothing changes on the button until combat ends', v['count'] == '2' and violations(sim) == [], (v['count'], violations(sim)))
sim.run("COMBAT(false); TICK()")
v = view(sim)
check('F: ... then one is missing and the card fits it', v['count'] == '1' and v['title'] == '1 stone missing' and layout_problems(sim) == [] and violations(sim) == [], (v['count'], v['title'], layout_problems(sim)))
# the Soul Shards change in combat: the plate and the chip follow at once, the button itself does not move
sim = build()
sim.run("SETMANA(2000); COMBAT(true); SHARDS = 0; FIRE('BAG_UPDATE_DELAYED'); TICK(); SETMANA(1990)")
v = view(sim)
check('F: the last Soul Shard is gone in combat: the chip says NO SHARD, the plate is red with 0, the button keeps its spell', v['c2'] == 'NO SHARD' and v['shards'] == '0' and same(v['shardsCol'], pink(sim))
      and v['spell'] == 'Create Healthstone' and v['desat'], (v['c2'], v['shards'], v['shardsCol'], v['spell']))
check('F: ... and nothing of the button or the card was touched', violations(sim) == [], violations(sim))
sim.run("SHARDS = 3; FIRE('BAG_UPDATE_DELAYED'); TICK(); SETMANA(2000)")
v = view(sim)
check('F: a Soul Shard arrives in combat (Drain Soul): the chip is READY again and the plate says 3, in the shard colour (two stones: enough)', v['c2'] == 'READY' and v['shards'] == '3' and same(v['shardsCol'], [0.78, 0.62, 1]) and not v['desat'], (v['c2'], v['shards'], v['shardsCol']))
sim.run("SHARDS = 1; FIRE('BAG_UPDATE_DELAYED'); TICK(); SETMANA(2010)")
v = view(sim)
check('F: ... one shard for two stones: the plate turns amber', v['shards'] == '1' and same(v['shardsCol'], [1, 0.7, 0.2]), (v['shards'], v['shardsCol']))
sim.run("COMBAT(false); TICK()")
check('F: ... after combat: still nothing was laid out in combat', violations(sim) == [], violations(sim))

# ====================================================================================================== G. the rest
sim = build()
sim.run("SETMANA(2000)")
sim.run("MANA_NOW = 750")                                     # the mana moved and no event has been handled yet
check('G: (before the click) the button still holds the old stone', stone_of(view(sim)['spell']) == 'Healthstone')
sim.run("CLICK(WarlockStonesButton)")
check('G: a click looks at the mana once more: the Soulstone is created now', stone_of(view(sim)['spell']) == 'Soulstone')
sim.run("COMBAT(true); MANA_NOW = 5; CLICK(WarlockStonesButton)")
check('G: ... in combat it can not, and does not try', stone_of(view(sim)['spell']) == 'Soulstone' and violations(sim) == [])
sim.run("COMBAT(false); TICK()")

sim = build()
sim.run("SETMANA(750)")
sim.run("SlashCmdList.WARLOCKSTONES('pick off')")
check('G: "choose the stone by my mana" OFF: the first missing stone again, whatever the mana', stone_of(view(sim)['spell']) == 'Healthstone' and sim.run("return WarlockStonesDB.pick") is False, view(sim)['spell'])
v = view(sim)
check('G: ... the look still follows the mana (the Healthstone is not paid for)', v['c2'] == 'NO MANA' and v['iconNeed'] == '150', (v['c2'], v['iconNeed']))
sim.run("SETMANA(300)"); check('G: ... and it stays the Healthstone at 300 mana', stone_of(view(sim)['spell']) == 'Healthstone')
sim.run("SlashCmdList.WARLOCKSTONES('pick on')")
check('G: ... ON: the stone follows the mana again', stone_of(view(sim)['spell']) == 'Soulstone' and sim.run("return WarlockStonesDB.pick") is True, view(sim)['spell'])
opts = tolua(sim.run("local o = {}; for _, x in ipairs(MageSuite.registry.WarlockStones.options) do o[#o + 1] = (x.type or '') .. ':' .. (x.label or '') end; return o"))
check('G: the page has the toggle for it', 'toggle:Choose the stone by my mana' in opts, opts)
set_option(sim, 'Choose the stone by my mana', 'false')
check('G: ... and the toggle works like the command', sim.run("return WarlockStonesDB.pick") is False)
set_option(sim, 'Choose the stone by my mana', 'true')

sim = build()
sim.run("SETMANA(4000)")
sim.run("ITEMS[9421] = 1; FIRE('BAG_UPDATE_DELAYED'); TICK()")
v = view(sim)
check('G: the Healthstone is in the bags now: one stone missing, the Soulstone is next, one mark (no gold one: nothing to add up)',
      stone_of(v['spell']) == 'Soulstone' and v['count'] == '1' and v['title'] == '1 stone missing' and len(v['ticks']) == 1 and v.get('allTick') is None, (v['spell'], v['count'], len(v['ticks']), v.get('allTick')))
check('G: ... no "All" row, no chips', v['l3'] == '' and v['need'] == '' and v['ok'] == '', (v['l3'], v['need'], v['ok']))
check('G: ... and the card was made for one', layout_problems(sim) == [], layout_problems(sim))
sim.run("ITEMS[16896] = 1; FIRE('BAG_UPDATE_DELAYED'); TICK()")
check('G: both stones in the bags: hidden', view(sim)['shown'] is False)
sim.run("ITEMS[9421] = nil; FIRE('BAG_UPDATE_DELAYED'); TICK()")
v = view(sim)
check('G: the Healthstone is used up: back, with the one that is missing', v['shown'] and stone_of(v['spell']) == 'Healthstone' and v['count'] == '1' and v['title'] == '1 stone missing', (v['shown'], v['spell'], v['title']))
check('G: one stone missing: no "All" row, no chips, no gold mark', v['l3'] == '' and v['need'] == '' and v['ok'] == '' and v.get('allTick') is None, (v['l3'], v['need'], v.get('allTick')))
check('G: ... and the small card fits', layout_problems(sim) == [], layout_problems(sim))

sim = build()
sim.run("SETMANA(2000)")
sim.run("MANA_MAX = 5000; FIRE('UNIT_MAXPOWER', 'player', 'MANA'); TICK()")
v = view(sim)
check('G: more mana at a level-up: the marks move, the numbers follow the new maximum',
      [t['x'] for t in v['ticks']] == ticks_at(v, 5000) and v['barMax'] == 5000 and v['aOk'] == 1 and v.get('allTick') == int(TOTAL / 5000 * v['barW']), ([t['x'] for t in v['ticks']], v['barMax'], v['need']))
sim.run("MANA_NOW = 1000; FIRE('UNIT_POWER_UPDATE', 'player', 'MANA'); TICK()")
check('G: ... also at the new maximum (1000 / 5000: the Healthstone, 20%)', stone_of(view(sim)['spell']) == 'Healthstone' and view(sim)['pct'] == '20%', (view(sim)['spell'], view(sim)['pct']))

sim = build()
sim.run("TICK()")
sim.run("for i = 1, 12 do FIRE('UNIT_POWER_UPDATE', 'player', 'MANA') end")
check('G: twelve power events in one moment: at most one look is waiting', sim.run("return #TIMERS") <= 1, sim.run("return #TIMERS"))
sim.run("FIRE('UNIT_POWER_UPDATE', 'player', 'ENERGY'); TICK()")
sim.run("MageSuite.registry.WarlockStones.switch.set(false); TICK()")
n0 = sim.run("return ASKS")
sim.run("for i = 1, 5 do FIRE('UNIT_POWER_UPDATE', 'player', 'MANA'); FIRE('SPELL_UPDATE_USABLE') end; TICK()")
check('G: switched OFF: mana events do nothing (the game is not asked)', sim.run("return ASKS") == n0)

sim = build()
sim.run("SETMANA(750)")
sim.run("TIPLINES = {}; GameTooltip.SetOwner = function(_, _, anchor) TIPLINES = {}; TIPANCHOR = anchor end; GameTooltip.SetText = function(_, t) TIPLINES[#TIPLINES + 1] = t end; GameTooltip.AddLine = function(_, t) TIPLINES[#TIPLINES + 1] = t end")
sim.run("WarlockStonesButton:Fire('OnEnter')")
tip = [plain(x) for x in tolua(sim.run("return TIPLINES"))]
check('G: the tooltip lists every missing stone with its cost and whether the mana pays for it, and marks the one created',
      any(l.startswith('Major Healthstone') and 'not enough mana' in l for l in tip) and any(l.startswith('Major Soulstone') and 'enough mana' in l and l.endswith('<') for l in tip)
      and any('create Major Soulstone' in l for l in tip), tip)
check('G: the tooltip says how many Soul Shards there are', any(l.startswith('Soul Shards: 5') for l in tip), tip)
check('G: the tooltip opens above the icon (the card is to its right)', sim.run("return TIPANCHOR") == 'ANCHOR_TOP', sim.run("return TIPANCHOR"))

sim = build()
sim.run("SETMANA(750)")
lines = lines_of(sim, 'debug')
check('G: /wst debug: the game\'s answer and the cost of every stone, the mana is called hidden', any('mana is hidden=true' in l for l in lines) and any(l.startswith('Healthstone') and 'spell 11730' in l and 'mana cost=900' in l and 'enough mana=no' in l for l in lines)
      and any(l.startswith('Soulstone') and 'spell 20757' in l and 'enough mana=yes' in l for l in lines), lines)
check('G: /wst debug: the best rank, the stones in the bags and the Soul Shards', any(l.startswith('Healthstone') and 'best rank=Major Healthstone' in l and 'in bags=0' in l for l in lines) and any('Soul Shards=5' in l for l in lines), lines)
check('G: /wst debug: says whether the game takes its fades', any('fades=ok' in l for l in lines), lines)
lines = lines_of(sim, '')
check('G: /wst: says what the button creates, what is missing and the Soul Shards', any('the button creates: Major Soulstone' in l for l in lines) and any('missing: Major Healthstone, Major Soulstone' in l for l in lines)
      and any(l.startswith('Soul Shards: 5') for l in lines), lines)
sim.run("USABLE = 'none'")
check('G: /wst debug: "no answer" when the game says nothing', any('enough mana=no answer' in l for l in lines_of(sim, 'debug')))

# a hidden item count (the game could hide it): no error, the stone counts as carried
sim = build()
sim.run("ITEMS_SECRET = true; FIRE('BAG_UPDATE_DELAYED'); TICK()")
check('G: a hidden item count does not raise an error and does not nag (the button hides)', view(sim)['shown'] is False)

# the other window styles load it too
for st in ('plain', 'firstclass'):
    sim = build(style=st)
    sim.run("SETMANA(750)")
    v = view(sim)
    check('G [%s]: the button works in this window style as well' % st, v['shown'] and stone_of(v['spell']) == 'Soulstone' and plain(v['l3']) == 'Next  Major Healthstone  900 mana' and v['need'] == 'NEED 150', (v['shown'], v['spell'], v['l3']))
    check('G [%s]: ... and nothing overlaps' % st, layout_problems(sim) == [], layout_problems(sim))

# ====================================================================================================== H. random play
# a long random mix of mana moves, fights, bag changes, Soul Shards, switches and changes of the game's answers: the same rules hold after every step
import random
rng = random.Random(3000)
sim = build()
bad = []
spell_in_fight = None
# what can be in the bags: the stone of the best rank, and a stone of a lower rank (kind, item id, is it the best rank)
BAGS = {'Healthstone': ('Healthstone', 9421, True), 'Minor Healthstone': ('Healthstone', 5512, False),
        'Soulstone': ('Soulstone', 16896, True), 'Lesser Soulstone': ('Soulstone', 16892, False)}
state = {'combat': False, 'on': True, 'pick': True, 'usable': 'plain', 'items': set(), 'shards': 5, 'lower': True, 'watch': {'Healthstone': True, 'Soulstone': True}}
for step in range(700):
    r = rng.random()
    what = None
    if r < 0.38:
        m = rng.choice([rng.randint(0, 4000), rng.choice([0, 299, 300, 499, 500, 699, 700, 899, 900, 1599, 1600, 4000])])
        sim.run("SETMANA(%d)" % m); what = 'mana %d' % m
    elif r < 0.48:
        state['combat'] = not state['combat']
        sim.run("COMBAT(%s); TICK()" % ('true' if state['combat'] else 'false')); what = 'combat %s' % state['combat']
        if state['combat']:
            spell_in_fight = view(sim)['spell'] if view(sim)['shown'] else None
    elif r < 0.60:
        g = rng.choice(list(BAGS))
        if g in state['items']: state['items'].discard(g); sim.run("ITEMS[%d] = nil" % BAGS[g][1])
        else: state['items'].add(g); sim.run("ITEMS[%d] = 1" % BAGS[g][1])
        sim.run("FIRE('BAG_UPDATE_DELAYED'); TICK()"); what = 'bags %s' % sorted(state['items'])
    elif r < 0.66:
        state['usable'] = rng.choice(['plain', 'plain', 'secret', 'none', 'blocked'])
        sim.run("USABLE = '%s'; FIRE('SPELL_UPDATE_USABLE'); TICK()" % state['usable']); what = 'usable %s' % state['usable']
    elif r < 0.71:
        state['on'] = not state['on']
        sim.run("MageSuite.registry.WarlockStones.switch.set(%s); TICK()" % ('true' if state['on'] else 'false')); what = 'switch %s' % state['on']
    elif r < 0.75:
        state['pick'] = not state['pick']
        sim.run("SlashCmdList.WARLOCKSTONES('pick %s'); TICK()" % ('on' if state['pick'] else 'off')); what = 'pick %s' % state['pick']
    elif r < 0.81:
        sim.run("CLICK(WarlockStonesButton)"); what = 'click'
    elif r < 0.84:
        mx = rng.choice([3000, 4000, 5000, 800])
        sim.run("MANA_MAX = %d; FIRE('UNIT_MAXPOWER', 'player', 'MANA'); TICK()" % mx); what = 'max %d' % mx
    elif r < 0.90:
        state['shards'] = rng.choice([0, 0, 1, 2, 5, 12, 'secret'])
        sim.run("SHARDS = %s; FIRE('BAG_UPDATE_DELAYED'); TICK()" % (("'secret'" if state['shards'] == 'secret' else state['shards']))); what = 'shards %s' % state['shards']
    elif r < 0.95:
        state['lower'] = not state['lower']
        sim.run("SlashCmdList.WARLOCKSTONES('lower %s'); TICK()" % ('on' if state['lower'] else 'off')); what = 'lower %s' % state['lower']
    else:
        g = rng.choice(ORDER)
        state['watch'][g] = not state['watch'][g]
        sim.run("SlashCmdList.WARLOCKSTONES('%s %s'); TICK()" % ('health' if g == 'Healthstone' else 'soul', 'on' if state['watch'][g] else 'off')); what = 'watch %s %s' % (g, state['watch'][g])
    v = view(sim)
    if violations(sim):
        bad.append((step, what, 'violation', violations(sim))); break
    carried = {g: any(k in state['items'] and (BAGS[k][2] or state['lower']) for k in BAGS if BAGS[k][0] == g) for g in ORDER}
    missing = [g for g in ORDER if not carried[g] and state['watch'][g]]
    if state['combat']:
        if v['shown'] and spell_in_fight is not None and v['spell'] != spell_in_fight and (what.startswith('mana') or what == 'click'):
            bad.append((step, what, 'spell changed in combat', spell_in_fight, v['spell'])); break
        continue
    if not state['on'] or not missing:
        if v['shown']: bad.append((step, what, 'should be hidden')); break
        continue
    if not v['shown']:
        bad.append((step, what, 'should be shown')); break
    mana = int(sim.run("return MANA_NOW"))
    noshard = state['shards'] == 0
    if noshard:
        want = missing[0]
    elif state['usable'] == 'plain' and state['pick']:
        want = expect(mana, missing)
    else:
        want = missing[0]
    if stone_of(v['spell']) != want:
        bad.append((step, what, 'stone', v['spell'], 'want', want, 'mana', mana, state)); break
    if v['count'] != str(len(missing)):
        bad.append((step, what, 'count', v['count'], len(missing))); break
    lp = layout_problems(sim)
    if lp:
        bad.append((step, what, 'layout', lp[:2], 'max', sim.run("return MANA_MAX"))); break
    if v['need'] != '' and v['ok'] != '' and v['aNeed'] == 1 and v['aOk'] == 1:
        bad.append((step, what, 'both chips visible')); break
    if noshard:
        if v['c2'] != 'NO SHARD' or not v['desat']:
            bad.append((step, what, 'no shard but', v['c2'], v['desat'])); break
    elif state['usable'] == 'plain' and state['pick'] and v['c2'] != ('READY' if COST[want] <= mana else 'NO MANA'):
        bad.append((step, what, 'chip', v['c2'], mana, want)); break
    if isinstance(state['shards'], int):
        if v['shards'] != str(state['shards']) or v['plateA'] != 1:
            bad.append((step, what, 'shard plate', v['shards'], state['shards'])); break
    elif v['shards'] != '' or v['plateA'] != 0:
        bad.append((step, what, 'a hidden shard count is shown', v['shards'])); break
check('H: 700 random steps (mana, fights, bags with stones of two ranks, Soul Shards, answers of the game, switches, clicks, max mana, watched stones, lower ranks counting or not): the stone is always the right one, the secure button and its card are never laid out in combat, nothing overlaps, never two chips, nothing errors', not bad, bad[:1])

# the events it listens to
sim = build()
check('G: it listens to the mana, the "usable" events of the game, the bags and the end of combat', all(sim.run("return LISTENS('%s')" % e) is True for e in ('UNIT_POWER_UPDATE', 'UNIT_MAXPOWER', 'SPELL_UPDATE_USABLE', 'ACTIONBAR_UPDATE_USABLE', 'PLAYER_REGEN_ENABLED', 'BAG_UPDATE_DELAYED')))
sim.run("USABLE = 'none'; MANA_NOW = 100; FIRE('ACTIONBAR_UPDATE_USABLE'); TICK()")
check('G: the older "usable" event also makes it look again', view(sim)['aShade'] == 0.55 and view(sim)['iconNeed'] == '800', (view(sim)['aShade'], view(sim)['iconNeed']))

# ====================================================================================================== I. the game does not take a hidden number as the alpha of a frame
for flag in ('ALPHA_IGNORES_SECRET', 'ALPHA_ERRORS_ON_SECRET'):
    sim = build(world_extra="%s = true" % flag)
    sim.run("SETMANA(2000)")
    v = view(sim)
    check('I [%s]: the game answers plainly: the stone and the chip READY are right, no error' % flag, stone_of(v['spell']) == 'Healthstone' and v['c2'] == 'READY', (v['spell'], v['c2']))
    check('I [%s]: row 3 keeps its label (All 2, 1600 mana) and shows NO chip: neither the red nor the green one (a chip that might lie is not shown)' % flag,
          plain(v['l3']) == 'All 2  1600 mana' and v['need'] == '' and v['ok'] == '' and v['aNeed'] == 0 and v['aOk'] == 0, v)
    check('I [%s]: the gold mark on the bar still says where both lie' % flag, v.get('allTick') == int(TOTAL / 4000 * v['barW']), v.get('allTick'))
    bad = []
    for m in (0, 120, 299, 300, 750, 899, 900, 1599, 1600, 4000):
        sim.run("SETMANA(%d)" % m)
        v = view(sim)
        g = stone_of(v['spell'])
        if g != expect(m): bad.append((m, 'stone', g))
        if v['aNeed'] == 1 and v['aOk'] == 1: bad.append((m, 'both chips'))
        if v['aNeed'] and v['need'] != '' and not plain(v['l3']).startswith('Next'): bad.append((m, 'a chip without the game', v['need']))
        if (COST[g] > m) and v['iconNeed'] != str(COST[g] - m): bad.append((m, 'icon number', v['iconNeed']))
        lp = layout_problems(sim)
        if lp: bad.append((m, lp[:2]))
    check('I [%s]: at every mana the stone is right, the icon shows the missing mana (a text, no fade needed), no chip lies, nothing overlaps' % flag, not bad, bad[:3])
    lines = lines_of(sim, 'debug')
    check('I [%s]: /wst debug names it (fades=ignored by the game)' % flag, any('fades=ignored' in l for l in lines), lines[:1])
    check('I [%s]: nothing was laid out in combat, no widget method missing' % flag, violations(sim) == [] and not sim.missing())

# the game gives no answer about the spell AND takes no fades: the plain card (the cost in the icon, the chip MANA ?, no dark layer, no fading number)
sim = build(world_extra="ALPHA_IGNORES_SECRET = true; USABLE = 'none'")
bad = []
for m in (0, 400, 899, 900, 2000, 4000):
    sim.run("SETMANA(%d)" % m)
    v = view(sim)
    if not (v['iconNeed'] == '900' and v['aIcon'] == 1 and v['aShade'] == 0 and v['c2'] == 'MANA ?' and stone_of(v['spell']) == 'Healthstone'): bad.append((m, v['iconNeed'], v['aIcon'], v['aShade'], v['c2']))
    if v['need'] != '' or v['ok'] != '': bad.append((m, 'chips'))
    if layout_problems(sim): bad.append((m, layout_problems(sim)[:2]))
check('I: no answer and no fades: the cost in the icon at full strength, no dark layer, the chip says MANA ?, no chips, nothing overlaps', not bad, bad[:3])

# it looks again later: a passing state of the game does not switch the fades off for good
sim = build(world_extra="ALPHA_IGNORES_SECRET = true")
sim.run("SETMANA(1200)")
check('I: (while the game ignores hidden alphas there is no chip)', view(sim)['aNeed'] == 0 and view(sim)['aOk'] == 0 and view(sim)['need'] == '')
sim.run("ALPHA_IGNORES_SECRET = false; FIRE('BAG_UPDATE_DELAYED'); TICK()")
v = view(sim)
check('I: ... the game takes them again: the next look at the bags finds that out and the chips come back (one at a time)', v['need'] == 'NEED 400' and v['aNeed'] == 1 and v['aOk'] == 0, v)

# the "next stone" chip, with fades taken away in the middle of play
sim = build()
sim.run("SETMANA(750)")
check('I: (the chip NEED 150 shows while the fades work)', view(sim)['need'] == 'NEED 150' and view(sim)['aNeed'] == 1)
sim.run("ALPHA_IGNORES_SECRET = true; SETMANA(760)")
v = view(sim)
check('I: ... the fades stop working in the middle: the card is redrawn without the chip, the label stays, nothing overlaps', v['need'] == '' and plain(v['l3']) == 'Next  Major Healthstone  900 mana' and layout_problems(sim) == [], (v['need'], v['l3']))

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
# the widest chip of row 2 is NO SHARD: with the longest label of that row it still fits next to it
sim = build(world_extra="SHARDS = 0")
R = rects(sim)
c2 = [t for t in R['texts'] if t['name'] == 'c2'][0]
l2 = [t for t in R['texts'] if t['name'] == 'l2'][0]
check('J: row 2 with the chip NO SHARD: the label and the chip keep their room', c2['l'] - l2['r'] >= 7.5 and layout_problems(sim) == [], (l2['r'], c2['l'], layout_problems(sim)))

# J2: long numbers (a character with a lot of mana): the card makes room for them
big = build(world_extra="COST[11730] = 24700; COST[20757] = 18500; MANA_MAX = 99000; MANA_NOW = 60000")
big.run("FIRE('BAG_UPDATE_DELAYED'); TICK()")
bad = []
for m in (0, 4000, 18499, 24000, 24700, 60000, 98999):
    big.run("SETMANA(%d)" % m)
    lp = layout_problems(big)
    if lp: bad.append((m, lp[:2]))
check('J: five-digit costs and mana (99000 maximum): the card is wider and still nothing overlaps', not bad, bad[:2])
big.run("SETMANA(4000)")
check('J: ... and the chip says the long number whole (NEED 39200)', view(big)['need'] == 'NEED 39200' and layout_problems(big) == [], (view(big)['need'], layout_problems(big)))

# J3: "OVER MAX": the total is more than all the mana there can ever be
sim = build(world_extra="MANA_MAX = 1500; MANA_NOW = 1000")
sim.run("FIRE('BAG_UPDATE_DELAYED'); TICK()")
v = view(sim)
check('J: both cost 1600 but there is 1500 mana at most: row 3 says OVER MAX (amber), no OK chip, no gold mark', v['need'] == 'OVER MAX' and v['aNeed'] == 1 and v['ok'] == '' and v.get('allTick') is None, (v['need'], v['aNeed'], v['ok'], v.get('allTick')))
sim = build(world_extra="MANA_MAX = 800; MANA_NOW = 750")
sim.run("FIRE('BAG_UPDATE_DELAYED'); TICK()")
v = view(sim)
check('J: the Healthstone (900) is more than the 800 mana there is: "Next  Major Healthstone" says OVER MAX instead of a NEED chip', stone_of(v['spell']) == 'Soulstone' and plain(v['l3']) == 'Next  Major Healthstone  900 mana' and v['need'] == 'OVER MAX', (v['spell'], v['l3'], v['need']))
check('J: ... nothing overlaps there either', layout_problems(sim) == [], layout_problems(sim))
sim = build(world_extra="ALPHA_IGNORES_SECRET = true; MANA_MAX = 1500; MANA_NOW = 1000")
sim.run("FIRE('BAG_UPDATE_DELAYED'); TICK()")
check('J: OVER MAX is plain: it shows even when the game takes no fades', view(sim)['need'] == 'OVER MAX' and view(sim)['aNeed'] == 1, view(sim))

# J4: "Show mana needed" off: only the title, no bar, no rows
sim = build()
sim.run("SETMANA(750)")
full = card_rect(sim)
set_option(sim, 'Show mana needed', 'false')
v = view(sim); R = rects(sim)
check('J: "Show mana needed" OFF: the card holds the title only, no bar, no rows, no number in the icon',
      [t['name'] for t in R['texts'] if t['name'] not in ('count', 'shards')] == ['title'] and v['barShown'] is False and v['title'] == '2 stones missing' and v['iconNeed'] == '' and not v['ticks'] and v.get('allTick') is None, (R['texts'], v))
check('J: ... the card is smaller and nothing overlaps', card_rect(sim) != full and (card_rect(sim)[2] - card_rect(sim)[0]) < (full[2] - full[0]) and layout_problems(sim) == [], (card_rect(sim), full, layout_problems(sim)))
title = [t for t in R['texts'] if t['name'] == 'title'][0]
check('J: ... the title is in the middle of the icon\'s height', abs(((title['t'] + title['b']) / 2) - ((R['icon'][1] + R['icon'][3]) / 2)) < 1.5, (title, R['icon']))
check('J: ... the Soul Shard plate stays (it is part of the icon, not of the mana rows)', v['shards'] == '5' and v['plateA'] == 1, (v['shards'], v['plateA']))
set_option(sim, 'Show mana needed', 'true')
v = view(sim)
check('J: ... ON again: everything is back, the same card as before', card_rect(sim) == full and v['barShown'] and v['need'] == 'NEED 150' and layout_problems(sim) == [], (card_rect(sim), full, v['need']))

# J5: curves with two points at least (a curve with one point is not known to work in the game)
sim = build()
for mx in (4000, 800, 300, 2000, 99000):
    for m in (0, 250, 700, 1500):
        sim.run("MANA_MAX = %d; SETMANA(%d); FIRE('UNIT_MAXPOWER', 'player', 'MANA'); TICK()" % (mx, m))
sim2 = build(world_extra="COST[11730] = nil")                 # a stone whose cost the game does not give
sim2.run("SETMANA(2000)")
check('J: every curve the card ever made has two points or more (also costs of 0, costs above the maximum mana)',
      sim.run("return CURVE_MIN_POINTS()") >= 2 and sim2.run("return CURVE_MIN_POINTS()") >= 2, (sim.run("return CURVE_MIN_POINTS()"), sim2.run("return CURVE_MIN_POINTS()")))
v = view(sim2)
check('J: a stone with an unknown cost: the label says so, nothing errors', plain(v['l2']) == 'Major Healthstone  cost unknown', (v['l2'], v['l3']))
check('J: ... (the card fits it)', layout_problems(sim2) == [], layout_problems(sim2))

# J6: frame levels: the parts that the game fades have a level of their own, above the button and above each other; no two drawn frames share a level
sim = build()
sim.run("SETMANA(750)")
lv = tolua(sim.run("local b, g = WarlockStonesButton, WarlockStonesButton.gates; return { b:GetFrameLevel(), g.ring:GetFrameLevel(), g.shade:GetFrameLevel(), g.icon:GetFrameLevel(), g.need:GetFrameLevel(), g.ok:GetFrameLevel() }"))
check('J: the ring, the dark layer, the icon number and the two chips each have their own level above the button', all(lv[i] < lv[i + 1] for i in range(len(lv) - 1)), lv)
items, ties = sim.dump()
check('J: no two drawn frames lie on each other at the same level (the dump finds no tie)', ties == [], ties)
check('J: the mana bar and the gate frames are children of the button (they move with it)',
      tolua(sim.run("local n = 0; for _, k in ipairs(WarlockStonesButton._kids) do n = n + 1 end; return n")) >= 6)

# J7: the dragged button keeps its card (the card hangs on the button) and the clamp reaches the whole card
sim = build()
clamp = tolua(sim.run("return WarlockStonesButton._clamp"))
check('J: the screen clamp includes the whole card (not only the icon)', clamp is not None and clamp[0] < 0 and clamp[1] > 100 and clamp[2] > 0 and clamp[3] < 0, clamp)

# J8: the Soul Shard plate in the icon's bottom left corner, the count in the top right corner, the missing mana between them
sim = build()
bad = []
for m in (0, 120, 699, 800, 2000):
    sim.run("SETMANA(%d)" % m)
    R = rects(sim)
    R['shardOn'] = True
    icon, sp, cp = R['icon'], R['shardPlate'], R['countPlate']
    if not (abs(sp[0] - (icon[0] + 2)) < 0.6 and abs(sp[3] - (icon[3] - 2)) < 0.6): bad.append((m, 'shard plate not in the bottom left corner', sp, icon))
    if not (abs(cp[2] - (icon[2] - 2)) < 0.6 and abs(cp[1] - (icon[1] + 2)) < 0.6): bad.append((m, 'count plate not in the top right corner', cp, icon))
    for t in R['texts']:
        if t['name'] == 'iconNeed' and meet((t['l'], t['t'], t['r'], t['b']), sp): bad.append((m, 'the missing mana lies on the Soul Shard plate', t, sp))
check('J: the plates sit in two corners of the icon; the missing mana in the icon never lies on the Soul Shard plate', not bad, bad[:2])
# the missing mana against the count plate: how much of it is covered at the widest (five digits)
big = build(world_extra="COST[11730] = 24700; COST[20757] = 18500; MANA_MAX = 99000; MANA_NOW = 100")
big.run("FIRE('BAG_UPDATE_DELAYED'); TICK()")
R = rects(big)
t = [x for x in R['texts'] if x['name'] == 'iconNeed']
check('J: five digits of missing mana still fit in the icon and stay off the Soul Shard plate', t and not meet((t[0]['l'], t[0]['t'], t[0]['r'], t[0]['b']), R['shardPlate']) and layout_problems(big) == [], (t, R['shardPlate'], layout_problems(big)))

# ====================================================================================================== K. what is new next to Mana Gems
# K1: ranks. The button casts the spell by its name (the game takes the highest rank you know); the card names the stone of the best rank you know
sim = build(world_extra="KNOWN = { [6202] = true, [20752] = true }")           # only Lesser Healthstone and Lesser Soulstone (the lower ranks)
sim.run("FIRE('SPELLS_CHANGED'); TICK()")
v = view(sim)
check('K: a warlock who knows only the lower ranks: the card names those stones and their costs', plain(v['l2']) == 'Lesser Healthstone  300 mana' and v['spell'] == 'Create Healthstone' and v['icon'] == 'Interface\\Icons\\stone6202', (v['l2'], v['spell'], v['icon']))
sim.run("SETMANA(250)"); v = view(sim)
check('K: ... the Soulstone at that rank costs 300 too: the first one is created', stone_of(v['spell']) == 'Healthstone' and v['c2'] == 'NO MANA' and v['iconNeed'] == '50', (v['spell'], v['c2'], v['iconNeed']))
sim = build(world_extra="KNOWN = { [11730] = true, [6201] = true }")         # the best Healthstone and no Soulstone at all (below level 18)
v = view(sim)
check('K: only the Healthstone is known (no Soulstone yet): one stone missing, no Soulstone anywhere on the card', v['count'] == '1' and v['title'] == '1 stone missing' and 'Soulstone' not in json.dumps(v), (v['count'], v['title']))
sim = build(world_extra="KNOWN = {}")
check('K: no stone spell known at all: nothing to show, the button stays hidden', view(sim)['shown'] is False)
sim.run("KNOWN[6201] = true; FIRE('SPELLS_CHANGED'); TICK()")
v = view(sim)
check('K: ... the first stone spell is learned (a level-up): the button comes up with its name', v['shown'] and plain(v['l2']) == 'Minor Healthstone  100 mana' and v['count'] == '1', (v['shown'], v['l2'], v['count']))
sim.run("KNOWN[20757] = true; FIRE('PLAYER_LEVEL_UP'); TICK()")
check('K: ... and so is the Soulstone: the card follows', view(sim)['count'] == '2', view(sim)['count'])
# a client that numbers the ranks differently: the spell is found by its name
sim = build(world_extra="KNOWN = { [99001] = true, [99002] = true }; NAMES[99001] = 'Create Healthstone'; NAMES[99002] = 'Create Soulstone'; COST[99001] = 400; COST[99002] = 350")
v = view(sim)
check('K: spell ids the addon does not know: it finds the spell by name, the card says "Healthstone" and its cost', v['shown'] and plain(v['l2']) == 'Healthstone  400 mana' and v['spell'] == 'Create Healthstone' and v['count'] == '2', (v['shown'], v['l2'], v['spell']))
# a translated client: the button casts the name the game gives
sim = build(world_extra="LOCALIZED = { [11730] = 'Gesundheitsstein herstellen', [20757] = 'Seelenstein herstellen' }")
v = view(sim)
check('K: a translated client: the button casts the game\'s own name for the spell', v['spell'] == 'Gesundheitsstein herstellen', v['spell'])
sim.run("ITEMS[9421] = 1; FIRE('BAG_UPDATE_DELAYED'); TICK()")
check('K: ... and the other spell too', view(sim)['spell'] == 'Seelenstein herstellen', view(sim)['spell'])

# K2: a stone of any rank in the bags counts (the addon asks for a new one when it is used up, not at every level-up)
cases = [('Minor Healthstone', 5512, 'Healthstone'), ('Improved Healthstone of a lower rank', 19005, 'Healthstone'), ('Improved Major Healthstone', 19013, 'Healthstone'),
         ('Greater Healthstone', 5510, 'Healthstone'), ('Lesser Soulstone', 16892, 'Soulstone'), ('Minor Soulstone', 5232, 'Soulstone'), ('Soulstone', 16893, 'Soulstone')]
for label, iid, kind in cases:
    sim = build()
    sim.run("ITEMS[%d] = 1; FIRE('BAG_UPDATE_DELAYED'); TICK()" % iid)
    v = view(sim)
    other = [g for g in ORDER if g != kind][0]
    check('K: %s in the bags counts as the %s: only the %s is missing' % (label, kind, other), v['shown'] and v['count'] == '1' and stone_of(v['spell']) == other, (v['shown'], v['count'], v['spell']))
sim = build()
sim.run("NAMED['Major Healthstone'] = 1; NAMED['Minor Soulstone'] = 1; FIRE('BAG_UPDATE_DELAYED'); TICK()")
check('K: a stone the addon knows by name only (an id it does not list) counts too', view(sim)['shown'] is False, view(sim))
sim = build()
sim.run("ITEMS[%d] = 4; FIRE('BAG_UPDATE_DELAYED'); TICK()" % SHARD)
v = view(sim)
check('K: Soul Shards in the bags are not stones: both are still missing', v['count'] == '2', v['count'])
sim = build()
sim.run("ITEMS[9421] = 1; ITEMS[5512] = 1; FIRE('BAG_UPDATE_DELAYED'); TICK()")
check('K: two Healthstones do not hide the Soulstone', view(sim)['count'] == '1' and stone_of(view(sim)['spell']) == 'Soulstone')

# K2b: "A lower rank counts too" (on by default); off: only the stone of the highest rank you know counts
sim = build()
sim.run("ITEMS[5512] = 1; ITEMS[16892] = 1; FIRE('BAG_UPDATE_DELAYED'); TICK()")
check('K: a Minor Healthstone and a Lesser Soulstone in the bags, "A lower rank counts too" on (the default): nothing is missing, the button hides', view(sim)['shown'] is False)
sim.run("SlashCmdList.WARLOCKSTONES('lower off'); TICK()")
v = view(sim)
check('K: /wst lower off: only stones of the highest rank count: both are missing again and the card names the Major stones',
      v['shown'] and v['count'] == '2' and plain(v['l2']) == 'Major Healthstone  900 mana' and sim.run("return WarlockStonesDB.lower") is False, (v['shown'], v['count'], v['l2']))
sim.run("ITEMS[19013] = 1; FIRE('BAG_UPDATE_DELAYED'); TICK()")
v = view(sim)
check('K: ... the Improved version of the Major Healthstone counts as the stone of the highest rank', v['count'] == '1' and stone_of(v['spell']) == 'Soulstone', (v['count'], v['spell']))
sim.run("ITEMS[19013] = nil; ITEMS[9421] = 1; ITEMS[16896] = 1; FIRE('BAG_UPDATE_DELAYED'); TICK()")
check('K: ... the Major stones themselves count: nothing missing, hidden', view(sim)['shown'] is False)
sim.run("ITEMS[9421] = nil; ITEMS[16896] = nil; NAMED['Major Healthstone'] = 1; FIRE('BAG_UPDATE_DELAYED'); TICK()")
v = view(sim)
check('K: ... a Major Healthstone found by its name counts; the lower ranks still do not (the Soulstone is missing)', v['count'] == '1' and stone_of(v['spell']) == 'Soulstone', (v['count'], v['spell']))
sim.run("SlashCmdList.WARLOCKSTONES('lower on'); TICK()")
check('K: /wst lower on: a lower rank counts again: hidden', view(sim)['shown'] is False)
check('K: the page toggle "A lower rank counts too" shows the state and sets it like the command',
      sim.run("local r; for _, o in ipairs(MageSuite.registry.WarlockStones.options) do if o.label == 'A lower rank counts too' then r = o.get() end end; return r") is True)
set_option(sim, 'A lower rank counts too', 'false')
check('K: ... off: saved, and the button follows', sim.run("return WarlockStonesDB.lower") is False and view(sim)['count'] == '1', (view(sim)['shown'], view(sim)['count']))
lines = lines_of(sim, 'debug')
check('K: /wst debug counts the stones the way the option says (the Healthstone of the best rank: 1, the Soulstone: 0)', any(l.startswith('Healthstone') and 'in bags=1' in l for l in lines) and any(l.startswith('Soulstone') and 'in bags=0' in l for l in lines), lines)
# only the lower ranks are known: the "highest rank you know" is that one
sim = build(world_extra="KNOWN = { [6202] = true, [6201] = true, [20752] = true }")
sim.run("SlashCmdList.WARLOCKSTONES('lower off'); ITEMS[5511] = 1; ITEMS[5232] = 1; FIRE('BAG_UPDATE_DELAYED'); TICK()")
v = view(sim)
check('K: lower off, you know up to Lesser: a Lesser Healthstone counts, a Minor Soulstone does not (the Lesser Soulstone is the highest rank you know)', v['count'] == '1' and stone_of(v['spell']) == 'Soulstone' and plain(v['l2']) == 'Lesser Soulstone  300 mana', (v['count'], v['spell'], v['l2']))
# a level-up brings a new rank
sim = build(world_extra="KNOWN = { [6202] = true, [20752] = true }")
sim.run("ITEMS[5511] = 1; ITEMS[16892] = 1; FIRE('BAG_UPDATE_DELAYED'); TICK()")
check('K: Lesser stones in the bags and Lesser the highest rank: nothing is missing', view(sim)['shown'] is False)
sim.run("KNOWN[11730] = true; KNOWN[20757] = true; FIRE('PLAYER_LEVEL_UP'); TICK()")
check('K: a level-up teaches the Major ranks: with "A lower rank counts too" the button stays hidden (no new shard spent without asking)', view(sim)['shown'] is False)
sim.run("SlashCmdList.WARLOCKSTONES('lower off'); TICK()")
v = view(sim)
check('K: ... with it off the button asks for the Major stones', v['shown'] and v['count'] == '2' and plain(v['l2']) == 'Major Healthstone  900 mana', (v['shown'], v['count'], v['l2']))
# switched in combat: it waits for the end of combat
sim = build()
sim.run("ITEMS[5512] = 1; ITEMS[16892] = 1; FIRE('BAG_UPDATE_DELAYED'); TICK(); COMBAT(true); SlashCmdList.WARLOCKSTONES('lower off'); TICK()")
check('K: the option switched in combat: nothing is touched until combat ends', violations(sim) == [] and view(sim)['shown'] is False, (violations(sim), view(sim)['shown']))
sim.run("COMBAT(false); TICK()")
check('K: ... then the button asks for both', view(sim)['shown'] and view(sim)['count'] == '2' and violations(sim) == [], (view(sim)['shown'], view(sim)['count']))

# K3: Soul Shards
sim = build(world_extra="SHARDS = 0")
sim.run("SETMANA(2000)")
v = view(sim)
check('K: no Soul Shard: the chip says NO SHARD, the icon is grey, the border and the ring are red, whatever the mana (2000 pays for both)',
      v['c2'] == 'NO SHARD' and same(v['c2col'], pink(sim)) and v['desat'] and same(v['border'], pink(sim)) and same(v['ringCol'], pink(sim)), v)
check('K: ... the button still holds the first missing stone, no number in the icon, no chip of the game', v['spell'] == 'Create Healthstone' and v['iconNeed'] == '' and v['need'] == '' and v['ok'] == '' and v['aNeed'] == 0, (v['spell'], v['iconNeed'], v['need']))
check('K: ... the plate shows 0 in the warning colour (the same red as the chip)', v['shards'] == '0' and v['plateA'] == 1 and same(v['shardsCol'], pink(sim)), (v['shards'], v['shardsCol']))
check('K: ... the rows still say what the stone costs and what both cost', plain(v['l2']) == 'Major Healthstone  900 mana' and plain(v['l3']) == 'All 2  1600 mana', (v['l2'], v['l3']))
bad = []
for m in (0, 300, 800, 1000, 4000):
    sim.run("SETMANA(%d)" % m)
    v = view(sim)
    if v['c2'] != 'NO SHARD' or v['spell'] != 'Create Healthstone': bad.append((m, v['c2'], v['spell']))
    if layout_problems(sim): bad.append((m, layout_problems(sim)[:2]))
check('K: ... at every mana the first stone and NO SHARD (the mana is not the problem), nothing overlaps', not bad, bad[:3])
sim.run("SHARDS = 2; FIRE('BAG_UPDATE_DELAYED'); TICK(); SETMANA(2000)")
v = view(sim)
check('K: two Soul Shards arrive: READY, in colour, green, the plate says 2 in the shard colour (one for each stone)', v['c2'] == 'READY' and not v['desat'] and same(v['border'], mint(sim)) and v['shards'] == '2' and same(v['shardsCol'], [0.78, 0.62, 1]), (v['c2'], v['shards'], v['shardsCol']))
sim.run("SHARDS = 1; FIRE('BAG_UPDATE_DELAYED'); TICK()")
v = view(sim)
check('K: one Soul Shard for two missing stones: still READY, the plate is amber', v['c2'] == 'READY' and v['shards'] == '1' and same(v['shardsCol'], [1, 0.7, 0.2]), (v['c2'], v['shards'], v['shardsCol']))
sim.run("ITEMS[9421] = 1; FIRE('BAG_UPDATE_DELAYED'); TICK()")
v = view(sim)
check('K: ... one stone missing and one shard: enough again, the plate is in the shard colour', v['shards'] == '1' and same(v['shardsCol'], [0.78, 0.62, 1]), (v['shards'], v['shardsCol']))
sim.run("SHARDS = 120; FIRE('BAG_UPDATE_DELAYED'); TICK()")
check('K: a big stack of shards: the plate says 99 at most (it never grows)', view(sim)['shards'] == '99' and layout_problems(sim) == [], (view(sim)['shards'], layout_problems(sim)))
# the shard count is hidden by the game: no plate, no NO SHARD, nothing errors
sim = build(world_extra="SHARDS = 'secret'")
v = view(sim)
check('K: a hidden Soul Shard count: no plate and no number, the card works as before', v['shards'] == '' and v['plateA'] == 0 and v['c2'] == 'READY' and stone_of(v['spell']) == 'Healthstone', (v['shards'], v['plateA'], v['c2']))
# the game says the spell is usable although the bags show no shard (a shard in a bag the count does not reach): the game's answer wins
sim = build(world_extra="SHARDS = 0; C_Spell.IsSpellUsable = function(id) local short = MANA_NOW < (COST[id] or 0); return not short, short end")
v = view(sim)
check('K: no shard in the bags but the game says the spell is usable: the game is right (READY, no NO SHARD), the plate still shows 0', v['c2'] == 'READY' and not v['desat'] and v['shards'] == '0', (v['c2'], v['shards']))
sim.run("SETMANA(100)"); v = view(sim)
check('K: ... with the mana short as well, the empty bags win: nothing can be made without a shard (NO SHARD)', v['c2'] == 'NO SHARD', v['c2'])
# the choice with "choose by my mana" off and no shard
sim = build(world_extra="SHARDS = 0")
sim.run("SlashCmdList.WARLOCKSTONES('pick off'); SETMANA(800)")
check('K: "choose by my mana" OFF and no shard: NO SHARD, the first missing stone', view(sim)['c2'] == 'NO SHARD' and view(sim)['spell'] == 'Create Healthstone')
# the tooltip names the shards
sim = build(world_extra="SHARDS = 0")
sim.run("TIPLINES = {}; GameTooltip.SetOwner = function(_, _, anchor) TIPLINES = {} end; GameTooltip.SetText = function(_, t) TIPLINES[#TIPLINES + 1] = t end; GameTooltip.AddLine = function(_, t) TIPLINES[#TIPLINES + 1] = t end")
sim.run("WarlockStonesButton:Fire('OnEnter')")
tip = [plain(x) for x in tolua(sim.run("return TIPLINES"))]
check('K: the tooltip says "Soul Shards: 0" when there is none', any(l.startswith('Soul Shards: 0') for l in tip), tip)
lines = lines_of(sim, 'debug')
check('K: /wst debug says "Soul Shards=0"', any('Soul Shards=0' in l for l in lines), lines)

# K4: watching one stone only
sim = build()
sim.run("SETMANA(2000); SlashCmdList.WARLOCKSTONES('soul off')")
v = view(sim)
check('K: /wst soul off: only the Healthstone is watched: one stone missing, the Soulstone is nowhere on the card', v['count'] == '1' and v['title'] == '1 stone missing' and 'Soulstone' not in json.dumps(v) and sim.run("return WarlockStonesDB.watchSoul") is False, (v['count'], v['title']))
sim.run("ITEMS[9421] = 1; FIRE('BAG_UPDATE_DELAYED'); TICK()")
check('K: ... the Healthstone is in the bags: nothing to ask for, the button hides (the missing Soulstone is not watched)', view(sim)['shown'] is False)
sim.run("SlashCmdList.WARLOCKSTONES('soul on')")
v = view(sim)
check('K: /wst soul on: the Soulstone is missed again and the button is back', v['shown'] and stone_of(v['spell']) == 'Soulstone' and v['count'] == '1', (v['shown'], v['spell']))
sim.run("SlashCmdList.WARLOCKSTONES('health off'); SlashCmdList.WARLOCKSTONES('soul off')")
check('K: both off: nothing is watched, the button hides', view(sim)['shown'] is False)
sim.run("SlashCmdList.WARLOCKSTONES('soul on')")
check('K: ... the Soulstone on again: back', view(sim)['shown'] and stone_of(view(sim)['spell']) == 'Soulstone')
sim = build()
set_option(sim, 'Watch the Healthstone', 'false')
v = view(sim)
check('K: the page toggle "Watch the Healthstone" does the same as the command', v['count'] == '1' and stone_of(v['spell']) == 'Soulstone' and sim.run("return WarlockStonesDB.watchHealth") is False, (v['count'], v['spell']))
check('K: ... the page toggles show the state they are in', sim.run("local r; for _, o in ipairs(MageSuite.registry.WarlockStones.options) do if o.label == 'Watch the Healthstone' then r = o.get() end end; return r") is False
      and sim.run("local r; for _, o in ipairs(MageSuite.registry.WarlockStones.options) do if o.label == 'Watch the Soulstone' then r = o.get() end end; return r") is True)
# switched in combat: it waits for the end of combat
sim = build()
sim.run("SETMANA(2000); COMBAT(true); SlashCmdList.WARLOCKSTONES('health off'); TICK()")
check('K: a stone switched off in combat: nothing is touched, the card is unchanged', violations(sim) == [] and view(sim)['count'] == '2', (violations(sim), view(sim)['count']))
sim.run("COMBAT(false); TICK()")
v = view(sim)
check('K: ... when combat ends the Soulstone alone is watched', v['count'] == '1' and stone_of(v['spell']) == 'Soulstone' and violations(sim) == [], (v['count'], v['spell'], violations(sim)))
# the lines of /wst on|off
lines = lines_of(sim, 'health maybe')
check('K: /wst health with a word it does not know does not change anything and shows the help', sim.run("return WarlockStonesDB.watchHealth") is False and any('/wst health on | off' in l for l in lines), lines[:2])

# K5: warlocks only
for klass in ('MAGE', 'PRIEST', 'ROGUE'):
    sim = build(klass=klass)
    gone = sim.run("local n = 0; for _, f in ipairs(ALL) do if f._name and tostring(f._name):find('WarlockStones') then n = n + 1 end end; return n")
    check('K [%s]: another class: no button, no frame, no command, not listed in the suite, nothing saved' % klass,
          sim.run("return WarlockStonesButton == nil and SlashCmdList.WARLOCKSTONES == nil and MageSuite.registry.WarlockStones == nil and WarlockStonesDB == nil") is True and gone == 0, gone)
    check('K [%s]: ... but the key binding texts are defined (the key binding screen lists them for every class)' % klass,
          sim.run("return BINDING_HEADER_WARLOCKSTONES == 'Warlock Stones' and _G['BINDING_NAME_CLICK WarlockStonesButton:LeftButton'] ~= nil") is True)
sim = build()
check('K: a warlock: the button, the command (/wst and /stones) and the suite page exist',
      sim.run("return WarlockStonesButton ~= nil and SlashCmdList.WARLOCKSTONES ~= nil and SLASH_WARLOCKSTONES1 == '/wst' and SLASH_WARLOCKSTONES2 == '/stones' and MageSuite.registry.WarlockStones ~= nil") is True)

# K6: the suite page
reg = tolua(sim.run("local r = MageSuite.registry.WarlockStones; return { title = r.title, short = r.shortTitle, icon = r.icon, sw = r.switch.label, notes = r.notes, cmds = r.commands }"))
check('K: the suite page: title, icon, switch, notes and commands', reg['title'] == 'Warlock Stones' and reg['icon'] == 'Interface\\Icons\\INV_Stone_04' and reg['sw'] == 'Stone button'
      and 'Soul Shard' in reg['notes'] and any(c.startswith('/wst') for c in reg['cmds']), reg)
types = tolua(sim.run("local o = {}; for _, x in ipairs(MageSuite.registry.WarlockStones.options) do o[#o + 1] = (x.type or '') .. ':' .. (x.label or '') end; return o"))
check('K: the page has the toggles for both stones, the mana toggles, the size stepper and the two buttons',
      all(x in types for x in ('toggle:Watch the Healthstone', 'toggle:Watch the Soulstone', 'toggle:Show mana needed', 'stepper:Button size', 'button:Reset position', 'button:Check bags now')), types)
sim.run("for _, o in ipairs(MageSuite.registry.WarlockStones.options) do if o.label == 'Button size' then o.set(150) end end")
check('K: the size stepper sets the scale (150%)', sim.run("return WarlockStonesDB.scale") == 1.5 and sim.run("return WarlockStonesButton:GetScale()") == 1.5, (sim.run("return WarlockStonesDB.scale"),))
sim.run("MageSuite.registry.WarlockStones.switch.set(false)")
check('K: the switch OFF hides the button and clears its spell: the key has nothing to press', view(sim)['shown'] is False and view(sim).get('type') is None, (view(sim)['shown'], view(sim).get('type')))
sim.run("CHAT = {}; CLICK(WarlockStonesButton); WarlockStonesButton:Fire('PostClick')")
check('K: ... a press says it is switched off', any('switched off' in plain(x) for x in chat(sim)), chat(sim))
sim.run("MageSuite.registry.WarlockStones.switch.set(true)")
check('K: ... ON again: it is back', view(sim)['shown'] and view(sim)['type'] == 'spell')

# K7: the key binding and the .toc
xml = open(ROOT + '/WarlockStones/Bindings.xml', encoding='utf-8').read()
check('K: Bindings.xml: one binding that clicks the button, under its own header', 'name="CLICK WarlockStonesButton:LeftButton"' in xml and 'header="WARLOCKSTONES"' in xml, xml)
toc = open(ROOT + '/WarlockStones/WarlockStones.toc', encoding='utf-8').read()
check('K: the .toc: interface, saved variables, the suite group, the file; nothing about an author', '## Interface: 16001' in toc and '## SavedVariables: WarlockStonesDB' in toc and '## Group: MageSuite' in toc
      and 'WarlockStones.lua' in toc and 'Author' not in toc and '## OptionalDeps: MageSuite' in toc, toc)

# K8: the saved variables hold settings only (no name of a character, a realm or an account)
sim = build()
sim.run("SlashCmdList.WARLOCKSTONES('pick off'); SlashCmdList.WARLOCKSTONES('health off'); SlashCmdList.WARLOCKSTONES('scale 1.3'); WarlockStonesButton:Fire('OnDragStop')")
keys = sorted(tolua(sim.run("local k = {}; for key in pairs(WarlockStonesDB) do k[#k + 1] = key end; return k")))
allowed = {'enabled', 'pick', 'showMana', 'scale', 'pos', 'watchHealth', 'watchSoul', 'lower'}
check('K: the saved variables hold settings only', set(keys) <= allowed and 'pick' in keys and 'watchHealth' in keys and 'scale' in keys, keys)
dump = json.dumps(tolua(sim.run("return WarlockStonesDB")), default=str)
player = sim.run("return UnitName('player')")
check('K: ... and no name: nothing of the player, the realm or the machine is in there', not (player and player in dump) and not re.search(r'Warlock\b|Mage\b|-[A-Z][a-z]+|Users|home', dump), dump)

print('\n%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
