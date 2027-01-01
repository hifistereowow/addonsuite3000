"""The scenes of the Warlock video: Warlock Drain, Warlock Stones and the wand, run by the addons' own code in the widget simulation.
(video_class.py makes the video; video_paladin.py has the parts every class video shares.)"""
import os, sys, json, math, re
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import cv2
import gallery_art as ga
import gallery_icons as gi
import gallery_scenes as gs
import video_lib as vl
import video_paladin as vp
from video_lib import W, H, ease, fade
from video_paladin import tag, neon_rect, cursor, smoothstep_path, view_matrix, warp, lerp_view

TINT = gs.TINT
VIOLET = ga.CLASS_COLORS['WARLOCK']
LIFE_C, SOUL_C, FUNNEL_C = (0.45, 0.95, 0.35), (0.72, 0.5, 1.0), (1.0, 0.62, 0.3)


# ------------------------------------------------------------------------------------------------------------------ the drain spells get their own painted stand-ins (used only when the icon folder has no icon of the game for them)
_SPELL_LOOK = {}
for _ids, _look in (((689, 699, 709, 7651, 11699, 11700), ('swirl', 'fel', 'dark')), ((1120, 8288, 8289, 11675), ('swirl', 'violet', 'dark')),
                    ((755, 3698, 3699, 3700, 11693, 11694, 11695), ('swirl', 'orange', 'warm'))):
    for _i in _ids:
        _SPELL_LOOK['spell%d' % _i] = _look
_orig_lookup = gi.lookup


def _lookup(path):
    m = re.search(r'(spell\d+)$', str(path))
    if m and m.group(1) in _SPELL_LOOK:
        return _SPELL_LOOK[m.group(1)]
    return _orig_lookup(path)


gi.lookup = _lookup
ICON_LIFE, ICON_SOUL, ICON_FUNNEL = 'Interface\\Icons\\spell689', 'Interface\\Icons\\spell1120', 'Interface\\Icons\\spell755'
ICON_HS, ICON_SS = 'Interface\\Icons\\stone9421', 'Interface\\Icons\\stone16896'
SPELL_ICON = {'Drain Life': ICON_LIFE, 'Drain Soul': ICON_SOUL, 'Health Funnel': ICON_FUNNEL}
SPELL_COL = {'Drain Life': LIFE_C, 'Drain Soul': SOUL_C, 'Health Funnel': FUNNEL_C}


def tile(img, x, y, size, tex, a=1.0, ring=(0.4, 0.95, 1.0), glow=0.8):
    """an icon tile with a neon ring (x, y = top left)"""
    if a <= 0.004:
        return
    t = cv2.resize(gi.texture_for(tex), (size, size), interpolation=cv2.INTER_AREA)
    m = ga.rr_mask(size, size, max(6, size // 7))
    ringm = np.clip(m - np.pad(ga.rr_mask(size - 8, size - 8, max(4, size // 7 - 4)), 4), 0, 1)
    c = np.array(ring, np.float32)
    if glow > 0:
        g = np.zeros((size + 60, size + 60, 3), np.float32)
        g[30:30 + size, 30:30 + size] = c * ringm[..., None]
        ga.screen(img, cv2.GaussianBlur(g, (0, 0), 7) * glow * a, x - 30, y - 30)
    ga.over(img, t[..., :3], t[..., 3] * m * a, x, y)
    ga.over(img, np.zeros((size, size, 3), np.float32) + np.clip(c * 1.1 + 0.1, 0, 1), ringm * a, x, y)


# ------------------------------------------------------------------------------------------------------------------ small pictures drawn on the cards
_plate_cache = {}


def _plate_base(w, h):
    if (w, h) not in _plate_cache:
        m = 40
        cv = np.zeros((h + 2 * m, w + 2 * m, 3), np.float32) + np.array(TINT, np.float32)
        ga.glass(cv, m, m, w, h, r=22, alpha=0.72, glow=0.6)
        _plate_cache[(w, h)] = cv
    return _plate_cache[(w, h)]


def plate(img, x, y, kind, name, pct, w=430, a=1.0, mark=None, friendly=False):
    """a made-up unit frame (what the game shows for your target, the unit under the mouse or your demon)"""
    if a <= 0.004:
        return
    h, m = 130, 40
    base = _plate_base(w, h)
    X0, Y0 = int(x) - m, int(y) - m
    sx0, sy0 = max(0, -X0), max(0, -Y0)
    ex, ey = min(base.shape[1], img.shape[1] - X0), min(base.shape[0], img.shape[0] - Y0)
    tmp = img[Y0 + sy0:Y0 + ey, X0 + sx0:X0 + ex].copy()
    reg = img[Y0 + sy0:Y0 + ey, X0 + sx0:X0 + ex]
    reg[:] = base[sy0:ey, sx0:ex]
    x, y = int(x), int(y)
    ga.text_at(img, x + 28, y + 14, kind, 18, 'Bold', (0.75, 0.85, 1.0), tracking=4.0, glow=(0.3, 0.6, 1.0), shadow_k=0.8)
    ga.text_at(img, x + 28, y + 36, name, 32, 'Bold', (1, 1, 1), shadow_k=0.9)
    bx0, by0, bw, bh = x + 28, y + 82, w - 56, 20
    ov = np.zeros((bh, bw, 3), np.float32)
    ov[:] = (0.10, 0.06, 0.16)
    fw = int(bw * max(0, min(100, pct)) / 100.0)
    col = np.array((0.35, 0.85, 0.4) if friendly else ((1.0, 0.55, 0.15) if (mark is not None and pct <= mark) else (0.95, 0.25, 0.25)), np.float32)
    if fw > 0:
        ov[:, :fw] = col * (0.75 + 0.25 * np.linspace(1, 0, bh, dtype=np.float32)[:, None, None])
    if mark is not None:
        mk = int(bw * mark / 100.0)
        ov[:, mk - 1:mk + 1] = (1, 1, 1)
    ga.over(img, ov, ga.rr_mask(bw, bh, 8), bx0, by0)
    ga.text_at(img, x + w - 28, y + 28, '%d%%' % int(round(pct)), 40, 'ExtraBold', (1, 1, 1), anchor='ra', shadow_k=0.9)
    if mark is not None:
        ga.text_at(img, bx0 + int(bw * mark / 100.0), by0 + bh + 5, '%d%%' % mark, 16, 'Bold', (0.85, 0.9, 1.0), tracking=1.0, anchor='ma', shadow_k=0.8)
    if a < 1:
        reg[:] = tmp * (1 - a) + reg * a


def keycap(img, cx, cy, label, size=150, press=0.0, a=1.0, color=(0.4, 0.95, 1.0)):
    """a keyboard key (cx, cy = its centre); press 0..1 pushes it down"""
    if a <= 0.004:
        return
    s = size
    dy = int(10 * press)
    x, y = int(cx - s / 2), int(cy - s / 2)
    m = ga.rr_mask(s, s, s // 5)
    base = np.zeros((s, s, 3), np.float32) + np.array((0.10, 0.05, 0.20), np.float32)
    ga.shadow(img, x, y + 14 - dy, s, s, s // 5, grow=4, dy=10, k=0.55, blur=14)
    top = np.zeros((s, s, 3), np.float32)
    g = np.linspace(0.0, 1.0, s, dtype=np.float32)[:, None, None]
    top[:] = (np.array((0.30, 0.17, 0.52), np.float32) * (1 - g) + np.array((0.16, 0.08, 0.30), np.float32) * g) * (1.0 + 0.45 * press)
    ga.over(img, top, m * a, x, y + dy)
    ringm = np.clip(m - np.pad(ga.rr_mask(s - 8, s - 8, s // 5 - 4), 4), 0, 1)
    c = np.array(color, np.float32)
    gl = np.zeros((s + 60, s + 60, 3), np.float32)
    gl[30:30 + s, 30:30 + s] = c * ringm[..., None]
    ga.screen(img, cv2.GaussianBlur(gl, (0, 0), 8) * (0.5 + 0.7 * press) * a, x - 30, y + dy - 30)
    ga.over(img, np.zeros((s, s, 3), np.float32) + np.clip(c * 1.1 + 0.1, 0, 1), ringm * a, x, y + dy)
    ga.text_at(img, cx, cy - s * 0.30 + dy, label, int(s * 0.42), 'ExtraBold', (1, 1, 1), anchor='ma', shadow_k=0.8, alpha=a)


def pulse_line(img, p0, p1, k, color, a=1.0):
    """a faint neon line from p0 to p1 with a bright dot at k (0..1) of the way"""
    if a <= 0.004:
        return
    x0, y0 = min(p0[0], p1[0]) - 40, min(p0[1], p1[1]) - 40
    x1, y1 = max(p0[0], p1[0]) + 40, max(p0[1], p1[1]) + 40
    x0, y0, x1, y1 = max(0, int(x0)), max(0, int(y0)), min(img.shape[1], int(x1)), min(img.shape[0], int(y1))
    if x1 <= x0 or y1 <= y0:
        return
    ov = np.zeros((y1 - y0, x1 - x0), np.float32)
    cv2.line(ov, (int(p0[0] - x0), int(p0[1] - y0)), (int(p1[0] - x0), int(p1[1] - y0)), 0.55, 3, cv2.LINE_AA)
    if 0 < k < 1:
        px, py = p0[0] + (p1[0] - p0[0]) * k - x0, p0[1] + (p1[1] - p0[1]) * k - y0
        cv2.circle(ov, (int(px), int(py)), 9, 1.0, -1, cv2.LINE_AA)
    glow = cv2.GaussianBlur(ov, (0, 0), 6)
    c = np.array(color, np.float32)
    layer = c * np.clip(glow * 1.6, 0, 1)[..., None] + np.clip(c * 1.1 + 0.15, 0, 1) * ov[..., None]
    ga.screen(img, layer * a, x0, y0)


def chip(img, x, y, text, color, size=30, a=1.0, anchor='l'):
    """a rounded label; x, y = its left (or centre, or right) and vertical centre; returns the width"""
    if a <= 0.004:
        return 0
    f = ga.font(size, 'Bold')
    tw = sum(f.getlength(ch) + 2.0 for ch in text) - 2.0
    w, h = int(tw + 44), int(size * 1.25 + 22)
    X = int(x if anchor == 'l' else (x - w / 2 if anchor == 'm' else x - w))
    Y = int(y - h / 2)
    tmp = img[max(0, Y - 30):Y + h + 30, max(0, X - 30):X + w + 30]
    if a < 1:
        keep = tmp.copy()
    ga.pill(img, X, Y, text, color, size=size, pad=(22, 11))
    if a < 1:
        tmp[:] = keep * (1 - a) + tmp * a
    return w


# ------------------------------------------------------------------------------------------------------------------ a simulation drawn into a card
class Sim:
    """one of the warlock addons in the widget simulation; image() draws a window of the screen at a scale"""

    def __init__(self, sim, win, scale, backdrops=True):
        vp.bolder_text(scale)
        self.sim, self.win, self.scale = sim, win, scale
        gi.patch(sim)
        if backdrops:
            sim.run("DRAW_BACKDROPS = true")

    def run(self, code):
        return self.sim.run(code)

    def image(self, win=None, scale=None):
        sc = scale or self.scale
        vp.bolder_text.k = sc * 0.45
        items = self.sim.dump()[0]
        return self.sim.render(win or self.win, scale=sc, bg=TINT, items=items)

    def px(self, gx, gy, win=None, scale=None):
        w = win or self.win
        s = scale or self.scale
        return ((gx - w[0]) * s, (gy - w[1]) * s)


def drain_sim(win, scale, saved='nil', world_extra='', pet=True):
    import dr_sim
    return Sim(dr_sim.build(style='miami', saved=saved, world_extra=world_extra, pet=pet), win, scale)


def stones_sim(win, scale, saved='nil', world_extra=''):
    import ws_sim
    return Sim(ws_sim.build(style='miami', saved=saved, world_extra=world_extra), win, scale)


class WLive:
    """the stage, a card for the live picture and callouts that may sit on any side of it"""

    def __init__(self, head, card_wh, cy=585, cls='WARLOCK', dx=0):
        self.bg = vl.stage(cls, head[0], head[1] if len(head) > 1 else None)
        self.cw, self.ch = card_wh
        self.cx, self.cy = (W - self.cw) // 2 + dx, int(cy - self.ch / 2)
        self.lx, self.rx = self.cx - 40, self.cx + self.cw + 40
        self.card = vp.Card(self.cw, self.ch)
        self.card.bake(self.bg, self.cx, self.cy)
        self.co = vp.Callouts(self.bg, (self.cx, self.cy, self.cx + self.cw, self.cy + self.ch))

    def render(self, pic):
        img = self.bg.copy()
        self.card.draw(img, self.cx, self.cy, pic)
        return img

    def px(self, x, y):
        """a point of the card -> a point of the video picture"""
        return self.cx + x, self.cy + y


# ------------------------------------------------------------------------------------------------------------------ the scenes
def suite_pages(S):
    """the suite window on the pages of Warlock Drain and Warlock Stones (the sidebar shows both entries)"""
    import dr_sim, ws_sim

    def page(builder, real, first, name, scroll=0, scale=2):
        sim = builder()
        gi.patch(sim)
        gs.set_versions(sim)
        gs.add_fakes(sim, (real,))
        if first:
            sim.run("MageSuite.Open('%s')" % first)
        sim.run("MageSuite.Open('%s')" % name)
        sim.run("MageSuite.FirstClass.ui.Animate(0)")
        sim.run("for _, n in ipairs({ 'MageIntelFrame', 'MageWandButton' }) do if _G[n] and _G[n].Hide then _G[n]:Hide() end end")
        for _ in range(scroll):
            sim.run("MageSuiteFrame._scripts.OnMouseWheel(MageSuiteFrame, -1)")
        return sim
    return page


def scene_hub(S):
    items = ['w_hub0', 'w_hub1']
    off, last = S.chain(items, 0.6, 0.5)
    dur = last + 1.0
    VW, VH = 1500, 750
    VX, VY = (W - VW) // 2, 205
    V_ALL = (780, 390, 1560)
    V_TOP = (1000, 450, 1100)
    t_zoom = off['w_hub1'] - 0.2
    t_drain = off['w_hub0'] + 0.9
    t_stone = off['w_hub0'] + 2.2
    t_flip = t_stone + 0.45
    t_only = off['w_hub1'] + 1.7

    def make():
        import dr_sim, ws_sim
        mk = suite_pages(S)
        sa = mk(lambda: dr_sim.build(style='firstclass'), 'WarlockDrain', 'WarlockStones', 'WarlockDrain')
        pa = gs.draw(sa, gs.rect(sa, 'MageSuiteFrame'), 2, bg=(0.05, 0.02, 0.12))
        sb = mk(lambda: ws_sim.build(style='firstclass'), 'WarlockStones', None, 'WarlockStones')
        pb = gs.draw(sb, gs.rect(sb, 'MageSuiteFrame'), 2, bg=(0.05, 0.02, 0.12))
        bg = vl.stage('WARLOCK', 'Suite', 'window')
        card = vp.Card(VW, VH)
        card.bake(bg, VX, VY)
        rect_drain = (598, 547, 782, 579)
        rect_stone = (598, 582, 782, 614)
        rect_on = (822, 435, 894, 463)

        def frame(t):
            if t < t_zoom:
                v = V_ALL
            else:
                v = lerp_view(V_ALL, V_TOP, (t - t_zoom) / 1.0)
            M = view_matrix(v[0], v[1], v[2], VW, VH)
            k = ease((t - t_flip) / 0.4)
            pic = warp(pa, M, VW, VH) * (1 - k) + warp(pb, M, VW, VH) * k if k < 0.999 else warp(pb, M, VW, VH)
            if k <= 0.001:
                pic = warp(pa, M, VW, VH)
            img = bg.copy()
            card.draw(img, VX, VY, pic)

            def rr(r):
                x0, y0, x1, y1 = r
                s = 2.0
                p0 = M @ np.array([(x0 - 570) * s, (y0 - 240) * s, 1.0], np.float32)
                p1 = M @ np.array([(x1 - 570) * s, (y1 - 240) * s, 1.0], np.float32)
                return VX + p0[0], VY + p0[1], VX + p1[0], VY + p1[1]
            pulse = 0.65 + 0.35 * math.sin(t * 7.0)
            neon_rect(img, *rr(rect_drain), fade(t, t_drain, t_stone + 0.1, 0.25) * pulse, (0.75, 0.6, 1.0))
            neon_rect(img, *rr(rect_stone), fade(t, t_stone, t_zoom, 0.25) * pulse, (0.75, 0.6, 1.0))
            neon_rect(img, *rr(rect_on), fade(t, t_zoom + 0.9, dur - 0.1, 0.3) * pulse, (0.4, 1.0, 0.6))
            tag(img, 'LOADS ONLY ON WARLOCKS', W - 96, VY - 52, VIOLET, 28, fade(t, t_only, dur - 0.1, 0.3), anchor='ra')
            return img
        return frame
    caps = [('Warlock Drain and Warlock Stones in the suite window', off['w_hub0'] + 0.2, off['w_hub0'] + S.D['w_hub0'] + 0.2),
            ('Each one has an ON/OFF switch', off['w_hub1'] + 0.1, dur - 0.1)]
    return vl.scene('hub', make, [(i, off[i]) for i in items], caps, tail=1.0, chapter='In the suite window')


def scene_drain_main(S):
    items = ['w_dr0', 'w_dr1', 'w_dr2', 'w_dr3', 'w_dr4', 'w_dr5']
    off, last = S.chain(items, 0.6, 0.45)
    dur = last + 1.0
    CW, CH = 1000, 640
    SC = 5.0
    WIN = (860.0, 650.0, 860.0 + CW / SC, 650.0 + CH / SC)
    o = {k[2:]: v for k, v in off.items()}                                   # dr0 ... dr5
    T_tiles = [o['dr0'] + 0.9, o['dr0'] + 1.7, o['dr0'] + 2.5]
    T_merge = o['dr0'] + 3.3
    T_cycle = [o['dr1'] + 0.55, o['dr1'] + 2.0, o['dr1'] + 3.45]          # the key presses
    T_hp0, T_hp1 = o['dr3'] + 0.25, o['dr3'] + 1.95
    T_hover = o['dr5'] + 0.55
    T_unhover = o['dr5'] + 2.25

    def make():
        L = WLive(('Drain', 'button'), (CW, CH))
        D = drain_sim(WIN, SC)
        D.run("WOLF = ENEMY(900, 1000); SPIDER = ENEMY(60, 1000); IMP = WORLD.pet; TICK(3)")
        # callouts
        bx, by = L.px(500, 345)
        co_enemy = L.co.add('ENEMY: DRAIN LIFE', (bx + 108, by), (L.rx, by - 70), LIFE_C, align='la')
        co_below = L.co.add('BELOW 10%: DRAIN SOUL', (bx + 108, by), (L.rx, by - 70), SOUL_C, align='la')
        co_badge = L.co.add('SOUL BADGE', (bx + 80, by - 100), (L.rx, by - 165), (1.0, 0.45, 0.85), align='la')
        co_demon = L.co.add('YOUR DEMON: HEALTH FUNNEL', (bx + 108, by), (L.rx, by - 70), FUNNEL_C, align='la')
        co_decide = L.co.add('DECIDED AT EVERY PRESS', (bx + 108, by), (L.rx, by - 70), (0.4, 0.95, 1.0), align='la')
        py_t = L.px(0, 83)[1]
        co_mouse = L.co.add('MOUSE FIRST', L.px(955, 83), (L.rx, py_t - 20), (0.4, 0.95, 1.0), align='la')
        co_then = L.co.add('THEN YOUR TARGET', L.px(45, 83), (L.lx, py_t - 20), (1.0, 0.8, 0.35), align='ra')
        st = dict(last=0.0, cycle=-1, state=None, hp=90.0)

        def unit_state(t):
            """what is targeted / hovered at t: (kind, name, pct, friendly) for the target and the mouseover (or None)"""
            tgt = hov = None
            if t < o['dr1']:
                tgt = None
            elif t < o['dr2']:
                c = 0 if t < T_cycle[1] - 0.45 else (1 if t < T_cycle[2] - 0.45 else 2)
                tgt = [('Mangy Wolf', 90, False, 'enemy'), ('Mizzle', 100, True, 'demon'), ('Cave Spider', 6, False, 'enemy')][c]
            elif t < o['dr3']:
                tgt = ('Mangy Wolf', 90, False, 'enemy')
            elif t < o['dr4']:
                hp = 90 + (9.0 - 90) * ease((t - T_hp0) / (T_hp1 - T_hp0)) if t < T_hp1 else 9.0 + (6.0 - 9.0) * ease((t - T_hp1) / 0.6)
                tgt = ('Mangy Wolf', hp, False, 'enemy')
            elif t < o['dr5']:
                tgt = ('Mizzle', 100, True, 'demon')
            else:
                tgt = ('Mangy Wolf', 90, False, 'enemy')
                if T_hover <= t < T_unhover:
                    hov = ('Cave Spider', 6, False, 'enemy')
            return tgt, hov

        def apply(tgt, hov):
            """make the simulation show the same units"""
            key = (tgt and (tgt[0], round(tgt[1], 1)), hov and hov[0])
            if st['state'] == key:
                return
            prev = st['state']
            st['state'] = key
            if tgt is None:
                D.run("SETTARGET(nil); HOVER(nil); TICK(3)")
                return
            if prev is None or prev[0] is None or prev[0][0] != tgt[0]:
                rec = {'Mangy Wolf': 'WOLF', 'Mizzle': 'IMP', 'Cave Spider': 'SPIDER'}[tgt[0]]
                if rec == 'IMP':
                    D.run("SETTARGET(IMP)")
                else:
                    D.run("%s.hp = %d; SETTARGET(%s)" % (rec, int(round(tgt[1] * 10)), rec))
            elif tgt[3] == 'enemy':
                rec = {'Mangy Wolf': 'WOLF', 'Cave Spider': 'SPIDER'}[tgt[0]]
                D.run("SETHP(%s, %d)" % (rec, int(round(tgt[1] * 10))))
            if (prev is None and hov) or (prev is not None and prev[1] != (hov and hov[0])):
                D.run("HOVER(%s)" % ('SPIDER' if hov else 'nil'))
            D.run("TICK(2)")

        def pressed(button='LeftButton', prefix=None):
            D.run("ENDCHANNEL()")
            r = D.run("return PRESSED(WarlockDrainButton, %r, %s)" % (button, repr(prefix) if prefix else 'nil'))
            D.run("ENDCHANNEL()")
            return str(r)

        results = {}

        def frame(t):
            tgt, hov = unit_state(t)
            apply(tgt, hov)
            pic = D.image()
            # the three spells that become one button
            if t < o['dr1'] + 0.5:
                tk = fade(t, o['dr0'] + 0.1, o['dr1'] + 0.1, 0.35)
                for i, (name, col) in enumerate((('Drain Life', LIFE_C), ('Drain Soul', SOUL_C), ('Health Funnel', FUNNEL_C))):
                    ta = ease((t - T_tiles[i]) / 0.4) * tk
                    cxi = 190 + 310 * i
                    tile(pic, cxi - 65, 36 - int(14 * (1 - ease((t - T_tiles[i]) / 0.4))), 130, SPELL_ICON[name], ta, col)
                    if ta > 0.004:
                        ga.text_at(pic, cxi, 176, name.upper(), 26, 'Bold', tuple(np.clip(np.array(col) * 1.1 + 0.25, 0, 1)), tracking=2.0, anchor='ma', shadow_k=0.9 * ta, alpha=ta)
                    k = ease((t - T_merge) / 0.5)
                    pulse_line(pic, (cxi, 200), (500, 238), min(1.0, max(0.0, (t - T_merge - 0.1 * i) / 0.6)), col, a=ta * k)
            # the unit frames
            kh = ease((t - T_hover) / 0.45) - ease((t - T_unhover) / 0.35)
            if tgt is not None:
                ka = ease((t - o['dr1'] + 0.0) / 0.3)
                xt = 285 + (28 - 285) * kh
                plate(pic, xt, 24, 'YOUR DEMON' if tgt[3] == 'demon' else 'TARGET', tgt[0], tgt[1], w=430, a=ka, mark=10 if (o['dr3'] - 0.3 <= t < o['dr4'] or tgt[0] == 'Cave Spider') else None, friendly=tgt[2])
            if hov is not None or kh > 0.01:
                plate(pic, 542, 24, 'MOUSEOVER', 'Cave Spider', 6, w=430, a=max(0.0, kh), mark=10)
            # the key
            if o['dr1'] - 0.1 <= t < o['dr2'] + 0.2:
                ka = fade(t, o['dr1'] - 0.05, o['dr2'] - 0.05, 0.3)
                press = 0.0
                for i, ts in enumerate(T_cycle):
                    press = max(press, 1.0 - min(1.0, abs(t - ts - 0.1) / 0.16))
                    if t >= ts and i not in results:
                        results[i] = pressed().split('@')[0]
                keycap(pic, 150, 330, 'F', 150, press, ka)
                ga.text_at(pic, 150, 424, 'YOUR KEY', 22, 'Bold', (0.8, 0.9, 1.0), tracking=3.0, anchor='ma', shadow_k=0.9 * ka, alpha=ka)
                for i, ts in enumerate(T_cycle):
                    if i in results:
                        name = results[i]
                        col = SPELL_COL.get(name, (1, 1, 1))
                        ca = fade(t, ts + 0.1, ts + 1.35, 0.2) * ka
                        pulse_line(pic, (232, 330), (395, 330), min(1.0, max(0.0, (t - ts) / 0.35)), col, a=ca)
                        chip(pic, 150, 470, {'Drain Life': 'LIFE', 'Drain Soul': 'SOUL', 'Health Funnel': 'FUNNEL'}.get(name, name).upper(), col, 26, ca, anchor='m')
            img = L.render(pic)
            L.co.draw(img, co_decide, fade(t, o['dr1'] + 1.0, o['dr2'] - 0.05, 0.3))
            L.co.draw(img, co_enemy, fade(t, o['dr2'] + 0.1, o['dr3'] - 0.1, 0.3))
            L.co.draw(img, co_below, fade(t, o['dr3'] + 2.0, o['dr4'] - 0.1, 0.3))
            L.co.draw(img, co_badge, fade(t, o['dr3'] + 3.0, o['dr4'] - 0.1, 0.3))
            L.co.draw(img, co_demon, fade(t, o['dr4'] + 0.1, o['dr5'] - 0.1, 0.3))
            L.co.draw(img, co_mouse, fade(t, o['dr5'] + 0.6, T_unhover + 0.1, 0.3))
            L.co.draw(img, co_then, fade(t, o['dr5'] + 1.5, o['dr5'] + 2.8, 0.3))
            # the mouse pointer on the unit frame
            ck = ease((t - o['dr5'] + 0.1) / 0.5) * (1 - ease((t - T_unhover) / 0.35))
            if ck > 0.01:
                tx, ty = L.px(542 + 330, 24 + 70)
                sx, sy = L.px(700, 400)
                cx_, cy_ = sx + (tx - sx) * ease((t - o['dr5']) / 0.5), sy + (ty - sy) * ease((t - o['dr5']) / 0.5)
                cursor(img, cx_, cy_, 0.0, a=ck)
            return img
        return frame
    caps = [('One button: Drain Life, Drain Soul, Health Funnel', o['dr0'] + 0.1, o['dr1'] - 0.1),
            ('The game decides at every press', o['dr1'] + 0.1, o['dr2'] - 0.1),
            ('An enemy: Drain Life', o['dr2'] + 0.1, o['dr3'] - 0.1),
            ('Below your percentage: Drain Soul + SOUL badge', o['dr3'] + 0.1, o['dr4'] - 0.1),
            ('Your own demon: Health Funnel', o['dr4'] + 0.1, o['dr5'] - 0.1),
            ('The unit under your mouse first, then your target', o['dr5'] + 0.1, dur - 0.1)]
    return vl.scene('drain', make, [(i, off[i]) for i in items], caps, tail=1.0, chapter='Warlock Drain')



# ------------------------------------------------------------------------------------------------------------------ keys and clicks
def key_pill(img, x, y, w, h, text, a=1.0, k=0.0, color=(1.0, 0.35, 0.7), size=34):
    """a wide key label ("SHIFT + CLICK"); k (0..1) lights it up"""
    if a <= 0.004:
        return
    r = h // 3
    m = ga.rr_mask(w, h, r)
    inner = np.zeros((h, w), np.float32)
    inner[4:h - 4, 4:w - 4] = ga.rr_mask(w - 8, h - 8, r - 4)
    ring = np.clip(m - inner, 0, 1)
    c = np.array(color, np.float32)
    fill = np.zeros((h, w, 3), np.float32) + np.array((0.16, 0.07, 0.28), np.float32) * (1 - 0.4 * k) + c * 0.28 * k
    ga.over(img, fill, inner * a, x, y)
    gl = np.zeros((h + 60, w + 60, 3), np.float32)
    gl[30:30 + h, 30:30 + w] = c * ring[..., None]
    ga.screen(img, cv2.GaussianBlur(gl, (0, 0), 8) * (0.35 + 0.75 * k) * a, x - 30, y - 30)
    ga.over(img, np.zeros((h, w, 3), np.float32) + np.clip(c * 1.1 + 0.1, 0, 1), ring * a, x, y)
    ga.text_at(img, x + w / 2, y + h / 2 - size * 0.66, text, size, 'ExtraBold', (1, 1, 1), tracking=2.0, anchor='ma', alpha=a, shadow_k=0.8 * a)


def ripple(img, cx, cy, k, color, r0=40, r1=170, a=1.0):
    """a ring that spreads out from a point (k 0..1)"""
    if k <= 0 or k >= 1 or a <= 0.004:
        return
    R = int(r1 + 40)
    x0, y0 = int(cx) - R, int(cy) - R
    if x0 < 0 or y0 < 0 or x0 + 2 * R > img.shape[1] or y0 + 2 * R > img.shape[0]:
        return
    ov = np.zeros((2 * R, 2 * R), np.float32)
    cv2.circle(ov, (R, R), int(r0 + (r1 - r0) * ease(k)), 1.0, 4, cv2.LINE_AA)
    glow = cv2.GaussianBlur(ov, (0, 0), 6)
    c = np.array(color, np.float32)
    layer = (c * np.clip(glow * 1.5, 0, 1)[..., None] + np.clip(c * 1.1 + 0.15, 0, 1) * ov[..., None]) * (1 - k) * a
    ga.screen(img, layer, x0, y0)


def scene_drain_keys(S):
    items = ['w_dr6']
    off, last = S.chain(items, 0.7, 0.45)
    o = off['w_dr6']
    Dd = S.D['w_dr6']
    sg = S.seg('w_dr6')
    if len(sg) < 3:
        sg = [(Dd * i / 3.0, Dd * (i + 1) / 3.0 - 0.3) for i in range(3)]
    dur = last + 1.1
    CW, CH = 1240, 560
    SC = 4.4
    BX = 985.0
    WIN = (960.0 - BX / SC, 661.8, 960.0 - BX / SC + CW / SC, 661.8 + CH / SC)
    T = [o + s_[0] for s_ in sg[:3]] + [o + Dd + 9.0]
    rows = [('SHIFT + CLICK', 'LeftButton', 'shift-'), ('CTRL + CLICK', 'LeftButton', 'ctrl-'), ('RIGHT-CLICK', 'RightButton', None)]
    cols = [SOUL_C, LIFE_C, FUNNEL_C]
    default = ['Drain Soul@target', 'Drain Life@target', 'Health Funnel@pet']

    def make():
        L = WLive(('Keys', 'and clicks'), (CW, CH))
        D = drain_sim(WIN, SC)
        D.run("WOLF = ENEMY(900, 1000); SETTARGET(WOLF); TICK(3)")
        res = []
        for i, (_, b, pre) in enumerate(rows):
            D.run("ENDCHANNEL()")
            r = str(D.run("return PRESSED(WarlockDrainButton, %r, %s)" % (b, repr(pre) if pre else 'nil')))
            D.run("ENDCHANNEL()")
            res.append(r if '@' in r else default[i])
        D.run("TICK(3)")
        names = [r.split('@')[0] for r in res]
        units = [r.split('@')[1] for r in res]
        ic = (BX, (720 - WIN[1]) * SC)

        def frame(t):
            pic = D.image()
            plate(pic, 842, 22, 'TARGET', 'Mangy Wolf', 90, w=370)
            for i in range(3):
                y = 52 + 165 * i
                act = ease((t - T[i]) / 0.3)
                nxt = ease((t - T[i + 1]) / 0.3)
                k = act * (1 - nxt)
                a = 0.3 + 0.7 * act
                key_pill(pic, 36, y, 290, 100, rows[i][0], a, k, cols[i])
                ga.text_at(pic, 372, y + 16, '\u2192', 54, 'Bold', (0.45, 0.95, 1.0), anchor='ma', alpha=a, shadow_k=0.8 * a)
                tile(pic, 410, y + 2, 96, SPELL_ICON[names[i]], a, cols[i], glow=0.2 + 0.7 * k)
                ga.text_at(pic, 528, y + 2, names[i], 36, 'ExtraBold', (1, 1, 1), alpha=a, shadow_k=0.9 * a)
                ga.text_at(pic, 528, y + 54, 'on your demon' if units[i] == 'pet' else 'always', 26, 'Medium', (0.8, 0.85, 1.0), alpha=a * 0.9, shadow_k=0.8 * a)
                ripple(pic, ic[0], ic[1], (t - T[i]) / 0.7, cols[i], 100, 190)
            return L.render(pic)
        return frame
    caps = [('Shift-click: Drain Soul', T[0] - 0.1, T[1] - 0.1), ('Ctrl-click: Drain Life', T[1] - 0.1, T[2] - 0.1), ('Right-click: Health Funnel on your demon', T[2] - 0.1, dur - 0.1)]
    return vl.scene('keys', make, [(i, off[i]) for i in items], caps, tail=1.1)


# ------------------------------------------------------------------------------------------------------------------ the macros
def macro_text_card(pic, a, body, name, t):
    """a macro written out in mono type; t = seconds since it appeared; the parts of the line are underlined one after the other"""
    from PIL import Image, ImageDraw, ImageFont
    if a <= 0.004:
        return
    CWp, CHp = pic.shape[1], pic.shape[0]
    f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf', 40)
    cw = f.getlength('M')
    lines = body.split('\n')
    x0 = int((CWp - max(f.getlength(l) for l in lines)) / 2)
    y0 = 215
    lay = Image.new('L', (CWp, CHp), 0)
    d = ImageDraw.Draw(lay)
    for i, l in enumerate(lines):
        n = int(max(0, min(len(l), (t - 0.2 - 0.9 * i) * 38)))
        d.text((x0, y0 + 80 * i), l[:n], font=f, fill=255)
    m = np.asarray(lay).astype(np.float32) / 255.0 * a
    ga.over(pic, np.zeros_like(pic) + np.array((0.6, 0.92, 1.0), np.float32), m, 0, 0)
    ga.text_at(pic, CWp / 2, 70, name, 40, 'ExtraBold', (1, 1, 1), tracking=2.0, anchor='ma', shadow_k=0.9 * a, alpha=a)
    ga.text_at(pic, CWp / 2, 40, 'MACRO', 20, 'Bold', (0.45, 0.95, 1.0), tracking=6.0, anchor='ma', shadow_k=0.9 * a, alpha=a)
    line = lines[-1]
    i1 = line.find('[@mouseover')
    if i1 >= 0:
        e1 = line.find(']', i1) + 1
        i2, e2 = e1, e1 + 2
        yu = y0 + 80 * (len(lines) - 1) + 56
        for n_, (ia, ib, col, txt, ta) in enumerate(((i1, e1, (0.4, 0.95, 1.0), 'UNDER YOUR MOUSE', 1.6), (i2, e2, (1.0, 0.45, 0.75), 'ELSE YOUR TARGET', 2.7))):
            k = ease((t - ta) / 0.35) * a
            if k > 0.004:
                xa, xb = x0 + ia * cw, x0 + ib * cw
                bar = np.zeros((10, int(xb - xa), 3), np.float32) + np.array(col, np.float32)
                ga.over(pic, bar, np.ones((10, int(xb - xa)), np.float32) * k, int(xa), int(yu))
                ly = yu + 26 + 46 * n_
                if n_ == 1:
                    ga.over(pic, np.zeros((46, 4, 3), np.float32) + np.array(col, np.float32), np.ones((46, 4), np.float32) * k, int((xa + xb) / 2) - 2, int(yu + 10))
                ga.text_at(pic, (xa + xb) / 2, ly, txt, 28, 'Bold', tuple(np.clip(np.array(col) * 1.1 + 0.25, 0, 1)), tracking=2.0, anchor='ma', shadow_k=0.9 * k, alpha=k, glow=col)
    kc = ease((t - 3.7) / 0.4) * a
    if kc > 0.004:
        chip(pic, CWp / 2, 520, 'WORKS WITHOUT THE ADDON', (1.0, 0.8, 0.35), 32, kc, anchor='m')


def macro_panel(pic, x, y, w, h, names, alphas):
    """the list of macros, like the game's macro window"""
    cv_ = np.zeros((h, w, 3), np.float32) + np.array((0.065, 0.03, 0.15), np.float32)
    ga.text_at(cv_, 26, 20, 'MACROS', 22, 'Bold', (0.45, 0.95, 1.0), tracking=6.0, shadow_k=0.8)
    ga.text_at(cv_, w - 26, 22, '%d' % sum(1 for a_ in alphas if a_ > 0.5), 24, 'Bold', (1.0, 0.8, 0.35), anchor='ra', shadow_k=0.8)
    for i, (nm, a) in enumerate(zip(names, alphas)):
        if a <= 0.004:
            continue
        yy = 64 + 41 * i + int(10 * (1 - a))
        tile(cv_, 26, yy, 32, 'Interface\\Icons\\INV_Misc_QuestionMark', a, (0.62, 0.7, 0.82), glow=0.0)
        ga.text_at(cv_, 76, yy + 1, nm, 26, 'SemiBold', (1, 1, 1), shadow_k=0.8 * a, alpha=a)
    card = vp.Card(w, h, r=18)
    card.draw(pic, x, y, cv_)


def scene_drain_macros(S):
    items = ['w_dr7', 'w_dr8']
    off, last = S.chain(items, 0.7, 0.5)
    o7, o8 = off['w_dr7'], off['w_dr8']
    D7 = S.D['w_dr7']
    sg = S.seg('w_dr7')
    if len(sg) < 2:
        sg = [(0.0, D7 * 0.45), (D7 * 0.5, D7)]
    T_c1 = o7 + sg[0][0] + 1.65
    T_c2 = o7 + sg[1][0] + 0.85
    dur = last + 1.2
    CW, CH = 1420, 640
    WINP = (806.0, 356.0, 1298.0, 630.0)
    PS = 1.85
    PX, PY = 24, 78
    PILLW = {'Create macros': 170.0, 'Create curse macros': 190.0}

    def centers(sm):
        """where the two buttons are right now (the page moves a little when the macros appear)"""
        out = {}
        for it in sm.dump()[0]:
            if it.get('k') == 'txt' and it.get('text') in PILLW:
                out[it['text']] = ((it['l'] + it['r']) / 2.0, (it['t'] + it['b']) / 2.0)
        return out

    def make():
        import dr_sim
        L = WLive(('Macros', 'for your bars'), (CW, CH))
        mk = suite_pages(S)
        sim = mk(lambda: dr_sim.build(style='firstclass'), 'WarlockDrain', 'WarlockStones', 'WarlockDrain', 15)
        P = Sim(sim, WINP, PS, backdrops=False)
        st = dict(done=set(), names=[], born=[])
        # where the pointer goes: the first button now, the second one as the page looks after the first click
        pre = mk(lambda: dr_sim.build(style='firstclass'), 'WarlockDrain', 'WarlockStones', 'WarlockDrain', 15)
        g1 = centers(pre)['Create macros']
        pre.run("SLASH('macro'); TICK(2)")
        g2 = centers(pre)['Create curse macros']

        def sync():
            names = [str(x) for x in sim.run("local t = {} for i, m in ipairs(MACROS) do t[#t + 1] = m.name end return t").values()]
            while len(st['names']) < len(names):
                st['names'].append(names[len(st['names'])])
            return names

        def card_xy(g):
            return PX + (g[0] - WINP[0]) * PS, PY + (g[1] - WINP[1]) * PS

        def frame(t):
            for key, tc, code in (('c1', T_c1, "SLASH('macro')"), ('c2', T_c2, "SLASH('curses')")):
                if t >= tc and key not in st['done']:
                    st['done'].add(key)
                    n0 = len(st['names'])
                    sim.run(code + "; TICK(2)")
                    sync()
                    for j in range(n0, len(st['names'])):
                        st['born'].append(tc + 0.25 + 0.2 * (j - n0))
            pic = np.zeros((CH, CW, 3), np.float32) + np.array(TINT, np.float32)
            crop = P.image()
            ga.over(pic, crop, ga.rr_mask(crop.shape[1], crop.shape[0], 16), PX, PY)
            ga.text_at(pic, PX + 4, PY - 40, 'SUITE WINDOW  \u00b7  WARLOCK DRAIN', 22, 'Bold', (0.75, 0.6, 1.0), tracking=4.0, shadow_k=0.8)
            names = list(st['names'])
            alphas = [ease((t - b) / 0.35) for b in st['born']]
            fade_page = 1.0 - ease((t - (o8 - 0.2)) / 0.5)
            kp = fade_page
            if kp < 0.999:
                pic = pic * kp + (np.zeros_like(pic) + np.array(TINT, np.float32)) * (1 - kp)
            macro_panel_img = pic
            if kp > 0.004:
                tmp = pic.copy()
                macro_panel(tmp, 962, 24, 434, 592, names + [''] * (12 - len(names)), alphas + [0.0] * (12 - len(alphas)))
                pic = pic * (1 - kp) + tmp * kp if kp < 0.999 else tmp
            if t > o8 - 0.2:
                body = str(sim.run("for _, m in ipairs(MACROS) do if m.name == 'BaneAgony' then return m.body end end return '#showtooltip Bane of Agony\\n/cast [@mouseover,harm,nodead][] Bane of Agony'"))
                macro_text_card(pic, ease((t - (o8 - 0.1)) / 0.5), body, 'BaneAgony', t - o8)
            img = L.render(pic)
            # the pointer
            c1, c2 = card_xy(g1), card_xy(g2)
            start = (CW - 190, CH - 70)
            path = [(0.0, L.cx + start[0], L.cy + start[1]), (T_c1 - 0.8, L.cx + start[0], L.cy + start[1]), (T_c1 - 0.05, L.cx + c1[0], L.cy + c1[1]),
                    (T_c1 + 0.2, L.cx + c1[0], L.cy + c1[1]), (T_c2 - 0.1, L.cx + c2[0], L.cy + c2[1]), (T_c2 + 0.3, L.cx + c2[0], L.cy + c2[1]),
                    (T_c2 + 1.0, L.cx + c2[0] + 140, L.cy + c2[1] + 60)]
            x, y = smoothstep_path(path, t)
            press = 0.0
            for tc in (T_c1, T_c2):
                if tc <= t < tc + 0.5:
                    press = (t - tc) / 0.5
            ca = fade(t, T_c1 - 0.8, o8 - 0.1, 0.3)
            if ca > 0.004:
                cursor(img, x, y, press, a=ca)
                live = centers(sim)
                for lab, tc in (('Create macros', T_c1), ('Create curse macros', T_c2)):
                    ka = fade(t, tc - 0.5, tc + 0.7, 0.2) * ca
                    if ka > 0.004 and lab in live:
                        cx_, cy_ = card_xy(live[lab])
                        hw, hh = PILLW[lab] / 2.0 * PS + 6, 14.5 * PS + 6
                        neon_rect(img, L.cx + cx_ - hw, L.cy + cy_ - hh, L.cx + cx_ + hw, L.cy + cy_ + hh, ka, (0.4, 1.0, 0.6), r=12, lw=3)
            return img
        return frame
    caps = [('One click makes the drain macros', o7 + 0.1, T_c2 - 0.4), ('And a macro for every curse, plus Corruption', T_c2 - 0.4, o8 - 0.2),
            ('Mouse first, else your target; no addon needed', o8 + 0.1, dur - 0.1)]
    return vl.scene('macros', make, [(i, off[i]) for i in items], caps, tail=1.2, chapter='Macros')


# ------------------------------------------------------------------------------------------------------------------ the stones
ST_HS, ST_SS, ST_SHARD = 'Interface\\Icons\\stone11730', 'Interface\\Icons\\stone20757', 'Interface\\Icons\\item6265'
HS_C, SS_C = (1.0, 0.42, 0.5), (0.75, 0.5, 1.0)


def spot(pic, rects, k):
    """dims the picture except for some rectangles (k 0..1); works in place"""
    if k <= 0.004:
        return
    h, w = pic.shape[:2]
    m = np.zeros((h, w), np.float32)
    for (x0, y0, x1, y1) in rects:
        m[max(0, int(y0)):max(0, int(y1)), max(0, int(x0)):max(0, int(x1))] = 1.0
    m = cv2.GaussianBlur(m, (0, 0), 12)
    pic *= (1.0 - k * 0.62 * (1.0 - m))[..., None]


def bag_tile(img, x, y, tex, name, col, a, pop):
    """a stone in 'your bags' (x, y = top left); pop (0..1) is the little jump when it arrives"""
    if a <= 0.004:
        return
    size = 80
    x = int(x)
    yy = int(y) - int(14 * math.sin(max(0.0, min(1.0, pop)) * math.pi))
    tile(img, x, yy, size, tex, a, col, glow=0.9)
    ga.text_at(img, x + size + 18, yy + 20, name, 30, 'ExtraBold', (1, 1, 1), shadow_k=0.9 * a, alpha=a)


def scene_stones(S):
    items = ['w_st0', 'w_st1', 'w_st2', 'w_st3']
    off, last = S.chain(items, 0.6, 0.45)
    o = {k[2:]: v for k, v in off.items()}
    dur = last + 1.1
    CW, CH = 1412, 420
    SC = 4.2
    WIN = (916.8, 796.5, 916.8 + CW / SC, 796.5 + CH / SC)

    def segs(item, n, fr):
        sg = S.seg(item)
        if len(sg) >= n:
            return sg
        d = S.D[item]
        return [(d * fr[k], d * (fr[k + 1] if k + 1 < len(fr) else 1.0) - 0.2) for k in range(n)]
    g1, g2, g3 = segs('w_st1', 2, [0.0, 0.62]), segs('w_st2', 3, [0.0, 0.3, 0.62]), segs('w_st3', 2, [0.0, 0.5])
    T_hs, T_ss, T_merge = o['st0'] + 1.9, o['st0'] + 2.9, o['st0'] + 3.3
    T_p1 = o['st1'] + g1[0][0] + 1.1
    T_p2 = o['st1'] + g1[1][0] - 0.25
    T_hide = T_p2 + 0.5
    T_swap = o['st2'] - 0.2
    T_c = [o['st2'] + g2[0][0] + 0.05, o['st2'] + g2[1][0] + 0.05, o['st2'] + g2[2][0] + 0.05]
    T_sh0 = o['st3'] + g3[0][0] + 0.3
    T_none = o['st3'] + g3[1][0] + 0.15
    R_MISS, R_NAME, R_COST, R_ALL, R_PLATE = (320, 76, 724, 152), (320, 152, 740, 214), (744, 152, 966, 214), (320, 214, 790, 272), (92, 206, 226, 278)

    def make():
        L = WLive(('Healthstone', 'and Soulstone'), (CW, CH), dx=70)
        A = stones_sim(WIN, SC)
        A.run("SETMANA(2000); TICK(3)")
        B = stones_sim(WIN, SC)
        B.run("SETMANA(2000); TICK(3)")
        st = dict(p1=False, p2=False, none=False, last=None)
        icon = L.px(181, 183)
        co_shard = L.co.add('SOUL SHARDS', L.px(155, 242), (L.lx, L.cy + 226), (0.85, 0.65, 1.0), align='ra')
        co_none = L.co.add('NO SHARD: THE BUTTON WAITS', L.px(1190, 148), (L.cx + 1190, L.cy - 92), (1.0, 0.35, 0.65), align='ma')
        start = (1560, 700)

        def frame(t):
            if t >= T_p1 and not st['p1']:
                st['p1'] = True
                A.run("ITEMS[9421] = 1; SHARDS = SHARDS - 1; SETMANA(1100); FIRE('BAG_UPDATE_DELAYED'); TICK()")
            if t >= T_p2 and not st['p2']:
                st['p2'] = True
                A.run("ITEMS[16896] = 1; SHARDS = SHARDS - 1; SETMANA(400); FIRE('BAG_UPDATE_DELAYED'); TICK()")
            if t >= T_none and not st['none']:
                st['none'] = True
                B.run("SHARDS = 0; FIRE('BAG_UPDATE_DELAYED'); TICK(3)")
            kb = ease((t - (T_swap - 0.1)) / 0.5)
            if t < T_swap + 0.5:
                pa = A.image()
                if not st['p2']:
                    st['last'] = pa
                elif st['last'] is not None:
                    kf = ease((t - T_p2 - 0.1) / 0.45)
                    pa = st['last'] * (1 - kf) + pa * kf
                if t >= T_hide - 0.02 and t < T_swap - 0.1:
                    ka = ease((t - T_hide) / 0.4)
                    chip(pa, CW / 2, CH / 2, 'BOTH IN YOUR BAGS: THE CARD HIDES', (0.4, 1.0, 0.7), 36, ka, anchor='m')
                pic = pa
                if kb > 0.004:
                    pic = pa * (1 - kb) + B.image() * kb
            else:
                pic = B.image()
            # st0: the two stones that the one button makes
            if t < o['st1'] + 0.2:
                kh, ks = ease((t - T_hs) / 0.4), ease((t - T_ss) / 0.4)
            else:
                kh = ks = 0.0
            if t >= T_p2 + 0.1 and t < o['st2']:
                pass
            # st2: what the card says
            if t >= T_swap - 0.1 and t < o['st3'] - 0.05:
                k = [ease((t - T_c[0]) / 0.3) * (1 - ease((t - T_c[1] + 0.05) / 0.3)),
                     ease((t - T_c[1]) / 0.3) * (1 - ease((t - T_c[2] + 0.05) / 0.3)),
                     ease((t - T_c[2]) / 0.3)]
                kk = max(k)
                rects = [R_MISS] if k[0] > 0.5 else ([R_NAME] if k[1] > 0.5 else [R_COST])
                spot(pic, rects, kk)
                for kj, rc, col, txt, cx_, cy_ in ((k[0], R_MISS, (1.0, 0.45, 0.75), 'WHAT IS MISSING', 990, 115), (k[1], R_NAME, (0.4, 0.95, 1.0), 'WHAT IT CREATES', 1010, 245),
                                                     (k[2], R_COST, (1.0, 0.8, 0.35), 'WHAT IT COSTS', 1010, 245)):
                    if kj > 0.004:
                        neon_rect(pic, rc[0], rc[1], rc[2], rc[3], kj, col, r=12, lw=3)
                        chip(pic, cx_, cy_, txt, col, 28, kj, anchor='m')
            # st3: the plate that counts the shards
            if t >= o['st3'] - 0.05:
                kp = fade(t, o['st3'] + g3[0][0] + 0.1, T_none - 0.1, 0.3)
                spot(pic, [R_PLATE], kp * 0.8)
                neon_rect(pic, R_PLATE[0], R_PLATE[1], R_PLATE[2], R_PLATE[3], kp, (0.85, 0.65, 1.0), r=12, lw=3)
            img = L.render(pic)
            # the stones' icons above the card, flowing into the button
            for kk_, tex, col, name, cx_ in ((kh, ST_HS, HS_C, 'HEALTHSTONE', icon[0] - 120), (ks, ST_SS, SS_C, 'SOULSTONE', icon[0] + 120)):
                if kk_ > 0.004:
                    ft = fade(t, T_hs - 0.5, o['st1'] - 0.05, 0.3)
                    a_ = kk_ * ft
                    tile(img, cx_ - 55, 215 - int(12 * (1 - kk_)), 110, tex, a_, col)
                    ga.text_at(img, cx_, 334, name, 24, 'Bold', tuple(np.clip(np.array(col) * 1.1 + 0.25, 0, 1)), tracking=2.0, anchor='ma', shadow_k=0.9 * a_, alpha=a_)
                    km = ease((t - T_merge) / 0.5)
                    pulse_line(img, (cx_, 360), (icon[0] + (cx_ - icon[0]) * 0.2, icon[1] - 90), min(1.0, max(0.0, (t - T_merge) / 0.6)), col, a=a_ * km)
            # st1: the stones in your bags
            if t >= o['st1'] and t < o['st2'] + 0.3:
                ba = fade(t, o['st1'] + 0.3, o['st2'] - 0.05, 0.3)
                if ba > 0.004:
                    mid = L.cx + CW / 2
                    ga.text_at(img, mid, 816, 'IN YOUR BAGS', 22, 'Bold', (0.8, 0.9, 1.0), tracking=5.0, anchor='ma', shadow_k=0.9 * ba, alpha=ba)
                    bag_tile(img, mid - 330, 848, ST_HS, 'Healthstone', HS_C, ba * ease((t - T_p1 - 0.25) / 0.3), (t - T_p1 - 0.25) / 0.5)
                    bag_tile(img, mid + 40, 848, ST_SS, 'Soulstone', SS_C, ba * ease((t - T_p2 - 0.25) / 0.3), (t - T_p2 - 0.25) / 0.5)
            L.co.draw(img, co_shard, fade(t, o['st3'] + g3[0][0] + 0.1, T_none - 0.1, 0.3))
            L.co.draw(img, co_none, fade(t, T_none + 0.5, dur - 0.1, 0.3))
            # the pointer that presses the button
            if T_p1 - 0.9 <= t <= T_p2 + 1.0:
                path = [(T_p1 - 0.9, start[0], start[1]), (T_p1 - 0.1, icon[0] + 14, icon[1] + 16), (T_p1 + 0.3, icon[0] + 14, icon[1] + 16),
                        (T_p2 - 0.1, icon[0] + 14, icon[1] + 16), (T_p2 + 0.3, icon[0] + 14, icon[1] + 16), (T_p2 + 1.0, start[0], start[1])]
                x, y = smoothstep_path(path, t)
                press = 0.0
                for tp in (T_p1, T_p2):
                    if tp <= t < tp + 0.4:
                        press = (t - tp) / 0.4
                ca = fade(t, T_p1 - 0.9, T_p2 + 1.0, 0.3)
                cursor(img, x, y, press, a=ca)
                for tp in (T_p1, T_p2):
                    if tp <= t < tp + 0.6:
                        ripple(img, icon[0], icon[1], (t - tp) / 0.6, (0.4, 1.0, 0.7), 50, 120)
            return img
        return frame
    caps = [('One button for your Healthstone and Soulstone', o['st0'] + 0.1, o['st1'] - 0.1),
            ('It creates the first stone you are missing and can pay for', o['st1'] + 0.1, o['st1'] + g1[1][0] - 0.1),
            ('Both in your bags: the card hides itself', o['st1'] + g1[1][0] + 0.1, o['st2'] - 0.1),
            ('The card: what is missing, what it creates, what it costs', o['st2'] + 0.1, o['st3'] - 0.1),
            ('Every stone takes a Soul Shard', o['st3'] + 0.1, T_none - 0.1),
            ('No shard: the button waits', T_none + 0.1, dur - 0.1)]
    return vl.scene('stones', make, [(i, off[i]) for i in items], caps, tail=1.1, chapter='Warlock Stones')


# ------------------------------------------------------------------------------------------------------------------ the wand
MONO = '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf'
_box_cache = {}


def mono(img, x, y, text, size, color, a=1.0):
    """a line of typewriter text (x, y = top left); returns the advance of one character"""
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype(MONO, size)
    if a > 0.004 and text:
        w = int(f.getlength(text)) + 8
        lay = Image.new('L', (w, int(size * 1.4)), 0)
        ImageDraw.Draw(lay).text((2, 0), text, font=f, fill=255)
        m = np.asarray(lay).astype(np.float32) / 255.0 * a
        ga.over(img, np.zeros((m.shape[0], m.shape[1], 3), np.float32) + np.array(color, np.float32), m, int(x) - 2, int(y))
    return f.getlength('M')


def glass_box(img, x, y, w, h, a=1.0):
    if (w, h) not in _box_cache:
        m = 40
        cv_ = np.zeros((h + 2 * m, w + 2 * m, 3), np.float32) + np.array(TINT, np.float32)
        ga.glass(cv_, m, m, w, h, r=22, alpha=0.72, glow=0.5)
        _box_cache[(w, h)] = cv_
    base = _box_cache[(w, h)]
    X0, Y0 = int(x) - 40, int(y) - 40
    sx0, sy0 = max(0, -X0), max(0, -Y0)
    ex, ey = min(base.shape[1], img.shape[1] - X0), min(base.shape[0], img.shape[0] - Y0)
    reg = img[Y0 + sy0:Y0 + ey, X0 + sx0:X0 + ex]
    reg[:] = reg * (1 - a) + base[sy0:ey, sx0:ex] * a


def mouse_glyph(img, cx, cy, k=0.0, a=1.0, w=116, h=184, color=(1.0, 0.35, 0.7)):
    """a computer mouse; k lights its right button"""
    if a <= 0.004:
        return
    x, y = int(cx - w / 2), int(cy - h / 2)
    body = ga.rr_mask(w, h, w // 2)
    inner = np.zeros((h, w), np.float32)
    inner[4:h - 4, 4:w - 4] = ga.rr_mask(w - 8, h - 8, w // 2 - 4)
    ring = np.clip(body - inner, 0, 1)
    yy, xx = np.mgrid[0:h, 0:w]
    split = int(h * 0.44)
    right = ((yy < split) & (xx >= w // 2)).astype(np.float32) * inner
    c = np.array(color, np.float32)
    fill = np.zeros((h, w, 3), np.float32) + np.array((0.12, 0.06, 0.24), np.float32)
    fill = fill * (1 - right[..., None] * k) + c * 0.85 * right[..., None] * k
    ga.over(img, fill, inner * a, x, y)
    ln = np.zeros((h, w), np.float32)
    ln[:split, w // 2 - 1:w // 2 + 1] = 1
    ln[split - 1:split + 1, :] = 1
    ln *= inner
    ga.over(img, np.zeros((h, w, 3), np.float32) + np.array((0.6, 0.5, 0.85), np.float32), ln * 0.75 * a, x, y)
    g = np.zeros((h + 60, w + 60, 3), np.float32)
    g[30:30 + h, 30:30 + w] = np.array((0.4, 0.95, 1.0), np.float32) * ring[..., None]
    ga.screen(img, cv2.GaussianBlur(g, (0, 0), 7) * (0.5 + 0.9 * k) * a, x - 30, y - 30)
    ga.over(img, np.zeros((h, w, 3), np.float32) + np.array((0.55, 1.0, 1.0), np.float32), ring * a, x, y)
    if k > 0.004:
        gl = np.zeros((h + 80, w + 80, 3), np.float32)
        gl[40:40 + h, 40:40 + w] = c * right[..., None]
        ga.screen(img, cv2.GaussianBlur(gl, (0, 0), 14) * 0.9 * k * a, x - 40, y - 40)


def phrase_rect(sim, needle, phrases):
    """where a phrase of a wrapped text of the page is drawn (game coordinates)"""
    import wowsim
    for it in sim.dump()[0]:
        if it.get('k') == 'txt' and needle in str(it.get('text')):
            plain = wowsim.strip(it['text'])
            size = it.get('size', 11)
            lines = wowsim.wrap_lines(plain, size, it['r'] - it['l'])
            f = wowsim.font(float(size) * 0.96)
            lh = size * 1.17 + (it.get('spacing') or 0)
            for ph in phrases:
                for i, line in enumerate(lines):
                    j = line.find(ph)
                    if j >= 0:
                        x0 = it['l'] + f.getlength(line[:j])
                        return (x0, it['t'] + i * lh, x0 + f.getlength(ph), it['t'] + (i + 1) * lh)
    return None


def scene_wand(S):
    items = ['w_wand0', 'w_wand1']
    off, last = S.chain(items, 0.6, 0.5)
    o0, o1 = off['w_wand0'], off['w_wand1']
    dur = last + 1.3
    g = S.seg('w_wand1')
    if len(g) < 2:
        d = S.D['w_wand1']
        g = [(0.0, d * 0.45), (d * 0.5, d)]
    VW, VH = 1500, 750
    V_PAGE = (985, 395, 1100)
    T_page = o0 + 0.9
    T_swap = o1 - 0.3
    T_c1 = o1 + g[0][0] + 1.6
    T_c2 = o1 + g[1][0] + 1.0
    T_c3 = o1 + g[1][0] + 2.2
    T_mouse, T_harm, T_dead = T_c1 - 0.9, o1 + g[1][0] + 0.1, o1 + g[1][0] + 1.7
    PW = 430
    PX = (45, 535, 1025)
    PY = 56
    MAC = (380, 330, 1080, 390)

    def make():
        vp.bolder_text(2)
        L = WLive(('Wand', 'Right-Click'), (VW, VH))
        gi_sim = gs.wand_sim()
        gi.patch(gi_sim)
        gs.set_versions(gi_sim)
        gs.add_fakes(gi_sim, ('MageWand',))
        gi_sim.run("MageSuite.Open('MageWand')")
        gi_sim.run("MageSuite.FirstClass.ui.Animate(0)")
        gi_sim.run("for _, n in ipairs({ 'MageIntelFrame', 'MageWandButton' }) do if _G[n] and _G[n].Hide then _G[n]:Hide() end end")
        page = gs.draw(gi_sim, gs.rect(gi_sim, 'MageSuiteFrame'), 2, bg=(0.05, 0.02, 0.12))
        r_cls = phrase_rect(gi_sim, 'hostile, living', ['mage, priest and warlock', 'warlock'])
        M = view_matrix(V_PAGE[0], V_PAGE[1], V_PAGE[2], VW, VH)

        def to_card(rc):
            x0, y0, x1, y1 = rc
            p0 = M @ np.array([(x0 - 570) * 2.0, (y0 - 240) * 2.0, 1.0], np.float32)
            p1 = M @ np.array([(x1 - 570) * 2.0, (y1 - 240) * 2.0, 1.0], np.float32)
            return p0[0], p0[1], p1[0], p1[1]
        warped = warp(page, M, VW, VH)
        cls_rect = to_card(r_cls) if r_cls else None
        TOK = [('@mouseover', 9, 19, (0.4, 0.95, 1.0), 'UNDER THE MOUSE', T_mouse), ('harm', 20, 24, (1.0, 0.45, 0.75), 'HOSTILE ONLY', T_harm), ('nodead', 25, 31, (1.0, 0.8, 0.35), 'ALIVE ONLY', T_dead)]
        FS = 42

        def world(t):
            pic = np.zeros((VH, VW, 3), np.float32) + np.array(TINT, np.float32)
            ka = ease((t - (T_swap + 0.05)) / 0.5)
            # the three units under the pointer
            k1 = ease((t - T_c1) / 0.3)
            plate(pic, PX[0], PY, 'HOSTILE', 'Mangy Wolf', 100, w=PW, a=ka)
            plate(pic, PX[1], PY, 'QUEST GIVER', 'Fenn', 100, w=PW, a=ka, friendly=True)
            plate(pic, PX[2], PY, 'CORPSE', 'Mangy Wolf', 0, w=PW, a=ka * 0.75)
            ga.text_at(pic, PX[1] + PW - 58, PY + 62, '!', 64, 'ExtraBold', (1.0, 0.85, 0.3), anchor='ma', shadow_k=0.9 * ka, alpha=ka)
            neon_rect(pic, PX[0] - 10, PY - 10, PX[0] + PW + 10, PY + 140, k1 * ka, (0.4, 0.95, 1.0), r=18, lw=4)
            ripple(pic, PX[0] + PW / 2, PY + 65, (t - T_c1) / 0.6, (0.4, 0.95, 1.0), 90, 215, a=ka)
            for tc, cx, txt, col in ((T_c1, PX[0] + PW / 2, 'TARGET + WAND', (0.4, 1.0, 0.7)), (T_c2, PX[1] + PW / 2, 'NORMAL CLICK: TALK', (0.6, 0.72, 1.0)),
                                     (T_c3, PX[2] + PW / 2, 'NORMAL CLICK: LOOT', (0.6, 0.72, 1.0))):
                chip(pic, cx, 222, txt, col, 26, ease((t - tc - 0.1) / 0.3) * ka, anchor='m')
            # the mouse
            press = 0.0
            for tc in (T_c1, T_c2, T_c3):
                if tc <= t < tc + 0.5:
                    press = 1.0 - abs((t - tc) / 0.5 * 2 - 0.5) if t - tc < 0.25 else max(0.0, 1.0 - (t - tc - 0.25) / 0.25)
            mouse_glyph(pic, 190, 500, press, a=ka)
            ga.text_at(pic, 190, 636, 'RIGHT-CLICK', 26, 'Bold', (0.85, 0.9, 1.0), tracking=3.0, anchor='ma', shadow_k=0.9 * ka, alpha=ka)
            # the macro behind it
            glass_box(pic, MAC[0], MAC[1], MAC[2], MAC[3], ka)
            if ka > 0.004:
                ga.text_at(pic, MAC[0] + 40, MAC[1] + 22, 'THE MACRO BEHIND THE RIGHT-CLICK', 20, 'Bold', (0.75, 0.6, 1.0), tracking=4.0, shadow_k=0.8 * ka, alpha=ka)
                line1 = '/target [@mouseover,harm,nodead]'
                adv = mono(pic, 0, -100, 'M', FS, (1, 1, 1), 0.0)
                x0 = MAC[0] + (MAC[2] - len(line1) * adv) / 2
                y1 = MAC[1] + 62
                base = (0.82, 0.9, 1.0)
                mono(pic, x0, y1, line1, FS, base, ka)
                for name, i0, i1, col, lab, tt in TOK:
                    kk = ease((t - tt) / 0.35) * ka
                    if kk > 0.004:
                        mono(pic, x0 + i0 * adv, y1, line1[i0:i1], FS, col, kk)
                for n_, (name, i0, i1, col, lab, tt) in enumerate(TOK):
                    kk = ease((t - tt) / 0.35) * ka
                    if kk > 0.004:
                        xa, xb = x0 + i0 * adv, x0 + i1 * adv
                        uy = y1 + 54
                        ga.over(pic, np.zeros((8, int(xb - xa), 3), np.float32) + np.array(col, np.float32), np.ones((8, int(xb - xa)), np.float32) * kk, int(xa), uy)
                        ly = uy + 18 + 44 * n_
                        xm = (xa + xb) / 2
                        ga.over(pic, np.zeros((int(ly - uy - 6), 4, 3), np.float32) + np.array(col, np.float32), np.ones((int(ly - uy - 6), 4), np.float32) * kk, int(xm) - 2, uy + 8)
                        ga.text_at(pic, xm, ly, lab, 26, 'Bold', tuple(np.clip(np.array(col) * 1.1 + 0.25, 0, 1)), tracking=2.0, anchor='ma', shadow_k=0.9 * kk, alpha=kk, glow=col)
                y2 = MAC[1] + 292
                mono(pic, x0, y2, '/cast !Shoot', FS, base, ka)
                k2 = ease((t - (T_c1 + 0.2)) / 0.35) * ka
                if k2 > 0.004:
                    mono(pic, x0, y2, '/cast !Shoot', FS, (0.45, 1.0, 0.7), k2)
                    ga.text_at(pic, x0 + 12 * adv + 40, y2 + 6, 'STARTS YOUR WAND', 26, 'Bold', (0.55, 1.0, 0.75), tracking=2.0, shadow_k=0.9 * k2, alpha=k2, glow=(0.3, 1.0, 0.6))
            return pic

        def frame(t):
            kp = 1.0 - ease((t - T_swap) / 0.5)
            if kp > 0.001:
                pg = warped.copy()
                if cls_rect:
                    kh_ = fade(t, T_page, T_swap + 0.2, 0.25)
                    if kh_ > 0.004:
                        x0_, y0_, x1_, y1_ = int(cls_rect[0] - 4), int(cls_rect[1] + 2), int(cls_rect[2] + 4), int(cls_rect[3] - 1)
                        mk_ = ga.rr_mask(x1_ - x0_, y1_ - y0_, 8)
                        ga.screen(pg, (np.zeros((y1_ - y0_, x1_ - x0_, 3), np.float32) + np.array(VIOLET, np.float32) * 0.45 * (0.8 + 0.2 * math.sin(t * 7.0)) * kh_) * mk_[..., None], x0_, y0_)
                        bar_ = np.zeros((4, x1_ - x0_, 3), np.float32) + np.clip(np.array(VIOLET, np.float32) * 1.1 + 0.3, 0, 1)
                        ga.over(pg, bar_, np.ones((4, x1_ - x0_), np.float32) * kh_, x0_, y1_ + 1)
                pic = pg
            if kp < 0.999:
                w_ = world(t)
                pic = w_ if kp <= 0.001 else pg * kp + w_ * (1 - kp)
            img = L.render(pic)
            # the classes that can use a wand
            ca = fade(t, o0 + 0.3, T_swap + 0.2, 0.3)
            if ca > 0.004:
                for name, cx_, lit in (('MAGE', 700, False), ('PRIEST', 880, False), ('WARLOCK', 1100, True)):
                    kl = ease((t - (o0 + 1.0)) / 0.3) if lit else 0.0
                    chip(img, cx_, L.cy - 46, name, VIOLET if lit else (0.55, 0.6, 0.8), 30 if lit else 26, ca * (0.5 + 0.5 * kl if lit else 0.55), anchor='m')
            # the pointer
            if t >= T_c1 - 1.2:
                def pc(px_, py_):
                    return L.cx + px_, L.cy + py_
                p1 = pc(PX[0] + PW / 2 + 40, PY + 80)
                p2 = pc(PX[1] + PW / 2 + 40, PY + 80)
                p3 = pc(PX[2] + PW / 2 + 40, PY + 80)
                p0 = pc(1380, 470)
                path = [(T_c1 - 1.2, p0[0], p0[1]), (T_c1 - 0.1, p1[0], p1[1]), (T_c1 + 0.6, p1[0], p1[1]), (T_c2 - 0.15, p2[0], p2[1]), (T_c2 + 0.3, p2[0], p2[1]),
                        (T_c3 - 0.15, p3[0], p3[1]), (T_c3 + 0.5, p3[0], p3[1]), (T_c3 + 1.2, p0[0], p0[1])]
                x, y = smoothstep_path(path, t)
                press = 0.0
                for tc in (T_c1, T_c2, T_c3):
                    if tc <= t < tc + 0.4:
                        press = (t - tc) / 0.4
                cursor(img, x, y, press, a=fade(t, T_c1 - 1.2, T_c3 + 1.2, 0.3))
            return img
        return frame
    caps = [('Wand Right-Click works for warlocks, too', o0 + 0.1, o1 - 0.2),
            ('Right-click a hostile monster: it is targeted and your wand starts', o1 + g[0][0] + 0.1, o1 + g[0][1] + 0.3),
            ('Friendly units, quest givers and corpses keep the normal right-click', o1 + g[1][0] + 0.1, dur - 0.1)]
    return vl.scene('wand', make, [(i, off[i]) for i in items], caps, tail=1.3, chapter='Wand Right-Click')

def build_scenes(S):
    tiles = [('Interface\\Icons\\Spell_Shadow_LifeDrain02', 'DRAIN', LIFE_C), ('Interface\\Icons\\INV_Stone_04', 'STONES', SOUL_C), ('Interface\\Icons\\INV_Wand_07', 'WAND', (0.4, 0.9, 1.0))]
    sc = [vl.scene('title', vl.title_card('WARLOCK TOOLS', 'DRAIN  \u00b7  STONES  \u00b7  WAND', tiles), [('w_title', 0.6)], [], tail=1.1, chapter='Intro'),
          scene_hub(S), scene_drain_main(S), scene_drain_keys(S), scene_drain_macros(S), scene_stones(S), scene_wand(S)]
    lines = [('Free on CurseForge', 112, 'ExtraBold', (1, 1, 1), (1.0, 0.25, 0.6)),
             ('Search for \u201cAddon Suite 3000\u201d', 60, 'SemiBold', (0.85, 0.98, 1.0), (0.2, 0.8, 1.0)),
             ('Fourteen addons for mage, warlock and paladin', 36, 'Medium', (0.82, 0.86, 1.0), None)]
    credits = ['Music: \u201cStarry Night Mall\u201d by OpenMindAudio \u00b7 Pixabay', 'Narration: synthetic voice (Kokoro)']
    o1 = 0.5 + S.D['w_outro0'] + 0.5
    sc.append(vl.scene('outro', vl.end_card(lines, ('WARLOCK',), credits), [('w_outro0', 0.5), ('w_outro1', o1)], [], tail=3.4, chapter='Get it'))
    return sc
