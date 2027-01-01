"""Paladin Reagents: paladins only, the list, taking over the paladin's list of Mage Reagents, the buying maths, vendor mishaps, the limits,
the window in every style, the commands.

Runs the real addon Lua in the widget simulation with a made-up vendor, bags and purse (see pr_sim.py).
    python tools/tests_paladinreagents.py            (writes a preview image to /tmp)
"""
import os, sys, re, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pr_sim import *

passed = failed = 0


def check(name, cond, extra=''):
    global passed, failed
    if cond:
        passed += 1
    else:
        failed += 1
    print(('PASS ' if cond else 'FAIL ') + name + (' ' + str(extra) if extra and not cond else ''))
    return cond


def arr(sim, code):
    return list(sim.run(code).values())


def chat(sim):
    return list(sim.run("return CHAT").values())


def chat_has(sim, text):
    return any(text in l for l in chat(sim))


def lua_str(t):
    return '"' + t.replace('\\', '\\\\').replace('"', '\\"') + '"'


NIL_ALL = set()


def note_nil(sim):
    NIL_ALL.update(arr(sim, "local t = {} for k in pairs(NILREADS) do t[#t + 1] = tostring(k) end return t"))


def tick(sim, n=200):
    return sim.run("return TICK(%d)" % n)


KINGS, DIVINITY = 21177, 17033
PAL_V = PALADIN_VENDOR
SER = r"""
function SER(v)
  if type(v) == "table" then
    local keys = {}
    for k in pairs(v) do keys[#keys + 1] = k end
    table.sort(keys, function(a, b) return tostring(a) < tostring(b) end)
    local out = {}
    for _, k in ipairs(keys) do out[#out + 1] = "[" .. SER(k) .. "]=" .. SER(v[k]) end
    return "{" .. table.concat(out, ",") .. "}"
  elseif type(v) == "string" then return string.format("%q", v)
  else return tostring(v) end
end
"""


def fresh(cls=('Paladin', 'PALADIN'), saved='', old='', style='firstclass', db='', setup='', after=''):
    """the suite, a world (items, bags, purse: setup), the addon logged in, then settings (after)"""
    sim = build(style, db, cls)
    sim.run(SER)
    if setup:
        sim.run(setup)
    load_reg(sim, saved, old)
    if after:
        sim.run(after)
    tick(sim)
    return sim


def on(sim, item, mx=None):
    sim.run("PaladinReagents.State().on[%d] = true" % item)
    if mx is not None:
        sim.run("PaladinReagents.SetMax(%d, %d)" % (item, mx))


def go(sim, items=PAL_V):
    sim.run("VENDOR(%s)" % items)
    tick(sim)


def calls(sim):
    return [(int(c['index']), c['q']) for c in sim.run("return BUYLOG").values()]


def have(sim, item):
    return int(sim.run("return HAVE(%d)" % item))


def money(sim):
    return int(sim.run("return MONEY"))


# ---------------------------------------------------------------- 1. the data, and the class gate
sim = fresh()
cnt = dict(sim.run("local t = {} for k, v in pairs(PaladinReagents_Data.classes) do t[k] = #v end return t").items())
check('data: the addon carries the list of the paladin and nothing else', cnt == {'PALADIN': 2}, cnt)
rows = arr(sim, "local t = {} for cls, l in pairs(PaladinReagents_Data.classes) do for _, r in ipairs(l) do t[#t + 1] = cls .. '|' .. r.id .. '|' .. tostring(r.n) .. '|' .. tostring(r.use) .. '|' .. tostring(r.stack) end end return t")
check('data: the two Symbols, with their numbers, names, use and stack size',
      sorted(rows) == sorted(['PALADIN|21177|Symbol of Kings|Greater Blessings|100', 'PALADIN|17033|Symbol of Divinity|Divine Intervention|5']), rows)
got = arr(sim, "local t = {} for i, r in ipairs(PaladinReagents.List()) do t[i] = r.n end return t")
check('list: a paladin sees Symbol of Kings first, then Symbol of Divinity', got == ['Symbol of Kings', 'Symbol of Divinity'], got)

# every other class: nothing is loaded, nothing is listed
OTHERS = [('Mage', 'MAGE'), ('Priest', 'PRIEST'), ('Shaman', 'SHAMAN'), ('Warrior', 'WARRIOR'), ('Warlock', 'WARLOCK'),
          ('Hunter', 'HUNTER'), ('Rogue', 'ROGUE'), ('Druid', 'DRUID')]
for cls in OTHERS:
    s_ = fresh(cls=cls)
    r = arr(s_, "return { tostring(PaladinReagents), tostring(PaladinReagents_Data), tostring(SlashCmdList['PALADINREAGENTS']), tostring(PaladinReagents_Toggle), tostring(MageSuite.registry.PaladinReagents), tostring(PaladinReagentsFrame), tostring(PaladinReagentsDB) }")
    check('%s: nothing of Paladin Reagents is loaded: no command, no page in the suite, no window, no saved data' % cls[1], r == ['nil'] * 7, r)
    order = arr(s_, "local t = {} for _, id in ipairs(MageSuite.order) do t[#t + 1] = id end return t")
    check('%s: it is not in the list of the suite' % cls[1], 'PaladinReagents' not in order, order)
    go(s_, "{ { id = 21177, price = 1000 } }")
    check('%s: a vendor visit buys nothing and says nothing' % cls[1], calls(s_) == [] and not chat_has(s_, 'Paladin Reagents'), chat(s_))
    check('%s: its key binding texts exist (the game lists the bindings on every class)' % cls[1],
          s_.run("return BINDING_HEADER_PALADINREAGENTS ~= nil and BINDING_NAME_PALADINREAGENTS_TOGGLE ~= nil") is True)

# ---------------------------------------------------------------- 2. saved data: by class, no names, and the takeover from Mage Reagents
sim = fresh()
check('first start: nothing is ticked, automatic buying is on', sim.run("local c = PaladinReagents.Config(); return next(PaladinReagents.State().on) == nil and c.auto and c.announce and c.shiftSkips and c.alpha == 1") is True)
on(sim, KINGS, 120)
sim.run("PaladinReagents.AddItem(2589)")
saved = sim.run("return SER(PaladinReagentsDB)")
check('saved: the settings are filed under the class token, not a character', '["PALADIN"]' in saved and 'Testchar' not in saved and 'Testrealm' not in saved, saved[:200])
check('saved: only cfg and class are stored at the top', arr(sim, "local t = {} for k in pairs(PaladinReagentsDB) do t[#t + 1] = k end table.sort(t) return t") == ['cfg', 'class'])
s3 = fresh(saved=saved)
check('saved: the paladin gets its ticks, maximum and added item back', s3.run("return PaladinReagents.State().on[21177] == true and PaladinReagents.MaxOf({ id = 21177 }) == 120 and PaladinReagents.State().custom[2589] == true") is True)

OLD = ('{ ["cfg"] = { ["auto"] = false, ["announce"] = false, ["shiftSkips"] = false, ["alpha"] = 0.5, ["freeSlots"] = 3, ["spend"] = 5, ["reserve"] = 7 },'
       ' ["class"] = { ["PALADIN"] = { ["on"] = { [21177] = true, [17033] = true }, ["max"] = { [21177] = 60, [17033] = 2 }, ["custom"] = { [2589] = true } },'
       ' ["ROGUE"] = { ["on"] = { [5140] = true }, ["max"] = { [5140] = 33 }, ["custom"] = {} },'
       ' ["MAGE"] = { ["on"] = { [17020] = true }, ["max"] = { [17020] = 40 }, ["custom"] = {} } } }')
sim = fresh(old=OLD)
st = sim.run("return { PaladinReagents.State().on[21177], PaladinReagents.State().on[17033], PaladinReagents.MaxOf({ id = 21177 }), PaladinReagents.MaxOf({ id = 17033 }), PaladinReagents.State().custom[2589] }")
check('takeover: the ticks, the maximums and the added item of the paladin list of Mage Reagents come over', list(st.values()) == [True, True, 60, 2, True], dict(st))
c = sim.run("local c = PaladinReagents.Config(); return { c.auto, c.announce, c.shiftSkips, c.alpha, c.freeSlots, c.spend, c.reserve }")
check('takeover: ... with the settings of the window (automatic buying, Shift, announce, opacity, limits)', list(c.values()) == [False, False, False, 0.5, 3, 5, 7], dict(c))
own = sim.run("return SER(PaladinReagentsDB)")
check('takeover: the lists of the other classes are not copied, and no names are stored', 'ROGUE' not in own and 'MAGE' not in own and '[5140]' not in own and '[17020]' not in own and 'Testchar' not in own and 'Testrealm' not in own, own[:300])
check('takeover: the data of Mage Reagents is not changed', sim.run("return SER(MageReagentsDB)") == sim.run("return SER(%s)" % OLD), sim.run("return SER(MageReagentsDB)")[:200])
sim.run("PaladinReagents.State().on[21177] = nil; PaladinReagents.State().custom[2589] = nil; PaladinReagents.SetMax(21177, 999); PaladinReagents.Config().alpha = 0.9")
check('takeover: it is a copy: what the paladin changes does not reach the tables of Mage Reagents', sim.run("local p = MageReagentsDB.class.PALADIN; return p.on[21177] == true and p.custom[2589] == true and p.max[21177] == 60 and MageReagentsDB.cfg.alpha == 0.5") is True)
# it happens once: later starts read the data of Paladin Reagents only
own = sim.run("return SER(PaladinReagentsDB)")
sim2 = fresh(saved=own, old=OLD)
check('takeover: it happens only on the first start (the paladin\'s own data wins afterwards)', sim2.run("return PaladinReagents.State().on[21177] == nil and PaladinReagents.State().custom[2589] == nil and PaladinReagents.MaxOf({ id = 21177 }) == 999 and PaladinReagents.Config().alpha == 0.9") is True)
# nothing to take
for label, o in (('no saved data of Mage Reagents at all', ''), ('a file without a paladin list', '{ ["cfg"] = {}, ["class"] = { ["MAGE"] = { ["on"] = { [17020] = true }, ["max"] = {}, ["custom"] = {} } } }'),
                 ('a file whose class entry is not a table', '{ ["class"] = { ["PALADIN"] = 5 } }'), ('a file that is not a table of classes', '{ ["class"] = "x" }'), ('something that is not a table', '"text"')):
    s_ = fresh(old=o)
    check('takeover: %s: the paladin starts with the defaults' % label, s_.run("local c = PaladinReagents.Config(); return next(PaladinReagents.State().on) == nil and next(PaladinReagents.State().custom) == nil and c.auto == true and c.alpha == 1 and #PaladinReagents.List() == 2") is True)
# damaged values are dropped
BAD = ('{ ["cfg"] = { ["auto"] = "yes", ["alpha"] = "x", ["freeSlots"] = 4, ["unknown"] = 9 }, ["class"] = { ["PALADIN"] = { ["on"] = { [21177] = "yes", [17033] = true, ["x"] = true },'
       ' ["max"] = { [21177] = -5, [17033] = 3, [2589] = 99999999, ["y"] = 1 }, ["custom"] = { [2589] = 1, [2512] = true, ["z"] = {} } } } }')
s_ = fresh(old=BAD)
chk = s_.run("local s = PaladinReagents.State(); local c = PaladinReagents.Config(); return { s.on[21177] == nil, s.on[17033] == true, s.max[21177] == nil, s.max[17033] == 3, s.max[2589] == nil, s.custom[2589] == nil, s.custom[2512] == true, c.auto == true, c.alpha == 1, c.freeSlots == 4, c.unknown == nil }")
check('takeover: only numbers and true/false are taken, wrong or damaged values are dropped', all(v is True for v in chk.values()), dict(chk))

# ---------------------------------------------------------------- 3. buying
sim = fresh()
go(sim)
check('buy: nothing is ticked, nothing is bought', calls(sim) == [] and money(sim) == 1000000)

sim = fresh()
on(sim, KINGS, 40)
go(sim)
check('buy: 40 Symbols of Kings came in one purchase (a stack holds 100)', have(sim, KINGS) == 40 and calls(sim) == [(1, 40)], calls(sim))
check('buy: the right gold was spent (40 x 10s)', money(sim) == 1000000 - 40000, money(sim))
check('buy: the report says what and how much', chat_has(sim, 'bought 40 Symbol of Kings for 4g.'), chat(sim))
check('buy: nothing is bought that was not ticked (the Linen Cloth the vendor also sells, the Symbol of Divinity)', have(sim, 2589) == 0 and have(sim, DIVINITY) == 0)

sim = fresh()
on(sim, DIVINITY, 5)
go(sim)
check('buy: 5 Symbols of Divinity (a stack of 5, 2g each)', have(sim, DIVINITY) == 5 and calls(sim) == [(2, 5)] and money(sim) == 1000000 - 100000, (calls(sim), money(sim)))
check('buy: ... and the report', chat_has(sim, 'bought 5 Symbol of Divinity for 10g.'), chat(sim))

sim = fresh()
on(sim, KINGS, 100); on(sim, DIVINITY, 5)
go(sim)
check('buy: both Symbols in one visit, in the order of the list', calls(sim) == [(1, 100), (2, 5)] and have(sim, KINGS) == 100 and have(sim, DIVINITY) == 5, calls(sim))

sim = fresh(setup="GIVE(21177, 15)")
on(sim, KINGS, 40)
go(sim)
check('maximum: 15 carried, 40 wanted: 25 are bought, the total is exactly 40', have(sim, KINGS) == 40 and calls(sim) == [(1, 25)], (have(sim, KINGS), calls(sim)))
for carried, mx in ((40, 40), (45, 40), (100, 100)):
    sim = fresh(setup="GIVE(21177, %d)" % carried)
    on(sim, KINGS, mx)
    go(sim)
    check('maximum: %d carried, maximum %d: nothing is bought' % (carried, mx), calls(sim) == [] and have(sim, KINGS) == carried)
sim = fresh()
on(sim, KINGS, 250)
go(sim)
check('maximum: 250 are bought as 100 + 100 + 50 (never more than a stack per call)', calls(sim) == [(1, 100), (1, 100), (1, 50)] and have(sim, KINGS) == 250, calls(sim))
sim = fresh(setup="GIVE(21177, 7)")
on(sim, KINGS, 0)
go(sim)
check('maximum: a maximum of 0 buys nothing', calls(sim) == [])
sim.run("PaladinReagents.State().on[21177] = true; PaladinReagents.SetMax(21177, 5000)")
check('maximum: the largest number that can be asked for is 1000', sim.run("return PaladinReagents.MaxOf({ id = 21177 })") == 1000)
sim.run("PaladinReagents.SetMax(21177, -4)")
check('maximum: a negative number becomes 0', sim.run("return PaladinReagents.MaxOf({ id = 21177 })") == 0)
sim = fresh()
check('maximum: the first suggestion is one stack (100 Kings, 5 Divinity); an entry with keep = 1 is suggested as 1',
      sim.run("return PaladinReagents.MaxOf({ id = 21177, stack = 100 }) == 100 and PaladinReagents.MaxOf({ id = 17033, stack = 5 }) == 5 and PaladinReagents.MaxOf({ id = 5060, stack = 1, keep = 1 }) == 1") is True)

# packs: a vendor that sells Symbols of Kings by 20
PACK = "{ { id = 21177, price = 3000, pack = 20 } }"
sim = fresh(setup="GIVE(21177, 30)")
on(sim, KINGS, 100)
go(sim, PACK)
check('packs: 30 carried, maximum 100: three whole packs, 90 in the bags, never over 100', have(sim, KINGS) == 90 and len(calls(sim)) == 3, (have(sim, KINGS), calls(sim)))
check('packs: a pack is bought without a quantity (the same on every client)', all(q is None for _, q in calls(sim)), calls(sim))
check('packs: the gold is 3 x 30s', money(sim) == 1000000 - 9000, money(sim))
check('packs: the report counts items, not packs', chat_has(sim, 'bought 60 Symbol of Kings for 90s.'), chat(sim))
sim = fresh()
on(sim, KINGS, 15)
go(sim, PACK)
check('packs: maximum 15 is below one pack, nothing is bought', calls(sim) == [] and have(sim, KINGS) == 0)
pl = sim.run("local p = PaladinReagents.Plan(); return { p.steps[1].skip, p.steps[1].units }")
check('packs: ... and the plan says why', pl[1] == 'pack' and pl[2] == 0, dict(pl))
sim.run("PaladinReagents.Run('manual')")
check('packs: ... and /preag buy tells it in words', chat_has(sim, 'one purchase would go past your maximum'), chat(sim))
sim = fresh(setup="SEMANTICS = 'packs'")
on(sim, KINGS, 100)
go(sim, PACK)
check('packs: the same result when the client counts packs (older meaning of the quantity)', have(sim, KINGS) == 100 and len(calls(sim)) == 5, (have(sim, KINGS), calls(sim)))
sim = fresh(setup="SEMANTICS = 'packs'")
on(sim, KINGS, 40)
go(sim)
check('packs: single items give the same result under both meanings of the quantity', have(sim, KINGS) == 40)

# ---------------------------------------------------------------- 4. limits
sim = fresh(setup="MONEY = 2500")
on(sim, KINGS, 40)
go(sim)
check('gold: 25s buys only two Symbols (10s each)', have(sim, KINGS) == 2 and money(sim) == 500, (have(sim, KINGS), money(sim)))
check('gold: the player is told that gold was the limit', chat_has(sim, 'Symbol of Kings: not enough gold'), chat(sim))
sim = fresh(after="PaladinReagents.Config().reserve = 99")
on(sim, KINGS, 40)
go(sim)
check('gold: "always keep 99 gold" leaves 1 gold to spend: 10 Symbols', have(sim, KINGS) == 10 and money(sim) == 990000, (have(sim, KINGS), money(sim)))
sim = fresh(after="PaladinReagents.Config().reserve = 100")
on(sim, KINGS, 40)
go(sim)
check('gold: "always keep" all the gold buys nothing', calls(sim) == [])
sim = fresh(after="PaladinReagents.Config().spend = 1")
on(sim, KINGS, 40)
on(sim, DIVINITY, 5)
go(sim)
check('spend: a limit of 1 gold per visit is shared by all reagents (10 Kings, no Divinity)', have(sim, KINGS) == 10 and have(sim, DIVINITY) == 0 and money(sim) == 990000, (have(sim, KINGS), have(sim, DIVINITY), money(sim)))
check('spend: ... and the player is told', chat_has(sim, 'the spending limit is reached'), chat(sim))
sim = fresh()
on(sim, KINGS, 40)
go(sim, "{ { id = 21177, price = 1000, avail = 7 } }")
check('stock: a vendor with 7 left sells 7', have(sim, KINGS) == 7)
check('stock: ... and the player is told', chat_has(sim, 'the vendor has no more'), chat(sim))
sim = fresh(setup="SETBAGS({2})")
on(sim, KINGS, 300)
go(sim)
check('room: two free slots hold 200 Symbols (stack of 100)', have(sim, KINGS) == 200, have(sim, KINGS))
check('room: ... and the player is told the bags are full', chat_has(sim, 'your bags are full'), chat(sim))
sim = fresh(setup="SETBAGS({2})", after="PaladinReagents.Config().freeSlots = 1")
on(sim, KINGS, 300)
go(sim)
check('room: "keep 1 slot free" leaves one slot: 100 Symbols', have(sim, KINGS) == 100, have(sim, KINGS))
sim = fresh(setup="SETBAGS({1}); GIVE(21177, 15)", after="PaladinReagents.Config().freeSlots = 1")
on(sim, KINGS, 300)
go(sim)
check('room: the 85 places left on a started stack are still used when no free slot is allowed', have(sim, KINGS) == 100, have(sim, KINGS))
sim = fresh(setup="SETBAGS({2})")
on(sim, KINGS, 300)
on(sim, DIVINITY, 5)
go(sim)
check('room: two reagents share the free slots (the first takes both, the second gets none)', have(sim, KINGS) == 200 and have(sim, DIVINITY) == 0, (have(sim, KINGS), have(sim, DIVINITY)))

sim = fresh()
on(sim, KINGS, 40)
go(sim, "{ { id = 21177, price = 100, ext = true } }")
check('currency: a vendor that wants tokens instead of gold is skipped', calls(sim) == [])
sim.run("PaladinReagents.Run('manual')")
check('currency: ... and the player is told', chat_has(sim, 'cannot be bought with gold here'), chat(sim))
sim = fresh()
on(sim, KINGS, 40)
go(sim, "{ { id = 2589, price = 50 } }")
sim.run("PaladinReagents.Run('manual')")
check('vendor: one that does not sell the ticked reagents buys nothing and says so', calls(sim) == [] and chat_has(sim, 'does not sell the reagents you ticked'), chat(sim))
sim = fresh()
on(sim, KINGS, 40)
go(sim, "{ { id = 21177, price = 1000 }, { id = 21177, price = 2000 } }")
check('vendor: an item listed twice is bought once (at the first slot)', have(sim, KINGS) == 40 and all(i == 1 for i, _ in calls(sim)), calls(sim))
sim = fresh(after="PaladinReagents.Config().auto = false")
on(sim, KINGS, 40)
go(sim, "{ { id = 21177, price = 1000 } }")
sim.run("local old = C_MerchantFrame.GetItemInfo; C_MerchantFrame.GetItemInfo = function() return nil end; PaladinReagents.Run('manual'); C_MerchantFrame.GetItemInfo = old")
check('vendor: prices that have not arrived yet buy nothing and say so', calls(sim) == [] and chat_has(sim, 'has not sent its prices yet'), chat(sim))

LEGACY8 = """C_MerchantFrame = nil
function GetMerchantItemInfo(i) local it = MERCHANT.items[i]; if not it then return nil end
  return ITEMS[it.id].name, 1, it.price, it.pack or 1, it.avail or -1, true, true, it.ext or false, nil, nil end"""
LEGACY7 = """C_MerchantFrame = nil
function GetMerchantItemInfo(i) local it = MERCHANT.items[i]; if not it then return nil end
  return ITEMS[it.id].name, 1, it.price, it.pack or 1, it.avail or -1, true, it.ext or false end"""
for label, code in (('8 values', LEGACY8), ('7 values', LEGACY7)):
    sim = fresh(setup=code)
    on(sim, KINGS, 40)
    go(sim)
    check('old game [%s]: GetMerchantItemInfo is used when the new function is missing' % label, have(sim, KINGS) == 40, (have(sim, KINGS), chat(sim)))
    sim = fresh(setup=code)
    on(sim, KINGS, 40)
    go(sim, "{ { id = 21177, price = 1000, ext = true } }")
    check('old game [%s]: a price in tokens is still skipped' % label, calls(sim) == [])

# ---------------------------------------------------------------- 5. when it happens
sim = fresh()
on(sim, KINGS, 40)
go(sim)
n = len(calls(sim))
sim.run("FIRE('BAG_UPDATE_DELAYED'); FIRE('MERCHANT_UPDATE'); FIRE('GET_ITEM_INFO_RECEIVED', 21177)")
tick(sim)
check('visit: one automatic pass per vendor visit (updates do not start another)', len(calls(sim)) == n and have(sim, KINGS) == 40)
sim.run("LEAVE()")
tick(sim)
sim.run("PaladinReagents.SetMax(21177, 60)")
go(sim)
check('visit: the next visit tops up again (maximum raised to 60)', have(sim, KINGS) == 60, have(sim, KINGS))
sim = fresh(setup="SHIFT = true")
on(sim, KINGS, 40)
go(sim)
check('shift: holding Shift while the vendor opens skips the automatic buying', calls(sim) == [] and have(sim, KINGS) == 0)
sim.run("SHIFT = false; PaladinReagents.Run('manual')")
tick(sim)
check('shift: ... and the Buy now button / command still works', have(sim, KINGS) == 40)
sim = fresh(setup="SHIFT = true", after="PaladinReagents.Config().shiftSkips = false")
on(sim, KINGS, 40)
go(sim)
check('shift: with the option off Shift does nothing', have(sim, KINGS) == 40)
sim = fresh(after="PaladinReagents.Config().auto = false")
on(sim, KINGS, 40)
go(sim)
check('auto off: opening a vendor buys nothing', calls(sim) == [])
sim.run("SlashCmdList['PALADINREAGENTS']('buy')")
tick(sim)
check('auto off: /preag buy buys at the open vendor', have(sim, KINGS) == 40)
sim = fresh(after="PaladinReagents.Config().auto = false")
on(sim, KINGS, 40)
sim.run("SlashCmdList['PALADINREAGENTS']('buy')")
check('manual: /preag buy without a vendor says so', chat_has(sim, 'open a vendor first'), chat(sim))
sim = fresh(after="PaladinReagents.Config().auto = false")
on(sim, KINGS, 250)
go(sim)
sim.run("PaladinReagents.Run('manual')")
busy_now = sim.run("return PaladinReagents.Busy()")
sim.run("CHAT = {}; PaladinReagents.Run('manual')")
check('manual: a second request while buying is refused politely', busy_now is True and chat_has(sim, 'still buying'), chat(sim))
tick(sim)
check('manual: ... and the first one finishes', sim.run("return PaladinReagents.Busy()") is False and have(sim, KINGS) == 250)

# ---------------------------------------------------------------- 6. when things go wrong
sim = fresh()
on(sim, KINGS, 250)
sim.run("VENDOR(%s)" % PAL_V)
sim.run("TICK(1)")                                    # first purchase made
sim.run("MONEY = 500")
tick(sim)
check('mishap: the gold runs out between two purchases: the run stops', have(sim, KINGS) == 100 and calls(sim) == [(1, 100)], (have(sim, KINGS), calls(sim)))
check('mishap: ... and the player is told what was bought and why it stopped', chat_has(sim, 'stopped because you ran out of gold') and chat_has(sim, 'bought 100 Symbol of Kings'), chat(sim))
sim = fresh()
on(sim, KINGS, 250)
sim.run("VENDOR(%s)" % PAL_V)
sim.run("TICK(1)")
sim.run("LEAVE()")
tick(sim)
check('mishap: closing the vendor window stops the run', have(sim, KINGS) == 100 and calls(sim) == [(1, 100)], (have(sim, KINGS), calls(sim)))
check('mishap: ... and says so', chat_has(sim, 'the vendor window was closed'), chat(sim))
sim = fresh(setup="LIMIT_ITEMS = 100")
on(sim, KINGS, 300)
go(sim)
check('mishap: the game says the bags are full: the run stops', have(sim, KINGS) == 100 and len(calls(sim)) <= 3, (have(sim, KINGS), calls(sim)))
check('mishap: ... and the player is told', chat_has(sim, 'stopped because your bags are full'), chat(sim))
sim = fresh(after="PaladinReagents.Config().auto = false")
on(sim, KINGS, 40)
on(sim, DIVINITY, 5)
go(sim, "{ { id = 17033, price = 20000 }, { id = 21177, price = 1000 } }")
sim.run("PaladinReagents.Run('manual')")
sim.run("TICK(1)")
sim.run("local a, b = MERCHANT.items[1], MERCHANT.items[2]; MERCHANT.items[1], MERCHANT.items[2] = b, a")      # the vendor's list moves
tick(sim)
check('mishap: the vendor list changed between two purchases: the item is found again', have(sim, KINGS) == 40 and have(sim, DIVINITY) == 5, (have(sim, KINGS), have(sim, DIVINITY), calls(sim)))
sim = fresh(after="PaladinReagents.Config().announce = false")
on(sim, KINGS, 40)
go(sim)
check('announce off: no "bought" line', not chat_has(sim, 'bought') and have(sim, KINGS) == 40, chat(sim))
sim = fresh(setup="MONEY = 2500", after="PaladinReagents.Config().announce = false")
on(sim, KINGS, 40)
go(sim)
check('announce off: problems are still told', chat_has(sim, 'not enough gold') and not chat_has(sim, 'bought 2 '), chat(sim))
check('money: 0c / 1s / 1g / mixed', arr(fresh(), "return { PaladinReagents.Money(0), PaladinReagents.Money(100), PaladinReagents.Money(10000), PaladinReagents.Money(12345) }") == ['0c', '1s', '1g', '1g 23s 45c'])

# ---------------------------------------------------------------- 7. custom items, commands
sim = fresh()
cmd = lambda t: sim.run("SlashCmdList['PALADINREAGENTS'](%s)" % lua_str(t))
cmd('add |cffffffff|Hitem:2589::::::::|h[Linen Cloth]|h|r')
check('add: an item link adds the item', sim.run("return PaladinReagents.State().custom[2589]") is True and sim.run("return #PaladinReagents.List()") == 3)
cmd('add 2512')
check('add: a plain item number works too', sim.run("return PaladinReagents.State().custom[2512]") is True and sim.run("return #PaladinReagents.List()") == 4)
cmd('add 2512')
check('add: adding it again is refused', chat_has(sim, 'already in the list'))
cmd('add 21177')
check('add: an item that is already a Symbol of the paladin is refused', sim.run("return #PaladinReagents.List()") == 4)
cmd('add')
check('add: no item says how to use it', chat_has(sim, 'use /preag add'))
on(sim, 2589, 60)
go(sim, "{ { id = 2589, price = 50 } }")
check('add: an added item is bought like the others (60 linen cloth)', have(sim, 2589) == 60, have(sim, 2589))
cmd('remove linen')
check('remove: by a part of its name', sim.run("return PaladinReagents.State().custom[2589]") is None and sim.run("return PaladinReagents.State().on[2589]") is None and sim.run("return #PaladinReagents.List()") == 3)
cmd('remove symbol of kings')
check('remove: the Symbols cannot be removed', sim.run("return #PaladinReagents.List()") == 3 and chat_has(sim, 'only items you added yourself'))
cmd('set kings 55')
check('set: /preag set NAME NUMBER sets the maximum and ticks it', sim.run("return PaladinReagents.MaxOf({ id = 21177 }) == 55 and PaladinReagents.State().on[21177] == true") is True)
cmd('set kings 0')
check('set: 0 switches it off', sim.run("return PaladinReagents.State().on[21177]") is None and chat_has(sim, 'switched off'))
cmd('set symbol 20')
check('set: a name that fits two reagents asks for more', chat_has(sim, '2 reagents match'), chat(sim))
cmd('set divinity 3')
check('set: a part of the name is enough (divinity)', sim.run("return PaladinReagents.MaxOf({ id = 17033 }) == 3 and PaladinReagents.State().on[17033] == true") is True)
cmd('set nothing 20')
check('set: an unknown name is told', chat_has(sim, 'no reagent with that name'))
cmd('set kings')
check('set: a missing number shows the usage, with a Paladin example', chat_has(sim, 'use /preag set NAME NUMBER') and chat_has(sim, 'kings 100'))
cmd('all 15')
check('all: /preag all NUMBER sets every maximum', sim.run("local ok = true for _, r in ipairs(PaladinReagents.List()) do if PaladinReagents.MaxOf(r) ~= 15 then ok = false end end return ok") is True)
cmd('all x')
check('all: a word instead of a number shows the usage', chat_has(sim, 'use /preag all NUMBER'))
sim.run("CHAT = {}")
cmd('list')
check('list: one line per reagent with its tick, maximum and count', len(chat(sim)) == 3 and 'Symbol of Kings' in chat(sim)[0] and '[ ]' in chat(sim)[0], chat(sim))
cmd('off')
check('off: automatic buying switched off', sim.run("return PaladinReagents.Config().auto") is False)
cmd('on')
check('on: ... and on again', sim.run("return PaladinReagents.Config().auto") is True)
cmd('reset')
check('reset: without "confirm" nothing is cleared', sim.run("return PaladinReagents.State().custom[2512]") is True and chat_has(sim, 'reset confirm'))
cmd('reset confirm')
check('reset: with "confirm" the list starts again (no ticks, no added items)', sim.run("local s = PaladinReagents.State() return next(s.on) == nil and next(s.custom) == nil and next(s.max) == nil and #PaladinReagents.List() == 2") is True)
sim.run("CHAT = {}")
cmd('debug')
check('debug: shows the class and the game functions that are used', chat_has(sim, 'class PALADIN') and chat_has(sim, 'C_MerchantFrame.GetItemInfo=true'), chat(sim))
go(sim)
sim.run("CHAT = {}")
cmd('debug')
check('debug: with a vendor open it also lists what would be bought', chat_has(sim, 'this vendor sells'), chat(sim))
sim.run("CHAT = {}")
cmd('help')
check('help: an unknown word shows the commands', chat_has(sim, '/preag buy') and chat_has(sim, '/preag add'))
sim.run("CHAT = {}")
cmd('')
check('empty: /preag opens the window', sim.run("return PaladinReagentsFrame ~= nil and PaladinReagentsFrame:IsShown()") is True)
cmd('')
check('empty: ... and closes it again', sim.run("return PaladinReagentsFrame:IsShown()") is False)
sim = fresh()
sim.run("SlashCmdList['PALADINREAGENTS']('') ; PaladinReagents.Toggle()")
check('long command: /paladinreagents is the same command', sim.run("return SLASH_PALADINREAGENTS2") == '/paladinreagents' and sim.run("return SLASH_PALADINREAGENTS1") == '/preag')
check('parse: item links and numbers', arr(fresh(), "return { PaladinReagents.ParseItem('|Hitem:21177::::|h[x]|h'), PaladinReagents.ParseItem(' 2589 '), PaladinReagents.ParseItem('kings') or 0 }") == [21177, 2589, 0])

# ---------------------------------------------------------------- 8. the window, in every style
STYLES = (('firstclass', '', 'First Class'), ('miami', '', 'Miami'), ('firstclass', ', theme = false', 'plain'))
for style, db, label in STYLES:
    sim = fresh(style=style, db=db, setup="ITEM(2515, 'Sharp Arrow', 200); ITEM(5173, 'Deathweed'); ITEM(2928, 'Dust of Decay'); ITEM(8924, 'Dust of Deterioration'); ITEM(2930, 'Essence of Pain'); ITEM(8923, 'Essence of Agony'); ITEM(3777, 'Lethargy Root'); ITEM(3372, 'Leaded Vial'); ITEM(8925, 'Crystal Vial'); GIVE(21177, 23)",
                after="for _, id in ipairs({ 2928, 2930, 3371, 3372, 3777, 5173, 8923, 8924, 8925 }) do PaladinReagents.AddItem(id) end")
    sim.run("PaladinReagents.Toggle()")
    tick(sim)
    shown = sim.run("return PaladinReagentsFrame:IsShown()") is True
    fc = sim.run("return PaladinReagentsFrame.fcui ~= nil")
    check('window [%s]: opens%s' % (label, ' with the First Class art' if style == 'firstclass' and not db else ''), shown and (fc is True) == (style == 'firstclass' and not db), (shown, fc))
    names = arr(sim, "local t = {} for i = 1, 11 do local r = PaladinReagentsFrame.rows[i]; t[i] = r:IsShown() and r.name:GetText() or '-' end return t")
    check('window [%s]: eleven rows (the two Symbols of the paladin, then nine added items), in the order of the list' % label, names[0] == 'Symbol of Kings' and names[1] == 'Symbol of Divinity' and names[2] == 'Dust of Decay' and names[10] == 'Crystal Vial' and '-' not in names, names)
    have_txt = sim.run("return PaladinReagentsFrame.rows[1].have:GetText()")
    check('window [%s]: the first row shows the 23 Symbol of Kings in the bags' % label, have_txt == '23', have_txt)
    sim.run("PaladinReagentsFrame.rows[1]:Fire('OnClick', 'LeftButton')")
    check('window [%s]: clicking a row ticks it' % label, sim.run("return PaladinReagents.State().on[21177]") is True)
    sim.run("PaladinReagentsFrame.rows[1]:Fire('OnClick', 'LeftButton')")
    check('window [%s]: ... and unticks it' % label, sim.run("return PaladinReagents.State().on[21177]") is None)
    sim.run("PaladinReagentsFrame.rows[1].plus:Fire('OnClick')")
    check('window [%s]: "+" raises the maximum (100, a full stack) by one and ticks the row' % label, sim.run("return PaladinReagents.MaxOf({ id = 21177 }) == 101 and PaladinReagents.State().on[21177] == true") is True)
    sim.run("SHIFT = true; PaladinReagentsFrame.rows[1].plus:Fire('OnClick'); SHIFT = false")
    check('window [%s]: Shift and "+" raises it by ten' % label, sim.run("return PaladinReagents.MaxOf({ id = 21177 })") == 111)
    sim.run("PaladinReagentsFrame.rows[1].minus:Fire('OnClick')")
    check('window [%s]: "-" lowers it by one' % label, sim.run("return PaladinReagents.MaxOf({ id = 21177 })") == 110)
    sim.run("local e = PaladinReagentsFrame.rows[1].edit; e:SetText('1'); e:Fire('OnEditFocusLost'); PaladinReagentsFrame.rows[1].minus:Fire('OnClick')")
    check('window [%s]: lowering the maximum to 0 unticks the row' % label, sim.run("return PaladinReagents.MaxOf({ id = 21177 }) == 0 and PaladinReagents.State().on[21177] == nil") is True)
    sim.run("local e = PaladinReagentsFrame.rows[1].edit; e:SetText('77'); e:Fire('OnEditFocusLost')")
    check('window [%s]: typing a number sets the maximum and ticks the row' % label, sim.run("return PaladinReagents.MaxOf({ id = 21177 }) == 77 and PaladinReagents.State().on[21177] == true") is True)
    shown_max = sim.run("return PaladinReagentsFrame.rows[1].edit:GetText()")
    check('window [%s]: the box shows the maximum' % label, shown_max == '77', shown_max)
    sim.run("PaladinReagentsFrame.tickAll:Fire('OnClick')")
    check('window [%s]: Tick all' % label, sim.run("local n = 0 for _ in pairs(PaladinReagents.State().on) do n = n + 1 end return n") == 11)
    sim.run("PaladinReagentsFrame.untickAll:Fire('OnClick')")
    check('window [%s]: Untick all' % label, sim.run("return next(PaladinReagents.State().on)") is None)
    sim.run("PaladinReagentsFrame.setBox:SetText('30'); PaladinReagentsFrame.setButton:Fire('OnClick')")
    check('window [%s]: "Every maximum" sets all of them' % label, sim.run("local ok = true for _, r in ipairs(PaladinReagents.List()) do if PaladinReagents.MaxOf(r) ~= 30 then ok = false end end return ok") is True)
    sim.run("PaladinReagentsFrame.autoChip:Fire('OnClick')")
    check('window [%s]: the switch turns automatic buying off' % label, sim.run("return PaladinReagents.Config().auto") is False and 'OFF' in sim.run("return PaladinReagentsFrame.autoChip.fs:GetText()"))
    sim.run("PaladinReagentsFrame.autoChip:Fire('OnClick')")
    # added items, scrolling
    sim.run("CURSOR = { 'item', 2589 }; PaladinReagentsFrame.dropBox:Fire('OnReceiveDrag')")
    check('window [%s]: an item dropped on the box joins the list' % label, sim.run("return PaladinReagents.State().custom[2589]") is True and sim.run("return #PaladinReagents.List()") == 12 and sim.run("return CURSOR") is None)
    sim.run("CURSOR = nil; PaladinReagentsFrame.dropBox:Fire('OnReceiveDrag')")
    check('window [%s]: dropping nothing tells how it works' % label, chat_has(sim, 'pick up an item'))
    sim.run("PaladinReagents.AddItem(2512); PaladinReagents.AddItem(2515); PaladinReagentsFrame.Refresh()")
    sim.run("PaladinReagentsFrame:Fire('OnMouseWheel', -1)")
    check('window [%s]: the wheel scrolls the list by three' % label, sim.run("return PaladinReagentsFrame.Offset()") == 3)
    first = sim.run("return PaladinReagentsFrame.rows[1].name:GetText()")
    check('window [%s]: ... and the rows follow (the fourth entry, the second added item, is on top)' % label, first == 'Sharp Arrow', first)
    sim.run("PaladinReagentsFrame:Fire('OnMouseWheel', -1); PaladinReagentsFrame:Fire('OnMouseWheel', -1); PaladinReagentsFrame:Fire('OnMouseWheel', -1)")
    check('window [%s]: it cannot scroll past the end (14 in the list: 3 below)' % label, sim.run("return PaladinReagentsFrame.Offset()") == 3, sim.run("return PaladinReagentsFrame.Offset()"))
    check('window [%s]: an added item shows "added by you" and a remove button' % label, sim.run("local r = PaladinReagentsFrame.rows[11]; return r.entry.custom == true and r.del:IsShown() == true and r.use:GetText()") == 'added by you')
    sim.run("PaladinReagentsFrame.rows[11]:Fire('OnClick', 'RightButton')")
    check('window [%s]: right-clicking an added item removes it' % label, sim.run("return #PaladinReagents.List()") == 13)
    sim.run("PaladinReagentsFrame:Fire('OnMouseWheel', 5)")
    check('window [%s]: scrolling back to the top' % label, sim.run("return PaladinReagentsFrame.Offset()") == 0)
    sim.run("PaladinReagentsFrame.rows[1]:Fire('OnClick', 'RightButton')")
    check('window [%s]: right-clicking a Symbol of the paladin does nothing' % label, sim.run("return #PaladinReagents.List()") == 13)
    # tooltips, vendor
    sim.run("PaladinReagentsFrame.rows[1]:Fire('OnEnter')")
    tip = arr(sim, "return TIP.lines")
    check('window [%s]: hovering a row shows its name and numbers' % label, any('Symbol of Kings' in t for t in tip) and any('Keep up to' in t for t in tip), tip)
    sim.run("PaladinReagentsFrame.rows[1]:Fire('OnLeave')")
    sim.run("PaladinReagents.State().on[21177] = true; PaladinReagents.SetMax(21177, 60); PaladinReagents.Config().auto = false")
    sim.run("VENDOR(%s)" % ("{ { id = 21177, price = 25 }, { id = 3371, price = 20, pack = 5 } }"))
    tick(sim)
    add = sim.run("return PaladinReagentsFrame.rows[1].add:GetText()")
    foot1, foot2 = sim.run("return PaladinReagentsFrame.Foot()")
    check('window [%s]: with a vendor open a row shows what would be bought (+37)' % label, add == '+37', add)
    check('window [%s]: ... and the line below the list says so, with the price' % label, 'This vendor:' in foot1 and '37 Symbol of Kings' in foot1 and 'press Buy now' in foot1, foot1)
    sim.run("PaladinReagentsFrame.buyButton:Fire('OnClick')")
    tick(sim)
    check('window [%s]: Buy now buys' % label, have(sim, 21177) == 60, have(sim, 21177))
    foot1, foot2 = sim.run("return PaladinReagentsFrame.Foot()")
    check('window [%s]: ... and the window tells what the last visit did' % label, 'Last visit:' in foot2 and 'bought 37 Symbol of Kings' in foot2, foot2)
    add = sim.run("return PaladinReagentsFrame.rows[1].add:GetText()")
    check('window [%s]: the preview is empty afterwards' % label, add == '', add)
    sim.run("LEAVE()")
    tick(sim)
    foot1, _ = sim.run("return PaladinReagentsFrame.Foot()")
    check('window [%s]: with no vendor the line says how it works' % label, 'No vendor is open' in foot1, foot1)
    # escape
    sim.run("SHIFT = false; PaladinReagentsFrame:Fire('OnKeyDown', 'A')")
    check('window [%s]: other keys go on to the game' % label, sim.run("return PaladinReagentsFrame:IsShown() and PaladinReagentsFrame._prop") is True)
    sim.run("PaladinReagentsFrame:Fire('OnKeyDown', 'ESCAPE')")
    check('window [%s]: Escape closes it and goes no further' % label, sim.run("return PaladinReagentsFrame:IsShown()") is False and sim.run("return PaladinReagentsFrame._prop") is False)
    miss = sim.missing()
    note_nil(sim)
    check('window [%s]: only methods that the simulation does not draw are unknown' % label, set(miss) <= {'SetNumeric', 'HasFocus', 'SetTextInsets', 'SetAutoFocus', 'SetTextColor', 'SetFont', 'SetMaxLetters', 'SetJustifyH', 'SetEnabled', 'SetDesaturated', 'SetWordWrap', 'HighlightText', 'ClearFocus', 'SetShown', 'SetFontString', 'RegisterForClicks', 'RegisterForDrag', 'SetClampedToScreen', 'SetBackdrop', 'SetBackdropBorderColor', 'EnableMouseWheel', 'SetTexCoord', 'SetHyperlink'}, miss)

# a paladin whose ticks are removed: a vendor visit with nothing ticked does nothing
sim = fresh()
sim.run("PaladinReagents.State().on = {}")
go(sim)
check('nothing ticked: a vendor visit does nothing', calls(sim) == [])

# ---------------------------------------------------------------- 9. fallbacks, the suite page
sim = fresh(after="MageSuite.FirstClass.BuildPR = function() error('no art') end")
sim.run("CHAT = {}; PaladinReagents.Toggle()")
check('fallback: First Class art that cannot be built falls back to the Miami look and says so', sim.run("return PaladinReagentsFrame:IsShown() and PaladinReagentsFrame.fcui == nil") is True and chat_has(sim, 'First Class look could not be built'), chat(sim))
sim = fresh(after="MageSuite.FirstClass.BuildPR = function() return nil, 'picture missing' end")
sim.run("PaladinReagents.Toggle()")
check('fallback: a build that returns nothing falls back too', sim.run("return PaladinReagentsFrame:IsShown() and PaladinReagentsFrame.fcui == nil") is True)
sim = fresh()
sim.run("PaladinReagents.Toggle()")
check('First Class: the window is built from the paladin\'s own sign (pr_title) and layout (FC.PR)', sim.run("return MageSuite.FirstClass.prUI ~= nil and MageSuite.FirstClass.prError == nil and PaladinReagentsFrame.fcui ~= nil") is True)

sim = Sim(bundle=BUNDLE)
sim.run("LIB_N0 = #ALL")
sim.run(STUBS)
sim.run(SER)
sim.run("CLASSNAME, CLASSFILE = 'Paladin', 'PALADIN'")
load_reg(sim)
tick(sim)
sim.run("PaladinReagents.Toggle()")
check('standalone: works without the Addon Suite (plain window)', sim.run("return PaladinReagentsFrame:IsShown()") is True and sim.run("return MageSuite") is None)
on(sim, KINGS, 40)
go(sim)
check('standalone: and buys', have(sim, KINGS) == 40)
items, ties = sim.dump()
save(sim.render(window(sim), items=items), '/tmp/pr_standalone.png')

sim = fresh()
reg = sim.run("local r = MageSuite.registry.PaladinReagents; return { r ~= nil, r and r.title, r and #r.options, r and #r.commands, r and r.icon, r and r.notes }")
check('suite: registered as "Paladin Reagents" with options and commands', reg[1] is True and reg[2] == 'Paladin Reagents' and reg[3] >= 9 and reg[4] >= 8, dict(reg))
check('suite: ... with the icon of the Symbol of Kings and a note that says "for paladins"', reg[5] == 'Interface\\Icons\\INV_Misc_SymbolofKings_01' and 'For paladins.' in reg[6] and 'Symbol of Kings' in reg[6], dict(reg))
check('suite: its commands in the list are the /preag ones', all(c.startswith('/preag') for c in arr(sim, "return MageSuite.registry.PaladinReagents.commands")))
sim.run("MageSuite.registry.PaladinReagents.open()")
check('suite: its page opens the list', sim.run("return PaladinReagentsFrame:IsShown()") is True)
r = sim.run("""
local o = MageSuite.registry.PaladinReagents.options
local want = { ["Holding Shift while I open a vendor skips buying"] = false, ["Tell me in chat what was bought"] = false }
for _, x in ipairs(o) do if x.type == "toggle" and want[x.label] ~= nil then x.set(false); want[x.label] = x.get() end end
MageSuite.registry.PaladinReagents.switch.set(false)                      -- (the ON/OFF button of the page: automatic buying)
local c = PaladinReagents.Config()
local steps = {}
for _, x in ipairs(o) do
  if x.type == "stepper" then x.set(x.max); steps[#steps + 1] = tostring(x.get()) end
end
return { toggles = tostring(c.auto) .. "/" .. tostring(c.shiftSkips) .. "/" .. tostring(c.announce), steps = table.concat(steps, ","), free = c.freeSlots, spend = c.spend, reserve = c.reserve, alpha = c.alpha }
""")
check('suite: the toggles read and write the settings (and the ON/OFF button is the automatic buying)', r['toggles'] == 'false/false/false', dict(r))
dot = sim.run("local on, why = MageSuite.IsActive('PaladinReagents'); return { on, why }")
check('suite dot: automatic buying off = grey, with the reason', dot[1] is False and 'Automatic buying at vendors is switched off' in dot[2], dict(dot))
sim.run("SlashCmdList['PALADINREAGENTS']('on')")
check('suite dot: /preag on = green', sim.run("local on = MageSuite.IsActive('PaladinReagents'); return on") is True)
sim.run("SlashCmdList['PALADINREAGENTS']('off')")
check('suite dot: /preag off = grey', sim.run("local on = MageSuite.IsActive('PaladinReagents'); return on") is False)
check('suite: the steppers read and write (free slots, spend, keep gold, opacity)', r['steps'] == '10,1000,1000,100' and r['free'] == 10 and r['spend'] == 1000 and r['reserve'] == 1000, dict(r))
sim.run("local o = MageSuite.registry.PaladinReagents.options; for _, x in ipairs(o) do if x.type == 'stepper' and x.fmt == '%d%%' then x.set(40) end end")
check('suite: the opacity setting reaches the window', abs(sim.run("return PaladinReagents.Config().alpha") - 0.4) < 1e-9)
sim.run("MageSuite.registry.PaladinReagents.open()")
check('suite: the Open button of its page closes the window again', sim.run("return PaladinReagentsFrame:IsShown()") is False)
sim.run("PaladinReagents.Config().freeSlots = 0")
# the paladin addons sit side by side in the suite
sim = make_suite = fresh(setup="")
check('suite: Paladin Reagents is known to the taint report (it is one of ours)', 'PaladinReagents' in open(ROOT + '/MageSuite/MageSuite.lua', encoding='utf-8').read() and '^PaladinReagents' in open(ROOT + '/MageSuite/MageSuite.lua', encoding='utf-8').read())

# ---------------------------------------------------------------- 10. both reagent addons installed (every character of an account has both folders)
def both(cls, old=''):
    """the suite and both reagent addons, loaded in the order of the game (alphabetical by folder), then the login"""
    sim = build('firstclass', '', cls)
    sim.run(SER)
    sim.run("MageReagentsDB = %s; PaladinReagentsDB = nil" % (old or 'nil'))
    for f in ('MageReagents/MageReagentsData.lua', 'MageReagents/MageReagents.lua', 'PaladinReagents/PaladinReagentsData.lua', 'PaladinReagents/PaladinReagents.lua'):
        sim.load(ROOT + '/' + f)
    sim.run("FIRE('PLAYER_LOGIN')")
    tick(sim)
    return sim


def who(sim):
    return arr(sim, "local t = {} for _, id in ipairs(MageSuite.order) do t[#t + 1] = id end return t")


sim = both(('Mage', 'MAGE'))
check('both installed: on a mage only Mage Reagents is in the suite, with its command, and nothing was said', who(sim) == ['MageReagents'] and sim.run("return SlashCmdList['MAGEREAGENTS'] ~= nil and SlashCmdList['PALADINREAGENTS'] == nil") is True and chat(sim) == [], (who(sim), chat(sim)))
sim = both(('Paladin', 'PALADIN'), OLD)
check('both installed: on a paladin only Paladin Reagents is in the suite, with its command, and nothing was said', who(sim) == ['PaladinReagents'] and sim.run("return SlashCmdList['PALADINREAGENTS'] ~= nil and SlashCmdList['MAGEREAGENTS'] == nil") is True and chat(sim) == [], (who(sim), chat(sim)))
check('both installed: on a paladin the list of Mage Reagents was taken over, and the other addon\'s file is as it was',
      sim.run("return PaladinReagents.State().on[21177] == true and PaladinReagents.MaxOf({ id = 21177 }) == 60 and MageReagents == nil") is True and sim.run("return SER(MageReagentsDB)") == sim.run("return SER(%s)" % OLD))
sim.run("PaladinReagents.Toggle()")
check('both installed: the paladin\'s window opens and there is no window of Mage Reagents', sim.run("return PaladinReagentsFrame:IsShown() and MageReagentsFrame == nil") is True)
for cls in (('Warlock', 'WARLOCK'), ('Rogue', 'ROGUE'), ('Priest', 'PRIEST')):
    sim = both(cls, OLD)
    check('both installed: on a %s neither is in the suite and nothing was said' % cls[1].lower(), who(sim) == [] and chat(sim) == [], (who(sim), chat(sim)))

# ---------------------------------------------------------------- 11. files
base = ROOT + '/PaladinReagents'
src = {p: open(p, 'rb').read().decode('utf-8', 'ignore') for p in glob.glob(base + '/*') + [ROOT + '/tools/pr_sim.py', ROOT + '/tools/tests_paladinreagents.py', ROOT + '/art/pr_art.py']}
toc = src[base + '/PaladinReagents.toc']
check('files: the toc has the interface number, a title, the saved variables and no author', '## Interface: 16001' in toc and '## Title: Paladin Reagents' in toc and '## SavedVariables: PaladinReagentsDB' in toc and not re.search(r'##\s*Author', toc), toc[:300])
check('files: the toc puts it in the group of the suite, with an icon, and says that it is for paladins', '## Group: MageSuite' in toc and '## IconTexture: Interface\\Icons\\INV_Misc_SymbolofKings_01' in toc and 'For paladins.' in toc and '## OptionalDeps: MageSuite' in toc, toc)
listed = [l.strip() for l in toc.splitlines() if l.strip() and not l.startswith('#')]
check('files: every file named in the toc exists', all(os.path.exists(base + '/' + f) for f in listed) and listed == ['PaladinReagentsData.lua', 'PaladinReagents.lua'], listed)
bind = src[base + '/Bindings.xml']
check('files: the key binding is declared, and runs its function only if it exists (on other classes the addon is not loaded)', 'PALADINREAGENTS_TOGGLE' in bind and 'if PaladinReagents_Toggle then PaladinReagents_Toggle() end' in bind)
mage = fresh(cls=('Mage', 'MAGE'))
check('files: on a mage the key binding runs without an error', mage.run("local f = loadstring('if PaladinReagents_Toggle then PaladinReagents_Toggle() end'); return pcall(f)") is True)
check('files: the key binding is not bound twice and is in the game\'s addon category', bind.count('<Binding ') == 1 and 'category="ADDONS"' in bind)
check('files: the binding texts exist', sim.run("return BINDING_NAME_PALADINREAGENTS_TOGGLE ~= nil and BINDING_HEADER_PALADINREAGENTS ~= nil") is True)
data_src = src[base + '/PaladinReagentsData.lua']
check('files: the data file sets the binding texts first and then stops on every class but the paladin', data_src.index('BINDING_HEADER_PALADINREAGENTS') < data_src.index('if class ~= "PALADIN" then return end') < data_src.index('PaladinReagents_Data = {'))
lua_src = src[base + '/PaladinReagents.lua']
code_only = re.sub(r'--[^\n]*', '', lua_src)                    # (comments may talk about these)
bad = [w for w in ('UISpecialFrames', 'StaticPopupDialogs', 'hooksecurefunc', 'HookScript', 'securecall', 'RegisterAttributeDriver') if w in code_only]
check('taint: no writes into the game\'s tables, no hooks', bad == [], bad)
check('taint: Escape is handled by its own key handler', 'SetPropagateKeyboardInput' in lua_src and 'ESCAPE' in lua_src)
mr = [l.strip() for l in code_only.splitlines() if 'MageReagentsDB' in l]
check('other addon: the saved variables of Mage Reagents are only read (rawget), and only when the paladin has no data of its own yet',
      len(mr) == 1 and 'rawget(_G, "MageReagentsDB")' in mr[0] and not re.search(r'MageReagentsDB\s*=', code_only) and 'if isNew then TakeOverFromMageReagents() end' in code_only, mr)
leftovers = [w for w in ('Arcane', 'Teleportation', 'Rune of', '/mreg', 'MAGEREAGENTS', 'BuildMR', 'FC.MR') if w in lua_src or w in data_src]
check('files: nothing of the mage is left in the paladin addon', leftovers == [], leftovers)
check('art: the neon sign and its texture exist (and the hub knows the sign)', os.path.exists(ROOT + '/art/export/pr_title.png') and os.path.getsize(ROOT + '/MageSuite/Media/fc_pr_title.tga') == 1048620
      and 'pr_title = { file = "fc_pr_title"' in open(ROOT + '/MageSuite/ThemeFCData.lua', encoding='utf-8').read(), os.path.getsize(ROOT + '/MageSuite/Media/fc_pr_title.tga'))
private = [(os.path.basename(p), m.group(0)) for p, t in src.items() for m in re.finditer(r'(##\s*Author:|proton\.me|C:\\Users|@users\.noreply|api[_-]?key|password\s*=|token\s*=\s*[\'"])', t) if not p.endswith('tests_paladinreagents.py')]
check('privacy: nothing private in the addon files', private == [], private)

print()
print('unknown globals that were read while testing:', sorted(NIL_ALL))
print('%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
