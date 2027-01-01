-- Mage Portals: the facts the addon works from (cities, spells, words people use in chat).
--
-- WoW Forever has six mage portals: three for the Alliance (Stormwind, Ironforge, Darnassus) and three for the Horde (Orgrimmar,
-- Undercity, Thunder Bluff). Dalaran only has a Teleport for the mage himself, so it is not a destination here.
-- A portal lasts one minute and only the members of the mage's group can use it, which is why this addon can invite a customer
-- when it whispers the price.

-- The game lists the key bindings of every addon on every class, so their texts are set before the class is checked.
BINDING_HEADER_MAGEPORTALS = "Mage Portals"
BINDING_NAME_MAGEPORTALS_TOGGLE = "Open / close the portal request list"
BINDING_NAME_MAGEPORTALS_QUEUE = "Show / hide the small request queue"
BINDING_NAME_MAGEPORTALS_NEXT = "Whisper the price to the next request"

local _, class = UnitClass("player")
if class ~= "MAGE" then return end                 -- mages only: on every other class nothing is loaded and nothing is listed in Addon Suite 3000

MagePortals_Data = {}
local D = MagePortals_Data

D.rune      = 17032             -- Rune of Portals: one is used up by every portal
D.runeCost  = 2000              -- what a rune costs at a reagent vendor, in copper (20 silver)
D.freeSpell = 1225503           -- the Reagent Economy talent: with it a portal needs no rune (checked only if the game knows the spell)
D.maxPrice  = 10000 * 1000      -- the highest price (copper) the addon accepts anywhere: 1000 gold

-- Every destination. spells: the spell ids of the portal; spell: its English name (used when an id does not match);
-- city: the name of the capital as GetRealZoneText gives it (English client);
-- names: words that always mean this city; short: short forms and words that also mean something else - the parser only
-- trusts these next to "to" / "from" / a port word, or written in capitals.
D.dest = {
  { key = "SW", name = "Stormwind", city = "Stormwind City", faction = "Alliance", level = 40, spells = { 10059 }, spell = "Portal: Stormwind",
    icon = "Interface\\Icons\\Spell_Arcane_PortalStormWind",
    names = { "stormwind", "stormwind city", "storm wind", "stormwnd", "stormwhind", "stormwin", "stormwid", "sturmwind" },
    short = { "sw", "swc" } },
  { key = "IF", name = "Ironforge", city = "Ironforge", faction = "Alliance", level = 40, spells = { 11416 }, spell = "Portal: Ironforge",
    icon = "Interface\\Icons\\Spell_Arcane_PortalIronForge",
    names = { "ironforge", "iron forge", "ironfroge", "ironfoge", "ironforg", "eisenschmiede" },
    short = { "if", "ifg" } },
  { key = "DA", name = "Darnassus", city = "Darnassus", faction = "Alliance", level = 50, spells = { 11419 }, spell = "Portal: Darnassus",
    icon = "Interface\\Icons\\Spell_Arcane_PortalDarnassus",
    names = { "darnassus", "darnasus", "darnassuss", "darnasuss", "darnassis" },
    short = { "darn", "darna", "darnas" } },
  { key = "OG", name = "Orgrimmar", city = "Orgrimmar", faction = "Horde", level = 40, spells = { 11417 }, spell = "Portal: Orgrimmar",
    icon = "Interface\\Icons\\Spell_Arcane_PortalOrgrimmar",
    names = { "orgrimmar", "orgrimar", "ogrimmar", "orgimmar", "ogrimar", "orgrimmer" },
    short = { "org", "ogri", "orgri" } },
  { key = "UC", name = "Undercity", city = "Undercity", faction = "Horde", level = 40, spells = { 11418 }, spell = "Portal: Undercity",
    icon = "Interface\\Icons\\Spell_Arcane_PortalUnderCity",
    names = { "undercity", "under city", "undercit", "unterstadt" },
    short = { "uc", "ucity" } },
  { key = "TB", name = "Thunder Bluff", city = "Thunder Bluff", faction = "Horde", level = 50, spells = { 11420 }, spell = "Portal: Thunder Bluff",
    icon = "Interface\\Icons\\Spell_Arcane_PortalThunderBluff",
    names = { "thunder bluff", "thunderbluff", "thunder bluffs", "thunderbluf", "donnerfels" },
    short = { "tb", "thunder", "tbluff" } },
}

D.byKey = {}
for _, d in ipairs(D.dest) do D.byKey[d.key] = d end

-- words (all lower case, whole words)
local function Set(list) local s = {}; for _, w in ipairs(list) do s[w] = true end return s end

-- the word "port" and its relatives
D.portWords = Set({ "port", "ports", "portal", "portals", "porting", "portel", "portals", "teleport", "teleports", "teleporting", "teleportation",
                    "tele", "teles", "tp", "tps", "ported", "porte", "portale", "porten", "teleportieren" })
D.mageWords = Set({ "mage", "mages", "magier", "magi" })

-- words that mean "I want a portal" (strong) and "I offer portals" (strong)
D.buyerStrong = Set({ "wtb", "lf", "need", "needs", "needed", "buying", "wanna", "anyone", "anybody", "any1", "someone", "somebody", "somebodys",
                      "suche", "brauche", "jemand", "gesucht", "wer", "looking" })
D.buyerWeak   = Set({ "pls", "plz", "plx", "pliz", "please", "pleas", "bitte", "want", "wants", "can", "could", "would", "whos", "who" })
D.sellerStrong = Set({ "wts", "selling", "sell", "sells", "offering", "providing", "biete", "verkaufe" })
D.sellerSoft   = Set({ "available", "service", "services", "offer", "offers", "open" })           -- count a little
D.sellerWeak  = Set({ "pst", "tips", "each", "per", "dm" })

-- phrases (whole words in a row) that decide the matter
D.buyerPhrases  = { "looking for", "in need", "will pay", "ill pay", "i pay", "i can pay", "can pay", "paying", "will tip", "ill tip", "i tip", "can tip",
                    "can anyone", "can someone", "who can", "does anyone", "is anyone", "is there a", "anyone selling", "anybody selling", "someone selling",
                    "who is selling", "whos selling", "who sells", "anyone offering", "anyone providing", "any mage", "kann jemand", "wer kann" }
D.sellerPhrases = { "mage here", "portals here", "ports here", "portal service", "port service", "porting service", "mage service", "mage services",
                    "taking orders", "open for business", "tips welcome", "tips appreciated", "for tips", "for gold", "pm me for", "pst for", "whisper me for",
                    "free portals", "free ports", "portals for", "ports for", "portals to", "ports to",
                    "anyone need", "anybody need", "anyone needing", "anyone want", "anybody want", "who needs", "who wants" }

-- places people ask a mage to port them to that no mage can (Dalaran is a Teleport for the mage himself only): such a line is no request
D.foreign = Set({ "dalaran", "shattrath", "booty", "gadgetzan", "everlook", "ratchet", "stranglethorn", "stv", "silithus", "moonglade", "outland", "northrend", "dal" })

-- what comes in front of a short destination name ("to if") and what may follow it
D.cueBefore = Set({ "to", "from", "into", "in", "at", "for", "via", "port", "ports", "portal", "portals", "tp", "tele", "teleport", "porting", "wtb", "lf", "nach", "von" })
D.cueAfter  = Set({ "port", "ports", "portal", "portals", "tp", "tele", "teleport", "porting", "mage" })
-- "if" and "darn" are also ordinary words: not a city when one of these follows
D.notAfterIf = Set({ "you", "u", "ya", "someone", "anyone", "anybody", "somebody", "there", "i", "we", "they", "he", "she", "it", "its", "the", "a", "an", "ur", "your",
                     "this", "that", "so", "not", "no", "yes", "can", "could", "possible", "possibly", "available", "thats", "any", "its", "u're", "youre", "my", "our",
                     "someones", "one", "everyone", "ok", "okay", "free" })

-- in the town-wide channels these are the names of the channels (lower case, English and German)
D.channelKinds = {
  { id = "general",  match = { "general", "allgemein" } },
  { id = "trade",    match = { "trade", "handel" } },
  { id = "services", match = { "services", "dienste", "dienstleistungen" } },
  { id = "lfg",      match = { "lookingforgroup", "looking for group", "suche nach gruppe", "gruppensuche" } },
}
