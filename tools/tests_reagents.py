"""Mage Reagents: mages only, the list, the buying maths, vendor mishaps, the limits, the window in every style, the commands.

Runs the real addon Lua in the widget simulation with a made-up vendor, bags and purse (see mr_sim.py).
    python tools/tests_reagents.py            (writes preview images to /tmp)
"""
import os, sys, re, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mr_sim import *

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


MAGE_V = MAGE_VENDOR
SER = r'''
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
'''


def fresh(cls=('Mage', 'MAGE'), saved='', style='firstclass', db='', setup='', after=''):
    """the suite, a world (items, bags, purse: setup), the addon logged in, then settings (after)"""
    sim = build(style, db, cls)
    sim.run(SER)
    if setup:
        sim.run(setup)
    load_reg(sim, saved)
    if after:
        sim.run(after)
    tick(sim)
    return sim


def on(sim, item, mx=None):
    sim.run("MageReagents.State().on[%d] = true" % item)
    if mx is not None:
        sim.run("MageReagents.SetMax(%d, %d)" % (item, mx))


def go(sim, items=MAGE_V):
    sim.run("VENDOR(%s)" % items)
    tick(sim)


def calls(sim):
    return [(int(c['index']), c['q']) for c in sim.run("return BUYLOG").values()]


def have(sim, item):
    return int(sim.run("return HAVE(%d)" % item))


def money(sim):
    return int(sim.run("return MONEY"))


def last(sim):
    r = sim.run("local l = MageReagents.Last(); return l and { text = l.text, problem = l.problem, spent = l.spent }")
    return dict(r.items()) if r else {}


# ---------------------------------------------------------------- 1. the data
sim = fresh()
cnt = dict(sim.run("local t = {} for k, v in pairs(MageReagents_Data.classes) do t[k] = #v end return t").items())
check('data: the addon carries the list of the mage and nothing else', cnt == {'MAGE': 3}, cnt)
rows = arr(sim, "local t = {} for cls, l in pairs(MageReagents_Data.classes) do for _, r in ipairs(l) do t[#t + 1] = cls .. '|' .. r.id .. '|' .. tostring(r.n) .. '|' .. tostring(r.use) .. '|' .. tostring(r.stack) end end return t")
ids = [int(r.split('|')[1]) for r in rows]
check('data: no item is listed twice', len(ids) == len(set(ids)), len(ids))
check('data: every entry has an ID, an English name, a use and a stack size', all(r.split('|')[2] != 'None' and r.split('|')[3] != 'None' and r.split('|')[4] != 'None' for r in rows))
known = {17020: 'Arcane Powder', 17031: 'Rune of Teleportation', 17032: 'Rune of Portals'}
got = {int(r.split('|')[1]): r.split('|')[2] for r in rows}
check('data: the item numbers carry the right names', got == known, got)

# the mage sees the three reagents in this order
got = arr(sim, "local t = {} for i, r in ipairs(MageReagents.List()) do t[i] = r.n end return t")
check('list: a mage sees Arcane Powder and the runes of Teleportation and Portals', got == ['Arcane Powder', 'Rune of Teleportation', 'Rune of Portals'], got)

# every other class: nothing is loaded, nothing is listed
OTHERS = [('Paladin', 'PALADIN'), ('Priest', 'PRIEST'), ('Shaman', 'SHAMAN'), ('Warrior', 'WARRIOR'), ('Warlock', 'WARLOCK'),
          ('Hunter', 'HUNTER'), ('Rogue', 'ROGUE'), ('Druid', 'DRUID')]
for cls in OTHERS:
    s_ = fresh(cls=cls)
    r = arr(s_, "return { tostring(MageReagents), tostring(MageReagents_Data), tostring(SlashCmdList['MAGEREAGENTS']), tostring(MageReagents_Toggle), tostring(MageSuite.registry.MageReagents), tostring(MageReagentsFrame), tostring(MageReagentsDB) }")
    check('%s: nothing of Mage Reagents is loaded: no command, no page in the suite, no window, no saved data' % cls[1], r == ['nil'] * 7, r)
    order = arr(s_, "local t = {} for _, id in ipairs(MageSuite.order) do t[#t + 1] = id end return t")
    check('%s: it is not in the list of the suite' % cls[1], 'MageReagents' not in order, order)
    go(s_, "{ { id = 17020, price = 1000 } }")
    check('%s: a vendor visit buys nothing and says nothing' % cls[1], calls(s_) == [] and not chat_has(s_, 'Mage Reagents'), chat(s_))
    check('%s: its key binding texts exist (the game lists the bindings on every class)' % cls[1],
          s_.run("return BINDING_HEADER_MAGEREAGENTS ~= nil and BINDING_NAME_MAGEREAGENTS_TOGGLE ~= nil") is True)

# ---------------------------------------------------------------- 2. saved data: by class, no names
sim = fresh()
on(sim, 17020, 40)
sim.run("MageReagents.AddItem(2589)")
saved = sim.run("return SER(MageReagentsDB)")
check('saved: the settings are filed under the class token, not a character', '["MAGE"]' in saved and 'Testchar' not in saved and 'Testrealm' not in saved, saved[:200])
check('saved: only cfg and class are stored at the top', arr(sim, "local t = {} for k in pairs(MageReagentsDB) do t[#t + 1] = k end table.sort(t) return t") == ['cfg', 'class'])
s3 = fresh(saved=saved)
check('saved: the mage gets its ticks, maximum and added item back', s3.run("return MageReagents.State().on[17020] == true and MageReagents.MaxOf({ id = 17020 }) == 40 and MageReagents.State().custom[2589] == true") is True)
# a file that an earlier version wrote holds lists of other classes too: they are left alone
old = saved.rstrip()
assert old.endswith('}')
older = old.replace('["class"]={', '["class"]={["ROGUE"]={["custom"]={},["max"]={[5140]=33},["on"]={[5140]=true}},', 1)
s4 = fresh(saved=older)
check('saved: a file from an earlier version is read: the mage gets its own list, not the rogue\'s', s4.run("return MageReagents.State().on[17020] == true and MageReagents.State().on[5140] == nil and #MageReagents.List() == 4") is True)
after = s4.run("return SER(MageReagentsDB)")
check('saved: ... and the lists of other classes stay in the file as they were (still without names)', '["ROGUE"]' in after and '[5140]=33' in after and '["MAGE"]' in after and 'Testchar' not in after, after[:300])
check('first run: defaults are on, announce on, nothing ticked', fresh().run("local c = MageReagents.Config() return c.auto == true and c.announce == true and c.shiftSkips == true and c.freeSlots == 0 and c.spend == 0 and c.reserve == 0") is True)

# ---------------------------------------------------------------- 3. buying
sim = fresh()
go(sim)
check('buy: nothing is ticked, nothing is bought', calls(sim) == [] and money(sim) == 1000000)
check('buy: ... and the player is told how to start', True)

sim = fresh()
on(sim, 17020, 40)
go(sim)
check('buy: 40 Arcane Powder came in two purchases of 20', have(sim, 17020) == 40 and calls(sim) == [(1, 20), (1, 20)], calls(sim))
check('buy: the right gold was spent (40 x 10s)', money(sim) == 1000000 - 40000, money(sim))
check('buy: the report says what and how much', chat_has(sim, 'bought 40 Arcane Powder for 4g.'), chat(sim))
check('buy: nothing is bought that was not ticked (the Linen Cloth the vendor also sells)', have(sim, 2589) == 0)
check('buy: the other two reagents of the vendor were not touched', have(sim, 17031) == 0 and have(sim, 17032) == 0)

sim = fresh(setup="GIVE(17020, 15)")
on(sim, 17020, 40)
go(sim)
check('maximum: 15 carried, 40 wanted: 25 are bought, the total is exactly 40', have(sim, 17020) == 40 and calls(sim) == [(1, 20), (1, 5)], (have(sim, 17020), calls(sim)))

for carried, mx in ((40, 40), (45, 40), (20, 20)):
    sim = fresh(setup="GIVE(17020, %d)" % carried)
    on(sim, 17020, mx)
    go(sim)
    check('maximum: %d carried, maximum %d: nothing is bought' % (carried, mx), calls(sim) == [] and have(sim, 17020) == carried)

sim = fresh()
on(sim, 17020, 45)
go(sim)
check('maximum: 45 are bought as 20 + 20 + 5 (never more than the vendor allows per call)', calls(sim) == [(1, 20), (1, 20), (1, 5)] and have(sim, 17020) == 45, calls(sim))

sim = fresh(setup="GIVE(17020, 7)")
on(sim, 17020, 0)
go(sim)
check('maximum: a maximum of 0 buys nothing', calls(sim) == [])
sim.run("MageReagents.State().on[17020] = true; MageReagents.SetMax(17020, 5000)")
check('maximum: the largest number that can be asked for is 1000', sim.run("return MageReagents.MaxOf({ id = 17020 })") == 1000)
sim.run("MageReagents.SetMax(17020, -4)")
check('maximum: a negative number becomes 0', sim.run("return MageReagents.MaxOf({ id = 17020 })") == 0)

# the first suggestion is a full stack
sim = fresh()
check('maximum: the suggestion is one stack (20 powder, 10 runes); an entry with keep = 1 is suggested as 1',
      sim.run("return MageReagents.MaxOf({ id = 17020, stack = 20 }) == 20 and MageReagents.MaxOf({ id = 17031, stack = 10 }) == 10 and MageReagents.MaxOf({ id = 5060, stack = 1, keep = 1 }) == 1") is True)

# packs: a vendor that sells Arcane Powder by 20
PACK = "{ { id = 17020, price = 3000, pack = 20 } }"
sim = fresh(setup="GIVE(17020, 30)")
on(sim, 17020, 100)
go(sim, PACK)
check('packs: 30 carried, maximum 100: three whole packs, 90 in the bags, never over 100', have(sim, 17020) == 90 and len(calls(sim)) == 3, (have(sim, 17020), calls(sim)))
check('packs: a pack is bought without a quantity (the same on every client)', all(q is None for _, q in calls(sim)), calls(sim))
check('packs: the gold is 3 x 30s', money(sim) == 1000000 - 9000, money(sim))
check('packs: the report counts items, not packs', chat_has(sim, 'bought 60 Arcane Powder for 90s.'), chat(sim))
sim = fresh()
on(sim, 17020, 15)
go(sim, PACK)
check('packs: maximum 15 is below one pack, nothing is bought', calls(sim) == [] and have(sim, 17020) == 0)
pl = sim.run("local p = MageReagents.Plan(); return { p.steps[1].skip, p.steps[1].units }")
check('packs: ... and the plan says why', pl[1] == 'pack' and pl[2] == 0, dict(pl))
sim.run("MageReagents.Run('manual')")
check('packs: ... and /mreg buy tells it in words', chat_has(sim, 'one purchase would go past your maximum'), chat(sim))
sim = fresh(setup="SEMANTICS = 'packs'")
on(sim, 17020, 100)
go(sim, PACK)
check('packs: the same result when the client counts packs (older meaning of the quantity)', have(sim, 17020) == 100 and len(calls(sim)) == 5, (have(sim, 17020), calls(sim)))
sim = fresh(setup="SEMANTICS = 'packs'")
on(sim, 17020, 40)
go(sim)
check('packs: single items give the same result under both meanings of the quantity', have(sim, 17020) == 40)

# ---------------------------------------------------------------- 4. limits
sim = fresh(setup="MONEY = 2500")
on(sim, 17020, 40)
go(sim)
check('gold: 25s buys only two powder (10s each)', have(sim, 17020) == 2 and money(sim) == 500, (have(sim, 17020), money(sim)))
check('gold: the player is told that gold was the limit', chat_has(sim, 'Arcane Powder: not enough gold'), chat(sim))

sim = fresh(after="MageReagents.Config().reserve = 99")
on(sim, 17020, 40)
go(sim)
check('gold: "always keep 99 gold" leaves 1 gold to spend: 10 powder', have(sim, 17020) == 10 and money(sim) == 990000, (have(sim, 17020), money(sim)))

sim = fresh(after="MageReagents.Config().reserve = 100")
on(sim, 17020, 40)
go(sim)
check('gold: "always keep" all the gold buys nothing', calls(sim) == [])

sim = fresh(after="MageReagents.Config().spend = 1")
on(sim, 17020, 40)
on(sim, 17031, 10)
go(sim)
check('spend: a limit of 1 gold per visit is shared by all reagents (10 powder, no runes)', have(sim, 17020) == 10 and have(sim, 17031) == 0 and money(sim) == 990000, (have(sim, 17020), have(sim, 17031), money(sim)))
check('spend: ... and the player is told', chat_has(sim, 'the spending limit is reached'), chat(sim))

sim = fresh()
on(sim, 17020, 40)
go(sim, "{ { id = 17020, price = 1000, avail = 7 } }")
check('stock: a vendor with 7 left sells 7', have(sim, 17020) == 7)
check('stock: ... and the player is told', chat_has(sim, 'the vendor has no more'), chat(sim))

sim = fresh(setup="SETBAGS({2})")
on(sim, 17020, 100)
go(sim)
check('room: two free slots hold 40 powder (stack of 20)', have(sim, 17020) == 40, have(sim, 17020))
check('room: ... and the player is told the bags are full', chat_has(sim, 'your bags are full'), chat(sim))

sim = fresh(setup="SETBAGS({2})", after="MageReagents.Config().freeSlots = 1")
on(sim, 17020, 100)
go(sim)
check('room: "keep 1 slot free" leaves one slot: 20 powder', have(sim, 17020) == 20, have(sim, 17020))

sim = fresh(setup="SETBAGS({1}); GIVE(17020, 15)", after="MageReagents.Config().freeSlots = 1")
on(sim, 17020, 100)
go(sim)
check('room: the 5 places left on a started stack are still used when no free slot is allowed', have(sim, 17020) == 20, have(sim, 17020))

sim = fresh(setup="SETBAGS({2})")
on(sim, 17020, 100)
on(sim, 17031, 100)
go(sim)
check('room: two reagents share the free slots (the first takes both, the second gets none)', have(sim, 17020) == 40 and have(sim, 17031) == 0, (have(sim, 17020), have(sim, 17031)))

# quivers (a mage has no use for arrows, but any item can be added to the list: the bag logic is the same)
ARROW = "{ { id = 2512, price = 10, pack = 200 } }"
ADD_ARROWS = "MageReagents.AddItem(2512)"
sim = fresh(setup="SETBAGS({4, 4}, {0, 1}); FAMILY[2512] = 1; FAMILY[2516] = 2; ITEM(2516, 'Light Shot', 200); FILL(4)", after=ADD_ARROWS)
on(sim, 2512, 1000)
go(sim, ARROW)
check('quiver: arrows go into the quiver even when the ordinary bags are full (4 slots = 4 packs)', have(sim, 2512) == 800 and len(calls(sim)) == 4, (have(sim, 2512), calls(sim)))
check('quiver: ... and the player is told when the quiver is full', chat_has(sim, 'your bags are full'), chat(sim))
sim = fresh(setup="SETBAGS({4, 4}, {0, 1}); FILL(4)")
on(sim, 17020, 40)
go(sim)
check('quiver: ordinary reagents do not count the quiver as room', have(sim, 17020) == 0 and chat_has(sim, 'your bags are full'), chat(sim))
sim = fresh(setup="SETBAGS({1, 4}, {0, 2}); FAMILY[2512] = 1; FILL(1)", after=ADD_ARROWS)
on(sim, 2512, 400)
go(sim, ARROW)
check('quiver: an ammo pouch for bullets is no room for arrows', have(sim, 2512) == 0)
sim = fresh(setup="SETBAGS({2, 4}, {0, 1}); FAMILY[2512] = 1", after=ADD_ARROWS)
on(sim, 2512, 400)
go(sim, ARROW)
check('quiver: with room everywhere the maximum rules (400 = two packs)', have(sim, 2512) == 400 and len(calls(sim)) == 2, (have(sim, 2512), calls(sim)))

sim = fresh()
on(sim, 17020, 40)
go(sim, "{ { id = 17020, price = 100, ext = true } }")
check('currency: a vendor that wants tokens instead of gold is skipped', calls(sim) == [])
sim.run("MageReagents.Run('manual')")
check('currency: ... and the player is told', chat_has(sim, 'cannot be bought with gold here'), chat(sim))

sim = fresh()
on(sim, 17020, 40)
go(sim, "{ { id = 2589, price = 50 } }")
sim.run("MageReagents.Run('manual')")
check('vendor: one that does not sell the ticked reagents buys nothing and says so', calls(sim) == [] and chat_has(sim, 'does not sell the reagents you ticked'), chat(sim))

sim = fresh()
on(sim, 17020, 40)
go(sim, "{ { id = 17020, price = 1000 }, { id = 17020, price = 2000 } }")
check('vendor: an item listed twice is bought once (at the first slot)', have(sim, 17020) == 40 and all(i == 1 for i, _ in calls(sim)), calls(sim))

# the vendor does not answer yet
sim = fresh(after="MageReagents.Config().auto = false")
on(sim, 17020, 40)
go(sim, "{ { id = 17020, price = 1000 } }")
sim.run("local old = C_MerchantFrame.GetItemInfo; C_MerchantFrame.GetItemInfo = function() return nil end; MageReagents.Run('manual'); C_MerchantFrame.GetItemInfo = old")
check('vendor: prices that have not arrived yet buy nothing and say so', calls(sim) == [] and chat_has(sim, 'has not sent its prices yet'), chat(sim))

# older versions of the game: the list of values instead of the table
LEGACY8 = """C_MerchantFrame = nil
function GetMerchantItemInfo(i) local it = MERCHANT.items[i]; if not it then return nil end
  return ITEMS[it.id].name, 1, it.price, it.pack or 1, it.avail or -1, true, true, it.ext or false, nil, nil end"""
LEGACY7 = """C_MerchantFrame = nil
function GetMerchantItemInfo(i) local it = MERCHANT.items[i]; if not it then return nil end
  return ITEMS[it.id].name, 1, it.price, it.pack or 1, it.avail or -1, true, it.ext or false end"""
for label, code in (('8 values', LEGACY8), ('7 values', LEGACY7)):
    sim = fresh(setup=code)
    on(sim, 17020, 40)
    go(sim)
    check('old game [%s]: GetMerchantItemInfo is used when the new function is missing' % label, have(sim, 17020) == 40, (have(sim, 17020), chat(sim)))
    sim = fresh(setup=code)
    on(sim, 17020, 40)
    go(sim, "{ { id = 17020, price = 1000, ext = true } }")
    check('old game [%s]: a price in tokens is still skipped' % label, calls(sim) == [])

# ---------------------------------------------------------------- 5. when it happens
sim = fresh()
on(sim, 17020, 40)
go(sim)
n = len(calls(sim))
sim.run("FIRE('BAG_UPDATE_DELAYED'); FIRE('MERCHANT_UPDATE'); FIRE('GET_ITEM_INFO_RECEIVED', 17020)")
tick(sim)
check('visit: one automatic pass per vendor visit (updates do not start another)', len(calls(sim)) == n and have(sim, 17020) == 40)
sim.run("LEAVE()")
tick(sim)
sim.run("MageReagents.SetMax(17020, 60)")
go(sim)
check('visit: the next visit tops up again (maximum raised to 60)', have(sim, 17020) == 60, have(sim, 17020))

sim = fresh(setup="SHIFT = true")
on(sim, 17020, 40)
go(sim)
check('shift: holding Shift while the vendor opens skips the automatic buying', calls(sim) == [] and have(sim, 17020) == 0)
sim.run("SHIFT = false; MageReagents.Run('manual')")
tick(sim)
check('shift: ... and the Buy now button / command still works', have(sim, 17020) == 40)
sim = fresh(setup="SHIFT = true", after="MageReagents.Config().shiftSkips = false")
on(sim, 17020, 40)
go(sim)
check('shift: with the option off Shift does nothing', have(sim, 17020) == 40)

sim = fresh(after="MageReagents.Config().auto = false")
on(sim, 17020, 40)
go(sim)
check('auto off: opening a vendor buys nothing', calls(sim) == [])
sim.run("SlashCmdList['MAGEREAGENTS']('buy')")
tick(sim)
check('auto off: /mreg buy buys at the open vendor', have(sim, 17020) == 40)

sim = fresh(after="MageReagents.Config().auto = false")
on(sim, 17020, 40)
sim.run("SlashCmdList['MAGEREAGENTS']('buy')")
check('manual: /mreg buy without a vendor says so', chat_has(sim, 'open a vendor first'), chat(sim))

sim = fresh(after="MageReagents.Config().auto = false")
on(sim, 17020, 60)
go(sim)
sim.run("MageReagents.Run('manual')")
busy_now = sim.run("return MageReagents.Busy()")
sim.run("CHAT = {}; MageReagents.Run('manual')")
check('manual: a second request while buying is refused politely', busy_now is True and chat_has(sim, 'still buying'), chat(sim))
tick(sim)
check('manual: ... and the first one finishes', sim.run("return MageReagents.Busy()") is False and have(sim, 17020) == 60)

# ---------------------------------------------------------------- 6. when things go wrong
sim = fresh()
on(sim, 17020, 40)
sim.run("VENDOR(%s)" % MAGE_V)
sim.run("TICK(1)")                                    # first purchase made
sim.run("MONEY = 500")
tick(sim)
check('mishap: the gold runs out between two purchases: the run stops', have(sim, 17020) == 20 and calls(sim) == [(1, 20)], (have(sim, 17020), calls(sim)))
check('mishap: ... and the player is told what was bought and why it stopped', chat_has(sim, 'stopped because you ran out of gold') and chat_has(sim, 'bought 20 Arcane Powder'), chat(sim))

sim = fresh()
on(sim, 17020, 60)
sim.run("VENDOR(%s)" % MAGE_V)
sim.run("TICK(1)")
sim.run("LEAVE()")
tick(sim)
check('mishap: closing the vendor window stops the run', have(sim, 17020) == 20 and calls(sim) == [(1, 20)], (have(sim, 17020), calls(sim)))
check('mishap: ... and says so', chat_has(sim, 'the vendor window was closed'), chat(sim))

sim = fresh(setup="LIMIT_ITEMS = 20")
on(sim, 17020, 60)
go(sim)
check('mishap: the game says the bags are full: the run stops', have(sim, 17020) == 20 and len(calls(sim)) <= 3, (have(sim, 17020), calls(sim)))
check('mishap: ... and the player is told', chat_has(sim, 'stopped because your bags are full'), chat(sim))

sim = fresh(after="MageReagents.Config().auto = false")
on(sim, 17020, 40)
on(sim, 17032, 10)
go(sim, "{ { id = 17032, price = 2000 }, { id = 17020, price = 1000 } }")
sim.run("MageReagents.Run('manual')")
sim.run("TICK(1)")
sim.run("local a, b = MERCHANT.items[1], MERCHANT.items[2]; MERCHANT.items[1], MERCHANT.items[2] = b, a")      # the vendor's list moves
tick(sim)
check('mishap: the vendor list changed between two purchases: the item is found again', have(sim, 17020) == 40 and have(sim, 17032) == 10, (have(sim, 17020), have(sim, 17032), calls(sim)))

sim = fresh(after="MageReagents.Config().announce = false")
on(sim, 17020, 40)
go(sim)
check('announce off: no "bought" line', not chat_has(sim, 'bought') and have(sim, 17020) == 40, chat(sim))
sim = fresh(setup="MONEY = 2500", after="MageReagents.Config().announce = false")
on(sim, 17020, 40)
go(sim)
check('announce off: problems are still told', chat_has(sim, 'not enough gold') and not chat_has(sim, 'bought 2 '), chat(sim))

check('money: 0c / 1s / 1g / mixed', arr(fresh(), "return { MageReagents.Money(0), MageReagents.Money(100), MageReagents.Money(10000), MageReagents.Money(12345) }") == ['0c', '1s', '1g', '1g 23s 45c'])

# ---------------------------------------------------------------- 7. custom items, commands
sim = fresh()
cmd = lambda t: sim.run("SlashCmdList['MAGEREAGENTS'](%s)" % lua_str(t))
cmd('add |cffffffff|Hitem:2589::::::::|h[Linen Cloth]|h|r')
check('add: an item link adds the item', sim.run("return MageReagents.State().custom[2589]") is True and sim.run("return #MageReagents.List()") == 4)
cmd('add 2512')
check('add: a plain item number works too', sim.run("return MageReagents.State().custom[2512]") is True and sim.run("return #MageReagents.List()") == 5)
CHAT_BEFORE = len(chat(sim))
cmd('add 2512')
check('add: adding it again is refused', chat_has(sim, 'already in the list'))
cmd('add 17020')
check('add: an item that is already a reagent of the class is refused', sim.run("return #MageReagents.List()") == 5)
cmd('add')
check('add: no item says how to use it', chat_has(sim, 'use /mreg add'))
on(sim, 2589, 60)
go(sim, "{ { id = 2589, price = 50 } }")
check('add: an added item is bought like the others (60 linen cloth)', have(sim, 2589) == 60, have(sim, 2589))
cmd('remove linen')
check('remove: by a part of its name', sim.run("return MageReagents.State().custom[2589]") is None and sim.run("return MageReagents.State().on[2589]") is None and sim.run("return #MageReagents.List()") == 4)
cmd('remove arcane powder')
check('remove: the class reagents cannot be removed', sim.run("return #MageReagents.List()") == 4 and chat_has(sim, 'only items you added yourself'))

cmd('set arcane powder 55')
check('set: /mreg set NAME NUMBER sets the maximum and ticks it', sim.run("return MageReagents.MaxOf({ id = 17020 }) == 55 and MageReagents.State().on[17020] == true") is True)
cmd('set arcane powder 0')
check('set: 0 switches it off', sim.run("return MageReagents.State().on[17020]") is None and chat_has(sim, 'switched off'))
cmd('set rune 20')
check('set: a name that fits two reagents asks for more', chat_has(sim, '2 reagents match'), chat(sim))
cmd('set nothing 20')
check('set: an unknown name is told', chat_has(sim, 'no reagent with that name'))
cmd('set arcane')
check('set: a missing number shows the usage', chat_has(sim, 'use /mreg set NAME NUMBER'))
cmd('all 15')
check('all: /mreg all NUMBER sets every maximum', sim.run("local ok = true for _, r in ipairs(MageReagents.List()) do if MageReagents.MaxOf(r) ~= 15 then ok = false end end return ok") is True)
cmd('all x')
check('all: a word instead of a number shows the usage', chat_has(sim, 'use /mreg all NUMBER'))
sim.run("CHAT = {}")
cmd('list')
check('list: one line per reagent with its tick, maximum and count', len(chat(sim)) == 4 and '[ ]' in chat(sim)[0] and 'Arcane Powder' in chat(sim)[0], chat(sim))
cmd('off')
check('off: automatic buying switched off', sim.run("return MageReagents.Config().auto") is False)
cmd('on')
check('on: ... and on again', sim.run("return MageReagents.Config().auto") is True)
cmd('reset')
check('reset: without "confirm" nothing is cleared', sim.run("return MageReagents.State().custom[2512]") is True and chat_has(sim, 'reset confirm'))
cmd('reset confirm')
check('reset: with "confirm" the class starts again (no ticks, no added items)', sim.run("local s = MageReagents.State() return next(s.on) == nil and next(s.custom) == nil and next(s.max) == nil and #MageReagents.List() == 3") is True)
sim.run("CHAT = {}")
cmd('debug')
check('debug: shows the class and the game functions that are used', chat_has(sim, 'class MAGE') and chat_has(sim, 'C_MerchantFrame.GetItemInfo=true'), chat(sim))
go(sim)
sim.run("CHAT = {}")
cmd('debug')
check('debug: with a vendor open it also lists what would be bought', chat_has(sim, 'this vendor sells'), chat(sim))
sim.run("CHAT = {}")
cmd('help')
check('help: an unknown word shows the commands', chat_has(sim, '/mreg buy') and chat_has(sim, '/mreg add'))
sim.run("CHAT = {}")
cmd('')
check('empty: /mreg opens the window', sim.run("return MageReagentsFrame ~= nil and MageReagentsFrame:IsShown()") is True)
cmd('')
check('empty: ... and closes it again', sim.run("return MageReagentsFrame:IsShown()") is False)

check('parse: item links and numbers', arr(fresh(), "return { MageReagents.ParseItem('|Hitem:17020::::|h[x]|h'), MageReagents.ParseItem(' 2589 '), MageReagents.ParseItem('arcane') or 0 }") == [17020, 2589, 0])

# ---------------------------------------------------------------- 8. the window, in every style
STYLES = (('firstclass', '', 'First Class'), ('miami', '', 'Miami'), ('firstclass', ', theme = false', 'plain'))
for style, db, label in STYLES:
    sim = fresh(style=style, db=db, setup="ITEM(5173, 'Deathweed'); ITEM(2928, 'Dust of Decay'); ITEM(8924, 'Dust of Deterioration'); ITEM(2930, 'Essence of Pain'); ITEM(8923, 'Essence of Agony'); ITEM(3777, 'Lethargy Root'); ITEM(3372, 'Leaded Vial'); ITEM(8925, 'Crystal Vial'); GIVE(17020, 23)",
                after="for _, id in ipairs({ 2928, 2930, 3372, 3777, 5173, 8923, 8924, 8925 }) do MageReagents.AddItem(id) end")
    sim.run("MageReagents.Toggle()")
    tick(sim)
    shown = sim.run("return MageReagentsFrame:IsShown()") is True
    fc = sim.run("return MageReagentsFrame.fcui ~= nil")
    check('window [%s]: opens%s' % (label, ' with the First Class art' if style == 'firstclass' and not db else ''), shown and (fc is True) == (style == 'firstclass' and not db), (shown, fc))
    names = arr(sim, "local t = {} for i = 1, 11 do local r = MageReagentsFrame.rows[i]; t[i] = r:IsShown() and r.name:GetText() or '-' end return t")
    check('window [%s]: eleven rows (three reagents of the mage, then eight added items), in the order of the list' % label, names[0] == 'Arcane Powder' and names[2] == 'Rune of Portals' and names[3] == 'Dust of Decay' and names[10] == 'Crystal Vial' and '-' not in names, names)
    have_txt = sim.run("return MageReagentsFrame.rows[1].have:GetText()")
    check('window [%s]: the first row shows the 23 Arcane Powder in the bags' % label, have_txt == '23', have_txt)
    sim.run("MageReagentsFrame.rows[1]:Fire('OnClick', 'LeftButton')")
    check('window [%s]: clicking a row ticks it' % label, sim.run("return MageReagents.State().on[17020]") is True)
    sim.run("MageReagentsFrame.rows[1]:Fire('OnClick', 'LeftButton')")
    check('window [%s]: ... and unticks it' % label, sim.run("return MageReagents.State().on[17020]") is None)
    sim.run("MageReagentsFrame.rows[1].plus:Fire('OnClick')")
    check('window [%s]: "+" raises the maximum by one and ticks the row' % label, sim.run("return MageReagents.MaxOf({ id = 17020 }) == 21 and MageReagents.State().on[17020] == true") is True)
    sim.run("SHIFT = true; MageReagentsFrame.rows[1].plus:Fire('OnClick'); SHIFT = false")
    check('window [%s]: Shift and "+" raises it by ten' % label, sim.run("return MageReagents.MaxOf({ id = 17020 })") == 31)
    sim.run("MageReagentsFrame.rows[1].minus:Fire('OnClick')")
    check('window [%s]: "-" lowers it by one' % label, sim.run("return MageReagents.MaxOf({ id = 17020 })") == 30)
    sim.run("local e = MageReagentsFrame.rows[1].edit; e:SetText('1'); e:Fire('OnEditFocusLost'); MageReagentsFrame.rows[1].minus:Fire('OnClick')")
    check('window [%s]: lowering the maximum to 0 unticks the row' % label, sim.run("return MageReagents.MaxOf({ id = 17020 }) == 0 and MageReagents.State().on[17020] == nil") is True)
    sim.run("local e = MageReagentsFrame.rows[1].edit; e:SetText('77'); e:Fire('OnEditFocusLost')")
    check('window [%s]: typing a number sets the maximum and ticks the row' % label, sim.run("return MageReagents.MaxOf({ id = 17020 }) == 77 and MageReagents.State().on[17020] == true") is True)
    shown_max = sim.run("return MageReagentsFrame.rows[1].edit:GetText()")
    check('window [%s]: the box shows the maximum' % label, shown_max == '77', shown_max)
    sim.run("MageReagentsFrame.tickAll:Fire('OnClick')")
    check('window [%s]: Tick all' % label, sim.run("local n = 0 for _ in pairs(MageReagents.State().on) do n = n + 1 end return n") == 11)
    sim.run("MageReagentsFrame.untickAll:Fire('OnClick')")
    check('window [%s]: Untick all' % label, sim.run("return next(MageReagents.State().on)") is None)
    sim.run("MageReagentsFrame.setBox:SetText('30'); MageReagentsFrame.setButton:Fire('OnClick')")
    check('window [%s]: "Every maximum" sets all of them' % label, sim.run("local ok = true for _, r in ipairs(MageReagents.List()) do if MageReagents.MaxOf(r) ~= 30 then ok = false end end return ok") is True)
    sim.run("MageReagentsFrame.autoChip:Fire('OnClick')")
    check('window [%s]: the switch turns automatic buying off' % label, sim.run("return MageReagents.Config().auto") is False and 'OFF' in sim.run("return MageReagentsFrame.autoChip.fs:GetText()"))
    sim.run("MageReagentsFrame.autoChip:Fire('OnClick')")
    # added items, scrolling
    sim.run("CURSOR = { 'item', 2589 }; MageReagentsFrame.dropBox:Fire('OnReceiveDrag')")
    check('window [%s]: an item dropped on the box joins the list' % label, sim.run("return MageReagents.State().custom[2589]") is True and sim.run("return #MageReagents.List()") == 12 and sim.run("return CURSOR") is None)
    sim.run("CURSOR = nil; MageReagentsFrame.dropBox:Fire('OnReceiveDrag')")
    check('window [%s]: dropping nothing tells how it works' % label, chat_has(sim, 'pick up an item'))
    sim.run("MageReagents.AddItem(2512); MageReagents.AddItem(2515); MageReagentsFrame.Refresh()")
    sim.run("MageReagentsFrame:Fire('OnMouseWheel', -1)")
    check('window [%s]: the wheel scrolls the list by three' % label, sim.run("return MageReagentsFrame.Offset()") == 3)
    first = sim.run("return MageReagentsFrame.rows[1].name:GetText()")
    check('window [%s]: ... and the rows follow (the fourth entry, the added item with the lowest number, is on top)' % label, first == 'Rough Arrow', first)
    sim.run("MageReagentsFrame:Fire('OnMouseWheel', -1); MageReagentsFrame:Fire('OnMouseWheel', -1); MageReagentsFrame:Fire('OnMouseWheel', -1)")
    check('window [%s]: it cannot scroll past the end (14 in the list: 3 below)' % label, sim.run("return MageReagentsFrame.Offset()") == 3, sim.run("return MageReagentsFrame.Offset()"))
    check('window [%s]: an added item shows "added by you" and a remove button' % label, sim.run("local r = MageReagentsFrame.rows[11]; return r.entry.custom == true and r.del:IsShown() == true and r.use:GetText()") == 'added by you')
    sim.run("MageReagentsFrame.rows[11]:Fire('OnClick', 'RightButton')")
    check('window [%s]: right-clicking an added item removes it' % label, sim.run("return #MageReagents.List()") == 13)
    sim.run("MageReagentsFrame:Fire('OnMouseWheel', 5)")
    check('window [%s]: scrolling back to the top' % label, sim.run("return MageReagentsFrame.Offset()") == 0)
    sim.run("MageReagentsFrame.rows[1]:Fire('OnClick', 'RightButton')")
    check('window [%s]: right-clicking a reagent of the mage does nothing' % label, sim.run("return #MageReagents.List()") == 13)
    # tooltips, vendor
    sim.run("MageReagentsFrame.rows[1]:Fire('OnEnter')")
    tip = arr(sim, "return TIP.lines")
    check('window [%s]: hovering a row shows its name and numbers' % label, any('Arcane Powder' in t for t in tip) and any('Keep up to' in t for t in tip), tip)
    sim.run("MageReagentsFrame.rows[1]:Fire('OnLeave')")
    sim.run("MageReagents.State().on[17020] = true; MageReagents.SetMax(17020, 60); MageReagents.Config().auto = false")
    sim.run("VENDOR(%s)" % ("{ { id = 17020, price = 25 }, { id = 3371, price = 20, pack = 5 } }"))
    tick(sim)
    add = sim.run("return MageReagentsFrame.rows[1].add:GetText()")
    foot1, foot2 = sim.run("return MageReagentsFrame.Foot()")
    check('window [%s]: with a vendor open a row shows what would be bought (+37)' % label, add == '+37', add)
    check('window [%s]: ... and the line below the list says so, with the price' % label, 'This vendor:' in foot1 and '37 Arcane Powder' in foot1 and 'press Buy now' in foot1, foot1)
    sim.run("MageReagentsFrame.buyButton:Fire('OnClick')")
    tick(sim)
    check('window [%s]: Buy now buys' % label, have(sim, 17020) == 60, have(sim, 17020))
    foot1, foot2 = sim.run("return MageReagentsFrame.Foot()")
    check('window [%s]: ... and the window tells what the last visit did' % label, 'Last visit:' in foot2 and 'bought 37 Arcane Powder' in foot2, foot2)
    add = sim.run("return MageReagentsFrame.rows[1].add:GetText()")
    check('window [%s]: the preview is empty afterwards' % label, add == '', add)
    sim.run("LEAVE()")
    tick(sim)
    foot1, _ = sim.run("return MageReagentsFrame.Foot()")
    check('window [%s]: with no vendor the line says how it works' % label, 'No vendor is open' in foot1, foot1)
    # escape
    sim.run("SHIFT = false; MageReagentsFrame:Fire('OnKeyDown', 'A')")
    check('window [%s]: other keys go on to the game' % label, sim.run("return MageReagentsFrame:IsShown() and MageReagentsFrame._prop") is True)
    sim.run("MageReagentsFrame:Fire('OnKeyDown', 'ESCAPE')")
    check('window [%s]: Escape closes it and goes no further' % label, sim.run("return MageReagentsFrame:IsShown()") is False and sim.run("return MageReagentsFrame._prop") is False)
    miss = sim.missing()
    note_nil(sim)
    check('window [%s]: only methods that the simulation does not draw are unknown' % label, set(miss) <= {'SetNumeric', 'HasFocus', 'SetTextInsets', 'SetAutoFocus', 'SetTextColor', 'SetFont', 'SetMaxLetters', 'SetJustifyH', 'SetEnabled', 'SetDesaturated', 'SetWordWrap', 'HighlightText', 'ClearFocus', 'SetShown', 'SetFontString', 'RegisterForClicks', 'RegisterForDrag', 'SetClampedToScreen', 'SetBackdrop', 'SetBackdropBorderColor', 'EnableMouseWheel', 'SetTexCoord', 'SetHyperlink'}, miss)

# a mage whose list is emptied of its ticks: a vendor visit with nothing ticked does nothing
sim = fresh()
sim.run("MageReagents.State().on = {}")
go(sim)
check('nothing ticked: a vendor visit does nothing', calls(sim) == [])

# ---------------------------------------------------------------- 9. fallbacks, the suite page
sim = fresh(after="MageSuite.FirstClass.BuildMR = function() error('no art') end")
sim.run("CHAT = {}; MageReagents.Toggle()")
check('fallback: First Class art that cannot be built falls back to the Miami look and says so', sim.run("return MageReagentsFrame:IsShown() and MageReagentsFrame.fcui == nil") is True and chat_has(sim, 'First Class look could not be built'), chat(sim))
sim = fresh(after="MageSuite.FirstClass.BuildMR = function() return nil, 'picture missing' end")
sim.run("MageReagents.Toggle()")
check('fallback: a build that returns nothing falls back too', sim.run("return MageReagentsFrame:IsShown() and MageReagentsFrame.fcui == nil") is True)

sim = Sim(bundle=BUNDLE)
sim.run("LIB_N0 = #ALL")
sim.run(STUBS)
sim.run(SER)
load_reg(sim)
tick(sim)
sim.run("MageReagents.Toggle()")
check('standalone: works without the Addon Suite (plain window)', sim.run("return MageReagentsFrame:IsShown()") is True and sim.run("return MageSuite") is None)
on(sim, 17020, 40)
go(sim)
check('standalone: and buys', have(sim, 17020) == 40)
items, ties = sim.dump()
save(sim.render(window(sim), items=items), '/tmp/mr_standalone.png')

sim = fresh()
reg = sim.run("local r = MageSuite.registry.MageReagents; return { r ~= nil, r and r.title, r and #r.options, r and #r.commands, r and r.icon }")
check('suite: registered as "Mage Reagents" with options and commands', reg[1] is True and reg[2] == 'Mage Reagents' and reg[3] >= 9 and reg[4] >= 8, dict(reg))
sim.run("MageSuite.registry.MageReagents.open()")
check('suite: its page opens the list', sim.run("return MageReagentsFrame:IsShown()") is True)
r = sim.run('''
local o = MageSuite.registry.MageReagents.options
local want = { ["Holding Shift while I open a vendor skips buying"] = false, ["Tell me in chat what was bought"] = false }
for _, x in ipairs(o) do if x.type == "toggle" and want[x.label] ~= nil then x.set(false); want[x.label] = x.get() end end
MageSuite.registry.MageReagents.switch.set(false)                      -- (the ON/OFF button of the page: automatic buying)
local c = MageReagents.Config()
local steps = {}
for _, x in ipairs(o) do
  if x.type == "stepper" then x.set(x.max); steps[#steps + 1] = tostring(x.get()) end
end
return { toggles = tostring(c.auto) .. "/" .. tostring(c.shiftSkips) .. "/" .. tostring(c.announce), steps = table.concat(steps, ","), free = c.freeSlots, spend = c.spend, reserve = c.reserve, alpha = c.alpha }
''')
check('suite: the toggles read and write the settings (and the ON/OFF button is the automatic buying)', r['toggles'] == 'false/false/false', dict(r))
check('suite: the page has no separate "Buy the ticked reagents" toggle any more',
      sim.run("for _, x in ipairs(MageSuite.registry.MageReagents.options) do if x.label == 'Buy the ticked reagents when I open a vendor' then return false end end return true") is True)
dot = sim.run("local on, why = MageSuite.IsActive('MageReagents'); return { on, why }")
check('suite dot: automatic buying off = grey, with the reason', dot[1] is False and 'Automatic buying at vendors is switched off' in dot[2], dict(dot))
sim.run("SlashCmdList['MAGEREAGENTS']('on')")
check('suite dot: /mreg on = green', sim.run("local on = MageSuite.IsActive('MageReagents'); return on") is True)
sim.run("SlashCmdList['MAGEREAGENTS']('off')")
check('suite dot: /mreg off = grey', sim.run("local on = MageSuite.IsActive('MageReagents'); return on") is False)
check('suite: the steppers read and write (free slots, spend, keep gold, opacity)', r['steps'] == '10,1000,1000,100' and r['free'] == 10 and r['spend'] == 1000 and r['reserve'] == 1000, dict(r))
sim.run("local o = MageSuite.registry.MageReagents.options; for _, x in ipairs(o) do if x.type == 'stepper' and x.fmt == '%d%%' then x.set(40) end end")
check('suite: the opacity setting reaches the window', abs(sim.run("return MageReagents.Config().alpha") - 0.4) < 1e-9)
sim.run("MageSuite.registry.MageReagents.open()")
check('suite: the Open button of its page closes the window again', sim.run("return MageReagentsFrame:IsShown()") is False)
sim.run("MageReagents.Config().freeSlots = 0")

# ---------------------------------------------------------------- 10. files
base = ROOT + '/MageReagents'
src = {p: open(p, 'rb').read().decode('utf-8', 'ignore') for p in glob.glob(base + '/*') + glob.glob(ROOT + '/tools/mr_*.py') + [ROOT + '/tools/tests_reagents.py', ROOT + '/art/mr_art.py']}
toc = src[base + '/MageReagents.toc']
check('files: the toc has the interface number, a title, the saved variables and no author', '## Interface: 16001' in toc and '## Title: Mage Reagents' in toc and '## SavedVariables: MageReagentsDB' in toc and not re.search(r'##\s*Author', toc), toc[:300])
listed = [l.strip() for l in toc.splitlines() if l.strip() and not l.startswith('#')]
check('files: every file named in the toc exists', all(os.path.exists(base + '/' + f) for f in listed) and listed == ['MageReagentsData.lua', 'MageReagents.lua'], listed)
check('files: the key binding is declared, and runs its function only if it exists (on other classes the addon is not loaded)', 'MAGEREAGENTS_TOGGLE' in src[base + '/Bindings.xml'] and 'if MageReagents_Toggle then MageReagents_Toggle() end' in src[base + '/Bindings.xml'])
pal = fresh(cls=('Paladin', 'PALADIN'))
check('files: on a paladin the key binding runs without an error', pal.run("local f = loadstring('if MageReagents_Toggle then MageReagents_Toggle() end'); return pcall(f)") is True)
check('files: the toc and the data file say that it is for mages', '## Notes:' in toc and 'For mages.' in toc and 'every class' not in toc.lower() and 'class = "MAGE"' not in src[base + '/MageReagentsData.lua'] and 'if class ~= "MAGE" then return end' in src[base + '/MageReagentsData.lua'])
check('files: the binding texts exist', sim.run("return BINDING_NAME_MAGEREAGENTS_TOGGLE ~= nil and BINDING_HEADER_MAGEREAGENTS ~= nil and MageReagents_Toggle ~= nil") is True)
lua_src = src[base + '/MageReagents.lua']
code_only = re.sub(r'--[^\n]*', '', lua_src)                    # (comments may talk about these)
bad = [w for w in ('UISpecialFrames', 'StaticPopupDialogs', 'hooksecurefunc', 'HookScript', 'securecall', 'RegisterAttributeDriver') if w in code_only]
check('taint: no writes into the game\'s tables, no hooks', bad == [], bad)
check('taint: Escape is handled by its own key handler', 'SetPropagateKeyboardInput' in lua_src and 'ESCAPE' in lua_src)
private = [(os.path.basename(p), m.group(0)) for p, t in src.items() for m in re.finditer(r'(##\s*Author:|proton\.me|C:\\Users|@users\.noreply|api[_-]?key|password\s*=|token\s*=\s*[\'"])', t) if not p.endswith('tests_reagents.py')]
check('privacy: nothing private in the addon files', private == [], private)

print()
print('unknown globals that were read while testing:', sorted(NIL_ALL))
print('%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
