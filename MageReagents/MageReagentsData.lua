-- Mage Reagents: the reagents that the vendors of WoW Forever sell to a mage.
--
--   id     the item ID (the same as in Classic: Wowhead Classic and WoWDB list these numbers)
--   n      the English name, shown only until the game has told the addon the name in your language
--   use    what the reagent is for
--   stack  how many fit on one stack (the addon asks the game first and only falls back to this number)
--   keep   how many are suggested the first time (a full stack unless noted)
--
-- Only reagents that a vendor really sells are listed. Reagents that only drop cannot be bought and are left out. Any other item a
-- vendor sells can be added to the list by dropping it on the box in the window.

-- The game lists the key bindings of every addon on every class, so their texts are set before the class is checked.
BINDING_HEADER_MAGEREAGENTS = "Mage Reagents"
BINDING_NAME_MAGEREAGENTS_TOGGLE = "Open / close the reagent list"

local _, class = UnitClass("player")
if class ~= "MAGE" then return end                 -- mages only: on every other class nothing is loaded and nothing is listed in Addon Suite 3000

MageReagents_Data = {
  classes = {
    MAGE = {
      { id = 17020, n = "Arcane Powder",          use = "Arcane Brilliance",                         stack = 20 },
      { id = 17031, n = "Rune of Teleportation",  use = "Teleport",                                  stack = 10 },
      { id = 17032, n = "Rune of Portals",        use = "Portal",                                    stack = 10 },
    },
  },
}
