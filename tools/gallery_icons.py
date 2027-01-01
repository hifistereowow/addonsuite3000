"""Icons for the gallery pictures.

The widget simulation has no game art: every icon is a beige stand-in.  The gallery pictures draw the game's own icons instead, from a folder of
64 px PNG files (fetch_game_icons.py fills it; the icons are files of the game and not part of this project).  An icon that is not in the folder,
or every icon when the folder is missing, is one of the painted stand-ins of this file (original drawings in the neon style of the suite).
`texture_for(path_or_id)` gives the picture for an icon name or number the addons ask for; `patch(sim)` makes a simulation use them.

    python tools/gallery_icons.py [output.png]       a sheet of every painted stand-in (default /tmp/gallery_icons.png)
    WOW_ICONS=<folder>                               the icon folder (default /home/claude/work/icons)
    GALLERY_PAINTED_ICONS=1                          draw the painted stand-ins only
"""
import math, re, sys, os, zlib
import numpy as np
import cv2
import cairocffi as cairo

S = 256                                   # drawing size; the textures are 128 px


def rgb(c, k=1.0, a=1.0):
    return (min(1, c[0] * k), min(1, c[1] * k), min(1, c[2] * k), a)


def lighten(c, t):
    return (c[0] + (1 - c[0]) * t, c[1] + (1 - c[1]) * t, c[2] + (1 - c[2]) * t)


def darken(c, t):
    return (c[0] * (1 - t), c[1] * (1 - t), c[2] * (1 - t))


def rrect(ctx, x, y, w, h, r):
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def poly(ctx, pts):
    ctx.move_to(*pts[0])
    for p in pts[1:]:
        ctx.line_to(*p)
    ctx.close_path()


def vgrad(y0, y1, top, bot):
    g = cairo.LinearGradient(0, y0, 0, y1)
    g.add_color_stop_rgba(0, *rgb(top))
    g.add_color_stop_rgba(1, *rgb(bot))
    return g


def fill_grad(ctx, y0, y1, top, bot, stroke=None, lw=5):
    ctx.set_source(vgrad(y0, y1, top, bot))
    if stroke:
        ctx.fill_preserve()
        ctx.set_source_rgba(*rgb(stroke)); ctx.set_line_width(lw); ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.stroke()
    else:
        ctx.fill()


def shine(ctx, pts, a=0.35):
    ctx.set_source_rgba(1, 1, 1, a)
    poly(ctx, pts)
    ctx.fill()


# ------------------------------------------------------------------------------------------------ glyphs (drawn in a 256 x 256 box)
def g_gem(ctx, c):
    out = darken(c, 0.55)
    crown = [(66, 100), (98, 58), (158, 58), (190, 100)]
    pav = [(66, 100), (190, 100), (128, 200)]
    poly(ctx, pav); fill_grad(ctx, 100, 200, c, darken(c, 0.35), out)
    poly(ctx, crown); fill_grad(ctx, 58, 100, lighten(c, 0.55), lighten(c, 0.1), out)
    ctx.set_source_rgba(1, 1, 1, 0.45); ctx.set_line_width(3)
    for a, b in (((98, 58), (112, 100)), ((158, 58), (144, 100)), ((112, 100), (128, 200)), ((144, 100), (128, 200)), ((128, 58), (112, 100)), ((128, 58), (144, 100))):
        ctx.move_to(*a); ctx.line_to(*b); ctx.stroke()
    shine(ctx, [(104, 66), (124, 66), (112, 96), (88, 96)], 0.45)


def g_scroll(ctx, c):
    out = darken(c, 0.6)
    rrect(ctx, 78, 62, 100, 130, 8); fill_grad(ctx, 62, 192, lighten(c, 0.35), c, out)
    for y in (96, 116, 136):
        ctx.set_source_rgba(*rgb(darken(c, 0.55), 1, 0.7)); ctx.set_line_width(5)
        ctx.move_to(94, y); ctx.line_to(162, y); ctx.stroke()
    for y in (52, 178):
        rrect(ctx, 62, y, 132, 26, 13); fill_grad(ctx, y, y + 26, lighten(c, 0.2), darken(c, 0.3), out, 4)
    ctx.arc(128, 168, 15, 0, 2 * math.pi); fill_grad(ctx, 153, 183, (0.95, 0.35, 0.4), (0.62, 0.1, 0.2), (0.35, 0.04, 0.1), 3)


def g_drop(ctx, c):
    out = darken(c, 0.5)
    ctx.move_to(128, 44)
    ctx.curve_to(150, 84, 192, 118, 192, 150)
    ctx.curve_to(192, 186, 164, 208, 128, 208)
    ctx.curve_to(92, 208, 64, 186, 64, 150)
    ctx.curve_to(64, 118, 106, 84, 128, 44)
    ctx.close_path(); fill_grad(ctx, 44, 208, lighten(c, 0.5), darken(c, 0.15), out)
    shine(ctx, [(92, 128), (104, 112), (108, 150), (100, 176), (88, 160)], 0.5)


def g_muffin(ctx, c):
    out = darken(c, 0.6)
    ctx.move_to(70, 124); ctx.curve_to(60, 70, 112, 48, 128, 48); ctx.curve_to(144, 48, 196, 70, 186, 124); ctx.close_path()
    fill_grad(ctx, 48, 124, lighten(c, 0.3), darken(c, 0.1), out)
    poly(ctx, [(74, 124), (182, 124), (166, 200), (90, 200)]); fill_grad(ctx, 124, 200, (0.95, 0.9, 0.8), (0.75, 0.62, 0.5), (0.4, 0.28, 0.2), 4)
    ctx.set_source_rgba(0.4, 0.28, 0.2, 0.55); ctx.set_line_width(4)
    for x0, x1 in ((100, 108), (128, 128), (156, 148)):
        ctx.move_to(x0, 126); ctx.line_to(x1, 198); ctx.stroke()
    ctx.set_source_rgba(1, 1, 1, 0.5); ctx.arc(106, 80, 8, 0, 6.3); ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.5); ctx.arc(146, 74, 5, 0, 6.3); ctx.fill()


def g_wand(ctx, c):
    ctx.save(); ctx.translate(128, 140); ctx.rotate(-math.pi / 4)
    rrect(ctx, -9, -78, 18, 150, 8); fill_grad(ctx, -78, 72, (0.55, 0.38, 0.8), (0.25, 0.14, 0.45), (0.1, 0.04, 0.2), 4)
    ctx.set_source_rgba(1, 0.85, 0.4, 1); ctx.rectangle(-11, -20, 22, 8); ctx.fill(); ctx.rectangle(-11, 26, 22, 8); ctx.fill()
    ctx.restore()
    g = cairo.RadialGradient(170, 82, 4, 170, 82, 54)
    g.add_color_stop_rgba(0, *rgb(c, 1, 0.9)); g.add_color_stop_rgba(1, *rgb(c, 1, 0))
    ctx.set_source(g); ctx.arc(170, 82, 54, 0, 6.3); ctx.fill()
    pts = []
    for i in range(10):
        r = 36 if i % 2 == 0 else 15
        a = -math.pi / 2 + i * math.pi / 5
        pts.append((170 + r * math.cos(a), 82 + r * math.sin(a)))
    poly(ctx, pts); fill_grad(ctx, 46, 118, (1, 1, 0.9), c, darken(c, 0.5), 4)


def g_book(ctx, c):
    out = darken(c, 0.65)
    rrect(ctx, 72, 52, 112, 152, 10); fill_grad(ctx, 52, 204, lighten(c, 0.15), darken(c, 0.35), out)
    rrect(ctx, 72, 52, 22, 152, 8); fill_grad(ctx, 52, 204, darken(c, 0.15), darken(c, 0.55), out, 4)
    ctx.set_source_rgba(1, 0.86, 0.45, 1); ctx.set_line_width(5)
    rrect(ctx, 106, 70, 66, 116, 4); ctx.stroke()
    pts = [(139, 104), (156, 128), (139, 152), (122, 128)]
    poly(ctx, pts); ctx.fill()
    shine(ctx, [(98, 56), (112, 56), (100, 200), (96, 200)], 0.18)


def g_spyglass(ctx, c):
    ctx.save(); ctx.translate(128, 128); ctx.rotate(-math.pi / 4)
    segs = [(-104, 46, 28), (-62, 50, 38), (-16, 54, 48), (34, 58, 60)]          # (x, length, thickness): small end first
    for x0, ln, h in segs:
        rrect(ctx, x0, -h / 2, ln, h, 5)
        fill_grad(ctx, -h / 2, h / 2, (0.97, 0.8, 0.45), (0.5, 0.3, 0.1), (0.2, 0.1, 0.03), 4)
        ctx.set_source_rgba(1, 1, 1, 0.35); ctx.rectangle(x0 + 3, -h / 2 + 5, ln - 6, 4); ctx.fill()
    ctx.set_source_rgba(0.35, 0.2, 0.06, 1)
    for x0, ln, h in segs[1:]:
        ctx.rectangle(x0 - 3, -h / 2 - 2, 7, h + 4); ctx.fill()
    g = cairo.RadialGradient(104, -2, 2, 104, 0, 28)
    g.add_color_stop_rgba(0, 1, 1, 1, 1); g.add_color_stop_rgba(0.5, 0.5, 0.92, 1, 1); g.add_color_stop_rgba(1, 0.12, 0.3, 0.7, 1)
    ctx.set_source(g); ctx.arc(94, 0, 26, 0, 6.3); ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.85); ctx.arc(86, -9, 6, 0, 6.3); ctx.fill()
    ctx.restore()


def g_dust(ctx, c):
    out = darken(c, 0.6)
    ctx.move_to(100, 74); ctx.curve_to(60, 120, 56, 196, 128, 204); ctx.curve_to(200, 196, 196, 120, 156, 74); ctx.close_path()
    fill_grad(ctx, 74, 204, lighten(c, 0.2), darken(c, 0.25), out)
    rrect(ctx, 100, 56, 56, 26, 8); fill_grad(ctx, 56, 82, lighten(c, 0.1), darken(c, 0.3), out, 4)
    ctx.set_source_rgba(1, 0.85, 0.4, 1); ctx.rectangle(98, 78, 60, 8); ctx.fill()
    for (x, y, r, a) in ((110, 138, 6, 0.95), (140, 160, 5, 0.9), (128, 120, 4, 0.9)):
        pts = []
        for i in range(8):
            rr = r * 2.2 if i % 2 == 0 else r * 0.6
            ang = i * math.pi / 4
            pts.append((x + rr * math.cos(ang), y + rr * math.sin(ang)))
        ctx.set_source_rgba(1, 1, 1, a); poly(ctx, pts); ctx.fill()


def g_gear(ctx, c):
    out = darken(c, 0.6)
    n = 8
    pts = []
    for i in range(n * 4):
        a = i * 2 * math.pi / (n * 4)
        r = 84 if (i % 4) in (0, 1) else 62
        pts.append((128 + r * math.cos(a), 128 + r * math.sin(a)))
    poly(ctx, pts); fill_grad(ctx, 44, 212, lighten(c, 0.35), darken(c, 0.2), out)
    ctx.set_source_rgba(0.06, 0.03, 0.14, 1); ctx.arc(128, 128, 28, 0, 6.3); ctx.fill()
    ctx.set_source_rgba(*rgb(lighten(c, 0.5))); ctx.set_line_width(5); ctx.arc(128, 128, 28, 0, 6.3); ctx.stroke()
    shine(ctx, [(92, 70), (128, 56), (112, 84)], 0.35)


def g_eye(ctx, c):
    out = darken(c, 0.6)
    ctx.move_to(40, 128); ctx.curve_to(80, 68, 176, 68, 216, 128); ctx.curve_to(176, 188, 80, 188, 40, 128); ctx.close_path()
    fill_grad(ctx, 68, 188, (0.96, 0.96, 1), lighten(c, 0.5), out, 6)
    g = cairo.RadialGradient(128, 128, 4, 128, 128, 40)
    g.add_color_stop_rgba(0, 1, 1, 1, 1); g.add_color_stop_rgba(0.3, *rgb(lighten(c, 0.3))); g.add_color_stop_rgba(1, *rgb(darken(c, 0.35)))
    ctx.set_source(g); ctx.arc(128, 128, 40, 0, 6.3); ctx.fill()
    ctx.set_source_rgba(0.05, 0.02, 0.12, 1); ctx.arc(128, 128, 15, 0, 6.3); ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.85); ctx.arc(116, 114, 7, 0, 6.3); ctx.fill()


def g_portal(ctx, c):
    for i, (rx, ry, a) in enumerate(((78, 100, 0.95), (62, 82, 0.9), (46, 64, 0.85), (30, 46, 0.8), (16, 28, 0.9))):
        col = lighten(c, 0.15 * i) if i < 4 else (1, 1, 1)
        ctx.save(); ctx.translate(128, 128); ctx.scale(rx, ry)
        ctx.arc(0, 0, 1, 0, 6.3); ctx.restore()
        ctx.set_source_rgba(*rgb(col, 1, a)); ctx.fill_preserve() if False else ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.7); ctx.set_line_width(4)
    ctx.save(); ctx.translate(128, 128); ctx.scale(78, 100); ctx.set_line_width(4 / 90); ctx.arc(0, 0, 1, 0, 6.3); ctx.restore(); ctx.stroke()
    ctx.set_source_rgba(0.04, 0.02, 0.12, 0.6)
    for rx, ry in ((62, 82), (30, 46)):
        ctx.save(); ctx.translate(128, 128); ctx.scale(rx, ry); ctx.set_line_width(7 / 90); ctx.arc(0, 0, 1, 0.4, 5.2); ctx.restore(); ctx.stroke()


def g_sheep(ctx, c):
    ctx.set_source_rgba(0.1, 0.06, 0.18, 1)
    for x in (88, 112, 144, 168):
        rrect(ctx, x - 6, 168, 12, 40, 5); ctx.fill()
    for (x, y, r) in ((88, 124, 34), (128, 108, 40), (168, 124, 34), (104, 150, 34), (152, 150, 34), (128, 140, 40), (68, 140, 24)):
        ctx.arc(x, y, r, 0, 6.3)
        fill_grad(ctx, y - r, y + r, (1, 1, 1), (0.85, 0.82, 0.95), None)
    ctx.set_source_rgba(0.1, 0.06, 0.18, 1)
    ctx.save(); ctx.translate(196, 138); ctx.rotate(0.2); ctx.scale(24, 32); ctx.arc(0, 0, 1, 0, 6.3); ctx.restore(); ctx.fill()
    ctx.set_source_rgba(1, 0.4, 0.8, 1); ctx.arc(192, 130, 5, 0, 6.3); ctx.fill()
    ctx.set_source_rgba(0.1, 0.06, 0.18, 1)
    ctx.save(); ctx.translate(184, 112); ctx.rotate(-0.5); ctx.scale(10, 20); ctx.arc(0, 0, 1, 0, 6.3); ctx.restore(); ctx.fill()


def g_swirl(ctx, c):
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for w, col, a in ((26, darken(c, 0.5), 0.55), (14, c, 1.0), (5, lighten(c, 0.7), 1.0)):
        ctx.set_source_rgba(*rgb(col, 1, a)); ctx.set_line_width(w)
        pts = []
        for i in range(0, 60):
            t = i / 59.0
            ang = t * 4.6 * math.pi
            r = 12 + t * 76
            pts.append((128 + r * math.cos(ang), 132 + r * math.sin(ang)))
        ctx.move_to(*pts[0])
        for p in pts[1:]:
            ctx.line_to(*p)
        ctx.stroke()
    g = cairo.RadialGradient(128, 132, 2, 128, 132, 26)
    g.add_color_stop_rgba(0, 1, 1, 1, 1); g.add_color_stop_rgba(1, *rgb(c, 1, 0))
    ctx.set_source(g); ctx.arc(128, 132, 26, 0, 6.3); ctx.fill()


def g_stone(ctx, c):
    out = darken(c, 0.6)
    pts = [(128, 44), (186, 76), (196, 140), (160, 202), (96, 202), (60, 140), (70, 76)]
    poly(ctx, pts); fill_grad(ctx, 44, 202, lighten(c, 0.4), darken(c, 0.25), out)
    ctx.set_source_rgba(1, 1, 1, 0.4); ctx.set_line_width(3)
    for a, b in (((128, 44), (128, 118)), ((70, 76), (128, 118)), ((186, 76), (128, 118)), ((60, 140), (128, 118)), ((196, 140), (128, 118)), ((96, 202), (128, 118)), ((160, 202), (128, 118))):
        ctx.move_to(*a); ctx.line_to(*b); ctx.stroke()
    shine(ctx, [(128, 44), (70, 76), (128, 118)], 0.28)


def g_seal(ctx, c):
    out = darken(c, 0.55)
    for i in range(12):
        a = i * math.pi / 6
        ctx.save(); ctx.translate(128, 128); ctx.rotate(a)
        poly(ctx, [(-9, -64), (9, -64), (0, -104)]); ctx.set_source_rgba(*rgb(lighten(c, 0.3))); ctx.fill()
        ctx.restore()
    ctx.arc(128, 128, 62, 0, 6.3); fill_grad(ctx, 66, 190, lighten(c, 0.5), darken(c, 0.15), out)
    ctx.set_source_rgba(*rgb(darken(c, 0.5), 1, 0.95)); ctx.set_line_width(5); ctx.arc(128, 128, 48, 0, 6.3); ctx.stroke()
    ctx.set_source_rgba(*rgb(darken(c, 0.4), 1, 0.5)); ctx.arc(128, 128, 30, 0, 6.3); ctx.fill()       # a plain boss (the seconds are drawn over the middle of the icon)


def g_shield(ctx, c):
    out = darken(c, 0.6)
    ctx.move_to(66, 60); ctx.line_to(190, 60); ctx.curve_to(190, 130, 176, 172, 128, 206); ctx.curve_to(80, 172, 66, 130, 66, 60); ctx.close_path()
    fill_grad(ctx, 60, 206, lighten(c, 0.45), darken(c, 0.2), out, 6)
    ctx.set_source_rgba(1, 1, 1, 0.9)
    ctx.rectangle(120, 82, 16, 88); ctx.fill(); ctx.rectangle(96, 104, 64, 16); ctx.fill()
    shine(ctx, [(72, 66), (108, 66), (80, 130)], 0.25)


def g_hammer(ctx, c):
    ctx.save(); ctx.translate(128, 128); ctx.rotate(math.pi / 4)
    rrect(ctx, -9, -30, 18, 118, 6); fill_grad(ctx, -30, 88, (0.7, 0.5, 0.28), (0.4, 0.26, 0.12), (0.18, 0.1, 0.04), 4)
    rrect(ctx, -52, -74, 104, 52, 10); fill_grad(ctx, -74, -22, lighten(c, 0.5), darken(c, 0.25), darken(c, 0.6), 5)
    ctx.set_source_rgba(1, 1, 1, 0.5); ctx.rectangle(-44, -68, 88, 8); ctx.fill()
    ctx.restore()


def g_crown(ctx, c):
    out = darken(c, 0.6)
    pts = [(58, 186), (58, 90), (96, 128), (128, 66), (160, 128), (198, 90), (198, 186)]
    poly(ctx, pts); fill_grad(ctx, 66, 186, lighten(c, 0.5), darken(c, 0.15), out, 5)
    ctx.set_source_rgba(*rgb(darken(c, 0.4))); ctx.rectangle(58, 166, 140, 20); ctx.fill()
    for x, col in ((96, (0.95, 0.3, 0.4)), (128, (0.3, 0.8, 1)), (160, (0.95, 0.3, 0.4))):
        ctx.set_source_rgba(*rgb(col)); ctx.arc(x, 176, 7, 0, 6.3); ctx.fill()
    for x, y in ((58, 90), (128, 66), (198, 90)):
        ctx.set_source_rgba(1, 1, 1, 0.9); ctx.arc(x, y, 8, 0, 6.3); ctx.fill()


def g_flame(ctx, c):
    out = darken(c, 0.55)
    ctx.move_to(128, 40); ctx.curve_to(150, 84, 202, 108, 196, 156); ctx.curve_to(192, 196, 160, 214, 128, 214)
    ctx.curve_to(94, 214, 60, 194, 62, 152); ctx.curve_to(64, 124, 82, 112, 94, 92); ctx.curve_to(100, 112, 108, 116, 112, 112)
    ctx.curve_to(108, 84, 116, 62, 128, 40); ctx.close_path()
    fill_grad(ctx, 40, 214, lighten(c, 0.55), darken(c, 0.15), out, 5)
    ctx.move_to(128, 112); ctx.curve_to(142, 138, 168, 148, 162, 176); ctx.curve_to(158, 198, 98, 198, 96, 170); ctx.curve_to(96, 150, 118, 140, 128, 112)
    ctx.close_path(); ctx.set_source_rgba(1, 0.95, 0.6, 0.95); ctx.fill()


def g_sword(ctx, c):
    out = darken(c, 0.55)
    poly(ctx, [(128, 38), (146, 62), (146, 148), (110, 148), (110, 62)]); fill_grad(ctx, 38, 148, (0.97, 0.97, 1), lighten(c, 0.3), out, 5)
    ctx.set_source_rgba(1, 1, 1, 0.6); ctx.rectangle(124, 56, 8, 88); ctx.fill()
    rrect(ctx, 86, 148, 84, 16, 7); fill_grad(ctx, 148, 164, (1, 0.85, 0.4), (0.7, 0.45, 0.12), (0.3, 0.16, 0.04), 4)
    rrect(ctx, 119, 164, 18, 40, 6); fill_grad(ctx, 164, 204, c, darken(c, 0.4), out, 4)
    ctx.arc(128, 214, 11, 0, 6.3); fill_grad(ctx, 203, 225, (1, 0.85, 0.4), (0.7, 0.45, 0.12), (0.3, 0.16, 0.04), 4)


def g_bolt(ctx, c):
    out = darken(c, 0.6)
    pts = [(150, 36), (84, 134), (122, 134), (100, 220), (176, 112), (136, 112), (160, 36)]
    poly(ctx, pts); fill_grad(ctx, 36, 220, (1, 1, 0.85), c, out, 5)


def g_orb(ctx, c):
    out = darken(c, 0.6)
    g = cairo.RadialGradient(104, 100, 8, 128, 128, 84)
    g.add_color_stop_rgba(0, 1, 1, 1, 1); g.add_color_stop_rgba(0.35, *rgb(lighten(c, 0.3))); g.add_color_stop_rgba(1, *rgb(darken(c, 0.5)))
    ctx.set_source(g); ctx.arc(128, 124, 74, 0, 6.3); ctx.fill_preserve(); ctx.set_source_rgba(*rgb(out)); ctx.set_line_width(5); ctx.stroke()
    rrect(ctx, 80, 188, 96, 24, 8); fill_grad(ctx, 188, 212, (0.7, 0.5, 0.28), (0.4, 0.26, 0.12), (0.18, 0.1, 0.04), 4)


def g_coin(ctx, c):
    ctx.arc(128, 128, 76, 0, 6.3); fill_grad(ctx, 52, 204, (1, 0.93, 0.5), (0.85, 0.55, 0.1), (0.4, 0.22, 0.02), 6)
    ctx.set_source_rgba(0.55, 0.32, 0.04, 0.9); ctx.set_line_width(6); ctx.arc(128, 128, 56, 0, 6.3); ctx.stroke()
    ctx.set_source_rgba(0.55, 0.32, 0.04, 0.95)
    ctx.rectangle(121, 96, 14, 64); ctx.fill()


def g_question(ctx, c):
    ctx.set_source_rgba(1, 1, 1, 0.9)
    ctx.set_line_width(22); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.arc(128, 100, 34, math.pi, 2.3 * math.pi); ctx.curve_to(168, 140, 128, 140, 128, 164); ctx.stroke()
    ctx.arc(128, 202, 12, 0, 6.3); ctx.fill()


def g_helm(ctx, c):
    out = darken(c, 0.6)
    ctx.move_to(62, 182); ctx.curve_to(52, 90, 100, 52, 128, 52); ctx.curve_to(156, 52, 204, 90, 194, 182); ctx.line_to(170, 182); ctx.line_to(170, 140); ctx.line_to(86, 140); ctx.line_to(86, 182); ctx.close_path()
    fill_grad(ctx, 52, 182, lighten(c, 0.4), darken(c, 0.2), out, 6)
    ctx.set_source_rgba(0.05, 0.02, 0.12, 1); ctx.rectangle(92, 112, 72, 16); ctx.fill()
    shine(ctx, [(78, 100), (100, 66), (112, 66), (92, 108)], 0.3)


def g_shoulder(ctx, c):
    out = darken(c, 0.6)
    ctx.move_to(50, 176); ctx.curve_to(40, 100, 90, 64, 128, 64); ctx.curve_to(166, 64, 216, 100, 206, 176); ctx.close_path()
    fill_grad(ctx, 64, 176, lighten(c, 0.4), darken(c, 0.2), out, 6)
    ctx.set_source_rgba(*rgb(darken(c, 0.35))); ctx.rectangle(56, 160, 144, 24); ctx.fill()
    for x in (92, 128, 164):
        ctx.set_source_rgba(1, 0.85, 0.4, 1); ctx.arc(x, 172, 6, 0, 6.3); ctx.fill()


def g_bracer(ctx, c):
    out = darken(c, 0.6)
    rrect(ctx, 68, 76, 120, 104, 16); fill_grad(ctx, 76, 180, lighten(c, 0.35), darken(c, 0.25), out, 6)
    for y in (104, 128, 152):
        ctx.set_source_rgba(*rgb(darken(c, 0.5), 1, 0.8)); ctx.set_line_width(7); ctx.move_to(76, y); ctx.line_to(180, y); ctx.stroke()
    ctx.set_source_rgba(1, 0.85, 0.4, 1); ctx.arc(128, 128, 9, 0, 6.3); ctx.fill()


def g_belt(ctx, c):
    out = darken(c, 0.6)
    rrect(ctx, 36, 102, 184, 52, 12); fill_grad(ctx, 102, 154, lighten(c, 0.2), darken(c, 0.35), out, 5)
    rrect(ctx, 96, 92, 64, 72, 10); fill_grad(ctx, 92, 164, (1, 0.9, 0.5), (0.8, 0.5, 0.1), (0.35, 0.18, 0.02), 5)
    ctx.set_source_rgba(0.35, 0.18, 0.02, 1); rrect(ctx, 114, 112, 28, 32, 4); ctx.fill()


def g_ring(ctx, c):
    ctx.set_source_rgba(0.35, 0.18, 0.02, 1); ctx.set_line_width(34); ctx.arc(128, 150, 54, 0, 6.3); ctx.stroke()
    ctx.set_source_rgba(1, 0.86, 0.4, 1); ctx.set_line_width(24); ctx.arc(128, 150, 54, 0, 6.3); ctx.stroke()
    poly(ctx, [(128, 56), (156, 82), (128, 108), (100, 82)]); fill_grad(ctx, 56, 108, lighten(c, 0.5), darken(c, 0.2), darken(c, 0.6), 4)


def g_staff(ctx, c):
    ctx.save(); ctx.translate(128, 128); ctx.rotate(math.pi / 5)
    rrect(ctx, -8, -80, 16, 176, 7); fill_grad(ctx, -80, 96, (0.62, 0.42, 0.22), (0.32, 0.2, 0.08), (0.14, 0.07, 0.02), 4)
    ctx.restore()
    g = cairo.RadialGradient(76, 66, 4, 76, 66, 52)
    g.add_color_stop_rgba(0, *rgb(c, 1, 0.95)); g.add_color_stop_rgba(1, *rgb(c, 1, 0))
    ctx.set_source(g); ctx.arc(76, 66, 52, 0, 6.3); ctx.fill()
    ctx.arc(76, 66, 22, 0, 6.3); fill_grad(ctx, 44, 88, (1, 1, 1), c, darken(c, 0.5), 5)


def g_neck(ctx, c):
    ctx.set_source_rgba(1, 0.86, 0.4, 1); ctx.set_line_width(9)
    ctx.move_to(70, 56); ctx.curve_to(76, 140, 108, 150, 128, 150); ctx.curve_to(148, 150, 180, 140, 186, 56); ctx.stroke()
    poly(ctx, [(128, 150), (156, 180), (128, 214), (100, 180)]); fill_grad(ctx, 150, 214, lighten(c, 0.5), darken(c, 0.2), darken(c, 0.6), 5)


def g_cloak(ctx, c):
    out = darken(c, 0.6)
    ctx.move_to(84, 52); ctx.line_to(172, 52); ctx.curve_to(206, 120, 214, 170, 222, 208); ctx.curve_to(180, 190, 76, 190, 34, 208); ctx.curve_to(42, 170, 50, 120, 84, 52); ctx.close_path()
    fill_grad(ctx, 52, 208, lighten(c, 0.3), darken(c, 0.3), out, 6)
    ctx.set_source_rgba(1, 0.86, 0.4, 1); ctx.arc(128, 62, 10, 0, 6.3); ctx.fill()


def g_glove(ctx, c):
    out = darken(c, 0.6)
    rrect(ctx, 82, 126, 98, 78, 14); fill_grad(ctx, 126, 204, lighten(c, 0.3), darken(c, 0.25), out, 5)
    for i, x in enumerate((84, 110, 136, 160)):
        h = (74, 88, 80, 62)[i]
        rrect(ctx, x, 128 - h, 24, h + 6, 11); fill_grad(ctx, 128 - h, 134, lighten(c, 0.35), darken(c, 0.15), out, 4)
    rrect(ctx, 60, 126, 34, 22, 9); fill_grad(ctx, 126, 148, lighten(c, 0.35), darken(c, 0.15), out, 4)


def g_legs(ctx, c):
    out = darken(c, 0.6)
    poly(ctx, [(76, 56), (180, 56), (186, 120), (170, 206), (136, 206), (128, 120), (120, 206), (86, 206), (70, 120)])
    fill_grad(ctx, 56, 206, lighten(c, 0.3), darken(c, 0.3), out, 6)
    ctx.set_source_rgba(1, 0.86, 0.4, 1); ctx.rectangle(74, 56, 108, 16); ctx.fill()


def g_boot(ctx, c):
    out = darken(c, 0.6)
    ctx.move_to(92, 52); ctx.line_to(150, 52); ctx.line_to(150, 138); ctx.curve_to(190, 148, 214, 166, 214, 196); ctx.line_to(80, 196); ctx.line_to(86, 140); ctx.close_path()
    fill_grad(ctx, 52, 196, lighten(c, 0.3), darken(c, 0.3), out, 6)
    ctx.set_source_rgba(1, 0.86, 0.4, 1); ctx.rectangle(92, 52, 58, 14); ctx.fill()


def g_chest(ctx, c):
    out = darken(c, 0.6)
    poly(ctx, [(88, 52), (112, 70), (144, 70), (168, 52), (214, 84), (196, 118), (176, 108), (176, 206), (80, 206), (80, 108), (60, 118), (42, 84)])
    fill_grad(ctx, 52, 206, lighten(c, 0.35), darken(c, 0.3), out, 6)
    ctx.set_source_rgba(1, 0.86, 0.4, 1); ctx.set_line_width(7); ctx.move_to(128, 72); ctx.line_to(128, 204); ctx.stroke()


def g_dagger(ctx, c):
    ctx.save(); ctx.translate(128, 128); ctx.rotate(math.pi / 4)
    poly(ctx, [(0, -92), (16, -60), (16, 20), (-16, 20), (-16, -60)]); fill_grad(ctx, -92, 20, (1, 1, 1), lighten(c, 0.2), darken(c, 0.55), 4)
    rrect(ctx, -34, 20, 68, 14, 6); fill_grad(ctx, 20, 34, (1, 0.85, 0.4), (0.7, 0.45, 0.12), (0.3, 0.16, 0.04), 4)
    rrect(ctx, -9, 34, 18, 46, 6); fill_grad(ctx, 34, 80, darken(c, 0.1), darken(c, 0.5), darken(c, 0.7), 4)
    ctx.restore()


def g_trinket(ctx, c):
    ctx.set_source_rgba(1, 0.86, 0.4, 1); ctx.set_line_width(8); ctx.arc(128, 92, 22, math.pi, 2 * math.pi); ctx.stroke()
    ctx.arc(128, 144, 62, 0, 6.3); fill_grad(ctx, 82, 206, (1, 0.9, 0.5), (0.78, 0.5, 0.12), (0.35, 0.18, 0.02), 6)
    poly(ctx, [(128, 100), (152, 144), (128, 188), (104, 144)]); fill_grad(ctx, 100, 188, lighten(c, 0.5), darken(c, 0.2), darken(c, 0.6), 4)


def g_arrow(ctx, c):
    ctx.save(); ctx.translate(128, 128); ctx.rotate(-math.pi / 4)
    ctx.set_source_rgba(0.75, 0.55, 0.3, 1); ctx.rectangle(-86, -4, 150, 8); ctx.fill()
    poly(ctx, [(64, -18), (104, 0), (64, 18)]); fill_grad(ctx, -18, 18, (1, 1, 1), lighten(c, 0.2), darken(c, 0.5), 3)
    for x in (-86, -70):
        poly(ctx, [(x, 0), (x + 22, -20), (x + 22, 0)]); ctx.set_source_rgba(*rgb(c)); ctx.fill()
        poly(ctx, [(x, 0), (x + 22, 20), (x + 22, 0)]); ctx.set_source_rgba(*rgb(darken(c, 0.3))); ctx.fill()
    ctx.restore()


def g_hat(ctx, c):
    out = darken(c, 0.6)
    poly(ctx, [(58, 188), (198, 188), (150, 168), (140, 60), (116, 40), (118, 110), (100, 168)])
    fill_grad(ctx, 40, 188, lighten(c, 0.3), darken(c, 0.3), out, 5)
    ctx.set_source_rgba(1, 0.86, 0.4, 1); ctx.rectangle(100, 160, 52, 10); ctx.fill()


def g_cross(ctx, c):
    ctx.set_source_rgba(1, 1, 1, 0.95)
    ctx.rectangle(116, 56, 24, 144); ctx.fill(); ctx.rectangle(80, 92, 96, 24); ctx.fill()


GLYPHS = {
    'gem': g_gem, 'scroll': g_scroll, 'drop': g_drop, 'muffin': g_muffin, 'wand': g_wand, 'book': g_book, 'spyglass': g_spyglass, 'dust': g_dust,
    'gear': g_gear, 'eye': g_eye, 'portal': g_portal, 'sheep': g_sheep, 'swirl': g_swirl, 'stone': g_stone, 'seal': g_seal, 'shield': g_shield,
    'hammer': g_hammer, 'crown': g_crown, 'flame': g_flame, 'sword': g_sword, 'bolt': g_bolt, 'orb': g_orb, 'coin': g_coin, 'question': g_question,
    'helm': g_helm, 'shoulder': g_shoulder, 'bracer': g_bracer, 'belt': g_belt, 'ring': g_ring, 'staff': g_staff, 'neck': g_neck, 'cloak': g_cloak,
    'glove': g_glove, 'legs': g_legs, 'boot': g_boot, 'chest': g_chest, 'dagger': g_dagger, 'trinket': g_trinket, 'arrow': g_arrow, 'hat': g_hat,
}

PAL = {
    'ruby': (0.96, 0.18, 0.28), 'citrine': (1.0, 0.72, 0.16), 'agate': (0.78, 0.84, 0.9), 'jade': (0.2, 0.85, 0.5), 'emerald': (0.1, 0.8, 0.4),
    'gold': (1.0, 0.78, 0.2), 'orange': (1.0, 0.5, 0.15), 'red': (0.95, 0.2, 0.25), 'pink': (1.0, 0.3, 0.65), 'cyan': (0.25, 0.9, 1.0),
    'blue': (0.25, 0.55, 1.0), 'violet': (0.65, 0.35, 0.95), 'purple': (0.55, 0.25, 0.85), 'green': (0.35, 0.9, 0.35), 'white': (0.92, 0.92, 1.0),
    'parchment': (0.92, 0.8, 0.55), 'brown': (0.62, 0.4, 0.22), 'teal': (0.1, 0.75, 0.7), 'steel': (0.62, 0.7, 0.82), 'fel': (0.55, 0.95, 0.3),
}

TILE_BG = {                                # tile background (top, bottom) by glyph family
    'default': ((0.20, 0.10, 0.36), (0.07, 0.03, 0.17)),
    'warm': ((0.34, 0.14, 0.26), (0.12, 0.04, 0.14)),
    'cool': ((0.10, 0.18, 0.40), (0.04, 0.05, 0.18)),
    'dark': ((0.14, 0.08, 0.22), (0.04, 0.02, 0.09)),
}


def draw_icon(kind, color='gold', bg='default', size=128):
    """one icon: a rounded dark tile with a glyph, as float RGBA (size x size)"""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, S, S)
    ctx = cairo.Context(surf)
    top, bot = TILE_BG[bg]
    rrect(ctx, 6, 6, S - 12, S - 12, 34)
    ctx.set_source(vgrad(6, S - 6, top, bot)); ctx.fill_preserve()
    ctx.set_source_rgba(0.02, 0.01, 0.06, 1); ctx.set_line_width(7); ctx.stroke()
    # glow behind the glyph
    c = PAL.get(color, color) if isinstance(color, str) else color
    g = cairo.RadialGradient(128, 128, 10, 128, 128, 130)
    g.add_color_stop_rgba(0, *rgb(c, 0.5, 0.45)); g.add_color_stop_rgba(1, *rgb(c, 0.5, 0.0))
    ctx.save(); rrect(ctx, 6, 6, S - 12, S - 12, 34); ctx.clip(); ctx.set_source(g); ctx.paint(); ctx.restore()
    ctx.save(); rrect(ctx, 9, 9, S - 18, S - 18, 31); ctx.clip()
    GLYPHS[kind](ctx, c)
    ctx.restore()
    # bevel
    rrect(ctx, 10, 10, S - 20, S - 20, 30)
    ctx.set_source_rgba(1, 1, 1, 0.22); ctx.set_line_width(3); ctx.stroke()
    surf.flush()
    buf = np.frombuffer(surf.get_data(), np.uint8).reshape(S, S, 4).astype(np.float32) / 255.0     # BGRA premultiplied
    a = buf[..., 3:4]
    col = np.where(a > 0, buf[..., :3][..., ::-1] / np.maximum(a, 1e-6), 0)
    out = np.concatenate([np.clip(col, 0, 1), a], -1).astype(np.float32)
    pm = np.concatenate([out[..., :3] * out[..., 3:4], out[..., 3:4]], -1)
    pm = cv2.resize(pm, (size, size), interpolation=cv2.INTER_AREA)
    a2 = pm[..., 3:4]
    return np.concatenate([np.where(a2 > 1e-4, pm[..., :3] / np.maximum(a2, 1e-4), 0), a2], -1).astype(np.float32)


# ------------------------------------------------------------------------------------------------ what the addons ask for
# (substring of the icon's file name, glyph, colour, tile)
BY_NAME = [
    ('Gear_01', 'gear', 'steel', 'cool'), ('Polymorph', 'sheep', 'pink', 'warm'), ('LifeDrain02', 'swirl', 'fel', 'dark'), ('LifeDrain', 'swirl', 'violet', 'dark'),
    ('Stone_04', 'stone', 'violet', 'dark'), ('SealOfWrath', 'seal', 'gold', 'warm'), ('SealOfMight', 'seal', 'orange', 'warm'), ('SealOfSacrifice', 'seal', 'violet', 'cool'),
    ('MagicalSentry', 'eye', 'cyan', 'cool'), ('PortalStormWind', 'portal', 'blue', 'cool'), ('PortalIronForge', 'portal', 'cyan', 'cool'),
    ('PortalUnderCity', 'portal', 'violet', 'dark'), ('PortalOrgrimmar', 'portal', 'red', 'warm'), ('PortalThunderBluff', 'portal', 'orange', 'warm'),
    ('PortalDarnassus', 'portal', 'green', 'cool'), ('Portal', 'portal', 'blue', 'cool'), ('Wand', 'wand', 'cyan', 'default'), ('Scroll', 'scroll', 'parchment', 'warm'),
    ('Spyglass', 'spyglass', 'gold', 'cool'), ('Gem_Variety', 'gem', 'pink', 'default'), ('Gem_Amethyst', 'gem', 'violet', 'dark'), ('Gem', 'gem', 'cyan', 'default'),
    ('CinnamonRoll', 'muffin', 'orange', 'warm'), ('Food', 'muffin', 'orange', 'warm'), ('Drink', 'drop', 'cyan', 'cool'), ('Dust', 'dust', 'violet', 'dark'),
    ('Book', 'book', 'blue', 'cool'), ('ThunderBolt', 'bolt', 'gold', 'cool'), ('Orb', 'orb', 'cyan', 'cool'), ('Eye', 'eye', 'violet', 'dark'),
    ('Coin', 'coin', 'gold', 'warm'), ('RighteousnessAura', 'shield', 'orange', 'warm'), ('Retribution', 'sword', 'red', 'warm'),
    ('HolySmite', 'hammer', 'gold', 'warm'), ('HealingAura', 'cross', 'white', 'cool'), ('BlessingOfProtection', 'shield', 'cyan', 'cool'),
    ('InnerRage', 'flame', 'red', 'warm'), ('Haunting', 'swirl', 'violet', 'dark'), ('QuestionMark', 'question', 'steel', 'dark'),
]
SLOT_GLYPH = {'HEAD': 'helm', 'SHOULDER': 'shoulder', 'WRIST': 'bracer', 'WAIST': 'belt', 'FINGER': 'ring', '2HWEAPON': 'staff', 'NECK': 'neck', 'CLOAK': 'cloak',
              'HAND': 'glove', 'LEGS': 'legs', 'FEET': 'boot', 'RANGEDRIGHT': 'wand', 'TRINKET': 'trinket', 'WEAPON': 'dagger', 'CHEST': 'chest', 'ROBE': 'chest'}
GEMS = {'759': 'agate', '3552': 'jade', '10053': 'citrine', '10054': 'ruby', '5513': 'agate', '5514': 'jade', '8007': 'citrine', '8008': 'ruby'}
HEALTHSTONES = {'5699', '6202', '6201', '11729', '11730', '19004', '19005', '19006', '19007', '19008', '19009', '19010', '19011', '19012', '19013', '5509', '5510', '5511', '5512', '9421'}
SOULSTONES = {'693', '20752', '20755', '20756', '20757', '5232', '16892', '16893', '16895', '16896'}
SCROLL_COLORS = {5001: (0.86, 0.74, 0.5), 5002: (0.62, 0.78, 0.92), 5003: (0.78, 0.6, 0.86), 5101: (0.8, 0.7, 0.45), 5102: (0.8, 0.7, 0.45),
                 5201: (0.6, 0.85, 0.95), 5202: (0.7, 0.9, 0.95), 5301: (0.9, 0.6, 0.7)}
PALADIN = {                                  # spell id: (glyph, colour, tile)
    20154: ('seal', 'gold', 'warm'), 20375: ('seal', 'orange', 'warm'), 21082: ('seal', 'white', 'warm'), 20165: ('seal', 'cyan', 'cool'),
    20166: ('seal', 'blue', 'cool'), 20164: ('seal', 'violet', 'dark'), 20925: ('shield', 'blue', 'cool'), 20050: ('sword', 'red', 'warm'),
    24275: ('hammer', 'gold', 'warm'), 19740: ('sword', 'orange', 'warm'), 20217: ('crown', 'violet', 'dark'), 19742: ('book', 'blue', 'cool'),
    1038: ('cross', 'white', 'cool'), 7294: ('sword', 'orange', 'warm'), 465: ('shield', 'gold', 'warm'), 20218: ('shield', 'pink', 'dark'),
    25780: ('flame', 'red', 'warm'),
}

# ------------------------------------------------------------------------------------------------ the game's own icons
ICON_DIR = os.environ.get('WOW_ICONS') or '/home/claude/work/icons'
USE_GAME_ICONS = os.environ.get('GALLERY_PAINTED_ICONS') != '1'

# what the preview worlds call a spell (gem<id>, stone<id>, spell<id>, or 100000 + id) -> the icon name the game has for it (every rank)
SPELL_ICON = {}
for _icon, _ids in (
        ('Spell_Nature_Polymorph', (118, 12824, 12825, 12826)),
        ('Spell_Holy_MagicalSentry', (1459, 1460, 1461, 10156, 10157)), ('Spell_Holy_ArcaneIntellect', (23028,)),
        ('INV_Misc_Gem_Emerald_01', (759,)), ('INV_Misc_Gem_Emerald_02', (3552,)), ('INV_Misc_Gem_Opal_01', (10053,)), ('INV_Misc_Gem_Ruby_01', (10054,)),
        ('Spell_Shadow_LifeDrain02', (689, 699, 709, 7651, 11699, 11700)), ('Spell_Shadow_Haunting', (1120, 8288, 8289, 11675)),
        ('Spell_Shadow_LifeDrain', (755, 3698, 3699, 3700, 11693, 11694, 11695)),
        ('INV_Stone_04', (11730, 11729, 5699, 6202, 6201)), ('INV_Misc_Orb_04', (20757, 20756, 20755, 20752, 693)),
        ('Ability_ThunderBolt', (20154, 21084, 20287, 20288, 20289, 20290, 20291, 20292, 20293, 27155)),
        ('Ability_Warrior_InnerRage', (20375, 20915, 20918, 20919, 20920, 27170)),
        ('Spell_Holy_HolySmite', (21082, 20162, 20305, 20306, 20307, 20308, 27158)),
        ('Spell_Holy_HealingAura', (20165, 20347, 20348, 20349, 27160)), ('Spell_Holy_RighteousnessAura', (20166, 20356, 20357, 27166)),
        ('Spell_Holy_SealOfWrath', (20164, 31895, 1311649, 1311656)), ('Spell_Holy_SealOfSacrifice', (407798,)),
        ('Spell_Holy_BlessingOfProtection', (20925, 20927, 20928, 27179)), ('Spell_Holy_Retribution', (20050,)), ('Spell_Holy_SealOfMight', (24275, 24274, 24239)),
        ('Spell_Magic_MageArmor', (20217,)), ('Spell_Holy_SealOfFury', (25780,)), ('Spell_Holy_AuraOfLight', (7294, 10298, 10299, 10300, 10301)),
        ('Spell_Holy_DevotionAura', (465, 10290, 643, 1032, 10291, 10292, 10293)), ('Spell_Holy_MindVision', (20218,)),
        ('Spell_Holy_FistOfJustice', (19740, 19834, 19835, 19836, 19837, 19838, 25291)), ('Spell_Holy_SealOfWisdom', (19742, 19850, 19852, 19853, 19854, 25290)),
        ('Spell_Holy_SealOfSalvation', (1038, 25895))):
    for _i in _ids:
        SPELL_ICON[_i] = _icon

# what a preview world calls an item (item<id>) -> the icon name of the item
ITEM_ICON = {6265: 'INV_Misc_Gem_Amethyst_02', 17020: 'INV_Misc_Dust_01', 17031: 'INV_Misc_Rune_06', 17032: 'INV_Misc_Rune_08', 2589: 'INV_Fabric_Linen_01'}
# Mage Library: the rewards are items of WoW Forever whose own icons are not in the public files: each gets an icon of the game that fits its kind
ITEM_ICON.update({277203: 'INV_Jewelry_Necklace_11', 277204: 'INV_Jewelry_Amulet_03', 281634: 'INV_Jewelry_Ring_04', 281635: 'INV_Jewelry_Ring_15',
                  277254: 'INV_Weapon_Bow_07', 277258: 'INV_Shield_06', 277260: 'INV_Misc_Lantern_01', 281637: 'INV_Shield_09',
                  277202: 'INV_Jewelry_Necklace_09', 281636: 'INV_Jewelry_Necklace_12'})
for _i in (5509, 5510, 5511, 5512, 9421, 19004, 19005, 19006, 19007, 19008, 19009, 19010, 19011, 19012, 19013):
    ITEM_ICON[_i] = 'INV_Stone_04'
for _i in (5232, 16892, 16893, 16895, 16896):
    ITEM_ICON[_i] = 'INV_Misc_Orb_04'

# the icon numbers the preview worlds give their items (Mage Trade: the water and food of the game; a few invented ones get another water or food)
NUM_ICON = {101: 'INV_Drink_06', 102: 'INV_Drink_07', 103: 'INV_Drink_Milk_02', 104: 'INV_Drink_10', 105: 'INV_Drink_09', 106: 'INV_Drink_11', 107: 'INV_Drink_18',
            150: 'INV_Drink_16', 151: 'INV_Drink_19', 152: 'INV_Drink_15', 153: 'INV_Drink_12',
            201: 'INV_Misc_Food_10', 202: 'INV_Misc_Food_09', 203: 'INV_Misc_Food_12', 204: 'INV_Misc_Food_08', 205: 'INV_Misc_Food_11', 206: 'INV_Misc_Food_33',
            207: 'INV_Misc_Food_73CinnamonRoll', 301: 'INV_Misc_Food_11', 302: 'INV_Drink_07', 303: 'INV_Misc_Gem_Variety_02',
            135932: 'Spell_Holy_MagicalSentry'}
# Mage Scrolls: the item number of the preview world (its icon number is 134000 + it) -> a scroll icon of the game that fits the name
SCROLL_ICON = {5001: 'INV_Scroll_04', 5002: 'INV_Scroll_05', 5003: 'INV_Scroll_01', 5101: 'INV_Scroll_02', 5102: 'INV_Scroll_02', 5201: 'INV_Scroll_05',
               5202: 'INV_Scroll_05', 5301: 'INV_Scroll_10', 5401: 'INV_Scroll_03'}
# the loot lists (Dungeon Upgrades): a slot -> icons of cloth gear of that slot (the preview world picks one by the item: SLOT_HEAD_2)
SLOT_ICONS = {
    'HEAD': ['INV_Crown_01', 'INV_Helmet_32', 'INV_Helmet_30', 'INV_Crown_02', 'INV_Helmet_15', 'INV_Helmet_29'],
    'SHOULDER': ['INV_Shoulder_02', 'INV_Shoulder_25', 'INV_Shoulder_09', 'INV_Shoulder_18', 'INV_Shoulder_13', 'INV_Shoulder_05'],
    'NECK': ['INV_Jewelry_Necklace_07', 'INV_Jewelry_Necklace_04', 'INV_Jewelry_Necklace_14', 'INV_Jewelry_Necklace_02', 'INV_Jewelry_Necklace_01', 'INV_Jewelry_Necklace_06'],
    'WRIST': ['INV_Bracer_07', 'INV_Bracer_09', 'INV_Bracer_13', 'INV_Bracer_12', 'INV_Bracer_02', 'INV_Bracer_06'],
    'WAIST': ['INV_Belt_25', 'INV_Belt_03', 'INV_Belt_10', 'INV_Belt_17', 'INV_Belt_04', 'INV_Belt_11'],
    'FINGER': ['INV_Jewelry_Ring_04', 'INV_Jewelry_Ring_15', 'INV_Jewelry_Ring_05', 'INV_Jewelry_Ring_10', 'INV_Jewelry_Ring_02', 'INV_Jewelry_Ring_14'],
    'CLOAK': ['INV_Misc_Cape_02', 'INV_Misc_Cape_18', 'INV_Misc_Cape_08', 'INV_Misc_Cape_04', 'INV_Misc_Cape_10', 'INV_Misc_Cape_17'],
    'HAND': ['INV_Gauntlets_23', 'INV_Gauntlets_05', 'INV_Gauntlets_21', 'INV_Gauntlets_17', 'INV_Gauntlets_27', 'INV_Gauntlets_19'],
    'LEGS': ['INV_Pants_06', 'INV_Pants_01', 'INV_Pants_08', 'INV_Pants_09', 'INV_Pants_02', 'INV_Pants_13'],
    'FEET': ['INV_Boots_05', 'INV_Boots_09', 'INV_Boots_07', 'INV_Boots_03', 'INV_Boots_Cloth_07', 'INV_Boots_08'],
    'CHEST': ['INV_Chest_Cloth_25', 'INV_Chest_Cloth_17', 'INV_Chest_Cloth_04', 'INV_Chest_Cloth_08', 'INV_Chest_Cloth_12', 'INV_Chest_Cloth_21'],
    '2HWEAPON': ['INV_Staff_25', 'INV_Staff_28', 'INV_Staff_18', 'INV_Staff_04', 'INV_Staff_13', 'INV_Staff_06'],
    'RANGEDRIGHT': ['INV_Wand_06', 'INV_Wand_11', 'INV_Wand_07', 'INV_Wand_04', 'INV_Wand_01', 'INV_Wand_08'],
    'WEAPON': ['INV_Weapon_ShortBlade_15', 'INV_Weapon_ShortBlade_05', 'INV_Weapon_ShortBlade_14', 'INV_Weapon_ShortBlade_01', 'INV_Weapon_ShortBlade_10', 'INV_Weapon_ShortBlade_02'],
    'TRINKET': ['INV_Jewelry_Talisman_05', 'INV_Misc_Rune_05', 'INV_Misc_Rune_02', 'INV_Misc_Rune_01', 'INV_Jewelry_Talisman_01', 'INV_Jewelry_Talisman_07'],
}
SLOT_ICONS['ROBE'] = SLOT_ICONS['CHEST']

_files = None


def _index():
    """lower-case icon name -> file, for the icon folder"""
    global _files
    if _files is None:
        _files = {}
        if os.path.isdir(ICON_DIR):
            for f in os.listdir(ICON_DIR):
                if f.lower().endswith('.png'):
                    _files[f[:-4].lower()] = os.path.join(ICON_DIR, f)
    return _files


def needed_names():
    """every icon name this file maps to (fetch_game_icons.py also reads the names that the addons and pictures write out)"""
    out = set(SPELL_ICON.values()) | set(ITEM_ICON.values()) | set(NUM_ICON.values()) | set(SCROLL_ICON.values())
    for v in SLOT_ICONS.values():
        out |= set(v)
    return out


def real_name(path):
    """the game's icon name for an icon that an addon or a preview world asks for; None when this file does not know one"""
    s = str(path).replace('/', '\\')
    m = re.search(r'Interface\\Icons\\([A-Za-z0-9_]+)$', s)
    name = m.group(1) if m else s
    mm = re.match(r'^(gem|stone|spell)(\d+)$', name)
    if mm:
        return SPELL_ICON.get(int(mm.group(2)))
    mm = re.match(r'^item(\d+)$', name)
    if mm:
        return ITEM_ICON.get(int(mm.group(1)))
    mm = re.match(r'^SLOT_([A-Z0-9]+)(?:_(\d+))?$', name)
    if mm:
        names = SLOT_ICONS.get(mm.group(1))
        return names[int(mm.group(2) or 0) % len(names)] if names else None
    if name.isdigit():
        n = int(name)
        if n in NUM_ICON:
            return NUM_ICON[n]
        if 100000 < n < 200000 and (n - 100000) in SPELL_ICON:
            return SPELL_ICON[n - 100000]
        if 134000 <= n < 141000 and (n - 134000) in SCROLL_ICON:
            return SCROLL_ICON[n - 134000]
        return None
    return name if name.lower() in _index() else None


def game_icon(name, size=128):
    """the game's icon as float RGBA (size x size); None when the file is not in the icon folder"""
    p = _index().get(str(name).lower())
    if not p:
        return None
    from PIL import Image
    a = np.asarray(Image.open(p).convert('RGBA'), np.float32) / 255.0
    pm = np.concatenate([a[..., :3] * a[..., 3:4], a[..., 3:4]], -1)               # resize premultiplied: clean edges at the rounded corners
    pm = np.clip(cv2.resize(pm, (size, size), interpolation=cv2.INTER_LANCZOS4 if size > a.shape[0] else cv2.INTER_AREA), 0, 1)
    a2 = pm[..., 3:4]
    return np.clip(np.concatenate([np.where(a2 > 1e-4, pm[..., :3] / np.maximum(a2, 1e-4), 0), a2], -1), 0, 1).astype(np.float32)


_cache = {}


def lookup(path):
    """(glyph, colour, tile) for an icon name or number the addons ask for"""
    s = str(path).replace('/', '\\')
    m = re.search(r'Interface\\Icons\\([A-Za-z0-9_]+)$', s)
    name = m.group(1) if m else s
    mm = re.match(r'^gem(\d+)$', name)
    if mm:
        return ('gem', GEMS.get(mm.group(1), 'cyan'), 'default')
    mm = re.match(r'^(stone|item)(\d+)$', name)
    if mm:
        n = mm.group(2)
        if n in HEALTHSTONES:
            return ('stone', 'red', 'warm')
        if n in SOULSTONES:
            return ('stone', 'violet', 'dark')
        return ('stone', 'violet', 'dark')
    mm = re.match(r'^spell(\d+)$', name)
    if mm:
        return ('swirl', 'fel', 'dark')
    mm = re.match(r'^SLOT_([A-Z0-9]+)(?:_\d+)?$', name)
    if mm:
        return (SLOT_GLYPH.get(mm.group(1), 'chest'), 'gold', 'cool')
    mm = re.match(r'^(SCROLL|WATER|FOOD|GEM|STONE)_([a-z]+)$', name)
    if mm:
        k, v = mm.groups()
        return {'SCROLL': ('scroll', v, 'warm'), 'WATER': ('drop', v, 'cool'), 'FOOD': ('muffin', v, 'warm'), 'GEM': ('gem', v, 'default'), 'STONE': ('stone', v, 'dark')}[k]
    for key, glyph, col, tile in BY_NAME:
        if key in name:
            return (glyph, col, tile)
    if s.isdigit():
        n = int(s)
        if n == 135932:                                   # the icon of Arcane Intellect
            return ('eye', 'cyan', 'cool')
        if 100000 < n < 130000 and (n - 100000) in PALADIN:
            return PALADIN[n - 100000]
        if 134000 <= n < 140000 + 1000:
            return ('scroll', SCROLL_COLORS.get(n - 134000, 'parchment'), 'warm')
        if 100 <= n < 200:
            return ('drop', 'cyan', 'cool')
        if 200 <= n < 300:
            return ('muffin', 'orange', 'warm')
    h = zlib.crc32(s.encode()) % 6
    return (('gem', 'cyan'), ('book', 'violet'), ('orb', 'pink'), ('dust', 'gold'), ('bolt', 'cyan'), ('seal', 'orange'))[h] + ('default',)


ICON_SIZE = 128                                   # the pixels of one icon (the video scenes draw them bigger: video_lib sets 256)


def texture_for(path, size=None):
    """the game's icon when the icon folder has it, else the painted stand-in (size: the pixels of the picture; default ICON_SIZE)"""
    size = size or ICON_SIZE
    key = (str(path), size)
    if key not in _cache:
        name = real_name(path) if USE_GAME_ICONS else None
        tex = game_icon(name, size) if name else None
        if tex is None:
            g, c, t = lookup(path)
            tex = draw_icon(g, c, t, size=size)
        _cache[key] = tex
    return _cache[key]


def size_for(shown):
    """the pixels of an icon picture for an icon that is drawn `shown` pixels wide: at most 1.3 times as many, in steps of 64..256, so the simulation
    never has to shrink it by much (it samples without a filter) and a big icon is scaled up only once"""
    n = 64
    while n < 256 and n < shown * 1.3:
        n *= 2
    return n


def is_game_icon(path):
    """True when texture_for draws the game's icon for this path (False: a painted stand-in)"""
    name = real_name(path) if USE_GAME_ICONS else None
    return bool(name) and name.lower() in _index()


def patch(sim):
    """make a simulation draw these icons instead of the beige stand-ins (the real art of the suite still comes from its files)"""
    orig = sim.texture
    shown = [0]                                       # (how many pixels wide the texture that is drawn now appears)
    orig_tex = getattr(sim, '_tex', None)
    if orig_tex:
        def _tex(cv, it, x0, y0, x1, y1, *rest):
            shown[0] = max(x1 - x0, y1 - y0)
            return orig_tex(cv, it, x0, y0, x1, y1, *rest)
        sim._tex = _tex

    def texture(path):
        p = str(path).replace('\\', '/')
        if re.search(r'(MageSuite|MageLibrary|PaladinSeals|MageGems|WarlockStones|MageTrade|MageScrolls)/Media/', p) or 'WHITE8X8' in p:
            return orig(path)
        if isinstance(path, (int, float)) or re.search(r'Interface/Icons/', p) or p.isdigit():
            return texture_for(path if not isinstance(path, float) else int(path), size_for(shown[0]) if shown[0] else None)
        return orig(path)
    sim.texture = texture
    return sim


if __name__ == '__main__':
    from PIL import Image
    out = sys.argv[1] if len(sys.argv) > 1 else '/tmp/gallery_icons.png'
    names = [('gem', c) for c in ('ruby', 'citrine', 'agate', 'jade')] + [(k, None) for k in GLYPHS if k != 'gem']
    cols = 10
    rows = (len(names) + cols - 1) // cols
    sheet = np.zeros((rows * 140 + 10, cols * 140 + 10, 3), np.float32) + (0.08, 0.06, 0.12)
    defaults = {'scroll': 'parchment', 'drop': 'cyan', 'muffin': 'orange', 'wand': 'cyan', 'book': 'blue', 'spyglass': 'gold', 'dust': 'violet', 'gear': 'steel',
                'eye': 'cyan', 'portal': 'blue', 'sheep': 'pink', 'swirl': 'fel', 'stone': 'red', 'seal': 'gold', 'shield': 'blue', 'hammer': 'gold', 'crown': 'violet',
                'flame': 'red', 'sword': 'red', 'bolt': 'gold', 'orb': 'cyan', 'coin': 'gold', 'question': 'steel'}
    for i, (k, c) in enumerate(names):
        ic = draw_icon(k, c or defaults.get(k, 'gold'), 'default')
        y, x = 10 + (i // cols) * 140, 10 + (i % cols) * 140
        a = ic[..., 3:4]
        sheet[y:y + 128, x:x + 128] = ic[..., :3] * a + sheet[y:y + 128, x:x + 128] * (1 - a)
    Image.fromarray((np.clip(sheet, 0, 1) * 255 + 0.5).astype(np.uint8)).save(out)
    print('saved', out, len(names), 'icons')
