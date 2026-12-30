"""Draw the Paladin Seals gauges and reminders in the simulation (a seal, the low-time glow, no seal, Holy Shield, Vengeance, Hammer of Wrath,
a fight with the game's own timers, the swing timer, the reminder row, unlocked).  The spell icons are stand-ins (a coloured tile with a letter): the game has the real ones.

    python tools/ps_preview.py [output file]       (default /tmp/ps_preview.png)
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ps_sim import *
from PIL import Image, ImageDraw
import numpy as np
import cv2

SCALE = 3
RING_FILE = ROOT + '/PaladinSeals/Media/ring.tga'
RING_PATH = 'Interface\\AddOns\\PaladinSeals\\Media\\ring'
BG = (0.10, 0.12, 0.16)

ICONS = {                                   # spell id: (colour, letters)
    20154: ((0.93, 0.72, 0.20), 'R'), 20375: ((0.86, 0.36, 0.20), 'C'), 21082: ((0.95, 0.85, 0.35), 'T'), 20165: ((0.95, 0.90, 0.60), 'L'),
    20166: ((0.35, 0.60, 0.95), 'W'), 20164: ((0.70, 0.50, 0.90), 'J'), 20925: ((0.40, 0.55, 0.85), 'H'), 20050: ((0.85, 0.20, 0.20), 'V'),
    24275: ((0.95, 0.75, 0.25), 'HW'), 19740: ((0.80, 0.30, 0.25), 'M'), 20217: ((0.60, 0.35, 0.80), 'K'), 19742: ((0.30, 0.55, 0.90), 'W'),
    1038: ((0.90, 0.90, 0.90), 'S'), 7294: ((0.90, 0.50, 0.20), 'R'), 465: ((0.95, 0.90, 0.70), 'D'), 20218: ((0.85, 0.60, 0.30), 'S'),
    25780: ((0.75, 0.25, 0.15), 'F'),
}


def tile(color, letters, size=64):
    img = Image.new('RGBA', (size, size), (0, 0, 0, 255))
    d = ImageDraw.Draw(img)
    for y in range(size):
        k = 1.12 - 0.55 * y / size
        d.line([(0, y), (size, y)], fill=tuple(int(min(1, c * k) * 255) for c in color) + (255,))
    d.rectangle([0, 0, size - 1, size - 1], outline=(20, 16, 12, 255), width=3)
    f = font(size * 0.30, True)                             # (small and in the corner: the seconds are drawn over the middle of the icon)
    d.text((7, 5), letters, font=f, fill=(0, 0, 0, 170))
    d.text((6, 4), letters, font=f, fill=(255, 255, 255, 235))
    return np.asarray(img).astype(np.float32) / 255.0


RING_TEX = np.asarray(Image.open(RING_FILE).convert('RGBA')).astype(np.float32) / 255.0


def prep(sim):
    sim.tex[RING_PATH] = RING_TEX
    for sid, (col, letters) in ICONS.items():
        sim.tex[100000 + sid] = tile(col, letters)
    # the glow and the hammer's ring pulse: the picture shows them bright
    sim.run("""
      for _, g in pairs(PaladinSeals.gauges) do g.warn:SetAlpha(0.9) end
      PaladinSeals.gauges.hammer.full:SetAlpha(1)""")
    # what the game draws from hidden values is drawn for real (the picture is of what the player sees)
    sim.run("""
      for _, f in ipairs(ALL) do
        if f._alphaHidden then f._alpha = REAL(f._alpha); f._alphaHidden = false end
        for _, r in ipairs(f._regions) do
          if r._alphaHidden then r._alpha = REAL(r._alpha); r._alphaHidden = false end
          if r._textHidden then r._text = tostring(REAL(r._text)); r._textHidden = false end
        end
      end""")


def draw_items(sim, cv, items, win, scale):
    wl, wt, wr, wb = win
    Hp, Wp = cv.shape[:2]
    for it in items:
        x0, y0 = (it['l'] - wl) * scale, (it['t'] - wt) * scale
        x1, y1 = (it['r'] - wl) * scale, (it['b'] - wt) * scale
        if x1 <= x0 or y1 <= y0:
            continue
        cx0, cy0, cx1, cy1 = 0, 0, Wp, Hp
        if it.get('clip'):
            c = it['clip']
            cx0, cy0 = max(cx0, (c[0] - wl) * scale), max(cy0, (c[1] - wt) * scale)
            cx1, cy1 = min(cx1, (c[2] - wl) * scale), min(cy1, (c[3] - wt) * scale)
        ix0, iy0 = int(math.floor(max(x0, cx0))), int(math.floor(max(y0, cy0)))
        ix1, iy1 = int(math.ceil(min(x1, cx1))), int(math.ceil(min(y1, cy1)))
        if ix1 <= ix0 or iy1 <= iy0:
            continue
        a_reg = it.get('a', 1.0)
        if it['k'] == 'tex':
            sim._tex(cv, it, x0, y0, x1, y1, ix0, iy0, ix1, iy1, a_reg)
        else:
            sim._txt(cv, it, scale, wl, wt, ix0, iy0, ix1, iy1, a_reg)


def swipe(cv, win, scale, box, left, total, color):
    """the ring a cooldown draws: what is LEFT is coloured, from the top round to the right (a clockwise sweep that shrinks)"""
    l, t, r, b = box
    wl, wt = win[0], win[1]
    x0, y0 = int(round((l - wl) * scale)), int(round((t - wt) * scale))
    w, h = int(round((r - l) * scale)), int(round((b - t) * scale))
    if w <= 0 or h <= 0 or left <= 0:
        return
    ring = cv2.resize(RING_TEX, (w, h), interpolation=cv2.INTER_AREA)
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    ang = (np.degrees(np.arctan2(xs + 0.5 - w / 2, -(ys + 0.5 - h / 2))) + 360) % 360
    elapsed = (1 - min(1.0, left / total)) * 360
    a = ring[..., 3] * (ang >= elapsed) * color[3]
    reg = cv[y0:y0 + h, x0:x0 + w]
    rgb = np.array(color[:3], np.float32)
    reg[:] = rgb * a[..., None] + reg * (1 - a[..., None])


def frame_box(sim, expr):
    return sim.run("local l, t, r, b = RECT(%s); return { l, t, r, b }" % expr)


def picture(sim, win=None):
    prep(sim)
    items, _ = sim.dump()
    if win is None:
        l = min(i['l'] for i in items); t = min(i['t'] for i in items)
        r = max(i['r'] for i in items); b = max(i['b'] for i in items)
        win = (l - 26, t - 20, r + 26, b + 16)
    wl, wt, wr, wb = win
    cv = np.zeros((int(round((wb - wt) * SCALE)), int(round((wr - wl) * SCALE)), 3), np.float32)
    cv[:] = BG
    base = [i for i in items if i['k'] == 'tex' and i.get('blend') != 'ADD']
    glow = [i for i in items if i['k'] == 'tex' and i.get('blend') == 'ADD']
    text = [i for i in items if i['k'] != 'tex']
    draw_items(sim, cv, base, win, SCALE)
    v = view(sim)
    for name, expr in (('seal', 'PaladinSeals.gauges.seal.f'), ('spec', 'PaladinSeals.gauges.spec.f'), ('hammer', 'PaladinSeals.gauges.hammer.f')):
        g = v.get(name)
        if g and g['shown'] and g['ring']['mode'] in ('time', 'obj') and v['hud']:
            box = tolua(frame_box(sim, expr))
            swipe(cv, win, SCALE, box, g['ring']['left'], g['ring']['total'], g['color'] + [0.95] if len(g['color']) == 3 else g['color'])
    draw_items(sim, cv, glow, win, SCALE)
    draw_items(sim, cv, text, win, SCALE)
    return cv


def panel(sim, caption, sub='', width=None):
    cv = picture(sim)
    img = Image.fromarray(np.clip(cv * 255 + 0.5, 0, 255).astype(np.uint8))
    w, h = img.size
    W = max(w, width or 0)
    out = Image.new('RGB', (W, h + 52), (26, 30, 38))
    out.paste(img, ((W - w) // 2, 52))
    d = ImageDraw.Draw(out)
    d.text((8, 6), caption, font=font(15, True), fill=(235, 235, 235))
    d.text((8, 29), sub, font=font(12), fill=(160, 170, 185))
    return out


def sheet(panels, cols=2):
    cw = max(p.size[0] for p in panels)
    rows = [panels[i:i + cols] for i in range(0, len(panels), cols)]
    rh = [max(p.size[1] for p in r) for r in rows]
    out = Image.new('RGB', (cw * cols, sum(rh)), (26, 30, 38))
    y = 0
    for r, h in zip(rows, rh):
        for i, p in enumerate(r):
            out.paste(p, (i * cw + (cw - p.size[0]) // 2, y))
        y += h
    return out


def good_buffs(sim):
    sim.run("PL_AURA(20217, { dur = 300 }); PL_AURA(7294, { dur = 3600 }); PL_AURA(25780, { dur = 1800 })")


if __name__ == '__main__':
    path = sys.argv[1] if len(sys.argv) > 1 else '/tmp/ps_preview.png'
    ps = []

    sim = build()
    good_buffs(sim)
    sim.run("PL_CAST_SEAL('righteousness'); PL_RUN(7); PL_CAST(20925); PL_AURA(20925, { dur = 10, stacks = 4 }); PL_UPDATE(PL_FIND('Holy Shield'), { stacks = 3 }); PL_RUN(3)")
    ps.append(panel(sim, 'Protection: a seal and Holy Shield', 'the ring is what is left of the seal, the number its seconds; Holy Shield has 3 charges left'))

    sim = build()
    good_buffs(sim)
    sim.run("PL_CAST_SEAL('command'); PL_RUN(26.5)")
    ps.append(panel(sim, 'The seal is about to run out', 'under 5 seconds (you can change that): the ring glows red and so do the seconds'))

    sim = build()
    sim.run("PL_CAST_SEAL('righteousness'); PL_RUN(2); PCOMBAT(true); PL_RUN(0.3); PL_REMOVE(PL_FIND('Seal of Righteousness')); PL_RUN(0.5)")
    ps.append(panel(sim, 'In a fight: the seal is gone', 'the game tells the addon the buff is off: NO SEAL, glowing (the reminder buttons hide while you fight)'))

    sim = build()
    good_buffs(sim)
    sim.run("PL_RUN(1); PCOMBAT(true); PL_RUN(0.3); PL_CAST_SEAL('wisdom'); PL_RUN(6); PL_CAST(20925); PL_AURA(20925, { dur = 10, stacks = 4 }); PL_UPDATE(PL_FIND('Holy Shield'), { stacks = 2 }); PL_RUN(2)")
    ps.append(panel(sim, 'In a fight: the game draws the timers', 'the seconds and the charges are handed to the game as they are (the addon never reads them)'))

    sim = build(world_extra="LEARN({ 20049 })")
    good_buffs(sim)
    sim.run("SlashCmdList.PALADINSEALS('spec ret'); PL_CAST_SEAL('righteousness'); PL_RUN(12); PL_AURA(20050, { dur = 30, stacks = 3 }); SET_TARGET(14); PL_RUN(4)")
    ps.append(panel(sim, 'Retribution: Vengeance and Hammer of Wrath', 'Vengeance with 3 stacks on the right, the hammer lights up above when the target is under 20%'))

    sim = build()
    good_buffs(sim)
    sim.run("PL_CAST_SEAL('righteousness'); PL_RUN(9); PL_SWING(3.6, 0); PL_RUN(1.4)")
    ps.append(panel(sim, 'Swing timer: filling', 'a swing landed 1.4 seconds ago; the bar fills until the next one is due (3.6 s weapon), the seconds are what is left'))

    sim = build(world_extra="WEAPON.speed = 2.6", saved="{ swingW = 260, swingH = 22 }")
    good_buffs(sim)
    sim.run("PL_CAST_SEAL('command'); PL_RUN(9); PCOMBAT(true); PL_RUN(0.2); PL_SWING(SECRET(2.6), 0); PL_RUN(2.3)")
    ps.append(panel(sim, 'Swing timer: nearly due, in a fight', 'wider and thicker (settings); the length of the swing is hidden by the game in a fight, so the last known one is used'))

    sim = build()
    sim.run("PL_RUN(1)")
    ps.append(panel(sim, 'Nothing up, buffs missing', 'dim gauges; the buttons are real: click one to cast it (they hide in a fight)'))

    sim = build(saved="{ side = 'left', scale = 1.35 }")
    good_buffs(sim)
    sim.run("PL_CAST_SEAL('righteousness'); PL_RUN(5); PL_CAST(20925); PL_AURA(20925, { dur = 10, stacks = 4 }); PL_RUN(1)")
    ps.append(panel(sim, 'Size 135%, the second gauge on the left', 'both are settings on the page'))

    sim = build()
    sim.run("SlashCmdList.PALADINSEALS('unlock'); PL_RUN(2)")
    ps.append(panel(sim, 'Unlocked: drag the frames', 'a running demo shows every gauge while you place them; lock again when done'))

    img = sheet(ps)
    img.save(path)
    print('saved', path, img.size, 'missing widget methods:', sim.missing())
