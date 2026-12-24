"""Draw the Mage Library window in the widget simulation (13 books handed in, one in the bags) in all three window styles.

    python tools/ml_preview.py [output folder]       (default /tmp)
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ml_sim import *

HANDED = ["Defensive Magics 101", "Everyday Etiquette", "Mummies: A Guide to the Unsavory Undead", "Baxtan: On Destructive Magics",
          "Conjurer's Codex", "Nar'thalas Almanac, Vol. 74", "Demons and You", "Crimes Against Anatomy", "Archmage Theocritus' Research Journal",
          "Goaz Scrolls", "Bewitchments and Glamours", "Rumi of Gnomeregan: The Collected Works", "Fury of the Land"]


def make(style='firstclass', db='', handed=HANDED, bags=(), level=60, faction='Alliance'):
    sim = build(style=style, db=db, faction=faction, level=level, filler=40)
    book_quests(sim, handed)
    for k, (item, name) in enumerate(bags):
        sim.run("BAGS[0][%d] = { %d, %s }" % (k + 1, item, lua_str(name)))
    load_lib(sim)
    sim.run("TICK(); ANSWER(true); TICK()")
    return sim


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else '/tmp'
    for style, db, tag in (('firstclass', '', 'fc'), ('miami', '', 'miami'), ('firstclass', ', theme = false', 'plain')):
        sim = make(style, db, bags=[(228140, 'Scourge: Undead Menace or Misunderstood?')])
        sim.run("MageLibrary.Toggle()")
        sim.run("TICK()")
        items, ties = sim.dump()
        print(tag, 'window', [round(v) for v in window(sim)], 'items', len(items), 'ties', ties[:5], 'missing methods', sim.missing())
        save(sim.render(window(sim), items=items), '%s/ml_%s.png' % (out, tag))
