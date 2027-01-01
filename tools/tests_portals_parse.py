"""Mage Portals: the chat parser on a pile of made-up lines (what is a request, what is an advert, which city, which price).

    python tools/tests_portals_parse.py
Pure Lua functions: no widgets needed, so this loads the two files into a bare Lua state.
"""
import os, sys
from lupa import LuaRuntime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

lua = LuaRuntime(unpack_returned_tuples=True)
lua.execute("loadstring = loadstring or load; unpack = unpack or table.unpack")
lua.execute("function UnitClass() return 'Mage', 'MAGE' end")          # (the data file stops on every class but the mage)
for f in ('MagePortalsData', 'MagePortalsParse'):
    r = lua.execute("local f,e=loadstring(%s,'%s'); if not f then return e end; f()" % (
        '[==[' + open(ROOT + '/MagePortals/%s.lua' % f, encoding='utf-8').read() + ']==]', f))
    if r: raise SystemExit(r)
PARSE = lua.eval("function(t, w) local r = MagePortals_Parse.Parse(t, { whisper = w }); return r.kind, r.dest or '', table.concat(r.dests, ','), r.from or '', r.offer or 0, r.free and 1 or 0, r.tip and 1 or 0, r.score, MagePortals_Parse.Describe(r), table.concat(r.why, ' | '), (function() local t = {}; for _, a in ipairs(r.ads) do t[#t+1] = a.key .. '=' .. a.price end; return table.concat(t, ',') end)() end")

passed = failed = 0
def check(name, cond, extra=''):
    global passed, failed
    if cond: passed += 1
    else: failed += 1
    print(('PASS ' if cond else 'FAIL ') + name + ('   ' + str(extra) if extra and not cond else ''))

def parse(t, whisper=False):
    r = PARSE(t, whisper)
    return dict(kind=r[0], dest=r[1], dests=r[2], frm=r[3], offer=r[4], free=r[5], tip=r[6], score=r[7], desc=r[8], why=r[9], ads=r[10])

# (line, kind, destination) -- destination '' = none named
REQ = [
 ("WTB port to SW", "request", "SW"),
 ("WTB port SW pls", "request", "SW"),
 ("LF mage port to IF", "request", "IF"),
 ("LF port IF 5g", "request", "IF"),
 ("port to IF pls", "request", "IF"),
 ("port to if please", "request", "IF"),
 ("need port to ironforge", "request", "IF"),
 ("Need a portal to Stormwind", "request", "SW"),
 ("can anyone port me to ironforge?", "request", "IF"),
 ("can someone port me to stormwind please", "request", "SW"),
 ("any mage port to darn?", "request", "DA"),
 ("any mage that can port me to Darnassus", "request", "DA"),
 ("anyone selling portal to IF?", "request", "IF"),
 ("anybody selling ports to sw", "request", "SW"),
 ("who sells portals to stormwind", "request", "SW"),
 ("who can port me to sw", "request", "SW"),
 ("SW to IF port?", "request", "IF"),
 ("port from sw to if", "request", "IF"),
 ("sw -> if port pls", "request", "IF"),
 ("I'm in IF, need a port to SW", "request", "SW"),
 ("looking for a mage to port me to stormwind", "request", "SW"),
 ("looking for mage portal to SW, will tip 5g", "request", "SW"),
 ("if you can port me to IF I'll tip 5g", "request", "IF"),
 ("port to SW? I tip", "request", "SW"),
 ("WTB mage port UC 5g", "request", "UC"),
 ("need port to undercity", "request", "UC"),
 ("LF port to orgrimmar pls", "request", "OG"),
 ("port org pls", "request", "OG"),
 ("any mage for org?", "request", "OG"),
 ("anyone port me to thunder bluff", "request", "TB"),
 ("lf mage port TB pls", "request", "TB"),
 ("TB port please", "request", "TB"),
 ("need tele to if", "request", "IF"),
 ("tp to sw pls", "request", "SW"),
 ("lf portal ironforge", "request", "IF"),
 ("port to sw?", "request", "SW"),
 ("SW port?", "request", "SW"),
 ("IF portal pls", "request", "IF"),
 ("WTB port to Stormwind 10g", "request", "SW"),
 ("wtb portal stormwind 10 gold", "request", "SW"),
 ("port me to darn pls", "request", "DA"),
 ("Need a mage for portal", "request", ""),
 ("any mage port?", "request", ""),
 ("LF port pls", "request", ""),
 ("anyone have a portal?", "request", ""),
 ("need port", "request", ""),
 ("wtb port sw or if", "request", "SW"),
 ("Suche Portal nach Sturmwind", "request", "SW"),
 ("brauche portal nach eisenschmiede bitte", "request", "IF"),
 ("kann jemand ein Portal nach Unterstadt machen?", "request", "UC"),
 ("Suche Mage fuer Portal nach Donnerfels", "request", "TB"),
 ("wer macht Portal nach Eisenschmiede?", "request", "IF"),
 ("Portal nach Sturmwind gesucht", "request", "SW"),
 ("jemand ein Portal nach Orgrimmar?", "request", "OG"),
 ("Suche Magier, Portal nach Eisenschmiede bitte", "request", "IF"),
 ("LF mage SW", "request", "SW"),
 ("need mage for IF pls", "request", "IF"),
 ("PORT TO SW PLS", "request", "SW"),
 ("any portals to ironforge going? will pay", "request", "IF"),
 ("is there a mage here that can port me to SW", "request", "SW"),
]
for line, kind, dest in REQ:
    r = parse(line)
    check('request: ' + line, r['kind'] == kind and r['dest'] == dest, r['desc'] + '  ' + r['why'])

ADV = [
 ("WTS portals SW IF 5g each pst", "advert"),
 ("WTS Portals to Stormwind 5g PST", "advert"),
 ("Mage portals to SW/IF/DARN 5g each, PST", "advert"),
 ("Mage here, portals to SW and IF 3g", "advert"),
 ("selling portals ironforge stormwind 5g", "advert"),
 ("Offering portals: SW, IF, Darn - 4g each - whisper me", "advert"),
 ("portal service SW IF 5g pst", "advert"),
 ("WTS Portals Org UC TB 5g", "advert"),
 ("Mage portals available: UC, ORG, TB. Tips welcome", "advert"),
 ("free portals to SW, tips appreciated", "advert"),
 ("SW portal 5g", "advert"),
 ("Portals to IF 4g pst", "advert"),
 ("WTS ports SW IF DARN 5g/ea", "advert"),
 ("Mage portals SW, IF, Darn 5g", "advert"),
 ("Verkaufe Portale nach Sturmwind 5g", "advert"),
 ("Biete Portale nach Eisenschmiede 5g", "advert"),
 ("WTS portal IF 3g. Portal SW 5g", "advert"),
 ("selling port sw 5g and if 3g pst", "advert"),
 ("LFM portals SW IF Darn Org UC TB", "advert"),
 ("anyone need a port? SW IF", "advert"),
 ("Anyone need a portal to SW? pst", "advert"),
 ("who needs a port? mage here", "advert"),
]
for line, kind in ADV:
    r = parse(line)
    check('advert: ' + line, r['kind'] == kind, r['desc'] + '  ' + r['why'])

NOT = [
 "support in IF",
 "if you can come to the party let me know",
 "WTS [Thunderfury, Blessed Blade of the Windseeker] 5000g",
 "LFM Stratholme need tank and healer",
 "gz on the level",
 "what is the best spec for mage",
 "I will port to the dark portal later",
 "guild recruiting, we raid thursday, pst",
 "darn it, I lost the roll",
 "if I had a portal I would use it",
 "anyone want to do dungeons",
 "mage tower in stormwind is cool",
 "the portal room in ironforge is hard to find",
 "buying linen cloth 1g each",
 "WTB Arcane Powder",
 "Sell your junk at the vendor",
 "have fun in SW",
 "how do I get to ironforge",
 "ironforge is nice",
 "free bags for everyone",
 "any tips for leveling?",
 "I am selling my mount",
 "org mmo is the best",
 "who wants to trade",
 "orgrimmar auction house is expensive",
]
NOT += [
 "LF mage for dungeon",
 "LFM Scholomance need tank healer mage",
 "need mage for boost",
 "LF mage dps for ZF",
 "need port to dalaran",
 "WTB teleport to Dalaran",
 "looking for mage guild",
 "lf mage",
]
for line in NOT:
    r = parse(line)
    check('nothing: ' + line, r['kind'] == 'none', r['desc'] + '  ' + r['why'])

r = parse("need a port to booty bay")
check('foreign place', r['kind'] == 'none', r['desc'])
r = parse("need port to sw then to dalaran")
check('foreign place with a city', r['kind'] == 'request' and r['dest'] == 'SW', r['desc'])

# which part of the line decides: origin, offer, free, tip
r = parse("SW to IF port?")
check('origin sw dest if', r['frm'] == 'SW' and r['dest'] == 'IF', r['desc'])
r = parse("port from IF to SW pls")
check('origin if dest sw', r['frm'] == 'IF' and r['dest'] == 'SW', r['desc'])
r = parse("I'm in SW need port to IF 5g")
check('offer 5g, from sw', r['offer'] == 50000 and r['frm'] == 'SW' and r['dest'] == 'IF', r['desc'])
r = parse("WTB port to IF, 2g 50s")
check('offer 2g50s', r['offer'] == 25000, r['desc'])
r = parse("WTB port to IF 2.5g")
check('offer 2.5g', r['offer'] == 25000, r['desc'])
r = parse("WTB port to IF 50s")
check('offer 50s', r['offer'] == 5000, r['desc'])
r = parse("WTB port to IF 3 gold")
check('offer 3 gold', r['offer'] == 30000, r['desc'])
r = parse("WTB port to IF 2g50")
check('offer 2g50', r['offer'] == 20000 or r['offer'] == 25000, r['desc'])
r = parse("any FREE port to sw?")
check('free flag', r['free'] == 1 and r['kind'] == 'request', r['desc'])
r = parse("feel free to port me to sw, I will tip")
check('feel free is not free', r['free'] == 0, r['desc'])
r = parse("port to sw please, I can tip")
check('tip flag', r['tip'] == 1 and r['kind'] == 'request', r['desc'])
r = parse("WTB port to SW 500 gold")
check('no silly 500g offer', r['offer'] in (0, 5000000), r['desc'])
r = parse("WTB port to SW, 5 sec cooldown?")
check('seconds are not silver', r['offer'] == 0, r['desc'])
r = parse("wtb port sw, lvl 60 gnome")
check('level is not a price', r['offer'] == 0, r['desc'])

# adverts: the price per city
r = parse("WTS portals SW 5g IF 3g pst")
check('ad prices pair up', r['ads'] == 'SW=50000,IF=30000', r['ads'] + ' ' + r['desc'])
r = parse("WTS portals SW IF Darn 4g each pst")
check('one price for all', r['ads'] == 'SW=40000,IF=40000' or r['ads'].startswith('SW=40000,IF=40000'), r['ads'] + ' ' + r['desc'])
r = parse("selling port to sw, 4g, tips welcome")
check('one city one price', r['ads'] == 'SW=40000', r['ads'] + ' ' + r['desc'])

# the strict short names
check('"if" as a word', parse("port to sw if you can")['dests'] == 'SW', parse("port to sw if you can")['desc'])
check('"if" after to', parse("port to if")['dest'] == 'IF')
check('"IF" in capitals', parse("LF port IF")['dest'] == 'IF')
check('"darn it" is no city', parse("port to sw darn it")['dests'] == 'SW', parse("port to sw darn it")['desc'])
check('"if" in a list', parse("WTS portals SW IF DARN 5g")['dests'] == 'SW,IF,DA', parse("WTS portals SW IF DARN 5g")['desc'])
check('lower case list', parse("portals sw if org 5g")['dests'] == 'SW,IF,OG', parse("portals sw if org 5g")['desc'])
check('"org" after to', parse("wtb port to org")['dest'] == 'OG')
check('"the org" is no city', parse("the org is recruiting, need port to sw")['dest'] == 'SW')
check('dark portal is a place', parse("lf group for the dark portal")['kind'] == 'none')
check('whole words only', parse("support to IF please")['kind'] == 'none', parse("support to IF please")['desc'])

# whispers
r = parse("hi, can you port me to IF?", True)
check('whisper request', r['kind'] == 'request' and r['dest'] == 'IF', r['desc'])
r = parse("how much for a portal to SW", True)
check('whisper: how much', r['kind'] == 'request' and r['dest'] == 'SW', r['desc'])
r = parse("portal?", True)
check('whisper: portal?', r['kind'] == 'request', r['desc'])
r = parse("ok thanks", True)
check('whisper: thanks is nothing', r['kind'] == 'none', r['desc'])
r = parse("WTS portals SW IF 5g", True)
check('whisper: advert stays an advert', r['kind'] == 'advert', r['desc'])

# colours, links and icons
r = parse("|cff00ff00WTB|r port to |cffffffffSW|r")
check('colour codes', r['kind'] == 'request' and r['dest'] == 'SW', r['desc'])
r = parse("WTB port to SW {rt1}")
check('raid icon', r['kind'] == 'request' and r['dest'] == 'SW', r['desc'])
r = parse("WTS |cff0070dd|Hitem:19019::::::::60:::::::|h[Thunderfury]|h|r and port to SW 5g")
check('item link = advert', r['kind'] != 'request', r['desc'])

print('\n%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
