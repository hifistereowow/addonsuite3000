"""Drawing helpers for the gallery pictures: the synthwave scene, neon lettering, frosted glass panels, text and bullet lists.

Uses the scene and sprites of art/ (see art/README.md; needs art/fonts/Yellowtail.ttf for the neon lettering) and the Inter font when it is installed.
Nothing here touches the game files.
"""
import os, sys, math, textwrap
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ART = ROOT + '/art'
CACHE = os.environ.get('GALLERY_CACHE', '/tmp/gallery_cache')
W, H = 1920, 1080

PINK, PINK_CORE = (1.0, 0.18, 0.62), (1.0, 0.82, 0.92)
CYAN, CYAN_CORE = (0.2, 0.9, 1.0), (0.85, 1.0, 1.0)
GOLD, GOLD_CORE = (1.0, 0.62, 0.12), (1.0, 0.93, 0.7)
VIOLET, VIOLET_CORE = (0.62, 0.35, 1.0), (0.92, 0.85, 1.0)
CLASS_COLORS = {'MAGE': (0.25, 0.78, 0.92), 'WARLOCK': (0.62, 0.55, 0.95), 'PALADIN': (0.96, 0.55, 0.73), 'ALL CLASSES': (1.0, 0.8, 0.35),
                'MAGE, PRIEST, WARLOCK': (0.4, 0.85, 0.95)}

_fonts = {}
INTER = '/usr/share/fonts/opentype/inter/'
FALLBACK = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'


def font(size, weight='SemiBold'):
    k = (round(size * 2), weight)
    if k not in _fonts:
        p = INTER + 'Inter-%s.otf' % weight
        _fonts[k] = ImageFont.truetype(p if os.path.exists(p) else FALLBACK, int(round(size)))
    return _fonts[k]


def art():
    """the modules of art/ (imported late: they need numpy/cv2/cairo and read the sprites)"""
    if ART not in sys.path:
        sys.path.insert(0, ART)
    import logo
    import du_art
    return logo, du_art


# ------------------------------------------------------------------------------------------------------------------ scene
def hero_scene():
    """the sun, the city and the road, full size (cached); returns float RGB 0..1 (1080 x 1920) and the layout numbers the hero picture needs"""
    os.makedirs(CACHE, exist_ok=True)
    p = CACHE + '/scene_v1.npy'
    if os.path.exists(p):
        return np.load(p)
    logo, _ = art()
    cv = logo.Cv(W, H, 1)
    towers = [(250, 60, 250, (1.0, 0.3, 0.65), (0.4, 0.95, 1.0)), (1610, 66, 270, (0.4, 0.95, 1.0), (1.0, 0.3, 0.65))]
    scene = logo.build_scene(cv, 700, (960, 640), 150, 960, 1450, towers, 1.15, star_n=900, gap=(80, 360))
    D = logo.to_display(cv, scene, vign=0.34)
    np.save(p, D.astype(np.float32))
    return D.astype(np.float32)


def hero_full():
    """the title picture's scene: the city and the road with rays, palms and the car with the mage and the sheep (cached; float RGB 1080 x 1920)"""
    p = CACHE + '/hero_full_v1.npy'
    if os.path.exists(p):
        return np.load(p)
    logo, _ = art()
    D = hero_scene().copy()
    k, dy = 1.5, 199                                   # (the banner's layout, scaled to this size and moved down)
    class _C:
        hf = H
    rays = logo.load_sprite('rays')
    R = np.zeros_like(D)
    sx, sy = 960, 640
    logo.place(R, rays, sx - 330 * k, sy - 330 * k, 660 * k / rays.shape[1], additive=True)
    R *= logo.mask_above(_C, 700)[..., None] * 0.80
    D = logo.screen(D, R)
    logo.place(D, logo.spr('palm_ml'), 258 * k, 222 * k + dy - 60, 0.60 * k / 2)
    logo.place(D, logo.spr('palm_mr'), 912 * k, 232 * k + dy - 60, 0.60 * k / 2)
    logo.car_group(D, 960, 254 * k + dy - 18, 1.12 * k)
    a = 0.72 * k / 2
    logo.place(D, logo.spr('palm_l_trunk'), -2 * k, 82 * k + dy, a)
    logo.place(D, logo.spr('palm_l_crown'), -6 * k, 0 * k + dy, a)
    logo.place(D, logo.spr('palm_r_trunk'), W - 78 * 0.72 * k + 2 * k, 82 * k + dy, a)
    logo.place(D, logo.spr('palm_r_crown'), W - 236.5 * 0.72 * k + 6 * k, 0 * k + dy, a)
    D = np.clip(D, 0, 1).astype(np.float32)
    np.save(p, D)
    return D


def feature_scene():
    """the same scene, blurred and dimmed: the quiet background behind a window or a panel (cached)"""
    p = CACHE + '/feature_v2.npy'
    if os.path.exists(p):
        return np.load(p)
    D = hero_scene()
    b = cv2.GaussianBlur(D, (0, 0), 9)
    b = cv2.GaussianBlur(b, (0, 0), 6)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    top = np.clip(1 - yy / H, 0, 1)[..., None]
    out = b * (0.66 + 0.14 * top)
    # a little more purple in the dark parts, and a vignette
    out = out * 0.95 + np.array([0.030, 0.010, 0.070], np.float32) * 0.9
    rr = np.sqrt(((xx / W - 0.5) / 0.62) ** 2 + ((yy / H - 0.52) / 0.62) ** 2)
    out *= (1 - 0.40 * np.clip((rr - 0.55) / 0.7, 0, 1))[..., None]
    out = np.clip(out, 0, 1).astype(np.float32)
    np.save(p, out)
    return out


def to_img(arr):
    return Image.fromarray(np.clip(arr * 255 + 0.5, 0, 255).astype(np.uint8)).convert('RGBA')


def from_img(img):
    return np.asarray(img.convert('RGB')).astype(np.float32) / 255.0


# ------------------------------------------------------------------------------------------------------------------ neon lettering
_neon_cache = {}


def neon(parts, size=150, sg=None):
    """a neon sign (see art/du_art.py) cropped to its lettering: float RGB on black, to be added to a picture with screen()"""
    key = (tuple((t, tuple(a), tuple(b)) for t, a, b in parts), size, sg)
    if key in _neon_cache:
        return _neon_cache[key]
    _, du = art()
    sgv = sg if sg is not None else max(0.8, size / 92.0)
    t = du.neon_title(parts, size=size, padx=int(size * 1.0), pady=int(size * 0.8), sg=sgv)
    lum = t.max(axis=2)
    ys, xs = np.where(lum > 0.05)
    m = int(size * 0.55)
    y0, y1 = max(0, ys.min() - m), min(t.shape[0], ys.max() + m)
    x0, x1 = max(0, xs.min() - m), min(t.shape[1], xs.max() + m)
    out = t[y0:y1, x0:x1].astype(np.float32)
    _neon_cache[key] = out
    return out


_boxes = {}


def neon_box(img, thr=0.55):
    """the box (x0, y0, x1, y1) of the bright lettering inside a neon picture (the glow around it is left out)"""
    k = id(img)
    if k not in _boxes:
        lum = img.max(axis=2)
        ys, xs = np.where(lum > thr)
        _boxes[k] = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
    return _boxes[k]


def screen(dst, src, x, y):
    """add `src` (float RGB, black = nothing) to `dst` with the screen blend at (x, y); clipped to the picture"""
    h, w = src.shape[:2]
    X0, Y0 = max(0, x), max(0, y)
    X1, Y1 = min(dst.shape[1], x + w), min(dst.shape[0], y + h)
    if X1 <= X0 or Y1 <= Y0:
        return dst
    s = src[Y0 - y:Y1 - y, X0 - x:X1 - x]
    d = dst[Y0:Y1, X0:X1]
    dst[Y0:Y1, X0:X1] = 1 - (1 - d) * (1 - np.clip(s, 0, 1))
    return dst


# ------------------------------------------------------------------------------------------------------------------ shapes
def rr_mask(w, h, r, ss=3):
    im = Image.new('L', (w * ss, h * ss), 0)
    ImageDraw.Draw(im).rounded_rectangle([0, 0, w * ss - 1, h * ss - 1], radius=r * ss, fill=255)
    return np.asarray(im.resize((w, h), Image.LANCZOS)).astype(np.float32) / 255.0


def over(dst, src, a, x, y):
    """composite float RGB `src` with alpha mask `a` (h x w) at (x, y)"""
    h, w = src.shape[:2]
    X0, Y0 = max(0, x), max(0, y)
    X1, Y1 = min(dst.shape[1], x + w), min(dst.shape[0], y + h)
    if X1 <= X0 or Y1 <= Y0:
        return dst
    s = src[Y0 - y:Y1 - y, X0 - x:X1 - x]
    al = a[Y0 - y:Y1 - y, X0 - x:X1 - x][..., None]
    d = dst[Y0:Y1, X0:X1]
    dst[Y0:Y1, X0:X1] = s * al + d * (1 - al)
    return dst


def shadow(dst, x, y, w, h, r, grow=10, dy=14, k=0.55, blur=22):
    pad = blur * 3
    m = np.zeros((h + 2 * pad, w + 2 * pad), np.float32)
    m[pad - grow:pad + h + grow, pad - grow:pad + w + grow] = 1
    m = cv2.GaussianBlur(m, (0, 0), blur) * k
    X, Y = x - pad, y - pad + dy
    over(dst, np.zeros((m.shape[0], m.shape[1], 3), np.float32), m, X, Y)


def border_gradient(w, h, c1, c2):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    t = np.clip((xx / max(w, 1) * 0.65 + yy / max(h, 1) * 0.35), 0, 1)[..., None]
    return np.array(c1, np.float32) * (1 - t) + np.array(c2, np.float32) * t


def glass(dst, x, y, w, h, r=26, tint=(0.035, 0.015, 0.10), alpha=0.66, blur=16, c1=(1.0, 0.3, 0.65), c2=(0.4, 0.95, 1.0), lw=3, glow=1.0):
    """a frosted panel: what lies under it is blurred and darkened, with a neon border (pink to cyan) and a soft glow"""
    shadow(dst, x, y, w, h, r)
    X0, Y0 = max(0, x), max(0, y)
    X1, Y1 = min(dst.shape[1], x + w), min(dst.shape[0], y + h)
    reg = dst[Y0:Y1, X0:X1].copy()
    reg = cv2.GaussianBlur(reg, (0, 0), blur) * (1 - alpha) + np.array(tint, np.float32) * alpha
    full = np.zeros((h, w, 3), np.float32)
    full[Y0 - y:Y1 - y, X0 - x:X1 - x] = reg
    m = rr_mask(w, h, r)
    over(dst, full, m, x, y)
    # border
    inner = np.zeros((h, w), np.float32)
    inner[lw:h - lw, lw:w - lw] = rr_mask(w - 2 * lw, h - 2 * lw, max(2, r - lw))
    ring = np.clip(m - inner, 0, 1)
    col = border_gradient(w, h, c1, c2)
    pad = 40
    gl = np.zeros((h + 2 * pad, w + 2 * pad, 3), np.float32)
    gl[pad:pad + h, pad:pad + w] = col * ring[..., None]
    g1 = cv2.GaussianBlur(gl, (0, 0), 6) * 1.1 * glow + cv2.GaussianBlur(gl, (0, 0), 16) * 0.8 * glow
    screen(dst, g1, x - pad, y - pad)
    over(dst, np.clip(col * 1.05 + 0.1, 0, 1), ring, x, y)
    return dst


def pill(dst, x, y, text, color, size=26, pad=(22, 10), weight='Bold', tracking=2.0, fill_alpha=0.30):
    """a small rounded label with a coloured outline; returns its width"""
    f = font(size, weight)
    tw = sum(f.getlength(ch) + tracking for ch in text) - tracking
    w, h = int(tw + 2 * pad[0]), int(size * 1.25 + 2 * pad[1])
    m = rr_mask(w, h, h // 2)
    inner = np.zeros((h, w), np.float32)
    inner[3:h - 3, 3:w - 3] = rr_mask(w - 6, h - 6, h // 2 - 3)
    ring = np.clip(m - inner, 0, 1)
    c = np.array(color, np.float32)
    fillc = np.zeros((h, w, 3), np.float32) + c * 0.22 + np.array([0.02, 0.01, 0.06], np.float32)
    over(dst, fillc, inner * fill_alpha * 2.6 if fill_alpha * 2.6 < 1 else inner, x, y)
    glw = np.zeros((h + 40, w + 40, 3), np.float32)
    glw[20:20 + h, 20:20 + w] = c * ring[..., None]
    screen(dst, cv2.GaussianBlur(glw, (0, 0), 6) * 0.9, x - 20, y - 20)
    over(dst, np.zeros((h, w, 3), np.float32) + np.clip(c * 1.1 + 0.08, 0, 1), ring, x, y)
    text_at(dst, x + pad[0], y + pad[1] + size * 0.02, text, size, weight, (1, 1, 1), tracking=tracking, shadow_k=0.6)
    return w


def text_at(dst, x, y, text, size, weight='SemiBold', color=(1, 1, 1), tracking=0.0, shadow_k=0.75, alpha=1.0, anchor='la', glow=None):
    """text drawn with a soft dark shadow (so it reads on any background); anchor 'la' = left/top, 'ma' = centre/top, 'ra' = right/top"""
    f = font(size, weight)
    if tracking:
        tw = sum(f.getlength(ch) + tracking for ch in text) - tracking
    else:
        tw = f.getlength(text)
    if anchor[0] == 'm':
        x = x - tw / 2
    elif anchor[0] == 'r':
        x = x - tw
    pad = int(size * 0.8) + 8
    w, h = int(tw) + 2 * pad, int(size * 1.5) + 2 * pad
    im = Image.new('L', (w, h), 0)
    d = ImageDraw.Draw(im)
    if tracking:
        cx = pad
        for ch in text:
            d.text((cx, pad), ch, font=f, fill=255)
            cx += f.getlength(ch) + tracking
    else:
        d.text((pad, pad), text, font=f, fill=255)
    m = np.asarray(im).astype(np.float32) / 255.0
    X, Y = int(round(x)) - pad, int(round(y)) - pad
    if shadow_k:
        sh = cv2.GaussianBlur(m, (0, 0), max(1.5, size * 0.07)) * shadow_k
        sh2 = np.roll(sh, int(max(1, size * 0.04)), axis=0)
        over(dst, np.zeros((h, w, 3), np.float32) + (0.01, 0.0, 0.04), np.clip(sh2 * 1.5, 0, 1), X, Y)
    if glow is not None:
        gl = np.zeros((h, w, 3), np.float32) + np.array(glow, np.float32)
        screen(dst, cv2.GaussianBlur(m, (0, 0), max(2.0, size * 0.18))[..., None] * gl * 0.9, X, Y)
    over(dst, np.zeros((h, w, 3), np.float32) + np.array(color, np.float32), m * alpha, X, Y)
    return tw


def text_width(text, size, weight='SemiBold', tracking=0.0):
    f = font(size, weight)
    return sum(f.getlength(ch) + tracking for ch in text) - tracking if tracking else f.getlength(text)


def wrap(text, size, weight, width):
    f = font(size, weight)
    words, lines, cur = text.split(' '), [], ''
    for w in words:
        t = (cur + ' ' + w) if cur else w
        if f.getlength(t) <= width or not cur:
            cur = t
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines


def diamond(dst, cx, cy, r, color):
    s = int(r * 4)
    im = Image.new('L', (s * 3, s * 3), 0)
    c = s * 3 // 2
    ImageDraw.Draw(im).polygon([(c, c - r * 3), (c + r * 3, c), (c, c + r * 3), (c - r * 3, c)], fill=255)
    m = np.asarray(im.resize((s, s), Image.LANCZOS)).astype(np.float32) / 255.0
    col = np.zeros((s, s, 3), np.float32) + np.array(color, np.float32)
    screen(dst, cv2.GaussianBlur(col * m[..., None], (0, 0), r * 0.9) * 1.4, int(cx - s / 2), int(cy - s / 2))
    over(dst, col, m, int(cx - s / 2), int(cy - s / 2))


def bullets(dst, x, y, width, items, size=29, gap=18, color=(0.90, 0.93, 1.0), mark=(0.35, 0.95, 1.0), weight='Medium', line=1.34):
    """a list of short points, each with a neon diamond; returns the y under the list"""
    ind = size * 1.15
    for it in items:
        lines = wrap(it, size, weight, width - ind)
        diamond(dst, x + size * 0.35, y + size * 0.74, size * 0.17, mark)
        for ln in lines:
            text_at(dst, x + ind, y, ln, size, weight, color, shadow_k=0.8)
            y += size * line
        y += gap
    return y


# ------------------------------------------------------------------------------------------------------------------ saving
def save_png(arr, path, optimize=True):
    im = Image.fromarray(np.clip(arr * 255 + 0.5, 0, 255).astype(np.uint8))
    im.save(path, optimize=optimize)       # (a plain PNG: no text chunks, no metadata)
    return os.path.getsize(path)


def save_jpg(arr, path, quality=93):
    im = Image.fromarray(np.clip(arr * 255 + 0.5, 0, 255).astype(np.uint8))
    im.save(path, quality=quality, subsampling=0, optimize=True)
    return os.path.getsize(path)
