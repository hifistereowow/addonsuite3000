-- Mage Library: the data. 40 library books of WoW Forever, the reward milestones and the two librarians.
-- Sources: the Wowhead Forever guide "Library Book Locations and Rewards" (books, zones, coordinates, rewards), the Warcraft Wiki
-- (quest levels of the hand-in quests, a few item IDs), Warcraft Tavern (what is around each book).
--
-- Fields of a book
--   n      name (the item and the hand-in quest carry the same name)
--   c      what the book is lying in, as the guide names it (nil where the guide does not)
--   m      uiMapID of the map the pointer goes to        x, y   position in percent of that map (the /way numbers)
--   q      level of the hand-in quest (20, 35, 45 or 60)
--   w      where exactly                                 note   what to watch out for
--   item   item ID where it is known (the others are learned from your bags: the book is then recognised by ID from then on)
--   area   "A" or "H": the spot lies in Alliance or Horde territory (the pointer warns the other faction)
--   inside true when the book is in or under a dungeon (the pointer goes to the outdoor map, the note says where it really is)
--   alt    a second spot { m, x, y, w }               aka    other spellings of the title that the quest or item may use
-- uiMapIDs are the Classic ones (Kalimdor 1414, Eastern Kingdoms 1415).

MageLibrary_Data = {}
local D = MageLibrary_Data

D.books = {
  { n = "Defensive Magics 101", c = "Manual", m = 1416, x = 48.4, y = 57.6, q = 35,
    w = "Gallows' Corner, the ogre tower.", note = "Level 35-36 ogres." },
  { n = "A Web of Lies: Debunking Myths and Legends", c = "Scrolls", m = 1417, x = 73.6, y = 65.2, q = 35,
    w = "A hut in Witherbark Village.", note = "Hostile level 32-34 trolls." },
  { n = "Everyday Etiquette", c = "Book", m = 1447, x = 20.7, y = 62.0, q = 45, item = 220348,
    w = "On a crate beside a hut in Haldarr Encampment.", note = "Level 45-46 satyrs." },
  { n = "Mummies: A Guide to the Unsavory Undead", c = "Scrolls", m = 1418, x = 56.7, y = 39.9, q = 35,
    w = "The crypt on the central mesa.", note = "No enemies near the book." },
  { n = "Arcanic Systems Manual", c = "Manual", m = 1413, x = 56.3, y = 8.8, q = 20, area = "H",
    w = "Control room of the Sludge Fen oil rig." },
  { n = "Baxtan: On Destructive Magics", c = "Goblin Tome", m = 1413, x = 62.7, y = 36.3, q = 20,
    w = "The engineering shop in Ratchet.", note = "Ratchet is a neutral goblin town." },
  { n = "Secrets of the Dreamers", c = "Scrolls", m = 1413, x = 46.0, y = 36.4, q = 20, inside = true,
    w = "Cavern of Mists, the cave that leads into Wailing Caverns.", note = "Wowhead puts it inside the dungeon (52.8, 54.7)." },
  { n = "Conjurer's Codex", c = "Book", m = 1419, x = 55.4, y = 32.2, q = 45,
    w = "Rubble beside the road, in a burned-out building.", note = "No danger noted." },
  { n = "Stonewrought Design", c = "Book", m = 1428, x = 29.0, y = 28.9, q = 45, inside = true,
    w = "On the altar in Franclorn Forgewright's tomb, inside Blackrock Mountain.", note = "Level 50-58 area." },
  { n = "Magma or Lava?", m = 1428, x = 29.6, y = 28.2, q = 60, inside = true,
    w = "The Grinding Quarry entrance in Blackrock Mountain.", note = "Go down the chains. Do not enter Blackrock Depths." },
  { n = "Nar'thalas Almanac, Vol. 74", c = "Scrolls", m = 1439, x = 59.6, y = 22.2, q = 20, aka = { "Nar'thalas Almanac" },
    w = "Ruins of Mathystra, on a landing of the stairs.", note = "Naga at level 19-21." },
  { n = "Demons and You", c = "Mysterious Book", m = 1443, x = 55.1, y = 26.2, q = 35,
    w = "On a bench in Thunder Axe Fortress.", note = "Level 30-32 enemies." },
  { n = "Crimes Against Anatomy", c = "Spellbook", m = 1431, x = 16.6, y = 28.5, q = 20,
    w = "The crypt laboratory near Raven Hill Cemetery.", note = "Dense level 27-28 undead." },
  { n = "RwlRwlRwlRwl!", c = "Waterlogged Book", m = 1445, x = 57.2, y = 20.8, q = 35,
    w = "The murloc camp on Witch Hill.", note = "Level 35-36 murlocs." },
  { n = "A Study of the Light", m = 1423, x = 71.8, y = 48.2, q = 60,
    w = "Inside Light's Hope Chapel." },
  { n = "Scourge: Undead Menace or Misunderstood?", m = 1423, x = 31.3, y = 21.0, q = 60, item = 228140,
    w = "Beside the bridge to Stratholme.", note = "Level 54-55 enemies. Do not enter the dungeon. Guides disagree on the spot (31.3, 21.0 or 26.6, 14.9)." },
  { n = "The Knight and the Lady", m = 1423, x = 47.3, y = 42.3, q = 60,
    w = "A burned house by Blackwood Lake.", note = "Level 54-55 bats and plaguehounds." },
  { n = "Archmage Theocritus' Research Journal", c = "Library Book", m = 1429, x = 65.4, y = 70.1, q = 20, area = "A",
    aka = { "Archmage Theocritus's Research Journal" }, w = "Top floor of the Tower of Azora." },
  { n = "Northern Kalimdor - A Comprehensive Guide", m = 1448, x = 65.2, y = 3.3, q = 60, item = 228134,
    w = "Timbermaw Hold, on the tunnel bridge.", note = "Level 52-55 furbolgs unless you are Friendly with the Timbermaw." },
  { n = "The Liminal and the Arcane", c = "Book", m = 1444, x = 50.6, y = 15.7, q = 45, item = 220347,
    w = "By Jademir Lake." },
  { n = "Venomous Journeys", c = "Book", m = 1425, x = 36.0, y = 72.8, q = 45,
    w = "The Shadra'Alor ziggurat.", note = "Level 44-45 trolls and spiders." },
  { n = "Archmage Antonidas: The Unabridged Autobiography", c = "Library Book", m = 1455, x = 75.7, y = 10.5, q = 20, area = "A",
    w = "The Hall of Explorers.", note = "Alliance city: Horde will face the guards." },
  { n = "Runes of the Sorcerer-Kings", c = "Scrolls", m = 1432, x = 77.4, y = 14.0, q = 20, aka = { "Runes of the Sorceror-Kings" },
    w = "Mo'grosh Stronghold.", note = "Elite ogres at level 19-20: bring a group at low level." },
  { n = "The Lessons of Ta'zo", m = 1454, x = 38.7, y = 78.4, q = 20, item = 207972, area = "H",
    w = "A mural in the Valley of Spirits.", note = "Horde city." },
  { n = "A Mind of Metal", c = "Book", m = 1427, x = 37.8, y = 49.3, q = 45,
    w = "The Cauldron camp.", note = "Level 45-46 dark iron dwarves." },
  { n = "Ataeric: On Arcane Curiosities", m = 1421, x = 43.4, y = 41.2, q = 20, item = 210177, area = "H",
    w = "Inside the Sepulcher, beside Sebastian Meloche.", note = "Deep inside Horde territory." },
  { n = "The Dalaran Digest, Vol. 23", c = "Dalaran Digest", m = 1421, x = 63.5, y = 63.1, q = 20, aka = { "The Dalaran Digest" },
    w = "The Ambermill town hall.", note = "Level 17-18 enemies, close together." },
  { n = "Fury of the Land", c = "Scrolls", m = 1442, x = 74.4, y = 85.7, q = 20,
    w = "Camp Aparaje (Grimtotem Post).", note = "Level 16-18 enemies." },
  { n = "Basilisks: Should Petrification be Feared?", c = "Research Notes", m = 1434, x = 41.4, y = 50.9, q = 35,
    w = "Crystalvein Mine.", note = "Level 40-41 basilisks." },
  { n = "A Luddite's Guide to Caring for Your Demonic Pet", m = 1435, x = 61.4, y = 22.4, q = 35, item = 215824,
    aka = { "A Ludite's Guide to Caring for Your Demonic Pet" }, w = "A rusted cage at Fallow Sanctuary." },
  { n = "Sanguine Sorcery", c = "Book", m = 1435, x = 70.0, y = 51.0, q = 45, inside = true,
    w = "At the top of the Temple of Atal'Hakkar.", note = "Swim across the Pool of Tears and skip the dungeon." },
  { n = "Legends of the Tidesages", c = "Book", m = 1446, x = 72.7, y = 47.8, q = 45,
    w = "A bookshelf at Lost Rigger Cove.", note = "Level 44-45 pirates." },
  { n = "Geomancy: The Stone-Cold Truth", c = "Scrolls", m = 1441, x = 34.4, y = 40.1, q = 35,
    w = "Darkcloud Pinnacle." },
  { n = "The Apothecary's Metaphysical Primer", c = "Apothecary Society Primer", m = 1420, x = 59.4, y = 52.3, q = 20, area = "H",
    w = "The alchemy shop in Brill.", note = "Horde town." },
  { n = "Necromancy 101", m = 1422, x = 69.4, y = 72.8, q = 60, item = 228141,
    w = "A table on Caer Darrow.", note = "Level 50-52 enemies." },
  { n = "Undead Potatoes", m = 1422, x = 38.3, y = 54.6, q = 60, item = 228132,
    w = "Upstairs in the Felstone Field farmhouse.", note = "Level 50-52 undead." },
  { n = "Bewitchments and Glamours", c = "Spellbook", m = 1436, x = 45.4, y = 70.5, q = 20,
    w = "Moonbrook.", note = "Defias at level 14-15. PvP zone." },
  { n = "Rumi of Gnomeregan: The Collected Works", c = "Gnomish Tome", m = 1436, x = 52.7, y = 53.8, q = 20,
    w = "The Sentinel Hill inn.", note = "The same book lies in two places and counts once.",
    alt = { m = 1432, x = 35.6, y = 48.9, w = "Stoutlager Inn, Thelsamar (Loch Modan)" } },
  { n = "Goaz Scrolls", c = "Scrolls", m = 1437, x = 33.6, y = 47.9, q = 20,
    w = "The lower level of Whelgar's Excavation Site." },
  { n = "Ka-Boom!", m = 1452, x = 60.7, y = 37.7, q = 60, item = 228136,
    w = "Everlook, on the shelf behind the alchemy vendor." },
}

-- the maps the books are on: English name (the game's own name is used where it can be read) and the continent
D.zones = {
  [1413] = { "The Barrens", "Kalimdor" }, [1416] = { "Alterac Mountains", "Eastern Kingdoms" }, [1417] = { "Arathi Highlands", "Eastern Kingdoms" },
  [1418] = { "Badlands", "Eastern Kingdoms" }, [1419] = { "Blasted Lands", "Eastern Kingdoms" }, [1420] = { "Tirisfal Glades", "Eastern Kingdoms" },
  [1421] = { "Silverpine Forest", "Eastern Kingdoms" }, [1422] = { "Western Plaguelands", "Eastern Kingdoms" },
  [1423] = { "Eastern Plaguelands", "Eastern Kingdoms" }, [1425] = { "The Hinterlands", "Eastern Kingdoms" },
  [1427] = { "Searing Gorge", "Eastern Kingdoms" }, [1428] = { "Burning Steppes", "Eastern Kingdoms" },
  [1429] = { "Elwynn Forest", "Eastern Kingdoms" }, [1431] = { "Duskwood", "Eastern Kingdoms" }, [1432] = { "Loch Modan", "Eastern Kingdoms" },
  [1434] = { "Stranglethorn Vale", "Eastern Kingdoms" }, [1435] = { "Swamp of Sorrows", "Eastern Kingdoms" },
  [1436] = { "Westfall", "Eastern Kingdoms" }, [1437] = { "Wetlands", "Eastern Kingdoms" },
  [1439] = { "Darkshore", "Kalimdor" }, [1441] = { "Thousand Needles", "Kalimdor" }, [1442] = { "Stonetalon Mountains", "Kalimdor" },
  [1443] = { "Desolace", "Kalimdor" }, [1444] = { "Feralas", "Kalimdor" }, [1445] = { "Dustwallow Marsh", "Kalimdor" },
  [1446] = { "Tanaris", "Kalimdor" }, [1447] = { "Azshara", "Kalimdor" }, [1448] = { "Felwood", "Kalimdor" }, [1452] = { "Winterspring", "Kalimdor" },
  [1453] = { "Stormwind City", "Eastern Kingdoms" }, [1454] = { "Orgrimmar", "Kalimdor" }, [1455] = { "Ironforge", "Eastern Kingdoms" },
  [1458] = { "Undercity", "Eastern Kingdoms" },
}

-- Hand a book in and the librarian lets you pick a reward at 10, 20, 25 and 35 books (the totals carry over from quest to quest).
-- quest = the reward quest (it shows as done when you have taken the reward), lvl = level needed to take it.
-- (Some guides count the last step as 36 books or 30: if yours differs, it is only this table.)
D.milestones = {
  { n = 10, quest = 78150, name = "Friend of the Library", lvl = 1,
    rewards = { { "Scholarly Pendant", 277203 }, { "Erudite's Amulet", 277204 } } },
  { n = 20, quest = 79536, name = "Greater Friend of the Library", lvl = 20,
    rewards = { { "Field Researcher's Loop", 281634 }, { "Philanthropist's Ring", 281635 } } },
  { n = 25, quest = 82208, name = "Greater Friend of the Library", lvl = 35,
    rewards = { { "Truthseeker's Bow", 277254 }, { "Crest of Elucidation", 277258 }, { "Researcher's Night Light", 277260 } } },
  { n = 35, quest = 84394, name = "Greater Friend of the Library", lvl = 50,
    rewards = { { "Antique Bulwark", 281637 }, { "Artifact Seeker's Pendant", 277202 },{ "Museum Keeper's Chain", 281636 } } },
}

-- Alliance books go to Garion Wendell, Horde books to Owen Thadd (all classes can hand them in; mages also learn Study from the first one).
D.librarians = {
  Alliance = { name = "Garion Wendell", m = 1453, x = 49.0, y = 86.4, w = "the Mage Tower in Stormwind", trainer = "Jennea Cannon" },
  Horde = { name = "Owen Thadd", m = 1458, x = 74.0, y = 32.4, w = "the Magic Quarter in Undercity", trainer = "Oran Snakewrithe" },
}
D.continents = { "Eastern Kingdoms", "Kalimdor" }
