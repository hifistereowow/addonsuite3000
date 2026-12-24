"""Draw the Mage Portals windows in the widget simulation in all three window styles.

    python tools/mp_preview.py [output folder]       (default /tmp)
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mp_sim import *


def lua_str(t):
    return '"' + t.replace('\\', '\\\\').replace('"', '\\"') + '"'


def scene(style='firstclass', db='', horde=False):
    """a busy afternoon in the capital: nine made-up players in every state the list knows"""
    sim = make(style, db)
    sim.run("ZONE = 'Stormwind City'; GUIDCLASS['G1'] = 'PRIEST'; GUIDCLASS['G2'] = 'WARRIOR'; GUIDCLASS['G3'] = 'ROGUE'; GUIDCLASS['G4'] = 'PALADIN'; GUIDCLASS['G5'] = 'HUNTER'; GUIDCLASS['G6'] = 'DRUID'; GUIDCLASS['G7'] = 'WARLOCK'; GUIDCLASS['G8'] = 'MAGE'; GUIDCLASS['G9'] = 'SHAMAN'")
    sim.run("KNOWN[11419] = nil; MagePortals.ScanSpells()")
    sim.run("local m = MagePortals; m.OnCast(10059); m.OnCast(10059); m.OnCast(11416)")          # a few portals cast earlier today
    lines = [
        ("Aldric", "WTB port to IF pls, will tip 5g", "Trade - City", "G1"),
        ("Brynn", "LF mage port IF? 3g", "General - Stormwind City", "G2"),
        ("Corvin", "any mage port to Ironforge?", "Services - City", "G3"),
        ("Dara", "need a port to SW", "Trade - City", "G4"),
        ("Edda", "port to ironforge please, 8g", "Trade - City", "G5"),
        ("Fenn", "any FREE port to IF?", "Trade - City", "G6"),
        ("Garrick", "lf port IF", "General - Stormwind City", "G7"),
        ("Hana", "need a mage port", "Trade - City", "G8"),
        ("Ivo", "SW to IF port?", "Trade - City", "G9"),
    ]
    sim.run("ZONE = 'Elwynn Forest'")          # (standing outside the capitals, so every request is shown)
    for name, text, chan, g in lines:
        sim.run("SAYC(%s, %s, %s, %s); ADVANCE(7)" % (lua_str(text), lua_str(name), lua_str(chan), lua_str(g)))
    sim.run("MagePortals.SetPrice('IF', 40000); MagePortals.SetPrice('SW', 30000)")
    sim.run("local m = MagePortals.ByKey(); MagePortals.Quote(m['aldric']); MagePortals.Quote(m['corvin']); MagePortals.Quote(m['garrick'])")
    sim.run("SAYX('CHAT_MSG_WHISPER', 'ok, is 4g fine?', 'Corvin', 'G3')")
    sim.run("PARTY = { 'Aldric' }; FIRE('GROUP_ROSTER_UPDATE'); ADVANCE(4)")
    sim.run("MagePortals.Quote(MagePortals.ByKey()['brynn'])")
    sim.run("MagePortals.Quote(MagePortals.ByKey()['edda'])")
    sim.run("TRADE_PARTNER = 'Edda'; TRADE_MONEY = 40000; FIRE('TRADE_SHOW'); FIRE('TRADE_ACCEPT_UPDATE', 1, 1); FIRE('UI_INFO_MESSAGE', 0, ERR_TRADE_COMPLETE); FIRE('TRADE_CLOSED')")
    sim.run("TRADE_PARTNER = 'Garrick'; TRADE_MONEY = 25000; FIRE('TRADE_SHOW'); FIRE('TRADE_ACCEPT_UPDATE', 1, 1); FIRE('UI_INFO_MESSAGE', 0, ERR_TRADE_COMPLETE); FIRE('TRADE_CLOSED')")
    # other mages' adverts
    for who, price in (('Ada', '4g'), ('Bo', '5g'), ('Cy', '6g')):
        sim.run("SAYC('WTS portals IF %s pst', %s, 'Trade - City', 'Z-%s')" % (price, lua_str(who), who))
    sim.run("SAYC('WTS portals SW 3g pst', 'Ada', 'Trade - City', 'Z-Ada')")
    sim.run("ADVANCE(20); SLASH = SlashCmdList['MAGEPORTALS']")
    sim.run("ADVANCE(5)")
    sim.run("TICK(8)")
    return sim


def shots(sim, out, tag):
    res = []
    sim.run("MagePortals.ToggleWindow()")
    for view in ('req', 'price', 'msg', 'stats'):
        sim.run("MagePortals.UI().SetView(%r)" % view)
        sim.run("TICK(4)")
        items, ties = sim.dump()
        print(tag, view, 'window', [round(v) for v in window(sim)], 'items', len(items), 'ties', ties[:4], 'missing', {k: v for k, v in sim.missing().items() if k not in ('SetJustifyH', 'SetTextInsets', 'SetAutoFocus', 'SetTextColor', 'SetFont', 'SetMaxLetters')})
        save(sim.render(window(sim), items=items), '%s/mp_%s_%s.png' % (out, tag, view))
        res.append(view)
    return res


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else '/tmp'
    for style, db, tag in (('firstclass', '', 'fc'), ('miami', '', 'miami'), ('firstclass', ', theme = false', 'plain')):
        sim = scene(style, db)
        shots(sim, out, tag)
    # the small queue (drawn alone)
    sim = scene('miami')
    sim.run("MagePortals.RefreshQueue()"); sim.run("TICK(4)")
    q = window(sim, 'MagePortalsQueue')
    items, ties = sim.dump()
    save(sim.render(q, scale=3, items=items), '%s/mp_queue.png' % out)
    print('queue', [round(v) for v in q])
