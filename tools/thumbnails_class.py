"""YouTube thumbnails for the class videos (Paladin, Warlock): the headline in glowing letters on the left, a picture of the addon on the right.

    python3 thumbnails_class.py paladin|warlock|both [out_dir]

The picture on the right is drawn by the addon's own code in the widget simulation (like the videos), with the game's own icons from the icon folder of gallery_icons
(the painted stand-ins where that folder has none).
THUMB_K=1 makes a quick draft; the default (2) is drawn at 2560 x 1440 and saved as 1920 x 1080.
Needs the fonts and the logo picture (THUMB_FONTS, THUMB_LOGO) that the other generators use."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont
import gallery_art as ga
import gallery_icons as gi
import video_lib as vl
import video_paladin as vp                      # (this also sets the size of the painted stand-in icons)
import video_warlock as vw

K = int(os.environ.get('THUMB_K', '2'))         # pixels per unit of the 1280 x 720 design grid
W, H = 1280 * K, 720 * K
OUT_SIZE = (1920, 1080)
FONTS = os.environ.get('THUMB_FONTS', '/usr/share/fonts/opentype/inter/')
PINK, CYAN = (1.0, 0.18, 0.58), (0.0, 0.9, 1.0)
LAV, VIOLET = (0.87, 0.80, 1.0), (0.59, 0.27, 0.9)
TINT = vp.TINT


def u(v):
    return int(round(v * K))


def font(size):
    return ImageFont.truetype(FONTS + 'InterDisplay-Black.otf', max(1, int(size)))


def logo_path():
    for p in (os.environ.get('THUMB_LOGO', ''), ROOT + '/assets/logo-1024.png', ROOT + '/art/export/logo-1024.png', '/home/claude/work/assets/logo-1024.png'):
        if p and os.path.exists(p):
            return p
    raise SystemExit('the logo picture (logo-1024.png) was not found; set THUMB_LOGO')


# ------------------------------------------------------------------------------------------------------------------ the background
def background(cx, cy, glow=PINK):
    """the blurred sunset of the logo, dark on the left, with stars and a glow behind the picture (float RGB 0..1)"""
    wl = int(W * 1.5)
    logo = Image.open(logo_path()).convert('RGB').resize((wl, wl), Image.LANCZOS)
    arr = np.asarray(logo)
    y0 = int(0.4375 * wl)
    xoff = int(0.5 * wl - cx)
    band = cv2.GaussianBlur(arr[y0:y0 + H, xoff:xoff + W].copy(), (0, 0), sigmaX=u(14)).astype(np.float32) / 255.0
    band *= np.array([1.0, 0.82, 1.08], np.float32)[None, None, :]              # keep the warm sun from going olive
    xs = np.linspace(0, 1, W, dtype=np.float32)[None, :, None]
    band *= 0.24 + 0.48 * xs ** 1.1
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx - cx) / u(470)) ** 2 + ((yy - cy) / u(360)) ** 2)
    band += np.exp(-d ** 2 * 1.5)[..., None] * np.array(glow, np.float32) * 0.34
    v = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.78)) ** 2)
    band *= (1.0 - 0.50 * np.clip(v - 0.55, 0, 1) ** 1.5)[..., None]
    rng = np.random.default_rng(11)
    for _ in range(90):
        x = int(rng.integers(0, int(1280 * 0.62)))
        y = int(rng.integers(0, int(720 * 0.55)))
        val = float(rng.uniform(0.43, 1.0))
        col = val * np.array([1.0, 0.95, 1.0], np.float32)
        px, py = x * K, y * K
        band[py:py + K, px:px + K] = np.maximum(band[py:py + K, px:px + K], col)
        if rng.random() < 0.3:
            band[py:py + K, px + K:px + 2 * K] = np.maximum(band[py:py + K, px + K:px + 2 * K], col * 0.45)
    return np.clip(band, 0, 1).astype(np.float32)


def neon_panel(base, x, y, pic, r=18):
    """the picture in a rounded panel with a pink-to-cyan neon edge and a glow round it"""
    ph, pw = pic.shape[:2]
    rr = u(r)
    m = np.zeros((H, W), np.float32)
    m[y - u(3):y + ph + u(3), x - u(3):x + pw + u(3)] = 1.0
    gl = np.clip(cv2.GaussianBlur(m, (0, 0), u(26)) * 0.95 + cv2.GaussianBlur(m, (0, 0), u(9)) * 0.55, 0, 1)
    gx = np.clip((np.arange(W, dtype=np.float32) - x) / pw, 0, 1)[None, :, None]
    gc = np.array(PINK, np.float32)[None, None, :] * (1 - gx) + np.array(CYAN, np.float32)[None, None, :] * gx
    base[:] = base * (1 - gl[..., None] * 0.85) + gc * gl[..., None] * 0.85
    del m, gl
    mask = ga.rr_mask(pw, ph, rr)
    inner = np.pad(ga.rr_mask(pw - 2 * u(3), ph - 2 * u(3), max(2, rr - u(3))), u(3))
    ring = np.clip(mask - inner, 0, 1)[..., None]
    gxl = np.linspace(0, 1, pw, dtype=np.float32)[None, :, None]
    edge = np.array(PINK, np.float32)[None, None, :] * (1 - gxl) + np.array(CYAN, np.float32)[None, None, :] * gxl
    edge = np.clip(edge * 1.15 + 0.12, 0, 1)
    pic = pic * (1 - ring) + edge * ring
    reg = base[y:y + ph, x:x + pw]
    base[y:y + ph, x:x + pw] = reg * (1 - mask[..., None]) + pic * mask[..., None]


# ------------------------------------------------------------------------------------------------------------------ the letters
def glow_layer(size, text, cx, cy, fnt, fill, glow, radius, strength, spacing):
    """a line of letters with a soft glow: (rgb, alpha) of a layer of `size` (w, h); cx = the middle of the text, cy = the middle of the line"""
    wd, hd = size
    txt = Image.new('L', (wd, hd), 0)
    d = ImageDraw.Draw(txt)
    widths = [d.textlength(ch, font=fnt) for ch in text]
    x = cx - (sum(widths) + spacing * (len(text) - 1)) / 2
    for ch, w in zip(text, widths):
        d.text((x, cy), ch, font=fnt, fill=255, anchor='lm')
        x += w + spacing
    m = np.asarray(txt).astype(np.float32) / 255
    g = cv2.GaussianBlur(m, (0, 0), radius) * strength
    g2 = cv2.GaussianBlur(m, (0, 0), radius * 0.35) * strength
    a = np.clip(g * 0.9 + g2 * 0.6, 0, 1)
    rgb = np.broadcast_to(np.array(glow, np.float32)[None, None, :], (hd, wd, 3)).copy()
    rgb = rgb * (1 - m[..., None]) + np.array(fill, np.float32)[None, None, :] * m[..., None]
    return rgb, np.clip(a + m, 0, 1)


def text_width(text, fnt, spacing):
    d = ImageDraw.Draw(Image.new('L', (4, 4)))
    return sum(d.textlength(ch, font=fnt) for ch in text) + spacing * (len(text) - 1)


def fit_size(lines, col_w, spacing):
    """the font size at which the widest of the lines is exactly col_w wide"""
    size = 100.0
    for _ in range(6):
        size *= col_w / max(text_width(t, font(size), spacing) for t in lines)
    return size


def headline(base, lines, small, x_left, mid_y, size, spacing):
    """lines = [(text, 'pink' | 'cyan')], small = [text, ...]; the block is centred on mid_y"""
    big = font(size)
    lh = size
    gaps = [0.0]
    for i in range(1, len(lines)):
        gaps.append(gaps[-1] + (1.0 if lines[i][1] == lines[i - 1][1] else 1.09) * lh * 1.02)
    block = gaps[-1] + 0.95 * lh * (1 if small else 0) + 0.2 * lh * len(small)
    top = mid_y - block / 2 + 0.05 * lh
    sf = font(size * 0.215)
    rw = x_left + u(560)

    def put(text, y, fnt, fill, glow, radius, strength, sp):
        wd = text_width(text, fnt, sp)
        rgb, a = glow_layer((rw, H), text, x_left + wd / 2, y, fnt, fill, glow, radius, strength, sp)
        reg = base[:, :rw]
        base[:, :rw] = reg * (1 - a[..., None]) + rgb * a[..., None]

    for (text, col), gy in zip(lines, gaps):
        if col == 'pink':
            put(text, top + gy, big, (1, 1, 1), PINK, u(15), 0.95, spacing)
        else:
            put(text, top + gy, big, (0.92, 0.99, 1.0), CYAN, u(15), 0.95, spacing)
    y = top + gaps[-1] + 0.95 * lh
    for text in small:
        put(text, y, sf, LAV, VIOLET, u(7), 0.55, u(7))
        y += 0.36 * lh


def brand(base, x, y, width):
    """the neon logo of the suite, `width` wide, its lettering starting at (x, y)"""
    parts = [('Addon Suite ', ga.PINK, ga.PINK_CORE), ('3000', ga.CYAN, ga.CYAN_CORE)]
    im = vl.neon_tapered(parts, 100)
    x0, y0, x1, y1 = ga.neon_box(im)
    k = width / (x1 - x0)
    im = cv2.resize(im, (int(im.shape[1] * k), int(im.shape[0] * k)), interpolation=cv2.INTER_AREA)
    ga.screen(base, im, int(x - x0 * k), int(y - y0 * k))


# ------------------------------------------------------------------------------------------------------------------ the pictures
def paint_plate(pic, x, y, w, hp):
    """the made-up target frame of the Hammer of Wrath scene, drawn at its natural size and scaled to the width w"""
    nat_w, nat_h = 440, 118
    tmp = np.zeros((nat_h + 40, nat_w + 40, 3), np.float32)
    tmp[:] = TINT
    vp.target_plate(tmp, 20, 20, hp, 'Mangy Wolf', 1.0, nat_w)
    k = w / (nat_w + 40)
    tmp = cv2.resize(tmp, (int(round(tmp.shape[1] * k)), int(round(tmp.shape[0] * k))), interpolation=cv2.INTER_AREA)
    pic[y:y + tmp.shape[0], x:x + tmp.shape[1]] = tmp


def hero_paladin(pw, ph, swing=(215, 18), plate=(0.03, 0.43, 0.27), hud_scale=1.15, cx=966.0, win_w=248.0, cy=639.0):
    """the gauges of Paladin Seals in a fight: Hammer of Wrath (target below 20%), the seal ring, the second gauge and the swing timer"""
    sc = pw / win_w
    win_h = ph / sc
    win = (cx - win_w / 2, cy - win_h / 2, cx + win_w / 2, cy + win_h / 2)
    saved = "{ reminders = false, swingW = %d, swingH = %d, scale = %.2f }" % (swing[0], swing[1], hud_scale)
    pal = vp.Pal(win=win, scale=sc, saved=saved, world_extra="LEARN({ 20049 })", setup=vp.GOOD)
    pal.run("SlashCmdList.PALADINSEALS('spec ret'); PL_CAST_SEAL('righteousness'); SET_TARGET(100); PL_RUN(2, 0.1)")
    pal.step(5.4)
    pal.run("PL_AURA(20050, { dur = 15, stacks = 3 }); SET_TARGET_HP(14); PCOMBAT(true); PL_SWING(3.0, 0)")
    pal.step(1.6)
    pic = pal.image()
    if pic.shape[:2] != (ph, pw):
        pic = cv2.resize(pic, (pw, ph), interpolation=cv2.INTER_AREA)
    if plate:
        paint_plate(pic, int(pw * plate[0]), int(ph * plate[1]), int(pw * plate[2]), 14)
    return pic


def hero_warlock(pw, ph):
    """the three tools as tiles (the Drain button, the stone button, the wand) and the card of Warlock Stones under them"""
    pic = np.zeros((ph, pw, 3), np.float32)
    pic[:] = TINT
    s = pw / 640.0                                                    # pixels per unit of the design grid
    tile, gap = int(round(150 * s)), int(round(46 * s))
    x0 = (pw - (3 * tile + 2 * gap)) // 2
    ty = int(round(74 * s))
    tools = [('Interface\\Icons\\Spell_Shadow_LifeDrain02', 'DRAIN', vw.LIFE_C), ('Interface\\Icons\\INV_Stone_04', 'STONES', vw.SOUL_C),
             ('Interface\\Icons\\INV_Wand_07', 'WAND', (0.4, 0.9, 1.0))]
    for i, (path, label, col) in enumerate(tools):
        x = x0 + i * (tile + gap)
        vw.tile(pic, x, ty, tile, path, 1.0, col, 1.1)
        ga.text_at(pic, x + tile / 2, ty + tile + int(round(18 * s)), label, int(round(30 * s)), 'ExtraBold', tuple(np.clip(np.array(col) * 1.15 + 0.1, 0, 1)),
                   tracking=3.0 * s, anchor='ma', glow=col, shadow_k=0.8)
    # the card of the stone button, drawn by the addon (cut to the card itself)
    probe = vw.stones_sim((900, 780, 1000, 800), 1.0)
    probe.run("SETMANA(2000); TICK(3)")
    l, t, r, b = probe.run("return RECT(WarlockStonesButton.card.bg)")
    m = 8.0
    cw = pw - 2 * int(round(34 * s))
    sc = cw / (r - l + 2 * m)
    A = vw.stones_sim((l - m, t - m, r + m, b + m), sc)
    A.run("SETMANA(2000); TICK(3)")
    card = A.image()
    if card.shape[1] != cw:
        card = cv2.resize(card, (cw, int(round(card.shape[0] * cw / card.shape[1]))), interpolation=cv2.INTER_AREA)
    cx = (pw - card.shape[1]) // 2
    cy = ty + tile + int(round(86 * s))
    ga.shadow(pic, cx, cy, card.shape[1], card.shape[0], 10, grow=6, dy=10, k=0.6, blur=18)
    ga.over(pic, card, ga.rr_mask(card.shape[1], card.shape[0], 10), cx, cy)
    return pic


CLASSES = {
    'paladin': dict(hero=hero_paladin, panel=(640, 516), lines=[('PALADIN', 'pink'), ('SEAL &', 'pink'), ('SWING', 'pink'), ('TIMERS', 'cyan')],
                    small=['FOR WOW FOREVER'], glow=PINK, name='Addon Suite 3000 Paladin thumbnail'),
    'warlock': dict(hero=hero_warlock, panel=(640, 516), lines=[('WARLOCK', 'pink'), ('DRAIN,', 'pink'), ('STONES', 'pink'), ('& WAND', 'cyan')],
                    small=['FOR WOW FOREVER'], glow=(0.78, 0.22, 0.95), name='Addon Suite 3000 Warlock thumbnail'),
}


def build(cls, out_dir, size=None, spacing=None):
    c = CLASSES[cls]
    pw, ph = u(c['panel'][0]), u(c['panel'][1])
    px = W - u(38) - pw
    py = (H - ph) // 2 + u(6)
    base = background(px + pw // 2, py + ph // 2, c['glow'])
    pic = c['hero'](pw, ph)
    neon_panel(base, px, py, pic)
    sp = spacing if spacing is not None else 3 * K
    col_w = px - u(44) - u(54)
    size = size or fit_size([t for t, _ in c['lines']], col_w, sp)
    brand(base, u(46), u(58), u(300))
    headline(base, c['lines'], c['small'], u(44), py + ph / 2 + u(24), size, sp)
    img = Image.fromarray(np.clip(base * 255 + 0.5, 0, 255).astype(np.uint8))
    os.makedirs(out_dir, exist_ok=True)
    master = '%s/%s master.png' % (out_dir, c['name'])
    img.save(master)
    final = img.resize(OUT_SIZE, Image.LANCZOS)
    path = '%s/%s.jpg' % (out_dir, c['name'])
    final.save(path, quality=93, subsampling=0, optimize=True)
    return path, size / K


if __name__ == '__main__':
    which = sys.argv[1] if len(sys.argv) > 1 else 'both'
    out = sys.argv[2] if len(sys.argv) > 2 else '/tmp/thumbs/out'
    for cls in (['paladin', 'warlock'] if which == 'both' else [which]):
        print(build(cls, out))
