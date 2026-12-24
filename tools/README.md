# Development tools

Not part of the game addon (the CurseForge package ignores this folder).

* `wowstub.lua`, `wowsim.py`: a small simulation of the WoW widget API (frames, textures, font strings, anchors,
  draw order, clipping). It runs the real addon Lua and draws what the windows would show.
* `preview.py [page] [time] [out.png]`: renders the suite window (First Class style) with sample pages.
* `tests_fc.py`: layout and behaviour checks (no leftover stock art, no equal-level overlaps, chips, stepper,
  style switch, fallbacks to the Miami look). Writes preview images to `/tmp`.
* `du_preview.py [out.png] [time]`: builds the Dungeon Upgrades window with made-up item data and draws it.
* `tests_du.py`: the same kind of checks for the Dungeon Upgrades window (First Class look, both old tabs, sorting,
  scrolling, opacity, animation switch, fallbacks).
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
* `tests_escape.py`: Escape handling, the reload window and `/suite taint`. The suite window (all three styles), Dungeon Upgrades and
  Mage Scrolls must leave the game's own lists alone (`UISpecialFrames` stays empty, `StaticPopupDialogs` is never created, no new
  global outside the suite's names); Escape closes each window and every other key goes on to the game; Mage Scrolls is left alone
  in combat and never eats a game key; the reload window and its buttons; `/suite taint` against made-up tainted entries.

Needs Python 3 with `lupa`, `numpy`, `opencv-python` and `pillow`. It is a stand-in, not the game: always look at the real window too.
