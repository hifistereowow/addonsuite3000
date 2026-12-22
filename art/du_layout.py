"""Where things are in the Dungeon Upgrades window (window px, y down). Shared by du_art.py (draws the pictures) and
make_media.py (writes where each picture goes). The Lua side has the same numbers in MageSuite/ThemeFC.lua (FC.DU, BuildDU)."""
W, H = 860, 650
PANEL = (16, 66, 828, 448)          # frosted glass behind the table: x, y, w, h  (bottom edge at y = 514)
HZ = 601                            # horizon of the road scene
SUN = (430, 566, 56)                # centre x, centre y, radius
CAR_K = 0.62                        # the convertible is the main window's, scaled down
CAR_CX = 430                        # centre x of the car
CAR_TOP = 566                       # y of the top edge of car_back (the main window has it at 475, centred on x = 390)
ROAD_HW = 616                       # half width of the road at the bottom of the window
DX_RIGHT = W - 780                  # the main window art is 780 x 600: the right palms move right, the trunks reach further down
DY_BOTTOM = H - 600
TOWERS = [(104, 34, 250, 'pink'), (722, 36, 270, 'cyan')]      # x, width, height (window px)
