"""The scenes of the Paladin Seals video: the real addon in the widget simulation, stepped frame by frame.  (video_class.py makes the video.)"""
import os, sys, json, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import cv2
import gallery_art as ga
import gallery_icons as gi
import gallery_scenes as gs
import video_lib as vl
from video_lib import W, H, ease, fade

gi.ICON_SIZE = 256                                   # bigger icons for the video
TINT = gs.TINT


def bolder_text(scale_hint=6):
    """the simulation draws the game's text in a light font with a 1 pixel outline; at video size a bold face with an outline that grows with the picture reads better"""
    import wowsim
    from PIL import ImageDraw
    if getattr(wowsim, '_video_text', False):
        return
    wowsim._video_text = True
    orig_font = wowsim.font
    wowsim.font = lambda size, bold=False: orig_font(size, True)
    orig_text = ImageDraw.ImageDraw.text

    def text(self, xy, txt, *a, stroke_width=0, **kw):
        if stroke_width:
            stroke_width = max(1, int(round(stroke_width * bolder_text.k)))
        return orig_text(self, xy, txt, *a, stroke_width=stroke_width, **kw)
    ImageDraw.ImageDraw.text = text
    bolder_text.k = scale_hint * 0.45


bolder_text.k = 2.7


# ------------------------------------------------------------------------------------------------------------------ the gauges, drawn bigger
_ring_cache = {}


def swipe_smooth(cv, win, scale, box, left, total, color):
    """the ring a cooldown draws (what is LEFT is coloured, clockwise from the top), with soft edges at any size"""
    l, t, r, b = box
    wl, wt = win[0], win[1]
    x0, y0 = int(round((l - wl) * scale)), int(round((t - wt) * scale))
    w, h = int(round((r - l) * scale)), int(round((b - t) * scale))
    if w <= 0 or h <= 0 or left <= 0:
        return
    import ps_preview as ps
    key = (w, h)
    if key not in _ring_cache:
        ring = cv2.resize(ps.RING_TEX[..., 3], (w, h), interpolation=cv2.INTER_CUBIC if w > 128 else cv2.INTER_AREA)
        ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
        ang = (np.degrees(np.arctan2(xs + 0.5 - w / 2, -(ys + 0.5 - h / 2))) + 360) % 360
        _ring_cache[key] = (np.clip(ring, 0, 1), ang)
    ring, ang = _ring_cache[key]
    elapsed = (1 - min(1.0, left / total)) * 360
    px_per_deg = (w / 2.0) * 0.82 * math.pi / 180.0
    cov = np.clip((ang - elapsed) * px_per_deg + 0.5, 0, 1)
    a = ring * cov * color[3]
    cx0, cy0 = max(0, x0), max(0, y0)                                 # (a gauge may be cut by the edge of the picture)
    cx1, cy1 = min(cv.shape[1], x0 + w), min(cv.shape[0], y0 + h)
    if cx1 <= cx0 or cy1 <= cy0:
        return
    a = a[cy0 - y0:cy1 - y0, cx0 - x0:cx1 - x0]
    reg = cv[cy0:cy1, cx0:cx1]
    rgb = np.array(color[:3], np.float32)
    reg[:] = rgb * a[..., None] + reg * (1 - a[..., None])


class Pal:
    """a paladin in the simulation, drawn into a window of the screen at a scale"""

    def __init__(self, win, scale, saved='nil', world_extra='', setup='', style='firstclass', bg=TINT):
        import ps_sim
        import ps_preview as ps
        bolder_text(scale)
        bolder_text.k = scale * 0.45
        self.ps = ps
        self.sim = ps_sim.build(klass='PALADIN', saved=saved, world_extra=world_extra, style=style)
        gi.patch(self.sim)
        self.win, self.scale, self.bg = win, scale, bg
        if setup:
            self.sim.run(setup)

    def run(self, code):
        return self.sim.run(code)

    def step(self, dt):
        """advance the simulation; a long step (time-lapse frames) is cut into pieces of at most 0.05 s, like the game's frames"""
        n = max(1, int(math.ceil(dt / 0.05 - 1e-9)))
        self.sim.run("for _ = 1, %d do PL_STEP(%.6f) end" % (n, dt / n))

    def image(self, win=None, scale=None):
        ps = self.ps
        ps.ICONS = {}
        ps.BG = self.bg
        ps.SCALE = scale or self.scale
        bolder_text.k = ps.SCALE * 0.45
        ps.swipe = swipe_smooth
        return ps.picture(self.sim, win or self.win)

    def rect(self, expr):
        return gs.rect(self.sim, expr)

    def px(self, gx, gy, win=None):
        """a point of the game screen -> pixels of image()"""
        w = win or self.win
        return ((gx - w[0]) * self.scale, (gy - w[1]) * self.scale)


GOOD = "PL_AURA(20217, { dur = 3600 }); PL_AURA(7294, { dur = 3600 }); PL_AURA(25780, { dur = 3600 })"      # blessing, aura, Righteous Fury


# ------------------------------------------------------------------------------------------------------------------ a card for a live picture
class Card:
    """a rounded dark card with a faint neon edge; the shadow and glow are drawn once into the stage (bake), the picture every frame (draw)"""

    def __init__(self, w, h, r=22):
        self.w, self.h, self.r = w, h, r
        self.mask = ga.rr_mask(w, h, r)
        inner = np.zeros((h, w), np.float32)
        inner[2:h - 2, 2:w - 2] = ga.rr_mask(w - 4, h - 4, max(2, r - 2))
        self.ring = np.clip(self.mask - inner, 0, 1)[..., None]
        self.col = (ga.border_gradient(w, h, vl.PINK, vl.CYAN) * 0.55).astype(np.float32)

    def bake(self, dst, x, y):
        w, h, r = self.w, self.h, self.r
        ga.shadow(dst, x, y, w, h, r, grow=8, dy=18, k=0.7, blur=28)
        edge = np.clip(self.mask - np.pad(ga.rr_mask(w - 8, h - 8, max(2, r - 4)), 4), 0, 1)
        gl = np.zeros((h + 80, w + 80, 3), np.float32)
        gl[40:40 + h, 40:40 + w] = ga.border_gradient(w, h, vl.PINK, vl.CYAN) * edge[..., None]
        ga.screen(dst, cv2.GaussianBlur(gl, (0, 0), 9) * 0.9, x - 40, y - 40)

    def draw(self, dst, x, y, img, alpha=1.0):
        h, w = self.h, self.w
        if img.shape[0] != h or img.shape[1] != w:
            img = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)
        blend = img * (1 - self.ring) + self.col * self.ring
        ga.over(dst, blend, self.mask * alpha, x, y)


class Callouts:
    """labels with a neon line to a point of a picture; the label text is baked into the stage, the line is laid over the live picture"""

    def __init__(self, bg, avoid=None):
        self.bg = bg
        self.avoid = avoid                      # (x0, x1) of the live card: the label's patch must not cover it
        self.items = []

    def add(self, text, target, label, color=(0.4, 0.95, 1.0), size=31, align='ma'):
        tx, ty = target
        lx, ly = label
        c = np.array(color, np.float32)
        w = ga.text_width(text, size, 'Bold', tracking=1.5)
        avail = (W - 24 - lx) if align[0] == 'l' else ((lx - 24) if align[0] == 'r' else 2 * min(lx - 24, W - 24 - lx))
        while w > avail and size > 22:                         # a label that would run off the picture gets a smaller type
            size -= 1
            w = ga.text_width(text, size, 'Bold', tracking=1.5)
        bx = lx - (w / 2 if align[0] == 'm' else (0 if align[0] == 'l' else w))
        by0, by1 = ly - 8, ly + size * 1.25 + 8
        if tx < bx - 10:                                     # the point is left of the label: the line leaves its left side
            ex, ey = bx - 14, ly + size * 0.62
        elif tx > bx + w + 10:
            ex, ey = bx + w + 14, ly + size * 0.62
        else:
            ex = min(max(tx, bx - 8), bx + w + 8)
            ey = by1 if ty > by1 else by0
        # the text patch: drawn on a copy of the stage (the stage is the same under it in every frame)
        pad = 60
        px0, py0 = int(max(0, bx - pad)), int(max(0, ly - pad))
        px1, py1 = int(min(W, bx + w + pad)), int(min(H, ly + size * 1.25 + pad))
        if self.avoid and len(self.avoid) == 4:                  # the live card as a rectangle: the label may sit on any side of it
            ax0, ay0, ax1, ay1 = self.avoid
            if ly + size * 1.25 < ay0 + 20:
                py1 = min(py1, int(ay0) - 2)
            elif ly > ay1 - 20:
                py0 = max(py0, int(ay1) + 2)
            elif bx + w / 2 < ax0:
                px1 = min(px1, int(ax0) - 2)
            elif bx + w / 2 > ax1:
                px0 = max(px0, int(ax1) + 2)
        elif self.avoid:
            if bx + w / 2 < self.avoid[0]:
                px1 = min(px1, int(self.avoid[0]) - 2)
            elif bx + w / 2 > self.avoid[1]:
                px0 = max(px0, int(self.avoid[1]) + 2)
        on = self.bg[py0:py1, px0:px1].copy()
        tmp = np.zeros((py1 - py0, px1 - px0, 3), np.float32)
        tmp[:] = on
        ga.text_at(tmp, lx - px0, ly - py0, text, size, 'Bold', tuple(np.clip(c * 1.1 + 0.25, 0, 1)), tracking=1.5, anchor=align, glow=tuple(c), shadow_k=0.9)
        # the line and the dot
        x0, x1 = max(0, int(min(ex, tx)) - 30), min(W, int(max(ex, tx)) + 30)
        y0, y1 = max(0, int(min(ey, ty)) - 30), min(H, int(max(ey, ty)) + 30)
        ov = np.zeros((y1 - y0, x1 - x0), np.float32)
        cv2.line(ov, (int(ex - x0), int(ey - y0)), (int(tx - x0), int(ty - y0)), 1.0, 3, cv2.LINE_AA)
        cv2.circle(ov, (int(tx - x0), int(ty - y0)), 7, 1.0, -1, cv2.LINE_AA)
        glow = cv2.GaussianBlur(ov, (0, 0), 6)
        layer = c * np.clip(glow * 1.2, 0, 1)[..., None] + np.clip(c * 1.1 + 0.15, 0, 1) * ov[..., None]
        self.items.append(dict(patch=(px0, py0, px1, py1), on=tmp, off=on, line=(x0, y0, layer.astype(np.float32))))
        return len(self.items) - 1

    def draw(self, img, i, a):
        if a <= 0.004:
            return
        it = self.items[i]
        px0, py0, px1, py1 = it['patch']
        img[py0:py1, px0:px1] = it['off'] * (1 - a) + it['on'] * a
        x0, y0, layer = it['line']
        ga.screen(img, layer * a, x0, y0)


# ------------------------------------------------------------------------------------------------------------------ small drawing helpers
def tag(img, text, x, y, color=(1.0, 0.8, 0.35), size=26, a=1.0, anchor='la'):
    """a small tag on the stage (e.g. TIME-LAPSE)"""
    if a <= 0.004:
        return
    ga.text_at(img, x, y, text, size, 'Bold', tuple(np.clip(np.array(color) * 1.1 + 0.2, 0, 1)), tracking=3.0, anchor=anchor, glow=color, shadow_k=0.9, alpha=a)



# ------------------------------------------------------------------------------------------------------------------ what a scene needs to know
class Ctx:
    """the narration lengths and sentence times, and a few shared pictures"""

    def __init__(self, voice_dir, durs):
        self.dir, self.D = voice_dir, durs
        self._seg = {}

    def seg(self, item):
        if item not in self._seg:
            self._seg[item] = [(float(a), float(b)) for a, b in vl.segments('%s/n_%s.wav' % (self.dir, item))]
        return self._seg[item]

    def chain(self, items, start=0.7, gap=0.5):
        """the times (inside a scene) at which the narration items start, one after the other -> ({item: t}, time of the last word)"""
        t, off = start, {}
        for it in items:
            off[it] = t
            t += self.D[it] + gap
        return off, t - gap


def cursor(img, x, y, press=0.0, a=1.0):
    """a mouse pointer (a white arrow) at (x, y); press 0..1 draws a ring that spreads out from the tip (a click)"""
    if a <= 0.004:
        return
    pts = np.array([[0, 0], [0, 30], [7, 23], [12, 35], [17, 33], [12, 21], [22, 21]], np.float32) * 1.25
    x0, y0 = int(x) - 40, int(y) - 40
    ov = np.zeros((140, 140), np.float32)
    off = np.array([40, 40], np.float32) + np.array([x - int(x), y - int(y)], np.float32)
    P = np.round((pts + off) * 8).astype(np.int32)
    sh = np.zeros_like(ov)
    cv2.fillPoly(sh, [P + 24], 1.0, cv2.LINE_AA, shift=3)
    sh = cv2.GaussianBlur(sh, (0, 0), 3)
    reg = img[max(0, y0):y0 + 140, max(0, x0):x0 + 140]
    if reg.shape[0] < 140 or reg.shape[1] < 140 or y0 < 0 or x0 < 0:
        return
    reg *= (1 - 0.55 * sh[..., None] * a)
    fill = np.zeros_like(ov)
    cv2.fillPoly(fill, [P], 1.0, cv2.LINE_AA, shift=3)
    edge = np.zeros_like(ov)
    cv2.polylines(edge, [P], True, 1.0, 3, cv2.LINE_AA, shift=3)
    if press > 0.01:
        ring = np.zeros_like(ov)
        cv2.circle(ring, (int(off[0] * 8), int(off[1] * 8)), int((10 + 52 * press) * 8), 1.0, 3, cv2.LINE_AA, shift=3)
        ring = cv2.GaussianBlur(ring, (0, 0), 1.2) * (1 - press) * 0.9
        reg[:] = reg * (1 - ring[..., None]) + np.array([0.4, 0.95, 1.0], np.float32) * ring[..., None]
    reg[:] = reg * (1 - edge[..., None] * a) + edge[..., None] * a * 0.05
    reg[:] = reg * (1 - fill[..., None] * a) + fill[..., None] * a
    reg[:] = np.clip(reg, 0, 1)


def smoothstep_path(pts, t):
    """pts: [(t, x, y), ...] -> the position at t (eased between the points)"""
    if t <= pts[0][0]:
        return pts[0][1], pts[0][2]
    for (t0, x0, y0), (t1, x1, y1) in zip(pts, pts[1:]):
        if t <= t1:
            k = ease((t - t0) / max(1e-6, t1 - t0))
            return x0 + (x1 - x0) * k, y0 + (y1 - y0) * k
    return pts[-1][1], pts[-1][2]


def make_warp(points, rates_end=None):
    """a rate (seconds of the game per second of the video) that is linear between (t, rate) points -> elapsed(t) as a function"""
    ts = np.arange(0, 200 * 30 + 1) / 30.0
    rate = np.interp(ts, [p[0] for p in points], [p[1] for p in points])
    el = np.concatenate([[0], np.cumsum((rate[1:] + rate[:-1]) / 2 / 30.0)])
    return lambda t: float(np.interp(t, ts, el)), lambda t: float(np.interp(t, ts, rate))


class Live:
    """the part every live scene has in common: the stage, a card with the simulation in it, the callouts"""

    def __init__(self, head, pal_args, card_wh=(900, 720), cls='PALADIN'):
        self.bg = vl.stage(cls, head[0], head[1] if len(head) > 1 else None)
        self.cw, self.ch = card_wh
        self.cx, self.cy = (W - self.cw) // 2, int(585 - self.ch / 2)
        self.lx, self.rx = self.cx - 40, self.cx + self.cw + 40          # where the labels on the left (right-aligned) and on the right (left-aligned) start
        self.card = Card(self.cw, self.ch)
        self.card.bake(self.bg, self.cx, self.cy)
        self.pal_args = pal_args
        self.pal = None
        self.co = Callouts(self.bg, (self.cx, self.cx + self.cw))

    def start(self):
        self.pal = Pal(**self.pal_args)
        return self.pal

    def px(self, gx, gy):
        """a point of the game screen -> a point of the video picture"""
        x, y = self.pal.px(gx, gy)
        return self.cx + x, self.cy + y

    def render(self, extra=None):
        img = self.bg.copy()
        pic = self.pal.image()
        self.card.draw(img, self.cx, self.cy, pic)
        return img


SOLO = "{ shield = false, vengeance = false, hammer = false, swing = false, reminders = false, lowWarn = 7 }"


# ------------------------------------------------------------------------------------------------------------------ the scenes
def scene_seal(S):
    items = ['p_seal0', 'p_seal1', 'p_seal2', 'p_seal3']
    off, last = S.chain(items, 0.8, 0.55)
    sg = {k: S.seg(k) for k in items}
    T_red = off['p_seal1'] + sg['p_seal1'][1][0] + 0.2                 # the glow starts as "when time is short" begins
    T_rc = off['p_seal2'] + sg['p_seal2'][0][1] - 0.8                   # the seal is cast again: "the ring starts over"
    T_sw1 = off['p_seal2'] + sg['p_seal2'][1][0] + 0.55                 # "another seal"
    T_sw2 = T_sw1 + 1.9
    T_fight = off['p_seal3'] + 0.35
    T_gone = off['p_seal3'] + sg['p_seal3'][0][1] - 1.9                 # the gauge says NO SEAL as "no seal" is about to be said
    LOW = 7.0
    # the rate of the game's time: slow at first, a time-lapse in the middle, real time for the last seconds before the glow
    def build_warp(R):
        return make_warp([(0, 0), (0.9, 0), (0.95, 1), (2.0, 1), (3.2, R), (T_red - 2.0, R), (T_red, 1), (200, 1)])
    lo, hi = 1.0, 12.0
    for _ in range(40):
        mid = (lo + hi) / 2
        el, _r = build_warp(mid)
        if el(T_red) < 30 - LOW:
            lo = mid
        else:
            hi = mid
    elapsed, rate = build_warp((lo + hi) / 2)
    dur = last + 1.1

    def make():
        L = Live(('Seal', 'ring'), dict(win=(892.5, 622, 1027.5, 730), scale=6.667, saved=SOLO, setup=GOOD), card_wh=(900, 720))
        pal = L.start()
        pal.run("PL_CAST_SEAL('righteousness')")
        c = pal.px(960, 670)
        # callouts (target: a point of the ring picture, label: where the text goes)
        def at(dx, dy):
            return (L.cx + c[0] + dx, L.cy + c[1] + dy)
        co_icon = L.co.add('SEAL ICON', at(-105, -80), (L.lx, L.cy + 150), (1.0, 0.82, 0.38), align='ra')
        co_ring = L.co.add('RING: TIME LEFT', at(205, -125), (L.rx, L.cy + 130), (0.4, 0.95, 1.0), align='la')
        co_sec = L.co.add('SECONDS', at(-45, 8), (L.lx, L.cy + 330), (1.0, 1.0, 1.0), align='ra')
        co_red = L.co.add('RED GLOW: HURRY', at(190, 160), (L.rx, L.cy + 530), (1.0, 0.35, 0.4), align='la')
        co_none = L.co.add('NO SEAL!', at(-100, 275), (L.lx, L.cy + 600), (1.0, 0.35, 0.4), align='ra')
        st = dict(last_el=0.0, done=set(), fight=False)

        def frame(t):
            # advance the game
            el = elapsed(t)
            if t >= T_rc and 'rc' not in st['done']:
                st['done'].add('rc'); pal.run("PL_CAST_SEAL('righteousness')"); st['rc_el'] = el
            if t >= T_sw1 and 'sw1' not in st['done']:
                st['done'].add('sw1'); pal.run("PL_CAST_SEAL('command')")
            if t >= T_sw2 and 'sw2' not in st['done']:
                st['done'].add('sw2'); pal.run("PL_CAST_SEAL('wisdom')")
            if t >= T_fight and 'fight' not in st['done']:
                st['done'].add('fight'); pal.run("PCOMBAT(true)")
            if t >= T_gone and 'gone' not in st['done']:
                st['done'].add('gone'); pal.run("PL_REMOVE(PL_FIND('Seal of Wisdom'))")
            dt = el - st['last_el']
            st['last_el'] = el
            if dt > 0:
                pal.step(dt)
            img = L.render()
            # the callouts: each stays while its words are spoken
            L.co.draw(img, co_icon, fade(t, off['p_seal0'] + 0.8, off['p_seal0'] + 3.2, 0.35))
            L.co.draw(img, co_ring, fade(t, off['p_seal0'] + 2.3, off['p_seal1'] + 0.2, 0.35))
            L.co.draw(img, co_sec, fade(t, off['p_seal1'] + 0.05, off['p_seal1'] + sg['p_seal1'][0][1] + 0.7, 0.35))
            L.co.draw(img, co_red, fade(t, T_red, T_rc + 0.4, 0.35))
            L.co.draw(img, co_none, fade(t, T_gone + 0.3, dur, 0.35))
            r = rate(t) if t < T_rc else 1.0
            ta = ease((r - 1.6) / 1.2) * (1 if t < T_red - 0.2 else 0)
            tag(img, 'TIME-LAPSE', L.cx + L.cw - 24, L.cy + 24, (1.0, 0.8, 0.35), 24, ta, anchor='ra')
            if t >= T_fight:
                tag(img, 'IN COMBAT', L.cx + 28, L.cy + 24, (1.0, 0.4, 0.35), 24, ease((t - T_fight) / 0.3))
            return img
        return frame

    caps = [('Your seal: icon, ring and seconds', off['p_seal0'] + 0.2, off['p_seal1'] + 1.4),
            ('The ring glows red when time is short', T_red - 0.2, T_rc + 0.3),
            ('Cast it again: the ring starts over', T_rc + 0.3, off['p_seal2'] + sg['p_seal2'][1][0] - 0.1),
            ('Switch seals: the icon follows', off['p_seal2'] + sg['p_seal2'][1][0], off['p_seal3'] - 0.2),
            ('In a fight: NO SEAL warns you', off['p_seal3'], dur - 0.2)]
    return vl.scene('seal', make, [(i, off[i]) for i in items], caps, tail=0.0, min_dur=dur, chapter='Seal timer')


def neon_rect(img, x0, y0, x1, y1, a, color=(0.4, 0.95, 1.0), r=14, lw=4):
    """a pulsing neon outline round a part of a picture"""
    if a <= 0.004:
        return
    pad = 40
    X0, Y0, X1, Y1 = int(x0 - pad), int(y0 - pad), int(x1 + pad), int(y1 + pad)
    X0, Y0 = max(0, X0), max(0, Y0)
    X1, Y1 = min(W, X1), min(H, Y1)
    ov = np.zeros((Y1 - Y0, X1 - X0), np.float32)
    cv2.rectangle(ov, (int(x0 - X0), int(y0 - Y0)), (int(x1 - X0), int(y1 - Y0)), 1.0, lw, cv2.LINE_AA)
    glow = cv2.GaussianBlur(ov, (0, 0), 7)
    c = np.array(color, np.float32)
    layer = c * np.clip(glow * 1.6, 0, 1)[..., None] + np.clip(c * 1.1 + 0.15, 0, 1) * ov[..., None]
    ga.screen(img, layer * a, X0, Y0)


_pages = {}


def suite_page(extra=None, scroll=0, scale=2):
    key = (extra, scroll, scale)
    if key not in _pages:
        import ps_sim
        _pages[key] = gs.hub_page(lambda: ps_sim.build(style='firstclass'), 'PaladinSeals', scroll=scroll, scale=scale, real=('PaladinSeals',), extra=extra)
    return _pages[key]


def view_matrix(cx, cy, width, out_w, out_h):
    s = out_w / float(width)
    return np.array([[s, 0, out_w / 2 - cx * s], [0, s, out_h / 2 - cy * s]], np.float32)


def warp(img, M, out_w, out_h):
    return cv2.warpAffine(img, M, (out_w, out_h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def lerp_view(a, b, k):
    """views are (cx, cy, width); a smooth move between two of them (the zoom is blended in the log of the width)"""
    k = ease(k)
    return (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, math.exp(math.log(a[2]) + (math.log(b[2]) - math.log(a[2])) * k))


def scene_hub(S):
    items = ['p_hub0', 'p_hub1']
    off, last = S.chain(items, 0.6, 0.5)
    dur = last + 1.0
    VW, VH = 1500, 750
    VX, VY = (W - VW) // 2, 205
    V_ALL = (780, 390, 1560)                  # the whole window, from its top edge
    V_TOP = (1000, 450, 1100)                 # the page: description and the on-off switch
    V_SPEC = (1000, 450, 1100)                # the page scrolled: switch, specialization, gauges
    t_top = off['p_hub0'] + 1.5
    t_spec = off['p_hub1'] - 0.35

    def make():
        pages0 = [suite_page(x, 0) for x in (None, "PaladinSealsDB.spec = 'ret'; PaladinSeals.Apply()", "PaladinSealsDB.spec = 'prot'; PaladinSeals.Apply()")]
        pages3 = [suite_page(x, 3) for x in (None, "PaladinSealsDB.spec = 'ret'; PaladinSeals.Apply()", "PaladinSealsDB.spec = 'prot'; PaladinSeals.Apply()")]
        bg = vl.stage('PALADIN', 'Suite', 'window')
        card = Card(VW, VH)
        card.bake(bg, VX, VY)
        rects0 = dict(entry=(56, 685, 424, 748), on=(504, 417, 648, 472))
        rects3 = dict(on=(504, 176, 648, 232), spec=(1104, 368, 1392, 420))

        def frame(t):
            t1 = off['p_hub1']
            if t < t_top:
                v = V_ALL
            elif t < t_spec:
                v = lerp_view(V_ALL, V_TOP, (t - t_top) / 1.1)
            else:
                v = V_SPEC
            M = view_matrix(v[0], v[1], v[2], VW, VH)
            k_scroll = ease((t - t_spec) / 0.45)                    # the page scrolls down to the specialization
            ks = [1.0, 0.0, 0.0]
            kb = ease((t - (t1 + 0.7)) / 0.25) * (1 - ease((t - (t1 + 1.5)) / 0.25))
            kc = ease((t - (t1 + 1.5)) / 0.25) * (1 - ease((t - (t1 + 2.35)) / 0.25))
            ks = [1 - kb - kc, kb, kc]

            def mix_pages(pages):
                pic = None
                for kk, pg in zip(ks, pages):
                    if kk > 0.002:
                        w = warp(pg, M, VW, VH) * kk
                        pic = w if pic is None else pic + w
                return pic
            pic = mix_pages(pages0) if k_scroll < 0.999 else None
            if k_scroll > 0.001:
                p3 = mix_pages(pages3)
                pic = p3 if pic is None else pic * (1 - k_scroll) + p3 * k_scroll
            img = bg.copy()
            card.draw(img, VX, VY, pic)

            def rr(rect):
                x0, y0, x1, y1 = rect
                p0 = M @ np.array([x0, y0, 1.0], np.float32)
                p1 = M @ np.array([x1, y1, 1.0], np.float32)
                return VX + p0[0], VY + p0[1], VX + p1[0], VY + p1[1]
            pulse = 0.65 + 0.35 * math.sin(t * 7.0)
            neon_rect(img, *rr(rects0['entry']), fade(t, off['p_hub0'] + 0.5, off['p_hub0'] + 1.8, 0.3) * pulse * (1 - k_scroll), (1.0, 0.82, 0.38))
            neon_rect(img, *rr(rects0['on']), fade(t, off['p_hub0'] + 3.0, t_spec + 0.1, 0.3) * pulse * (1 - k_scroll), (0.4, 1.0, 0.6))
            neon_rect(img, *rr(rects3['spec']), fade(t, t1 + 0.2, dur - 0.1, 0.3) * pulse * k_scroll, (0.4, 0.95, 1.0))
            return img
        return frame
    caps = [('Paladin Seals in the suite window', off['p_hub0'] + 0.2, off['p_hub0'] + S.D['p_hub0'] + 0.2),
            ('Retribution, Protection or automatic', off['p_hub1'] + 0.1, off['p_hub1'] + S.D['p_hub1'] + 0.4)]
    return vl.scene('hub', make, [(i, off[i]) for i in items], caps, tail=1.0, chapter='In the suite window')


def target_plate(img, x, y, hp, name='Mangy Wolf', a=1.0, w=440):
    """a made-up target frame (name, health bar with the 20% mark) -- the game's own frame is not part of the addon"""
    if a <= 0.004:
        return
    h = 118
    tmp = img if a >= 1 else img.copy()
    ga.glass(tmp, x, y, w, h, r=22, alpha=0.72, glow=0.6)
    ga.text_at(tmp, x + 28, y + 14, 'TARGET', 18, 'Bold', (0.75, 0.85, 1.0), tracking=4.0, glow=(0.3, 0.6, 1.0), shadow_k=0.8)
    ga.text_at(tmp, x + 28, y + 36, name, 32, 'Bold', (1, 1, 1), shadow_k=0.9)
    bx0, by0, bw, bh = x + 28, y + 82, w - 56, 20
    ov = np.zeros((bh, bw, 3), np.float32)
    ov[:] = (0.10, 0.06, 0.16)
    fw = int(bw * max(0, min(100, hp)) / 100.0)
    low = hp <= 20
    col = np.array((0.95, 0.25, 0.25) if not low else (1.0, 0.55, 0.15), np.float32)
    if fw > 0:
        ov[:, :fw] = col * (0.75 + 0.25 * np.linspace(1, 0, bh, dtype=np.float32)[:, None, None])
    mk = int(bw * 0.2)
    ov[:, mk - 1:mk + 1] = (1, 1, 1)
    ga.over(tmp, ov, ga.rr_mask(bw, bh, 8), bx0, by0)
    ga.text_at(tmp, x + w - 28, y + 28, '%d%%' % int(round(hp)), 40, 'ExtraBold', (1, 1, 1) if not low else (1.0, 0.8, 0.4), anchor='ra', shadow_k=0.9)
    ga.text_at(tmp, bx0 + mk, by0 + bh + 6, '20%', 16, 'Bold', (0.85, 0.9, 1.0), tracking=1.0, anchor='ma', shadow_k=0.8)
    if a < 1:
        img[:] = img * (1 - a) + tmp * a


def scene_gauge(S):
    items = ['p_gauge0', 'p_gauge1']
    off, last = S.chain(items, 0.6, 0.5)
    g0, g1 = S.seg('p_gauge0'), S.seg('p_gauge1')
    T_show = off['p_gauge0'] + 0.15
    T_hs = off['p_gauge0'] + g0[1][0] + 0.25                        # "Protection gets Holy Shield"
    T_ret = off['p_gauge1'] - 0.15
    T_v = off['p_gauge1'] + 0.45
    dur = last + 1.4
    SAVED = "{ shield = false, vengeance = false, hammer = false, swing = false, reminders = false }"

    def make():
        L = Live(('Shield', '& Vengeance'), dict(win=(894, 618, 1070, 722), scale=5.11, saved=SAVED, world_extra="LEARN({ 20049 })", setup=GOOD), card_wh=(900, 530))
        pal = L.start()
        pal.run("SlashCmdList.PALADINSEALS('spec prot'); PL_CAST_SEAL('righteousness'); PL_RUN(2, 0.1)")
        sx, sy = L.px(1033, 674)
        co_second = L.co.add('SECOND GAUGE', (sx + 30, sy - 40), (L.rx, sy - 80), (0.4, 0.95, 1.0), align='la')
        co_hs = L.co.add('HOLY SHIELD: CHARGES', (sx + 52, sy + 40), (L.rx, sy), (0.45, 0.65, 1.0), align='la')
        co_v = L.co.add('VENGEANCE: STACKS', (sx + 52, sy + 40), (L.rx, sy), (1.0, 0.45, 0.4), align='la')
        st = dict(done=set(), last=0.0)

        def frame(t):
            dt = t - st['last']
            st['last'] = t
            if t >= T_show and 'show' not in st['done']:
                st['done'].add('show'); pal.run("PaladinSealsDB.shield = true; PaladinSeals.Apply()")
            if t >= T_hs and 'hs' not in st['done']:
                st['done'].add('hs'); pal.run("PL_CAST(20925); hs = PL_AURA(20925, { dur = 10, stacks = 4 })")
            for i, tt in enumerate((T_hs + 0.95, T_hs + 1.7)):
                if t >= tt and ('b%d' % i) not in st['done']:
                    st['done'].add('b%d' % i); pal.run("PL_UPDATE(hs, { stacks = %d })" % (3 - i))
            if t >= T_ret and 'ret' not in st['done']:
                st['done'].add('ret')
                pal.run("PL_REMOVE(PL_FIND('Holy Shield')); PaladinSealsDB.vengeance = true; SlashCmdList.PALADINSEALS('spec ret')")
            if t >= T_v and 'v' not in st['done']:
                st['done'].add('v'); pal.run("vg = PL_AURA(20050, { dur = 30, stacks = 1 })")
            for i, tt in enumerate((T_v + 0.8, T_v + 1.5)):
                if t >= tt and ('v%d' % i) not in st['done']:
                    st['done'].add('v%d' % i); pal.run("PL_UPDATE(vg, { stacks = %d })" % (2 + i))
            if dt > 0:
                pal.step(dt)
            img = L.render()
            L.co.draw(img, co_second, fade(t, T_show + 0.2, T_hs - 0.1, 0.3))
            L.co.draw(img, co_hs, fade(t, T_hs, T_ret - 0.1, 0.3))
            L.co.draw(img, co_v, fade(t, T_v, dur, 0.3))
            return img
        return frame
    caps = [('A second gauge beside the ring', off['p_gauge0'] + 0.1, T_hs - 0.2),
            ('Protection: Holy Shield and its charges', T_hs - 0.1, off['p_gauge0'] + S.D['p_gauge0'] + 0.3),
            ('Retribution: Vengeance and its stacks', off['p_gauge1'] - 0.1, dur - 0.1)]
    return vl.scene('gauge', make, [(i, off[i]) for i in items], caps, tail=0.0, min_dur=dur, chapter='Shield and Vengeance')


def scene_ham(S):
    item = 'p_ham0'
    off = 0.7
    sg = S.seg(item)
    D = S.D[item]
    T20 = off + 2.75                                                  # "twenty percent"
    dur = off + D + 1.6

    def hp_at(t):
        if t < off - 0.2:
            return 100.0
        if t < T20:
            k = (t - (off - 0.2)) / (T20 - (off - 0.2))
            return 100 - 80 * (k ** 1.15)
        return max(11.0, 20 - 9 * min(1.0, (t - T20) / 1.4))

    def make():
        saved = "{ shield = false, swing = false, reminders = false }"
        L = Live(('Hammer of', 'Wrath'), dict(win=(872, 560, 1064, 724), scale=4.4, saved=saved, world_extra="LEARN({ 20049 })", setup=GOOD), card_wh=(845, 722))
        pal = L.start()
        pal.run("SlashCmdList.PALADINSEALS('spec ret'); PL_CAST_SEAL('righteousness'); PL_AURA(20050, { dur = 300, stacks = 2 }); SET_TARGET(100); PL_RUN(2, 0.1)")
        hx, hy = L.px(960, 600)
        co_h = L.co.add('HAMMER OF WRATH', (hx + 50, hy), (L.rx, hy - 18), (1.0, 0.82, 0.38), align='la')
        st = dict(last=0.0)

        def frame(t):
            dt = t - st['last']
            st['last'] = t
            hp = hp_at(t)
            pal.run("SET_TARGET_HP(%.2f)" % hp)
            if dt > 0:
                pal.step(dt)
            img = L.render()
            target_plate(img, 70, L.cy + 70, hp, a=ease((t - 0.1) / 0.4), w=L.cx - 130)
            L.co.draw(img, co_h, fade(t, T20 + 0.5, dur, 0.3))
            return img
        return frame
    caps = [('Target at 20% health or less: Hammer of Wrath', off + 0.2, dur - 0.1)]
    return vl.scene('ham', make, [(item, off)], caps, tail=0.0, min_dur=dur, chapter='Hammer of Wrath')


def scene_swing(S):
    items = ['p_swing0', 'p_swing1']
    off, last = S.chain(items, 0.6, 0.5)
    LEN = 3.0
    swings = [0.5, 3.5, 6.5]
    T_out = 8.1                                                        # combat ends
    dur = max(last + 1.0, 11.3)

    def make():
        saved = "{ shield = false, vengeance = false, hammer = false, reminders = false }"
        L = Live(('Swing', 'timer'), dict(win=(868, 620, 1052, 744), scale=4.9, saved=saved, world_extra="WEAPON.speed = 3.0", setup=GOOD), card_wh=(900, 608))
        pal = L.start()
        pal.run("PL_CAST_SEAL('righteousness'); PL_RUN(1, 0.1)")
        bx, by = L.px(960, 727)
        co_bar = L.co.add('SWING TIMER', (bx - 150, by - 4), (L.lx, by - 18), (1.0, 0.8, 0.28), align='ra')
        co_sec = L.co.add('SECONDS LEFT', (bx - 50, by), (L.lx, by - 108), (1.0, 1.0, 1.0), align='ra')
        co_or = L.co.add('ORANGE: SWING SOON', (bx + 120, by - 2), (L.rx, by - 18), (1.0, 0.55, 0.18), align='la')
        st = dict(done=set(), last=0.0)

        def frame(t):
            dt = t - st['last']
            st['last'] = t
            if t >= 0.2 and 'fight' not in st['done']:
                st['done'].add('fight'); pal.run("PCOMBAT(true)")
            for i, ts in enumerate(swings):
                if t >= ts and ('s%d' % i) not in st['done']:
                    st['done'].add('s%d' % i); pal.run("PL_SWING(%.2f, 0)" % LEN)
            if t >= T_out and 'out' not in st['done']:
                st['done'].add('out'); pal.run("PCOMBAT(false)")
            if dt > 0:
                pal.step(dt)
            img = L.render()
            L.co.draw(img, co_bar, fade(t, off['p_swing0'] + 0.4, off['p_swing0'] + 2.6, 0.3))
            L.co.draw(img, co_sec, fade(t, off['p_swing0'] + 2.7, off['p_swing1'] - 0.1, 0.3))
            L.co.draw(img, co_or, max(fade(t, 5.5, 7.0, 0.25), fade(t, 8.8, 10.3, 0.25)))
            if 0.2 <= t < T_out:
                tag(img, 'IN COMBAT', L.cx + 28, L.cy + 24, (1.0, 0.4, 0.35), 24, ease((t - 0.2) / 0.3) * ease((T_out - t) / 0.3))
            return img
        return frame
    caps = [('Swing timer: fills until your next swing', off['p_swing0'] + 0.1, off['p_swing0'] + S.D['p_swing0'] + 0.3),
            ('Orange at the end, gone when you stop', off['p_swing1'] + 0.1, dur - 0.2)]
    return vl.scene('swing', make, [(i, off[i]) for i in items], caps, tail=0.0, min_dur=dur, chapter='Swing timer')


def scene_rem(S):
    items = ['p_rem0', 'p_rem1']
    off, last = S.chain(items, 0.6, 0.5)
    r0 = S.seg('p_rem0')
    o0, o1 = off['p_rem0'], off['p_rem1']
    T_rm = [o0 + 0.9, o0 + 1.7, o0 + 2.4]
    T_c1, T_c2 = o0 + r0[1][0] + 0.55, o0 + r0[1][0] + 1.35
    T_fight, T_back = o1 + 0.15, o1 + 1.7
    dur = last + 1.2
    centers = [(919, 755), (960, 755), (1001, 755)]
    row_after_click = [(919, 755), (919, 755)]                          # (after one button is gone the next one moves to the left)

    def make():
        saved = "{ vengeance = false, hammer = false, swing = false }"
        L = Live(('Missing', 'buffs'), dict(win=(886, 622, 1074, 782), scale=4.4, saved=saved, setup=GOOD), card_wh=(827, 704))
        pal = L.start()
        pal.run("PL_CAST_SEAL('righteousness'); PL_AURA(20925, { dur = 900, stacks = 4 }); PL_RUN(1, 0.1)")
        px3 = [L.px(*c) for c in centers]
        co_r = L.co.add('REMINDER BUTTONS', (px3[2][0] + 40, px3[2][1] - 6), (L.rx, px3[2][1] - 18), (0.4, 0.95, 1.0), align='la')
        names = ['Blessing of Kings', 'Retribution Aura', 'Righteous Fury']
        ids = [20217, 7294, 25780]
        st = dict(done=set(), last=0.0)
        path = [(0, px3[0][0] + 330, px3[0][1] + 120),
                (T_c1 - 1.0, px3[0][0] + 330, px3[0][1] + 120), (T_c1 - 0.15, px3[0][0], px3[0][1]), (T_c1 + 0.5, px3[0][0], px3[0][1]),
                (T_c2 - 0.5, px3[0][0], px3[0][1]), (T_c2 - 0.1, px3[0][0], px3[0][1]), (T_c2 + 0.9, px3[0][0] + 330, px3[0][1] + 120)]

        def frame(t):
            dt = t - st['last']
            st['last'] = t
            for i, ts in enumerate(T_rm):
                if t >= ts and ('rm%d' % i) not in st['done']:
                    st['done'].add('rm%d' % i); pal.run("PL_REMOVE(PL_FIND('%s'))" % names[i])
            if t >= T_c1 and 'c1' not in st['done']:
                st['done'].add('c1'); pal.run("PL_AURA(20217, { dur = 3600 })")
            if t >= T_c2 and 'c2' not in st['done']:
                st['done'].add('c2'); pal.run("PL_AURA(7294, { dur = 3600 })")
            if t >= T_fight and 'fight' not in st['done']:
                st['done'].add('fight'); pal.run("PCOMBAT(true)")
            if t >= T_back and 'back' not in st['done']:
                st['done'].add('back'); pal.run("PCOMBAT(false)")
            if dt > 0:
                pal.step(dt)
            img = L.render()
            L.co.draw(img, co_r, fade(t, T_rm[2] + 0.2, T_c1 - 0.7, 0.3))
            # the mouse pointer
            x, y = smoothstep_path(path, t)
            press = 0.0
            for tc in (T_c1, T_c2):
                if tc - 0.05 <= t <= tc + 0.55:
                    press = (t - (tc - 0.05)) / 0.6
            cursor(img, x, y, press, a=fade(t, T_c1 - 1.1, T_c2 + 1.0, 0.25))
            if T_fight <= t < T_back:
                tag(img, 'IN COMBAT', L.cx + 28, L.cy + 24, (1.0, 0.4, 0.35), 24, ease((t - T_fight) / 0.25))
            return img
        return frame
    caps = [('Missing a buff? A button appears', o0 + 0.2, o0 + r0[1][0] - 0.1),
            ('Click it to cast the buff on yourself', o0 + r0[1][0], o0 + S.D['p_rem0'] + 0.5),
            ('The buttons hide while you fight', o1 + 0.05, dur - 0.1)]
    return vl.scene('rem', make, [(i, off[i]) for i in items], caps, tail=0.0, min_dur=dur, chapter='Reminders')


def scene_opt(S):
    items = ['p_opt0', 'p_opt1']
    off, last = S.chain(items, 0.6, 0.5)
    o0, o1 = off['p_opt0'], off['p_opt1']
    dur = last + 1.5
    T = dict(sw_off=o0 + 0.45, ha_off=o0 + 0.9, sh_off=o0 + 1.35, rm_off=o0 + 1.8, all_on=o0 + 2.25, big=o0 + 2.3, small=o0 + 3.25,
             unlock=o1 - 0.15, grab=o1 + 0.65, drop=o1 + 1.5, lock=o1 + 2.15)
    SHIFT = (-85.0, 40.0)                                             # how far the frames are dragged (card pixels)
    Z_IN, Z_OUT = 1.32, 0.82                                          # the camera: zoomed in for "bigger", pulled back for the drag
    SW = [0.0, 3.0, 6.0, 9.0]
    BASE = 2.57
    CX, CY = 1010.0, 680.0

    def zoom(t):
        return 1.0 + (Z_IN - 1.0) * ease((t - T['big']) / 0.6) + (Z_OUT - Z_IN) * ease((t - T['small']) / 0.7)

    def make():
        L = Live(('Switch off,', 'resize, move'), dict(win=(835, 545, 1185, 815), scale=BASE, saved="nil", world_extra="WEAPON.speed = 3.0",
                                                    setup="PL_CAST_SEAL('righteousness'); PL_AURA(20925, { dur = 900, stacks = 4 }); SET_TARGET(15)"), card_wh=(900, 694))
        pal = L.start()
        pal.run("PL_RUN(1, 0.1)")
        st = dict(done=set(), last=0.0)

        def card_xy(gx, gy, z):
            """where a screen point is inside the card (video pixels) for the camera zoom z"""
            return L.cx + L.cw / 2 + (gx - CX) * BASE * z, L.cy + L.ch / 2 + (gy - CY) * BASE * z

        c0 = card_xy(960, 670, Z_OUT)

        def frame(t):
            dt = t - st['last']
            st['last'] = t

            def once(name, code):
                if t >= T[name] and name not in st['done']:
                    st['done'].add(name); pal.run(code)
            for i, ts in enumerate(SW):
                if t >= ts and t < T['unlock'] and ('s%d' % i) not in st['done']:
                    st['done'].add('s%d' % i); pal.run("PL_SWING(3.0, 0)")
            once('sw_off', "PaladinSealsDB.swing = false; PaladinSeals.Apply()")
            once('ha_off', "PaladinSealsDB.hammer = false; PaladinSeals.Apply()")
            once('sh_off', "PaladinSealsDB.shield = false; PaladinSealsDB.vengeance = false; PaladinSeals.Apply()")
            once('rm_off', "PaladinSealsDB.reminders = false; PaladinSeals.Apply()")
            once('all_on', "PaladinSealsDB.swing = true; PaladinSealsDB.shield = true; PaladinSealsDB.vengeance = true; PaladinSealsDB.hammer = true; PaladinSealsDB.reminders = true; PaladinSeals.Apply()")
            once('unlock', "SlashCmdList.PALADINSEALS('unlock')")
            once('lock', "SlashCmdList.PALADINSEALS('lock')")
            if dt > 0:
                pal.step(dt)
            # the camera (the simulation does not scale frames, the picture does)
            z = zoom(t)
            hw, hh = (L.cw / 2) / (BASE * z), (L.ch / 2) / (BASE * z)
            pic = pal.image((CX - hw, CY - hh, CX + hw, CY + hh), BASE * z)
            # the drag: the frames move with the pointer (the picture is the screen, so it slides inside the card)
            k = ease((t - T['grab']) / (T['drop'] - T['grab']))
            if k > 0:
                M = np.array([[1, 0, SHIFT[0] * k], [0, 1, SHIFT[1] * k]], np.float32)
                pic = cv2.warpAffine(pic, M, (pic.shape[1], pic.shape[0]), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            img = L.bg.copy()
            L.card.draw(img, L.cx, L.cy, pic)
            TX, TY = L.cx + L.cw - 24, L.cy + 24
            if t < T['all_on']:
                tag(img, 'SWITCH GAUGES OFF', TX, TY, (0.4, 0.95, 1.0), 24, fade(t, o0 + 0.2, T['all_on'] - 0.05, 0.25), anchor='ra')
            elif t < T['unlock']:
                tag(img, 'BIGGER', TX, TY, (1.0, 0.8, 0.35), 24, fade(t, T['all_on'], T['unlock'] - 0.05, 0.25), anchor='ra')
            elif t < T['lock']:
                tag(img, 'UNLOCKED: DRAG', TX, TY, (0.4, 1.0, 0.6), 24, fade(t, T['unlock'], T['lock'], 0.25), anchor='ra')
            else:
                tag(img, 'LOCKED', TX, TY, (1.0, 0.8, 0.35), 24, fade(t, T['lock'], dur, 0.25), anchor='ra')
            path = [(T['unlock'] + 0.1, L.cx + L.cw - 120, L.cy + L.ch - 90), (T['grab'] - 0.05, c0[0], c0[1]), (T['grab'], c0[0], c0[1]),
                    (T['drop'], c0[0] + SHIFT[0], c0[1] + SHIFT[1]), (T['lock'] + 0.1, c0[0] + SHIFT[0], c0[1] + SHIFT[1]),
                    (T['lock'] + 0.8, c0[0] + SHIFT[0] + 170, c0[1] + SHIFT[1] + 120)]
            x, y = smoothstep_path(path, t)
            press = 0.0
            if T['grab'] <= t < T['grab'] + 0.5:
                press = (t - T['grab']) / 0.5
            if T['unlock'] + 0.1 <= t <= T['lock'] + 0.8:
                cursor(img, x, y, press, a=fade(t, T['unlock'] + 0.1, T['lock'] + 0.8, 0.2))
            return img
        return frame
    caps = [('Switch gauges off, make them bigger', o0 + 0.2, o1 - 0.35),
            ('Unlock, drag them where you want, lock again', o1 - 0.2, dur - 0.1)]
    return vl.scene('opt', make, [(i, off[i]) for i in items], caps, tail=0.0, min_dur=dur, chapter='Make it yours')


def build_scenes(S):
    tiles = [(120154, 'SEAL', (1.0, 0.8, 0.35)), (120925, 'SHIELD', (0.45, 0.7, 1.0)), (119740, 'SWING', (1.0, 0.55, 0.35))]
    sc = [vl.scene('title', vl.title_card('PALADIN SEALS', 'YOUR SEAL  ·  YOUR SHIELD  ·  YOUR SWING', tiles), [('p_title', 0.6)], [], tail=1.1, chapter='Intro'),
          scene_hub(S), scene_seal(S), scene_gauge(S), scene_ham(S), scene_swing(S), scene_rem(S), scene_opt(S)]
    lines = [('Free on CurseForge', 112, 'ExtraBold', (1, 1, 1), (1.0, 0.25, 0.6)),
             ('Search for \u201cAddon Suite 3000\u201d', 60, 'SemiBold', (0.85, 0.98, 1.0), (0.2, 0.8, 1.0)),
             ('Fourteen addons for mage, warlock and paladin', 36, 'Medium', (0.82, 0.86, 1.0), None)]
    credits = ['Music: \u201cStarry Night Mall\u201d by OpenMindAudio \u00b7 Pixabay', 'Narration: synthetic voice (Kokoro)']
    o1 = 0.5 + S.D['p_outro0'] + 0.5
    sc.append(vl.scene('outro', vl.end_card(lines, ('PALADIN',), credits),
                       [('p_outro0', 0.5), ('p_outro1', o1)], [], tail=3.4, chapter='Get it'))
    return sc
