# Addon Suite 3000
<img width="1280" height="400" alt="grafik" src="https://github.com/hifistereowow/addonsuite3000/blob/main/assets/readme-banner-840.png" />

A suite of World of Warcraft addons for WoW Forever (Midnight client, interface 16001), with one hub window and minimap button for all of them.

Watch the 2:32 demo on YouTube:

[![Addon Suite 3000 demo video 1](https://img.youtube.com/vi/xAzH7iWa8yE/maxresdefault.jpg)](https://youtu.be/xAzH7iWa8yE)
[![Addon Suite 3000 demo video 2](https://img.youtube.com/vi/nWNYwoovxiM/maxresdefault.jpg)](https://youtu.be/watch?v=nWNYwoovxiM)
[![Addon Suite 3000 demo video 3](https://img.youtube.com/vi/im5N5xkAqbs/maxresdefault.jpg)](https://youtu.be/watch?v=im5N5xkAqbs)

Fourteen addons and the hub window: tools for mages, warlocks and paladins, and a few for every class.

| Addon | What it does | Class |
|---|---|---|
| Addon Suite 3000 (`MageSuite`) | The hub: one window and one minimap button for all the addons, with their settings and commands, three window styles and a shared synthwave theme | All |
| Dungeon Upgrades | Finds gear upgrades from dungeon loot and ranks dungeons, bosses and items by how easy they are to get | All |
| Camera Distance (`MageCamera`) | Zooms the camera out up to 39 yards, with presets, a peek key and a smart zoom that moves it for you in combat, on a mount, indoors and more | All |
| Mage Library | A bookcase for the 40 library books: handed in, in your bags or missing, the next reward, and a map pointer to the next book | All |
| Mage Reagents | Buys your class reagents: tick what you want, say how many to carry, and it tops them up at any vendor that sells them | All |
| Mage Sheep Focus | One key: focus, Polymorph, return to target; timer and alerts | Mage |
| Mage Gems | One button conjures the missing mana gems and shows whether your mana is enough | Mage |
| Mage Intel | Tracks Arcane Intellect / Brilliance on the group, one-click buffing | Mage |
| Mage Scrolls | Lists and uses the mage scrolls in your bags, deciphers unknown ones, with a bank helper | Mage |
| Mage Trade | Conjured water and food buttons next to the trade window | Mage |
| Mage Portals | Lists portal requests from the chat, whispers your price, tracks the payment and the cast | Mage |
| Mage Wand | Right-click a hostile monster to target it and shoot with your wand | Mage, priest, warlock |
| Warlock Drain | One button for Drain Life, Drain Soul and Health Funnel, plus macros for your curses and Corruption | Warlock |
| Warlock Stones | One button creates your missing Healthstone and Soulstone | Warlock |
| Paladin Seals | Seal timer ring, Holy Shield or Vengeance gauge, Hammer of Wrath icon, swing timer and reminders for missing blessings | Paladin |

## Install
Copy the addon folders you want into `World of Warcraft\_forever_\Interface\AddOns` and run `/reload`. Keep `MageSuite` if you want the hub window: it is where every addon has its settings page. You can leave all the folders in for every character, because an addon for another class does nothing on yours. In the game's AddOn list the suite shows as one entry, Addon Suite 3000, under User Interface, with the other addons indented below it.

## Window styles
The Addon Suite 3000 window comes in three styles: **First Class** (the default: an animated sunset drive scene behind glass panels), **Miami** (the neon synthwave look) and **Plain**. Switch with the "Window style" setting in the suite settings or with the small pill at the bottom right of the window. A change needs `/reload`. "Animate the background" switches the motion off.

## Commands
`/suite`, `/du`, `/mcam`, `/mlib`, `/mreg`, `/msf`, `/mg`, `/mi`, `/scrolls`, `/mt`, `/mport`, `/mw`, `/wd`, `/wst`, `/pseal`

One for each addon, in the order of the table (the first one opens the hub window). The page of an addon in the suite window lists everything it understands.

See [CHANGELOG.md](CHANGELOG.md) for what changed.

## Development
`python3 release.py build` stamps the versions, checks the changelog and builds the zips (`status` shows the versions, `set` and `bundle` change them). `art/make_media.py` turns the pictures in `art/export` into the game textures in `MageSuite/Media` (and writes `MageSuite/ThemeFCData.lua`). `tools/` has a simulation of the game's widget API that runs the real addon code, with previews and checks for the addons, and the scripts that draw the CurseForge gallery pictures, the demo videos and the YouTube thumbnails; see `tools/README.md`. None of these three goes into the CurseForge package.

## License
GPL-3.0, see `LICENSE`. Dungeon Upgrades uses loot data extracted from the DungeonMaster addon by MalkDev (GPL-3.0).

Not affiliated with or endorsed by Blizzard Entertainment.
