"""Building blocks for the First Class logo / banner.

Everything is drawn in "final pixels" (the size of the exported image) and
supersampled by `ss`.  The scene is built in linear light like the window
art (see bg.py / bg2.py) and tone mapped once; the pre-baked sprites from
art/export are composited afterwards in display space, exactly like the game does.
"""
import os, sys, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lib import *                      # np, cv2, cairo, ndimage, hexc, lin, srgb, smoothstep, blur, to_lin, over, tonemap, dither, fbm, ...
from PIL import Image, ImageDraw, ImageFont

EXP = os.path.join(HERE, 'export') + os.sep
# Yellowtail (Google Fonts, Apache 2.0) is not stored in the repo: put Yellowtail.ttf into art/fonts/
FONT = os.path.join(HERE, 'fonts', 'Yellowtail.ttf')


def find_font(*names):
    """first existing font file: art/fonts/<name>, then a few common system folders"""
    for n in names:
        for d in (os.path.join(HERE, 'fonts'), '/usr/share/fonts/opentype/inter', '/usr/share/fonts/truetype/dejavu',
                  'C:/Windows/Fonts', '/Library/Fonts', '/System/Library/Fonts/Supplemental'):
            p = os.path.join(d, n)
            if os.path.exists(p):
                return p
    return None


TAGLINE_FONT = find_font('Inter-SemiBold.otf', 'seguisb.ttf', 'arialbd.ttf', 'Arial Bold.ttf', 'DejaVuSans-Bold.ttf')


class Cv:
    def __init__(self, wf, hf, ss=2):
        self.wf, self.hf, self.ss = wf, hf, ss
        self.pw, self.ph = wf * ss, hf * ss
        xs = (np.arange(self.pw, dtype=np.float32) + 0.5) / ss
        ys = (np.arange(self.ph, dtype=np.float32) + 0.5) / ss
        self.xx, self.yy = np.meshgrid(xs, ys)

    def layer(self, draw):                    # premultiplied sRGB RGBA
        return cairo_layer(draw, self.pw, self.ph, self.ss)

    def llayer(self, draw):                   # premultiplied linear RGBA
        return to_lin(self.layer(draw))

    def down(self, img):                      # supersampled -> final size
        return cv2.resize(img, (self.wf, self.hf), interpolation=cv2.INTER_AREA)


# ------------------------------------------------------------------ sky
SKY_STOPS = [(0, '#05021a'), (0.169, '#0b0530'), (0.376, '#1c0a4a'), (0.564, '#44136a'), (0.714, '#80207a'),
             (0.827, '#de4680'), (0.921, '#ff7a60'), (1.0, '#ffbe6e'), (1.4, '#ffbe6e')]


def sky(cv, hz, stops=SKY_STOPS):
    f = cv.yy[:, 0] / hz
    cols = np.stack([np.interp(f, [s[0] for s in stops], [hexc(s[1])[c] for s in stops]) for c in range(3)], -1)
    return lin(np.repeat(cols[:, None, :], cv.pw, 1)).astype(np.float32)


def stars(cv, hz, n=900, ymax=0.62, seed=5, size=1.0, box=None):
    ymax_px = ymax * hz

    def draw(ctx):
        r = np.random.default_rng(seed)
        for i in range(n):
            x = r.random() * cv.wf
            y = ymax_px * r.random() ** 1.7
            b = (0.12 + 0.88 * r.random() ** 3.5) * np.clip(1 - y / (ymax_px * 0.97), 0, 1) ** 1.2
            rad = (0.30 + 0.55 * r.random() ** 3) * size
            tint = [(1, 1, 1), (0.8, 0.88, 1), (1, 0.92, 0.8)][r.integers(0, 3)]
            ctx.set_source_rgba(tint[0], tint[1], tint[2], b)
            ctx.arc(x, y, rad, 0, 6.2832)
            ctx.fill()
        for i in range(12):
            x = r.random() * cv.wf
            y = (0.05 + 0.45 * r.random()) * ymax_px
            ctx.set_source_rgba(1, 0.97, 0.9, 0.9)
            ctx.arc(x, y, 1.0 * size, 0, 6.2832)
            ctx.fill()
            ctx.set_line_width(0.6 * size)
            for dx, dy in ((6 * size, 0), (0, 6 * size)):
                g = cairo.LinearGradient(x - dx, y - dy, x + dx, y + dy)
                g.add_color_stop_rgba(0, 1, 1, 1, 0)
                g.add_color_stop_rgba(0.5, 1, 1, 1, 0.8)
                g.add_color_stop_rgba(1, 1, 1, 1, 0)
                ctx.set_source(g)
                ctx.move_to(x - dx, y - dy)
                ctx.line_to(x + dx, y + dy)
                ctx.stroke()
    return cv.llayer(draw)[..., :3]


# ------------------------------------------------------------------ sun + clouds + haze
SUN_STOPS = [(0, '#fff6d2'), (0.30, '#ffd678'), (0.58, '#ff9a52'), (0.82, '#ff5c80'), (1.0, '#e0309a')]
SLITS = [(0.60, 1.6), (0.68, 2.4), (0.75, 3.2), (0.82, 4.2), (0.89, 5.4)]      # (v, thickness at r = 92)


def sun(cv, hz, cx, cy, r, glow_gain=1.0, glow_scale=1.0):
    """returns (rgb to add, disc alpha, disc rgb)"""
    k = r / 92.0
    xx, yy = cv.xx, cv.yy
    d = np.sqrt(((xx - cx) * 0.55) ** 2 + (yy - cy) ** 2)
    kg = k * glow_scale
    glow = (0.22 * np.exp(-(d / (175 * kg)) ** 1.5))[..., None] * lin((0.75, 0.16, 0.55)) \
        + (0.80 * np.exp(-(d / (120 * kg)) ** 1.1))[..., None] * lin((1.0, 0.60, 0.34)) \
        + (1.30 * np.exp(-(d / (56 * kg)) ** 1.4))[..., None] * lin((1.0, 0.86, 0.6))
    glow = (glow * glow_gain).astype(np.float32)
    dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    a_disc = np.clip((r - dist) * cv.ss + 0.5, 0, 1)
    v = np.clip((yy - (cy - r)) / (2 * r), 0, 1)
    pos = [c[0] for c in SUN_STOPS]
    sun_rgb = lin(np.stack([np.interp(v, pos, [hexc(c[1])[j] for c in SUN_STOPS]) for j in range(3)], -1)) * 2.1
    for vv, th in SLITS:
        yc = cy - r + vv * 2 * r
        a_disc = a_disc * (1 - np.clip((th * k / 2 - np.abs(yy - yc)) * cv.ss + 0.5, 0, 1))
    return glow, a_disc.astype(np.float32), sun_rgb.astype(np.float32)


def clouds(cv, hz, cx, k, seed=7, band=(150, 300, 508, 531), weight=0.88):
    """back-lit cloud bands in the style of bg.py.  `k` = scale from the 780x600 window (hz/532)"""
    rng = np.random.default_rng(seed)
    sub = 2                                    # compute at half resolution
    ph, pw = cv.ph // sub, cv.pw // sub
    xs = (np.arange(pw, dtype=np.float32) + 0.5) * sub / cv.ss
    ys = (np.arange(ph, dtype=np.float32) + 0.5) * sub / cv.ss
    xx, yy = np.meshgrid(xs, ys)
    xb = 390 + (xx - cx) / k
    yb = yy / k                                 # window coordinates (horizon = 532)
    den = (562.0 - yb).clip(26, None)
    X = (xb - 390) / den * 300.0 + 40
    Z = 9000.0 / den
    n1 = fbm((X * 0.00135, Z * 0.12), rng, octaves=5, base=(1.0, 1.0), persistence=0.55)
    cover = fbm((X * 0.0004, Z * 0.02 + 9.0), rng, octaves=2, base=(1.0, 1.0), persistence=0.5)
    bd = smoothstep(band[0], band[1], yb) * (1 - smoothstep(band[2], band[3], yb))
    dens = np.clip(smoothstep(0.43, 0.56, n1 + (cover - 0.5) * 0.6) * bd, 0, 1).astype(np.float32)
    dsm = cv2.GaussianBlur(dens, (0, 0), 1.2 / sub * cv.ss * 0.6)
    under = np.clip(np.roll(dsm, int(4 * k), axis=0) - np.roll(dsm, -int(4 * k), axis=0), 0, 1)
    rim = np.clip(dsm - cv2.GaussianBlur(dsm, (0, 0), 3.0 / sub * cv.ss * 0.6), 0, 1) * 5
    near_sun = np.exp(-(np.abs(xb - 390) / 300) ** 1.2)
    horizon_k = smoothstep(260, 520, yb)
    body = lin(hexc('#2a1052')) * (1 - horizon_k[..., None]) + lin(hexc('#8a2a7c')) * horizon_k[..., None]
    lit = lin(hexc('#ff9a58')) * (1.2 * under * (0.35 + near_sun) * horizon_k)[..., None] * 2.2
    lit += lin(hexc('#ffc878')) * (rim * near_sun * horizon_k)[..., None] * 1.4
    ca = (dsm * weight)[..., None]
    rgb = (body * 0.9 + lit) * ca
    rgb = cv2.resize(rgb.astype(np.float32), (cv.pw, cv.ph), interpolation=cv2.INTER_CUBIC)
    a = cv2.resize(ca[..., 0].astype(np.float32), (cv.pw, cv.ph), interpolation=cv2.INTER_CUBIC)[..., None]
    return np.concatenate([rgb, a], -1)


# ------------------------------------------------------------------ skyline
WINC = [(1.0, 0.72, 0.36), (1.0, 0.86, 0.62), (1.0, 0.45, 0.68), (0.45, 0.9, 0.95), (1.0, 0.78, 0.45)]
WINW = [0.42, 0.30, 0.12, 0.06, 0.10]


def make_buildings(seed, xmin, xmax, wmin, wmax, hmin, hmax, cx, gap=(40, 200)):
    r = np.random.default_rng(seed)
    x = xmin
    out = []
    while x < xmax:
        w = r.uniform(wmin, wmax)
        c = x + w / 2
        k = 0.16 + 0.84 * float(smoothstep(gap[0], gap[1], abs(c - cx)))
        h = r.uniform(hmin, hmax) * k
        if r.random() < 0.14:
            h *= 1.35
        kind = r.choice(['flat', 'step', 'spire', 'slant', 'tank', 'crown'], p=[.28, .24, .14, .12, .10, .12])
        out.append(dict(x=x, w=w, h=max(h, 8), kind=kind, seed=int(r.integers(1e9))))
        x += w + r.uniform(-1.5, 4) * (wmin / 14.0)
    return out


def skyline_layer(cv, blds, base, cx, col_top, col_base, win_gain, win_alpha, rim_gain, u=1.0):
    """u = overall size factor relative to the 780 px window art (line widths, window size ...)"""
    def sil(ctx):
        for b in blds:
            x, w, h = b['x'], b['w'], b['h']
            top = base - h
            g = cairo.LinearGradient(0, top, 0, base)
            g.add_color_stop_rgb(0, *col_top)
            g.add_color_stop_rgb(1, *col_base)
            ctx.set_source(g)
            k = b['kind']
            ctx.rectangle(x, top, w, h + 2)
            ctx.fill()
            if k == 'step':
                ctx.rectangle(x + w * 0.18, top - h * 0.12, w * 0.64, h * 0.12 + 1); ctx.fill()
                ctx.rectangle(x + w * 0.36, top - h * 0.2, w * 0.28, h * 0.08 + 1); ctx.fill()
            elif k == 'spire':
                ctx.move_to(x + w * 0.35, top + 1); ctx.line_to(x + w * 0.5, top - h * 0.28); ctx.line_to(x + w * 0.65, top + 1); ctx.fill()
                ctx.set_line_width(0.8 * u); ctx.move_to(x + w * 0.5, top - h * 0.28); ctx.line_to(x + w * 0.5, top - h * 0.42); ctx.stroke()
            elif k == 'slant':
                ctx.move_to(x, top + 1); ctx.line_to(x + w, top + 1); ctx.line_to(x + w, top - h * 0.12); ctx.close_path(); ctx.fill()
            elif k == 'tank':
                ctx.rectangle(x + w * 0.2, top - h * 0.1, w * 0.3, h * 0.1 + 1); ctx.fill()
                ctx.move_to(x + w * 0.17, top - h * 0.1); ctx.line_to(x + w * 0.35, top - h * 0.17); ctx.line_to(x + w * 0.53, top - h * 0.1); ctx.fill()
                ctx.rectangle(x + w * 0.64, top - h * 0.06, 1.2 * u, h * 0.06 + 1); ctx.fill()
                ctx.rectangle(x + w * 0.74, top - h * 0.14, 1.2 * u, h * 0.14 + 1); ctx.fill()
            elif k == 'crown':
                ctx.rectangle(x - 1 * u, top - 2 * u, w + 2 * u, 3 * u); ctx.fill()
                ctx.rectangle(x + w * 0.1, top - 5 * u, w * 0.8, 3.5 * u); ctx.fill()
            ctx.set_source(g)

    def rim(ctx):
        for b in blds:
            x, w, h = b['x'], b['w'], b['h']
            top = base - h
            cxm = x + w / 2
            a = rim_gain * (0.15 + 0.85 * math.exp(-abs(cxm - cx) / (190 * u)))
            if a < 0.02:
                continue
            ctx.set_source_rgba(1.0, 0.68, 0.40, min(1, a)); ctx.set_line_width(0.9 * u)
            ctx.move_to(x, top + 0.4 * u); ctx.line_to(x + w, top + 0.4 * u); ctx.stroke()
            side_x = x + w if cxm < cx else x
            ctx.set_source_rgba(1.0, 0.55, 0.34, min(1, a * 0.7)); ctx.set_line_width(0.8 * u)
            ctx.move_to(side_x, top); ctx.line_to(side_x, base); ctx.stroke()

    def windows(ctx):
        for b in blds:
            x, w, h = b['x'], b['w'], b['h']
            top = base - h
            rr = np.random.default_rng(b['seed'] + 1)
            cols = max(1, int((w - 5 * u) / (4.4 * u)))
            rows = max(1, int((h - 8 * u) / (6.2 * u)))
            plit = rr.uniform(0.10, 0.55)
            rowbias = rr.random(rows) < 0.4
            for ri in range(rows):
                for ci in range(cols):
                    p = plit * (1.6 if rowbias[ri] else 0.7)
                    if rr.random() > p:
                        continue
                    c = WINC[rr.choice(len(WINC), p=WINW)]
                    al = rr.choice([0.45, 0.7, 1.0]) * win_alpha
                    ctx.set_source_rgba(c[0], c[1], c[2], al)
                    wx = x + 2.4 * u + ci * (w - 5 * u) / cols
                    wy = top + 5 * u + ri * 6.2 * u
                    ctx.rectangle(wx, wy, 2.0 * u, 3.0 * u)
                    ctx.fill()
    return cv.layer(sil), cv.layer(rim), cv.layer(windows)


def towers_layer(cv, specs, base, u=1.0):
    """specs: (x, w, h, c1, c2)"""
    def draw(ctx):
        for (tx, tw, th, c1, c2) in specs:
            g = cairo.LinearGradient(0, base - th, 0, base)
            g.add_color_stop_rgb(0, 0.05, 0.02, 0.13); g.add_color_stop_rgb(1, 0.14, 0.05, 0.2)
            ctx.set_source(g)
            steps = [(0, 1.0, 0.62), (0.62, 0.78, 0.2), (0.82, 0.55, 0.1), (0.92, 0.3, 0.08)]
            for y0, wf, hf in steps:
                ww = tw * wf
                ctx.rectangle(tx + (tw - ww) / 2, base - th * (y0 + hf), ww, th * hf + 1); ctx.fill()
            ctx.rectangle(tx + tw / 2 - 0.7 * u, base - th * 1.16, 1.4 * u, th * 0.16); ctx.fill()
            ctx.set_line_width(1.1 * u); ctx.set_source_rgba(c1[0], c1[1], c1[2], 1)
            for kk in (0.18, 0.82):
                ctx.move_to(tx + tw * kk, base - th * 0.62); ctx.line_to(tx + tw * kk, base); ctx.stroke()
            ctx.set_source_rgba(c2[0], c2[1], c2[2], 1)
            for y0, wf, hf in steps[1:]:
                ww = tw * wf
                ctx.rectangle(tx + (tw - ww) / 2, base - th * (y0 + hf), ww, th * hf); ctx.stroke()
            ctx.set_source_rgba(1, 0.2, 0.25, 1); ctx.arc(tx + tw / 2, base - th * 1.16, 1.6 * u, 0, 6.2832); ctx.fill()
    return cv.llayer(draw)


# ------------------------------------------------------------------ neon lettering
def text_mask(cv, text, size, x, baseline, font=FONT, anchor='ls', tracking=0.0):
    """glyph mask at device resolution.  size / x / baseline in final px"""
    f = ImageFont.truetype(font, int(round(size * cv.ss)))
    im = Image.new('L', (cv.pw, cv.ph), 0)
    d = ImageDraw.Draw(im)
    if tracking:
        # manual letter spacing
        xx_ = x * cv.ss
        total = sum(f.getlength(ch) + tracking * cv.ss for ch in text) - tracking * cv.ss
        if anchor[0] == 'm':
            xx_ -= total / 2
        for ch in text:
            d.text((xx_, baseline * cv.ss), ch, font=f, fill=255, anchor='l' + anchor[1])
            xx_ += f.getlength(ch) + tracking * cv.ss
    else:
        d.text((x * cv.ss, baseline * cv.ss), text, font=f, fill=255, anchor=anchor)
    return np.asarray(im, np.float32) / 255.0


def neon(cv, mask, c_tube, c_core, stroke, glow=1.0, core_k=0.30, tube_gain=1.3, core_gain=2.2):
    """mask -> (emissive linear rgb, under-shadow alpha).  `stroke` = typical glyph stroke width in final px"""
    ss = cv.ss
    r_tube = max(1, int(round(stroke * 0.07 * ss)))
    r_core = max(1, int(round(stroke * core_k * ss)))
    kt = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r_tube + 1, 2 * r_tube + 1))
    kc = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r_core + 1, 2 * r_core + 1))
    tube = cv2.dilate(mask, kt)
    core = cv2.erode(mask, kc)
    core = cv2.GaussianBlur(core, (0, 0), max(0.6, stroke * 0.03 * ss))
    sg = stroke * ss
    g = (blur(mask[..., None] * lin(c_tube), 0.08 * sg) * 1.5 + blur(mask[..., None] * lin(c_tube), 0.22 * sg) * 1.3
         + blur(mask[..., None] * lin(c_tube), 0.62 * sg) * 1.0) * glow
    rgb = tube[..., None] * lin(c_tube) * tube_gain + core[..., None] * lin(c_core) * core_gain + g
    under = np.clip(cv2.GaussianBlur(cv2.dilate(mask, kt), (0, 0), 0.10 * sg) * 0.85, 0, 1)
    return rgb.astype(np.float32), under.astype(np.float32)


# ------------------------------------------------------------------ sprites (display space)
def load_sprite(name):
    im = cv2.imread(EXP + name + '.png', cv2.IMREAD_UNCHANGED)
    if im.shape[2] == 4:
        return (im[..., [2, 1, 0, 3]].astype(np.float32)) / 255.0
    return np.concatenate([im[..., ::-1].astype(np.float32) / 255.0, np.ones(im.shape[:2] + (1,), np.float32)], -1)


def place(dst, spr, x, y, scale, flip=False, additive=False):
    """alpha-over (or screen when additive) a sprite onto a display-space float image.
    x, y = top-left in destination pixels (may be fractional / out of bounds)"""
    if flip:
        spr = spr[:, ::-1]
    h, w = spr.shape[:2]
    nw, nh = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
    interp = cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC
    s = cv2.resize(spr, (nw, nh), interpolation=interp)
    # sub-pixel shift is ignored; integer placement
    x0, y0 = int(round(x)), int(round(y))
    X0, Y0 = max(0, x0), max(0, y0)
    X1, Y1 = min(dst.shape[1], x0 + nw), min(dst.shape[0], y0 + nh)
    if X1 <= X0 or Y1 <= Y0:
        return dst
    s = s[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0]
    reg = dst[Y0:Y1, X0:X1]
    if additive:
        reg[...] = 1 - (1 - reg) * (1 - np.clip(s[..., :3], 0, 1))
    else:
        a = s[..., 3:4]
        reg[...] = s[..., :3] * a + reg * (1 - a)
    return dst


def screen(dst, add_rgb):
    return 1 - (1 - dst) * (1 - np.clip(add_rgb, 0, 1))
