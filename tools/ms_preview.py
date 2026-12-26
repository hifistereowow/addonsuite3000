"""Draw the Mage Scrolls button and list in the simulation (several looks and states).

    python tools/ms_preview.py [output file]       (default /tmp/ms_preview.png)
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ms_sim import *
from PIL import Image, ImageDraw
import numpy as np
import cv2

SCALE = 2.5
SCROLL_COLORS = {5001: (0.86, 0.74, 0.5), 5002: (0.62, 0.78, 0.92), 5003: (0.78, 0.6, 0.86), 5101: (0.8, 0.7, 0.45), 5102: (0.8, 0.7, 0.45),
                 5201: (0.6, 0.85, 0.95), 5202: (0.7, 0.9, 0.95), 5301: (0.9, 0.6, 0.7)}


def scroll_icon(base):
    """a small stand-in for a scroll icon: parchment with rolled ends and a seal"""
    t = np.zeros((32, 32, 4), np.float32)
    b = np.array(base, np.float32)
    t[:, :, :3] = 0.0
    t[7:25, 5:27, :3] = b; t[7:25, 5:27, 3] = 1
    t[7:25, 5:9, :3] = b * 0.7; t[7:25, 23:27, :3] = b * 0.7
    t[4:8, 3:29, :3] = b * 0.55; t[4:8, 3:29, 3] = 1
    t[24:28, 3:29, :3] = b * 0.55; t[24:28, 3:29, 3] = 1
    cv2.circle(t, (16, 16), 4, (0.75, 0.12, 0.15, 1.0), -1)
    for y in (11, 21):
        t[y:y + 1, 11:22, :3] = b * 0.45
    return t


def patch_icons(sim):
    orig = sim.texture

    def texture(path):
        if isinstance(path, (int, float)) and int(path) - 134000 in SCROLL_COLORS:
            return scroll_icon(SCROLL_COLORS[int(path) - 134000])
        if 'INV_Scroll' in str(path):
            return scroll_icon((0.88, 0.76, 0.52))
        return orig(path)
    sim.texture = texture


def window(sim, btn=True):
    l, t, r, b = sim.run("return RECT(MageScrollsFrame)")
    bl, bt, br, bb = sim.run("return RECT(MageScrollsButton)")
    return (min(l, bl) - 16, min(t, bt) - 16, max(r, br) + 16, max(b, bb) + 16)


def shot(sim, win):
    patch_icons(sim)
    sim.run("DRAW_BACKDROPS = true")
    items, _ = sim.dump()
    return sim.render(win, scale=SCALE, bg=(0.12, 0.14, 0.18), items=items)


def panel(sim, caption, sub='', win=None):
    win = win or window(sim)
    cv = shot(sim, win)
    img = Image.fromarray(np.clip(cv * 255 + 0.5, 0, 255).astype(np.uint8))
    w, h = img.size
    out = Image.new('RGB', (w, h + 54), (26, 30, 38))
    out.paste(img, (0, 54))
    d = ImageDraw.Draw(out)
    d.text((8, 6), caption, font=font(15, True), fill=(235, 235, 235))
    d.text((8, 28), sub, font=font(12), fill=(160, 170, 185))
    return out


def sheet(panels, cols=2):
    w = max(p.size[0] for p in panels)
    h = max(p.size[1] for p in panels)
    rows = (len(panels) + cols - 1) // cols
    out = Image.new('RGB', (w * cols, h * rows), (26, 30, 38))
    for i, p in enumerate(panels):
        out.paste(p, ((i % cols) * w, (i // cols) * h))
    return out


def opened(style='miami', extra='', login=True):
    sim = build(style=style, extra=extra)
    sim.run("SCLICK(MageScrollsButton); TICK()")
    return sim


def button_row(label_states):
    """the button alone in several states, side by side"""
    tiles = []
    for caption, sim in label_states:
        l, t, r, b = sim.run("return RECT(MageScrollsButton)")
        win = (l - 12, t - 12, r + 12, b + 12)
        patch_icons(sim)
        sim.run("DRAW_BACKDROPS = true")
        items, _ = sim.dump()
        cv = sim.render(win, scale=4, bg=(0.12, 0.14, 0.18), items=items)
        img = Image.fromarray(np.clip(cv * 255 + 0.5, 0, 255).astype(np.uint8))
        tile = Image.new('RGB', (img.size[0] + 40, img.size[1] + 40), (26, 30, 38))
        tile.paste(img, (20, 8))
        ImageDraw.Draw(tile).text((20, img.size[1] + 14), caption, font=font(11), fill=(170, 180, 195))
        tiles.append(tile)
    w = sum(t.size[0] for t in tiles); h = max(t.size[1] for t in tiles)
    out = Image.new('RGB', (w, h), (26, 30, 38))
    x = 0
    for t in tiles:
        out.paste(t, (x, 0)); x += t.size[0]
    return out


if __name__ == '__main__':
    path = sys.argv[1] if len(sys.argv) > 1 else '/tmp/ms_preview.png'
    ps = []
    sim = opened('miami')
    win = window(sim)
    ps.append(panel(sim, 'The list (Miami look)', 'ready scrolls, one stack over the limit, two to decipher (one skill too low)', win))
    simc = opened('miami')
    simc.run("COMBAT(true); USE_ONE(5001); USE_ONE(5001); SETCOUNT(5003, 0); FIRE('BAG_UPDATE_DELAYED'); TICK()")
    ps.append(panel(simc, 'In a fight', 'it opens, closes and clicks; the counts follow the bags, a used up scroll is greyed out', win))
    sp = opened('plain')
    ps.append(panel(sp, 'Plain look', 'the same list without the neon colours', win))
    long_ = build(style='miami', extra="ITEM(5301, 'Scroll of Polymorph: Wonderfully Long Named Creature of the Deep', { 'Classes: Mage' }); PUT(0, 8, 5301, 12)", saved="{ hideKinds = { polymorph = false } }")
    long_.run("SCLICK(MageScrollsButton); TICK()")
    ps.append(panel(long_, 'A very long name', 'the list grows to its limit, the name is cut short and never runs into the numbers'))
    img = sheet(ps)
    b1 = build(style='miami')
    b2 = build(style='miami', extra="DEFAULTBAGS(); CLEARBAGS(); PUT(0, 1, 5001, 3)")
    b3 = build(style='miami', extra="CLEARBAGS(); PUT(0, 5, 5101, 2)")
    b4 = build(style='plain')
    bo = opened('miami')
    row = button_row([('ready + to decipher', b1), ('ready only', b2), ('to decipher only', b3), ('Plain look', b4), ('list open (ring)', bo)])
    full = Image.new('RGB', (max(img.size[0], row.size[0]), img.size[1] + row.size[1]), (26, 30, 38))
    full.paste(img, (0, 0)); full.paste(row, (0, img.size[1]))
    full.save(path)
    print('saved', path, full.size, 'missing widget methods:', sim.missing())
