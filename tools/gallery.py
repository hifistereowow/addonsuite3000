"""Builds the gallery pictures for the CurseForge project page: one 1920 x 1080 picture per addon, one for the hub, one for the three looks
and a title picture.  Every window and widget in them is drawn by the addon's own code in the widget simulation (gallery_scenes.py) with the
gallery icons (gallery_icons.py): nothing here is a screenshot of the game.

    python tools/gallery.py [output folder] [picture ids...]       (default /tmp/gallery_out, every picture)
"""
import os, sys, json, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import cv2
import gallery_art as ga
from gallery_art import (neon_box, W, H, PINK, PINK_CORE, CYAN, CYAN_CORE, GOLD, GOLD_CORE, VIOLET, CLASS_COLORS, font, neon, screen, over, shadow, glass, pill,
                         text_at, text_width, wrap, bullets, diamond, rr_mask)
import gallery_icons as gi
import gallery_scenes as gs

TAG = (0.80, 0.92, 1.0)
MARGIN = 96


def T(a, b=None):
    """a neon title: the first words pink, the rest cyan"""
    parts = [(a + (' ' if b else ''), PINK, PINK_CORE)]
    if b:
        parts.append((b, CYAN, CYAN_CORE))
    return parts


# ------------------------------------------------------------------------------------------------------------------ pieces
def fit(img, w, h, grow=True):
    ih, iw = img.shape[:2]
    k = min(w / iw, h / ih)
    if not grow:
        k = min(k, 1.0)
    nw, nh = max(1, int(round(iw * k))), max(1, int(round(ih * k)))
    return cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC), k


def edge_glow(dst, x, y, w, h, c1=(1.0, 0.3, 0.65), c2=(0.4, 0.95, 1.0), strength=0.9, blur=14):
    pad = 70
    ring = np.zeros((h + 2 * pad, w + 2 * pad), np.float32)
    ring[pad - 3:pad + h + 3, pad - 3:pad + w + 3] = 1
    ring[pad + 3:pad + h - 3, pad + 3:pad + w - 3] = 0
    col = ga.border_gradient(w + 2 * pad, h + 2 * pad, c1, c2)
    g = col * ring[..., None]
    out = cv2.GaussianBlur(g, (0, 0), blur) * 1.4 * strength + cv2.GaussianBlur(g, (0, 0), blur * 2.4) * 1.0 * strength
    screen(dst, out, x - pad, y - pad)


def window(dst, img, cx, cy, maxw, maxh, glow=True):
    """a big window picture with its shadow and a soft neon edge; returns its box"""
    im, k = fit(img, maxw, maxh)
    h, w = im.shape[:2]
    x, y = int(round(cx - w / 2)), int(round(cy - h / 2))
    shadow(dst, x, y, w, h, 0, grow=8, dy=20, k=0.75, blur=30)
    over(dst, im, np.ones((h, w), np.float32), x, y)
    if glow:
        edge_glow(dst, x, y, w, h, strength=0.55)
    return x, y, w, h


def chip(dst, cx, y, text, size=25, color=(0.95, 0.97, 1.0), maxw=None):
    """a caption under a picture: centred at cx, top at y"""
    if maxw and text_width(text, size, 'SemiBold') > maxw:
        size = size * maxw / text_width(text, size, 'SemiBold')
    text_at(dst, cx, y, text, size, 'SemiBold', color, anchor='ma', shadow_k=0.9)


def autocrop(img, bg=gs.TINT, m=22, thr=0.07):
    """cut a widget picture to what is drawn on it (plus a margin), so that nothing of the plain background is wasted"""
    lum = np.abs(img - np.array(bg, np.float32)).max(axis=2)
    ys, xs = np.where(lum > thr)
    if len(ys) == 0:
        return img
    y0, y1 = max(0, ys.min() - m), min(img.shape[0], ys.max() + 1 + m)
    x0, x1 = max(0, xs.min() - m), min(img.shape[1], xs.max() + 1 + m)
    out = img[y0:y1, x0:x1]
    return np.pad(out, ((max(0, m - ys.min()), max(0, ys.max() + 1 + m - img.shape[0])), (max(0, m - xs.min()), max(0, xs.max() + 1 + m - img.shape[1])), (0, 0)),
                  mode='edge') if (ys.min() < m or xs.min() < m or ys.max() + 1 + m > img.shape[0] or xs.max() + 1 + m > img.shape[1]) else out


def widget_card(img, r=22):
    """a small widget picture as a rounded dark card with a faint neon edge"""
    h, w = img.shape[:2]
    m = rr_mask(w, h, r)
    inner = np.zeros((h, w), np.float32)
    inner[2:h - 2, 2:w - 2] = rr_mask(w - 4, h - 4, max(2, r - 2))
    ring = np.clip(m - inner, 0, 1)
    col = ga.border_gradient(w, h, (1.0, 0.3, 0.65), (0.4, 0.95, 1.0)) * 0.55
    out = img * (1 - ring[..., None]) + col * ring[..., None]
    return out.astype(np.float32), m


def cap_lines(text, size, width):
    """a caption broken into lines (at most 2) that fit the width; the type gets smaller if it still does not fit"""
    while True:
        lines = wrap(text, size, 'SemiBold', width)
        if len(lines) <= 2 and all(text_width(l, size, 'SemiBold') <= width + 2 for l in lines):
            return lines, size
        size *= 0.94
        if size < 15:
            return lines, size


def lay_items(dst, items, box, rows, gap=34, cap_h=52, cap_size=25, grow=1.0, crop=True, dry=False, pad_k=1.0):
    """items: [(image, caption[, relative size])], rows: [[indices]]; the pictures get one size factor, as large as the box allows.
    dry=True draws nothing and returns the height that is used"""
    bx, by, bw, bh = box
    its = []
    for it in items:
        im, cap = it[0], it[1]
        k = it[2] if len(it) > 2 else 1.0
        its.append((autocrop(im) if crop else im, cap, k))
    lo, hi = 0.05, 8.0

    def dims(i, s):
        im, cap, k = its[i]
        return im.shape[1] * s * k, im.shape[0] * s * k

    def total(s):
        wmax, htot = 0, 0
        for r in rows:
            ws = sum(dims(i, s)[0] for i in r) + gap * (len(r) - 1)
            hs = max(dims(i, s)[1] for i in r) + cap_h
            wmax = max(wmax, ws); htot += hs
        return wmax, htot + gap * (len(rows) - 1)
    for _ in range(40):
        mid = (lo + hi) / 2
        wm, ht = total(mid)
        if wm <= bw and ht <= bh:
            lo = mid
        else:
            hi = mid
    s = min(lo, grow) if grow != 1.0 else lo
    wm, ht = total(s)
    if dry:
        return ht
    y = by + (bh - ht) / 2
    for r in rows:
        rw = sum(dims(i, s)[0] for i in r) + gap * (len(r) - 1)
        rh = max(dims(i, s)[1] for i in r)
        x = bx + (bw - rw) / 2
        for i in r:
            im, cap, k = its[i]
            fw, fh = dims(i, s)
            iw, ih = int(round(fw)), int(round(fh))
            res = cv2.resize(im, (iw, ih), interpolation=cv2.INTER_AREA if fw < im.shape[1] else cv2.INTER_CUBIC)
            yy = int(round(y + (rh - ih) / 2))
            if crop:
                res, mk = widget_card(res)
                over(dst, res, mk, int(round(x)), yy)
            else:
                over(dst, res, np.ones((ih, iw), np.float32), int(round(x)), yy)
            if cap:
                colw = iw + gap - 14 if len(r) > 1 else bw - 40
                lines, sz = cap_lines(cap, cap_size, colw)
                for n, ln in enumerate(lines):
                    text_at(dst, x + iw / 2, y + rh + 16 + n * sz * 1.25, ln, sz, 'SemiBold', (0.95, 0.97, 1.0), anchor='ma', shadow_k=0.9)
            x += iw + gap
        y += rh + cap_h + gap
    return s


def brand(dst, x=MARGIN, y=1004):
    text_at(dst, x, y, 'ADDON SUITE 3000', 21, 'Bold', (0.78, 0.92, 1.0), tracking=5.0, glow=(0.2, 0.7, 1.0), shadow_k=0.8)


def text_column(dst, cls, title, tagline, points, x=MARGIN, width=610, title_size=118, extra_pills=(), oy=None):
    """the left column of a picture: class label, neon title, a line of what it is, and the points; returns the y under it.
    The column is centred in the height of the picture (a first pass on a scratch picture tells how tall it is)."""
    if oy is None:
        scratch = np.zeros((H, W, 3), np.float32)
        y_end = text_column(scratch, cls, title, tagline, points, x, width, title_size, extra_pills, oy=0)
        oy = int(max(0, min(60, (H - (y_end - 96)) / 2 - 96 - 30)))
    cx = x
    for label in ([cls] + list(extra_pills)):
        col = CLASS_COLORS.get(label, (1.0, 0.8, 0.35))
        cx += pill(dst, cx, 96 + oy, label, col, size=22, pad=(20, 9), tracking=3.0) + 14
    im = neon(title, title_size)
    bx0, by0, bx1, by1 = neon_box(im)
    k = min(1.0, width / (bx1 - bx0))
    if k < 1:
        im = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    top = 172 + oy
    screen(dst, im, int(round(x - bx0 * k)), int(round(top - by0 * k)))
    y = top + (by1 - by0) * k + 44
    y0 = y
    for ln in wrap(tagline, 35, 'SemiBold', width):
        text_at(dst, x, y, ln, 35, 'SemiBold', (1, 1, 1), shadow_k=0.9)
        y += 35 * 1.32
    y += 26
    if points:
        y = bullets(dst, x, y, width, points, size=27, gap=15)
    return y


def new_canvas(blur=True):
    return (ga.feature_scene() if blur else ga.hero_scene()).copy()


# ------------------------------------------------------------------------------------------------------------------ layouts
def card_window(c, img, inset=None, overlay=None):
    dst = new_canvas()
    y_end = text_column(dst, c['cls'], c['title'], c['tag'], c['points'], extra_pills=c.get('pills', ()))
    wx, wy, ww, wh = window(dst, img, 1318, 540, 1070, 930)
    if overlay:
        im, cap = overlay
        im2, _ = fit(im, 430, 300)
        h, w = im2.shape[:2]
        x, y = wx + ww - w + 36, wy + wh - h + 20
        shadow(dst, x, y, w, h, 0, grow=8, dy=14, k=0.8, blur=22)
        over(dst, im2, np.ones((h, w), np.float32), x, y)
        edge_glow(dst, x, y, w, h, strength=0.8, blur=10)
        if cap:
            text_at(dst, x + w / 2, y - 44, cap, 23, 'SemiBold', (1, 1, 1), anchor='ma', shadow_k=1.0)
    if inset:
        im, cap = inset
        iw = c.get('inset_w', 380)
        im2, _ = fit(im, iw, 400)
        h, w = im2.shape[:2]
        x, y = MARGIN, 1000 - 40 - h - (46 if cap else 0)
        shadow(dst, x, y, w, h, 0, grow=6, dy=12, k=0.7, blur=20)
        over(dst, im2, np.ones((h, w), np.float32), x, y)
        edge_glow(dst, x, y, w, h, strength=0.5, blur=10)
        if cap:
            text_at(dst, x + w / 2, y + h + 12, cap, 22, 'SemiBold', (0.95, 0.97, 1.0), anchor='ma')
    brand(dst)
    return dst


def card_panel(c, items, rows, **kw):
    dst = new_canvas()
    text_column(dst, c['cls'], c['title'], c['tag'], c['points'], extra_pills=c.get('pills', ()))
    px, pw = 800, 1024
    maxh = 940
    pad_x, pad_y = 50, 40
    ht = lay_items(dst, items, (px + pad_x, 0, pw - 2 * pad_x, maxh - 2 * pad_y), rows, dry=True, **kw)
    ph = int(min(maxh, max(ht + 2 * pad_y, 560)))
    py = int((H - ph) / 2)
    glass(dst, px, py, pw, ph, r=30, alpha=0.62)
    lay_items(dst, items, (px + pad_x, py + pad_y, pw - 2 * pad_x, ph - 2 * pad_y), rows, **kw)
    brand(dst)
    return dst


def card_wide(c, items, rows, **kw):
    """no text column: a title across the top and the pictures under it (for the looks)"""
    dst = new_canvas()
    im = neon(c['title'], 100)
    bx0, by0, bx1, by1 = neon_box(im)
    screen(dst, im, int(W / 2 - (bx0 + bx1) / 2), int(50 - by0))
    y = 50 + (by1 - by0) + 26
    text_at(dst, W / 2, y, c['tag'], 34, 'SemiBold', (1, 1, 1), anchor='ma', shadow_k=0.9)
    lay_items(dst, items, (60, y + 70, W - 120, H - y - 100), rows, **kw)
    brand(dst, W / 2 - 150, 1012)
    return dst


def card_looks(c, fc, miami, plain):
    """the first look large on the left, the other two on the right"""
    dst = new_canvas()
    im = neon(c['title'], 100)
    bx0, by0, bx1, by1 = neon_box(im)
    screen(dst, im, int(W / 2 - (bx0 + bx1) / 2), int(48 - by0))
    y = 48 + (by1 - by0) + 24
    text_at(dst, W / 2, y, c['tag'], 34, 'SemiBold', (1, 1, 1), anchor='ma', shadow_k=0.9)
    top, bottom = y + 78, 1014
    colgap = 46
    h_fc = bottom - top - 44
    big, _ = fit(fc, 1100, h_fc)
    rh = (bottom - top - 44 - 2 * 44 - 40) / 2
    sm1, _ = fit(miami, 700, rh)
    sm2, _ = fit(plain, 700, rh)
    total_w = big.shape[1] + colgap + max(sm1.shape[1], sm2.shape[1])
    x0 = int((W - total_w) / 2)
    # the big one
    bh_, bw_ = big.shape[:2]
    by_ = int(top + 44 + (h_fc - bh_) / 2)
    shadow(dst, x0, by_, bw_, bh_, 0, grow=8, dy=18, k=0.75, blur=28)
    over(dst, big, np.ones((bh_, bw_), np.float32), x0, by_)
    edge_glow(dst, x0, by_, bw_, bh_, strength=0.6)
    pill(dst, x0, top, 'FIRST CLASS', (1.0, 0.3, 0.65), size=22, pad=(20, 8), tracking=3.0)
    # the two small ones
    xs = x0 + bw_ + colgap
    yy = top
    for sm, label in ((sm1, 'MIAMI'), (sm2, 'PLAIN')):
        pill(dst, xs, yy, label, (0.4, 0.95, 1.0), size=22, pad=(20, 8), tracking=3.0)
        h2, w2 = sm.shape[:2]
        iy = int(yy + 44)
        shadow(dst, xs, iy, w2, h2, 0, grow=6, dy=12, k=0.7, blur=20)
        over(dst, sm, np.ones((h2, w2), np.float32), xs, iy)
        edge_glow(dst, xs, iy, w2, h2, strength=0.45, blur=10)
        yy = iy + h2 + 40
    brand(dst, W / 2 - 150, 1030)
    return dst


# ------------------------------------------------------------------------------------------------------------------ the title picture
def hero(c):
    D = ga.hero_full()
    dst = D.copy()
    # the title
    im = neon([('Addon Suite ', PINK, PINK_CORE), ('3000', CYAN, CYAN_CORE)], 196)
    bx0, by0, bx1, by1 = neon_box(im)
    screen(dst, im, int(W / 2 - (bx0 + bx1) / 2), int(70 - by0))
    y = 70 + (by1 - by0) + 36
    text_at(dst, W / 2, y, c['tag'], 33, 'SemiBold', (0.92, 0.98, 1.0), tracking=3.0, anchor='ma', glow=(0.2, 0.75, 1.0), shadow_k=1.0)
    # the 14 addons in a glass bar
    groups = [('MAGE', CLASS_COLORS['MAGE'], ['gem', 'intel', 'scrolls', 'trade', 'portals', 'sheep', 'wand']),
              ('WARLOCK', CLASS_COLORS['WARLOCK'], ['drain', 'stones']),
              ('PALADIN', CLASS_COLORS['PALADIN'], ['seals']),
              ('ALL CLASSES', CLASS_COLORS['ALL CLASSES'], ['du', 'library', 'reagents', 'camera'])]
    ICON = {'gem': 'INV_Misc_Gem_Variety_02', 'intel': 'Spell_Holy_MagicalSentry', 'scrolls': 'INV_Scroll_03', 'trade': 'INV_Misc_Food_73CinnamonRoll',
            'portals': 'Spell_Arcane_PortalStormWind', 'sheep': 'Spell_Nature_Polymorph', 'wand': 'INV_Wand_07', 'drain': 'Spell_Shadow_LifeDrain02',
            'stones': 'INV_Stone_04', 'seals': 'Ability_ThunderBolt', 'du': 'INV_Misc_Spyglass_03', 'library': 'INV_Misc_Book_09',
            'reagents': 'INV_Misc_Dust_02', 'camera': 'INV_Misc_Eye_01'}
    tile, gap, ggap = 96, 16, 52
    n = sum(len(g[2]) for g in groups)
    total = n * tile + sum(len(g[2]) - 1 for g in groups) * gap + (len(groups) - 1) * ggap
    bw, bh = total + 120, 196
    bx, by = int((W - bw) / 2), 862
    glass(dst, bx, by, bw, bh, r=30, alpha=0.66)
    x = bx + 60
    for label, col, ids in groups:
        gx0 = x
        for k_ in ids:
            tex = gi.texture_for('Interface\\Icons\\' + ICON[k_])
            t = cv2.resize(tex, (tile, tile), interpolation=cv2.INTER_AREA)
            a = t[..., 3] * rr_mask(tile, tile, 18)
            ty = by + 28
            over(dst, t[..., :3], a, x, ty)
            ring = np.clip(rr_mask(tile, tile, 18) - np.pad(rr_mask(tile - 6, tile - 6, 15), 3), 0, 1)
            glw = np.zeros((tile + 40, tile + 40, 3), np.float32)
            glw[20:20 + tile, 20:20 + tile] = np.array(col, np.float32) * ring[..., None]
            screen(dst, cv2.GaussianBlur(glw, (0, 0), 5) * 0.8, x - 20, ty - 20)
            over(dst, np.zeros((tile, tile, 3), np.float32) + np.clip(np.array(col, np.float32) * 1.1 + 0.05, 0, 1), ring, x, ty)
            x += tile + gap
        x -= gap
        text_at(dst, (gx0 + x) / 2, by + 28 + tile + 14, label, 21, 'Bold', tuple(np.clip(np.array(col) * 1.15 + 0.1, 0, 1)), tracking=4.0, anchor='ma', glow=col, shadow_k=0.8)
        x += ggap
    return dst


# ------------------------------------------------------------------------------------------------------------------ small extras
def macro_card(lines, size=30):
    """a macro written out in a dark card (monospaced), for the curse macros of Warlock Drain"""
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf', size)
    w = int(max(f.getlength(t) for t in lines)) + 70
    h = int(len(lines) * size * 1.5) + 50
    im = Image.new('RGB', (w, h), tuple(int(c * 255) for c in gs.TINT))
    d = ImageDraw.Draw(im)
    y = 25
    for t in lines:
        d.text((35, y), t, font=f, fill=(150, 235, 255))
        y += int(size * 1.5)
    return np.asarray(im).astype(np.float32) / 255.0


def keys_card(rows, size=34):
    """a short list of key and what it does, as chips and text on a dark card"""
    from PIL import Image, ImageDraw, ImageFont
    fk = ImageFont.truetype(ga.INTER + 'Inter-Bold.otf', size)
    ft = ImageFont.truetype(ga.INTER + 'Inter-SemiBold.otf', size)
    kw = int(max(fk.getlength(k) for k, _ in rows)) + 44
    lw = int(max(ft.getlength(t) for _, t in rows))
    w, h = kw + lw + 150, int(len(rows) * (size * 2.0)) + 40
    im = Image.new('RGB', (w, h), tuple(int(c * 255) for c in gs.TINT))
    d = ImageDraw.Draw(im)
    y = 22
    for k, t in rows:
        d.rounded_rectangle([40, y, 40 + kw, y + int(size * 1.6)], radius=int(size * 0.5), outline=(255, 90, 170), width=3, fill=(40, 14, 52))
        d.text((40 + kw / 2, y + size * 0.8), k, font=fk, fill=(255, 235, 245), anchor='mm')
        d.text((40 + kw + 34, y + size * 0.8), '\u2192', font=ft, fill=(110, 230, 255), anchor='lm')
        d.text((40 + kw + 34 + 64, y + size * 0.8), t, font=ft, fill=(235, 245, 255), anchor='lm')
        y += int(size * 2.0)
    return np.asarray(im).astype(np.float32) / 255.0


BAGS_ALL = ("{ {5350,20}, {2288,20}, {2136,20}, {3772,20}, {8077,20}, {8078,20}, {8079,20}, {90001,20},"
            " {5349,20}, {1113,20}, {1114,20}, {1487,20}, {8075,20}, {8076,20}, {22895,20} }")
GOOD = [("Arcanus", "MAGE", True, None), ("Holyshot", "PRIEST", False, None), ("Stabby", "ROGUE", True, 400),
        ("Soulsip", "WARLOCK", False, None), ("Pewpew", "HUNTER", True, None)]


# ------------------------------------------------------------------------------------------------------------------ the pictures
def scenes():
    """the picture definitions; each builder gives the card (float RGB 1080 x 1920)"""
    import mc_sim, ps_sim, ps_preview as ps, dr_sim, ws_sim, sw_sim
    cards = []

    def add(id_, fn, **c):
        c['id'] = id_
        c['fn'] = fn
        cards.append(c)

    add('00-title', lambda c: hero(c), tag='14 ADDONS FOR WOW FOREVER  \u00b7  MAGE  \u00b7  WARLOCK  \u00b7  PALADIN',
        alt='Addon Suite 3000: fourteen addons for WoW Forever in one synthwave window')

    add('01-suite-window', lambda c: card_window(c, gs.hub('firstclass', 'MageIntel')), cls='ALL CLASSES', title=T('The Suite', 'Window'),
        tag='One window and one minimap button for every addon.',
        points=['Every addon has its own page: ON/OFF switch, version and settings',
                'A green dot shows what is on, a grey one what you switched off; your settings are kept',
                'The changelog opens inside the game',
                'Open it with /suite, /ms or the minimap button'],
        alt='The suite window with the addon list on the left and a settings page on the right')

    def looks(c):
        return card_looks(c, gs.hub('firstclass', 'MageIntel', scale=2), gs.hub('miami', 'MageIntel', scale=2), gs.hub('plain', 'MageIntel', scale=2))

    add('02-three-looks', looks, title=T('Pick Your', 'Look'), tag='The whole suite comes in three window styles. The look is a setting.',
        alt='The suite window in the First Class, Miami and Plain look')

    add('03-dungeon-upgrades', lambda c: card_window(c, gs.du('firstclass')), cls='ALL CLASSES', title=T('Dungeon', 'Upgrades'),
        tag='See which dungeon and raid drops would upgrade you.',
        points=['Scans the loot of every dungeon and raid for real upgrades for your character',
                'Respects your armor type: a mage sees cloth only',
                'Groups by slot, and ranks dungeons by what you can expect per run',
                'Adjustable window opacity. Command: /du'],
        alt='Dungeon Upgrades: upgrades grouped by slot with chance and runs')

    def gems(c):
        items = [(gs.gem_card(2000), 'Plenty of mana: it casts the best gem'), (gs.gem_card(750), 'Less mana: the gem you can pay for'),
                 (gs.gem_card(120), 'Too little: it waits and shows what is missing')]
        return card_panel(c, items, [[0], [1], [2]], gap=34, cap_h=50)
    add('04-mana-gems', gems, cls='MAGE', title=T('Mana', 'Gems'), tag='One button conjures the mana gem you are missing.',
        points=['Casts the best gem your mana can pay for right now',
                'A card shows what is missing, what the button casts and what is still needed',
                'A mana bar with a mark for the cost of each gem; works with the hidden mana of WoW Forever',
                'Hides itself when every gem is in your bags'],
        alt='Mana Gems: the button, its card and mana bar in three states')

    add('05-intellect-buffs', lambda c: card_window(c, gs.intel()), cls='MAGE', title=T('Intellect', 'Buffs'),
        tag='See who needs Arcane Intellect, and buff them in one click.',
        points=['Tracks Arcane Intellect and Arcane Brilliance on your group; classes without mana are skipped',
                'Warns you once when someone needs a rebuff',
                'One button buffs the next missing player who is present and in range',
                'In raids, track only the groups you choose. Command: /intel'],
        alt='Intellect Buffs: the list of players who need a buff and the buff button')

    def scrolls(c):
        items = [(gs.scrolls(opened=True, style='miami'), 'Ready scrolls and ones to decipher, with their counts')]
        return card_panel(c, items, [[0]], cap_h=56, cap_size=26)
    add('06-mage-scrolls', scrolls, cls='MAGE', title=T('Mage', 'Scrolls'), tag='Every mage scroll in your bags, one click to use.',
        points=['Lists the scrolls that are ready and the ones to decipher, with their counts',
                'Works in a fight, and shows only scrolls for the weapon you hold',
                'Marks stacks over the limit of 5; at the bank it tops up and stores them',
                'Hide the scrolls you do not want. Command: /scrolls'],
        alt='Mage Scrolls: the scroll button and its list')

    def trade(c):
        items = [(gs.trade('water', bags=BAGS_ALL), 'Hover the water button: every kind you carry, with its level and count'),
                 (gs.trade('food', bags=BAGS_ALL), 'The food button works the same way')]
        return card_panel(c, items, [[0], [1]], gap=30, cap_h=52, cap_size=24)
    add('07-trade-food-and-water', trade, cls='MAGE', title=T('Trade Food', 'and Water'), tag='Food and water at the trade window, and you choose the kind.',
        points=['A water and a food button appear next to the trade window',
                'Click trades a stack, Shift-click fills every free slot, right-click conjures more',
                'Hover a button to pick the kind: level, name and count of everything you carry',
                'Left or right side and button size are settings. Command: /mt'],
        alt='Mage Trade: the water and food buttons with the list of kinds')

    def sheep(c):
        items = [(gs.sheep_picture(31), 'On the target: seconds left', 1.0), (gs.sheep_picture(4), 'About to break: it turns red', 1.0),
                 (gs.sheep_alert(scale=2), 'The alert when the sheep breaks, expires or is resisted', 1.0)]
        return card_panel(c, items, [[0, 1], [2]], gap=34, cap_h=70, cap_size=24)
    add('08-sheep-focus', sheep, cls='MAGE', title=T('Sheep', 'Focus'), tag='One key to focus, Polymorph and go back to your target.',
        points=['Focuses your target, Polymorphs it and returns to your previous target in one press',
                'A second key re-sheeps the focus',
                'The icon and countdown show which polymorph is really on the target',
                'Alerts when the sheep breaks, expires, resists or is evaded. Command: /msf'],
        alt='Sheep Focus: the polymorph timer and the alert')

    add('09-wand-right-click', lambda c: card_window(c, gs.hub_page(gs.wand_sim, 'MageWand', real=('MageWand',))), cls='MAGE, PRIEST, WARLOCK', title=T('Wand', 'Right-Click'),
        tag='Right-click a monster to target it and shoot your wand.',
        points=['Works for every class that can use a wand: mage, priest and warlock',
                'Friendly units, NPCs and corpses keep the normal right click, so looting and talking work',
                'Hold the button and drag, and the camera turns as well',
                'Optional modifier key. Command: /mw'],
        alt='Wand Right-Click: the settings page in the suite window')

    add('10-mage-library', lambda c: card_window(c, gs.library('firstclass')), cls='ALL CLASSES', title=T('Mage', 'Library'),
        tag='Track the 40 library books on a bookcase.',
        points=['Books you handed in, carry or miss; hover a book for its quest, zone and level',
                'A progress bar with the four reward steps and the reward cards',
                'A next-book card pins the map and points to the librarian',
                'Filters and sorting by zone, distance or level. Command: /mlib'],
        alt='Mage Library: the bookcase with progress and reward cards')

    add('11-mage-reagents', lambda c: card_window(c, gs.reagents('firstclass')), cls='MAGE', title=T('Mage', 'Reagents'),
        tag='Buys your reagents at any vendor.',
        points=['Arcane Powder and the runes of Teleportation and Portals, for mages only',
                'Tick a reagent and set a keep-up-to number: only the gap is bought',
                'Stops at your gold, the vendor stock and your bag space, and tells you in chat',
                'Hold Shift while opening a vendor to skip it once. Command: /mreg'],
        alt='Mage Reagents: the list of reagents with keep-up-to numbers')

    def portals(c):
        main, queue = gs.portals('firstclass')
        return card_window(c, main, overlay=(queue, 'The small queue next to the chat'))
    add('12-mage-portals', portals, cls='MAGE', title=T('Mage', 'Portals'), tag='Answer portal requests with one click.',
        points=['Watches the chat for portal requests (English and German) and lists them',
                'Left-click whispers your price for that city',
                'Can invite the customer for you; counts paid portals, runes and gold',
                'A small queue you can place next to the chat. Command: /mport'],
        alt='Mage Portals: the request list and the small queue')

    add('13-camera-distance', lambda c: card_window(c, gs.hub_page(lambda: mc_sim.build('firstclass', saved='{ smart = true }'), 'MageCamera', real=('MageCamera',), scroll=CAM_SCROLL)),
        cls='ALL CLASSES', title=T('Camera', 'Distance'), tag='Zoom out further, and let the camera move by itself.',
        points=['Sets the maximum camera distance from 15 to 39 yards, with presets',
                'Smart zoom glides the camera out in a fight, on a mount, indoors, in a city and more, and back again',
                'A Peek key looks out to the maximum and comes back when you let go',
                'Your own scrolling always wins. Command: /mcam'],
        alt='Camera Distance: the settings page with smart zoom')

    def drain(c):
        def d(setup):
            return gs.drain_picture(setup)
        items = [(d("SETTARGET(ENEMY(900, 1000))"), 'Enemy: Drain Life'), (d("SETTARGET(ENEMY(60, 1000))"), 'Under your percentage: Drain Soul and the SOUL badge'),
                 (d("SETTARGET(WORLD.pet)"), 'Your demon: Health Funnel'),
                 (keys_card([('Shift + click', 'Drain Soul'), ('Ctrl + click', 'Drain Life'), ('Right-click', 'Health Funnel')]), 'One press for the other drain', 0.9),
                 (macro_card(['/cast [@mouseover,harm,nodead][] Bane of Agony']), 'Curse macros hit the unit under your mouse, otherwise your target', 1.0)]
        return card_panel(c, items, [[0, 1, 2], [3], [4]], gap=30, cap_h=62, cap_size=23)
    add('14-warlock-drain', drain, cls='WARLOCK', title=T('Warlock', 'Drain'), tag='One button for Drain Life, Drain Soul and Health Funnel.',
        points=['An enemy gets Drain Soul below the health percentage you set, otherwise Drain Life',
                'Your own demon gets Health Funnel; the game decides every time you press the key',
                'A SOUL badge lights up while the unit is below your percentage',
                'Makes macros for your curses and Corruption. Command: /wd'],
        alt='Warlock Drain: the button in three states and a curse macro')

    def stones(c):
        items = [(gs.stone_card(2000), 'Both stones missing, plenty of mana'), (gs.stone_card(2000, world_extra="SHARDS = 0"), 'No Soul Shard: NO SHARD, the button waits'),
                 (gs.stone_card(800), 'Little mana: it shows what is missing')]
        return card_panel(c, items, [[0], [1], [2]], gap=34, cap_h=50)
    add('15-warlock-stones', stones, cls='WARLOCK', title=T('Warlock', 'Stones'), tag='One button for your Healthstone and your Soulstone.',
        points=['Creates the first stone you are missing that your mana can pay for',
                'A plate counts your Soul Shards: NO SHARD when you have none',
                'A card shows what is missing, what it costs and what is still needed',
                'Knows the highest rank; hides itself when both are in your bags. Command: /wst'],
        alt='Warlock Stones: the button, its card and mana bar in three states')

    def seals(c):
        def p(setup, **kw):
            return pal(setup, **kw)
        items = [(p("PL_CAST_SEAL('righteousness'); PL_RUN(7); PL_CAST(20925); PL_AURA(20925, { dur = 10, stacks = 4 }); PL_UPDATE(PL_FIND('Holy Shield'), { stacks = 3 }); PL_RUN(3); PL_SWING(2.6, 0); PL_RUN(1.2)"),
                  'Protection: seal ring, Holy Shield and the swing timer'),
                 (p("SlashCmdList.PALADINSEALS('spec ret'); PL_AURA(19740, { dur = 300 }); PL_CAST_SEAL('righteousness'); PL_RUN(12); PL_AURA(20050, { dur = 30, stacks = 3 }); SET_TARGET(14); PL_RUN(4)",
                    world_extra="LEARN({ 20049 })"), 'Retribution: Vengeance and Hammer of Wrath'),
                 (p("PL_CAST_SEAL('command'); PL_RUN(26.5)"), 'The seal is about to run out: the ring glows red'),
                 (p("PL_RUN(1)", buffs=False), 'Reminders for the blessing, aura and Righteous Fury')]
        return card_panel(c, items, [[0, 1], [2, 3]], gap=34, cap_h=64, cap_size=22)
    add('16-paladin-seals', seals, cls='PALADIN', title=T('Paladin', 'Seals'), tag='Seal ring, Holy Shield or Vengeance, Hammer of Wrath and a swing timer.',
        points=['Retribution or Protection: your choice, or automatic',
                'A seal ring that runs down and glows red when the time is short',
                'A second gauge for Holy Shield charges or Vengeance stacks, and a Hammer of Wrath icon under 20% health',
                'A swing timer bar and reminders for blessing, aura and Righteous Fury. Command: /pseal'],
        alt='Paladin Seals: the seal ring, Holy Shield, Vengeance, Hammer of Wrath, swing timer and reminders')

    return cards


CAM_SCROLL = 7


def pal(setup, world_extra='', saved='nil', buffs=True, style='miami'):
    import ps_sim, ps_preview as ps
    sim = ps_sim.build(style=style, world_extra=world_extra, saved=saved)
    if buffs:
        ps.good_buffs(sim)
    sim.run(setup)
    return gs.paladin_picture(sim)


CAPTIONS = {
    '00-title': ('Addon Suite 3000', 'Fourteen addons for WoW Forever in one synthwave window: tools for mages, warlocks and paladins, plus helpers for every class.'),
    '01-suite-window': ('The Suite Window', 'One window and one minimap button for every addon. Each addon has a page with an ON/OFF switch, its version and its settings, and the changelog opens inside the game. Open it with /suite, /ms or the minimap button.'),
    '02-three-looks': ('Pick Your Look', 'The whole suite comes in three window styles: First Class, Miami and Plain. The look is a setting.'),
    '03-dungeon-upgrades': ('Dungeon Upgrades', 'For all classes. Scans the loot of every dungeon and raid and shows the drops that would upgrade your character, grouped by slot and ranked by what you can expect per run. Respects your armor type. Command: /du'),
    '04-mana-gems': ('Mana Gems', 'For mages. One button conjures the best mana gem your mana can pay for, shows what is missing and what it costs, and hides itself when every gem is in your bags.'),
    '05-intellect-buffs': ('Intellect Buffs', 'For mages. Tracks Arcane Intellect and Arcane Brilliance on your group, skips classes without mana, warns you once when someone needs a rebuff and buffs the next missing player in one click. Command: /intel'),
    '06-mage-scrolls': ('Mage Scrolls', 'For mages. Every mage scroll in your bags in one list, ready to use or still to decipher, with counts. Works in a fight and shows only scrolls for the weapon you hold. Command: /scrolls'),
    '07-trade-food-and-water': ('Trade Food and Water', 'For mages. A water and a food button next to the trade window; hover one to choose the kind from everything you carry, with level and count. Click trades a stack, Shift-click fills every free slot, right-click conjures more. Command: /mt'),
    '08-sheep-focus': ('Sheep Focus', 'For mages. One key to focus, Polymorph and return to your previous target, a second key to re-sheep the focus. The icon and countdown show which polymorph is on the target, and an alert tells you when the sheep breaks, expires, resists or is evaded. Command: /msf'),
    '09-wand-right-click': ('Wand Right-Click', 'For mages, priests and warlocks. Right-click a monster to target it and shoot your wand, while friendly units, NPCs and corpses keep the normal right click. Hold the button and drag to turn the camera too. Command: /mw'),
    '10-mage-library': ('Mage Library', 'For all classes. Track the 40 library books on a bookcase: handed in, carried or missing, with a progress bar for the four reward steps and a next-book card that pins the map and points to the librarian. Command: /mlib'),
    '11-mage-reagents': ('Mage Reagents', 'For mages. Buys your reagents at any vendor: tick a reagent, set a keep-up-to number and only the gap is bought. Stops at your gold, the vendor stock and your bag space. Command: /mreg'),
    '12-mage-portals': ('Mage Portals', 'For mages. Watches the chat for portal requests (English and German) and lists them; one click whispers your price, and a small queue can sit next to the chat. Counts paid portals, runes and gold. Command: /mport'),
    '13-camera-distance': ('Camera Distance', 'For all classes. Sets the maximum camera distance from 15 to 39 yards, and smart zoom moves the camera by itself in a fight, on a mount, indoors, in a city and more. A Peek key looks out to the maximum. Command: /mcam'),
    '14-warlock-drain': ('Warlock Drain', 'For warlocks. One button for Drain Life, Drain Soul and Health Funnel: an enemy below your health percentage gets Drain Soul (with a SOUL badge), otherwise Drain Life, and your own demon gets Health Funnel. Also makes macros for your curses and Corruption. Command: /wd'),
    '15-warlock-stones': ('Warlock Stones', 'For warlocks. One button for your Healthstone and your Soulstone: it creates the first stone you are missing that your mana can pay for, counts your Soul Shards and hides itself when both are in your bags. Command: /wst'),
    '16-paladin-seals': ('Paladin Seals', 'For paladins. A seal ring that glows red when time is short, a second gauge for Holy Shield charges or Vengeance stacks, a Hammer of Wrath icon, a swing timer bar and reminders for blessing, aura and Righteous Fury. Command: /pseal'),
}


def captions(out):
    """a text file with a title and a description for every picture, to paste into the CurseForge gallery"""
    ver = json.load(open(gs.ROOT + '/versions.json')).get('bundle')
    lines = ['Addon Suite 3000 - CurseForge gallery pictures' + (' (v%s)' % ver if ver else ''),
             'All pictures are 1920 x 1080 PNG. Upload them in this order; the first one makes a good main picture.',
             'Each picture has a title and a description below, ready to paste.', '']
    for i, (id_, (title, desc)) in enumerate(sorted(CAPTIONS.items()), 1):
        lines += ['%02d  %s.png' % (i, id_), '    Title:       %s' % title, '    Description: %s' % desc, '']
    path = '%s/CurseForge-Gallery-captions.txt' % out
    with open(path, 'w', newline='\n') as f:
        f.write('\n'.join(lines))
    return path


def build(out, only=None):
    os.makedirs(out, exist_ok=True)
    ga.hero_scene(); ga.feature_scene()
    res = []
    for c in scenes():
        if only and not any(c['id'].startswith(o) for o in only):
            continue
        t0 = time.time()
        img = c['fn'](c)
        p = '%s/%s.png' % (out, c['id'])
        size = ga.save_png(img, p)
        print('%-24s %d bytes  %.1fs' % (c['id'], size, time.time() - t0), flush=True)
        res.append((c, p))
    if not only:
        print('captions: %s' % captions(out))
    return res


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else '/tmp/gallery_out'
    build(out, sys.argv[2:])
