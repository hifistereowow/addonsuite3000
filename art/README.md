# Art sources

The "First Class" window art and the project logo are drawn by scripts, not by hand.

| File | What it is |
|---|---|
| `export/` | the pre-rendered sprites of the scene (sky, palms, convertible, mage, sheep, neon title, ...) and `meta.json` with their positions in the 780x600 window |
| `make_media.py` | turns `export/` (including the `du_*`, `mi_*`, `ml_*`, `mr_*` and `mp_*` pictures) into the game textures `MageSuite/Media/fc_*.tga` and `MageSuite/ThemeFCData.lua` |
| `du_art.py`, `du_layout.py` | draw the extra pictures of the Dungeon Upgrades window (scene, blurred copy for the glass table, neon title) into `export/` (`du_*`); `du_layout.py` says where things go |
| `mi_art.py`, `mi_layout.py` | the same for the small Intellect (Mage Intel) window: scene, blurred copy for the glass panel and the neon "Arcane Intellect" sign into `export/` (`mi_*`); `mi_layout.py` says where things go |
| `ml_art.py` | draws the pictures of the Mage Library window: the bookcase, the four spine designs with their gold details, the bookmark ribbon and the glow into `MageLibrary/Media` (`ml_*.tga`), and the neon "Mage Library" sign into `export/` (`ml_title.png`, turned into a game texture by `make_media.py`); the window itself reuses the scene and glass table of the Dungeon Upgrades window |
| `mr_art.py` | draws the neon "Mage Reagents" sign of the Mage Reagents window into `export/` (`mr_title.png`, turned into a game texture by `make_media.py`); the window itself reuses the scene and glass table of the Dungeon Upgrades window |
| `pr_art.py` | the same for the Paladin Reagents window: draws the neon "Paladin Reagents" sign into `export/` (`pr_title.png`, turned into a game texture by `make_media.py`) |
| `mp_art.py` | draws the neon "Mage Portals" sign of the Mage Portals window into `export/` (`mp_title.png`, turned into a game texture by `make_media.py`); the window itself reuses the scene and glass table of the Dungeon Upgrades window |
| `logo.py`, `logolib.py`, `lib.py` | draw the project logo (`assets/logo-*.png`) and the README banner (`assets/readme-banner*.png`) from the same sprites |
| `fonts/` | not stored in the repo, see below |

Needs Python 3 with numpy, scipy, opencv-python, pillow and cairocffi (the cairo library must be installed).

```
python art/du_art.py            # extra pictures of the Dungeon Upgrades window (needs the logo fonts below)
python art/mi_art.py            # extra pictures of the Intellect window (same fonts)
python art/ml_art.py            # bookcase, spines and neon sign of the Mage Library window (same fonts)
python art/mr_art.py            # neon sign of the Mage Reagents window (same fonts)
python art/pr_art.py            # neon sign of the Paladin Reagents window (same fonts)
python art/mp_art.py            # neon sign of the Mage Portals window (same fonts)
python art/make_media.py        # game textures
python art/logo.py              # logo and banner, written to assets/
```

Fonts for the logo: put `Yellowtail.ttf` (Google Fonts, Apache 2.0) into `art/fonts/` for the neon lettering. The tagline in the banner uses `Inter-SemiBold.otf` if it is in `art/fonts/` or installed, otherwise a bold system sans.
