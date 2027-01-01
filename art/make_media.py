#!/usr/bin/env python3
"""First Class art -> WoW textures.

Reads the rendered art in art/export (PNG/JPG, 2 export px per logical px) and writes
  MageSuite/Media/fc_*.tga      32-bit uncompressed TGA, power-of-two sizes, colour bled into transparent areas
  MageSuite/ThemeFCData.lua     where each texture goes (window logical px, 780x600 window)
Run:  python3 art/make_media.py        (needs numpy, scipy, opencv-python and pillow)
"""
import os, json, math
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.special import erfc
import cv2

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # the repo folder
EXP = ROOT + '/art/export'
OUT = ROOT + '/MageSuite/Media'
os.makedirs(OUT, exist_ok=True)
M = json.load(open(EXP + '/meta.json'))
S = 2.0                       # export px per logical px
WIN_W, WIN_H = 780, 600
rng = np.random.default_rng(20261222)
DATA = {}                     # name -> (file, x, y, w, h, extra)
BYTES = {}


def pot(n):
    p = 1
    while p < n:
        p *= 2
    return p


def texsize(wl, hl, k=1.2, lo=16, hi=1024):
    return (min(hi, max(lo, pot(math.ceil(wl * k)))), min(hi, max(lo, pot(math.ceil(hl * k)))))


def load(path):
    im = Image.open(path)
    if im.mode == 'RGBA':
        a = np.asarray(im).astype(np.float32) / 255.0
    else:
        rgb = np.asarray(im.convert('RGB')).astype(np.float32) / 255.0
        a = np.concatenate([rgb, np.ones(rgb.shape[:2] + (1,), np.float32)], axis=2)
    return a


def premult(a):
    out = a.copy()
    out[..., :3] *= out[..., 3:4]
    return out


def resize(a, tw, th):
    h, w = a.shape[:2]
    interp = cv2.INTER_AREA if (tw <= w and th <= h) else cv2.INTER_LANCZOS4
    r = cv2.resize(a, (tw, th), interpolation=interp)
    return np.clip(r, 0, 1)


def finalize(pm):
    """premultiplied float RGBA -> straight uint8 RGBA, colour bled into transparent pixels."""
    a = pm[..., 3:4]
    rgb = np.where(a > 1e-4, pm[..., :3] / np.maximum(a, 1e-4), 0.0)
    rgb = np.clip(rgb, 0, 1)
    mask = a[..., 0] < 0.02
    if mask.any() and (~mask).any():
        idx = ndi.distance_transform_edt(mask, return_distances=False, return_indices=True)
        rgb = rgb[idx[0], idx[1]]
    out = np.concatenate([rgb, a], axis=2)
    return np.clip(np.rint(out * 255.0), 0, 255).astype(np.uint8)


def save_tga(name, arr8):
    h, w = arr8.shape[:2]
    assert pot(w) == w and pot(h) == h, (name, w, h)
    path = os.path.join(OUT, name + '.tga')
    Image.fromarray(arr8, 'RGBA').save(path, format='TGA')
    with open(path, 'rb') as f:
        hd = f.read(18)
    assert hd[2] == 2 and hd[16] == 32, (name, list(hd))      # uncompressed true colour, 32 bit
    BYTES[name] = os.path.getsize(path)
    return path


def sprite(name, src, rect, pad, k=1.2, additive=False, key=None, tex=None):
    """rect = logical (x, y, w, h) of the picture; the quad gets `pad` logical px of transparent margin on every side."""
    x, y, w, h = rect
    a = load(EXP + '/' + src)
    assert abs(a.shape[1] - w * S) <= 1.01 and abs(a.shape[0] - h * S) <= 1.01, (name, a.shape, rect)
    p = int(round(pad * S))
    if additive:
        canvas = np.pad(a, ((p, p), (p, p), (0, 0)), constant_values=0)
        canvas[..., 3] = 1.0
        pm = canvas
    else:
        canvas = np.pad(premult(a), ((p, p), (p, p), (0, 0)), constant_values=0)
        pm = canvas
    qw, qh = w + 2 * pad, h + 2 * pad
    tw, th = tex or texsize(qw, qh, k)
    r = resize(pm, tw, th)
    if additive:
        r[..., 3] = 1.0
        out = np.clip(np.rint(r * 255), 0, 255).astype(np.uint8)
        out[..., 3] = 255
    else:
        out = finalize(r)
    save_tga('fc_' + name, out)
    DATA[key or name] = ('fc_' + name, x - pad, y - pad, qw, qh, {})


def dither(f):
    n = (rng.random(f.shape) + rng.random(f.shape) - 1.0) * 0.9
    return np.clip(np.rint(f * 255.0 + n), 0, 255).astype(np.uint8)


# ------------------------------------------------------------------ background (two tiles)
bg = load(EXP + '/bg.jpg')[..., :3]


def bg_tile(name, y0, y1, tw, th):
    crop = bg[int(y0 * S):int(y1 * S)]
    r = resize(crop, tw, th)
    out = np.concatenate([dither(r), np.full((th, tw, 1), 255, np.uint8)], axis=2)
    save_tga('fc_' + name, out)
    DATA[name] = ('fc_' + name, 0, y0, WIN_W, y1 - y0, {})


bg_tile('bg_top', 0, 400, 1024, 512)
bg_tile('bg_bot', 384, 600, 1024, 256)

# ------------------------------------------------------------------ glass panels (blurred scene + tint, rounded corners)
blur = load(EXP + '/bg_blur.jpg')[..., :3]


def rr_sdf(w, h, r):
    """signed distance (px) to a rounded rectangle filling the whole w x h array (negative inside)."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    px = np.abs(xx + 0.5 - w / 2) - (w / 2 - r)
    py = np.abs(yy + 0.5 - h / 2) - (h / 2 - r)
    ax, ay = np.maximum(px, 0), np.maximum(py, 0)
    return np.sqrt(ax * ax + ay * ay) + np.minimum(np.maximum(px, py), 0) - r


def glass(name, rect, tw, th, src=None):
    x, y, w, h = rect
    crop = (blur if src is None else src)[int(y * S):int((y + h) * S), int(x * S):int((x + w) * S)].copy()
    H, W = crop.shape[:2]
    t = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    tint = np.array([70, 16, 96], np.float32) / 255 * (1 - t) + np.array([10, 2, 26], np.float32) / 255 * t
    ta = 0.22 * (1 - t) + 0.46 * t
    crop = crop * (1 - ta) + tint * ta
    sdf = rr_sdf(W, H, 8 * S)
    d = np.maximum(-sdf, 0) / S                                    # logical px from the edge, inside
    v = 0.10 * 0.5 * erfc(d / (13 * math.sqrt(2)))                 # inset 0 0 26px rgba(255,60,160,.10)
    pink = np.array([255, 60, 160], np.float32) / 255
    crop = crop * (1 - v[..., None]) + pink * v[..., None]
    top = (np.arange(H) < 2 * 1)[:, None, None].astype(np.float32) * 0.2           # inset 0 1px 0 rgba(255,255,255,.2)
    crop = crop * (1 - top) + top
    alpha = np.clip(0.5 - sdf, 0, 1)[..., None].astype(np.float32)
    pm = np.concatenate([crop * alpha, alpha], axis=2)
    r = resize(pm, tw, th)
    save_tga('fc_' + name, finalize(r))
    DATA[name] = ('fc_' + name, x, y, w, h, {})


glass('glass_l', (20, 66, 200, 322), 128, 256)
glass('glass_r', (230, 66, 530, 322), 512, 256)

# ------------------------------------------------------------------ art sprites
rays_src = load(EXP + '/rays.png')
a = rays_src.copy()
a[..., 3] = 1.0
rr = resize(a, 512, 512)
rr[..., 3] = 1.0
save_tga('fc_rays', np.clip(np.rint(rr * 255), 0, 255).astype(np.uint8))
DATA['rays'] = ('fc_rays', 40, 118, 700, 700, {})

# dashes: 8 frames stacked, each frame logical 780x69 -> 1024x64 texels
d = load(EXP + '/dashes.png')
fh = d.shape[0] // 8
sheet = np.zeros((512, 1024, 4), np.uint8)
for i in range(8):
    fr = resize(d[i * fh:(i + 1) * fh], 1024, 64)
    sheet[i * 64:(i + 1) * 64, :, :3] = np.clip(np.rint(fr[..., :3] * 255), 0, 255).astype(np.uint8)
sheet[..., 3] = 255
save_tga('fc_dashes', sheet)
DATA['dashes'] = ('fc_dashes', 0, 531, 780, 69, {'cols': 1, 'rows': 8, 'n': 8})

# scarf: 6 frames, cell texels 128x64 in a 256x256 sheet (2 columns x 4 rows)
sc = load(EXP + '/scarf.png')
fh = sc.shape[0] // 6
pad = 3
cellw, cellh = 99 + 2 * pad, 30.5 + 2 * pad
sheet = np.zeros((256, 256, 4), np.float32)
for i in range(6):
    fr = premult(sc[i * fh:(i + 1) * fh])
    fr = np.pad(fr, ((int(pad * S), int(pad * S)), (int(pad * S), int(pad * S)), (0, 0)))
    fr = resize(fr, 128, 64)
    c, r_ = i % 2, i // 2
    sheet[r_ * 64:(r_ + 1) * 64, c * 128:(c + 1) * 128] = fr
save_tga('fc_scarf', finalize(sheet))
DATA['scarf'] = ('fc_scarf', 221.5 - pad, 473.5 - pad, cellw, cellh, {'cols': 2, 'rows': 4, 'n': 6})

# the rest
def mrect(k):
    m = M[k]
    return (m['x'], m['y'], m['w'], m['h'])


sprite('palm_l_trunk', 'palm_l_trunk.png', mrect('palm_l_trunk'), 24)
sprite('palm_l_crown', 'palm_l_crown.png', mrect('palm_l_crown'), 24)
sprite('palm_r_trunk', 'palm_r_trunk.png', mrect('palm_r_trunk'), 24)
sprite('palm_r_crown', 'palm_r_crown.png', mrect('palm_r_crown'), 24)
sprite('palm_ml', 'palm_ml.png', mrect('palm_ml'), 14)
sprite('palm_mr', 'palm_mr.png', mrect('palm_mr'), 14)
sprite('car_back', 'car_back.png', mrect('car_back'), 0, tex=(512, 256))
sprite('car_front', 'car_front.png', mrect('car_front'), 0, tex=(512, 256))
sprite('mage', 'mage.png', mrect('mage'), 4, tex=(128, 128))
sprite('hat', 'hat.png', mrect('hat'), 8, tex=(128, 128))
sprite('sheep', 'sheep.png', mrect('sheep'), 6, tex=(128, 128))
sprite('tail_glow', 'tail_glow.png', mrect('tail_glow'), 0, additive=True, tex=(512, 128))
sprite('road_spill', 'road_spill.png', mrect('road_spill'), 0, additive=True, tex=(1024, 64))
sprite('star_glow', 'star_glow.png', mrect('star_glow'), 5, additive=True, tex=(64, 64))

# title: only the part inside the window (the picture starts 70 px above it)
t = load(EXP + '/title.png')
vis = t[int(70 * S):]                                              # logical y 0 .. 128
rt = resize(vis, 1024, 256)
rt[..., 3] = 1.0
out = np.clip(np.rint(rt * 255), 0, 255).astype(np.uint8)
save_tga('fc_title', out)
DATA['title'] = ('fc_title', 175.5, 0, 429, 128, {})

# ------------------------------------------------------------------ Dungeon Upgrades window (860 x 650, see art/du_layout.py)
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import du_layout as L

du_bg = load(EXP + '/du_bg.jpg')[..., :3]


def du_tile(name, y0, y1, tw, th):
    crop = du_bg[int(y0 * S):int(y1 * S)]
    r = resize(crop, tw, th)
    out = np.concatenate([dither(r), np.full((th, tw, 1), 255, np.uint8)], axis=2)
    save_tga('fc_' + name, out)
    DATA[name] = ('fc_' + name, 0, y0, L.W, y1 - y0, {})


# the table panel hides the middle of the picture, so the two tiles only need to be sharp at the top and the bottom
du_tile('du_bg_top', 0, 450, 1024, 512)
du_tile('du_bg_bot', 450, L.H, 1024, 256)
glass('du_glass', L.PANEL, 1024, 512, src=load(EXP + '/du_bg_blur.jpg')[..., :3])

dt = load(EXP + '/du_title.png')
rt = resize(dt, 1024, 256)
rt[..., 3] = 1.0
save_tga('fc_du_title', np.clip(np.rint(rt * 255), 0, 255).astype(np.uint8))
DATA['du_title'] = ('fc_du_title', (L.W - dt.shape[1] / S) / 2, 0, dt.shape[1] / S, dt.shape[0] / S, {})

# ------------------------------------------------------------------ Intellect (Mage Intel) window (300 x 204, see art/mi_layout.py)
import mi_layout as ML

mi_bg = load(EXP + '/mi_bg.jpg')[..., :3]


def mi_tile(name, y0, y1, tw, th):
    crop = mi_bg[int(y0 * S):int(y1 * S)]
    r = resize(crop, tw, th)
    out = np.concatenate([dither(r), np.full((th, tw, 1), 255, np.uint8)], axis=2)
    save_tga('fc_' + name, out)
    DATA[name] = ('fc_' + name, 0, y0, ML.W, y1 - y0, {})


# the glass panel hides the middle of the picture: the strips at the top (under the lettering) and at the bottom (the road scene) are sharp, the middle is not
mi_tile('mi_bg_top', 0, 56, 512, 128)
mi_tile('mi_bg_mid', 56, 148, 128, 64)             # (only the 12 px beside the panel can be seen: low resolution is enough)
mi_tile('mi_bg_bot', 148, ML.H, 512, 128)
glass('mi_glass', ML.PANEL, 512, 128, src=load(EXP + '/mi_bg_blur.jpg')[..., :3])

mt = load(EXP + '/mi_title.png')
rt = resize(mt, 512, 128)
rt[..., 3] = 1.0
save_tga('fc_mi_title', np.clip(np.rint(rt * 255), 0, 255).astype(np.uint8))
DATA['mi_title'] = ('fc_mi_title', (ML.W - mt.shape[1] / S) / 2, 0, mt.shape[1] / S, mt.shape[0] / S, {})

# ------------------------------------------------------------------ Mage Library window (860 x 650, the Dungeon Upgrades scene and glass table, see art/ml_art.py)
# only the neon sign is new; the bookcase and the book spines are textures of the MageLibrary addon (MageLibrary/Media)
mlt = load(EXP + '/ml_title.png')
rt = resize(mlt, 1024, 256)
rt[..., 3] = 1.0
save_tga('fc_ml_title', np.clip(np.rint(rt * 255), 0, 255).astype(np.uint8))
DATA['ml_title'] = ('fc_ml_title', (L.W - mlt.shape[1] / S) / 2, 0, mlt.shape[1] / S, mlt.shape[0] / S, {})

# ------------------------------------------------------------------ Mage Reagents window (860 x 650, the same scene and glass table, see art/mr_art.py)
mrt = load(EXP + '/mr_title.png')
rt = resize(mrt, 1024, 256)
rt[..., 3] = 1.0
save_tga('fc_mr_title', np.clip(np.rint(rt * 255), 0, 255).astype(np.uint8))
DATA['mr_title'] = ('fc_mr_title', (L.W - mrt.shape[1] / S) / 2, 0, mrt.shape[1] / S, mrt.shape[0] / S, {})

# ------------------------------------------------------------------ Mage Portals window (860 x 650, the same scene and glass table, see art/mp_art.py)
mpt = load(EXP + '/mp_title.png')
rt = resize(mpt, 1024, 256)
rt[..., 3] = 1.0
save_tga('fc_mp_title', np.clip(np.rint(rt * 255), 0, 255).astype(np.uint8))
DATA['mp_title'] = ('fc_mp_title', (L.W - mpt.shape[1] / S) / 2, 0, mpt.shape[1] / S, mpt.shape[0] / S, {})

# ------------------------------------------------------------------ Paladin Reagents window (860 x 650, the same scene and glass table, see art/pr_art.py)
prt = load(EXP + '/pr_title.png')
rt = resize(prt, 1024, 256)
rt[..., 3] = 1.0
save_tga('fc_pr_title', np.clip(np.rint(rt * 255), 0, 255).astype(np.uint8))
DATA['pr_title'] = ('fc_pr_title', (L.W - prt.shape[1] / S) / 2, 0, prt.shape[1] / S, prt.shape[0] / S, {})

# ------------------------------------------------------------------ UI primitives (64x64 unless noted)
SS = 8


def aa(fn, n=64):
    """coverage of fn(x, y) in texel space with SSxSS supersampling. fn gets arrays in texel coords."""
    ys, xs = np.mgrid[0:n * SS, 0:n * SS].astype(np.float32)
    xs = (xs + 0.5) / SS
    ys = (ys + 0.5) / SS
    cov = fn(xs, ys).astype(np.float32)
    return cov.reshape(n, SS, n, SS).mean(axis=(1, 3))


def white(alpha):
    h, w = alpha.shape
    out = np.zeros((h, w, 4), np.uint8)
    out[..., :3] = 255
    out[..., 3] = np.clip(np.rint(alpha * 255), 0, 255).astype(np.uint8)
    return out


def rad(xs, ys, n=64):
    return np.sqrt((xs - n / 2) ** 2 + (ys - n / 2) ** 2)


save_tga('fc_disc', white(aa(lambda x, y: rad(x, y) <= 32)))
save_tga('fc_ring_s', white(aa(lambda x, y: (rad(x, y) <= 32) & (rad(x, y) > 32 - 5.33))))      # 1 px at corner 6
save_tga('fc_ring_p', white(aa(lambda x, y: (rad(x, y) <= 32) & (rad(x, y) > 32 - 2.46))))      # 1 px at corner 13
save_tga('fc_diamond', white(aa(lambda x, y: (np.abs(x - 32) + np.abs(y - 32)) <= 31)))
# glow around a shape whose corner radius is a quarter of the piece (shape radius = 16 texels of 32).
# Same profile as a CSS box-shadow: erfc of the distance outside the shape, scaled so that the value at the edge is
# 1.0 (the Lua side multiplies by 0.5, which is what a blurred shadow has at the edge). Faded out before the border.
from scipy.special import erfc


def smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


yy0, xx0 = np.mgrid[0:64, 0:64].astype(np.float32)
dist = np.sqrt((xx0 + 0.5 - 32) ** 2 + (yy0 + 0.5 - 32) ** 2) - 16.0          # texels outside the shape
sigma = 8.0
gl = erfc(np.maximum(dist, 0) / (sigma * np.sqrt(2.0))) * (1 - smooth(dist, 7.0, 16.0))
gl = np.where(dist <= 0, 0.0, gl).astype(np.float32)
save_tga('fc_glow', white(np.clip(gl, 0, 1)))
# round soft blob for the drifting lights
yy, xx = np.mgrid[0:64, 0:64].astype(np.float32)
rb = np.sqrt((xx + 0.5 - 32) ** 2 + (yy + 0.5 - 32) ** 2) / 32.0
save_tga('fc_blob', white(np.clip(1 - rb / 0.99, 0, 1)))

# panel frame: 128x128, 2 texels per logical px. panel rectangle = texels 48..80 (corners radius 16 texels = 8 px)
N = 128
SSP = 4
ys, xs = np.mgrid[0:N * SSP, 0:N * SSP].astype(np.float32)
xs = (xs + 0.5) / SSP
ys = (ys + 0.5) / SSP
px = np.abs(xs - 64) - (16 - 16)
py = np.abs(ys - 64) - (16 - 16)
ax, ay = np.maximum(px, 0), np.maximum(py, 0)
sdf = np.sqrt(ax * ax + ay * ay) + np.minimum(np.maximum(px, py), 0) - 16     # rect of half size 16, radius 16
inside = (sdf <= 0).astype(np.float32)
ring = ((sdf <= 0) & (sdf > -2.0)).astype(np.float32)
ringc = ring.reshape(N, SSP, N, SSP).mean(axis=(1, 3))
dd = np.maximum(sdf, 0)
glow = erfc(dd / (22.0 * np.sqrt(2.0))) * (1 - smooth(dd, 24.0, 48.0)) * (sdf > 0)          # sigma 11 px = blur 22 px
glowc = glow.reshape(N, SSP, N, SSP).mean(axis=(1, 3))
save_tga('fc_panel_ring', white(ringc))
save_tga('fc_panel_glow', white(np.clip(glowc, 0, 1)))

# ------------------------------------------------------------------ Lua data
lines = ['-- generated by art/make_media.py. Do not edit by hand.',
         'MageSuite = MageSuite or {}',
         'MageSuite.FCData = {',
         '  media = "Interface\\\\AddOns\\\\MageSuite\\\\Media\\\\",']
for k, (f, x, y, w, h, ex) in DATA.items():
    e = ''.join(', %s = %s' % (a, b) for a, b in ex.items())
    lines.append('  %s = { file = "%s", x = %s, y = %s, w = %s, h = %s%s },' % (k, f, ('%g' % x), ('%g' % y), ('%g' % w), ('%g' % h), e))
lines.append('}')
open(ROOT + '/MageSuite/ThemeFCData.lua', 'w', newline='\n').write('\n'.join(lines) + '\n')

tot = sum(BYTES.values())
for k, v in sorted(BYTES.items(), key=lambda kv: -kv[1]):
    print('%-18s %8.1f KB' % (k, v / 1024))
print('total %.2f MB in %d files' % (tot / 1048576, len(BYTES)))
