"""Draw the Mage Reagents window in the widget simulation in all three window styles.

    python tools/mr_preview.py [output folder]       (default /tmp)
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mr_sim import *

ROGUE_VENDOR = ("{ { id = 5140, price = 25 }, { id = 5060, price = 1500 }, { id = 3371, price = 20, pack = 5 }, { id = 2589, price = 50 } }")


def rogue(style='firstclass', db=''):
    sim = make(style, db, cls=('Rogue', 'ROGUE'))
    sim.run("ITEM(5173, 'Deathweed', 20); ITEM(2928, 'Dust of Decay', 20); ITEM(8924, 'Dust of Deterioration', 20); ITEM(2930, 'Essence of Pain', 20)")
    sim.run("ITEM(8923, 'Essence of Agony', 20); ITEM(3777, 'Lethargy Root', 20); ITEM(3372, 'Leaded Vial', 20); ITEM(8925, 'Crystal Vial', 20)")
    sim.run("local s = MageReagents.State(); for _, id in ipairs({5140, 5060, 3371, 5173}) do s.on[id] = true end; MageReagents.SetMax(5140, 60); MageReagents.SetMax(3371, 40)")
    sim.run("GIVE(5140, 23); GIVE(3371, 12)")
    sim.run("MageReagents.Config().auto = false")
    sim.run("VENDOR(%s)" % ROGUE_VENDOR)
    sim.run("TICK()")
    return sim


def hunter(style='firstclass', db=''):
    sim = make(style, db, cls=('Hunter', 'HUNTER'))
    sim.run("ITEM(2515, 'Sharp Arrow', 200); ITEM(3030, 'Razor Arrow', 200); ITEM(11285, 'Jagged Arrow', 200); ITEM(2516, 'Light Shot', 200)")
    sim.run("ITEM(2519, 'Heavy Shot', 200); ITEM(3033, 'Solid Shot', 200); ITEM(11284, 'Accurate Slugs', 200)")
    sim.run("SETBAGS({16, 6}, {0, 1}); FAMILY[2512] = 1; FAMILY[2515] = 1; FAMILY[3030] = 1; FAMILY[11285] = 1; GIVE(3030, 340)")
    sim.run("local s = MageReagents.State(); s.on[3030] = true; MageReagents.SetMax(3030, 1000); s.on[11285] = true; MageReagents.SetMax(11285, 400)")
    sim.run("MageReagents.Config().auto = false")
    sim.run("VENDOR(%s)" % "{ { id = 3030, price = 300, pack = 200 }, { id = 11285, price = 1000, pack = 200 }, { id = 2589, price = 50 } }")
    sim.run("TICK()")
    return sim


def warrior(style='firstclass', db=''):
    sim = make(style, db, cls=('Warrior', 'WARRIOR'))
    sim.run("TICK()")
    return sim


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else '/tmp'
    for style, db, tag in (('firstclass', '', 'fc'), ('miami', '', 'miami'), ('firstclass', ', theme = false', 'plain')):
        sim = rogue(style, db)
        sim.run("MageReagents.Toggle()")
        sim.run("TICK()")
        items, ties = sim.dump()
        print(tag, 'window', [round(v) for v in window(sim)], 'items', len(items), 'ties', ties[:5], 'missing methods', sim.missing())
        save(sim.render(window(sim), items=items), '%s/mr_%s.png' % (out, tag))
    for name, fn in (('hunter', hunter), ('warrior', warrior)):
        sim = fn()
        sim.run("MageReagents.Toggle()")
        sim.run("TICK()")
        items, ties = sim.dump()
        print(name, 'items', len(items), 'ties', ties[:5])
        save(sim.render(window(sim), items=items), '%s/mr_%s.png' % (out, name))
