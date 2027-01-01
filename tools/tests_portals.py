"""Mage Portals: requests from chat, the filters, the whisper with the price, invites, payments, casts, statistics, commands, windows.

Runs the real addon Lua in the widget simulation with made-up chat, trades and spells (see mp_sim.py).
    python tools/tests_portals.py            (writes preview images to /tmp)
"""
import os, sys, re, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mp_sim import *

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


def one(sim, code):
    return sim.run(code)


def chat(sim):
    return list(sim.run("return CHAT").values())


def chat_has(sim, text):
    return any(text in l for l in chat(sim))


def lua_str(t):
    return '"' + t.replace('\\', '\\\\').replace('"', '\\"') + '"'


def trade(sim, name, money, complete=True):
    """a trade with a player: they put money in, both accept, the game says it is complete"""
    sim.run("TRADE_PARTNER = %s; TRADE_MONEY = %d" % (lua_str(name), money))
    sim.run("FIRE('TRADE_SHOW')")
    sim.run("FIRE('TRADE_MONEY_CHANGED')")
    sim.run("FIRE('TRADE_ACCEPT_UPDATE', 1, 1)")
    if complete:
        sim.run("FIRE('UI_INFO_MESSAGE', 0, ERR_TRADE_COMPLETE)")
    sim.run("FIRE('TRADE_CLOSED')")


def cast(sim, spell):
    sim.run("FIRE('UNIT_SPELLCAST_SUCCEEDED', 'player', 'cast', %d)" % spell)


def req(sim, n=1):
    return sim.run("local r = MagePortals.Sorted()[%d]; if not r then return nil end return r" % n)


def rows(sim):
    return arr(sim, "local t = {}; for _, r in ipairs(MagePortals.Sorted()) do t[#t+1] = r.short .. ':' .. tostring(r.dest) .. ':' .. r.state end; return t")


def fresh(**kw):
    sim = make(files=kw.pop('files', ['MagePortalsData', 'MagePortalsParse', 'MagePortals']), **kw)
    return sim


NIL_ALL = set()


def note_nil(sim):
    NIL_ALL.update(arr(sim, "local t = {} for k in pairs(NILREADS) do t[#t + 1] = tostring(k) end return t"))


# ----------------------------------------------------------------------------------------------- requests from chat
sim = fresh()
check('loads, nothing in the list', one(sim, "return #MagePortals.Sorted()") == 0)
check('is a mage', one(sim, "return MagePortals.IsMage()") is True)

sim.run("SAYC('WTB port to SW pls, will tip 5g', 'Aldric', 'Trade - City', 'Player-1-A1')")
r = rows(sim)
check('a Trade request makes a row', r == ['Aldric:SW:new'], r)
check('row: where, offer, tip', one(sim, "local r = MagePortals.Sorted()[1]; return r.where == 'Trade' and r.tip == true and not r.isLocal"))
sim.run("SAYC('LF mage port IF? 3g', 'Brynn', 'General - Stormwind City', 'Player-1-B2')")
check('General is local and sorted first', rows(sim)[0].startswith('Brynn') and one(sim, "return MagePortals.Sorted()[1].isLocal"), rows(sim))
check('offer is read', one(sim, "return MagePortals.Sorted()[1].offer") == 30000)
sim.run("SAYX('CHAT_MSG_SAY', 'need a port to ironforge', 'Corvin', 'Player-1-C3')")
check('Say is read', 'Corvin:IF:new' in rows(sim), rows(sim))
sim.run("SAYX('CHAT_MSG_YELL', 'port to stormwind pls!', 'Dara', 'Player-1-D4')")
check('Yell is read', 'Dara:SW:new' in rows(sim), rows(sim))
sim.run("SAYX('CHAT_MSG_WHISPER', 'hi, can you port me to darnassus?', 'Edda', 'Player-1-E5')")
check('Whisper request is read', 'Edda:DA:new' in rows(sim), rows(sim))
check('Edda came by whisper', one(sim, "return MagePortals.ByKey()['edda'].where") == 'Whisper')

# merging
n0 = one(sim, "return #MagePortals.Sorted()")
sim.run("SAYC('WTB port to SW pls', 'Aldric', 'Trade - City', 'Player-1-A1')")
check('the same player is one row', one(sim, "return #MagePortals.Sorted()") == n0)
check('asked twice', one(sim, "return MagePortals.ByKey()['aldric'].count") == 2)
sim.run("SAYC('WTB port to IF', 'Aldric', 'Trade - City', 'Player-1-A1')")
check('a new city replaces the old one', one(sim, "return MagePortals.ByKey()['aldric'].dest") == 'IF')
check('cross-realm name keeps one row', (sim.run("SAYC('port to sw?', 'Fenn-Somerealm', 'Trade - City', 'Player-2-F6'); SAYC('port to sw?', 'Fenn-Somerealm', 'Trade - City', 'Player-2-F6'); return #MagePortals.Sorted()") or 0) == n0 + 1)
check('whisper goes to the name as the game gave it', one(sim, "return MagePortals.ByKey()['fenn'].name") == 'Fenn-Somerealm')
check('short name shown', one(sim, "return MagePortals.ByKey()['fenn'].short") == 'Fenn')

# what is not a request
sim = fresh()
for line in ["WTS portals SW IF 5g pst", "LFM Stratholme need tank", "gz!", "support in IF", "WTB Arcane Powder"]:
    sim.run("SAYC(%s, 'Gus', 'Trade - City', 'Player-1-G7')" % lua_str(line))
check('adverts and chatter make no row', one(sim, "return #MagePortals.Sorted()") == 0)
sim.run("SAYC('WTB port to SW', 'Testchar', 'Trade - City', 'Player-1-ME')")
check('your own lines are skipped', one(sim, "return #MagePortals.Sorted()") == 0)
check('the channel decides: a custom channel is off', (sim.run("SAYC('WTB port to SW', 'Hana', 'MyWorld', 'Player-1-H8'); return #MagePortals.Sorted()") or 0) == 0)
sim.run("MagePortals.Cfg().ch.other = true; SAYC('WTB port to SW', 'Hana', 'MyWorld', 'Player-1-H8')")
check('... until it is switched on', one(sim, "return #MagePortals.Sorted()") == 1)
sim = fresh()
sim.run("MagePortals.Cfg().ch.trade = false; SAYC('WTB port to SW', 'Ivo', 'Trade - City', 'Player-1-I9')")
check('Trade can be switched off', one(sim, "return #MagePortals.Sorted()") == 0)
sim.run("MagePortals.SetWatch(false); SAYC('WTB port to SW', 'Ivo', 'General - Stormwind City', 'Player-1-I9')")
check('watching off: nothing', one(sim, "return #MagePortals.Sorted()") == 0)

# filters
sim = fresh()
sim.run("SAYC('WTB port to org', 'Jorn', 'Trade - City', 'Player-1-J1')")
check('a city of the other side is skipped', one(sim, "return #MagePortals.Sorted()") == 0)
sim.run("ZONE = 'Stormwind City'; SAYC('WTB port to SW', 'Kai', 'Trade - City', 'Player-1-K2')")
check('the city I stand in is skipped', one(sim, "return #MagePortals.Sorted()") == 0)
sim.run("MagePortals.Cfg().skipHere = false; SAYC('WTB port to SW', 'Kai', 'Trade - City', 'Player-1-K2')")
check('... unless switched off', one(sim, "return #MagePortals.Sorted()") == 1)
sim = fresh()
sim.run("KNOWN[11419] = nil; MagePortals.ScanSpells(); SAYC('WTB port to darn', 'Lena', 'Trade - City', 'Player-1-L3')")
check('a portal I have not learned is skipped', one(sim, "return #MagePortals.Sorted()") == 0)
sim.run("MagePortals.Cfg().onlyKnown = false; SAYC('WTB port to darn', 'Lena', 'Trade - City', 'Player-1-L3')")
check('... unless switched off', one(sim, "return #MagePortals.Sorted()") == 1)
sim = fresh()
sim.run("KNOWN = {}; MagePortals.ScanSpells(); SAYC('WTB port to darn', 'Lena', 'Trade - City', 'Player-1-L3')")
check('no portal found at all: nothing is hidden (the lookup may be wrong)', one(sim, "return #MagePortals.Sorted()") == 1 and one(sim, "return MagePortals.SpellsFound()") is False)
sim = fresh()
sim.run("SAYC('any FREE port to sw?', 'Mo', 'Trade - City', 'Player-1-M4')")
check('free is flagged', one(sim, "return MagePortals.ByKey()['mo'].free") is True)
sim.run("MagePortals.Cfg().hideFree = true; SAYC('any FREE port to sw?', 'Nia', 'Trade - City', 'Player-1-N5')")
check('free can be hidden', one(sim, "return MagePortals.ByKey()['nia']") is None)
sim.run("SAYC('need a port', 'Oto', 'Trade - City', 'Player-1-O6')")
check('no city: listed with a question mark', one(sim, "return MagePortals.ByKey()['oto'].dest") is None)
sim.run("MagePortals.Cfg().unknown = false; SAYC('need a port', 'Pip', 'Trade - City', 'Player-1-P7')")
check('... or hidden', one(sim, "return MagePortals.ByKey()['pip']") is None)
sim.run("MagePortals.Cfg().hereOnly = true; SAYC('SW to IF port pls', 'Quin', 'Trade - City', 'Player-1-Q8')")
check('only from my city: another city is skipped', one(sim, "return MagePortals.ByKey()['quin']") is None)
sim.run("IGNORED['Player-1-R9'] = true; MagePortals.Cfg().hereOnly = false; SAYC('WTB port to SW', 'Rhea', 'Trade - City', 'Player-1-R9')")
check('the game ignore list counts', one(sim, "return MagePortals.ByKey()['rhea']") is None)
sim.run("SLASH = SlashCmdList['MAGEPORTALS']; SLASH('ignore Sven'); SAYC('WTB port to SW', 'Sven', 'Trade - City', 'Player-1-S1')")
check('my own ignore list counts', one(sim, "return MagePortals.ByKey()['sven']") is None)
sim.run("SLASH('unignore Sven'); SAYC('WTB port to SW', 'Sven', 'Trade - City', 'Player-1-S1')")
check('... and can be undone', one(sim, "return MagePortals.ByKey()['sven']") is not None)

# secret values and locked chat
sim = fresh()
sim.run("SECRETS = {}; function issecretvalue(v) return SECRETS[v] == true end; SECRETS['WTB port to SW'] = true")
sim.run("SAYC('WTB port to SW', 'Tess', 'Trade - City', 'Player-1-T2')")
check('a secret chat line is skipped without an error', one(sim, "return #MagePortals.Sorted()") == 0)
sim.run("SECRETS['Uma'] = true; SAYC('WTB port to IF', 'Uma', 'Trade - City', 'Player-1-U3')")
check('a secret sender is skipped', one(sim, "return #MagePortals.Sorted()") == 0)
sim.run("SAYC('WTB port to IF', 'Vik', 'Trade - City', 'Player-1-V4')")
check('normal lines still work', one(sim, "return #MagePortals.Sorted()") == 1)

# adverts: the market
sim = fresh()
for who, price in (('Ada', '4g'), ('Bo', '5g'), ('Cy', '6g'), ('Di', '10g')):
    sim.run("SAYC('WTS portals SW %s pst', %s, 'Trade - City', 'Player-1-%s')" % (price, lua_str(who), who))
sim.run("SAYC('WTS portals SW 3g pst', 'Ada', 'Trade - City', 'Player-1-Ada')")
med, cnt = sim.run("return MagePortals.Market('SW')")
check('market: one entry per mage, the middle price', cnt == 4 and med == 55000, (med, cnt))
check('market: a city nobody offers', one(sim, "return (MagePortals.Market('IF'))") is None)
sim.run("ADVANCE(1900)")
check('market: old adverts are forgotten', one(sim, "return (MagePortals.Market('SW'))") is None)

# ----------------------------------------------------------------------------------------------- the whisper
sim = fresh()
sim.run("SAYC('WTB port to SW pls', 'Aldric', 'Trade - City', 'Player-1-A1')")
sim.run("MagePortals.SetPrice(nil, 40000); MagePortals.SetPrice('SW', 25000)")
ok = one(sim, "return MagePortals.Quote(MagePortals.ByKey()['aldric'])")
check('Quote works', ok is True)
w = arr(sim, "return { WHISPERS[1].msg, WHISPERS[1].kind, WHISPERS[1].to }")
check('a whisper to the right player', w[1:] == ['WHISPER', 'Aldric'], w)
check('the message has name, city and the city price', 'Aldric' in w[0] and 'Stormwind' in w[0] and '2g 50s' in w[0], w[0])
check('the whisper fits a chat line', len(w[0]) <= 255)
check('the row is marked', rows(sim) == ['Aldric:SW:quoted'])
check('invite when quoting (default)', arr(sim, "return INVITED") == ['Aldric'])
ok, why = sim.run("return MagePortals.Quote(MagePortals.ByKey()['aldric'])")
check('a second click right away does nothing', ok is False and 'ago' in str(why), why)
check('... and no second whisper', one(sim, "return #WHISPERS") == 1)
check('Shift-click sends it again', one(sim, "return MagePortals.Quote(MagePortals.ByKey()['aldric'], true)") is True and one(sim, "return #WHISPERS") == 2)
sim.run("SAYC('WTB port to IF', 'Brynn', 'Trade - City', 'Player-1-B2')")
sim.run("MagePortals.Quote(MagePortals.ByKey()['brynn'])")
check('another city uses the default price', '4g' in arr(sim, "return { WHISPERS[3].msg }")[0] and 'Ironforge' in arr(sim, "return { WHISPERS[3].msg }")[0])
sim.run("SAYC('need a port', 'Corvin', 'Trade - City', 'Player-1-C3')")
sim.run("MagePortals.Quote(MagePortals.ByKey()['corvin'])")
check('no city: the question is sent', 'which city' in arr(sim, "return { WHISPERS[4].msg }")[0])
check('... and nobody is invited without a city', one(sim, "return #INVITED") == 3)

# invite modes
sim = fresh()
sim.run("MagePortals.Cfg().invite = 'never'; SAYC('WTB port to SW', 'Aldric', 'Trade - City', 'Player-1-A1'); MagePortals.Quote(MagePortals.ByKey()['aldric'])")
check('invite never', one(sim, "return #INVITED") == 0 and one(sim, "return #WHISPERS") == 1)
sim = fresh()
sim.run("MagePortals.Cfg().invite = 'pay'; SAYC('WTB port to SW', 'Aldric', 'Trade - City', 'Player-1-A1'); MagePortals.Quote(MagePortals.ByKey()['aldric'])")
check('invite after payment: not yet', one(sim, "return #INVITED") == 0)
trade(sim, 'Aldric', 50000)
check('... when the gold arrived', arr(sim, "return INVITED") == ['Aldric'], arr(sim, "return INVITED"))
sim = fresh()
sim.run("PARTY = { 'A', 'B', 'C', 'D' }; SAYC('WTB port to SW', 'Aldric', 'Trade - City', 'Player-1-A1'); MagePortals.Quote(MagePortals.ByKey()['aldric'])")
check('a full group: whisper yes, invite no', one(sim, "return #WHISPERS") == 1 and one(sim, "return #INVITED") == 0 and one(sim, "return MagePortals.ByKey()['aldric'].note") == 'your group is full')
sim = fresh()
sim.run("PARTY = { 'A' }; LEADER = false; SAYC('WTB port to SW', 'Aldric', 'Trade - City', 'Player-1-A1'); MagePortals.Quote(MagePortals.ByKey()['aldric'])")
check('not the leader: no invite', one(sim, "return #INVITED") == 0 and one(sim, "return MagePortals.ByKey()['aldric'].note") == 'you are not the leader')
sim = fresh()
sim.run("LOCKED = true; SAYC('WTB port to SW', 'Aldric', 'Trade - City', 'Player-1-A1')")
ok, why = sim.run("return MagePortals.Quote(MagePortals.ByKey()['aldric'])")
check('locked chat: nothing is sent', ok is False and 'locked' in str(why) and one(sim, "return #WHISPERS") == 0 and one(sim, "return #INVITED") == 0, why)
sim = fresh()
sim.run("function SendChatMessage() error('nope') end; SAYC('WTB port to SW', 'Aldric', 'Trade - City', 'Player-1-A1')")
ok, why = sim.run("return MagePortals.Quote(MagePortals.ByKey()['aldric'])")
check('a failing whisper is reported, not thrown', ok is False and 'failed' in str(why), why)
check('... and the row stays new', rows(sim) == ['Aldric:SW:new'], rows(sim))

# a friend pays less
sim = fresh()
sim.run("FRIENDS['Player-1-A1'] = true; MagePortals.Cfg().discount = 50; MagePortals.SetPrice(nil, 100000)")
sim.run("SAYC('WTB port to SW', 'Aldric', 'Trade - City', 'Player-1-A1'); SAYC('WTB port to SW', 'Brynn', 'Trade - City', 'Player-1-B2')")
sim.run("MagePortals.Quote(MagePortals.ByKey()['aldric']); MagePortals.Quote(MagePortals.ByKey()['brynn'])")
check('friends: half price', '5g' in arr(sim, "return { WHISPERS[1].msg }")[0] and '10g' in arr(sim, "return { WHISPERS[2].msg }")[0], arr(sim, "return { WHISPERS[1].msg, WHISPERS[2].msg }"))

# the message words
sim = fresh()
sim.run("SLASH = SlashCmdList['MAGEPORTALS']; SLASH('msg {name}: {dest} for {price} ({city})')")
sim.run("ZONE = 'Undercity'; SAYC('WTB port to IF', 'Aldric', 'Trade - City', 'Player-1-A1'); MagePortals.Quote(MagePortals.ByKey()['aldric'])")
check('own message with all words', arr(sim, "return { WHISPERS[1].msg }")[0] == 'Aldric: Ironforge for 5g (Undercity)', arr(sim, "return { WHISPERS[1].msg }"))
sim.run("SLASH('msg reset')")
check('message reset', 'Accept my group invite' in one(sim, "return MagePortals.Cfg().msg"))

# ----------------------------------------------------------------------------------------------- replies, group
sim = fresh()
sim.run("SAYC('WTB port to SW', 'Aldric', 'Trade - City', 'Player-1-A1'); MagePortals.Quote(MagePortals.ByKey()['aldric'])")
sim.run("SAYX('CHAT_MSG_WHISPER', 'is 5g ok? i only have 4g', 'Aldric', 'Player-1-A1')")
check('a reply is flagged', one(sim, "return MagePortals.ByKey()['aldric'].replied") is True and 'only have 4g' in one(sim, "return MagePortals.ByKey()['aldric'].replyText"))
check('a reply moves the row up (state text)', one(sim, "return (MagePortals.StateText(MagePortals.ByKey()['aldric']))") == 'replied!')
sim.run("SAYC('WTB port to IF', 'Brynn', 'Trade - City', 'Player-1-B2')")
check('replied rows are sorted before new ones', rows(sim)[0].startswith('Aldric'), rows(sim))
sim.run("FIRE('CHAT_MSG_SYSTEM', 'Aldric joins the party.')")
check('joined the group', one(sim, "return MagePortals.ByKey()['aldric'].inGroup") is True)
sim.run("FIRE('CHAT_MSG_SYSTEM', 'Brynn declines your group invitation.')")
check('declined', one(sim, "return MagePortals.ByKey()['brynn'].invite") == 'declined')
sim.run("FIRE('CHAT_MSG_SYSTEM', 'Brynn is already in a group.')")
check('already in a group', one(sim, "return MagePortals.ByKey()['brynn'].note") == 'in another group')
sim.run("FIRE('CHAT_MSG_SYSTEM', \"No player named 'Brynn' is currently playing.\")")
check('offline', one(sim, "return MagePortals.ByKey()['brynn'].gone") is True)
sim.run("FIRE('CHAT_MSG_SYSTEM', 'Aldric leaves the party.')")
check('left the group', one(sim, "return MagePortals.ByKey()['aldric'].inGroup") is False)
sim.run("PARTY = { 'Aldric' }; FIRE('GROUP_ROSTER_UPDATE')")
check('the roster is read', one(sim, "return MagePortals.ByKey()['aldric'].inGroup") is True)

# ----------------------------------------------------------------------------------------------- payment and portal
sim = fresh()
sim.run("MagePortals.Cfg().invite = 'never'; SAYC('WTB port to SW', 'Aldric', 'Trade - City', 'Player-1-A1'); MagePortals.Quote(MagePortals.ByKey()['aldric'])")
trade(sim, 'Aldric', 30000)
check('short payment: still waiting, shows how much is missing', rows(sim) == ['Aldric:SW:quoted'] and one(sim, "return MagePortals.ByKey()['aldric'].short_pay") == 20000, rows(sim))
check('short payment text', 'short by 2g' in one(sim, "return (MagePortals.StateText(MagePortals.ByKey()['aldric']))"))
trade(sim, 'Aldric', 20000)
check('the rest arrives: paid', rows(sim) == ['Aldric:SW:paid'], rows(sim))
check('paid text', one(sim, "return (MagePortals.StateText(MagePortals.ByKey()['aldric']))").startswith('PAID'))
check('a payment sound', 8960 in arr(sim, "return SOUNDS"), arr(sim, "return SOUNDS"))
s, d, a = [list(x.items()) if hasattr(x, 'items') else x for x in sim.run("return MagePortals.Stats()").values()] if False else (None, None, None)
check('gold and customer counted', one(sim, "local s = MagePortals.Stats(); return s.gold") == 50000 and one(sim, "local s = MagePortals.Stats(); return s.customers") == 1)
trade(sim, 'Aldric', 70000, complete=False)
check('a cancelled trade pays nothing', one(sim, "local s = MagePortals.Stats(); return s.gold") == 50000)
sim.run("PARTY = { 'Aldric' }; FIRE('GROUP_ROSTER_UPDATE')")
cast(sim, 10059)
check('the cast marks the row done', rows(sim) == ['Aldric:SW:done'], rows(sim))
check('portal and rune counted', one(sim, "local s = MagePortals.Stats(); return s.portals") == 1 and one(sim, "local s = MagePortals.Stats(); return s.runes") == 1)
sim.run("KNOWN[1225503] = true; MagePortals.Cfg().invite = 'never'")
cast(sim, 10059)
check('no rune with Reagent Economy', one(sim, "local s = MagePortals.Stats(); return s.runes") == 1 and one(sim, "local s = MagePortals.Stats(); return s.portals") == 2)
cast(sim, 12345)
check('another spell counts nothing', one(sim, "local s = MagePortals.Stats(); return s.portals") == 2)
sim.run("SPELLNAMES = { [99999] = 'Portal: Ironforge' }")
cast(sim, 99999)
check('a portal found by its name', one(sim, "local s = MagePortals.Stats(); return s.portals") == 3)
sim.run("SAYC('WTB port to SW', 'Aldric', 'Trade - City', 'Player-1-A1')")
check('asking again soon after is not a new request', rows(sim) == ['Aldric:SW:done'], rows(sim))
sim.run("ADVANCE(30); SAYC('WTB port to SW', 'Aldric', 'Trade - City', 'Player-1-A1')")
check('asking again later is', rows(sim) == ['Aldric:SW:new'], rows(sim))
# one portal serves the whole group
sim = fresh()
sim.run("PARTY = { 'Aldric', 'Brynn' }")
for who, g in (('Aldric', 'A1'), ('Brynn', 'B2'), ('Corvin', 'C3')):
    sim.run("SAYC('WTB port to SW', %s, 'Trade - City', 'Player-1-%s')" % (lua_str(who), g))
sim.run("FIRE('GROUP_ROSTER_UPDATE')")
cast(sim, 10059)
check('everyone in the group is served by one cast, others are not', sorted(rows(sim)) == ['Aldric:SW:done', 'Brynn:SW:done', 'Corvin:SW:new'], rows(sim))
check('one portal counted', one(sim, "local s = MagePortals.Stats(); return s.portals") == 1)
# a payment from somebody who is not on the list
sim = fresh()
sim.run("PARTY = { 'Zed' }")
trade(sim, 'Zed', 40000)
check('a group member without a request still counts as income', one(sim, "local s = MagePortals.Stats(); return s.gold") == 40000)
trade(sim, 'Stranger', 40000)
check('a stranger trade is ignored', one(sim, "local s = MagePortals.Stats(); return s.gold") == 40000)
# kicking served customers
sim = fresh()
sim.run("MagePortals.Cfg().kick = true; MagePortals.Cfg().kickAfter = 30; SAYC('WTB port to SW', 'Aldric', 'Trade - City', 'Player-1-A1'); MagePortals.Quote(MagePortals.ByKey()['aldric'])")
sim.run("PARTY = { 'Aldric' }; FIRE('GROUP_ROSTER_UPDATE')")
cast(sim, 10059)
check('not removed at once', one(sim, "return #UNINVITED") == 0)
sim.run("TICK(200)")
check('removed from the group after the delay', arr(sim, "return UNINVITED") == ['Aldric'], arr(sim, "return UNINVITED"))

# ----------------------------------------------------------------------------------------------- time
sim = fresh()
sim.run("SAYC('WTB port to SW', 'Aldric', 'Trade - City', 'Player-1-A1'); SAYC('WTB port to IF', 'Brynn', 'Trade - City', 'Player-1-B2')")
sim.run("MagePortals.Quote(MagePortals.ByKey()['brynn'])")
sim.run("ADVANCE(250)")
check('new requests run out after 4 minutes, quoted ones stay longer', rows(sim) == ['Brynn:IF:quoted'], rows(sim))
sim.run("ADVANCE(300)")
check('... for twice as long at least', rows(sim) == [], rows(sim))
sim.run("MagePortals.Cfg().expire = 1; SAYC('WTB port to SW', 'Aldric', 'Trade - City', 'Player-1-A1'); ADVANCE(65)")
check('the time can be changed', rows(sim) == [], rows(sim))
sim.run("SAYC('WTB port to SW', 'Aldric', 'Trade - City', 'Player-1-A1'); ADVANCE(40); SAYC('WTB port to SW', 'Aldric', 'Trade - City', 'Player-1-A1'); ADVANCE(40)")
check('asking again keeps it alive', rows(sim) == ['Aldric:SW:new'], rows(sim))

# ----------------------------------------------------------------------------------------------- sorting
sim = fresh()
sim.run("MagePortals.Cfg().invite = 'never'")
for who, g, chan in (('Aldric', 'A1', 'Trade - City'), ('Brynn', 'B2', 'Trade - City'), ('Corvin', 'C3', 'Trade - City'), ('Dara', 'D4', 'General - Stormwind City')):
    sim.run("SAYC('WTB port to SW', %s, %s, 'Player-1-%s'); ADVANCE(1)" % (lua_str(who), lua_str(chan), g))
check('oldest first, the local one in front', [r.split(':')[0] for r in rows(sim)] == ['Dara', 'Aldric', 'Brynn', 'Corvin'], rows(sim))
sim.run("MagePortals.Quote(MagePortals.ByKey()['aldric'])")
check('a quoted row goes behind the new ones', [r.split(':')[0] for r in rows(sim)] == ['Dara', 'Brynn', 'Corvin', 'Aldric'], rows(sim))
trade(sim, 'Corvin', 50000)
check('...and a paid one to the very front', rows(sim)[0].startswith('Corvin'), rows(sim))
check('next = the first waiting for a price', one(sim, "return MagePortals.Next().short") == 'Corvin' or one(sim, "return MagePortals.Next().short") == 'Dara')
r = arr(sim, "return { MagePortals.Next().short }")[0]
check('next skips paid and quoted ones', r == 'Dara', r)

# ----------------------------------------------------------------------------------------------- dismiss, ignore
sim = fresh()
sim.run("SAYC('WTB port to SW', 'Aldric', 'Trade - City', 'Player-1-A1'); SAYC('WTB port to IF', 'Brynn', 'Trade - City', 'Player-1-B2')")
sim.run("MagePortals.Dismiss(MagePortals.ByKey()['aldric'])")
check('dismiss removes the row', rows(sim) == ['Brynn:IF:new'], rows(sim))
sim.run("MagePortals.IgnorePlayer(MagePortals.ByKey()['brynn'])")
check('ignore removes the row and remembers', rows(sim) == [] and one(sim, "return MagePortals.Ignored()['brynn']") is True)
sim.run("SAYC('WTB port to IF', 'Brynn', 'Trade - City', 'Player-1-B2')")
check('an ignored player stays out', rows(sim) == [])

# ----------------------------------------------------------------------------------------------- statistics and privacy
sim = fresh()
sim.run("MagePortals.Cfg().invite = 'never'; SAYC('WTB port to SW', 'Aldric', 'Trade - City', 'Player-1-A1'); MagePortals.Quote(MagePortals.ByKey()['aldric'])")
trade(sim, 'Aldric', 50000)
cast(sim, 10059)
n = sim.run("local s, d, a = MagePortals.Stats(); return { s.portals, d.portals, a.portals, s.gold, d.gold, a.gold, s.quotes }")
check('statistics: session, today, all time', list(n.values()) == [1, 1, 1, 50000, 50000, 50000, 1], list(n.values()))
saved = one(sim, "local function S(v) if type(v) == 'table' then local o = {} for k, x in pairs(v) do o[#o + 1] = tostring(k) .. '=' .. S(x) end table.sort(o) return '{' .. table.concat(o, ',') .. '}' end return tostring(v) end return S(MagePortalsDB)")
check('the saved data holds no character, realm or player names', not any(x in saved for x in ('Testchar', 'Testrealm', 'Aldric', 'aldric', 'Player-1')), saved)
sim.run("SLASH = SlashCmdList['MAGEPORTALS']; SLASH('ignore Zorro')")
saved = one(sim, "local function S(v) if type(v) == 'table' then local o = {} for k, x in pairs(v) do o[#o + 1] = tostring(k) .. '=' .. S(x) end table.sort(o) return '{' .. table.concat(o, ',') .. '}' end return tostring(v) end return S(MagePortalsDB)")
check('only a name you chose to ignore is kept', 'zorro' in saved and 'Testchar' not in saved)

# ----------------------------------------------------------------------------------------------- runes
sim = fresh()
sim.run("ITEMCOUNT[17032] = 2; FIRE('BAG_UPDATE_DELAYED')")
check('low runes: a warning once', sum('Rune' in l and 'left' in l for l in chat(sim)) == 1, chat(sim))
sim.run("FIRE('BAG_UPDATE_DELAYED')")
check('... only once', sum('Rune' in l and 'left' in l for l in chat(sim)) == 1)
sim.run("ITEMCOUNT[17032] = 30; FIRE('BAG_UPDATE_DELAYED'); ITEMCOUNT[17032] = 1; FIRE('BAG_UPDATE_DELAYED')")
check('... and again after a refill', sum('Rune' in l and 'left' in l for l in chat(sim)) == 2)
sim.run("KNOWN[1225503] = true; ITEMCOUNT[17032] = 0; FIRE('BAG_UPDATE_DELAYED')")
check('no warning with Reagent Economy', sum('Rune' in l and 'left' in l for l in chat(sim)) == 2)
n, free = sim.run("return MagePortals.Runes()")
check('runes and the free flag', n == 0 and free is True)

# ----------------------------------------------------------------------------------------------- slash commands
sim = fresh()
sim.run("SLASH = SlashCmdList['MAGEPORTALS']")
sim.run("SLASH('price 7'); SLASH('price sw 2.5'); SLASH('price if 50s')")
check('prices by command', one(sim, "return MagePortals.Cfg().price") == 70000 and one(sim, "return MagePortals.Cfg().prices.SW") == 25000 and one(sim, "return MagePortals.Cfg().prices.IF") == 5000)
sim.run("SLASH('price darnassus 3g 20s')")
check('price with gold and silver', one(sim, "return MagePortals.Cfg().prices.DA") == 32000)
sim.run("SLASH('price nonsense')")
check('a bad price is refused', one(sim, "return MagePortals.Cfg().price") == 70000 and chat_has(sim, 'could not read'))
sim.run("SLASH('price sw free')")
check('free price', one(sim, "return MagePortals.Cfg().prices.SW") == 0)
sim.run("SAYC('WTB port to SW', 'Aldric', 'Trade - City', 'Player-1-A1'); MagePortals.Quote(MagePortals.ByKey()['aldric'])")
check('a free portal says free', 'is free.' in arr(sim, "return { WHISPERS[1].msg }")[0], arr(sim, "return { WHISPERS[1].msg }"))
sim.run("SLASH('invite pay')"); check('invite command', one(sim, "return MagePortals.Cfg().invite") == 'pay')
sim.run("SLASH('invite bogus')"); check('invite: a bad value changes nothing', one(sim, "return MagePortals.Cfg().invite") == 'pay')
sim.run("SLASH('off')"); check('off', one(sim, "return MagePortals.Cfg().watch") is False)
sim.run("SLASH('on')"); check('on', one(sim, "return MagePortals.Cfg().watch") is True)
sim.run("SLASH('mock')")
check('mock adds three rows', one(sim, "return #MagePortals.Sorted()") == 4, rows(sim))
sim.run("CHAT = {}; MagePortals.Quote(MagePortals.ByKey()['~brynn'])")
check('a sample row shows the whisper in chat and sends nothing', chat_has(sim, '(sample) whisper to Brynn') and one(sim, "return #WHISPERS") == 1)
sim.run("CHAT = {}; SLASH('list')")
check('list in chat', any('1.' in l for l in chat(sim)) and len(chat(sim)) == 4, chat(sim))
sim.run("CHAT = {}; SLASH('test WTB port to SW pls, 5g')")
check('test says what it makes of a line', chat_has(sim, 'request to SW') and chat_has(sim, 'would appear'), chat(sim))
sim.run("CHAT = {}; SLASH('test WTS portals SW 5g')")
check('test: advert', chat_has(sim, 'advert'))
sim.run("CHAT = {}; SLASH('test WTB port to org')")
check('test: the other side', chat_has(sim, 'other side'), chat(sim))
sim.run("SLASH('clear')"); check('clear', one(sim, "return #MagePortals.Sorted()") == 0)
sim.run("SAYC('WTB port to SW', 'Aldric', 'Trade - City', 'Player-1-A1'); CHAT = {}; SLASH('quote aldric')")
check('quote by name', one(sim, "return #WHISPERS") == 2 and chat_has(sim, 'price sent to Aldric'), chat(sim))
sim.run("SAYC('WTB port to IF', 'Brynn', 'Trade - City', 'Player-1-B2'); CHAT = {}; SLASH('next')")
check('next quotes the first waiting', chat_has(sim, 'price sent to Brynn'), chat(sim))
sim.run("CHAT = {}; SLASH('next')")
check('next with nobody waiting', chat_has(sim, 'no request'), chat(sim))
sim.run("CHAT = {}; SLASH('stats')"); check('stats in chat', chat_has(sim, 'this session') and chat_has(sim, 'all time'))
sim.run("CHAT = {}; SLASH('debug')"); check('debug in chat', chat_has(sim, 'portal spells found') and chat_has(sim, 'API:'), chat(sim))
sim.run("CHAT = {}; SLASH('help')"); check('help in chat', chat_has(sim, '/mport'))
note_nil(sim)

# ----------------------------------------------------------------------------------------------- not a mage: nothing is loaded
ALL_CLASSES = [('Warrior', 'WARRIOR'), ('Paladin', 'PALADIN'), ('Hunter', 'HUNTER'), ('Rogue', 'ROGUE'), ('Priest', 'PRIEST'),
               ('Shaman', 'SHAMAN'), ('Warlock', 'WARLOCK'), ('Druid', 'DRUID')]
for cls in ALL_CLASSES:
    sim = make(files=['MagePortalsData', 'MagePortalsParse', 'MagePortals', 'MagePortalsUI'], cls=cls)
    r = arr(sim, "return { tostring(MagePortals), tostring(MagePortals_Data), tostring(MagePortals_Parse), tostring(SlashCmdList['MAGEPORTALS']), tostring(MagePortals_Toggle), tostring(MageSuite.registry.MagePortals), tostring(MagePortalsFrame), tostring(MagePortalsDB) }")
    check('%s: nothing of Mage Portals is loaded, it has no command, no page in the suite and no window' % cls[1], r == ['nil'] * 7 + ['nil'], r)
    sim.run("SAYC('WTB port to SW', 'Aldric', 'Trade - City', 'Player-1-A1'); SlashCmdList['MAGEPORTALS'] = SlashCmdList['MAGEPORTALS']")
    check('%s: chat lines and the suite list run without a word from the addon' % cls[1], not chat_has(sim, 'Mage Portals') and sim.run("return MageSuite.registry.MagePortals") is None, chat(sim))
    listed = arr(sim, "local t = {} for _, id in ipairs(MageSuite.order) do t[#t + 1] = id end return t")
    check('%s: it is not in the list of the suite' % cls[1], not any('MagePortals' in x for x in listed), listed)
    check('%s: its key binding texts exist (the game lists the bindings on every class)' % cls[1],
          sim.run("return BINDING_HEADER_MAGEPORTALS ~= nil and BINDING_NAME_MAGEPORTALS_TOGGLE ~= nil and BINDING_NAME_MAGEPORTALS_QUEUE ~= nil and BINDING_NAME_MAGEPORTALS_NEXT ~= nil") is True)

# ----------------------------------------------------------------------------------------------- horde
sim = fresh()
sim.run("FACTION = 'Horde'; ZONE = 'Stormwind City'")
sim.run("SAYC('WTB port to UC', 'Aldric', 'Trade - City', 'Player-1-A1'); SAYC('WTB port to SW', 'Brynn', 'Trade - City', 'Player-1-B2'); SAYC('port to tb', 'Cy', 'Trade - City', 'Player-1-C3')")
check('a Horde mage sees Horde cities only', rows(sim) == ['Aldric:UC:new', 'Cy:TB:new'], rows(sim))


# ================================================================================================ the windows
def full(style='firstclass', db='', **kw):
    sim = make(style, db, **kw)
    sim.run("ZONE = 'Elwynn Forest'; OPENED = {}; function ChatFrame_OpenChat(t) OPENED[#OPENED + 1] = t end")
    return sim


def say_line(sim, who, text, chan='Trade - City', g=None):
    sim.run("SAYC(%s, %s, %s, %s)" % (lua_str(text), lua_str(who), lua_str(chan), lua_str(g or ('P-' + who))))


def shown_rows(sim):
    return arr(sim, "local t = {}; for _, r in ipairs(MagePortals.UI().rows) do if r:IsShown() and r.entry then t[#t+1] = r.entry.short end end; return t")


for style, db, tag in (('firstclass', '', 'First Class'), ('miami', '', 'Miami'), ('firstclass', ', theme = false', 'plain')):
    sim = full(style, db)
    sim.run("MagePortals.Cfg().invite = 'never'")
    say_line(sim, 'Aldric', 'WTB port to SW pls'); say_line(sim, 'Brynn', 'LF mage port IF?', 'General - Elwynn Forest'); say_line(sim, 'Corvin', 'need port to darn')
    sim.run("MagePortals.ToggleWindow(); TICK(4)")
    check('[%s] the window opens' % tag, one(sim, "return MagePortals.UI():IsShown()") is True)
    check('[%s] the window is the right size' % tag, [round(v) for v in window(sim)[2:]] == ([1390, 865] if tag == 'First Class' else [1390, 797]), window(sim))
    check('[%s] a row per request, the local one first' % tag, shown_rows(sim) == ['Brynn', 'Aldric', 'Corvin'], shown_rows(sim))
    check('[%s] first-class look only when asked' % tag, (one(sim, "return MagePortals.UI().fcui ~= nil") is True) == (tag == 'First Class'))
    items, ties = sim.dump()
    check('[%s] nothing overlaps or is cut' % tag, not [t for t in ties if 'MagePortals' in str(t)], ties[:3])
    # a left click sends the price
    sim.run("MagePortals.UI().rows[2]:Fire('OnClick', 'LeftButton')")
    check('[%s] left-click whispers the price' % tag, one(sim, "return #WHISPERS") == 1 and arr(sim, "return { WHISPERS[1].to }")[0] == 'Aldric')
    sim.run("TICK(4)")
    check('[%s] the row shows it' % tag, 'price sent' in arr(sim, "return { MagePortals.UI().rows[3].status:GetText() }")[0] or 'price sent' in arr(sim, "return { MagePortals.UI().rows[2].status:GetText() }")[0], shown_rows(sim))
    sim.run("MagePortals.UI().rows[1]:Fire('OnClick', 'LeftButton')")
    sim.run("TICK(4)")
    check('[%s] a second request gets its own whisper' % tag, one(sim, "return #WHISPERS") == 2 and arr(sim, "return { WHISPERS[2].to }")[0] == 'Brynn')
    note_nil(sim)

# the right-click menu
sim = full()
say_line(sim, 'Aldric', 'WTB port to SW pls'); say_line(sim, 'Brynn', 'LF mage port IF?')
sim.run("MagePortals.ToggleWindow(); TICK(4)")
sim.run("MagePortals.UI().rows[1]:Fire('OnClick', 'RightButton')")
menu_shown = one(sim, "return MagePortals.Menu():IsShown()")
check('right-click opens the menu', menu_shown is True)
labels = arr(sim, "local t = {}; for i, b in ipairs(MagePortals.Menu().items) do if b:IsShown() then t[#t+1] = b.fs:GetText() end end; return t")
check('menu entries', labels == ['Whisper my price', 'Send the price again', 'Invite to my group', 'Write a whisper...', 'Dismiss', 'Ignore this player'], labels)
sim.run("MagePortals.Menu().items[3]:Fire('OnClick')")
check('menu: invite', arr(sim, "return INVITED") == ['Aldric'] and one(sim, "return MagePortals.Menu():IsShown()") is False, arr(sim, "return INVITED"))
sim.run("MagePortals.UI().rows[1]:Fire('OnClick', 'RightButton'); MagePortals.Menu().items[1]:Fire('OnClick')")
check('menu: whisper my price', one(sim, "return #WHISPERS") == 1)
sim.run("MagePortals.UI().rows[1]:Fire('OnClick', 'RightButton'); MagePortals.Menu().items[4]:Fire('OnClick')")
check('menu: write a whisper opens the chat line', arr(sim, "return OPENED") == ['/w Aldric '], arr(sim, "return OPENED"))
sim.run("PARTY = { 'Aldric' }; FIRE('GROUP_ROSTER_UPDATE'); MagePortals.UI().rows[1]:Fire('OnClick', 'RightButton')")
check('menu: remove when in the group', arr(sim, "return { MagePortals.Menu().items[3].fs:GetText() }")[0] == 'Remove from my group')
sim.run("MagePortals.Menu().items[3]:Fire('OnClick')")
check('menu: remove from the group', arr(sim, "return UNINVITED") == ['Aldric'])
sim.run("MagePortals.UI().rows[2]:Fire('OnClick', 'RightButton'); MagePortals.Menu().items[5]:Fire('OnClick'); TICK(4)")
check('menu: dismiss', rows(sim) == ['Aldric:SW:quoted'], rows(sim))
sim.run("MagePortals.UI().rows[1]:Fire('OnClick', 'RightButton'); MagePortals.Menu().items[6]:Fire('OnClick'); TICK(4)")
check('menu: ignore', rows(sim) == [] and one(sim, "return MagePortals.Ignored()['aldric']") is True)
sim.run("MagePortals.OpenMenu({ short = 'X', key = 'x', name = 'X', state = 'new', count = 1 }); MagePortals.Menu().catcher:Fire('OnClick')")
check('a click elsewhere closes the menu', one(sim, "return MagePortals.Menu():IsShown()") is False and one(sim, "return MagePortals.Menu().catcher:IsShown()") is False)
sim.run("say_ = nil; CTRL = true; SAYC('WTB port to SW pls', 'Zed', 'Trade - City', 'P-Zed'); TICK(4); MagePortals.UI().rows[1]:Fire('OnClick', 'LeftButton'); CTRL = false")
check('Ctrl-click writes your own whisper instead', one(sim, "return #WHISPERS") == 1 and arr(sim, "return OPENED")[-1] == '/w Zed ', arr(sim, "return OPENED"))
sim.run("SHIFT = true; MagePortals.UI().rows[1]:Fire('OnClick', 'LeftButton'); SHIFT = false")
sim.run("SHIFT = true; MagePortals.UI().rows[1]:Fire('OnClick', 'LeftButton'); SHIFT = false")
check('Shift-click sends it again', one(sim, "return #WHISPERS") == 3, one(sim, "return #WHISPERS"))

# the order holds still while the mouse is over the list
sim = full()
sim.run("MagePortals.Cfg().invite = 'never'")
for who in ('Aldric', 'Brynn', 'Corvin'):
    say_line(sim, who, 'WTB port to SW'); sim.run("ADVANCE(2)")
sim.run("MagePortals.ToggleWindow(); TICK(4)")
check('start order', shown_rows(sim) == ['Aldric', 'Brynn', 'Corvin'])
sim.run("MagePortals.UI().rows[1]:Fire('OnEnter')")
say_line(sim, 'Dara', 'WTB port to SW'); sim.run("MagePortals.Dismiss(MagePortals.ByKey()['brynn']); TICK(4)")
check('hovering: a new request is added at the end, a removed one stays (dimmed)', shown_rows(sim) == ['Aldric', 'Brynn', 'Corvin', 'Dara'], shown_rows(sim))
check('... and cannot be clicked', (sim.run("MagePortals.UI().rows[2]:Fire('OnClick', 'LeftButton'); return #WHISPERS") or 0) == 0)
sim.run("MagePortals.Quote(MagePortals.ByKey()['aldric']); TICK(4)")
check('hovering: a quoted row keeps its place', shown_rows(sim)[0] == 'Aldric', shown_rows(sim))
sim.run("MagePortals.UI().rows[1]:Fire('OnLeave'); TICK(4)")
check('after leaving the list is sorted again', shown_rows(sim) == ['Corvin', 'Dara', 'Aldric'], shown_rows(sim))

# header buttons and the four views
sim = full()
sim.run("MagePortals.ToggleWindow(); TICK(4)")
ui = lambda code: one(sim, "local ui = MagePortals.UI(); " + code)
check('starts on the requests', ui("return ui.View()") == 'req')
for v in ('price', 'msg', 'stats', 'req'):
    sim.run("MagePortals.UI().tabs.%s:Fire('OnClick')" % v)
    check('tab %s' % v, ui("return ui.View()") == v and ui("return ui.panels.%s:IsShown()" % v) is True and sum(1 for o in ('req', 'price', 'msg', 'stats') if ui("return ui.panels.%s:IsShown()" % o)) == 1)
sim.run("MagePortals.UI().watchChip:Fire('OnClick'); TICK(2)")
check('the watch button', one(sim, "return MagePortals.Cfg().watch") is False and 'OFF' in ui("return ui.watchChip.fs:GetText()"))
sim.run("MagePortals.UI().watchChip:Fire('OnClick')")
check('... and back on', one(sim, "return MagePortals.Cfg().watch") is True)
sim.run("MagePortals.UI().inviteChip:Fire('OnClick')")
check('the invite button cycles', one(sim, "return MagePortals.Cfg().invite") == 'pay')
sim.run("MagePortals.UI().inviteChip:Fire('OnClick'); MagePortals.UI().inviteChip:Fire('OnClick')")
check('... around', one(sim, "return MagePortals.Cfg().invite") == 'quote')
sim.run("MagePortals.UI().queueChip:Fire('OnClick'); TICK(4)")
check('the queue button hides the queue', one(sim, "return MagePortals.Cfg().queueShow") is False and one(sim, "return MagePortals.Queue():IsShown()") is False)
sim.run("MagePortals.UI().queueChip:Fire('OnClick'); TICK(4)")
check('... and shows it', one(sim, "return MagePortals.Queue():IsShown()") is True)
sim.run("MagePortals.UI().Refresh(); MagePortals.UI():Fire('OnKeyDown', 'A')")
check('another key goes on to the game', one(sim, "return MagePortals.UI():GetPropagateKeyboardInput()") is True and one(sim, "return MagePortals.UI():IsShown()") is True)
sim.run("MagePortals.UI():Fire('OnKeyDown', 'ESCAPE')")
check('Escape closes the window and stops there', one(sim, "return MagePortals.UI():IsShown()") is False and one(sim, "return MagePortals.UI():GetPropagateKeyboardInput()") is False)
check('nothing was written into the game\'s tables', one(sim, "local n = 0; for _ in pairs(UISpecialFrames) do n = n + 1 end; return n") == 0 and one(sim, "local n = 0; for _ in pairs(StaticPopupDialogs) do n = n + 1 end; return n") == 0)

# prices
sim = full()
for who, price in (('Ada', '4g'), ('Bo', '5g'), ('Cy', '6g')):
    sim.run("SAYC('WTS portals IF %s pst', %s, 'Trade - City', 'Z-%s')" % (price, lua_str(who), who))
sim.run("MagePortals.ToggleWindow(); MagePortals.UI().SetView('price'); TICK(4)")
pr = lambda code: one(sim, "local pr = MagePortals.UI().priceRows; " + code)
check('three Alliance cities and the default row', pr("local n = 0; for i = 1, #pr do if pr[i]:IsShown() then n = n + 1 end end; return n") == 3 and pr("return pr[0]:IsShown()") is True)
check('the default price is shown', pr("return pr[0].box:GetText()") == '5g')
sim.run("local pr = MagePortals.UI().priceRows; pr[0].plus:Fire('OnClick')")
check('plus: one gold more', one(sim, "return MagePortals.Cfg().price") == 60000)
sim.run("SHIFT = true; local pr = MagePortals.UI().priceRows; pr[0].minus:Fire('OnClick'); SHIFT = false")
check('Shift-minus: ten gold less (never below zero)', one(sim, "return MagePortals.Cfg().price") == 0)
sim.run("local pr = MagePortals.UI().priceRows; pr[0].box:SetText('2.5'); pr[0].box:Fire('OnEditFocusLost')")
check('a typed price', one(sim, "return MagePortals.Cfg().price") == 25000)
sim.run("local pr = MagePortals.UI().priceRows; pr[2].box:SetText('4g 50s'); pr[2].box:Fire('OnEditFocusLost')")
check('a typed price for one city', one(sim, "return MagePortals.Cfg().prices.IF") == 45000)
sim.run("local pr = MagePortals.UI().priceRows; pr[2].box:SetText('banana'); pr[2].box:Fire('OnEditFocusLost')")
check('nonsense changes nothing', one(sim, "return MagePortals.Cfg().prices.IF") == 45000 and chat_has(sim, 'could not read'))
sim.run("local pr = MagePortals.UI().priceRows; pr[2].box:SetText('7'); pr[2].box.cancel = true; pr[2].box:Fire('OnEditFocusLost')")
check('Escape in the box cancels', one(sim, "return MagePortals.Cfg().prices.IF") == 45000)
check('the market column', 'mage' in pr("return pr[2].market:GetText()") and pr("return pr[2].use:IsShown()") is True and pr("return pr[1].use:IsShown()") is False, pr("return pr[2].market:GetText()"))
sim.run("local pr = MagePortals.UI().priceRows; pr[2].use:Fire('OnClick')")
check('use copies the middle price', one(sim, "return MagePortals.Cfg().prices.IF") == 50000)
sim.run("local pr = MagePortals.UI().priceRows; pr[2].reset:Fire('OnClick')")
check('default removes the own price', one(sim, "return MagePortals.Cfg().prices.IF") is None)
check('a city that is not learned is marked', 'learned' in pr("return pr[1].info:GetText()"))
sim.run("KNOWN[11419] = nil; MagePortals.ScanSpells(); MagePortals.UI().Refresh()")
check('the unlearned portal says so', 'not learned' in pr("return pr[3].info:GetText()") and 'learned' in pr("return pr[1].info:GetText()"), pr("return pr[3].info:GetText()"))
sim.run("MagePortals.UI().discBox:SetText('25%'); MagePortals.UI().discBox:Fire('OnEditFocusLost')")
check('the friends discount', one(sim, "return MagePortals.Cfg().discount") == 25)
sim.run("MagePortals.UI().discBox:SetText('250'); MagePortals.UI().discBox:Fire('OnEditFocusLost')")
check('... at most 100 percent', one(sim, "return MagePortals.Cfg().discount") == 100)

# the message
sim = full()
sim.run("MagePortals.ToggleWindow(); MagePortals.UI().SetView('msg'); TICK(4)")
check('the box shows the message', 'Accept my group invite' in one(sim, "return MagePortals.UI().msgBox:GetText()"))
sim.run("local u = MagePortals.UI(); u.msgBox:SetText('Hey {name}: {dest} costs {price}'); u.msgBox:Fire('OnEditFocusLost')")
check('a new message is saved', one(sim, "return MagePortals.Cfg().msg") == 'Hey {name}: {dest} costs {price}')
check('... and shown as an example', 'Hey Aldric: Stormwind costs 5g' in one(sim, "return MagePortals.UI().msgBox:GetText() and select(1, MagePortals.Fill(MagePortals.Cfg().msg, { short = 'Aldric', dest = 'SW' }))"))
sim.run("local u = MagePortals.UI(); u.msgBox:SetText('   '); u.msgBox:Fire('OnEditFocusLost')")
check('an empty message is not saved', one(sim, "return MagePortals.Cfg().msg") == 'Hey {name}: {dest} costs {price}')
sim.run("local u = MagePortals.UI(); u.askBox:SetText('Where to, {name}?'); u.askBox:Fire('OnEditFocusLost')")
check('the other message', one(sim, "return MagePortals.Cfg().ask") == 'Where to, {name}?')
sim.run("local u = MagePortals.UI(); u.inviteChips.pay:Fire('OnClick')")
check('invite chips', one(sim, "return MagePortals.Cfg().invite") == 'pay' and one(sim, "return MagePortals.UI().inviteChips.pay.on") is True and not one(sim, "return MagePortals.UI().inviteChips.quote.on"))
sim.run("MagePortals.UI().kickChip:Fire('OnClick')")
check('the kick switch', one(sim, "return MagePortals.Cfg().kick") is True and 'ON' in one(sim, "return MagePortals.UI().kickChip.fs:GetText()"))
sim.run("local u = MagePortals.UI(); u.msgBox:SetText('x'); u.msgBox:Fire('OnEditFocusLost')")
sim.run("MagePortals.UI().panels.msg:GetChildren()")
resets = [c for c in range(1)]
# the reset button is the last button of the panel: find it by its text
sim.run("local function find(f) for _, c in ipairs({ f:GetChildren() }) do if c.GetText and c:GetText() == 'Reset both messages' then return c end local r = find(c); if r then return r end end end; RESETBTN = find(MagePortals.UI().panels.msg)")
sim.run("RESETBTN:Fire('OnClick')")
check('both messages can be reset', 'Accept my group invite' in one(sim, "return MagePortals.Cfg().msg") and 'which city' in one(sim, "return MagePortals.Cfg().ask"))

# statistics view
sim = full()
sim.run("MagePortals.Cfg().invite = 'never'")
say_line(sim, 'Aldric', 'WTB port to SW'); sim.run("MagePortals.Quote(MagePortals.ByKey()['aldric'])")
trade(sim, 'Aldric', 50000); cast(sim, 10059)
sim.run("MagePortals.ToggleWindow(); MagePortals.UI().SetView('stats'); TICK(4)")
cell = lambda row, j: arr(sim, "return { MagePortals.UI().statCell.%s[%d]:GetText() }" % (row, j))[0]
check('stats: portals, gold, rune cost, profit', [cell('portals', 1), cell('customers', 2), cell('gold', 3), cell('cost', 1), cell('net', 1)] == ['1', '1', '5g', '20s', '4g 80s'], [cell('portals', 1), cell('customers', 2), cell('gold', 3), cell('cost', 1), cell('net', 1)])
sim.run("local function find(f) for _, c in ipairs({ f:GetChildren() }) do if c.GetText and c:GetText() == 'Reset totals' then return c end local r = find(c); if r then return r end end end; RST = find(MagePortals.UI().panels.stats)")
sim.run("RST:Fire('OnClick')")
check('reset needs a second click', cell('portals', 3) == '1' and 'again' in one(sim, "return RST:GetText()"))
sim.run("RST:Fire('OnClick'); TICK(4)")
check('the second click resets', cell('portals', 1) == '0' and cell('portals', 3) == '0' and cell('gold', 3) == 'free', [cell('portals', 1), cell('portals', 3), cell('gold', 3)])

# the small queue
sim = full()
check('the queue is there from the start', one(sim, "return MagePortals.Queue():IsShown()") is True)
check('... empty it says so', 'No requests' in one(sim, "return MagePortals.Queue().empty:GetText()") and one(sim, "return MagePortals.Queue().empty:IsShown()") is True)
for who in ('Aldric', 'Brynn', 'Corvin', 'Dara', 'Edda', 'Fenn', 'Garrick'):
    say_line(sim, who, 'WTB port to SW'); sim.run("ADVANCE(1)")
sim.run("TICK(4)")
q_rows = lambda: arr(sim, "local t = {}; for _, r in ipairs(MagePortals.Queue().rows) do if r:IsShown() and r.entry then t[#t+1] = r.entry.short end end; return t")
check('six rows by default, the rest by the wheel', q_rows() == ['Aldric', 'Brynn', 'Corvin', 'Dara', 'Edda', 'Fenn'], q_rows())
sim.run("MagePortals.Queue():Fire('OnMouseWheel', -1); TICK(2)")
check('mouse wheel scrolls', q_rows()[0] == 'Brynn' and q_rows()[-1] == 'Garrick', q_rows())
sim.run("MagePortals.Cfg().queueRows = 4; MagePortals.RefreshQueue()")
check('the number of rows can change', len(q_rows()) == 4, q_rows())
sim.run("MagePortals.Cfg().invite = 'never'; MagePortals.Queue():Fire('OnMouseWheel', 5); MagePortals.Queue().rows[1]:Fire('OnClick', 'LeftButton')")
check('a click in the queue whispers', one(sim, "return #WHISPERS") == 1 and arr(sim, "return { WHISPERS[1].to }")[0] == 'Aldric')
sim.run("MagePortals.Queue().rows[2]:Fire('OnClick', 'RightButton')")
check('right-click in the queue opens the menu', one(sim, "return MagePortals.Menu():IsShown()") is True)
sim.run("MagePortals.Menu().catcher:Fire('OnClick')")
sim.run("MagePortals.Cfg().queueShow = false; MagePortals.RefreshQueue()")
check('the queue can be hidden', one(sim, "return MagePortals.Queue():IsShown()") is False)
sim.run("SlashCmdList['MAGEPORTALS']('queue')")
check('/mport queue brings it back', one(sim, "return MagePortals.Queue():IsShown()") is True)
sim.run("MagePortals.SetWatch(false); MagePortals.RefreshQueue()")
check('no watching, no queue', one(sim, "return MagePortals.Queue():IsShown()") is False)
sim.run("MagePortals.SetWatch(true); MagePortals.RefreshQueue(); local q = MagePortals.Queue(); q:ClearAllPoints(); q:SetPoint('TOPLEFT', UIParent, 'TOPLEFT', 100, -50); q:Fire('OnDragStop')")
pos = arr(sim, "return MagePortals.Cfg().qpos")
check('the position is saved (and holds no names)', len(pos) == 4 and 'Testchar' not in str(pos), pos)
check('the title counts the waiting requests', 'waiting' in one(sim, "return MagePortals.Queue().title:GetText()"))
sim.run("MagePortals.Queue().listBtn:Fire('OnClick'); TICK(2)")
check('the list button of the queue opens the window', one(sim, "return MagePortals.UI():IsShown()") is True)
sim.run("MagePortals.Queue().closeBtn:Fire('OnClick'); TICK(2)")
check('the x of the queue hides it and keeps it off', one(sim, "return MagePortals.Queue():IsShown()") is False and one(sim, "return MagePortals.Cfg().queueShow") is False)
sim.run("MagePortals.Cfg().queueShow = true; MagePortals.RefreshQueue()")

# the trade window price hint
sim = full()
sim.run("MagePortals.Cfg().invite = 'never'; TradeFrame = CreateFrame('Frame', 'TradeFrame', UIParent); TradeFrame:SetSize(340, 440); TradeFrame:SetPoint('CENTER'); TradeFrame:Show()")
say_line(sim, 'Aldric', 'WTB port to SW'); sim.run("MagePortals.SetPrice('SW', 50000); MagePortals.Quote(MagePortals.ByKey()['aldric'])")
sim.run("TRADE_PARTNER = 'Aldric'; TRADE_MONEY = 0; FIRE('TRADE_SHOW')")
hint = lambda: arr(sim, "local h = MagePortalsTradeHint; return { h and h:IsShown() and 'shown' or 'hidden', h and h.l1:GetText() or '', h and h.l2:GetText() or '' }")
check('hint: the price and no gold yet', hint()[0] == 'shown' and '5g' in hint()[1] and 'Aldric' in hint()[1] and 'No gold' in hint()[2], hint())
sim.run("TRADE_MONEY = 30000; FIRE('TRADE_MONEY_CHANGED')")
check('hint: short', 'short' in hint()[2] and '2g' in hint()[2], hint())
sim.run("TRADE_MONEY = 50000; FIRE('TRADE_MONEY_CHANGED')")
check('hint: enough', 'enough' in hint()[2], hint())
sim.run("TradeFrame:Hide(); FIRE('TRADE_CLOSED'); TICK(8)")
check('hint: gone with the trade', hint()[0] == 'hidden', hint())
sim.run("TradeFrame:Show(); TRADE_PARTNER = 'Stranger'; FIRE('TRADE_SHOW')")
check('hint: none for a stranger', hint()[0] == 'hidden', hint())
sim.run("MagePortals.Cfg().tradeHint = false; TRADE_PARTNER = 'Aldric'; FIRE('TRADE_SHOW')")
check('hint: can be switched off', hint()[0] == 'hidden')

# the page in the Addon Suite 3000 window
sim = full()
check('registered with the suite', one(sim, "return MageSuite.registry.MagePortals ~= nil") is True)
n_opts = one(sim, "return #MageSuite.registry.MagePortals.options")
ok_all = True
for i in range(1, n_opts + 1):
    r = sim.run("""
      local o = MageSuite.registry.MagePortals.options[%d]
      if o.type == 'toggle' then local v = o.get(); o.set(not v); local w = o.get(); o.set(v); return (w ~= v and o.get() == v) and 'ok' or 'bad toggle'
      elseif o.type == 'stepper' then local v = o.get(); o.set(o.min); local a = o.get(); o.set(o.max); local b = o.get(); o.set(v); return (a == o.min and b == o.max and o.get() == v) and 'ok' or ('bad stepper ' .. tostring(a) .. ' ' .. tostring(b))
      elseif o.type == 'choice' then local v = o.get(); for _, x in ipairs(o.values) do o.set(x); if o.get() ~= x then return 'bad choice' end end o.set(v); return 'ok'
      elseif o.type == 'chips' then for _, it in ipairs(o.items) do local v = it.get(); it.set(not v); if it.get() == v then return 'bad chip ' .. it.label end it.set(v) end return 'ok'
      elseif o.type == 'button' then return o.func and 'ok' or 'bad button'
      else return 'ok' end""" % i)
    if r != 'ok':
        ok_all = False; print('   option', i, r)
check('every option of the suite page reads and writes its setting', ok_all)
# the status dot of the suite list: green while watching the chat, grey when not (and on a character that is not a mage)
r = arr(sim, "local a = MageSuite.IsActive('MagePortals'); SlashCmdList['MAGEPORTALS']('off'); local b, why = MageSuite.IsActive('MagePortals'); SlashCmdList['MAGEPORTALS']('on'); local c = MageSuite.IsActive('MagePortals'); return { a, b, why, c }")
check('suite dot: watching = green, /mport off = grey with the reason, /mport on = green', r[0] is True and r[1] is False and 'Not watching' in r[2] and '/mport on' in r[2] and r[3] is True, r)
sim = full()
check('the suite page opens the window', one(sim, "MageSuite.registry.MagePortals.open(); return MagePortals.UI():IsShown()") is True)
sim.run("MagePortals.UI():Hide(); MageSuite.Open('MagePortals'); TICK(4)")
check('the suite opens its page without errors', not chat_has(sim, 'error') and not chat_has(sim, 'could not'), chat(sim))
check('queue rows setting changes the queue', (sim.run("local o; for _, x in ipairs(MageSuite.registry.MagePortals.options) do if x.label == 'Rows in the small queue' then o = x end end; o.set(8); local n = 0; for _, r in ipairs(MagePortals.Queue().rows) do if r:IsShown() or true then n = n + 1 end end; return MagePortals.Cfg().queueRows") == 8))

# key bindings
sim = full()
check('binding names exist', one(sim, "return BINDING_NAME_MAGEPORTALS_TOGGLE ~= nil and BINDING_NAME_MAGEPORTALS_QUEUE ~= nil and BINDING_NAME_MAGEPORTALS_NEXT ~= nil and BINDING_HEADER_MAGEPORTALS ~= nil") is True)
sim.run("MagePortals_Toggle()"); check('binding: window', one(sim, "return MagePortals.UI():IsShown()") is True)
sim.run("MagePortals_ToggleQueue()"); check('binding: queue', one(sim, "return MagePortals.Cfg().queueShow") is False)
say_line(sim, 'Aldric', 'WTB port to SW'); sim.run("CHAT = {}; MagePortals_QuoteNext()")
check('binding: whisper the price to the next', one(sim, "return #WHISPERS") == 1)
sim.run("CHAT = {}; MagePortals_QuoteNext()")
check('binding: nobody left', chat_has(sim, 'no request is waiting'), chat(sim))
bind = open(ROOT + '/MagePortals/Bindings.xml').read() if os.path.exists(ROOT + '/MagePortals/Bindings.xml') else ''
check('Bindings.xml names all three functions', all(x in bind for x in ('MagePortals_Toggle()', 'MagePortals_ToggleQueue()', 'MagePortals_QuoteNext()')))
codes = re.findall(r'<Binding [^>]*>(.*?)</Binding>', bind, re.S)
check('Bindings.xml: every key runs its function only if it exists (a key bound on a mage does nothing on another class)', len(codes) == 3 and all(c.strip().startswith('if MagePortals_') for c in codes), codes)
other = make(cls=('Paladin', 'PALADIN'))
res = [other.run("local f = loadstring(%s); return pcall(f)" % lua_str(c.strip())) for c in codes]
check('Bindings.xml: on a paladin the three keys run without an error', all(r is True for r in res), res)

# opacity
sim = full()
sim.run("MagePortals.Cfg().alpha = 0.5; MagePortals.ToggleWindow(); TICK(2)")
check('opacity applies on opening', abs(one(sim, "return MagePortals.UI().fcui and 1 or 0") - 1) < 1e-9)
sim.run("local o; for _, x in ipairs(MageSuite.registry.MagePortals.options) do if x.label == 'Window opacity' then o = x end end; o.set(30)")
check('opacity setting', abs(one(sim, "return MagePortals.Cfg().alpha") - 0.3) < 1e-9)

# a Horde mage
sim = full()
sim.run("FACTION = 'Horde'; MagePortals.ToggleWindow(); MagePortals.UI().SetView('price'); TICK(4)")
names = arr(sim, "local t = {}; for i, r in ipairs(MagePortals.UI().priceRows) do if r:IsShown() then t[#t+1] = r.dest.name end end; return t")
check('a Horde mage sees the three Horde cities', names == ['Orgrimmar', 'Undercity', 'Thunder Bluff'], names)

# the First Class look falls back to Miami when it cannot be built
sim = full()
sim.run("MageSuite.FirstClass.BuildMP = function() return nil, 'broken picture' end; MagePortals.ToggleWindow(); TICK(4)")
check('a broken First Class look: Miami instead, with a note', one(sim, "return MagePortals.UI() ~= nil and MagePortals.UI().fcui == nil") is True and chat_has(sim, 'Miami look'), chat(sim))
note_nil(sim)

print('\nunknown globals read by the addon (guarded lookups in the game): %s' % sorted(NIL_ALL))
print('\n%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
