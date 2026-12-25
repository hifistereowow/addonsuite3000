"""Draw the Mana Gems button in the simulation at different amounts of (hidden) mana.

    python tools/gems_preview.py [output file]       (default /tmp/gems_preview.png)
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gems_sim import *
from PIL import Image, ImageDraw
import numpy as np

SCALE = 3


def window(sim):
    l, t, r, b = sim.run("return RECT(MageGemsButton)")
    return (l - 62, t - 22, r + 62, b + 66)


def shot(sim):
    items, _ = sim.dump()
    return sim.render(window(sim), scale=SCALE, bg=(0.10, 0.13, 0.17), items=items)


def panel(sim, mana, caption, sub=''):
    sim.run("SETMANA(%d)" % mana)
    cv = shot(sim)
    img = Image.fromarray(np.clip(cv * 255 + 0.5, 0, 255).astype(np.uint8))
    w, h = img.size
    out = Image.new('RGB', (w, h + 64), (26, 30, 38))
    out.paste(img, (0, 64))
    d = ImageDraw.Draw(out)
    d.text((8, 6), caption, font=font(15, True), fill=(235, 235, 235))
    d.text((8, 28), sub, font=font(12), fill=(160, 170, 185))
    d.text((8, 44), 'mana %d / 4000' % mana, font=font(12), fill=(120, 190, 235))
    return out


def sheet(panels, cols=3):
    w, h = panels[0].size
    rows = (len(panels) + cols - 1) // cols
    out = Image.new('RGB', (w * cols, h * rows), (26, 30, 38))
    for i, p in enumerate(panels):
        out.paste(p, ((i % cols) * w, (i // cols) * h))
    return out


if __name__ == '__main__':
    path = sys.argv[1] if len(sys.argv) > 1 else '/tmp/gems_preview.png'
    ps = []
    sim = build()
    ps.append(panel(sim, 2000, 'Mana pays for Ruby', 'best missing gem, ready'))
    ps.append(panel(sim, 750, 'Ruby too dear: Citrine', 'next gem up is named'))
    ps.append(panel(sim, 560, 'Jade', 'Citrine is the next one up'))
    ps.append(panel(sim, 120, 'No gem paid for', 'the cheapest (Agate) waits'))
    ps.append(panel(sim, 4000, 'Full mana', 'all gems: ok'))
    sim2 = build(world_extra="USABLE = 'none'")
    ps.append(panel(sim2, 400, 'The game gives no answer', 'curves fade the missing mana in'))
    img = sheet(ps)
    img.save(path)
    print('saved', path, img.size, 'missing widget methods:', {k: v for k, v in sim.missing().items() if k not in ('SetStatusBarTexture', 'SetStatusBarColor')})
