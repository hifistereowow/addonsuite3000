"""Pictures for the Dungeon Upgrades window (First Class style): the scene, its blurred copy for the glass table and the
neon title.  Writes du_bg.jpg, du_bg_blur.jpg and du_title.png into art/export.

    python art/du_art.py [output folder]        (default: art/export)

Needs the packages and fonts of art/logo.py (see art/README.md).  Where things go in the window is in du_layout.py;
make_media.py turns the results into game textures."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from logo import *
import du_layout as L

K = 2                                    # export px per window px, like the rest of art/export


def scene():
    """sky, stars, sun, skyline with two neon towers and a short glossy road; the palms and the car come on top later"""
    cv = Cv(L.W * K, L.H * K, 1)
    hz = L.HZ * K
    pink, cyan = (1.0, 0.3, 0.65), (0.4, 0.95, 1.0)
    cols = {'pink': (pink, cyan), 'cyan': (cyan, pink)}
    towers = [(x * K, w * K, h * K) + cols[c] for (x, w, h, c) in L.TOWERS]
    sc = build_scene(cv, hz, (L.SUN[0] * K, L.SUN[1] * K), L.SUN[2] * K, (L.W / 2) * K, L.ROAD_HW * K, towers, 0.62 * K,
                     star_n=1100, lane_x=[], near_h=(38, 128), mid_h=(30, 82), far_h=(22, 56), gap=(40, 200))
    return to_display(cv, sc, vign=0.30)


def sprites(D):
    """palms and the convertible at the places the Lua side puts them (the hub art is 780 x 600, see du_layout.py)"""
    car_group(D, L.CAR_CX * K, L.CAR_TOP * K, L.CAR_K * K)
    for name, dx in (('palm_l_trunk', 0), ('palm_r_trunk', L.DX_RIGHT)):
        m = META[name]
        s = spr(name)
        s = cv2.resize(s, (s.shape[1], int(round(s.shape[0] * (m['h'] + L.DY_BOTTOM) / m['h']))), interpolation=cv2.INTER_CUBIC)
        place(D, s, (m['x'] + dx) * K, m['y'] * K, 1.0)             # the trunk is stretched down to the taller window
    for name, dx in (('palm_l_crown', 0), ('palm_r_crown', L.DX_RIGHT)):
        m = META[name]
        place(D, spr(name), (m['x'] + dx) * K, m['y'] * K, 1.0)
    return D


def neon_title(parts, size=92, padx=150, pady=120, sg=1.0):
    """a neon sign (tube, bright core, glow) for the text parts [(text, tube colour, core colour), ...]; same look as the main title.
    sg scales the glow (1 = the size of the main title's glow; smaller signs use a smaller number)"""
    font = ImageFont.truetype(FONT, size)
    widths = [font.getlength(t) for t, _, _ in parts]
    tw = int(sum(widths)) + 2 * padx
    th = int(size * 1.7) + 2 * pady
    tube = np.zeros((th, tw, 3), np.float32); core = np.zeros_like(tube); glow = np.zeros_like(tube)
    x = padx
    for (t, c_tube, c_core), wd in zip(parts, widths):
        im = Image.new('L', (tw, th), 0)
        ImageDraw.Draw(im).text((x, pady + size * 0.22), t, font=font, fill=255)
        m = np.asarray(im, np.float32) / 255.0
        x += wd
        tube += cv2.dilate(m, np.ones((3, 3), np.uint8), iterations=1)[..., None] * lin(c_tube)
        core += cv2.erode(m, np.ones((3, 3), np.uint8), iterations=1)[..., None] * lin(c_core)
        glow += m[..., None] * lin(c_tube)
    g = blur(glow, 5 * sg) * 1.5 + blur(glow, 14 * sg) * 1.3 + blur(glow, 40 * sg) * 1.0
    out = tonemap(tube * 1.3 + core * 2.2 + g, white=2.6, contrast=1.08)
    return np.clip((out - 0.045) / 0.955, 0, 1)


def jpg(path, rgb, quality):
    cv2.imwrite(path, (np.clip(rgb[..., ::-1], 0, 1) * 255 + .5).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, quality, cv2.IMWRITE_JPEG_OPTIMIZE, 1])


def main(outdir):
    os.makedirs(outdir, exist_ok=True)
    bg = scene()
    jpg(os.path.join(outdir, 'du_bg.jpg'), bg, 92)
    full = sprites(bg.copy())
    bl = srgb(blur(lin(full), 26))                                   # blur in linear light
    bl = dither(bl * 0.97, np.random.default_rng(5), 2.2)
    jpg(os.path.join(outdir, 'du_bg_blur.jpg'), bl, 90)
    # the sign picture starts 70 window px above the window; keep 128 px from the window top down
    t = neon_title([('Dungeon ', (1.0, 0.18, 0.62), (1.0, 0.82, 0.92)), ('Upgrades', (0.2, 0.9, 1.0), (0.85, 1.0, 1.0))])
    vis = t[70 * K:(70 + 128) * K]
    cv2.imwrite(os.path.join(outdir, 'du_title.png'), (np.clip(vis[..., ::-1], 0, 1) * 255 + .5).astype(np.uint8))
    print('du art', bg.shape, vis.shape, 'title logical width', vis.shape[1] / K)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'export'))
