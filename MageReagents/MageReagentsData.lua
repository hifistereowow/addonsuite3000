-- Mage Reagents: the reagents that the vendors of WoW Forever sell, by class.
--
--   id     the item ID (the same as in Classic: Wowhead Classic and WoWDB list these numbers)
--   n      the English name, shown only until the game has told the addon the name in your language
--   use    what the reagent is for
--   stack  how many fit on one stack (the addon asks the game first and only falls back to this number)
--   keep   how many are suggested the first time (a full stack unless noted)
--
-- Only reagents that a vendor really sells are listed. Reagents that only drop (Light Feather, Shiny Fish Scales, Fish Oil) cannot be
-- bought and are left out. Any other item a vendor sells can be added to the list by dropping it on the box in the window.
-- Hunters have no reagents, so their list holds the arrows and bullets that vendors sell. Warriors have an empty list (they can still add
-- items, for example throwing weapons).

MageReagents_Data = {
  classes = {
    MAGE = {
      { id = 17020, n = "Arcane Powder",          use = "Arcane Brilliance",                         stack = 20 },
      { id = 17031, n = "Rune of Teleportation",  use = "Teleport",                                  stack = 10 },
      { id = 17032, n = "Rune of Portals",        use = "Portal",                                    stack = 10 },
    },
    PALADIN = {
      { id = 17033, n = "Symbol of Divinity",     use = "Divine Intervention",                       stack = 5 },
      { id = 21177, n = "Symbol of Kings",        use = "Greater Blessings",                         stack = 100 },
    },
    PRIEST = {
      { id = 17028, n = "Holy Candle",            use = "Prayer of Fortitude (first rank)",          stack = 20 },
      { id = 17029, n = "Sacred Candle",          use = "Prayer of Fortitude, Prayer of Shadow Protection", stack = 20 },
    },
    DRUID = {
      { id = 17021, n = "Wild Berries",           use = "Gift of the Wild, rank 1",                  stack = 20 },
      { id = 17026, n = "Wild Thornroot",         use = "Gift of the Wild, rank 2",                  stack = 20 },
      { id = 17034, n = "Maple Seed",             use = "Rebirth, rank 1",                           stack = 20 },
      { id = 17035, n = "Stranglethorn Seed",     use = "Rebirth, rank 2",                           stack = 20 },
      { id = 17036, n = "Ashwood Seed",           use = "Rebirth, rank 3",                           stack = 20 },
      { id = 17037, n = "Hornbeam Seed",          use = "Rebirth, rank 4",                           stack = 20 },
      { id = 17038, n = "Ironwood Seed",          use = "Rebirth, rank 5",                           stack = 20 },
    },
    SHAMAN = {
      { id = 17030, n = "Ankh",                   use = "Reincarnation",                             stack = 5 },
    },
    WARLOCK = {
      { id = 5565,  n = "Infernal Stone",         use = "Inferno",                                   stack = 5 },
      { id = 16583, n = "Demonic Figurine",       use = "Ritual of Doom",                            stack = 5 },
    },
    ROGUE = {
      { id = 5140,  n = "Flash Powder",           use = "Vanish",                                    stack = 20 },
      { id = 5060,  n = "Thieves' Tools",         use = "Pick Lock (one is enough)",                 stack = 1, keep = 1 },
      { id = 5173,  n = "Deathweed",              use = "Poisons",                                   stack = 20 },
      { id = 2928,  n = "Dust of Decay",          use = "Poisons",                                   stack = 20 },
      { id = 8924,  n = "Dust of Deterioration",  use = "Poisons",                                   stack = 20 },
      { id = 2930,  n = "Essence of Pain",        use = "Poisons",                                   stack = 20 },
      { id = 8923,  n = "Essence of Agony",       use = "Poisons",                                   stack = 20 },
      { id = 3777,  n = "Lethargy Root",          use = "Poisons",                                   stack = 20 },
      { id = 3371,  n = "Empty Vial",             use = "Poisons (the vials)",                       stack = 20 },
      { id = 3372,  n = "Leaded Vial",            use = "Poisons (the vials)",                       stack = 20 },
      { id = 8925,  n = "Crystal Vial",           use = "Poisons (the vials)",                       stack = 20 },
    },
    HUNTER = {          -- ammunition: a vendor sells it in packs of 200 (the addon buys whole packs)
      { id = 2512,  n = "Rough Arrow",            use = "Bows and crossbows, level 1",               stack = 200 },
      { id = 2515,  n = "Sharp Arrow",            use = "Bows and crossbows, level 10",              stack = 200 },
      { id = 3030,  n = "Razor Arrow",            use = "Bows and crossbows, level 25",              stack = 200 },
      { id = 11285, n = "Jagged Arrow",           use = "Bows and crossbows, level 40",              stack = 200 },
      { id = 2516,  n = "Light Shot",             use = "Guns, level 1",                             stack = 200 },
      { id = 2519,  n = "Heavy Shot",             use = "Guns, level 10",                            stack = 200 },
      { id = 3033,  n = "Solid Shot",             use = "Guns, level 25",                            stack = 200 },
      { id = 11284, n = "Accurate Slugs",         use = "Guns, level 40",                            stack = 200 },
    },
    WARRIOR = {},
  },
}
