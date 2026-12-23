"""Pictures for the Intellect (Mage Intel) window (First Class style): the scene, its blurred copy for the glass panel and the
neon title.  Writes mi_bg.jpg, mi_bg_blur.jpg and mi_title.png into art/export.

    python art/mi_art.py [output folder]        (default: art/export)

Needs the packages and fonts of art/logo.py (see art/README.md).  Where things go in the window is in mi_layout.py;
make_media.py turns the results into game textures."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from logo import *
from du_art import neon_title, jpg
import mi_layout as L

K = 2                                    # export px per window px, like the rest of art/export
TITLE_CY = 22                            # window px: the lettering is centred on this line (the header line is at 43)
COL = {'pink': ((1.0, 0.18, 0.62), (1.0, 0.82, 0.92)), 'cyan': ((0.2, 0.9, 1.0), (0.85, 1.0, 1.0))}


def scene():
    """sky, stars, sun, skyline with two neon towers and a short glossy road; the palms and the car come on top later"""
    cv = Cv(L.W * K, L.H * K, 1)
    hz = L.HZ * K
    pink, cyan = (1.0, 0.3, 0.65), (0.4, 0.95, 1.0)
    cols = {'pink': (pink, cyan), 'cyan': (cyan, pink)}
    towers = [(x * K, w * K, h * K) + cols[c] for (x, w, h, c) in L.TOWERS]
    sc = build_scene(cv, hz, (L.SUN[0] * K, L.SUN[1] * K), L.SUN[2] * K, (L.W / 2) * K, L.ROAD_HW * K, towers, L.CAR_K * K,
                     star_n=170, lane_x=[], near_h=(38, 128), mid_h=(30, 82), far_h=(22, 56), gap=(40, 200))
    return to_display(cv, sc, vign=0.30)


def sprites(D):
    """palms and the convertible at the places the Lua side puts them (the main window art is 780 x 600, see mi_layout.py)"""
    car_group(D, L.CAR_CX * K, L.CAR_TOP * K, L.CAR_K * K)
    for name in ('palm_l_trunk', 'palm_l_crown', 'palm_r_trunk', 'palm_r_crown'):
        m = META[name]
        dx = L.PALM_DX_RIGHT if name.startswith('palm_r') else 0.0
        place(D, spr(name), (dx + m['x'] * L.PALM_K) * K, m['y'] * L.PALM_K * K, L.PALM_K)
    return D


def title():
    """the lettering, cut to 256 x 64 window px (512 x 128 here) with the lettering centred on TITLE_CY"""
    parts = [(txt,) + COL[c] for txt, c in L.TITLE]
    t = neon_title(parts, size=L.TITLE_SIZE, padx=140, pady=110, sg=L.TITLE_SIZE / 92.0)
    lum = t.max(axis=2)
    ys, xs = np.nonzero(lum > 0.8)                                   # the bright tubes
    cy, cx = (ys.min() + ys.max()) / 2.0, (xs.min() + xs.max()) / 2.0
    top, left = int(round(cy - TITLE_CY * K)), int(round(cx - 128 * K))
    assert top >= 0 and left >= 0 and left + 256 * K <= t.shape[1] and top + 64 * K <= t.shape[0], (top, left, t.shape)
    print('title lettering', (xs.max() - xs.min()) / K, 'x', (ys.max() - ys.min()) / K, 'window px')
    return t[top:top + 64 * K, left:left + 256 * K]


def main(outdir):
    os.makedirs(outdir, exist_ok=True)
    bg = scene()
    jpg(os.path.join(outdir, 'mi_bg.jpg'), bg, 92)
    full = sprites(bg.copy())
    bl = srgb(blur(lin(full), 14))                                   # blur in linear light
    y = (np.arange(bl.shape[0], dtype=np.float32) / K)[:, None, None]
    bl = bl * (1.0 - 0.30 * np.clip((y - L.PANEL[1]) / L.PANEL[3], 0, 1))      # darker towards the bottom: the sun glow sits behind the last text line
    bl = dither(bl * 0.97, np.random.default_rng(5), 2.2)
    jpg(os.path.join(outdir, 'mi_bg_blur.jpg'), bl, 90)
    vis = title()
    cv2.imwrite(os.path.join(outdir, 'mi_title.png'), (np.clip(vis[..., ::-1], 0, 1) * 255 + .5).astype(np.uint8))
    print('mi art', bg.shape, vis.shape)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'export'))
