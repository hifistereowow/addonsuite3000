# Addon Suite 3000 - Changelog

## Latest bundle
- **New addon, Mage Trade 1.0**: when a trade window is open, a water button and a food button appear next to it, at the lower right. A button only shows if you carry that kind of conjured item. Click adds one stack to the trade, Shift-click fills all free trade slots, right-click switches to another type you carry (for example Conjured Spring Water to Conjured Water). The best type is picked first. Options: side of the window (right or left), button size. Commands: `/mt`, `/mt scan`, `/mt side left|right`, `/mt scale 1.2`. Listed in Addon Suite 3000 for mages.

## Previous bundle
- **Mage Scrolls 1.9.1**: when the bank helper can't move scrolls, it now says why, quoting the game's own message. New command `/scrolls trim` lists every scroll stack in your bags, which ones count as over the limit, and which bank bags it sees. Use it to find out why "Store extra" does nothing.

## Previous bundle
- **Mage Scrolls 1.9**: never more than 5 of a scroll in your bags. The bank helper has a new "Store extra" row, and "Do all" now includes it: anything over the limit goes into the bank, taken from your smallest stack first. In the scroll list, a stack over the limit shows an orange "(N over)" so you can spot it away from the bank. The limit is the existing "restock to" setting (default 5).
- Repo: `.gitignore` extended to block game data, keys, tokens and passwords.

## Previous bundle
- **Mage Scrolls 1.8**: the bank helper now opens every time you open the bank (it shows "Nothing to top up" when there is nothing to do). It detects more bank types and also hooks the bank window itself. New command `/scrolls bank` forces the helper open.
- **Addon Suite 3000**: every leftover "Mage Suite" text (comments, notes) renamed to "Addon Suite 3000".
- **All addons**: the `## Author` line was removed from every .toc file, and the zip contains no user or group IDs.

## Earlier changes
### Addon Suite 3000 (1.7)
- Renamed from Mage Suite. One hub window and minimap button for all addons, with a settings page per addon.
- Miami synthwave theme with an animated "driving towards the sun" grid. Both can be switched off in the suite settings.
- Dark outlines on all text. Buttons fit their text and match the theme.
- Mage-only addons only appear in the list when your character is a mage.
- The hub closes when you open an addon's window.

### Mage Scrolls (1.7)
- Scroll button listing the mage scrolls in your bags (click to use). Undeciphered scrolls click to cast Comprehend Scroll.
- Weapon filter: only scrolls for the weapon you hold (staff, dagger, sword). It updates when you swap weapons.
- Bank helper: top up scroll stacks to 5, bring scrolls that match your weapon, store the ones that don't. Fixed "That item doesn't go in that container" and fixed bringing staff scrolls while holding a dagger.
- Hide options: polymorph, elemental, confuse, low-level Cryoblast, frog familiar, a minimum level, and right-click a scroll to hide its type.
- Commands: `/scrolls`, `/msc`, `/scrolls scan`, `/scrolls debug`.

### Mage Intel (1.4)
- Tracks Arcane Intellect / Brilliance on your group and skips classes that don't use mana.
- One button buffs the next missing player who is present and in range.
- Fixed the load error caused by the unknown event GROUP_ROSTER_CHANGED.
- Commands: `/mi`, `/intel`, `/mageintel`.

### Mage Wand (1.1)
- Right-click a hostile monster to target it and shoot with your wand.

### Mage Gems (1.7)
- One button conjures every missing mana gem and hides when all are in your bags.
- Mana bar with percentage above the icon (readable even with hidden mana values), text on a solid background.

### Mage Sheep Focus (2.1)
- One key: focus target, Polymorph, return to the previous target. Re-sheep key for the focus.
- Animated sheep icon with a timer. The icon matches the polymorph used (sheep, pig, hog, ...).
- Break, resist and evade alerts. The timer no longer starts on a resist or evade, and stops when the sheep ends.
- Mage-only.

### Dungeon Upgrades (3.5)
- Finds gear upgrades from dungeon loot for your character and ranks dungeons and items by how easy they are to get.
- Only shows armor your class can wear, grouped by slot, with a better layout.
- Adjustable window opacity (100% is fully solid) and a minimap button. Command `/du`.
- Loot data comes from DungeonMaster by MalkDev (GPL-3.0), so this addon is GPL-3.0.
