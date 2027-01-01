-- Paladin Reagents: the reagents that the vendors of WoW Forever sell to a paladin.
--
--   id     the item ID (the same as in Classic: Wowhead Classic and WoWDB list these numbers)
--   n      the English name, shown only until the game has told the addon the name in your language
--   use    what the reagent is for
--   stack  how many fit on one stack (the addon asks the game first and only falls back to this number)
--   keep   how many are suggested the first time (a full stack unless noted)
--
-- Only reagents that a vendor really sells are listed. Any other item a vendor sells can be added to the list by dropping it on the
-- box in the window.

-- The game lists the key bindings of every addon on every class, so their texts are set before the class is checked.
BINDING_HEADER_PALADINREAGENTS = "Paladin Reagents"
BINDING_NAME_PALADINREAGENTS_TOGGLE = "Open / close the reagent list"

local _, class = UnitClass("player")
if class ~= "PALADIN" then return end              -- paladins only: on every other class nothing is loaded and nothing is listed in Addon Suite 3000

PaladinReagents_Data = {
  classes = {
    PALADIN = {
      { id = 21177, n = "Symbol of Kings",    use = "Greater Blessings",   stack = 100 },
      { id = 17033, n = "Symbol of Divinity", use = "Divine Intervention", stack = 5 },
    },
  },
}
