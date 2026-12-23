# Addon Suite 3000
<img width="1280" height="400" alt="grafik" src="https://github.com/hifistereowow/addonsuite3000/blob/main/assets/readme-banner-840.png" />

A suite of World of Warcraft addons for WoW Forever (Midnight client, interface 16001), with one hub window and minimap button for all of them.

Watch the 1:45 demo on YouTube:

[![Addon Suite 3000 demo video](https://img.youtube.com/vi/nkjcagJdjvU/maxresdefault.jpg)](https://www.youtube.com/watch?v=nkjcagJdjvU))

| Addon | What it does | Class |
|---|---|---|
| Addon Suite 3000 (`MageSuite`) | Hub window, minimap button, window styles, shared synthwave theme | All |
| Dungeon Upgrades | Finds gear upgrades from dungeon loot and ranks dungeons | All |
| Mage Sheep Focus | One key: focus, Polymorph, return to target; timer and alerts | Mage |
| Mage Gems | One button conjures missing mana gems | Mage |
| Mage Wand | Right-click a hostile monster to target it and shoot | Mage |
| Mage Intel | Tracks Arcane Intellect / Brilliance on the group, one-click buffing | Mage |
| Mage Scrolls | Lists and uses mage scrolls, with a bank helper | Mage |
| Mage Trade | Conjured water and food buttons next to the trade window | Mage |

## Install
Copy the addon folders you want into `World of Warcraft\_forever_\Interface\AddOns` and run `/reload`. Keep `MageSuite` if you want the hub window.

## Window styles
The Addon Suite 3000 window comes in three styles: **First Class** (the default: an animated sunset drive scene behind glass panels), **Miami** (the neon synthwave look) and **Plain**. Switch with the "Window style" setting in the suite settings or with the small pill at the bottom right of the window. A change needs `/reload`. "Animate the background" switches the motion off.

## Commands
`/suite`, `/du`, `/msf`, `/mg`, `/mi`, `/scrolls`, `/mt`

See [CHANGELOG.md](CHANGELOG.md) for what changed.

## Development
`python3 release.py build` stamps the versions, checks the changelog and builds the zips. `art/make_media.py` turns the pictures in `art/export` into the game textures in `MageSuite/Media` (and writes `MageSuite/ThemeFCData.lua`). `tools/` has a small layout preview for the suite window. None of these three goes into the CurseForge package.

## License
GPL-3.0, see `LICENSE`. Dungeon Upgrades uses loot data extracted from the DungeonMaster addon by MalkDev (GPL-3.0).

Not affiliated with or endorsed by Blizzard Entertainment.
