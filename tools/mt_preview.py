"""Draw the Mage Trade buttons and the list that opens beside them in the simulation (the list open, a type picked, food, one type only, empty bags,
the buttons on the left side of the trade window).

    python tools/mt_preview.py [output file]       (default /tmp/mt_preview.png)
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mt_sim import *
from PIL import Image, ImageDraw
import numpy as np

SCALE = 2


def shot(sim, win):
    sim.run("DRAW_BACKDROPS = true")
    items, _ = sim.dump()
    return sim.render(win, scale=SCALE, bg=(0.10, 0.13, 0.17), items=items)


def panel(sim, caption, sub=''):
    l, t, r, b = rect(sim, 'TradeFrame')
    bl, bt, br, bb = rect(sim, 'MageTradeBar')
    win = (min(l, bl) + 140, bt - 40, br + 280, bb + 60) if sim.run("return MageTradeDB and MageTradeDB.side") != 'left' else (bl - 300, bt - 40, r - 120, bb + 60)
    cv = shot(sim, win)
    img = Image.fromarray(np.clip(cv * 255 + 0.5, 0, 255).astype(np.uint8))
    w, h = img.size
    out = Image.new('RGB', (w, h + 50), (26, 30, 38))
    out.paste(img, (0, 50))
    d = ImageDraw.Draw(out)
    d.text((8, 6), caption, font=font(15, True), fill=(235, 235, 235))
    d.text((8, 28), sub, font=font(12), fill=(160, 170, 185))
    return out


def sheet(panels, cols=2):
    w = max(p.size[0] for p in panels)
    h = max(p.size[1] for p in panels)
    rowsn = (len(panels) + cols - 1) // cols
    out = Image.new('RGB', (w * cols, h * rowsn), (26, 30, 38))
    for i, p in enumerate(panels):
        out.paste(p, ((i % cols) * w, (i // cols) * h))
    return out


if __name__ == '__main__':
    path = sys.argv[1] if len(sys.argv) > 1 else '/tmp/mt_preview.png'
    ps = []
    sim = build()
    open_trade(sim)
    hover(sim, 'water')
    ps.append(panel(sim, 'Hover the water button', 'the list opens to the right: the best water is ticked'))
    hover(sim, 'row water 2')
    ps.append(panel(sim, 'The mouse on the second line', 'the line is lit and the item tooltip would show'))
    sim.run("CLICKROW(MENU('water').rows[2])")
    hover(sim, 'nothing'); sim.run("TICK()")
    ps.append(panel(sim, 'Left-click on the second line', 'the list closes and the button holds that water ("Water 2/3")'))
    hover(sim, 'food')
    ps.append(panel(sim, 'Hover the food button', 'its own list; the water pick stays'))
    sim2 = build(bags="{ {5350,20}, {5349,20} }")
    open_trade(sim2)
    hover(sim2, 'water')
    ps.append(panel(sim2, 'One type of water only', 'a list with one line, ticked'))
    sim3 = build(bags="{ {5349,20} }")
    open_trade(sim3)
    hover(sim3, 'water')
    ps.append(panel(sim3, 'No water in the bags', 'the button is grey and no list opens'))
    sim4 = build(saved="{ side = 'left' }")
    open_trade(sim4)
    hover(sim4, 'water')
    ps.append(panel(sim4, 'Buttons on the left of the trade window', 'the list opens to the left, away from the trade'))
    sim5 = build(bags="{ {5350,20}, {2288,20}, {2136,20}, {3772,20}, {8077,20}, {8078,20}, {8079,20}, {90001,20} }")
    open_trade(sim5)
    hover(sim5, 'water')
    ps.append(panel(sim5, 'Eight types of water', 'the longest list; each line shows the level it needs'))
    sim6 = build(bags="{ {5350,20}, {90004,20}, {90005,20} }", world_extra="UNCACHED[90004] = true")
    open_trade(sim6)
    hover(sim6, 'water')
    ps.append(panel(sim6, 'A level the game has not told us yet', 'no level on that line (the game was asked); a water that needs none shows none'))
    sim6.run("LOADED(90004)")
    ps.append(panel(sim6, '... and then the game answers', 'the line gets its level when the data arrives'))
    img = sheet(ps)
    img.save(path)
    print('saved', path, img.size, 'missing widget methods:', sim.missing())
