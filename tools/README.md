# Development tools

Not part of the game addon (the CurseForge package ignores this folder).

* `wowstub.lua`, `wowsim.py`: a small simulation of the WoW widget API (frames, textures, font strings, anchors,
  draw order, clipping). It runs the real addon Lua and draws what the windows would show.
* `preview.py [page] [time] [out.png]`: renders the suite window (First Class style) with sample pages.
* `tests_fc.py`: layout and behaviour checks (no leftover stock art, no equal-level overlaps, chips, stepper,
  style switch, fallbacks to the Miami look). Writes preview images to `/tmp`.
* `du_preview.py [out.png] [time]`: builds the Dungeon Upgrades window with made-up item data and draws it.
* `tests_du.py`: the same kind of checks for the Dungeon Upgrades window (First Class look, both tabs, sorting,
  scrolling, opacity, animation switch, fallbacks). If `DU_BEFORE` points to a copy of the earlier `DungeonUpgrades.lua`,
  it also checks that the Miami and Plain looks are pixel-identical to it.

Needs Python 3 with `lupa`, `numpy`, `opencv-python` and `pillow`. It is a stand-in, not the game: always look at the real window too.
