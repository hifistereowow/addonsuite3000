#!/usr/bin/env python3
"""Pictures of the Mage Library window.

    python art/ml_art.py            writes
        art/export/ml_title.png               the neon "Mage Library" sign (make_media.py turns it into MageSuite/Media/fc_ml_title.tga)
        MageLibrary/Media/ml_case.tga         the bookcase: dark wood frame, stone corner blocks, five shelves
        MageLibrary/Media/ml_books.tga        book spines (tintable, grey) and their gold details, the bookmark ribbon
        MageLibrary/Media/ml_halo.tga         soft glow behind a book
        art/export/ml_preview.png             the case with all 40 spines on it (for looking at, not shipped)

Needs the packages of art/du_art.py.  The numbers in LAYOUT are the same ones MageLibrary.lua uses to put the books on the shelves.
"""
import os, sys, math
import numpy as np
import cv2
from scipy import ndimage as ndi
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
EXP = ROOT + '/art/export'
OUT = ROOT + '/MageLibrary/Media'
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(20261224)

# ---------------------------------------------------------------- layout (logical px of the window), shared with the Lua side
Z = 1.5                       # texels per logical px in the case picture
CASE_W, CASE_H = 336, 378     # the whole bookcase
FRAME = 14                    # thickness of the frame
ROWS, COLS = 5, 8
ROW_H = 70                    # one shelf: 60 px of room for the books and a 10 px plank
ROOM = 60
PLANK = 10
SLOT_W = 38                   # 8 slots x 38 = 304 = inner width
CORNER = 24                   # stone corner blocks


def rect(a, x0, y0, x1, y1):
    """texel box of a logical rectangle"""
    return int(round(x0 * Z)), int(round(y0 * Z)), int(round(x1 * Z)), int(round(y1 * Z))


def blend(dst, src_rgb, alpha):
    """dst (h, w, 3) float, src_rgb (h, w, 3) or colour, alpha (h, w) or number"""
    a = alpha[..., None] if isinstance(alpha, np.ndarray) else alpha
    dst[:] = dst * (1 - a) + np.asarray(src_rgb, np.float32) * a


def noise(h, w, sy, sx, amp):
    n = ndi.gaussian_filter(rng.standard_normal((h, w)).astype(np.float32), (sy, sx))
    n /= max(n.std(), 1e-6)
    return n * amp


def wood(h, w, base, vertical, contrast=0.12):
    """grain: streaks along the long side, a few knots of darker tone"""
    sy, sx = (28.0, 0.7) if vertical else (0.7, 28.0)
    g = noise(h, w, sy, sx, contrast) + noise(h, w, sy / 6 + 0.4, sx / 6 + 0.4, contrast * 0.35) + noise(h, w, 1.2, 1.2, 0.02)
    col = np.empty((h, w, 3), np.float32)
    for i in range(3):
        col[..., i] = base[i] * (1 + g)
    return np.clip(col, 0, 1)


def stone(h, w, base):
    g = noise(h, w, 1.1, 1.1, 0.07) + noise(h, w, 4, 4, 0.05)
    spec = (rng.random((h, w)) > 0.985).astype(np.float32) * 0.08
    col = np.empty((h, w, 3), np.float32)
    for i in range(3):
        col[..., i] = base[i] * (1 + g) + spec
    return np.clip(col, 0, 1)


def case_image():
    CW, CH = int(round(CASE_W * Z)), int(round(CASE_H * Z))
    img = np.zeros((CH, CW, 3), np.float32)
    # ---- back panel: deep violet, faint vertical boards, darker towards the frame and under every plank
    x0, y0, x1, y1 = rect(None, FRAME, FRAME, CASE_W - FRAME, CASE_H - FRAME)
    h, w = y1 - y0, x1 - x0
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    top, bot = np.array([0.135, 0.085, 0.215], np.float32), np.array([0.07, 0.04, 0.125], np.float32)
    back = top * (1 - t) + bot * t
    back = np.broadcast_to(back, (h, w, 3)).copy()
    back *= (1 + noise(h, w, 30, 0.8, 0.05) + noise(h, w, 1.0, 1.0, 0.02))[..., None]
    for k in range(1, 8):                                   # board seams
        sx = int(round(k * SLOT_W * Z))
        back[:, sx - 1:sx + 1] *= 0.72
        back[:, sx + 1:sx + 2] *= 1.06
    # soft light from the top, dark towards the frame
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    edge = np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy)) / Z
    back *= (0.62 + 0.38 * np.clip(edge / 16.0, 0, 1))[..., None]
    for r in range(ROWS):                                   # shade under the planks, and a little light above them
        py = int(round(((FRAME + r * ROW_H + ROOM) - FRAME) * Z))
        ph = int(round(PLANK * Z))
        for d in range(int(10 * Z)):
            yy_ = py + ph + d
            if yy_ < h:
                back[yy_] *= 1 - 0.38 * (1 - d / (10 * Z)) ** 1.5
        for d in range(int(14 * Z)):                        # the floor of the shelf above is dark: gentle shadow band near the plank top
            yy_ = py - d - 1
            if 0 <= yy_ < h:
                back[yy_] *= 1 - 0.10 * (1 - d / (14 * Z))
    img[y0:y1, x0:x1] = back

    # ---- planks
    for r in range(ROWS):
        ytop = FRAME + r * ROW_H + ROOM
        a, b, c, d = rect(None, FRAME, ytop, CASE_W - FRAME, ytop + PLANK)
        pw, ph = c - a, d - b
        pl = wood(ph, pw, (0.36, 0.215, 0.125), False, 0.10)
        tf = int(round(3 * Z))                                  # lit top face
        pl[:tf] = np.clip(pl[:tf] * 1.55 + 0.03, 0, 1)
        front = pl[tf:]
        grad = np.linspace(1.08, 0.62, front.shape[0], dtype=np.float32)[:, None, None]
        pl[tf:] = front * grad
        pl[tf:tf + 1] *= 0.55                                   # crease between top face and front
        pl[-1:] *= 0.55
        img[b:d, a:c] = pl

    # ---- frame
    def bar(x0_, y0_, x1_, y1_, vertical, light=1.0):
        a, b, c, d = rect(None, x0_, y0_, x1_, y1_)
        f = wood(d - b, c - a, (0.235, 0.135, 0.085), vertical, 0.11) * light
        img[b:d, a:c] = f
        return a, b, c, d
    L = bar(0, 0, FRAME, CASE_H, True)
    R = bar(CASE_W - FRAME, 0, CASE_W, CASE_H, True, 0.93)
    T = bar(FRAME, 0, CASE_W - FRAME, FRAME, False, 1.05)
    B = bar(FRAME, CASE_H - FRAME, CASE_W - FRAME, CASE_H, False, 0.9)
    # bevels: lit edge on the outer top/left, dark on bottom/right, the inside edge of the frame is shaded
    def line(x0_, y0_, x1_, y1_, rgb, a):
        p, q, r_, s = rect(None, x0_, y0_, x1_, y1_)
        s = max(s, q + 1); r_ = max(r_, p + 1)
        blend(img[q:s, p:r_], rgb, a)
    line(0, 0, CASE_W, 1, (1, 0.8, 0.6), 0.28)
    line(0, 0, 1, CASE_H, (1, 0.8, 0.6), 0.22)
    line(0, CASE_H - 1, CASE_W, CASE_H, (0, 0, 0), 0.55)
    line(CASE_W - 1, 0, CASE_W, CASE_H, (0, 0, 0), 0.5)
    line(FRAME - 1, FRAME, FRAME, CASE_H - FRAME, (0, 0, 0), 0.6)            # inner edges
    line(CASE_W - FRAME, FRAME, CASE_W - FRAME + 1, CASE_H - FRAME, (1, 0.8, 0.6), 0.16)
    line(FRAME, FRAME - 1, CASE_W - FRAME, FRAME, (0, 0, 0), 0.6)
    line(FRAME, CASE_H - FRAME, CASE_W - FRAME, CASE_H - FRAME + 1, (1, 0.8, 0.6), 0.16)
    # a groove along the top bar and the bottom bar
    line(FRAME, 5, CASE_W - FRAME, 6, (0, 0, 0), 0.35); line(FRAME, 6, CASE_W - FRAME, 7, (1, 0.8, 0.6), 0.12)
    line(FRAME, CASE_H - 7, CASE_W - FRAME, CASE_H - 6, (0, 0, 0), 0.35); line(FRAME, CASE_H - 6, CASE_W - FRAME, CASE_H - 5, (1, 0.8, 0.6), 0.12)
    # a thin neon rim inside the top of the case, like the window around it
    for i in range(int(7 * Z)):
        yy_ = int(round(FRAME * Z)) + i
        k = (1 - i / (7 * Z)) ** 2
        xa, xb = int(round(FRAME * Z)), int(round((CASE_W - FRAME) * Z))
        blend(img[yy_:yy_ + 1, xa:xb], (1.0, 0.31, 0.63), 0.20 * k)

    # ---- stone corner blocks
    for cx, cy in ((0, 0), (CASE_W - CORNER, 0), (0, CASE_H - CORNER), (CASE_W - CORNER, CASE_H - CORNER)):
        a, b, c, d = rect(None, cx, cy, cx + CORNER, cy + CORNER)
        st = stone(d - b, c - a, (0.43, 0.45, 0.56))
        yy, xx = np.mgrid[0:d - b, 0:c - a].astype(np.float32)
        bw = max(2, int(round(2.2 * Z)))
        lit = (xx < bw) | (yy < bw)                                    # bevel
        dark = (xx >= (c - a) - bw) | (yy >= (d - b) - bw)
        st[lit] = np.clip(st[lit] * 1.35 + 0.05, 0, 1)
        st[dark & ~lit] *= 0.55
        # carved inset square
        ins = int(round(6.5 * Z)); ine = (c - a) - ins
        inner = np.zeros_like(lit); inner[ins:ine, ins:ine] = True
        ring = inner & ~np.pad(inner[1:-1, 1:-1], 1)
        st[inner] *= 0.72
        tl = np.zeros_like(inner); tl[ins:ins + 2, ins:ine] = True; tl[ins:ine, ins:ins + 2] = True
        st[tl & inner] *= 0.62                                         # inside shade top-left
        br = np.zeros_like(inner); br[ine - 2:ine, ins:ine] = True; br[ins:ine, ine - 2:ine] = True
        st[br & inner] = np.clip(st[br & inner] * 1.45, 0, 1)         # light bottom-right inside
        img[b:d, a:c] = st
    return img


def save_tga(name, rgba8):
    h, w = rgba8.shape[:2]
    for n in (w, h):
        assert n & (n - 1) == 0, (name, w, h)
    path = os.path.join(OUT, name + '.tga')
    Image.fromarray(rgba8, 'RGBA').save(path, format='TGA')
    with open(path, 'rb') as f:
        hd = f.read(18)
    assert hd[2] == 2 and hd[16] == 32, (name, list(hd))
    return path


def u8(a):
    return np.clip(np.rint(a * 255), 0, 255).astype(np.uint8)


# ---------------------------------------------------------------- books
S = 2                                                         # texels per logical px in the atlas
CELL_W, CELL_H = 64, 128                                      # one book: 32 x 64 logical px
# (width, height) in logical px of the four spine designs, drawn bottom aligned in their cell
DESIGNS = [(28, 58), (30, 52), (24, 62), (29, 46)]


def spine(design):
    """-> (body, detail): body = grey spine (alpha), detail = gold lines / label (rgba), both CELL_H x CELL_W"""
    wl, hl = DESIGNS[design]
    w, h = wl * S, hl * S
    x0 = (CELL_W - w) // 2
    y0 = CELL_H - 4 - h
    body = np.zeros((CELL_H, CELL_W, 4), np.float32)
    det = np.zeros((CELL_H, CELL_W, 4), np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u = xx / (w - 1)
    # round the spine: light on the left, dark on the right, a bright streak near the left edge
    shade = 0.66 + 0.34 * np.cos((u - 0.30) * 2.0) - 0.10 * u
    streak = np.exp(-((u - 0.16) / 0.07) ** 2) * 0.16
    v = np.clip(shade + streak, 0.25, 1.0)
    v *= 1 + 0.045 * np.sin(yy * 0.9)[:, :] * 0                # (no ripple)
    v = v * (1 + noise(h, w, 0.6, 0.6, 0.025))
    # head and tail: darker caps
    cap = int(4.5 * S)
    v[:cap] *= 0.72; v[-cap:] *= 0.62
    v[cap - 1:cap] *= 0.8
    # bands: darker belts bordered by light lines
    def band(yc, th):
        a = int(yc - th / 2); b = int(yc + th / 2)
        v[a:b] *= 0.74
        v[a:a + 1] = np.clip(v[a:a + 1] * 1.22, 0, 1); v[b:b + 1] = np.clip(v[b:b + 1] * 1.22, 0, 1)
        return a, b
    bands = []
    if design == 0:
        bands = [band(cap + 9 * S, 3 * S), band(h - cap - 9 * S, 3 * S)]
    elif design == 1:
        bands = [band(cap + 4 * S, 2 * S), band(h - cap - 5 * S, 2 * S)]
    elif design == 2:
        bands = [band(h * 0.22, 2.4 * S), band(h * 0.5, 2.4 * S), band(h * 0.78, 2.4 * S)]
    else:
        bands = [band(cap + 6 * S, 2.5 * S)]
    # rounded top corners
    r = 3 * S
    alpha = np.ones((h, w), np.float32)
    for (cx, cy) in ((r, r), (w - 1 - r, r)):
        for j in range(r + 1):
            for i in range(w):
                pass
    cyy, cxx = np.mgrid[0:r, 0:r].astype(np.float32)
    corner = np.clip(r - np.sqrt((r - 0.5 - cxx) ** 2 + (r - 0.5 - cyy) ** 2) + 0.5, 0, 1)
    alpha[:r, :r] = np.minimum(alpha[:r, :r], corner)
    alpha[:r, w - r:] = np.minimum(alpha[:r, w - r:], corner[:, ::-1])
    # soft edge on the sides
    alpha[:, :1] *= 0.6; alpha[:, -1:] *= 0.6
    body[y0:y0 + h, x0:x0 + w, :3] = v[..., None]
    body[y0:y0 + h, x0:x0 + w, 3] = alpha
    # ---- gold details
    gold = np.array([1.0, 0.80, 0.38], np.float32)
    cream = np.array([0.98, 0.93, 0.78], np.float32)
    inkc = np.array([0.18, 0.1, 0.06], np.float32)

    def put(ya, yb, xa, xb, col, a):
        det[y0 + ya:y0 + yb, x0 + xa:x0 + xb, :3] = col
        det[y0 + ya:y0 + yb, x0 + xa:x0 + xb, 3] = np.maximum(det[y0 + ya:y0 + yb, x0 + xa:x0 + xb, 3], a)
    pad = int(2.5 * S)
    for a, b in bands:
        put(a + 1, a + 2 + 0, pad, w - pad, gold, 0.95)
        put(b - 1, b, pad, w - pad, gold, 0.95)
    if design == 1:                                             # label plate
        lw, lh = int(w * 0.62), int(15 * S)
        lx = (w - lw) // 2; ly = int(12 * S)
        put(ly, ly + lh, lx, lx + lw, cream, 0.95)
        put(ly, ly + 1, lx, lx + lw, gold, 1.0); put(ly + lh - 1, ly + lh, lx, lx + lw, gold, 1.0)
        for k in range(3):
            put(ly + 3 * S + k * 3 * S, ly + 3 * S + k * 3 * S + 2, lx + 3 * S, lx + lw - 3 * S - (k == 2) * 5 * S, inkc, 0.8)
    if design == 3:                                             # emblem: gold diamond with a dot
        cx, cy = w // 2, int(h * 0.52)
        for j in range(-7 * S, 7 * S + 1):
            for i in range(-7 * S, 7 * S + 1):
                d = (abs(i) + abs(j)) / S
                if 5.0 <= d <= 7.0:
                    det[y0 + cy + j, x0 + cx + i, :3] = gold; det[y0 + cy + j, x0 + cx + i, 3] = 0.95
                elif d < 2.0:
                    det[y0 + cy + j, x0 + cx + i, :3] = cream; det[y0 + cy + j, x0 + cx + i, 3] = 0.95
    if design == 0:                                             # two small studs between the belts
        for yc in (int(h * 0.42), int(h * 0.5), int(h * 0.58)):
            put(yc - 1, yc + 1, w // 2 - 2, w // 2 + 2, gold, 0.85)
    if design == 2:                                             # a thin gold line down the middle
        put(int(h * 0.30), int(h * 0.44), w // 2 - 1, w // 2 + 1, gold, 0.8)
        put(int(h * 0.58), int(h * 0.72), w // 2 - 1, w // 2 + 1, gold, 0.8)
    return body, det


def ribbon():
    """bookmark ribbon: 8 x 36 logical px with a V notch, hangs from the top of a spine (cell 64 x 128 texels, top aligned)"""
    cell = np.zeros((CELL_H, CELL_W, 4), np.float32)
    w, h = 9 * S, 38 * S
    x0, y0 = (CELL_W - w) // 2, 2 * S
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    notch = 7 * S
    a = np.ones((h, w), np.float32)
    mid = (w - 1) / 2
    for j in range(notch):
        cut = (1 - j / notch) * 0                                  # (V cut: from the bottom edge up to the middle)
    for i in range(w):
        dy = (1 - abs(i - mid) / mid) * notch                      # depth of the notch at column i
        yb = h - int(round(dy))
        a[yb:, i] = 0
    col = np.array([1.0, 0.76, 0.28], np.float32)
    shade = 0.78 + 0.22 * np.cos((xx / (w - 1) - 0.3) * 2.2)
    cell[y0:y0 + h, x0:x0 + w, :3] = (col[None, None, :] * shade[..., None]).clip(0, 1)
    cell[y0:y0 + h, x0:x0 + w, 3] = a
    cell[y0:y0 + h, x0:x0 + 1, 3] *= 0.6; cell[y0:y0 + h, x0 + w - 1:x0 + w, 3] *= 0.6
    return cell


def atlas():
    out = np.zeros((512, 256, 4), np.float32)
    for k in range(4):
        body, det = spine(k)
        out[0:CELL_H, k * CELL_W:(k + 1) * CELL_W] = body
        out[CELL_H:2 * CELL_H, k * CELL_W:(k + 1) * CELL_W] = det
    out[2 * CELL_H:3 * CELL_H, 0:CELL_W] = ribbon()
    # colour bleeds into the transparent texels so that filtering does not darken the edges
    rgb, a = out[..., :3].copy(), out[..., 3]
    mask = a < 0.02
    if mask.any() and (~mask).any():
        idx = ndi.distance_transform_edt(mask, return_distances=False, return_indices=True)
        rgb = rgb[idx[0], idx[1]]
    out[..., :3] = rgb
    return out


def halo():
    """a soft glow for a 32 x 64 logical book inside a 64 x 128 logical quad (2 texels per px: 128 x 256)"""
    w, h = 128, 256
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    # distance outside a rounded rectangle of 32 x 64 logical (64 x 128 texels) in the middle
    hw, hh, r = 32.0, 62.0, 10.0
    px = np.abs(xx + 0.5 - w / 2) - (hw - r)
    py = np.abs(yy + 0.5 - h / 2) - (hh - r)
    d = np.sqrt(np.maximum(px, 0) ** 2 + np.maximum(py, 0) ** 2) + np.minimum(np.maximum(px, py), 0) - r
    g = np.exp(-np.maximum(d, 0) / 12.0) * np.clip(1 - np.maximum(d, 0) / 62.0, 0, 1) ** 1.5
    g = np.where(d <= 0, 1.0, g)
    out = np.zeros((h, w, 4), np.float32)
    out[..., :3] = 1.0
    out[..., 3] = np.clip(g, 0, 1)
    return out


# ---------------------------------------------------------------- neon title
def title():
    from du_art import neon_title, K
    pink, cyan = (1.0, 0.18, 0.62), (0.2, 0.9, 1.0)
    t = neon_title([('Mage ', pink, (1.0, 0.82, 0.92)), ('Library', cyan, (0.85, 1.0, 1.0))])
    vis = t[70 * K:(70 + 128) * K]
    os.makedirs(EXP, exist_ok=True)
    cv2.imwrite(EXP + '/ml_title.png', (np.clip(vis[..., ::-1], 0, 1) * 255 + .5).astype(np.uint8))
    print('title', vis.shape, 'logical width', vis.shape[1] / K)


# ---------------------------------------------------------------- preview
PALETTE = [(0.25, 0.45, 0.95), (0.20, 0.70, 0.35), (0.15, 0.70, 0.72), (0.72, 0.16, 0.20), (0.72, 0.72, 0.22),
           (0.55, 0.30, 0.85), (0.90, 0.50, 0.15), (0.85, 0.25, 0.60)]


def preview(case, at, held=27):
    ch, cw = case.shape[:2]
    img = np.concatenate([case, np.ones((ch, cw, 1), np.float32)], axis=2)
    base = img[..., :3].copy()
    bg = np.full((ch + 40, cw + 40, 3), (0.1, 0.05, 0.2), np.float32)
    canvas = bg.copy(); canvas[20:20 + ch, 20:20 + cw] = base
    n = 0
    for r in range(ROWS):
        for c in range(COLS):
            dsg = (r * 3 + c * 5 + n) % 4
            col = np.array(PALETTE[(n * 3 + r) % len(PALETTE)], np.float32)
            body = at[0:CELL_H, dsg * CELL_W:(dsg + 1) * CELL_W]
            det = at[CELL_H:2 * CELL_H, dsg * CELL_W:(dsg + 1) * CELL_W]
            # quad: 32 x 64 logical, bottom on the plank top
            cx = (FRAME + c * SLOT_W + SLOT_W / 2) * Z
            ybot = (FRAME + r * ROW_H + ROOM) * Z
            qw, qh = int(32 * Z), int(64 * Z)
            xa, ya = int(round(cx - qw / 2)) + 20, int(round(ybot - qh)) + 20
            bd = cv2.resize(body, (qw, qh), interpolation=cv2.INTER_AREA)
            dt = cv2.resize(det, (qw, qh), interpolation=cv2.INTER_AREA)
            missing = n >= held
            for layer, tint, aa in ((bd, col * (0.78 if not missing else 1), 1.0), (dt, None, 1.0)):
                if missing and tint is None:
                    continue
                rgb = layer[..., :3] * (tint if tint is not None else 1)
                if missing:
                    rgb = layer[..., :3] * np.array([0.30, 0.34, 0.50], np.float32)
                al = layer[..., 3:4] * (0.38 if missing else 1.0)
                reg = canvas[ya:ya + qh, xa:xa + qw]
                reg[:] = reg * (1 - al) + rgb * al
            n += 1
    return canvas


def main():
    case = case_image()
    CW, CH = case.shape[1], case.shape[0]
    tex = np.zeros((1024, 512, 4), np.float32)
    tex[:CH, :CW, :3] = case
    tex[:CH, :CW, 3] = 1.0
    # transparent texels get the colour of the nearest opaque ones (no dark fringes when the picture is scaled)
    save_tga('ml_case', u8(tex))
    at = atlas()
    save_tga('ml_books', u8(at))
    save_tga('ml_halo', u8(halo()))
    pv = preview(case, at)
    cv2.imwrite(EXP + '/ml_preview.png', u8(pv[..., ::-1]))
    print('case texels', CW, CH, 'of 512 x 1024; texcoords right', CW / 512, 'bottom', CH / 1024)
    try:
        title()
    except Exception as e:                          # (the neon lettering needs the fonts of the logo scripts)
        print('title skipped:', e)


if __name__ == '__main__':
    main()
