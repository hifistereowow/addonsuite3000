"""Draw the Warlock Stones button and its card in the simulation at different amounts of (hidden) mana and Soul Shards.

    python tools/ws_preview.py [output file]       (default /tmp/ws_preview.png)
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ws_sim import *
from PIL import Image, ImageDraw
import numpy as np

SCALE = 3


def window(sim):
    l, t, r, b = sim.run("return RECT(WarlockStonesButton.card.bg)")
    return (l - 14, t - 14, r + 14, b + 14)


def shot(sim, win=None):
    items, _ = sim.dump()
    return sim.render(win or window(sim), scale=SCALE, bg=(0.10, 0.13, 0.17), items=items)


def panel(sim, mana, caption, sub='', win=None, mx=4000):
    sim.run("SETMANA(%d)" % mana)
    cv = shot(sim, win)
    img = Image.fromarray(np.clip(cv * 255 + 0.5, 0, 255).astype(np.uint8))
    w, h = img.size
    out = Image.new('RGB', (w, h + 64), (26, 30, 38))
    out.paste(img, (0, 64))
    d = ImageDraw.Draw(out)
    d.text((8, 6), caption, font=font(15, True), fill=(235, 235, 235))
    d.text((8, 28), sub, font=font(12), fill=(160, 170, 185))
    d.text((8, 44), 'mana %d / %d' % (mana, mx), font=font(12), fill=(120, 190, 235))
    return out


def sheet(panels, cols=2):
    w = max(p.size[0] for p in panels)
    h = max(p.size[1] for p in panels)
    rows = (len(panels) + cols - 1) // cols
    out = Image.new('RGB', (w * cols, h * rows), (26, 30, 38))
    for i, p in enumerate(panels):
        out.paste(p, ((i % cols) * w, (i // cols) * h))
    return out


if __name__ == '__main__':
    path = sys.argv[1] if len(sys.argv) > 1 else '/tmp/ws_preview.png'
    ps = []
    sim = build()
    win = window(sim)
    ps.append(panel(sim, 2000, 'Mana pays for both', 'the Healthstone is ready; both together need nothing more', win))
    ps.append(panel(sim, 800, 'Healthstone too dear: Soulstone', 'the Healthstone is named as next, with what it still needs', win))
    ps.append(panel(sim, 120, 'No stone paid for', 'the cheapest (Soulstone) waits; the icon shows what is missing', win))
    ps.append(panel(sim, 4000, 'Full mana', 'both stones: OK', win))
    sim2 = build(world_extra="SHARDS = 0")
    ps.append(panel(sim2, 2000, 'No Soul Shard', 'NO SHARD: the mana is not the problem; the plate is red', win))
    sim3 = build(world_extra="SHARDS = 1")
    ps.append(panel(sim3, 2000, 'One Soul Shard, two stones', 'the plate is amber: one stone can be made', win))
    sim4 = build(world_extra="USABLE = 'none'")
    ps.append(panel(sim4, 400, 'The game gives no answer', 'the game fades the missing mana and a dark layer in', win))
    sim5 = build(world_extra="ALPHA_IGNORES_SECRET = true")
    ps.append(panel(sim5, 2000, 'The game ignores hidden fades', 'no chip that could lie: labels and marks on the bar only', win))
    sim6 = build(world_extra="MANA_MAX = 2000; MANA_NOW = 1000")
    sim6.run("FIRE('BAG_UPDATE_DELAYED'); TICK()")
    ps.append(panel(sim6, 1000, 'More than all the mana there is', 'OVER MAX instead of NEED; no gold mark', win, mx=2000))
    sim7 = build()
    sim7.run("ITEMS[9421] = 1; FIRE('BAG_UPDATE_DELAYED'); TICK()")
    ps.append(panel(sim7, 2000, 'One stone missing', 'a small card: no "All" row', window(sim7)))
    img = sheet(ps)
    img.save(path)
    print('saved', path, img.size, 'missing widget methods:', sim.missing())
