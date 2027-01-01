"""Paladin Reagents in the widget simulation: the same made-up world as mr_sim.py (items, bags, purse, a vendor that can be opened,
chat), with the files of the Paladin Reagents addon loaded. Shared by tests_paladinreagents.py.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mr_sim import *                       # (the world: STUBS, build, BUNDLE, ...)

# a vendor that sells both Symbols (prices in copper per purchase) and something else
PALADIN_VENDOR = "{ { id = 21177, price = 1000 }, { id = 17033, price = 20000 }, { id = 2589, price = 50 } }"


def load_reg(sim, saved='', old=''):
    """Paladin Reagents' saved variables (saved) and, if wanted, the saved variables of Mage Reagents (old), then the files, then the login"""
    sim.run("PaladinReagentsDB = %s" % (saved or "nil"))
    sim.run("MageReagentsDB = %s" % (old or "nil"))
    sim.load(ROOT + '/PaladinReagents/PaladinReagentsData.lua')
    sim.load(ROOT + '/PaladinReagents/PaladinReagents.lua')
    sim.run("FIRE('PLAYER_LOGIN')")
    sim.run("SHOWHIDE_EVENTS = true")                 # (from here on, showing a window runs its OnShow, like the game)


def window(sim):
    l, t, r, b = sim.run("local l,t,r,b = RECT(PaladinReagentsFrame); return {l,t,r,b}").values()
    return (l, t, r, b)


def make(style='firstclass', db='', cls=('Paladin', 'PALADIN'), saved='', old=''):
    sim = build(style, db, cls)
    load_reg(sim, saved, old)
    sim.run("TICK()")
    return sim
