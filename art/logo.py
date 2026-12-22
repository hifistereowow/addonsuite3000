"""First Class logo (square) and README banner (wide), drawn from the sprites in art/export.

    python art/logo.py [output folder]        (default: ../assets)

needs numpy, scipy, opencv-python, pillow, cairocffi and art/fonts/Yellowtail.ttf (see art/README.md)
"""
import sys, time, json
from logolib import *

PINK = (1.0, 0.18, 0.62)
PINK_CORE = (1.0, 0.82, 0.92)
CYAN = (0.2, 0.9, 1.0)
CYAN_CORE = (0.85, 1.0, 1.0)


def dev_blur(img, sigma_final, ss):
    return blur(img, sigma_final * ss)


# =============================================================== scene (everything behind the sprites)
def build_scene(cv, hz, sun_c, sun_r, vpx, road_hw, towers, sky_u, seed=3, glow_scale=0.62, glow_gain=0.8, sky_stops=SKY_STOPS, star_n=900,
                near_h=(38, 128), mid_h=(30, 82), far_h=(22, 56), gap=(40, 200), clouds_on=True, lane_x=None):
    """returns (display-space image at final size, linear scene at device size)"""
    ss = cv.ss
    cx, cy = sun_c
    u = sky_u                                  # size factor of the city relative to the 780 px window art
    xx, yy = cv.xx, cv.yy
    img = np.concatenate([sky(cv, hz, sky_stops), np.ones((cv.ph, cv.pw, 1), np.float32)], -1)
    img[..., :3] += stars(cv, hz, n=star_n, seed=5, size=1.0 * max(1.0, u * 0.9)) * 1.6
    glow, a_disc, sun_rgb = sun(cv, hz, cx, cy, sun_r, glow_gain=glow_gain, glow_scale=glow_scale)
    img[..., :3] += glow
    if clouds_on:
        cl = clouds(cv, hz, cx, hz / 532.0, seed=seed)
    img[..., :3] = img[..., :3] * (1 - a_disc[..., None]) + sun_rgb * a_disc[..., None]
    if clouds_on:
        img = over(img, cl.astype(np.float32))
    # horizon haze
    hzb = smoothstep(hz * 0.81, hz, yy) * (1 - smoothstep(hz, hz * 1.03, yy))
    img[..., :3] += (hzb[..., None] ** 1.6) * lin((1.0, 0.55, 0.42)) * 0.55 * (1 - 0.85 * a_disc[..., None])

    # ---- skyline
    layers = [
        ('far', make_buildings(21, -10, cv.wf + 10, 14 * u, 34 * u, far_h[0] * u, far_h[1] * u, cx, (gap[0] * u, gap[1] * u)), (0.40, 0.16, 0.48), (0.82, 0.36, 0.46), 0.25, 0.35, 0.0),
        ('mid', make_buildings(8, -10, cv.wf + 10, 18 * u, 40 * u, mid_h[0] * u, mid_h[1] * u, cx, (gap[0] * u, gap[1] * u)), (0.13, 0.05, 0.27), (0.34, 0.13, 0.36), 0.45, 0.7, 0.5),
        ('near', make_buildings(4, -20, cv.wf + 20, 22 * u, 50 * u, near_h[0] * u, near_h[1] * u, cx, (gap[0] * u, gap[1] * u)), (0.035, 0.015, 0.105), (0.13, 0.05, 0.19), 0.85, 1.0, 0.9),
    ]
    for name, blds, ct, cb, wg, wa, rg in layers:
        s_, r_, w_ = skyline_layer(cv, blds, hz + 2 * u, cx, ct, cb, wg, wa, rg, u=u)
        img = over(img, to_lin(s_))
        if rg > 0:
            img = over(img, to_lin(r_))
            img[..., :3] += to_lin(r_)[..., :3] * 1.1
        wl = to_lin(w_)
        img[..., :3] = img[..., :3] * (1 - wl[..., 3:4] * 0.9) + wl[..., :3] * wg * 1.9
        if name == 'far':
            hzz = smoothstep(hz * 0.83, hz * 1.01, yy)[..., None] * lin((1.0, 0.55, 0.42)) * 0.25
            img[..., :3] += hzz * 0.8
    if towers:
        tl = towers_layer(cv, [(x, w, h, c1, c2) for (x, w, h, c1, c2) in towers], hz + 2 * u, u=u)
        img = over(img, tl)
        img[..., :3] += tl[..., :3] * 1.4

    # ---- ground: glossy road with the mirrored city
    rng = np.random.default_rng(seed)
    hb = cv.hf
    t = np.clip((yy - hz) / (hb - hz), 0, 1)
    half = road_hw * t + 0.3
    onroad = np.clip((half - np.abs(xx - vpx)) * ss / 1.5 + 0.5, 0, 1)
    asph_top, asph_bot = np.array(hexc('#3a1654')), np.array(hexc('#0a0414'))
    shou_top, shou_bot = np.array(hexc('#24103c')), np.array(hexc('#05020c'))
    tt3 = t[..., None]
    asph = asph_top * (1 - tt3) ** 0.8 + asph_bot * (1 - (1 - tt3) ** 0.8)
    shou = shou_top * (1 - tt3) ** 0.9 + shou_bot * (1 - (1 - tt3) ** 0.9)
    ground = lin(shou * (1 - onroad[..., None]) + asph * onroad[..., None])
    ysrc = np.clip(hz - (yy - hz) * 1.9, 0, cv.hf - 1)
    refl = cv2.remap(img[..., :3], (xx * ss - 0.5).astype(np.float32), (ysrc * ss - 0.5).astype(np.float32), cv2.INTER_LINEAR)
    refl = blur(refl, 26.0 * u * ss / 2) * 0.55 + cv2.GaussianBlur(refl, (0, 0), 2.6 * u * ss / 2) * 0.45
    # shimmer
    sm = 2
    xs_ = (np.arange(cv.pw // sm, dtype=np.float32) + 0.5) * sm / ss
    ys_ = (np.arange(cv.ph // sm, dtype=np.float32) + 0.5) * sm / ss
    gx, gy = np.meshgrid(xs_, ys_)
    streak = 0.65 + 0.35 * fbm((gx * 0.05 / u, gy * 1.1 / u), rng, octaves=3, base=(1, 1))
    streak = cv2.resize(streak.astype(np.float32), (cv.pw, cv.ph), interpolation=cv2.INTER_LINEAR)
    fres = ((0.55 * (1 - t) ** 1.7 + 0.05) * (0.25 + 0.75 * onroad))[..., None]
    road = ground + refl * fres * streak[..., None]
    below = (yy > hz - 0.5 * u).astype(np.float32)[..., None]
    road_layer = np.concatenate([road, np.ones_like(t)[..., None]], -1) * below
    img = over(img, road_layer.astype(np.float32))
    img[..., :3] += (np.exp(-((yy - (hz + 0.3)) / (0.9 * u)) ** 2)[..., None] * lin((1.0, 0.82, 0.62)) * 0.7).astype(np.float32)

    # ---- lane paint (perspective): neon edge lines and dashes
    def paint(ctx):
        def rx(off, tt):
            return vpx + off * tt
        for off, col, wd in ((-road_hw, (1.0, 0.36, 0.62), 5.0 * u), (road_hw, (1.0, 0.36, 0.62), 5.0 * u)):
            g = cairo.LinearGradient(0, hz, 0, hb)
            g.add_color_stop_rgba(0, *col, 0.0); g.add_color_stop_rgba(0.15, *col, 0.55); g.add_color_stop_rgba(1, *col, 0.9)
            ctx.set_source(g)
            ctx.move_to(rx(off, 0) - 0.3, hz); ctx.line_to(rx(off, 0) + 0.3, hz)
            ctx.line_to(rx(off, 1) + wd / 2, hb); ctx.line_to(rx(off, 1) - wd / 2, hb); ctx.close_path(); ctx.fill()
        for sgn in (-1, 1):
            ctx.set_source_rgba(0.55, 0.45, 0.75, 0.55); ctx.set_line_width(1.0 * u)
            ctx.move_to(rx(sgn * road_hw * 1.25, 0.02), hz + 1); ctx.line_to(rx(sgn * road_hw * 1.25, 1), hb); ctx.stroke()
        lanes = [(-0.665, (0.35, 0.92, 1.0), 4.2), (-0.333, (1.0, 0.45, 0.8), 4.0), (0.333, (1.0, 0.45, 0.8), 4.0), (0.665, (0.35, 0.92, 1.0), 4.2), (0.0, (1.0, 0.85, 0.5), 3.4)] if lane_x is None else lane_x
        ph = 0.35
        P = 0.30
        for frac, col_, w in lanes:
            off = frac * road_hw
            for i in range(-2, 60):
                z0 = 1.0 + (i - ph) * P
                z1 = z0 + P * 0.44
                if z0 < 1.0 and z1 < 1.0:
                    continue
                z0c = max(z0, 1.0)
                if z1 <= z0c:
                    continue
                ta, tb = 1.0 / z0c, 1.0 / z1
                if tb < 0.012:
                    continue
                xa, ya = rx(off, ta), hz + (hb - hz) * ta
                xb_, yb_ = rx(off, tb), hz + (hb - hz) * tb
                wa, wb = w * u * ta, w * u * tb
                fade = min(1.0, (ta - 0.02) / 0.10)
                ctx.set_source_rgba(col_[0], col_[1], col_[2], 0.95 * fade)
                ctx.move_to(xa - wa / 2, ya); ctx.line_to(xa + wa / 2, ya); ctx.line_to(xb_ + wb / 2, yb_); ctx.line_to(xb_ - wb / 2, yb_); ctx.close_path(); ctx.fill()
    pl = cv.llayer(paint)
    # the dashes glow
    dsh = pl[..., :3]
    g = dsh * 1.6 + blur(dsh, 5 * u * ss / 2) * 2.2 + blur(dsh, 16 * u * ss / 2) * 1.4
    g[: int(hz * ss)] = 0
    img = over(img, pl)
    img[..., :3] += g * 0.55

    # ---- lens streak + bloom
    fl = np.exp(-((yy - (hz - 1.0 * u)) / (1.3 * u)) ** 2) * (np.exp(-np.abs(xx - cx) / (230 * u)) * 0.9 + 0.1)
    fl2 = np.exp(-((yy - (hz - 1.0 * u)) / (7.0 * u)) ** 2) * np.exp(-np.abs(xx - cx) / (300 * u)) * 0.25
    img[..., :3] += (fl[..., None] * lin((1.0, 0.78, 0.9)) * 1.1 + fl2[..., None] * lin((1.0, 0.5, 0.6))).astype(np.float32)
    bright = np.clip(img[..., :3] - 0.85, 0, None)
    bl = blur(bright, 5 * u * ss / 2) * 0.8 + blur(bright, 16 * u * ss / 2) * 0.9 + blur(bright, 48 * u * ss / 2) * 1.0
    img[..., :3] += bl
    return img


def to_display(cv, lin_img, vign=0.42, seed=1):
    rng = np.random.default_rng(seed)
    wf, hf = cv.wf, cv.hf
    xx, yy = np.meshgrid((np.arange(wf) + 0.5) / wf, (np.arange(hf) + 0.5) / hf)
    rr = np.sqrt(((xx - 0.5) / 0.60) ** 2 + ((yy - 0.55) / 0.55) ** 2)
    v = (1 - vign * smoothstep(0.55, 1.25, rr))[..., None].astype(np.float32)
    lin_small = cv.down(lin_img[..., :3])
    out = tonemap(lin_small * v, white=2.6, contrast=1.08).astype(np.float32)
    return dither(out, rng, 2.0).astype(np.float32)


# =============================================================== car group (display space sprites)
SPR = {}


def spr(name):
    if name not in SPR:
        SPR[name] = load_sprite(name)
    return SPR[name]


META = json.load(open(EXP + 'meta.json'))


def car_group(dst, cx_car, y_top, a, glow=True, scarf=True, pivot=None):
    """car_back top-centre anchored at (cx_car, y_top); `a` = final px per window logical px"""
    s = a / 2.0                                      # sprites are stored at 2 px per logical px

    def at(name):
        m = META[name]
        return cx_car + (m['x'] - 390.0) * a, y_top + (m['y'] - 475.0) * a

    place(dst, spr('car_back'), *at('car_back'), s)
    place(dst, spr('mage'), *at('mage'), s)
    place(dst, spr('sheep'), *at('sheep'), s)
    if scarf:
        sh = spr('scarf')
        fh = sh.shape[0] // 6
        place(dst, sh[:fh], *at('scarf'), s)
    place(dst, spr('hat'), *at('hat'), s)
    place(dst, spr('car_front'), *at('car_front'), s)
    if glow:
        place(dst, spr('tail_glow'), *at('tail_glow'), s, additive=True)
        place(dst, spr('star_glow'), *at('star_glow'), s, additive=True)
    return dst


def palms(dst, spec):
    """spec: list of (name, x, y, scale)   x,y = top-left in final px"""
    for name, x, y, s in spec:
        place(dst, spr(name), x, y, s)
    return dst


# =============================================================== frame
def frame(cv_final, inset=24, radius=46, col1=(1.0, 0.31, 0.63), col2=(0.435, 0.90, 0.94)):
    """returns (rgb additive glow layer, alpha) in display space at final size"""
    ss = 2
    w, h = cv_final.wf, cv_final.hf
    cvs = Cv(w, h, ss)

    def rr(ctx, i, r):
        x0, y0, x1, y1 = i, i, w - i, h - i
        ctx.new_sub_path()
        ctx.arc(x1 - r, y0 + r, r, -math.pi / 2, 0)
        ctx.arc(x1 - r, y1 - r, r, 0, math.pi / 2)
        ctx.arc(x0 + r, y1 - r, r, math.pi / 2, math.pi)
        ctx.arc(x0 + r, y0 + r, r, math.pi, 3 * math.pi / 2)
        ctx.close_path()

    def draw(ctx):
        ctx.set_source_rgba(*col1, 1.0); ctx.set_line_width(3.0); rr(ctx, inset, radius); ctx.stroke()
        ctx.set_source_rgba(*col2, 0.85); ctx.set_line_width(1.4); rr(ctx, inset + 9, radius - 9); ctx.stroke()
    L = cvs.layer(draw)
    return L


def mask_above(cv_final, hz, soft=6):
    yy = (np.arange(cv_final.hf) + 0.5)[:, None]
    return (1 - smoothstep(hz - soft, hz + soft, yy)).astype(np.float32)


def title_layers(cv, spec):
    """spec: list of (text, size, x, baseline, anchor, tube, core, tracking); returns (emissive lin, under) at device size"""
    emi = np.zeros((cv.ph, cv.pw, 3), np.float32)
    und = np.zeros((cv.ph, cv.pw), np.float32)
    for text, size, x, base, anchor, tube, core, tr in spec:
        m = text_mask(cv, text, size, x, base, anchor=anchor, tracking=tr)
        e, u_ = neon(cv, m, tube, core, stroke=size * 0.075)
        emi += e
        und = np.maximum(und, u_)
    return emi, und


def apply_title(D, cv, spec, under_k=0.55, white=2.6):
    emi, und = title_layers(cv, spec)
    e = cv.down(emi)
    u_ = cv.down(und)
    D = D * (1 - u_[..., None] * under_k)
    e = tonemap(e, white=white, contrast=1.08)
    e = np.clip((e - 0.045) / 0.955, 0, 1)
    return screen(D, e)


def sparkles(D, cv, pts, gain=1.0):
    """4-point glints (display space, additive)"""
    L = Cv(cv.wf, cv.hf, 1)
    def draw(ctx):
        for (x, y, r, col) in pts:
            for ang, ln, wd in ((0, 1.0, 0.07), (math.pi / 2, 1.0, 0.07), (math.pi / 4, 0.45, 0.05), (-math.pi / 4, 0.45, 0.05)):
                ctx.save(); ctx.translate(x, y); ctx.rotate(ang)
                g = cairo.LinearGradient(-r * ln, 0, r * ln, 0)
                g.add_color_stop_rgba(0, *col, 0); g.add_color_stop_rgba(0.5, *col, 1); g.add_color_stop_rgba(1, *col, 0)
                ctx.set_source(g)
                ctx.move_to(-r * ln, 0); ctx.line_to(0, -r * wd); ctx.line_to(r * ln, 0); ctx.line_to(0, r * wd); ctx.close_path(); ctx.fill()
                ctx.restore()
            g = cairo.RadialGradient(x, y, 0, x, y, r * 0.35)
            g.add_color_stop_rgba(0, 1, 1, 1, 1); g.add_color_stop_rgba(0.4, *col, 0.5); g.add_color_stop_rgba(1, *col, 0)
            ctx.set_source(g); ctx.arc(x, y, r * 0.35, 0, 6.2832); ctx.fill()
    lay = L.layer(draw)
    return screen(D, np.clip(lay[..., :3] * gain, 0, 1))


def build_square(S=1024, title=True, palms_on=True, car_on=True, frame_on=True):
    cv = Cv(S, S, 2)
    k = S / 1024.0
    hz = 810 * k
    sun_c = (512 * k, 668 * k)
    sun_r = 205 * k
    u = 1.30 * k
    towers = [(205 * k, 54 * k, 232 * k, (1.0, 0.3, 0.65), (0.4, 0.95, 1.0)),
              (800 * k, 58 * k, 246 * k, (0.4, 0.95, 1.0), (1.0, 0.3, 0.65))]
    scene = build_scene(cv, hz, sun_c, sun_r, 512 * k, 760 * k, towers, u)
    D = to_display(cv, scene)
    # sun rays (additive, display space), only above the horizon
    rays = load_sprite('rays')
    R = np.zeros_like(D)
    place(R, rays, sun_c[0] - 520 * k, sun_c[1] - 520 * k, 1040 * k / rays.shape[1], additive=True)
    R *= mask_above(cv, hz)[..., None] * 0.80
    D = screen(D, R)
    if palms_on:
        # big palms at the edges (crowns tucked behind the lettering), small ones beside the car
        a = 1.25 * k / 2
        place(D, spr('palm_ml'), 70 * k, 470 * k, 1.18 * k / 2)
        place(D, spr('palm_mr'), 800 * k, 492 * k, 1.18 * k / 2)
    if car_on:
        car_group(D, 512 * k, 698 * k, 2.05 * k)
    if palms_on:
        place(D, spr('palm_l_trunk'), -4 * k, 150 * k, 1.28 * k / 2)
        place(D, spr('palm_l_crown'), -10 * k, 0 * k, 1.28 * k / 2)
        place(D, spr('palm_r_trunk'), 1024 * k - 78 * 1.28 * k + 4 * k, 150 * k, 1.28 * k / 2)
        place(D, spr('palm_r_crown'), 1024 * k - 236.5 * 1.28 * k + 10 * k, 0 * k, 1.28 * k / 2)
    if title:
        spec = [('Addon Suite', 196 * k, 512 * k, 248 * k, 'ms', PINK, PINK_CORE, 0),
                ('3000', 318 * k, 512 * k, 486 * k, 'ms', CYAN, CYAN_CORE, 0)]
        D = apply_title(D, cv, spec)
        D = sparkles(D, cv, [(906 * k, 128 * k, 40 * k, (1.0, 0.6, 0.85)), (262 * k, 342 * k, 30 * k, (0.6, 0.95, 1.0)), (820 * k, 322 * k, 46 * k, (0.7, 1.0, 1.0))])
    return cv, D, dict(hz=hz, sun_c=sun_c, sun_r=sun_r, u=u, k=k)


def tagline_layers(cv, text, size, x, baseline, tracking, color=(0.80, 0.92, 1.0), glow=(0.35, 0.80, 1.0), font=None, glow_gain=1.0):
    font = font or TAGLINE_FONT
    m = text_mask(cv, text, size, x, baseline, font=font, anchor='ms', tracking=tracking)
    ss = cv.ss
    g = blur(m[..., None] * lin(glow), size * 0.18 * ss) * 1.4 * glow_gain + blur(m[..., None] * lin(glow), size * 0.7 * ss) * 0.7 * glow_gain
    core = cv2.GaussianBlur(m, (0, 0), 0.35 * ss)[..., None] * lin(color) * 1.6
    und = np.clip(cv2.GaussianBlur(cv2.dilate(m, np.ones((3, 3), np.uint8)), (0, 0), size * 0.25 * ss) * 1.2, 0, 1)
    return (core + g).astype(np.float32), und.astype(np.float32)


def apply_layers(D, cv, emi, und, under_k=0.6, white=2.6):
    e = cv.down(emi)
    u_ = cv.down(und)
    D = D * (1 - u_[..., None] * under_k)
    e = tonemap(e, white=white, contrast=1.08)
    e = np.clip((e - 0.045) / 0.955, 0, 1)
    return screen(D, e)


def build_banner(W=1280, H=400, tag=True):
    cv = Cv(W, H, 2)
    k = W / 1280.0
    hz = 334 * k
    sun_c = (640 * k, 282 * k)
    sun_r = 94 * k
    u = 0.74 * k
    towers = [(168 * k, 40 * k, 168 * k, (1.0, 0.3, 0.65), (0.4, 0.95, 1.0)),
              (1074 * k, 44 * k, 178 * k, (0.4, 0.95, 1.0), (1.0, 0.3, 0.65))]
    scene = build_scene(cv, hz, sun_c, sun_r, 640 * k, 980 * k, towers, u, star_n=520, gap=(60, 260))
    D = to_display(cv, scene, vign=0.34)
    rays = load_sprite('rays')
    R = np.zeros_like(D)
    place(R, rays, sun_c[0] - 330 * k, sun_c[1] - 330 * k, 660 * k / rays.shape[1], additive=True)
    R *= mask_above(cv, hz)[..., None] * 0.80
    D = screen(D, R)
    # mid palms
    place(D, spr('palm_ml'), 258 * k, 222 * k, 0.60 * k / 2)
    place(D, spr('palm_mr'), 912 * k, 232 * k, 0.60 * k / 2)
    car_group(D, 640 * k, 254 * k, 1.12 * k)
    a = 0.72 * k / 2
    place(D, spr('palm_l_trunk'), -2 * k, 82 * k, a)
    place(D, spr('palm_l_crown'), -6 * k, 0 * k, a)
    place(D, spr('palm_r_trunk'), W - 78 * 0.72 * k + 2 * k, 82 * k, a)
    place(D, spr('palm_r_crown'), W - 236.5 * 0.72 * k + 6 * k, 0 * k, a)
    # title: one line, like the window header
    F = 120 * k
    f = ImageFont.truetype(FONT, int(round(F * cv.ss)))
    w1 = f.getlength('Addon Suite ') / cv.ss
    w2 = f.getlength('3000') / cv.ss
    x0 = W / 2 - (w1 + w2) / 2
    base = 118 * k
    emi = np.zeros((cv.ph, cv.pw, 3), np.float32)
    und = np.zeros((cv.ph, cv.pw), np.float32)
    for text, x, tube, core in (('Addon Suite', x0, PINK, PINK_CORE), ('3000', x0 + w1, CYAN, CYAN_CORE)):
        m = text_mask(cv, text, F, x, base, anchor='ls')
        e, u_ = neon(cv, m, tube, core, stroke=F * 0.075)
        emi += e; und = np.maximum(und, u_)
    D = apply_layers(D, cv, emi, und, under_k=0.55)
    if tag:
        e2, u2 = tagline_layers(cv, 'MAGE TOOLS  \u00b7  DUNGEON UPGRADES  \u00b7  FOR WORLD OF WARCRAFT', 16.5 * k, W / 2, 163 * k, 4.4 * k)
        D = apply_layers(D, cv, e2, u2, under_k=0.32)
    D = sparkles(D, cv, [(x0 + w1 + w2 + 6 * k, 52 * k, 22 * k, (0.7, 1.0, 1.0)), (x0 - 4 * k, 96 * k, 16 * k, (1.0, 0.6, 0.85))])
    return cv, D


def export_all(outdir):
    if not os.path.exists(FONT):
        sys.exit('missing %s - download Yellowtail.ttf (Google Fonts) into art/fonts/' % FONT)
    if not TAGLINE_FONT:
        sys.exit('no sans-serif font found for the banner tagline - put Inter-SemiBold.otf into art/fonts/')
    os.makedirs(outdir, exist_ok=True)
    cvs_, D, P = build_square()
    big = (np.clip(D, 0, 1) * 255 + .5).astype(np.uint8)
    cv2.imwrite(os.path.join(outdir, 'logo-1024.png'), big[..., ::-1])
    for n in (512, 400, 256, 128):
        sm = cv2.resize(big, (n, n), interpolation=cv2.INTER_AREA)
        cv2.imwrite(os.path.join(outdir, 'logo-%d.png' % n), sm[..., ::-1])
    cvb, B = build_banner()
    bb = (np.clip(B, 0, 1) * 255 + .5).astype(np.uint8)
    cv2.imwrite(os.path.join(outdir, 'readme-banner.png'), bb[..., ::-1])
    sm = cv2.resize(bb, (840, 263), interpolation=cv2.INTER_AREA)
    cv2.imwrite(os.path.join(outdir, 'readme-banner-840.png'), sm[..., ::-1])
    for f in sorted(os.listdir(outdir)):
        print(f, os.path.getsize(os.path.join(outdir, f)) // 1024, 'KB')


if __name__ == '__main__':
    export_all(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'assets'))
