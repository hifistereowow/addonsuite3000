# Development tools

Not part of the game addon (the CurseForge package ignores this folder).

* `wowstub.lua`, `wowsim.py`: a small simulation of the WoW widget API (frames, textures, font strings, anchors,
  draw order, clipping). It runs the real addon Lua and draws what the windows would show.
* `preview.py [page] [time] [out.png]`: renders the suite window (First Class style) with sample pages.
* `tests_fc.py`: layout and behaviour checks (no leftover stock art, no equal-level overlaps, chips, stepper,
  style switch, fallbacks to the Miami look). Writes preview images to `/tmp`.
* `du_preview.py [out.png] [time]`: builds the Dungeon Upgrades window with made-up item data and draws it.
* `tests_du.py`: the same kind of checks for the Dungeon Upgrades window (First Class look, both old tabs, sorting,
  scrolling, opacity, animation switch, fallbacks) and its readability: every tab of the First Class window is drawn without any text and the
  contrast of the game's blue (rare) and purple (epic) against the picture behind the names is measured, the dark base under the lines (not under group
  heads), its opacity and that the Miami and Plain looks have none. `DU_LUA` points `du_preview.py` and the tests at another copy of `DungeonUpgrades.lua`.
* `mi_preview.py [out.png] [style] [time]`: builds the Intellect (Mage Intel) window with a made-up group (party or raid) and draws it.
* `tests_mi.py`: checks for the Intellect window: the First Class look, Miami and plain (compared with the version before when
  `/tmp/mi_old.lua` or `MI_OLD` points to its `MageIntel.lua`), the cast button and its macro, the states (many, one, nobody in
  range, everyone buffed, raid), moving, the animation switch, the fallbacks, and that the pictures and the numbers in the code agree.
* `tests_top5.py`: the Top 5 tab of Dungeon Upgrades in every window style (levels 1 to 3, sort order, Back and right
  click, scroll position, recalculation, the on/off switch in the window, in the Addon Suite 3000 options and with
  `/du set top5`) and the parts of Dire Maul, Stratholme and Maraudon (every boss of the data has one).
* `tests_wand.py`: Wand Right-Click without any window: the wand binding as before, and the camera help (a drag that starts on a
  monster turns the camera, a click does not, the release hands the camera back, the game's own camera turn is left alone,
  the on/off switch, `/mw camera`, `/mw debug`, combat, leaving the world, a game that refuses mouse look, and no stray globals). It plays a
  made-up right mouse button, cursor and mouse look; `WAND_LUA` points the run at a changed copy of `MageWand.lua`.
* `ml_sim.py`, `ml_preview.py [out folder]`: build the Mage Library window in the simulation with made-up quests, bags and map positions (13 books
  handed in, one in the bags) and draw it in all three window styles. `ml_sim.py` is the shared part: a game clock and timers a test
  can run, completed quests with titles the game answers late, bags and a bank bag, world positions for every map of the data, a map pin,
  TomTom and a tooltip that remembers what it was given.
* `tests_library.py`: Mage Library: the data (40 books, quest levels, zones, coordinates, rewards, librarians), how titles are matched, finding the
  hand-ins by quest title (login scan, answers that come late or never, the old quest numbers, `/mlib rescan`, a turn-in while playing), the
  reward quests as proof of a minimum, books in bags and bank (by item ID, by name, learned IDs, hidden values, announcements), which book is next
  (distance, other continent, enemy territory, level), the pointer (map pin, TomTom, no pin possible, both librarians, the second place of Rumi), every
  `/mlib` command, and the window in all three styles (shelves, counts, rewards, filters, sort, scrolling, clicks, tooltips, opacity, Escape, the
  game's own lists left alone), the fallbacks, running without the suite, the suite page and its options, the key binding, and that the files hold
  no private data.
* `mr_sim.py`, `mr_preview.py [out folder]`: build the Mage Reagents window in the simulation with a made-up vendor (prices, packs, stock, tokens), bags
  (ordinary bags, quivers, a bag that is suddenly full), purse and item data, and draw it in all three window styles (a rogue at a vendor, a hunter with
  arrows, a warrior with an empty list). `mr_sim.py` is the shared part: timers a test can run, the game's merchant and bag functions, `BuyMerchantItem`
  with both meanings of the quantity, the cursor and a tooltip that remembers what it was given.
* `tests_reagents.py`: Mage Reagents: the data (reagents per class, no item twice), the settings kept per class without any character name, buying (the
  maximum is never passed, whole packs, chunks of a stack, both meanings of the quantity), the limits (gold, gold to keep, spending per visit, stock,
  bag space with started stacks, free slots to keep, quivers and ammo pouches, tokens), one automatic pass per visit, Shift, the off switch, mishaps
  (gold gone, vendor closed, bags full, the vendor list moving, prices not there yet), the older vendor function, your own items (link, number, drag),
  every `/mreg` command, and the window in all three styles (rows, ticks, the buttons, typing a number, scrolling, drop box, the preview of what would
  be bought, Escape), the fallbacks, running without the suite, the suite page and its options, the key binding, and that the files hold no private data.
* `mp_sim.py`, `mp_preview.py [out folder]`: build the Mage Portals windows in the simulation with made-up chat (lines in every channel, whispers, trade
  windows, group changes, casts) and draw the list, the Prices, Message and Stats views and the small queue in all three window styles.
  `mp_sim.py` is the shared part: timers a test can run, chat events with the game's argument order, the party and invite functions, friends and the
  ignore list, the locked chat, trade money, spells, runes in the bags, sounds, and a recorder for every whisper that is sent.
* `tests_portals_parse.py`: the chat reader on a pile of made-up lines (requests, adverts, other places, German lines, short names such as if or darn,
  prices, tips, free portals, colour codes, links and icons, whispers). Plain Lua functions, no widgets.
* `tests_portals.py`: Mage Portals: requests per channel and what is filtered (own lines, ignored players, the other faction, unlearned portals, the city you
  stand in), merging repeated asks, locked chat and hidden values, the market of other mages' adverts, the whisper (price per city, friends discount,
  words, invite modes, full group, not the leader, a whisper that fails), payments (short, paid, one cast serves the group, Reagent Economy, the kick
  timer), expiry and order, stats and that nothing private is saved, the runes warning, every `/mport` command, and the windows in all three styles (list,
  clicks with Shift, Ctrl and the menu, the order that holds still under the mouse, prices, messages, stats, the small queue, the trade window hint,
  Escape, opacity, key bindings, the suite page and its options), the fallbacks, and a Horde mage.
* `tests_suitelist.py`: the addon list of the suite window scrolls: nine and fourteen addons in the First Class, Miami and Plain looks (rows that
  fit, one row per wheel step, the scroll bar, the opened page always in view, addons that register later, a list that fits leaves the wheel to
  the options page, dragging the window from the list).
* `tests_status.py`: the status dot in the addon list of the suite window: green while an addon is on, grey when it is switched off (First Class,
  Miami and Plain; the glow of the First Class dot goes with it), no switch counts as on, a failing switch never greys an addon, the dots follow an
  option click at once and a switch used elsewhere within half a second, the tooltip says Active or Switched off and why, the Suite settings row stays
  green, and Mage Trade's own switch. The switches of the other addons are checked in their own test files.
* `tests_escape.py`: Escape handling, the reload window and `/suite taint`. The suite window (all three styles), Dungeon Upgrades and
  Mage Scrolls must leave the game's own lists alone (`UISpecialFrames` stays empty, `StaticPopupDialogs` is never created, no new
  global outside the suite's names); Escape closes each window and every other key goes on to the game; Mage Scrolls is left alone
  in combat and never eats a game key; the reload window and its buttons; `/suite taint` against made-up tainted entries.
* `sw_sim.py`, `tests_switch.py`: the ON/OFF button on the page of every addon. `sw_sim.py` loads the suite with the real addons in the simulation (made-up
  bags, spells, quests, chat, vendors and a combat flag a test can turn on) and records which events each addon listens to. `tests_switch.py`
  checks the switch row in all three looks (ON green and glowing, OFF grey, the orange "applies when combat ends" line, the greyed Open button, the dot),
  `MageSuite.SwitchOn`, `IsActive` and `SetSwitch`, `/suite status`, `/suite on NAME` and `off NAME` (by id, several matches, unknown name, no
  switch, a failing callback), a switch pressed in combat, and for Mana Gems, Mage Scrolls, Sheep Focus, Mage Library, Dungeon Upgrades, Mage Trade,
  Mage Reagents and Mage Portals what OFF really does (nothing on screen, nothing bought, no events watched, nothing left waiting, saved across a
  login) and that ON brings it back. The switches of Mage Wand and Intellect Buffs are checked in `tests_wand.py` and `tests_mi.py`.
* `gems_sim.py`, `tests_gems.py`, `gems_preview.py [out.png]`: a make-believe game for Mana Gems where the player's mana is hidden like on WoW Forever
  (a comparison or a sum on it is an error; it only goes into widgets), curves that the "game" evaluates at the real mana, the game's answer about a spell
  (plain, hidden, missing or blocked), texts and transparencies that take hidden values (and a switch that makes the game refuse a hidden transparency, or
  ignore it), status bars that draw their fill, and a note of every protected call on the button and every layout call on its card during combat.
  `tests_gems.py` (147 checks) runs the real addon in it: the gem at every mana from 0 to 4000 (boundaries included), the rows, chips, colours and numbers of
  the card, that no text lies on another text or leaves the card at any mana (also with both chips drawn), that the card keeps its size while the mana
  moves, no answer from the game, no curve calculation, both call forms, combat, a click, the switch, bags, a level-up, "over max", five-digit numbers,
  "Show mana needed" off, curves with two points at least, frame levels, the game ignoring or refusing hidden transparencies, the tooltip, `/mg debug`
  and 600 random steps. `gems_preview.py` draws the card in eight situations.
* `secure_sim.py`: the game's protected frames and combat lockdown for the simulation, installed on top of the widget simulation. A frame made from a template whose name has "Secure" in it is protected, and so is a frame that holds a protected child or has a protected frame anchored to it. In a fight a protected call (show, hide, move, size, scale, attributes, `StartMoving` ...) on a protected frame is refused and written to `VIOLATIONS`; layout calls on any part of a secure frame are written as notes (our own stricter rule: texts and colours only in a fight). A secure handler frame made from several templates has none of the secure handler methods (`SetFrameRef` ...), as the game does when the second template replaces the OnLoad of the secure one; the game's own `SecureHandlerSetFrameRef` still works. A click on a button runs `PreClick`, `OnClick`, `PostClick`; on a secure handler button it runs its `_onclick` snippet in between, in a restricted environment (handles of protected frames only, `IsShown`, `Show`, `Hide`, `GetAttribute`, `GetFrameRef`); `SCLICK` is a click with the mouse (needs a visible frame), and secure action buttons write their macro text to `RAN`. `SCLICKDIR(frame, button, down)` is the macro command /click: one press or one release, and a secure button acts only on the half that matches the CVar ActionButtonUseKeyDown (or its own useOnKeyDown attribute).
* `ms_sim.py`, `ms_preview.py [out.png]`: a game world for Mage Scrolls (bags with stacks, scroll data, tooltips, the Comprehension skill, a fight switch; `MS_LUA` points it at another copy of `MageScrolls.lua`) and a picture of the list (Miami look), in a fight, the Plain look, a long name and the button in five states.
* `tests_scrolls.py` (179 checks): Mage Scrolls in the simulation with the secure layer. The structure in both looks (secure button and list made from the secure template alone, panels drawn with textures, protected list, rows with macros, frame reference and snippet); eight kinds of setup steps the game refuses (frame link missing, failing or impossible, snippet refused, open mark and Escape key refused, secure frames refused): login throws nothing, the problem is shown once, a click opens and closes the list, the menu switch works, nothing refused in a fight, `/scrolls debug` names it; opening and closing in and out of a fight, also with the snippet switched off (the safety net); a click on a row and the key binding in a fight; bag changes in a fight move only numbers (used up, over the limit) and nothing is refused; the list keeps its size and is laid out again after the fight; right click, "close after use", `/scrolls` and `/scrolls debug`, options and the ON/OFF button in a fight, login in a fight; the layout in both looks (rows inside the list, names never over chips, 300 to 440 wide, above or below the button); the weapon filter, the empty states and the 14-row cap.
* `tests_toc.py`: the lines of the .toc files that decide how the game's AddOn list shows the suite. Addon Suite 3000 has the category "User Interface" and its ten
  translations and no group; every other addon (and the bundle info .toc) has only the group line naming the suite, no category and no required dependency;
  every .toc has one built-in icon that matches the addon's icon in the suite window. It also loads `release.py` and checks that stamping twice changes nothing,
  that an old .toc gets the lines back, that hand-made lines are replaced and that nine kinds of wrong lines stop the build.
* `mc_sim.py`: a make-believe game world for Camera Distance: a virtual clock with ordered timers, the camera settings (with limits, refusals and a
  game that changes them), a camera that moves toward its target at the zoom speed and counts a zoom call from where it is heading, the mouse wheel,
  the AFK turn, the situation flags (combat, mount, swimming, indoors, rested, taxi, vehicle, casting, NPC windows, instance types) and the
  chat. `tests_camera.py` runs the real addon in it: the maximum distance and presets, switching off and on, other addons and the game
  changing a setting, a setting the game refuses, the move engine (queued moves, a hand zoom in between, a stalled camera, no zoom-speed
  setting, a crash in the middle of a move, logout, loading screens), smart zoom for every situation (priorities, waiting times, first person, cut
  scenes, keeping your own zoom, peek, AFK), the feel settings, the page in all three looks, the commands, the key bindings and that nothing private is
  saved.
* `dr_sim.py`, `tests_drain.py` (412 checks): a make-believe warlock for Warlock Drain: units that are an enemy, a friendly player or your demon, health that is hidden like on WoW Forever (a comparison or a sum on it is counted as an error; it only goes into widgets), health curves that the "game" evaluates, the game's macro rules for the conditions the macros use (unit, harm, help, nodead, nochanneling, noparty, noraid, exists), key presses and clicks with Shift and Ctrl (through `secure_sim.py`), a press on an action bar macro (`BARPRESS`; a `/click` that reaches a button that runs a macro is dropped, as the game does it; macros of more than 255 characters and edits in a fight are refused, `UPDATE_MACROS` is said), a channel that is running, protected buttons and the lock in a fight, spells that are learned or not, other rank ids and a game that names them differently. `tests_drain.py` runs the real addon in it: the 13 other classes load nothing, what the key does for each kind of unit, the health boundary (10, 9.9, 0, 50 and wrong saved values), hidden health and the SOUL badge, the fight (the button keeps what it had, the kind of unit still follows the game), every key and override, the running-drain guard, the demon and group filter, the switch, unlock and move, the suite page in three looks, the commands, the macros, the macros on the action bar (the game does not let a macro click a button that runs a macro, so a macro that does that does nothing: that is what version 1.0.x made; the macros now hold the casts themselves in 255 characters, the richest form that fits, written again when the unit, its health, the demon, the options or the spells change, never in a fight, converted from the old kind, left alone when you changed them; and in the random walk the three macros cast what the three keys cast), the key bindings, that no private data is saved, and a random walk of 600 steps against a plain model (`SEED` picks the walk). The simulation also knows the eight warlock curses of WoW Forever and Corruption (the Classic rank ids, a curse known only by a new id, names of another language, the 16 character limit of a macro name); section M of the tests makes the curse macros and the Corruption macro (`/wd curses`, the page, one curse by the start of its name), runs them on the action bar with an enemy, a friend, your demon, a dead enemy or nothing under the mouse, and checks a second press, a macro of yours with the same name, curses not learned, combat, no free slot and a game that refuses a macro.
* `ws_sim.py`, `tests_stones.py` (236 checks), `ws_preview.py [out.png]`: a make-believe warlock for Warlock Stones, built like the Mana Gems one: the mana is hidden like on WoW Forever (a comparison or a sum on it is counted as an error; it only goes into widgets), the game's own curves and its answer to "can I cast it?" (plain, hidden, none or blocked), the ranks of both stone spells (the best rank known, lower ranks only, ids the addon does not list, a translated game), the bags (the stones of every rank, the improved versions, a stone found by name only, a hidden count), the Soul Shards in the bags (none: the game says the spell is not usable but not for lack of mana; a hidden count) and the lock on protected frames in a fight. `tests_stones.py` runs the real addon in it: the stone at every mana from 0 to 4000, the rows, chips, colours and numbers, the game giving no answer, no curves, the call forms, combat (the card never laid out, shards that change in a fight), clicks, the choice by mana off, bags, level-ups, the tooltip, `/wst debug`, 700 random steps, a game that takes no hidden alphas, the layout (OVER MAX, long numbers, the mana rows off, the two plates in the icon's corners), the ranks, a lower rank counting or not, NO SHARD and the plate, watching one stone only, other classes (nothing is made), the suite page, the key binding and that nothing private is saved. `ws_preview.py` draws the card in ten situations.

Needs Python 3 with `lupa`, `numpy`, `opencv-python` and `pillow`. It is a stand-in, not the game: always look at the real window too.
