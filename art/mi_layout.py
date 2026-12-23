"""Where things are in the Intellect (Mage Intel) window (window px, y down). Shared by mi_art.py (draws the pictures) and
make_media.py (writes where each picture goes). The Lua side has the same numbers in MageSuite/ThemeFC.lua (FC.MI, BuildMI)."""
W, H = 300, 210
PANEL = (12, 50, 276, 108)          # frosted glass behind the buff list: x, y, w, h  (bottom edge at y = 158)
HZ = 189                            # horizon of the road scene
SUN = (150, 176, 24)                # centre x, centre y, radius
CAR_K = 0.25                        # the convertible is the main window's, scaled down
CAR_CX = 150                        # centre x of the car
CAR_TOP = 175                       # y of the top edge of car_back (the main window has it at 475, centred on x = 390)
ROAD_HW = 232                       # half width of the road at the bottom of the window
PALM_K = H / 600.0                  # the palms of the main window (780 x 600) at this scale: as tall as the window
PALM_DX_RIGHT = W - 780 * PALM_K    # the right palms sit against the right edge
TOWERS = [(36, 9, 80, 'pink'), (256, 10, 88, 'cyan')]          # x, width, height (window px)
TITLE = (('Arcane ', 'pink'), ('Intellect', 'cyan'))
TITLE_SIZE = 58                     # font size in export px (2 per window px)
TITLE_TOP = 4                       # y (window px) of the top of the lettering box
