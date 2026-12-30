import sys
"""Mage Trade: the water and food buttons next to the trade window and the list that opens beside them (pick which water or food to trade).

  A. the buttons as before: the best water and food, counts, "Water 1/3", right-click still conjures, nothing is built until the mouse comes
  B. hover: the list opens to the right of the button, with every type in the bags, best first, ticked best, the level each needs, the count;
     where it sits, that nothing overlaps, the tooltip on the other side, one list at a time, no list for an empty button
  C. closing: a moment after the mouse left both the button and the list; not while it crosses the strip between them or is on a line
  D. choosing: a left click on a line picks that type (the button, the count, "Water 2/3"), right click does nothing, the list closes, the pick is kept
     (trade closed and opened again, a new login), the top line = automatic, food and water are separate, Shift-right-click goes through the lines
  E. what the buttons then trade: a click puts a stack of the picked type into the trade, Shift-click fills every free slot with it
  F. when the picked type goes: back to the best one you carry (and the saved pick is cleared); a better rank later is used when nothing was picked
  G. the level next to each name: the level needed (not the item level), none for an item that needs none, an unknown level is asked for once and
     filled in when the game answers, the column after the longest name, /mt scan, the food list too
  H. combat: choosing, opening and closing the list never touch the secure buttons
  I. the buttons on the left of the trade window: the list opens to the left, away from the trade
  J. the tooltip of a line, the trade closing or the addon switched off, the bags changing while the list is open
  K. saved variables (item numbers only, no names), the frames (scale, strata, mouse, clicks), texts, no stray globals, no unknown widget methods
  L. 1500 random steps: hovering, clicking, bag changes, trades, combat, late item data

    python tools/tests_trade.py
"""
import os, sys, json, re, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wowsim import *
import mt_sim
from mt_sim import build, open_trade, set_bags, rows, names, shown, hover, rect, violations, barcalls, tip, log, chat, view

passed = failed = 0


def check(name, cond, extra=''):
    global passed, failed
    if cond:
        passed += 1
    else:
        failed += 1
    print(('PASS ' if cond else 'FAIL ') + name + (' ' + str(extra) if extra and not cond else ''))
    return cond


def lit(o):
    if isinstance(o, dict):
        return '{' + ', '.join('[%s] = %s' % (lit(k), lit(v)) for k, v in o.items()) + '}'
    if isinstance(o, list):
        return '{' + ', '.join(lit(v) for v in o) + '}'
    if isinstance(o, bool):
        return 'true' if o else 'false'
    if isinstance(o, str):
        return json.dumps(o)
    if o is None:
        return 'nil'
    return repr(o)


def db(sim):
    return tolua(sim.run("return MageTradeDB")) or {}


def saved(sim, kind):
    return (db(sim).get('choice') or {}).get(kind)


def tick(sim):
    sim.run("TICK()")


def pick(sim, kind, index):
    """the way a player does it: the mouse onto the button, onto the line, a left click, away"""
    hover(sim, kind)
    hover(sim, 'row %s %d' % (kind, index))
    sim.run("CLICKROW(MENU('%s').rows[%d])" % (kind, index))
    hover(sim, 'nothing')
    tick(sim)


def press(sim, kind, button='LeftButton', shift=False):
    sim.run("SHIFT = %s; PRESS(BTN('%s'), '%s'); SHIFT = false" % ('true' if shift else 'false', kind, button))


def fill(sim):
    sim.run("for i = 1, 9 do TICKERS_RUN() end")


def tag(sim, kind):
    return view(sim)[kind]['tag']


WATERS = ['Conjured Crystal Water', 'Conjured Spring Water', 'Conjured Water']
FOODS = ['Conjured Pumpernickel', 'Conjured Muffin']

# ------------------------------------------------------------------------------------------ A. the buttons as before
sim = build()
check('A: nothing is built before a trade: no bar, no list', sim.run("return MageTradeBar == nil and MageTradeMenuwater == nil and MageTradeMenufood == nil") is True)
open_trade(sim)
v = view(sim)
check('A: a trade window brings the bar with both buttons', v['bar'] and v['water'] is not None and v['food'] is not None)
check('A: the water button holds the best water (Crystal) with its count and "Water 1/3"', v['water']['icon'] == 107 and v['water']['count'] == '20' and v['water']['tag'] == 'Water 1/3' and not v['water']['grey'], v['water'])
check('A: the food button holds the best food (Pumpernickel) and "Food 1/2"', v['food']['icon'] == 204 and v['food']['count'] == '20' and v['food']['tag'] == 'Food 1/2', v['food'])
check('A: right-click still conjures: spell attribute on both', v['water']['type2'] == 'spell' and v['water']['spell2'] == 'Conjure Water' and v['food']['type2'] == 'spell' and v['food']['spell2'] == 'Conjure Food', (v['water'], v['food']))
check('A: no list is open and none is built until the mouse comes', not v['water']['menu'] and not v['food']['menu'] and sim.run("return MageTradeMenuwater == nil and MageTradeMenufood == nil") is True)
press(sim, 'water')
check('A: a plain click puts a stack of the best water into the trade (slot 1)', [(x['id'], x['n'], x['slot']) for x in log(sim)] == [(8079, 20, 1)], log(sim))
check('A: ... and nothing stays on the cursor', sim.run("return CURSOR == nil") is True)

# ------------------------------------------------------------------------------------------ B. hover: the list
sim = build()
open_trade(sim)
hover(sim, 'water')
check('B: the mouse on the water button opens the water list, not the food list', shown(sim, 'water') and not shown(sim, 'food'))
r = rows(sim, 'water')
check('B: the list holds every water in the bags, best first (the gem and the plain water are left out)', [x['name'] for x in r] == WATERS, [x['name'] for x in r])
check('B: ... the level each one needs (from the game\'s level needed, not the item level)', [x['level'] for x in r] == ['Lvl 60', 'Lvl 35', 'Lvl 5'], [x['level'] for x in r])
check('B: ... and the count of each', [x['count'] for x in r] == ['20', '20', '20'])
check('B: ... the best one is ticked and lit, the others are not', [x['selected'] for x in r] == [True, False, False] and [x['check'] for x in r] == [True, False, False], r)
b = rect(sim, "BTN('water')")
m = rect(sim, "MENU('water')")
p = rect(sim, "MENU('water').panel")
t = rect(sim, "TradeFrame")
check('B: the list starts at the right edge of the button (the strip between them belongs to it)', abs(m[0] - b[2]) < 0.01, (m, b))
check('B: ... the picture of the list starts 14 pixels further right, so it is clear of the labels under the buttons', abs(p[0] - (b[2] + 14)) < 0.01, (p, b))
check('B: ... it is centred on the button', abs((m[1] + m[3]) / 2 - (b[1] + b[3]) / 2) < 0.01, (m, b))
check('B: ... and it lies to the right of the trade window, not over it', p[0] >= t[2] and m[0] >= t[2], (p, t))
tag_w = rect(sim, "BTN('water').tag")
tag_f = rect(sim, "BTN('food').tag")
check('B: ... it does not cover the labels under either button', tag_w[2] <= p[0] and tag_f[2] <= p[0], (tag_w, tag_f, p))
ok = True
bad = ''
for i in range(1, 4):
    row = rect(sim, "MENU('water').rows[%d]" % i)
    nm = rect(sim, "MENU('water').rows[%d].name" % i)
    lv = rect(sim, "MENU('water').rows[%d].level" % i)
    ct = rect(sim, "MENU('water').rows[%d].count" % i)
    if not (row[0] >= p[0] and row[2] <= p[2] and row[1] >= p[1] and row[3] <= p[3]):
        ok = False; bad = ('row outside', i, row, p)
    if not (nm[2] + 11.9 <= lv[0] and lv[2] + 13.9 <= ct[0] and ct[2] <= row[2]):
        ok = False; bad = ('overlap', i, nm, lv, ct, row)
    if i > 1 and rect(sim, "MENU('water').rows[%d]" % (i - 1))[3] > row[1] + 0.01:
        ok = False; bad = ('rows overlap', i)
check('B: every line lies inside the list; name, level and count never overlap', ok, bad)
tp = tip(sim)
check('B: the button\'s tooltip is on the other side of the button (left) and says where to pick', tp['owner'] == 'MageTradeButtonwater' and tp['anchor'] == 'ANCHOR_LEFT' and 'Pick which one from the list beside the button' in tp['text']
      and 'Conjured Crystal Water' in tp['text'] and 'Shift-right-click: next type (3 in bags)' in tp['text'], tp)
hover(sim, 'food')
check('B: the mouse on the food button opens the food list and closes the water list at once', shown(sim, 'food') and not shown(sim, 'water'))
check('B: the food list: best first, levels, ticked', [x['name'] for x in rows(sim, 'food')] == FOODS and [x['level'] for x in rows(sim, 'food')] == ['Lvl 35', 'Lvl 5'] and [x['selected'] for x in rows(sim, 'food')] == [True, False], rows(sim, 'food'))
pf = rect(sim, "MENU('food').panel")
bf = rect(sim, "BTN('food')")
check('B: the food list sits beside the food button', abs(pf[0] - (bf[2] + 14)) < 0.01 and abs((rect(sim, "MENU('food')")[1] + rect(sim, "MENU('food')")[3]) / 2 - (bf[1] + bf[3]) / 2) < 0.01, (pf, bf))
hover(sim, 'water')
check('B: ... and back on the water button the food list closes', shown(sim, 'water') and not shown(sim, 'food'))

sim = build(bags="{ {5349,20}, {4540,3} }")
open_trade(sim)
hover(sim, 'water')
check('B: no water in the bags: the water button is grey and no list opens (nothing is built)', not shown(sim, 'water') and view(sim)['water']['grey'] and sim.run("return MageTradeMenuwater == nil") is True)
tp = tip(sim)
check('B: ... its tooltip says so and offers right-click to conjure', 'No conjured water in your bags' in tp['text'] and 'Right-click: cast Conjure Water' in tp['text'], tp)
check('B: ... right-click still conjures', view(sim)['water']['type2'] == 'spell' and view(sim)['water']['spell2'] == 'Conjure Water')
press(sim, 'water')
check('B: ... a left click says there is none', any('no conjured water' in x for x in chat(sim)), chat(sim))

sim = build(bags="{ {5350,20}, {5349,20} }")
open_trade(sim)
hover(sim, 'water')
check('B: one type only: a list with that one line, ticked', names(sim, 'water') == ['Conjured Water'] and rows(sim, 'water')[0]['selected'], rows(sim, 'water'))

# ------------------------------------------------------------------------------------------ C. closing
sim = build()
open_trade(sim)
hover(sim, 'water')
hover(sim, 'nothing')
check('C: the mouse leaves the button: the list is still there at that moment (it waits a little)', shown(sim, 'water'))
delay = tolua(sim.run("return DELAYS"))
check('C: ... the wait is a third of a second', delay and delay[-1] == 0.3, delay)
tick(sim)
check('C: ... then it closes', not shown(sim, 'water'))
hover(sim, 'water'); hover(sim, 'menu water'); tick(sim)
check('C: the mouse crosses the strip between button and list (on the list\'s frame): it stays open', shown(sim, 'water'))
hover(sim, 'row water 2'); tick(sim)
check('C: ... and on a line (the list frame says "left" when the mouse is on a line: still open)', shown(sim, 'water'))
hover(sim, 'row water 3'); hover(sim, 'row water 1'); tick(sim)
check('C: ... from line to line', shown(sim, 'water'))
hover(sim, 'nothing'); tick(sim)
check('C: ... and away from everything: closed', not shown(sim, 'water'))
hover(sim, 'water'); hover(sim, 'nothing'); hover(sim, 'water'); tick(sim)
check('C: the mouse leaves and comes back before the wait is over: it stays open', shown(sim, 'water'))
hover(sim, 'nothing'); tick(sim)
check('C: ... and closes when it leaves for good', not shown(sim, 'water'))
hover(sim, 'water'); hover(sim, 'row water 2'); hover(sim, 'water'); tick(sim)
check('C: from a line back to the button: open', shown(sim, 'water'))
hover(sim, 'food'); tick(sim)
check('C: from one button to the other: only the food list', shown(sim, 'food') and not shown(sim, 'water'))
hover(sim, 'menu food'); tick(sim)
check('C: ... and the food list stays open while the mouse is on it', shown(sim, 'food'))
hover(sim, 'nothing'); tick(sim)
check('C: no timer is left over and no list is open', not shown(sim, 'food') and not shown(sim, 'water') and sim.run("return #TIMERS") == 0)

# ------------------------------------------------------------------------------------------ D. choosing
sim = build()
open_trade(sim)
hover(sim, 'water'); hover(sim, 'row water 2')
rt = tip(sim)
sim.run("CLICKROW(MENU('water').rows[2])")
check('D: a left click on the second line closes the list', not shown(sim, 'water'))
v = view(sim)
check('D: the water button now holds Spring Water: its picture, its count and "Water 2/3"', v['water']['icon'] == 104 and v['water']['count'] == '20' and v['water']['tag'] == 'Water 2/3', v['water'])
check('D: ... the food button is untouched', v['food']['tag'] == 'Food 1/2' and v['food']['icon'] == 204)
check('D: ... saved as the item number of Spring Water (3772)', saved(sim, 'water') == 3772 and saved(sim, 'food') is None, db(sim))
check('D: ... the tooltip of the line is gone with the list', tip(sim)['shown'] is False)
hover(sim, 'nothing'); tick(sim)
hover(sim, 'water')
r = rows(sim, 'water')
check('D: opened again: Spring Water is the ticked line, the best is not', [x['selected'] for x in r] == [False, True, False] and [x['check'] for x in r] == [False, True, False], r)
hover(sim, 'row water 3')
sim.run("CLICKROW(MENU('water').rows[3], 'RightButton')")
check('D: a right click on a line does nothing: the list stays, the pick stays', shown(sim, 'water') and tag(sim, 'water') == 'Water 2/3' and saved(sim, 'water') == 3772)
hover(sim, 'row water 3')
sim.run("MENU('water').rows[3]:Fire('OnClick', 'MiddleButton', false)")
check('D: ... nor a middle click', shown(sim, 'water') and tag(sim, 'water') == 'Water 2/3')
click_regs = tolua(sim.run("return MENU('water').rows[1]._clicks"))
check('D: the lines answer to the left button released only', click_regs == ['LeftButtonUp'], click_regs)
pick(sim, 'water', 3)
check('D: the third line: "Water 3/3", saved as Conjured Water (5350)', tag(sim, 'water') == 'Water 3/3' and saved(sim, 'water') == 5350 and view(sim)['water']['icon'] == 101, (tag(sim, 'water'), db(sim)))
pick(sim, 'water', 1)
check('D: the top line goes back to "the best one you carry": "Water 1/3" and nothing saved', tag(sim, 'water') == 'Water 1/3' and saved(sim, 'water') is None and view(sim)['water']['icon'] == 107, db(sim))
pick(sim, 'food', 2)
check('D: food is separate: the second food line, saved on its own', tag(sim, 'food') == 'Food 2/2' and saved(sim, 'food') == 5349 and tag(sim, 'water') == 'Water 1/3' and saved(sim, 'water') is None, db(sim))
pick(sim, 'water', 2)
check('D: ... and both picks together', saved(sim, 'water') == 3772 and saved(sim, 'food') == 5349 and tag(sim, 'water') == 'Water 2/3' and tag(sim, 'food') == 'Food 2/2')

# the pick is kept: a trade that closes and opens again, bag changes, a new login
sim.run("FIRE('TRADE_CLOSED'); TICK()")
open_trade(sim)
check('D: kept when the trade closes and a new one opens', tag(sim, 'water') == 'Water 2/3' and tag(sim, 'food') == 'Food 2/2')
set_bags(sim, mt_sim.DEFAULT_BAGS)
sim.run("FIRE('TRADE_PLAYER_ITEM_CHANGED'); TICK()")
check('D: ... and through bag changes while trading', tag(sim, 'water') == 'Water 2/3')
db_now = db(sim)
sim = build(saved=lit(db_now))
open_trade(sim)
check('D: ... and after a new login (the saved variables)', tag(sim, 'water') == 'Water 2/3' and tag(sim, 'food') == 'Food 2/2' and view(sim)['water']['icon'] == 104, (view(sim), db_now))

# Shift-right-click goes through the lines (the same as picking the next line)
sim = build()
open_trade(sim)
press(sim, 'water', 'RightButton', shift=True)
check('D: Shift-right-click: the next line (Spring Water), saved', tag(sim, 'water') == 'Water 2/3' and saved(sim, 'water') == 3772, (tag(sim, 'water'), db(sim)))
press(sim, 'water', 'RightButton', shift=True)
check('D: ... again: the third line', tag(sim, 'water') == 'Water 3/3' and saved(sim, 'water') == 5350)
press(sim, 'water', 'RightButton', shift=True)
check('D: ... once more: round to the best one, nothing saved', tag(sim, 'water') == 'Water 1/3' and saved(sim, 'water') is None)
press(sim, 'water', 'RightButton')
check('D: a plain right-click does not switch (it conjures: the game does that)', tag(sim, 'water') == 'Water 1/3')
hover(sim, 'water'); press(sim, 'water', 'RightButton', shift=True)
check('D: with the list open, Shift-right-click moves the tick', [x['selected'] for x in rows(sim, 'water')] == [False, True, False] and shown(sim, 'water'), rows(sim, 'water'))

# ------------------------------------------------------------------------------------------ E. what the buttons trade
sim = build(bags="{ {8079,20}, {3772,20}, {3772,20}, {3772,10}, {5349,20}, {1487,20} }")
open_trade(sim)
pick(sim, 'water', 2)
press(sim, 'water')
check('E: a click puts a stack of the PICKED water (Spring, the biggest stack first) into the trade, not the best one', [(x['id'], x['n'], x['slot']) for x in log(sim)] == [(3772, 20, 1)], log(sim))
press(sim, 'water', shift=True)
fill(sim)
check('E: Shift-click fills the free slots with the picked water, every stack once', [(x['id'], x['n']) for x in log(sim)] == [(3772, 20), (3772, 20), (3772, 10)] and sim.run("return LIVE_TICKERS()") == 0, log(sim))
check('E: ... the best water (Crystal) was not touched', not any(x['id'] == 8079 for x in log(sim)))
sim.run("TRADE_CANCEL(); FIRE('TRADE_SHOW'); TICK(); LOG = {}")
open_trade(sim)
check('E: after the trade is cancelled the pick is still there', tag(sim, 'water') == 'Water 2/2' and view(sim)['water']['icon'] == 104, view(sim)['water'])
pick(sim, 'food', 2)
press(sim, 'food')
check('E: the food button trades the picked food (Muffin)', [x['id'] for x in log(sim)] == [5349], log(sim))
sim.run("LOG = {}")
pick(sim, 'water', 1)
press(sim, 'water')
check('E: picking the top line again: the best water is traded', [x['id'] for x in log(sim)] == [8079], log(sim))

# ------------------------------------------------------------------------------------------ F. when the picked type goes
sim = build(bags="{ {8079,20}, {3772,20}, {5350,20}, {5349,20}, {1487,20} }")
open_trade(sim)
pick(sim, 'water', 2)
press(sim, 'water')
sim.run("FIRE('TRADE_PLAYER_ITEM_CHANGED'); TICK()")
check('F: a stack of the picked water is in the trade: the pick stays (the item is still in the bag, locked)', tag(sim, 'water') == 'Water 2/3' and saved(sim, 'water') == 3772, (tag(sim, 'water'), db(sim)))
sim.run("TRADE_DONE(); TICK()")
open_trade(sim)
check('F: the trade is done and no Spring Water is left: back to the best water, "Water 1/2"', tag(sim, 'water') == 'Water 1/2' and view(sim)['water']['icon'] == 107, view(sim)['water'])
check('F: ... and the saved pick is cleared (it would come back on its own when such a water turns up much later)', saved(sim, 'water') is None, db(sim))

sim = build(saved="{ choice = { water = 8077, food = 1114 } }")
open_trade(sim)
check('F: a saved pick of a water that is not in the bags (and others are): the best one, the saved pick cleared', tag(sim, 'water') == 'Water 1/3' and saved(sim, 'water') is None, (tag(sim, 'water'), db(sim)))
check('F: ... the same for food', tag(sim, 'food') == 'Food 1/2' and saved(sim, 'food') is None, db(sim))

sim = build(saved="{ choice = { water = 3772 } }", bags="{ {5349,20} }")
open_trade(sim)
check('F: no water at all in the bags: the saved pick is kept (nothing says it is gone for good)', saved(sim, 'water') == 3772 and view(sim)['water']['grey'], db(sim))
set_bags(sim, "{ {8079,20}, {3772,20}, {5349,20} }")
check('F: ... and when water comes back it is used', tag(sim, 'water') == 'Water 2/2' and view(sim)['water']['icon'] == 104, view(sim)['water'])

sim = build(bags="{ {3772,20}, {5350,20} }")
open_trade(sim)
check('F: nothing picked follows the best: Spring Water now', tag(sim, 'water') == 'Water 1/2' and view(sim)['water']['icon'] == 104)
set_bags(sim, "{ {3772,20}, {5350,20}, {8079,5} }")
check('F: ... a better water comes into the bags: the button takes it by itself', tag(sim, 'water') == 'Water 1/3' and view(sim)['water']['icon'] == 107 and view(sim)['water']['count'] == '5', view(sim)['water'])
set_bags(sim, "{ {3772,20}, {5350,20} }")
pick(sim, 'water', 2)
set_bags(sim, "{ {3772,20}, {5350,20}, {8079,5} }")
check('F: a pick of a lower water holds when a better one arrives', tag(sim, 'water') == 'Water 3/3' and view(sim)['water']['icon'] == 101 and saved(sim, 'water') == 5350, (view(sim)['water'], db(sim)))

sim = build(bags="{ {3772,20}, {5350,20} }")
open_trade(sim)
pick(sim, 'water', 1)
set_bags(sim, "{ {3772,20}, {5350,20}, {8079,5} }")
check('F: the top line was picked ("the best"): a better water arrives and is used (it was not pinned to Spring Water)', tag(sim, 'water') == 'Water 1/3' and view(sim)['water']['icon'] == 107)

# the order of two waters that rank the same does not depend on chance
sim = build(bags="{ {90001,10}, {90003,10}, {5350,10} }")
open_trade(sim)
hover(sim, 'water')
first = names(sim, 'water')
ok = True
for _ in range(5):
    sim.run("FIRE('BAG_UPDATE_DELAYED'); TICK()")
    ok = ok and names(sim, 'water') == first
check('F: two waters of the same rank (unknown names, the same level): the same order every time, the higher item number first', ok and first == ['Conjured Brook Water', 'Conjured Moonwell Water', 'Conjured Water'], first)

# ------------------------------------------------------------------------------------------ G. the level next to the name
sim = build(bags="{ {5350,20}, {2288,20}, {2136,20}, {3772,20}, {8077,20}, {8078,20}, {8079,20}, {90001,20}, {90005,20}, {5349,20}, {1113,20}, {1114,20}, {1487,20}, {8075,20}, {8076,20}, {22895,20} }")
open_trade(sim)
hover(sim, 'water')
r = rows(sim, 'water')
check('G: eight types of water and one more, best first; a name the addon does not know is ranked by its level (it ties with Spring Water: the higher item number first)', [x['name'] for x in r] == ['Conjured Crystal Water', 'Conjured Sparkling Water', 'Conjured Mineral Water', 'Conjured Moonwell Water', 'Conjured Spring Water', 'Conjured Purified Water', 'Conjured Fresh Water', 'Conjured Water', 'Conjured Mist Water'], [x['name'] for x in r])
check('G: ... each with the level it needs', [x['level'] for x in r] == ['Lvl 60', 'Lvl 55', 'Lvl 45', 'Lvl 40', 'Lvl 35', 'Lvl 25', 'Lvl 15', 'Lvl 5', ''], [(x['name'], x['level']) for x in r])
check('G: ... a water that needs no level shows no level (an empty text, not "Lvl 0")', r[-1]['name'] == 'Conjured Mist Water' and r[-1]['level'] == '', r[-1])
levx = set()
for i in range(1, len(r) + 1):
    levx.add(round(rect(sim, "MENU('water').rows[%d].level" % i)[0] - rect(sim, "MENU('water').rows[%d]" % i)[0], 2))
longest = max(rect(sim, "MENU('water').rows[%d].name" % i)[2] - rect(sim, "MENU('water').rows[%d].name" % i)[0] for i in range(1, len(r) + 1))
check('G: the levels stand in one column, 12 pixels after the longest name', len(levx) == 1 and abs(list(levx)[0] - (46 + longest + 12)) < 0.02, (levx, longest))
hover(sim, 'food')
rf = rows(sim, 'food')
check('G: the food list shows levels too', [x['level'] for x in rf] == ['Lvl 60', 'Lvl 55', 'Lvl 45', 'Lvl 35', 'Lvl 25', 'Lvl 15', 'Lvl 5'], [(x['name'], x['level']) for x in rf])

sim = build(bags="{ {5350,20}, {90004,20}, {90005,20} }", world_extra="UNCACHED[90004] = true")
open_trade(sim)
hover(sim, 'water')
r = rows(sim, 'water')
check('G: a level the game has not told us yet is left out (blank), the others show theirs', [x['name'] for x in r] == ['Conjured Water', 'Conjured Mist Water', 'Conjured Dewdrop Water'] and [x['level'] for x in r] == ['Lvl 5', '', ''], r)
check('G: ... the game was asked for it, once', tolua(sim.run("return REQUESTED")) == [90004], tolua(sim.run("return REQUESTED")))
sim.run("FIRE('BAG_UPDATE_DELAYED'); TICK()")
check('G: ... a second read of the bags does not ask again', tolua(sim.run("return REQUESTED")) == [90004])
check('G: the addon listens for the game\'s answer', sim.run("return LISTENS('GET_ITEM_INFO_RECEIVED')") is True)
before = sim.run("return SCANS")
sim.run("FIRE('GET_ITEM_INFO_RECEIVED', 777, true); TICK()")
check('G: an answer about any item makes it read the bags again while a level is missing', sim.run("return SCANS") > before)
sim.run("LOADED(90004)")
r = rows(sim, 'water')
check('G: the game answers: the line gets its level and its place (a level of 50 puts it first)', [x['name'] for x in r] == ['Conjured Dewdrop Water', 'Conjured Water', 'Conjured Mist Water'] and r[0]['level'] == 'Lvl 50', r)
before = sim.run("return SCANS")
sim.run("FIRE('GET_ITEM_INFO_RECEIVED', 778, true); TICK()")
check('G: nothing is missing any more: an answer about another item does not make it read the bags', sim.run("return SCANS") == before, (before, sim.run("return SCANS")))
sim.run("FIRE('TRADE_CLOSED'); TICK()")
before = sim.run("return SCANS")
sim.run("UNCACHED[90004] = true; FIRE('GET_ITEM_INFO_RECEIVED', 1, true); TICK()")
check('G: with no trade open an answer does nothing', sim.run("return SCANS") == before)

sim = build()
open_trade(sim)
sim.run("CHAT = {}; SlashCmdList.MAGETRADE('scan')")
c = chat(sim)
check('G: /mt scan lists the types with their level and marks the one in use', any('water 1: Conjured Crystal Water (level 60) x20 (1 stacks)  <- selected' in x for x in c) and any('water 3: Conjured Water (level 5)' in x for x in c)
      and any('food 2: Conjured Muffin (level 5)' in x for x in c), c)

# ------------------------------------------------------------------------------------------ H. combat
sim = build()
open_trade(sim)
sim.run("VIOLATIONS = {}; BARCALLS = {}; COMBAT(true)")
hover(sim, 'water')
check('H: in combat the list opens', shown(sim, 'water'))
hover(sim, 'row water 2')
sim.run("CLICKROW(MENU('water').rows[2])")
check('H: ... a left click on a line picks (the button follows)', tag(sim, 'water') == 'Water 2/3' and saved(sim, 'water') == 3772 and not shown(sim, 'water'))
hover(sim, 'food'); hover(sim, 'menu food'); hover(sim, 'nothing'); tick(sim)
check('H: ... closing by the timer works too', not shown(sim, 'food'))
press(sim, 'water')
check('H: ... a click on the button still puts the picked stack into the trade', [x['id'] for x in log(sim)] == [3772], log(sim))
check('H: nothing secure was touched in combat: no attribute, size, scale, anchor, show or hide on a button', violations(sim) == [], violations(sim))
check('H: ... and the bar they sit on was not touched either', barcalls(sim) == [], barcalls(sim))
sim.run("COMBAT(false); TICK()")
v = view(sim)
check('H: combat over: the right-click spells are still set', v['water']['spell2'] == 'Conjure Water' and v['food']['spell2'] == 'Conjure Food' and v['water']['tag'] == 'Water 2/3')

# ------------------------------------------------------------------------------------------ I. the buttons on the left
sim = build(saved="{ side = 'left' }")
open_trade(sim)
hover(sim, 'water')
b = rect(sim, "BTN('water')")
m = rect(sim, "MENU('water')")
p = rect(sim, "MENU('water').panel")
t = rect(sim, "TradeFrame")
bar = rect(sim, "MageTradeBar")
check('I: the buttons are left of the trade window', bar[2] <= t[0], (bar, t))
check('I: the list opens to the LEFT of the button (its frame ends at the button, the picture 14 pixels before it)', abs(m[2] - b[0]) < 0.01 and abs(p[2] - (b[0] - 14)) < 0.01, (m, p, b))
check('I: ... away from the trade window: it does not cover it', p[2] <= b[0] and m[2] <= t[0] and p[0] < b[0], (p, m, t))
check('I: ... the tooltip of the button is on the other side (right)', tip(sim)['anchor'] == 'ANCHOR_RIGHT', tip(sim))
hover(sim, 'row water 1')
check('I: ... the tooltip of a line goes the other way too (left)', tip(sim)['anchor'] == 'ANCHOR_LEFT', tip(sim))
hover(sim, 'menu water'); tick(sim)
check('I: ... the strip on that side keeps it open too', shown(sim, 'water'))
hover(sim, 'nothing'); tick(sim)
sim = build()
open_trade(sim)
hover(sim, 'water')
sim.run("for _, o in ipairs(MageSuite.registry.MageTrade.options) do if o.label == 'Side of the trade window' then o.set('left') end end")
hover(sim, 'nothing'); tick(sim)
hover(sim, 'water')
p = rect(sim, "MENU('water').panel")
b = rect(sim, "BTN('water')")
check('I: the side changed on the page: the next list opens on the new side', p[2] <= b[0], (p, b))

# ------------------------------------------------------------------------------------------ J. tooltips, closing, bag changes
sim = build()
open_trade(sim)
hover(sim, 'water'); hover(sim, 'row water 2')
tp = tip(sim)
check('J: a line\'s tooltip is the item\'s own (a link to Spring Water) on the right of the line', tp['link'] == 'item:3772' and tp['anchor'] == 'ANCHOR_RIGHT' and tp['kind'] == 'water' and tp['index'] == 2 and tp['shown'], tp)
check('J: ... and says what a click does', 'Left-click: use this one' in tp['text'], tp)
hover(sim, 'row water 1')
check('J: the best line (in use): "Selected: the best one you carry"', 'Selected: the best one you carry' in tip(sim)['text'], tip(sim))
hover(sim, 'nothing'); tick(sim)
pick(sim, 'water', 2)
hover(sim, 'water'); hover(sim, 'row water 1')
check('J: a pick is made: the best line says a click goes back to automatic', 'Left-click: use the best one you carry (automatic)' in tip(sim)['text'], tip(sim))
hover(sim, 'row water 2')
check('J: ... the picked line says "Selected"', tip(sim)['text'].endswith('Selected') and 'item:3772' == tip(sim)['link'], tip(sim))
hover(sim, 'menu water')
check('J: the tooltip goes when the mouse leaves the line', tip(sim)['shown'] is False)
hover(sim, 'nothing'); tick(sim)

sim = build()
open_trade(sim)
hover(sim, 'water')
sim.run("FIRE('TRADE_CLOSED'); TICK()")
check('J: the trade closes: the list closes (it is hidden itself, not only with the bar), the bar goes', not shown(sim, 'water') and sim.run("return MENU('water'):IsShown()") is False and not view(sim)['bar'])
open_trade(sim)
check('J: ... a new trade does not bring the old list back', not shown(sim, 'water') and not shown(sim, 'food') and view(sim)['bar'])
hover(sim, 'food')
sim.run("FIRE('TRADE_SHOW'); TICK()")
check('J: a trade window that opens while a list is open closes it (a new trade starts with no list)', sim.run("return MENU('food'):IsShown()") is False and view(sim)['bar'])
hover(sim, 'nothing'); tick(sim)
hover(sim, 'water')
hover(sim, 'water')
sim.run("MageSuite.registry.MageTrade.switch.set(false)")
check('J: the addon switched off while a list is open: it closes', not shown(sim, 'water') and not view(sim)['bar'])
sim.run("MageSuite.registry.MageTrade.switch.set(true); TICK()")
check('J: ... switched on again: the buttons are back, no list until the mouse comes', view(sim)['bar'] and not shown(sim, 'water'))

sim = build()
open_trade(sim)
hover(sim, 'water'); hover(sim, 'row water 3')
set_bags(sim, "{ {8079,20}, {3772,7}, {5349,20}, {1487,20} }")
r = rows(sim, 'water')
check('J: the bags change while the list is open: it is made again (two lines, new count)', [x['name'] for x in r] == ['Conjured Crystal Water', 'Conjured Spring Water'] and [x['count'] for x in r] == ['20', '7'] and shown(sim, 'water'), r)
check('J: ... the third line is gone, not left behind', sim.run("return MENU('water').rows[3]:IsShown()") is False)
set_bags(sim, "{ {8079,20}, {3772,7}, {5350,3}, {5349,20}, {1487,20} }")
r = rows(sim, 'water')
check('J: ... a type comes back: a line comes back with it', [x['name'] for x in r] == WATERS and [x['count'] for x in r] == ['20', '7', '3'], r)
set_bags(sim, "{ {5349,20}, {1487,20} }")
check('J: no water left in the bags while the list is open: it closes and the button is grey', not shown(sim, 'water') and view(sim)['water']['grey'] and view(sim)['water']['count'] == '0')
hover(sim, 'nothing'); tick(sim)

# ------------------------------------------------------------------------------------------ K. saved variables, frames, texts, globals
sim = build()
open_trade(sim)
pick(sim, 'water', 2); pick(sim, 'food', 2)
press(sim, 'water', 'RightButton', shift=True)
sim.run("SlashCmdList.MAGETRADE('side left'); SlashCmdList.MAGETRADE('scale 1.3')")
d = db(sim)
check('K: the saved variables hold settings and item numbers only', set(d.keys()) <= {'enabled', 'scale', 'side', 'choice'} and isinstance(d['choice'], dict) and set(d['choice'].keys()) <= {'water', 'food'}
      and all(isinstance(x, (int, float)) for x in d['choice'].values()), d)
dump = json.dumps(d, default=str)
player = sim.run("return UnitName('player')")
check('K: ... and no name: nothing of the player, the realm or the machine is in there', not (player and player in dump) and not re.search(r'Testrealm|Users|home|[A-Za-z]{4}', re.sub(r'"(choice|water|food|side|left|right|scale|enabled)"', '', dump)), dump)
src = open(mt_sim.LUA, encoding='utf-8').read()
toc = open(ROOT + '/MageTrade/MageTrade.toc', encoding='utf-8').read()
check('K: the files name no author', 'author' not in toc.lower() and 'author' not in src.lower())

sim = build()
open_trade(sim)
hover(sim, 'water')
mn = lambda e: sim.run(e)
check('K: the list is a child of the bar (it grows and shrinks with the button size), on the dialog layer, clamped to the screen, takes the mouse',
      sim.run("return MENU('water'):GetParent() == MageTradeBar") is True and sim.run("return MENU('water'):GetFrameStrata()") == 'DIALOG'
      and sim.run("return MENU('water')._clamped") is True and sim.run("return MENU('water')._mouse") is True)
sim.run("for _, o in ipairs(MageSuite.registry.MageTrade.options) do if o.label == 'Button size' then o.set(150) end end")
check('K: the size stepper scales the bar, so the list with it', sim.run("return MageTradeBar:GetScale()") == 1.5 and sim.run("return MENU('water'):GetEffectiveScale()") == 1.5)
check('K: the lines are plain frames: none of them is secure (no secure template, no attribute)', sim.run("return MENU('water').rows[1]:GetAttribute('type1')") is None and sim.run("return MENU('water').rows[1]:GetAttribute('type2')") is None)
check('K: only the two buttons are secure and have the right-click spell', sim.run("return BTN('water'):GetAttribute('type2')") == 'spell')

reg = tolua(sim.run("return MageSuite.registry.MageTrade"))
check('K: the page text and the notes say how to pick', 'Hover a button' in reg['notes'] and any('Hover a button' in (o.get('label') or '') for o in reg['options'] if o.get('type') == 'text'), reg['notes'])
check('K: the .toc note says it too', 'Hover a button to pick which water or food' in toc, toc)
check('K: the page still has its switch, side and size options', reg['switch']['label'] == 'Trade buttons' and [o.get('label') for o in reg['options'] if o.get('type') in ('choice', 'stepper')] == ['Side of the trade window', 'Button size'])

s2 = mt_sim.sw_sim.build()
s2.run(mt_sim.WORLD)
before = set(tolua(s2.run("local t = {}; for k in pairs(_G) do t[#t + 1] = k end; return t")))
s2.run("MageTradeDB = nil; SETBAGS(%s)" % mt_sim.DEFAULT_BAGS)
s2.load(mt_sim.LUA)
s2.run("FIRE('PLAYER_LOGIN'); TICK(); FIRE('TRADE_SHOW'); TICK(); HOVER(BTN('water')); HOVER(BTN('food')); HOVER(nil); TICK()")
after = set(tolua(s2.run("local t = {}; for k in pairs(_G) do t[#t + 1] = k end; return t")))
new = sorted(after - before)
check('K: the only new globals are the addon\'s own (saved variables, slash command words, its frames)', all(re.match(r'^(MageTrade|SLASH_MAGETRADE)', n) for n in new), new)
miss = s2.missing()
check('K: no unknown widget methods', not miss, miss)

# ------------------------------------------------------------------------------------------ L. random steps
random.seed(30)
FOOD_IDS = [5349, 1113, 1114, 1487, 8075, 8076, 22895]
WATER_IDS = [5350, 2288, 2136, 3772, 8077, 8078, 8079, 90001, 90003, 90004, 90005]
OTHER_IDS = [4540, 159, 90002]
KNOWN_RANK = {n.lower(): i + 1 for i, n in enumerate(["Conjured Water", "Conjured Fresh Water", "Conjured Purified Water", "Conjured Spring Water", "Conjured Mineral Water",
                                                        "Conjured Sparkling Water", "Conjured Crystal Water", "Conjured Glacier Water"])}
KNOWN_RANK.update({n.lower(): i + 1 for i, n in enumerate(["Conjured Muffin", "Conjured Bread", "Conjured Rye", "Conjured Pumpernickel", "Conjured Sourdough",
                                                            "Conjured Sweet Roll", "Conjured Cinnamon Roll", "Conjured Mana Biscuit"])})


def random_bags(rnd):
    items = []
    for pool in (WATER_IDS, FOOD_IDS, OTHER_IDS):
        for i in rnd.sample(pool, rnd.randint(0, min(4, len(pool)))):
            for _ in range(rnd.randint(1, 2)):
                items.append('{%d,%d,%d}' % (i, rnd.randint(1, 20), rnd.choice([0, 0, 1])))
    return '{' + ', '.join(items) + '}'


def expected(sim, kind):
    """what the list must hold now: (name, id, total, level) best first, worked out from the bags the way the addon should"""
    bag = tolua(sim.run("""local out = {}
      for b, slots in pairs(BAG) do for s, e in pairs(slots) do out[#out + 1] = { id = e.id, n = e.n } end end
      return out"""))
    db_items = tolua(sim.run("return ITEMDB"))
    unc = tolua(sim.run("local t = {}; for k in pairs(UNCACHED) do t[#t + 1] = k end; return t")) or []
    tot = {}
    for e in bag:
        d = db_items[e['id']]
        low = d['name'].lower()
        if not low.startswith('conjured ') or d['class'] != 0:
            continue
        if ('water' in low) != (kind == 'water'):
            continue
        tot[e['id']] = tot.get(e['id'], 0) + e['n']
    out = []
    for i, n in tot.items():
        d = db_items[i]
        level = None if i in unc else d['level']
        rank = KNOWN_RANK.get(d['name'].lower(), (level or 0) / 10)
        out.append((rank, i, d['name'], n, level))
    out.sort(key=lambda x: (-x[0], -x[1]))
    return out


def invariants(sim, step, why):
    ok = True
    trade_open = sim.run("return MageTradeBar ~= nil and MageTradeBar:IsShown()") is True
    open_lists = [k for k in ('water', 'food') if shown(sim, k)]
    if len(open_lists) > 1:
        return check('L%d %s: at most one list is open' % (step, why), False, open_lists)
    if open_lists and not trade_open:
        return check('L%d %s: no list without a trade window' % (step, why), False, open_lists)
    if sim.run("return CURSOR == nil") is not True:
        return check('L%d %s: nothing is left on the cursor' % (step, why), False)
    mouse_on = sim.run("""local m = MOUSE; local r = {}
      for _, k in ipairs({'water', 'food'}) do
        local b, menu = BTN(k), MENU(k)
        r[k] = (b ~= nil and b:IsMouseOver()) or (menu ~= nil and menu:IsMouseOver())
      end
      return r""")
    mo = tolua(mouse_on)
    for k in open_lists:
        if not mo.get(k):
            return check('L%d %s: the %s list is open though the mouse is not on it or its button' % (step, why, k), False)
    if trade_open:
        v = view(sim)
        for k in ('water', 'food'):
            exp = expected(sim, k)
            btn = v[k]
            if not exp:
                if not (btn['grey'] and btn['count'] == '0'):
                    return check('L%d %s: an empty %s button is grey with a zero' % (step, why, k), False, btn)
                continue
            ch = saved(sim, k)
            idx = 0
            for i, e in enumerate(exp):
                if ch is not None and e[1] == ch:
                    idx = i
            if ch is not None and not any(e[1] == ch for e in exp):
                return check('L%d %s: a saved %s pick that is not in the bags (others are) was cleared' % (step, why, k), False, (ch, exp))
            want_tag = ('Water' if k == 'water' else 'Food') + ((' %d/%d' % (idx + 1, len(exp))) if len(exp) > 1 else '')
            if btn['tag'] != want_tag or btn['count'] != str(exp[idx][3]):
                return check('L%d %s: the %s button shows the picked type' % (step, why, k), False, (btn, want_tag, exp[idx]))
            if k in open_lists:
                r = rows(sim, k)
                if [x['id'] for x in r] != [e[1] for e in exp] or [x['count'] for x in r] != [str(e[3]) for e in exp]:
                    return check('L%d %s: the open %s list holds the bags, best first' % (step, why, k), False, (r, exp))
                want_lv = [('Lvl %d' % e[4]) if (e[4] and e[4] > 0) else '' for e in exp]
                if [x['level'] for x in r] != want_lv:
                    return check('L%d %s: the levels in the open %s list' % (step, why, k), False, ([x['level'] for x in r], want_lv))
                if [x['selected'] for x in r] != [i == idx for i in range(len(exp))] or [x['check'] for x in r] != [i == idx for i in range(len(exp))]:
                    return check('L%d %s: exactly the picked line of the %s list is ticked' % (step, why, k), False, r)
    if violations(sim):
        return check('L%d %s: no protected call on a secure button' % (step, why), False, violations(sim))
    return True


rnd = random.Random(int(os.environ.get('SEED', '7')))
sim = build(bags=random_bags(rnd))
if rnd.random() < 0.5:
    sim.run("UNCACHED[90004] = true")
open_trade(sim)


def bar_up(sim):
    return sim.run("return MageTradeBar ~= nil and MageTradeBar:IsShown()") is True


good = True
stat = {'list open': 0, 'row clicks': 0, 'pick saved': 0, 'in combat': 0, 'combat + list': 0, 'stacks traded': 0, 'level unknown': 0, 'trade open': 0, 'bags changed': 0}
for step in range(1500):
    if shown(sim, 'water') or shown(sim, 'food'):          # (a list is open: mostly play with it)
        act = rnd.choice(['row', 'row', 'row', 'click', 'click', 'click', 'hover', 'away', 'tick', 'bags', 'shift', 'info', 'combat'])
    else:
        act = rnd.choice(['hover', 'hover', 'hover', 'hover', 'click', 'tick', 'bags', 'trade', 'shift', 'info', 'fill', 'away', 'combat'])
    if act == 'hover':
        opts = ['water', 'food'] + (['menu water'] if shown(sim, 'water') else []) + (['menu food'] if shown(sim, 'food') else [])
        hover(sim, rnd.choice(opts) if bar_up(sim) else 'nothing')
    elif act == 'row':
        k = rnd.choice(['water', 'food'])
        n = len(rows(sim, k)) if shown(sim, k) else 0
        if n:
            hover(sim, 'row %s %d' % (k, rnd.randint(1, n)))
            if rnd.random() < 0.5:                         # (and often a click on it, right away)
                which = rnd.choice(['LeftButton', 'LeftButton', 'RightButton'])
                stat['row clicks'] += which == 'LeftButton'
                sim.run("CLICKROW(MOUSE, '%s')" % which)
    elif act == 'click':
        k = rnd.choice(['water', 'food'])
        n = len(rows(sim, k)) if shown(sim, k) else 0
        if n and sim.run("return MOUSE ~= nil and MOUSE._parent == MENU('%s').panel" % k) is True:
            which = rnd.choice(['LeftButton', 'LeftButton', 'RightButton'])
            stat['row clicks'] += which == 'LeftButton'
            sim.run("CLICKROW(MOUSE, '%s')" % which)
        elif bar_up(sim):
            press(sim, k, rnd.choice(['LeftButton', 'LeftButton', 'RightButton']), shift=rnd.random() < 0.3)
    elif act == 'bags':
        stat['bags changed'] += 1
        sim.run("TRADE = {}; CURSOR = nil")
        set_bags(sim, random_bags(rnd))
    elif act == 'trade':
        what = rnd.choice(['open', 'open', 'open', 'cancel', 'done', 'close'])
        if what == 'open':
            sim.run("TRADE = {}; FIRE('TRADE_SHOW'); TICK()")
        elif what == 'cancel':
            sim.run("TRADE_CANCEL(); TICK()")
        elif what == 'done':
            sim.run("TRADE_DONE(); TICK()")
        else:
            sim.run("FIRE('TRADE_CLOSED'); TICK()")
        if not bar_up(sim):
            sim.run("MOUSE = nil")                  # (a frame that hides under the mouse says nothing: the mouse is simply elsewhere afterwards)
    elif act == 'combat':
        sim.run("COMBAT(IN_COMBAT ~= true)")
    elif act == 'shift':
        if bar_up(sim):
            press(sim, rnd.choice(['water', 'food']), 'RightButton', shift=True)
    elif act == 'info':
        sim.run("FIRE('GET_ITEM_INFO_RECEIVED', 90004, true)")
        if rnd.random() < 0.5:
            sim.run("LOADED(90004)")
    elif act == 'fill':
        sim.run("for i = 1, 3 do TICKERS_RUN() end")
    elif act == 'away':
        hover(sim, 'nothing')
    tick(sim)
    if not invariants(sim, step, act):
        good = False
        break
    stat['list open'] += shown(sim, 'water') or shown(sim, 'food')
    stat['pick saved'] += bool(saved(sim, 'water') or saved(sim, 'food'))
    stat['in combat'] += sim.run("return IN_COMBAT") is True
    stat['combat + list'] += (sim.run("return IN_COMBAT") is True) and (shown(sim, 'water') or shown(sim, 'food'))
    stat['trade open'] += bar_up(sim)
    stat['stacks traded'] = len(log(sim))
    stat['level unknown'] += sim.run("local n = 0; for _ in pairs(UNCACHED) do n = n + 1 end; return n") > 0
print('  (the random run: %s)' % ', '.join('%s %s' % (k, v) for k, v in stat.items()))
check('L: 1500 random steps: the lists, the buttons and the saved picks always agree with the bags; nothing secure touched in combat', good)
check('L: ... and no unknown widget methods', not sim.missing(), sim.missing())

print('\n%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
