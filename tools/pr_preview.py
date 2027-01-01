"""Draw the Paladin Reagents window in the widget simulation in all three window styles.

    python tools/pr_preview.py [output folder]       (default /tmp)
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pr_sim import *


def paladin(style='firstclass', db='', extra=False):
    """a paladin at a vendor: both Symbols ticked, some in the bags (extra: nine more items added to the list, so that every row is used)"""
    sim = make(style, db)
    if extra:
        sim.run("ITEM(5173, 'Deathweed', 20); ITEM(2928, 'Dust of Decay', 20); ITEM(8924, 'Dust of Deterioration', 20); ITEM(2930, 'Essence of Pain', 20)")
        sim.run("ITEM(8923, 'Essence of Agony', 20); ITEM(3777, 'Lethargy Root', 20); ITEM(3372, 'Leaded Vial', 20); ITEM(8925, 'Crystal Vial', 20)")
        sim.run("for _, id in ipairs({ 2928, 2930, 3371, 3372, 3777, 5173, 8923, 8924, 8925 }) do PaladinReagents.AddItem(id) end")
    sim.run("local s = PaladinReagents.State(); s.on[21177] = true; s.on[17033] = true; PaladinReagents.SetMax(21177, 100); PaladinReagents.SetMax(17033, 5)")
    sim.run("GIVE(21177, 23); GIVE(17033, 2)")
    sim.run("PaladinReagents.Config().auto = false")
    sim.run("VENDOR(%s)" % PALADIN_VENDOR)
    sim.run("TICK()")
    return sim


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else '/tmp'
    for style, db, tag in (('firstclass', '', 'fc'), ('miami', '', 'miami'), ('firstclass', ', theme = false', 'plain')):
        sim = paladin(style, db)
        sim.run("PaladinReagents.Toggle()")
        sim.run("TICK()")
        items, ties = sim.dump()
        print(tag, 'window', [round(v) for v in window(sim)], 'items', len(items), 'ties', ties[:5], 'missing methods', sim.missing())
        save(sim.render(window(sim), items=items), '%s/pr_%s.png' % (out, tag))
    sim = paladin(extra=True)
    sim.run("PaladinReagents.Toggle()")
    sim.run("TICK()")
    items, ties = sim.dump()
    print('full list items', len(items), 'ties', ties[:5])
    save(sim.render(window(sim), items=items), '%s/pr_full.png' % out)
