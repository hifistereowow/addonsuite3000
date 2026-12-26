"""Mage Library: the data, how books are recognised, the pointer, and the window in every style.

Runs the real addon Lua in the widget simulation with made-up quests, bags and map positions (see ml_sim.py).
    python tools/tests_library.py            (writes preview images to /tmp)
"""
import os, sys, re, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ml_sim import *
import ml_preview
from ml_preview import HANDED

passed = failed = 0


def check(name, cond, extra=''):
    global passed, failed
    if cond:
        passed += 1
    else:
        failed += 1
    print(('PASS ' if cond else 'FAIL ') + name + (' ' + str(extra) if extra and not cond else ''))
    return cond


def lua(sim, code):
    return sim.run(code)


def chat(sim):
    return list(sim.run("return CHAT").values())


def clear_chat(sim):
    sim.run("CHAT = {}")


def chat_has(sim, text):
    return any(text in l for l in chat(sim))


def fresh(handed=HANDED, bags=(), style='firstclass', db='', ldb='', faction='Alliance', level=60, filler=0, extra='', open_window=False, load=True):
    sim = build(style=style, db=db, ldb=ldb, faction=faction, level=level, filler=filler)
    book_quests(sim, handed)
    for k, (bag, item, name) in enumerate(bags):
        sim.run("BAGS[%d] = BAGS[%d] or { n = 8 }; table.insert(BAGS[%d], { %d, %s })" % (bag, bag, bag, item, lua_str(name)))
    if extra:
        sim.run(extra)
    if load:
        load_lib(sim)
        sim.run("TICK(); ANSWER(true); TICK()")
    if open_window:
        sim.run("MageLibrary.Toggle()")
        sim.run("TICK()")
    return sim


def counts(sim):
    r = sim.run("local c = MageLibrary.Counts(); return { c.handed, c.waiting, c.earlier, c.implied, c.total }")
    return [int(v) for v in r.values()]


def next_book(sim):
    r = sim.run("local b = MageLibrary.NextBook(); return b and b.n or ''")
    return str(r) if r else ''


def handed_names(sim):
    return sorted(str(v) for v in sim.run("local t = {}; for _, b in ipairs(MageLibrary.Books) do if MageLibrary.IsHanded(b) then t[#t + 1] = b.n end end; return t").values())


ok = True

# ---------------------------------------------------------------- 1. the data
sim = build()
sim.load(ROOT + '/MageLibrary/MageLibraryData.lua')
r = sim.run('''
local D = MageLibrary_Data
local n, lv, bad, items = 0, {}, {}, {}
local seen = {}
for i, b in ipairs(D.books) do
  n = n + 1
  lv[b.q] = (lv[b.q] or 0) + 1
  if seen[b.n] then bad[#bad+1] = "dup " .. b.n end
  seen[b.n] = true
  if not D.zones[b.m] then bad[#bad+1] = "zone? " .. b.n end
  if b.x < 0 or b.x > 100 or b.y < 0 or b.y > 100 then bad[#bad+1] = "xy " .. b.n end
  for _, f in ipairs({"n","m","x","y","q"}) do if b[f] == nil then bad[#bad+1] = f .. " nil " .. b.n end end
  for k, v in pairs(b) do if type(v) == "string" and v:find("[\\128-\\255]") then bad[#bad+1] = "nonascii " .. b.n .. " " .. k end end
  if b.alt then for _, f in ipairs({"m","x","y","w"}) do if b.alt[f] == nil then bad[#bad+1] = "alt " .. f .. " " .. b.n end end end
  if b.item then if items[b.item] then bad[#bad+1] = "item dup " .. b.n end; items[b.item] = true end
  if b.area and b.area ~= "A" and b.area ~= "H" then bad[#bad+1] = "area " .. b.n end
end
return { n = n, l20 = lv[20], l35 = lv[35], l45 = lv[45], l60 = lv[60], bad = table.concat(bad, "; ") }
''')
ok &= check('data: 40 books', r['n'] == 40, r['n'])
ok &= check('data: quest levels 16 x 20, 8 x 35, 8 x 45, 8 x 60 (as the Warcraft Wiki lists them)', (r['l20'], r['l35'], r['l45'], r['l60']) == (16, 8, 8, 8), (r['l20'], r['l35'], r['l45'], r['l60']))
ok &= check('data: unique names, known zones, coordinates 0-100, plain text only, unique item IDs', r['bad'] == '', r['bad'])
r = sim.run('''
local D = MageLibrary_Data
local t, ids35, noid, dup, seen = {}, {}, 0, 0, {}
for _, b in ipairs(D.books) do if b.item then seen[b.item] = true end end
for _, m in ipairs(D.milestones) do
  for _, x in ipairs(m.rewards) do
    if not x[2] then noid = noid + 1 else
      if seen[x[2]] then dup = dup + 1 end
      seen[x[2]] = true
    end
    if m.n == 35 then ids35[#ids35+1] = x[1] .. ":" .. tostring(x[2]) end
  end
  t[#t+1] = m.n .. "/" .. m.quest .. "/" .. m.lvl .. "/" .. #m.rewards
end
local lib = D.librarians
return { ms = table.concat(t, " "), ids35 = table.concat(ids35, ","), noid = noid, dup = dup, a = lib.Alliance.name .. " " .. lib.Alliance.m, h = lib.Horde.name .. " " .. lib.Horde.m }
''')
ok &= check('data: four rewards at 10 / 20 / 25 / 35 books, quests 78150 79536 82208 84394', r['ms'] == '10/78150/1/2 20/79536/20/2 25/82208/35/3 35/84394/50/3', r['ms'])
ok &= check("data: every reward has an item ID (icon and tooltip), none twice, also not a book; the 35 books step has the pendant 277202",
            r['noid'] == 0 and r['dup'] == 0 and r['ids35'] == "Antique Bulwark:281637,Artifact Seeker's Pendant:277202,Museum Keeper's Chain:281636",
            (r['noid'], r['dup'], r['ids35']))
ok &= check('data: both librarians',r['a'] == 'Garion Wendell 1453' and r['h'] == 'Owen Thadd 1458', (r['a'], r['h']))

# ---------------------------------------------------------------- 2. names
sim = fresh(handed=[], open_window=False)
r = sim.run('''
local L = MageLibrary
local t = {}
local bad = {}
for i, b in ipairs(L.Books) do
  local m = L.MatchName(b.n)
  if m ~= b then bad[#bad+1] = b.n end
  if L.MatchName(b.n:upper()) ~= b then bad[#bad+1] = "upper " .. b.n end
end
local function M(s) local b = L.MatchName(s); return b and b.n or "" end
return { bad = table.concat(bad, "; "),
  curly = M("Archmage Theocritus\\226\\128\\153 Research Journal"),
  aka = M("Nar'thalas Almanac"),
  dal = M("The Dalaran Digest"),
  rumi1 = M("Rumi of Gnomeregan"),
  rumi2 = M("Rumi of Gnomeregan: The Collected Works"),
  dash = M("Northern Kalimdor \\226\\128\\147 A Comprehensive Guide"),
  kaboom = M("Ka Boom"),
  tail = M("Everyday Etiquette (Part 1)"), inside = M("Hand in: Defensive Magics 101"),
  none1 = M("Some Quest 3"), none2 = M("Defensive"), none3 = M(""), none4 = M("The Lady"), none5 = M("Study") }
''')
ok &= check('names: every title (and in capitals) finds its own book', r['bad'] == '', r['bad'])
ok &= check('names: curly apostrophe, en dash, other spellings, start of a title', (r['curly'], r['aka'], r['dal'], r['rumi1'], r['rumi2'], r['dash'], r['kaboom'], r['tail']) ==
            ("Archmage Theocritus' Research Journal", "Nar'thalas Almanac, Vol. 74", "The Dalaran Digest, Vol. 23", "Rumi of Gnomeregan: The Collected Works",
             "Rumi of Gnomeregan: The Collected Works", "Northern Kalimdor - A Comprehensive Guide", "Ka-Boom!", "Everyday Etiquette"), dict(r))
ok &= check('names: a long book title inside a longer quest title', r['inside'] == 'Defensive Magics 101', dict(r))
ok &= check('names: other quest titles and short fragments match nothing', (r['none1'], r['none2'], r['none3'], r['none4'], r['none5']) == ('', '', '', '', ''), dict(r))

# ---------------------------------------------------------------- 3. quests: the login scan
sim = fresh(filler=40)
c = counts(sim)
ok &= check('quests: 13 hand-ins found at login (by their quest title)', c[0] == 13 and c[4] == 13, c)
ok &= check('quests: the right books', handed_names(sim) == sorted(HANDED), handed_names(sim))
old_asked = sim.run("local n = 0; for id in pairs(REQUESTED) do if id < 20000 then n = n + 1 end end; return n")
new_asked = sim.run("local n = 0; for id in pairs(REQUESTED) do if id >= 20000 then n = n + 1 end end; return n")
ok &= check('quests: old quest numbers are not looked at (only 20000 and up)', old_asked == 0 and new_asked == 53, (old_asked, new_asked))
sim.run("MageLibrary.ScanQuests(false); TICK(); ANSWER(true); TICK()")
again = sim.run("local n = 0; for id, c in pairs(REQUESTED) do n = n + c end; return n")
ok &= check('quests: a second scan asks for nothing again', again == 53, again)
ok &= check('quests: the hand-in quest of every book is remembered', sim.run("local n = 0; for _ in pairs(MageLibrary.State().qid) do n = n + 1 end; return n") == 13)
# the game forgets titles: the saved result stays
sim.run("CACHE = {}; MageLibrary.ScanQuests(false); TICK()")
ok &= check('quests: still 13 when the game does not answer', counts(sim)[0] == 13)

# a title that never arrives
sim = fresh(handed=[], extra="DONE[88888] = true", filler=0)
pend = sim.run("local n = 0; for _ in pairs(MageLibrary.State().checked) do n = n + 1 end; return n")
sim.run("NOW = 100; TICK()")
done = sim.run("return MageLibrary.State().checked[88888] == true")
ok &= check('quests: an unanswered request is dropped after 8 seconds and not asked again', done is True and sim.run("return REQUESTED[88888]") == 1, (pend, done))

# the deep scan
sim = fresh(handed=[], extra="DONE[9000] = true; TITLE[9000] = 'Goaz Scrolls'; DONE[9100] = true; TITLE[9100] = 'Some Old Quest'")
ok &= check('quests: an old quest number is not found at login', counts(sim)[0] == 0 and sim.run("return REQUESTED[9000]") is None)
sim.run("SlashCmdList.MAGELIBRARY('rescan'); TICK(); ANSWER(true); TICK()")
ok &= check('quests: /mlib rescan looks at all quest numbers and finds it', handed_names(sim) == ['Goaz Scrolls'], handed_names(sim))
ok &= check('quests: rescan says what it does', chat_has(sim, 'looking at'))

# a quest handed in while playing
sim = fresh(handed=[HANDED[0]])
clear_chat(sim)
sim.run("DONE[90000] = true; TITLE[90000] = 'Fury of the Land'; CACHE[90000] = 'Fury of the Land'; FIRE('QUEST_TURNED_IN', 90000, 100, 200); TICK()")
ok &= check('turn-in: a hand-in is counted at once', counts(sim)[0] == 2 and chat_has(sim, 'Fury of the Land is handed in'), (counts(sim), chat(sim)))
sim.run("DONE[90001] = true; TITLE[90001] = 'Goaz Scrolls'; FIRE('QUEST_TURNED_IN', 90001); TICK(); ANSWER(true); TICK()")
ok &= check('turn-in: and one whose title the game has to load first', counts(sim)[0] == 3, counts(sim))
clear_chat(sim)
sim.run("DONE[90002] = true; TITLE[90002] = 'Some Other Quest'; CACHE[90002] = 'Some Other Quest'; FIRE('QUEST_TURNED_IN', 90002); TICK()")
ok &= check('turn-in: another quest changes nothing and says nothing', counts(sim)[0] == 3 and not chat(sim), chat(sim))

# ---------------------------------------------------------------- 4. the reward quests prove a minimum
sim = fresh(handed=[], extra="DONE[78150] = true")
c = counts(sim)
ok &= check('rewards: "Friend of the Library" done = at least 10 books (none identified)', c[0] == 0 and c[3] == 10 and c[4] == 10, c)
sim.run("DONE[82208] = true")
sim.run("MageLibrary.ScanQuests(false); TICK()")
ok &= check('rewards: the 25-book quest proves 25', counts(sim)[3] == 25 and counts(sim)[4] == 25, counts(sim))
sim.run("local b = MageLibrary.MatchName('Goaz Scrolls'); SlashCmdList.MAGELIBRARY('mark goaz')")
c = counts(sim)
ok &= check('rewards: books marked by hand count, the total does not drop below the proof', c[0] == 1 and c[4] == 25, c)

# ---------------------------------------------------------------- 5. bags
KNOWN = (228140, 'Scourge: Undead Menace or Misunderstood?')
sim = fresh(handed=[], bags=[(0, KNOWN[0], 'garbled name')])
ok &= check('bags: a known item ID is recognised whatever the name', counts(sim)[1] == 1 and next_book(sim) != '', counts(sim))
sim = fresh(handed=[], bags=[(0, 55555, 'Goaz Scrolls')])
ok &= check('bags: an unknown ID is recognised by the name', counts(sim)[1] == 1, counts(sim))
ok &= check('bags: ... and the ID is learned for the next time', sim.run("return MageLibrary.DB().items.goaz_scrolls") == 55555)
sim.run("BAGS[0] = { n = 8 }; table.insert(BAGS[0], { 55555, 'xxxx' }); FIRE('BAG_UPDATE_DELAYED'); TICK()")
ok &= check('bags: a learned ID needs no name', counts(sim)[1] == 1, counts(sim))
sim = fresh(handed=[], bags=[(7, 66666, "Fury of the Land")])
ok &= check('bags: a book in a bank bag counts too', counts(sim)[1] == 1, counts(sim))
# a book that is handed in is no "waiting" book
sim = fresh(handed=['Goaz Scrolls'], bags=[(0, 55555, 'Goaz Scrolls')])
ok &= check('bags: a book already handed in (found twice) is counted as handed only', counts(sim)[:3] == [1, 0, 0], counts(sim))
# leaving the bags
sim = fresh(handed=[], bags=[(0, 55555, 'Goaz Scrolls')])
sim.run("BAGS[0] = { n = 8 }; FIRE('BAG_UPDATE_DELAYED'); TICK()")
c = counts(sim)
ok &= check('bags: a book that left the bags is "picked up earlier" (bank?), not missing', c[1] == 0 and c[2] == 1, c)
ok &= check('bags: ... and the pointer does not send you after it again', 'Goaz' not in next_book(sim))

# announcements
sim = fresh(handed=['Goaz Scrolls'], bags=[(0, 55555, 'Bewitchments and Glamours')])
clear_chat(sim)
sim.run("table.insert(BAGS[0], { 77777, 'Fury of the Land' }); table.insert(BAGS[0], { 55556, 'Goaz Scrolls' }); FIRE('BAG_UPDATE_DELAYED'); TICK()")
ch = chat(sim)
ok &= check('announce: only the new book that is not handed in yet (not the one carried before, not a handed-in one)',
            len(ch) == 1 and 'Fury of the Land' in ch[0] and 'Garion Wendell' in ch[0], ch)
sim = fresh(handed=[], bags=[(0, 55555, 'Goaz Scrolls')], faction='Horde')
clear_chat(sim)
sim.run("table.insert(BAGS[0], { 77777, 'Fury of the Land' }); FIRE('BAG_UPDATE_DELAYED'); TICK()")
ok &= check('announce: the Horde is told about Owen Thadd', chat_has(sim, 'Owen Thadd'), chat(sim))
sim = fresh(handed=[], ldb='cfg = { announce = false }')
clear_chat(sim)
sim.run("table.insert(BAGS[0], { 77777, 'Fury of the Land' }); FIRE('BAG_UPDATE_DELAYED'); TICK()")
ok &= check('announce: off means silent', not chat(sim), chat(sim))

# secret values
sim = fresh(handed=[], extra="issecretvalue = function(v) return v == 99999 or (type(v) == 'string' and v:find('Fury') ~= nil) end; BAGS[0] = { n = 8, { 99999, 'Goaz Scrolls' }, { 12345, 'Fury of the Land' } }")
ok &= check('secret values: a hidden ID is not used (the name still is), a hidden name is not used, nothing is learned, nothing breaks',
            counts(sim)[1] == 1 and sim.run("return next(MageLibrary.DB().items)") is None, counts(sim))

# ---------------------------------------------------------------- 6. which book next
EXTRA_POS = "PLAYER.map, PLAYER.x, PLAYER.y = %d, %f, %f"
sim = fresh(handed=[], extra=EXTRA_POS % (1436, 0.454, 0.705))
ok &= check('next: standing at a book, that one is next', next_book(sim) == 'Bewitchments and Glamours', next_book(sim))
sim.run("SlashCmdList.MAGELIBRARY('mark bewitch')")
nb = next_book(sim)
ok &= check('next: handed in, then another in the same part of the world (Westfall has a second book: Rumi)', nb == 'Rumi of Gnomeregan: The Collected Works', nb)
sim.run("SlashCmdList.MAGELIBRARY('mark rumi')")
nb = next_book(sim)
ok &= check('next: and then one on the same continent (Eastern Kingdoms), not Kalimdor',
            sim.run("local b = MageLibrary.NextBook(); return b.m")  in (1429, 1431, 1432, 1437, 1435, 1434, 1428, 1418, 1423, 1422, 1421, 1420, 1425, 1416, 1417, 1455, 1427, 1419), nb)
# enemy territory
sim = fresh(handed=[], extra=EXTRA_POS % (1413, 0.563, 0.088))
ok &= check('next: standing at an enemy-territory book (Alliance), it is still not chosen', next_book(sim) != 'Arcanic Systems Manual', next_book(sim))
sim = fresh(handed=[], faction='Horde', extra=EXTRA_POS % (1413, 0.563, 0.088))
ok &= check('next: the same spot for the Horde: that book is next', next_book(sim) == 'Arcanic Systems Manual', next_book(sim))
# level
sim = fresh(handed=[], level=20, extra=EXTRA_POS % (1423, 0.718, 0.482))
ok &= check('next: level 20 does not get sent to level 60 quests', sim.run("return MageLibrary.NextBook().q") == 20, next_book(sim))
sim = fresh(handed=[], level=60, extra=EXTRA_POS % (1423, 0.718, 0.482))
ok &= check('next: level 60 standing at a level 60 book gets it', next_book(sim) == 'A Study of the Light', next_book(sim))
# a different continent costs more than any same-continent walk
sim = fresh(handed=[], extra=EXTRA_POS % (1413, 0.9, 0.9))
ok &= check('next: in Kalimdor, a Kalimdor book first', sim.run("local b = MageLibrary.NextBook(); return b.m >= 1413 and (b.m == 1413 or b.m >= 1439)") is True, next_book(sim))
# no position
sim = fresh(handed=[], extra="PLAYER.off = true")
ok &= check('next: without a map position the list order decides', next_book(sim) == 'Defensive Magics 101', next_book(sim))
# all there
sim = fresh(handed=[], extra="DONE[84394] = true")
for b in sim.run("local t = {}; for i, b in ipairs(MageLibrary.Books) do t[i] = b.key end; return t").values():
    sim.run("SlashCmdList.MAGELIBRARY('mark %s')" % str(b).replace('_', ' '))
c = counts(sim)
ok &= check('next: all 40 marked: 40 / 40 and nothing next', c[0] == 40 and c[4] == 40 and next_book(sim) == '', (c, next_book(sim)))

# ---------------------------------------------------------------- 7. the pointer
sim = fresh(handed=[], extra=EXTRA_POS % (1436, 0.454, 0.705))
clear_chat(sim)
sim.run("MageLibrary.GoTo(MageLibrary.NextBook())")
w = sim.run("return { WAYPOINT.uiMapID, WAYPOINT.x, WAYPOINT.y, SUPER }")
ok &= check('pointer: the map pin is set with the book\'s zone and place and followed', (w[1], round(w[2], 3), round(w[3], 3), w[4]) == (1436, 0.454, 0.705, True), dict(w))
ok &= check('pointer: and told in chat', chat_has(sim, 'pointing you to Bewitchments and Glamours'), chat(sim))
sim.run("WAYPOINT = nil; SUPER = nil; C_Map.CanSetUserWaypointOnMap = function() return false end")
clear_chat(sim)
sim.run("MageLibrary.GoTo(MageLibrary.NextBook())")
ok &= check('pointer: a map that takes no pin: the /way line instead', sim.run("return WAYPOINT") is None and chat_has(sim, '/way Westfall 45.4 70.5'), chat(sim))
sim.run("C_Map.CanSetUserWaypointOnMap = function() return true end")

TT = "TomTom = { calls = {}, removed = {}, AddWaypoint = function(self, m, x, y, o) TomTom.calls[#TomTom.calls + 1] = { m, x, y, o.title, o.persistent }; return 'uid' .. #TomTom.calls end, RemoveWaypoint = function(self, uid) TomTom.removed[#TomTom.removed + 1] = uid end }"
sim = fresh(handed=[], extra=TT)
sim.run("MageLibrary.GoTo(MageLibrary.Books[1])")
call = sim.run("return { TomTom.calls[1][1], TomTom.calls[1][2], TomTom.calls[1][3], TomTom.calls[1][4], TomTom.calls[1][5] }")
ok &= check('pointer: TomTom takes it when it is there (map, x and y as 0 to 1)', (call[1], round(call[2], 3), round(call[3], 3), call[4], call[5]) == (1416, 0.484, 0.576, 'Defensive Magics 101', False) and sim.run("return WAYPOINT") is None, dict(call))
sim.run("MageLibrary.GoTo(MageLibrary.Books[2])")
ok &= check('pointer: the next TomTom arrow replaces the old one', sim.run("return #TomTom.calls") == 2 and sim.run("return TomTom.removed[1]") == 'uid1')
sim = fresh(handed=[], extra=TT, ldb="cfg = { pointer = 'map' }")
sim.run("MageLibrary.GoTo(MageLibrary.Books[1])")
ok &= check('pointer: "map" ignores TomTom', sim.run("return #TomTom.calls") == 0 and sim.run("return WAYPOINT ~= nil") is True)
sim = fresh(handed=[], ldb="cfg = { pointer = 'tomtom' }")
clear_chat(sim)
sim.run("MageLibrary.GoTo(MageLibrary.Books[1])")
ok &= check('pointer: "tomtom" without TomTom sets nothing and gives the /way line', sim.run("return WAYPOINT") is None and chat_has(sim, '/way '), chat(sim))
# librarian
sim = fresh(handed=[])
clear_chat(sim)
sim.run("SlashCmdList.MAGELIBRARY('librarian')")
w = sim.run("return { WAYPOINT.uiMapID, WAYPOINT.x, WAYPOINT.y }")
ok &= check('pointer: /mlib librarian (Alliance: Stormwind Mage Tower)', (w[1], round(w[2], 3), round(w[3], 3)) == (1453, 0.49, 0.864) and chat_has(sim, 'Garion Wendell'), (dict(w), chat(sim)))
sim = fresh(handed=[], faction='Horde')
sim.run("SlashCmdList.MAGELIBRARY('librarian')")
w = sim.run("return { WAYPOINT.uiMapID, WAYPOINT.x, WAYPOINT.y }")
ok &= check('pointer: /mlib librarian (Horde: Undercity)', (w[1], round(w[2], 3), round(w[3], 3)) == (1458, 0.74, 0.324), dict(w))
# second place (Rumi)
sim = fresh(handed=[])
clear_chat(sim)
sim.run("SlashCmdList.MAGELIBRARY('next')")
ok &= check('pointer: /mlib next points to the next book', sim.run("return WAYPOINT ~= nil") is True and chat_has(sim, 'pointing you to'), chat(sim))
# a book inside a dungeon says so
sim = fresh(handed=[])
clear_chat(sim)
sim.run("MageLibrary.GoTo(MageLibrary.MatchName('Magma or Lava?'))")
ok &= check('pointer: a book inside a dungeon says so', chat_has(sim, 'in or under a dungeon'), chat(sim))

# ---------------------------------------------------------------- 8. the commands
sim = fresh(handed=HANDED, bags=[(0, KNOWN[0], KNOWN[1])])
clear_chat(sim)
sim.run("SlashCmdList.MAGELIBRARY('list')")
ch = chat(sim)
ok &= check('/mlib list: the 27 books that are not handed in (one marked "in your bags") plus a summary', len(ch) == 28 and any('(in your bags)' in l for l in ch) and '27 books not handed in' in ch[-1], (len(ch), ch[-1:]))
clear_chat(sim)
sim.run("SlashCmdList.MAGELIBRARY('mark zzz')")
ok &= check('/mlib mark: unknown name', chat_has(sim, 'no book with that name'), chat(sim))
clear_chat(sim)
sim.run("SlashCmdList.MAGELIBRARY('mark the')")
ok &= check('/mlib mark: a name that fits several books asks for more', chat_has(sim, 'match: be more specific'), chat(sim))
clear_chat(sim)
sim.run("SlashCmdList.MAGELIBRARY('mark runes of the')")
ok &= check('/mlib mark: part of a name is enough', handed_names(sim).count('Runes of the Sorcerer-Kings') == 1 and counts(sim)[0] == 14 and chat_has(sim, 'marked as handed in'), (counts(sim), chat(sim)))
sim.run("SlashCmdList.MAGELIBRARY('unmark runes of the')")
ok &= check('/mlib unmark', counts(sim)[0] == 13, counts(sim))
sim.run("SlashCmdList.MAGELIBRARY('unmark goaz')")
ok &= check('/mlib unmark: also overrides what the quests say (13 -> 12), and shows in the saved data', counts(sim)[0] == 12 and sim.run("return MageLibrary.State().unmark.goaz_scrolls") is True, counts(sim))
sim.run("SlashCmdList.MAGELIBRARY('mark goaz')")
ok &= check('/mlib mark: and back again', counts(sim)[0] == 13 and sim.run("return MageLibrary.State().unmark.goaz_scrolls") is None, counts(sim))
clear_chat(sim)
sim.run("SlashCmdList.MAGELIBRARY('reset')")
ok &= check('/mlib reset: asks first', counts(sim)[0] == 13 and chat_has(sim, 'reset confirm'), chat(sim))
sim.run("SlashCmdList.MAGELIBRARY('reset confirm')")
ok &= check('/mlib reset confirm: clears the character, then looks at the quests again (13 again, 1 in the bags)', counts(sim)[:2] == [0, 1], counts(sim))
sim.run('TICK(); ANSWER(true); TICK()')
ok &= check('/mlib reset confirm: the quests still say 13', counts(sim)[0] == 13, counts(sim))
clear_chat(sim)
sim.run("SlashCmdList.MAGELIBRARY('debug')")
ok &= check('/mlib debug: three lines', len(chat(sim)) == 3, chat(sim))
clear_chat(sim)
sim.run("SlashCmdList.MAGELIBRARY('help')")
ok &= check('/mlib help', len(chat(sim)) == 5 and chat_has(sim, '/mlib next') and chat_has(sim, '/mlib on | off'), chat(sim))
ok &= check('/magelibrary is the same command', sim.run("return SLASH_MAGELIBRARY1 == '/mlib' and SLASH_MAGELIBRARY2 == '/magelibrary'") is True)

# ---------------------------------------------------------------- 9. the window in all three looks
LOOKS = (('firstclass', '', 'fc'), ('miami', '', 'miami'), ('firstclass', ', theme = false', 'plain'))
for style, db, tag in LOOKS:
    sim = fresh(style=style, db=db, bags=[(0, KNOWN[0], KNOWN[1])], filler=10, open_window=True)
    items, ties = sim.dump()
    ok &= check('%s: window built and shown' % tag, sim.run("return MageLibraryFrame:IsShown()") is True)
    ok &= check('%s: First Class art only in the First Class look' % tag, (sim.run("return MageLibraryFrame.fcui ~= nil") is True) == (tag == 'fc'))
    ok &= check('%s: no missing widget methods (CreateAnimationGroup is guarded)' % tag, set(sim.missing()) <= {'CreateAnimationGroup'}, sim.missing())
    ok &= check('%s: no equal-level overlaps' % tag, not ties, ties[:5])
    ok &= check('%s: no unstyled template art' % tag, not [i for i in items if i.get('tpl')] or tag == 'plain')
    ww, hh = (lambda w: (round(w[2] - w[0]), round(w[3] - w[1])))(window(sim))
    ok &= check('%s: window size' % tag, (ww, hh) == ((860, 650) if tag == 'fc' else (860, 514)), (ww, hh))
    save(sim.render(window(sim), items=items), '/tmp/ml_%s.png' % tag)

    # the shelves
    shelves = sim.run('''
      local out = { ghost = 0, solid = 0, rib = 0, halo = 0 }
      for _, s in ipairs(MageLibraryFrame.slots) do
        if s.body:GetAlpha() < 0.9 then out.ghost = out.ghost + 1 else out.solid = out.solid + 1 end
        if s.rib:IsShown() then out.rib = out.rib + 1 end
        if s.halo:IsShown() then out.halo = out.halo + 1 end
      end
      return out''')
    ok &= check('%s: shelves: 14 coloured spines (13 handed in, 1 in the bags with a ribbon), 26 ghosts' % tag, (shelves['solid'], shelves['ghost'], shelves['rib']) == (14, 26, 1), dict(shelves))
    # texts
    texts = [str(t) for t in sim.run("local t = {}; for _, r in ipairs(REG) do if r._type == 'FontString' and r:IsVisible() and r._text and r._text ~= '' then t[#t + 1] = r._text end end; return t").values()]
    ok &= check('%s: shows 13 / 40, the bags line and the foot line' % tag, any(t.startswith('13 ') and '/ 40' in t for t in texts) and any('1 in your bags' in t for t in texts) and any('13 identified by quest' in t for t in texts), [t for t in texts if '13' in t])
    ok &= check('%s: the four reward cards say READY / n to go' % tag, ['READY', '7 to go', '12 to go', '22 to go'] == [t for t in texts if t == 'READY' or t.endswith(' to go')], [t for t in texts if t == 'READY' or t.endswith(' to go')])
    ok &= check('%s: next book card has a name and a place' % tag, any(t == 'NEXT BOOK' for t in texts) and sim.run("return MageLibraryFrame.nextButton:IsShown()") is True)

    # the list
    ok &= check('%s: list: filter Missing shows 26, 9 rows' % tag, sim.run("return #MageLibraryFrame.Order()") == 26 and sim.run("local n = 0; for _, r in ipairs(MageLibraryFrame.rows) do if r:IsShown() then n = n + 1 end end; return n") == 9)
    for key, want in (('bags', 1), ('handed', 13), ('all', 40), ('missing', 26)):
        sim.run("MageLibraryFrame.chips.%s:Fire('OnClick', 'LeftButton')" % key)
        ok &= check('%s: filter %s: %d books' % (tag, key, want), sim.run("return #MageLibraryFrame.Order()") == want, sim.run("return #MageLibraryFrame.Order()"))
    sim.run("MageLibraryFrame:Fire('OnMouseWheel', -1)")
    ok &= check('%s: mouse wheel scrolls three rows' % tag, sim.run("return MageLibraryFrame.Offset()") == 3)
    for _ in range(12):
        sim.run("MageLibraryFrame:Fire('OnMouseWheel', -1)")
    ok &= check('%s: and stops at the end (26 - 9 = 17)' % tag, sim.run("return MageLibraryFrame.Offset()") == 17, sim.run("return MageLibraryFrame.Offset()"))
    for _ in range(12):
        sim.run("MageLibraryFrame:Fire('OnMouseWheel', 1)")
    ok &= check('%s: and back to the top' % tag, sim.run("return MageLibraryFrame.Offset()") == 0)
    sim.run("MageLibraryFrame.chips.all:Fire('OnClick', 'LeftButton')")
    # sort: level
    sim.run("MageLibraryDB.cfg.sort = 'level'; MageLibraryFrame:Hide(); MageLibraryFrame:Show()")
    lv = [int(v) for v in sim.run("local t = {}; for _, b in ipairs(MageLibraryFrame.Order()) do t[#t + 1] = b.q end; return t").values()]
    ok &= check('%s: sort by level: never goes down' % tag, lv == sorted(lv) and len(lv) == 40, lv[:12])
    sim.run("MageLibraryDB.cfg.sort = 'near'; MageLibraryFrame:Hide(); MageLibraryFrame:Show()")
    ok &= check('%s: sort by distance works (40 books)' % tag, sim.run("return #MageLibraryFrame.Order()") == 40)
    sim.run("MageLibraryDB.cfg.sort = 'zone'; MageLibraryDB.cfg.filter = 'missing'; MageLibraryFrame:Hide(); MageLibraryFrame:Show()")

    # clicking books
    sim.run("function SLOT(n) for _, s in ipairs(MageLibraryFrame.slots) do if s.book.n == n then return s end end end")
    clear_chat(sim)
    sim.run("WAYPOINT = nil; SLOT('A Web of Lies: Debunking Myths and Legends'):Fire('OnClick', 'LeftButton'); TICK()")
    ok &= check('%s: click on a shelf book points there (A Web of Lies, Arathi 1417) and lights it up' % tag, sim.run("return WAYPOINT and WAYPOINT.uiMapID") == 1417 and sim.run("return SLOT('A Web of Lies: Debunking Myths and Legends').halo:IsShown()") is True, chat(sim))
    sim.run("SHIFT = true; SLOT('A Web of Lies: Debunking Myths and Legends'):Fire('OnClick', 'LeftButton'); SHIFT = false; TICK()")
    ok &= check('%s: shift-click marks it handed in (14), the shelf and the numbers follow' % tag, counts(sim)[0] == 14 and sim.run("return SLOT('A Web of Lies: Debunking Myths and Legends').body:GetAlpha()") == 1)
    sim.run("SHIFT = true; SLOT('A Web of Lies: Debunking Myths and Legends'):Fire('OnClick', 'LeftButton'); SHIFT = false; TICK()")
    ok &= check('%s: and shift-click again takes the mark away' % tag, counts(sim)[0] == 13)
    clear_chat(sim)
    sim.run("SLOT('Goaz Scrolls'):Fire('OnClick', 'RightButton')")
    ok &= check('%s: right-click writes the /way line' % tag, chat_has(sim, '/way '), chat(sim))
    clear_chat(sim)
    sim.run("SLOT('Rumi of Gnomeregan: The Collected Works'):Fire('OnClick', 'RightButton')")        # Rumi: two places
    ok &= check('%s: Rumi has a second place: right-click gives both' % tag, chat_has(sim, 'Rumi of Gnomeregan') and sim.run("return WAYPOINT.uiMapID") == 1432, chat(sim))
    # tooltips
    sim.run("SLOT('A Web of Lies: Debunking Myths and Legends'):Fire('OnEnter')")
    tl = [str(v) for v in sim.run("return TIP.lines").values()]
    ok &= check('%s: shelf tooltip of a missing book: name, place, level, state, hint' % tag, tl[0] == 'A Web of Lies: Debunking Myths and Legends' and any('Arathi Highlands 73.6, 65.2' in l for l in tl) and any('quest level 35' in l for l in tl)
                and any(l.startswith('Not found yet') for l in tl) and any(l.startswith('Click: point me there') for l in tl), tl)
    sim.run("SLOT('Goaz Scrolls'):Fire('OnEnter')")
    tl = [str(v) for v in sim.run("return TIP.lines").values()]
    ok &= check('%s: shelf tooltip of a handed-in book says so' % tag, tl[0] == 'Goaz Scrolls' and 'Handed in' in tl, tl)
    sim.run("SLOT('A Web of Lies: Debunking Myths and Legends'):Fire('OnLeave')")
    ok &= check('%s: tooltip hides again' % tag, sim.run("return TIP.shown") is False)
    sim.run("MageLibraryFrame.cards[1]:Fire('OnEnter')")
    tl = [str(v) for v in sim.run("return TIP.lines").values()]
    ok &= check('%s: reward card tooltip: ready, both rewards' % tag, 'Ready' in ' '.join(tl) and 'Scholarly Pendant' in ' '.join(tl) and "Erudite's Amulet" in ' '.join(tl), tl)
    # buttons
    sim.run("WAYPOINT = nil; MageLibraryFrame.nextButton:Fire('OnClick', 'LeftButton')")
    ok &= check('%s: "Point me there" sets the pin' % tag, sim.run("return WAYPOINT ~= nil") is True)
    sim.run("WAYPOINT = nil; MageLibraryFrame.librarianButton:Fire('OnClick', 'LeftButton')")
    ok &= check('%s: "Librarian" points to Stormwind' % tag, sim.run("return WAYPOINT and WAYPOINT.uiMapID") == 1453)
    # opacity
    sim.run("MageLibraryDB.cfg.alpha = 0.5; MageLibraryFrame.ApplyAlpha()")
    ok &= check('%s: opacity 50%% applies without errors' % tag, True)
    sim.run("MageLibraryDB.cfg.alpha = 1; MageLibraryFrame.ApplyAlpha()")

    # Escape: own key handling only
    sim.run("MageLibraryFrame:Fire('OnKeyDown', 'A')")
    ok &= check('%s: another key stays in the game' % tag, sim.run("return MageLibraryFrame:IsShown() and MageLibraryFrame:GetPropagateKeyboardInput()") is True)
    sim.run("MageLibraryFrame:Fire('OnKeyDown', 'ESCAPE')")
    ok &= check('%s: Escape closes the window and goes no further' % tag, sim.run("return MageLibraryFrame:IsShown()") is False and sim.run("return MageLibraryFrame:GetPropagateKeyboardInput()") is False)
    ok &= check('%s: the game\'s own lists are untouched' % tag, sim.run("local n = 0; for _ in pairs(UISpecialFrames) do n = n + 1 end; return n") == 0 and sim.run("return next(StaticPopupDialogs)") is None)
    sim.run("MageLibrary.Toggle()")
    ok &= check('%s: the toggle opens it again' % tag, sim.run("return MageLibraryFrame:IsShown()") is True)
    sim.run("_G.MageLibrary_Toggle()")
    ok &= check('%s: the key binding function closes it' % tag, sim.run("return MageLibraryFrame:IsShown()") is False)

# picked up earlier (bank): the shelf, the line and the list
sim = fresh(handed=[], bags=[(0, 55555, 'Goaz Scrolls'), (0, 55556, 'Fury of the Land')], open_window=True)
sim.run("BAGS[0] = { n = 8 }; table.insert(BAGS[0], { 55556, 'Fury of the Land' }); FIRE('BAG_UPDATE_DELAYED'); TICK()")
texts = [str(t) for t in sim.run("local t = {}; for _, r in ipairs(REG) do if r._type == 'FontString' and r:IsVisible() and r._text and r._text ~= '' then t[#t + 1] = r._text end end; return t").values()]
ok &= check('earlier: the line says 1 in the bags, 1 picked up earlier', any('1 in your bags, 1 picked up earlier' in t for t in texts), [t for t in texts if 'bags' in t])
sim.run("function SLOT(n) for _, s in ipairs(MageLibraryFrame.slots) do if s.book.n == n then return s end end end")
ok &= check('earlier: its spine is paler but still has the ribbon; the one in the bags is solid',
            sim.run("return SLOT('Goaz Scrolls').body:GetAlpha()") == 0.6 and sim.run("return SLOT('Goaz Scrolls').rib:IsShown()") is True and sim.run("return SLOT('Fury of the Land').body:GetAlpha()") == 1)
sim.run("SLOT('Goaz Scrolls'):Fire('OnEnter')")
tl = [str(v) for v in sim.run("return TIP.lines").values()]
ok &= check('earlier: the tooltip says so', any(l.startswith('Picked up before') for l in tl), tl)
sim.run("MageLibraryFrame.chips.bags:Fire('OnClick', 'LeftButton')")
ok &= check('earlier: both show under "In bags"', sim.run("return #MageLibraryFrame.Order()") == 2)

# a window with everything done
sim = fresh(handed=[], extra="DONE[84394] = true; DONE[78150] = true; DONE[79536] = true; DONE[82208] = true", open_window=True)
for k in sim.run("local t = {}; for i, b in ipairs(MageLibrary.Books) do t[i] = b.key end; return t").values():
    sim.run("SlashCmdList.MAGELIBRARY('mark %s')" % str(k).replace('_', ' '))
sim.run("MageLibraryFrame:Hide(); MageLibraryFrame:Show()")
texts = [str(t) for t in sim.run("local t = {}; for _, r in ipairs(REG) do if r._type == 'FontString' and r:IsVisible() and r._text and r._text ~= '' then t[#t + 1] = r._text end end; return t").values()]
ok &= check('complete: "40 / 40", "You have them all", no pointer button', any(t.startswith('40 ') for t in texts) and 'You have them all' in texts and sim.run("return MageLibraryFrame.nextButton:IsShown()") is False, texts[:8])
ok &= check('complete: all four rewards say TAKEN', len([t for t in texts if t == 'TAKEN']) == 4, [t for t in texts if t in ('TAKEN', 'READY')])
save(sim.render(window(sim), items=sim.dump()[0]), '/tmp/ml_complete.png')

# an empty bookcase
sim = fresh(handed=[], open_window=True)
texts = [str(t) for t in sim.run("local t = {}; for _, r in ipairs(REG) do if r._type == 'FontString' and r:IsVisible() and r._text and r._text ~= '' then t[#t + 1] = r._text end end; return t").values()]
ok &= check('empty: "0 / 40" and the next book is offered', any(t.startswith('0 ') for t in texts) and sim.run("return MageLibraryFrame.nextButton:IsShown()") is True)
save(sim.render(window(sim), items=sim.dump()[0]), '/tmp/ml_empty.png')

# ---------------------------------------------------------------- 10. fallbacks, the suite page
sim = fresh(extra="MageSuite.FirstClass.BuildML = function() error('no art') end")
clear_chat(sim)
sim.run("MageLibrary.Toggle()")
ok &= check('fallback: First Class art that cannot be built falls back to the Miami look and says so', sim.run("return MageLibraryFrame:IsShown() and MageLibraryFrame.fcui == nil") is True and chat_has(sim, 'First Class look could not be built'), chat(sim))
sim = fresh(extra="MageSuite.FirstClass.BuildML = function() return nil, 'picture missing' end")
sim.run("MageLibrary.Toggle()")
ok &= check('fallback: a build that returns nothing falls back too', sim.run("return MageLibraryFrame:IsShown() and MageLibraryFrame.fcui == nil") is True)

# without the suite at all
sim = Sim(bundle=BUNDLE)
sim.run("LIB_N0 = #ALL")
sim.run(STUBS)
sim.run("MageLibraryDB = {}")
load_lib(sim)
sim.run("TICK()")
sim.run("MageLibrary.Toggle()")
ok &= check('standalone: works without the Addon Suite (plain window)', sim.run("return MageLibraryFrame:IsShown()") is True and sim.run("return MageSuite") is None)
save(sim.render(window(sim), items=sim.dump()[0]), '/tmp/ml_standalone.png')

sim = fresh(handed=HANDED)
reg = sim.run("local r = MageSuite.registry.MageLibrary; return { r ~= nil, r and r.title, r and #r.options, r and #r.commands, r and r.icon }")
ok &= check('suite: registered as "Mage Library" with options and commands', reg[1] is True and reg[2] == 'Mage Library' and reg[3] >= 6 and reg[4] >= 6, dict(reg))
sim.run("MageSuite.registry.MageLibrary.open()")
ok &= check('suite: its page opens the bookcase', sim.run("return MageLibraryFrame:IsShown()") is True)
r = sim.run('''
local o = MageSuite.registry.MageLibrary.options
local out = {}
for _, x in ipairs(o) do
  if x.get then local v = x.get(); out[#out + 1] = tostring(v) end
end
local ptr, tog, step
for _, x in ipairs(o) do
  if x.label == "Pointer type" then ptr = x end
  if x.type == "toggle" then tog = x end
  if x.type == "stepper" then step = x end
end
ptr.set("map"); tog.set(false); step.set(60)
return { cfg = MageLibraryDB.cfg.pointer .. "/" .. tostring(MageLibraryDB.cfg.announce) .. "/" .. MageLibraryDB.cfg.alpha, shown = table.concat(out, ",") }
''')
ok &= check('suite: the options read and write the settings', r['cfg'] == 'map/false/0.6', dict(r))
sim.run("local o = MageSuite.registry.MageLibrary.options; for _, x in ipairs(o) do if x.type == 'button' then x.func() end end")
ok &= check('suite: the "look again" button runs', True)

# ---------------------------------------------------------------- 11. files
src = {}
for p in glob.glob(ROOT + '/MageLibrary/*') + glob.glob(ROOT + '/tools/ml_*.py'):
    if os.path.isfile(p):
        src[p] = open(p, 'rb').read()
bad = []
for p, data in src.items():
    t = data.decode('utf-8', 'ignore')
    if p.endswith('.tga'):
        continue
    for pat in (r'##\s*Author:', r'proton\.me', r'C:\\Users', r'@users\.noreply', r'api[_-]?key', r'password\s*=', r'token\s*=\s*[\'"]'):
        if re.search(pat, t, re.I):
            bad.append((os.path.basename(p), pat))
ok &= check('files: no private data in the addon files or the library tools', not bad, bad)
import xml.etree.ElementTree as ET
x = ET.parse(ROOT + '/MageLibrary/Bindings.xml').getroot()
b = x.find('Binding')
ok &= check('files: Bindings.xml is valid, calls the toggle, and the names exist',
            b is not None and b.get('name') == 'MAGELIBRARY_TOGGLE' and 'MageLibrary_Toggle()' in (b.text or '') and
            sim.run("return BINDING_HEADER_MAGELIBRARY ~= nil and BINDING_NAME_MAGELIBRARY_TOGGLE ~= nil") is True)
toc = open(ROOT + '/MageLibrary/MageLibrary.toc', encoding='utf-8').read()
ok &= check('files: toc: interface 16001, saved variable, the two Lua files in order, Bindings.xml not listed',
            '## Interface: 16001' in toc and '## SavedVariables: MageLibraryDB' in toc and toc.index('MageLibraryData.lua') < toc.index('MageLibrary.lua') and 'Bindings.xml' not in toc)
for tga in ('ml_case.tga', 'ml_books.tga', 'ml_halo.tga'):
    d = open(ROOT + '/MageLibrary/Media/' + tga, 'rb').read(18)
    w, h = d[12] | d[13] << 8, d[14] | d[15] << 8
    ok &= check('files: %s is 32-bit TGA with power-of-two size (%dx%d)' % (tga, w, h), d[2] == 2 and d[16] == 32 and (w & (w - 1)) == 0 and (h & (h - 1)) == 0)

print('\n%d passed, %d failed' % (passed, failed))
sys.exit(0 if failed == 0 else 1)
