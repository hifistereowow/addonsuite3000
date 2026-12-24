# Addon Suite 3000 - Changelog

## v2.7.1 - 2026-12-24
- **The addon list scrolls (Addon Suite 3000 1.12.1)**: with more addons than fit next to the options page, the list on the left now scrolls. Turn the mouse wheel over the list: it moves one row at a time, and a thin bar beside the list shows where you are. The page you open (from the minimap button, a command or a click) is always scrolled into view, so "Suite settings" is one step away at the end of the list. When all addons fit, nothing changes and the wheel scrolls the options page as before. It works in the First Class, Miami and Plain looks.
- **Mage Library 1.0.1**: the Artifact Seeker's Pendant (one of the three rewards for 35 books) now has its item number, so its card shows the icon and the full item tooltip like the other rewards.
- Repo: `tools/tests_suitelist.py` (55 checks) runs the scrolling list in all three window styles, and `tools/tests_library.py` (203 checks) now also checks that every reward has an item number. Not part of the CurseForge package.

## v2.7.0 - 2026-12-24
- **New addon: Mage Library 1.0**: a bookcase for the 40 library books of WoW Forever. It keeps track of the books you collected and points you to the ones you still miss. Open it with the minimap button, the suite window, `/mlib` (or `/magelibrary`) or a key binding (Key Bindings, AddOns, Mage Library). Every class can hand books in at the librarian, so unlike the mage addons it works on every character.
- **The bookcase**: a wooden bookcase with 5 shelves of 8 slots, one for every book, in the order of the Wowhead library guide (by zone). A coloured spine is a book you handed in. A coloured spine with a ribbon is a book you carry (or picked up earlier, paler) and still have to hand in. A dark, empty slot is a book you still have to find. A cyan glow marks the book you pointed to last. Hover a book for its name, zone and coordinates, where exactly it lies, the level of its hand-in quest, notes (some lie inside dungeons, some in enemy territory, one has a second place) and its state. Click it to get a pointer, right click to write the `/way` line into the chat, Shift + click to mark it as handed in or not.
- **Progress and rewards**: the window shows how many of the 40 books are handed in, a bar with marks at 10, 20, 25 and 35 books, and a card for each of the four reward steps (Friend of the Library and the three Greater Friend steps). Every card says READY (talk to the librarian and choose), TAKEN, or how many books are missing, and hovering a reward icon shows the item. A line says how many books are in your bags and who to hand them in to.
- **The next book**: a card names the next book to fetch, with zone, coordinates, distance, quest level and a note. The choice goes by distance on your continent first, then another continent, then books far above your level, and enemy territory last. A book you already carry, or picked up before, is never offered again, because a book can only be picked up once. "Point me there" sets the pin, "Librarian" points you to Garion Wendell (Alliance, Stormwind) or Owen Thadd (Horde, Undercity).
- **The list of books**: the filters Missing, In bags, Handed in and All, sorted by zone, by distance from you or by quest level, nine rows at a time (mouse wheel). Click a row like a book on the shelf.
- **How the books are recognised**: books in your bags and bank by their item (ten books have their item number built in, every other one is recognised by its name once and its number is learned from then on). Handed-in books by the name of their hand-in quest, which carries the book's name: at login the quests you completed are looked at a few at a time, and a hand-in while playing counts at once (the chat says so). The four reward quests prove a minimum, so a character with the 25-book reward shows at least 25 even if some books could not be identified (the window says how many). Books that are not found on their own can be marked by hand, in the window or with `/mlib mark NAME` and `/mlib unmark NAME`. Names are read on an English game client.
- **The pointer**: a pin on the world map that the game follows, or a TomTom arrow when TomTom is installed. The suite page of Mage Library has a "Pointer type" setting (auto, map pin only, TomTom only). If no pin can be set on a map, the chat gets the `/way` line instead.
- **Messages and settings**: the chat tells you when you pick up a library book that is not handed in yet (switch it off in the suite page). The suite page of Mage Library also has the window opacity and a button that looks at your quests and bags again. Commands: `/mlib`, `/mlib next`, `/mlib librarian`, `/mlib list`, `/mlib mark NAME`, `/mlib unmark NAME`, `/mlib rescan` (looks at all your quests, takes a moment), `/mlib reset`, `/mlib debug` and `/mlib help`.
- **Window style**: like Dungeon Upgrades, the Library window follows the window style of Addon Suite 3000: First Class (a neon "Mage Library" sign over the drive scene, the bookcase on the glass table), Miami or Plain. If the First Class look can't be built, the window falls back to the Miami look and says so. Without Addon Suite 3000 it opens in the Plain look. Escape closes it through the window's own key handling and the addon writes into none of the game's tables.
- **Addon Suite 3000 1.12.0**: carries the new neon sign for the Library window (`fc_ml_title.tga`) and builds the First Class scene of the Dungeon Upgrades window for it too. The other windows look and work as before.
- Repo: `art/ml_art.py` draws the bookcase, the spines and the neon sign, and `tools/ml_sim.py`, `tools/ml_preview.py` and `tools/tests_library.py` (202 checks) run the new window in the simulation. Not part of the CurseForge package.

## v2.6.2 - 2026-12-24
- **Fix for Escape and action bar errors on WoW Forever (Addon Suite 3000 1.11.1, Dungeon Upgrades 3.7.1, Mage Scrolls 1.9.2)**: some players saw errors such as "AddOn 'MageSuite' tried to call the protected function 'SpellStopCasting()'" when pressing Escape, and "tried to call the protected function 'MultiBarBottomLeftButton1:SetShown()'". The suite wrote into two lists that belong to the game: the list of windows that Escape closes (`UISpecialFrames`) and the list of popup questions (`StaticPopupDialogs`). On WoW Forever a change made by an addon there can spread into the game's own Escape and action bar code, which then refuses actions and names the addon in the error. The suite no longer writes into either list, and it no longer touches any other table or name that the game owns.
- **Escape still closes the windows**: the suite window, the Dungeon Upgrades window and the scroll list of Mage Scrolls now close on Escape through their own key handling. Every other key still goes on to the game. The scroll list holds buttons that the game protects in combat, so Escape leaves it alone during combat (and goes on to the game as usual); after combat Escape closes it again.
- **The reload question after a window style change**: "reload the interface now?" is now a small window of the suite (buttons "Reload now" and "Later", Escape closes it) instead of an entry in the game's popup list.
- **New `/suite taint`**: lists anything of the suite that sits in a name or list the game owns. A clean install says "nothing of ours sits in a game global or table". If errors that name an addon still show up after this update, run it and send the result.
- **Mage Scrolls 1.9.2**: no longer puts a marker of its own into the game's bank windows (it keeps its own list instead).
- Repo: a test run for the Escape handling, the reload window and `/suite taint` (`tools/tests_escape.py`), and a few more stand-ins in the simulation (`tools/wowstub.lua`). Not part of the CurseForge package.

## v2.6.1 - 2026-12-23
- **Wand Right-Click 1.2, the camera turns again when you drag on a monster**: while the mouse was over a hostile monster the right mouse button belonged to the wand, so holding it and moving the mouse did not turn the camera. Now, when you press the right button on a monster and then move the mouse a few pixels, the addon starts the game's own mouse look, so camera and character turn the way they always do, and it hands the camera back the moment you let go of the button. A plain click does nothing extra: it still targets the monster and starts the wand.
- **What a drag on a monster still does**: the press counts as the click first, so a drag that starts on a monster targets it and starts your wand. If you don't want that, set a modifier key (`/mw mod shift`): then only Shift + right click shoots and a normal drag never touches the monster.
- **Wand Right-Click 1.2, a camera turn that a monster interrupts**: if you are already turning the camera with the right button and the game ends the turn because a monster comes under the mouse pointer, the addon carries the turn on. If the game does not end a turn after you let go, the addon ends it a moment later, so the camera cannot stay stuck to the mouse.
- **New switch "Camera follows a drag"** in the Addon Suite 3000 options of Wand Right-Click, and `/mw camera on|off`. It is on by default, and off gives you the behaviour of the version before. `/mw` shows the setting. If the game does not start mouse look, the addon says so once in the chat and keeps the camera help off until you switch it on again. `/mw debug on` makes the camera help tell in the chat what it does (until you `/reload`), handy for a bug report.
- Repo: a test run for the new camera code (`tools/tests_wand.py`). Not part of the CurseForge package.

## v2.6.0 - 2026-12-23
- **Mage Intel 1.7, First Class window**: the Intellect window now has the First Class look too. A glowing neon "Arcane Intellect" title sits on top, the list of who needs a buff is on a frosted glass panel, and along the bottom edge the mage and the sheep drive their convertible down the road into the sunset, with the city skyline, neon towers and palm trees at both edges. The cast button is a rounded neon frame with a soft glow: mint when a click will cast something, pink and grey when nobody is in range. The names (in class colours), the count on the button and the line that says what a click casts are the same as before, just restyled. Palms sway, the road runs and the neon title flickers like in the other windows, and "Animate the background" switches the motion off. The window is bigger than before (300 x 210 px instead of 250 x 112) and still only shows while somebody needs a buff, unless you switched "Hide window when everyone is buffed" off. Shift + drag to move it, "Reset position", the key binding for the cast button, the warning sound and the alert at the top of the screen work as before.
- **Window style for Mage Intel**: the window follows the window style of Addon Suite 3000 (First Class, Miami or Plain). If the First Class look can't be built for any reason, the window falls back to the Miami look on its own and says so in chat. Without Addon Suite 3000, Mage Intel looks as it always did.
- **Mage Intel 1.7, two small fixes in the Miami and Plain look**: the window is 22 px taller (134 px), so a list of four names and "+N more" no longer runs over the line with the spell below it. And "Everyone is buffed" (when you keep the window visible while everybody has the buff) now shows the spell picture on the button instead of an empty frame.
- **Addon Suite 3000 1.11**: carries the new pictures for the Intellect window in its `Media` folder (about 1 MB more), and the "Animate the background" switch now covers all three First Class windows.
- Repo: the scripts for the new pictures (`art/mi_art.py`, `art/mi_layout.py`) and a test run for the new window (`tools/tests_mi.py`, `tools/mi_preview.py`). None of this is part of the CurseForge package.

## v2.5.0 - 2026-12-23
- **Dungeon Upgrades 3.7, new "Top 5" tab**: a third tab next to "By slot" and "Dungeons" lists your five best dungeons, ranked by value per run (how big each upgrade is times how likely it drops, added up over one full run). It follows the Sort button like the Dungeons tab. Every dungeon takes two lines: its level range, upgrades, best item and value, and below that the three bosses to look at first. Click a dungeon to see its bosses in priority order, with the number of upgrades, the drop chance, the best item and the value of each boss. The trash drops come last, without a number, because there is no boss to aim for. Click a boss to see its items in priority order, with item level, upgrade, slot and drop chance. A bar behind every line compares it with the best line of the list, and a ">" marks what you can click. "< Back" or a right click goes one step back, the "Top 5" button starts over, and shift-click on an item links it in chat. The page you have open stays open when your gear changes or the list is recalculated.
- **Switch for the Top 5 tab**: the window has a "Top 5 tab" switch at the right end of its status line, and the Addon Suite 3000 options of Dungeon Upgrades have the same switch (Display section). `/du set top5 on` and `/du set top5 off` do it too. When it is off the tab disappears, and if you were on it the window goes back to "By slot". It is on by default.
- **Which part of Dire Maul, Stratholme and Maraudon**: these are several dungeons in one, and the loot data lists all their bosses together. Every boss now has its part: Dire Maul East (Warpwood Quarter), West (Capital Gardens) and North (Gordok Commons); Stratholme Live (Main Gate side) and Undead (Service Entrance side); Maraudon Purple (Wicked Grotto), Orange (Foulspore Cavern), Poison Falls and Inner (Earth Song Falls). The part is shown after the boss in the Top 5 list and in the "Dropped by" column of the By slot tab ("Dire Maul East - Alzzin the Wildshaper"). The status line of a Top 5 page spells out the full names and tells what each part is worth, and on the dungeon list "best: West" names the part that gives the most. The instances are not split: trash drops still count for the whole instance.
- Repo: a test run for the Top 5 tab (`tools/tests_top5.py`) and a small fix in the simulation tools. Not part of the CurseForge package.

## v2.4.0 - 2026-12-22
- **Dungeon Upgrades 3.6, First Class window**: the Dungeon Upgrades window now has the First Class look too. A glowing neon "Dungeon Upgrades" title sits on top, the item and dungeon lists are on one big frosted glass table, and along the bottom edge the mage and the sheep drive their convertible down the road into the sunset, with the city skyline, neon towers and palm trees around them. The buttons, the Opacity control, the column titles and the rows were restyled to match: the tab you are on is a pink pill, the slot headings have a pink fade, every second line is a little lighter, and a scroll indicator shows where you are in the list. The window is a bit taller (650 px) and shows 16 rows instead of 19. Palms sway, the road runs and the neon title flickers like in the Addon Suite 3000 window, and "Animate the background" switches the motion off. The Opacity setting fades the picture and leaves the text readable.
- **Window style for Dungeon Upgrades**: the window follows the window style of Addon Suite 3000 (First Class, Miami or Plain). Miami and Plain look exactly as before. If the First Class look can't be built for any reason, the window falls back to the Miami look on its own and says so in chat. Without Addon Suite 3000, Dungeon Upgrades looks as it always did.
- **Addon Suite 3000 1.10**: carries the new pictures for the Dungeon Upgrades window in its `Media` folder (about 6 MB more), and the "Animate the background" switch now covers both windows.
- Repo: the scripts for the new pictures (`art/du_art.py`, `art/du_layout.py`) and a test run for the new window (`tools/tests_du.py`, `tools/du_preview.py`). None of this is part of the CurseForge package.

## v2.3.0 - 2026-12-22
- **Addon Suite 3000 1.9, new "First Class" window style**: the suite window now shows a sunset drive scene behind frosted glass panels, with a glowing neon title, a mage in a convertible with a sheep on the seat next to them, palm trees, city lights and the setting sun. The scene moves: the palms sway, the sun rays turn, the road dashes run, the mage bobs, the scarf and the hat flutter and the neon title flickers now and then. "Animate the background" in the suite settings switches the motion off. The addon list, the page of every addon and all controls (switches, steppers, buttons, group chips, section headers, a scroll indicator) were restyled to match, and the Changelog button became a pill with a red "NEW" badge. The pictures are in the new `Media` folder of the Addon Suite 3000 addon (about 15 MB).
- **Window style choice**: new "Window style" setting in the suite settings with First Class, Miami and Plain. The footer of the window has a small "Theme First Class" pill that switches the style with one click. A change needs a `/reload`, and a prompt offers to do it for you. The earlier Miami look is still there, also for the windows of the other addons. If the First Class look can't be built for any reason, the window falls back to the Miami look on its own and says so in chat.
- **Mage Intel 1.6, raid group chips**: the eight tick boxes for the raid groups are now a row of eight chips, "Group 1" to "Group 8". Click a chip to switch that group on or off (lit means tracked). The settings and the `/mi groups` commands work as before. Addon pages can use a new "chips" row for a set of on/off choices.
- Repo: the art pipeline (`art/make_media.py` with its source pictures) and the layout preview tools (`tools/`) are now in the repo. Neither is part of the CurseForge package.

## v2.2.1 - 2026-12-22
- **Mage Trade 1.1.1, right-click always conjures**: right-click on the water or food button now always casts Conjure Water or Conjure Food (highest rank you know), whether or not you already carry some. Switching between types you carry moved to Shift + right-click.

## v2.2.0 - 2026-12-22
- **Changelog button in Addon Suite 3000**: new "Changelog" button at the top right of the suite window. It shows what is new in the current version in full, and the titles of the earlier releases below. It is generated from `CHANGELOG.md` when the zip is built, so it always matches the version you have. A red "NEW" shows on the button until you have looked at the current version. Also available as `/suite changelog`. (Mage Suite 1.8)
- **Mage Trade 1.1, buttons always show**: the water and food buttons now appear every time a trade window is open, also when your bags hold none. An empty button is greyed out and shows a zero.
- **Mage Trade 1.1, conjure from the button**: right-click on an empty water or food button casts Conjure Water or Conjure Food at the highest rank you know. When the stack is in your bags, left-click puts it into the trade. With items in your bags, right-click still switches to another type. (Can't change in combat; it updates when combat ends.)

## v2.1.1 - 2026-12-22
- **Mage Trade 1.0.1, fix**: clicking a food or water button added two stacks to the trade instead of one. The button reacted to both the press and the release of the mouse button. It now reacts once per click.

## v2.1.0 - 2026-12-22
- **Mage Intel 1.5, fewer false "missing" warnings**: a buff now only counts as missing after it has stayed gone for 2.5 seconds, and the addon re-checks once that time has passed. Late-loading auras after zoning, casting or a roster change no longer trigger the warning. Members who are out of sight (other zone, far away, not loaded) are never reported, because their buffs can't be read reliably. They still show as "(away)" in the list.
- **Mage Intel 1.5, raid group filter**: new "Raid groups" section in the settings with "Only track the groups ticked below" and a tick box for each of groups 1 to 8. In a raid, members of unticked groups are ignored. Parties are unaffected. Commands: `/mi groups 1 2 3` tracks only those groups, `/mi groups all` tracks everyone.
- **Mage Intel 1.5, diagnostics**: `/mi debug` lists every tracked member with buff status, whether they are in sight and in range, how long the buff has been missing, and whether it counts as missing.

## v2.0.1 - 2026-12-22
- **CurseForge packaging fix**: the packager stopped with "Could not extract api versions in TOC files" because the repo had no `AddonSuite3000/AddonSuite3000.toc`. Added a small `AddonSuite3000.toc` at the repo root (a load-on-demand info entry that loads nothing, versioned with the bundle) and excluded `versions.json` and `release.py` from the package. No addon code changed. Repo only: a README banner image (`assets/readme-banner.png`), excluded from the CurseForge package.

## v2.0.0 - 2026-12-22
- **Version management**: one `versions.json` is the source of truth. The release script stamps every addon's `## Version` and the bundle version `## X-Bundle-Version` (in `MageSuite.toc`), checks that this changelog has a heading for the bundle version, and builds the zips. In game, the Addon Suite 3000 window and minimap tooltip show the bundle version, every addon page shows its own version, and `/suite version` lists them all. The zip file name carries the bundle version, for example `AddonSuite3000-Bundle-v2.0.0.zip`, and the version is also inside, in the `.toc` files.
- **New addon, Mage Trade 1.0**: when a trade window is open, a water button and a food button appear next to it, at the lower right. A button only shows if you carry that kind of conjured item. Click adds one stack to the trade, Shift-click fills all free trade slots, right-click switches to another type you carry (for example Conjured Spring Water to Conjured Water). The best type is picked first. Options: side of the window (right or left), button size. Commands: `/mt`, `/mt scan`, `/mt side left|right`, `/mt scale 1.2`. Listed in Addon Suite 3000 for mages.

## v1.9.1
- **Mage Scrolls 1.9.1**: when the bank helper can't move scrolls, it now says why, quoting the game's own message. New command `/scrolls trim` lists every scroll stack in your bags, which ones count as over the limit, and which bank bags it sees. Use it to find out why "Store extra" does nothing.

## v1.9
- **Mage Scrolls 1.9**: never more than 5 of a scroll in your bags. The bank helper has a new "Store extra" row, and "Do all" now includes it: anything over the limit goes into the bank, taken from your smallest stack first. In the scroll list, a stack over the limit shows an orange "(N over)" so you can spot it away from the bank. The limit is the existing "restock to" setting (default 5).
- Repo: `.gitignore` extended to block game data, keys, tokens and passwords.

## v1.8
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
