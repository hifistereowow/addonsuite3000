"""The pictures of the addons' windows for the gallery.  Every function builds the real addon in the widget simulation (the *_sim.py files)
and draws what it shows, with the gallery icons (gallery_icons.py) and at a high resolution; it returns float RGB arrays (height x width x 3).
Made-up players, items and numbers only.

    python tools/gallery_scenes.py [folder]       draws every scene into the folder (default /tmp/gallery_scenes)
"""
import os, sys, json, re, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from wowsim import Sim, ROOT, tolua
import gallery_icons as gi

TINT = (0.035, 0.015, 0.10)                       # the colour of the glass panels the small widgets are drawn on
VERSIONS = json.load(open(ROOT + '/versions.json'))['addons']


def draw(sim, win, scale=2, bg=TINT, items=None):
    items = items if items is not None else sim.dump()[0]
    return sim.render(win, scale=scale, bg=bg, items=items)


def rect(sim, expr):
    l, t, r, b = sim.run("local l, t, r, b = RECT(%s); return { l, t, r, b }" % expr).values()
    return (l, t, r, b)


def pad(win, p):
    return (win[0] - p, win[1] - p, win[2] + p, win[3] + p)


# ------------------------------------------------------------------------------------------------------------------ the hub
FAKES = [("DungeonUpgrades", "Dungeon Upgrades", "INV_Misc_Spyglass_03", "Finds real upgrades for your character in the loot of every dungeon and raid."),
         ("MageCamera", "Camera Distance", "INV_Misc_Eye_01", "Sets how far the camera can zoom out, with presets and smart zoom."),
         ("MageGems", "Mana Gems", "INV_Misc_Gem_Variety_02", "One button conjures the best mana gem you are missing."),
         ("MageIntel", "Intellect Buffs", "Spell_Holy_MagicalSentry", "Shows who is missing Arcane Intellect, with a one-click buff button."),
         ("MageLibrary", "Mage Library", "INV_Misc_Book_09", "A bookcase of the 40 library books."),
         ("MagePortals", "Mage Portals", "Spell_Arcane_PortalStormWind", "Lists who asks for a portal and whispers your price."),
         ("MageReagents", "Mage Reagents", "INV_Misc_Dust_02", "Buys your reagents at any vendor."),
         ("MageScrolls", "Mage Scrolls", "INV_Scroll_03", "Lists and uses the mage scrolls in your bags."),
         ("MageSheepFocus", "Sheep Focus", "Spell_Nature_Polymorph", "One key: focus, Polymorph, return to your target."),
         ("MageTrade", "Trade Food and Water", "INV_Misc_Food_73CinnamonRoll", "Food and water buttons next to the trade window."),
         ("MageWand", "Wand Right-Click", "INV_Wand_07", "Right-click a monster to target it and start your wand."),
         ("PaladinSeals", "Paladin Seals", "Ability_ThunderBolt", "A seal ring, Holy Shield or Vengeance gauge and a swing timer."),
         ("WarlockDrain", "Warlock Drain", "Spell_Shadow_LifeDrain02", "One button for Drain Life, Drain Soul and Health Funnel."),
         ("WarlockStones", "Warlock Stones", "INV_Stone_04", "One button creates your Healthstone and Soulstone.")]
STYLES = {'firstclass': ('firstclass', ''), 'miami': ('miami', ''), 'plain': ('firstclass', ', theme = false')}


def add_fakes(sim, real=()):
    """the other addons of the suite in the list on the left (title, icon and version are the real ones), in the order of their folders"""
    for id_, title, icon, notes in FAKES:
        if id_ in real:
            continue
        sim.run('MageSuite.Register("%s", { title = "%s", shortTitle = "%s", icon = "Interface\\\\Icons\\\\%s", version = "%s", notes = "%s", options = {} })'
                % (id_, title, title, icon, VERSIONS[id_], notes))
    sim.run("""local want = { %s }; local o = MageSuite.order; local have = {}
      for _, id in ipairs(o) do have[id] = true end
      for i = #o, 1, -1 do o[i] = nil end
      for _, id in ipairs(want) do if have[id] then o[#o + 1] = id end end
      for id in pairs(have) do local seen = false; for _, w in ipairs(want) do if w == id then seen = true end end; if not seen then o[#o + 1] = id end end"""
            % ', '.join('"%s"' % f[0] for f in FAKES))
    sim.run("for id, d in pairs(MageSuite.registry) do if %s[id] then d.version = %s[id] end end" % ('VERS', 'VERS'))


def set_versions(sim):
    sim.run("VERS = {}")
    for k, v in VERSIONS.items():
        sim.run("VERS['%s'] = '%s'" % (k, v))


def hub(style='firstclass', page='MageIntel', scroll=0, scale=2):
    """the suite window with every addon in the list and the page of Intellect Buffs (its real options) or the suite's own settings"""
    import mi_preview as mi
    st, db = STYLES[style]
    sim = mi.build(st, db=db)
    gi.patch(sim)
    set_versions(sim)
    add_fakes(sim, ('MageIntel',))
    sim.run("if MageIntelFrame then MageIntelFrame:Hide() end")
    sim.run("MageSuite.Open('%s')" % page)
    if style == 'firstclass' and style_key(style) == 'firstclass':
        sim.run("MageSuite.FirstClass.ui.Animate(0)")
    else:
        sim.run("DRAW_BACKDROPS = true")
        # the Miami sun is a round texture (a mask the simulation cannot do): left out, the window is drawn without it
        sim.run("""for _, r in ipairs(MageSuiteFrame._regions or {}) do
          if r.GetWidth and r.GetHeight and r:GetWidth() > 200 and r:GetWidth() == r:GetHeight() then r:Hide() end end""")
    for _ in range(scroll):
        sim.run("MageSuiteFrame._scripts.OnMouseWheel(MageSuiteFrame, -1)")
    sim.run("if MageIntelFrame then MageIntelFrame:Hide() end")
    return draw(sim, rect(sim, 'MageSuiteFrame'), scale, bg=(0.05, 0.02, 0.12))


def style_key(style):
    return 'plain' if style == 'plain' else style


def hub_page(real_sim_builder, page, scroll=0, scale=2, real=(), extra=None, style='firstclass'):
    # (the addon's own small windows are hidden: only the suite window is drawn)
    """the suite window on the page of an addon that is loaded for real (a builder gives the simulation)"""
    sim = real_sim_builder()
    gi.patch(sim)
    set_versions(sim)
    add_fakes(sim, real)
    if extra:
        sim.run(extra)
    sim.run("MageSuite.Open('%s')" % page)
    sim.run("MageSuite.FirstClass.ui.Animate(0)")
    sim.run("for _, n in ipairs({ 'MageIntelFrame', 'MageWandButton' }) do if _G[n] and _G[n].Hide then _G[n]:Hide() end end")
    for _ in range(scroll):
        sim.run("MageSuiteFrame._scripts.OnMouseWheel(MageSuiteFrame, -1)")
    return draw(sim, rect(sim, 'MageSuiteFrame'), scale, bg=(0.05, 0.02, 0.12))


# ------------------------------------------------------------------------------------------------------------------ Dungeon Upgrades
NOUNS_BY_SLOT = {
    'INVTYPE_HEAD': ["Circlet", "Helm", "Cowl", "Crown", "Coif", "Hood"], 'INVTYPE_SHOULDER': ["Mantle", "Pauldrons", "Spaulders", "Shoulderpads", "Epaulets"],
    'INVTYPE_WRIST': ["Bracers", "Cuffs", "Wristwraps", "Armguards"], 'INVTYPE_WAIST': ["Girdle", "Sash", "Cord", "Belt", "Waistband"],
    'INVTYPE_FINGER': ["Ring", "Band", "Signet", "Loop"], 'INVTYPE_2HWEAPON': ["Staff", "Greatstaff", "Warstaff", "Crook"],
    'INVTYPE_NECK': ["Pendant", "Amulet", "Choker", "Locket"], 'INVTYPE_CLOAK': ["Cloak", "Drape", "Shroud", "Cape"],
    'INVTYPE_HAND': ["Gloves", "Gauntlets", "Mitts", "Handwraps"], 'INVTYPE_LEGS': ["Leggings", "Pants", "Legwraps", "Kilt"],
    'INVTYPE_FEET': ["Sandals", "Boots", "Slippers", "Treads"], 'INVTYPE_RANGEDRIGHT': ["Wand", "Scepter", "Baton", "Rod"],
    'INVTYPE_TRINKET': ["Idol", "Orb", "Talisman", "Charm", "Totem"], 'INVTYPE_WEAPON': ["Dagger", "Mace", "Blade", "Hammer"],
    'INVTYPE_CHEST': ["Robe", "Vestments", "Tunic", "Raiments"],
}
SUFFIXES = ["of the Arcane Flame", "of Whispers", "of the Moon", "of Dawn", "of Embers", "of the Deep", "of Quiet Thought", "of the Frost Weaver",
            "of Prophecy", "of the Old Mage", "of Shifting Sands", "of the Sun", "of Sparks", "of the Wind", "of the Silent Tide"]


def du_stubs():
    import du_preview as du
    s = du.STUBS
    lua_names = ('local BYLOC = {\n' + ',\n'.join('  %s = { %s }' % (k, ', '.join('"%s"' % n for n in v)) for k, v in NOUNS_BY_SLOT.items()) + '\n}\n'
                 + 'local SUFFIX = { %s }\n' % ', '.join('"%s"' % x for x in SUFFIXES)
                 + 'local function title(loc, id) local n = BYLOC[loc]; if not n then return "Worn Item" end return n[id % #n + 1] .. " " .. SUFFIX[(id * 7 + math.floor(id / 5)) % #SUFFIX + 1] end\n')
    lua_names += ('local function ICO(id, loc) return "Interface\\\\Icons\\\\SLOT_" .. loc:sub(9) .. "_" .. math.floor(((id * 40503 + 12345) % 65521) / 10921) end\n')     # (a number from 0 to 5 that is mixed up by the item number)
    s = s.replace('local function fake(id)', lua_names + 'local function fake(id)', 1)
    s = s.replace('name = NAMES[id % #NAMES + 1]', 'name = title(loc, id)')
    s = s.replace('ilvl = 12, req = 1, loc = "INVTYPE_HEAD", cid = 4, sid = 1, q = 1, stats = { ITEM_MOD_INTELLECT_SHORT = 2, ITEM_MOD_STAMINA_SHORT = 3 }',
                  'ilvl = 30, req = 24, loc = "INVTYPE_HEAD", cid = 4, sid = 1, q = 2, stats = { ITEM_MOD_INTELLECT_SHORT = 11, ITEM_MOD_STAMINA_SHORT = 9, ITEM_MOD_SPELL_POWER_SHORT = 14 }')
    # (an icon per item: the slot and a number from 0 to 5 that is mixed up by the item, so the list shows different pieces; gallery_icons turns SLOT_HEAD_2 into an icon of the game)
    s = s.replace('1, d.loc, 134400, 100, d.cid, d.sid', '1, d.loc, ICO(id, d.loc), 100, d.cid, d.sid')
    s = s.replace('return id, "Armor", "Cloth", d.loc, 134400, d.cid, d.sid', 'return id, "Armor", "Cloth", d.loc, ICO(id, d.loc), d.cid, d.sid')
    s = s.replace('GetItemIconByID = function() return "Interface\\\\Icons\\\\INV_Misc_QuestionMark" end',
                  'GetItemIconByID = function(id) return ICO(id, fake(id).loc) end')
    return s


def du(style='firstclass', scale=2):
    import du_preview as du_
    old = du_.STUBS
    du_.STUBS = du_stubs()
    try:
        sim = du_.build(style)
    finally:
        du_.STUBS = old
    gi.patch(sim)
    du_.show(sim)
    sim.run("MageSuite.FirstClass.duUI.Animate(0)") if style == 'firstclass' else None
    return draw(sim, du_.window(sim), scale, bg=(0.05, 0.02, 0.12))


# ------------------------------------------------------------------------------------------------------------------ Mana Gems and Warlock Stones
def gem_card(mana, world_extra='', scale=3, build_extra=None, mx=4000):
    import gems_sim as gs
    sim = gs.build(world_extra=world_extra)
    gi.patch(sim)
    if build_extra:
        sim.run(build_extra)
    sim.run("SETMANA(%d)" % mana)
    l, t, r, b = sim.run("return RECT(MageGemsButton.card.bg)")
    return draw(sim, (l - 14, t - 14, r + 14, b + 14), scale)


def stone_card(mana, world_extra='', scale=3, build_extra=None):
    import ws_sim as ws
    sim = ws.build(world_extra=world_extra)
    gi.patch(sim)
    if build_extra:
        sim.run(build_extra)
    sim.run("SETMANA(%d)" % mana)
    l, t, r, b = sim.run("return RECT(WarlockStonesButton.card.bg)")
    return draw(sim, (l - 14, t - 14, r + 14, b + 14), scale)


# ------------------------------------------------------------------------------------------------------------------ Intellect Buffs
def intel(members=None, style='firstclass', scale=3, raid=False):
    import mi_preview as mi
    sim = mi.build(style, members=members)
    gi.patch(sim)
    if style == 'firstclass':
        sim.run("MageSuite.FirstClass.miUI.Animate(0)")
    return draw(sim, mi.window(sim), scale, bg=(0.05, 0.02, 0.12))


# ------------------------------------------------------------------------------------------------------------------ Mage Library
def library(style='firstclass', scale=2):
    import ml_preview as ml
    sim = ml.make(style, bags=[(228140, 'Scourge: Undead Menace or Misunderstood?')])
    gi.patch(sim)
    sim.run('C_Item.GetItemIconByID = function(id) return "Interface\\\\Icons\\\\item" .. id end')        # (every reward has its own icon: gallery_icons knows them by number)
    sim.run("MageLibrary.Toggle()"); sim.run("TICK()")
    return draw(sim, ml.window(sim), scale, bg=(0.05, 0.02, 0.12))


# ------------------------------------------------------------------------------------------------------------------ Mage Reagents
def reagents(style='firstclass', scale=2):
    import mr_sim as mr
    sim = mr.make(style, cls=('Mage', 'MAGE'))
    gi.patch(sim)
    sim.run('C_Item.GetItemIconByID = function(id) return "Interface\\\\Icons\\\\item" .. id end')        # (each reagent has its own icon: gallery_icons knows them by number)
    sim.run("ITEM(17020, 'Arcane Powder', 20); ITEM(17031, 'Rune of Teleportation', 20); ITEM(17032, 'Rune of Portals', 20)")
    sim.run("local s = MageReagents.State(); for _, id in ipairs({17020, 17031, 17032}) do s.on[id] = true end; MageReagents.SetMax(17020, 60); MageReagents.SetMax(17031, 20); MageReagents.SetMax(17032, 20)")
    sim.run("GIVE(17020, 23); GIVE(17031, 6); GIVE(17032, 12)")
    sim.run("MageReagents.Config().auto = false")
    sim.run("VENDOR({ { id = 17020, price = 100 }, { id = 17031, price = 3000 }, { id = 17032, price = 5000 }, { id = 2589, price = 50 } })")
    sim.run("TICK()")
    sim.run("MageReagents.Toggle()"); sim.run("TICK()")
    return draw(sim, mr.window(sim), scale, bg=(0.05, 0.02, 0.12))


# ------------------------------------------------------------------------------------------------------------------ Mage Portals
def portals(style='firstclass', view='req', scale=2):
    import mp_preview as mp
    import mp_sim
    sim = mp.scene(style)
    gi.patch(sim)
    sim.run("MagePortals.ToggleWindow()")
    sim.run("MagePortals.UI().SetView(%r)" % view)
    sim.run("TICK(4)")
    main = draw(sim, mp_sim.window(sim), scale, bg=(0.05, 0.02, 0.12))
    sim2 = mp.scene('miami')
    gi.patch(sim2)
    sim2.run("MagePortals.RefreshQueue()"); sim2.run("TICK(4)")
    q = mp_sim.window(sim2, 'MagePortalsQueue')
    queue = draw(sim2, q, 3, bg=(0.05, 0.02, 0.12))
    return main, queue


# ------------------------------------------------------------------------------------------------------------------ Mage Trade
def trade(kind='water', bags=None, scale=3, left=False):
    """the water or food button with the list that opens beside it when you hover it"""
    import mt_sim as mt
    kw = {}
    if bags:
        kw['bags'] = bags
    if left:
        kw['saved'] = "{ side = 'left' }"
    sim = mt.build(**kw)
    gi.patch(sim)
    mt.open_trade(sim)
    mt.hover(sim, kind)
    sim.run("DRAW_BACKDROPS = true")
    items = sim.dump()[0]
    items = [i for i in items if i['r'] > i['l']]
    l = min(i['l'] for i in items); t = min(i['t'] for i in items); r = max(i['r'] for i in items); b = max(i['b'] for i in items)
    return draw(sim, (l - 24, t - 24, r + 24, b + 30), scale, bg=TINT, items=items)


# ------------------------------------------------------------------------------------------------------------------ Mage Scrolls
def scrolls(opened=True, style='miami', scale=2.5, extra=''):
    import ms_sim as ms
    sim = ms.build(style=style, extra=extra)
    gi.patch(sim)
    if opened:
        sim.run("SCLICK(MageScrollsButton); TICK()")
    sim.run("DRAW_BACKDROPS = true")
    l, t, r, b = sim.run("return RECT(MageScrollsFrame)")
    bl, bt, br, bb = sim.run("return RECT(MageScrollsButton)")
    win = (min(l, bl) - 16, min(t, bt) - 16, max(r, br) + 16, max(b, bb) + 16)
    return draw(sim, win, scale)


# ------------------------------------------------------------------------------------------------------------------ Sheep Focus
def sheep_world():
    src = open(HERE + '/tests_switch.py', encoding='utf-8').read()
    return re.search(r"SHEEP_WORLD = r'''(.*?)'''", src, re.S).group(1)


def sheep(seconds=31, name='Mangy Wolf', variant=None):
    """a polymorph that is on the target: the icon with its sweep and the seconds left"""
    import sw_sim
    sim = sw_sim.build()
    gi.patch(sim)
    sim.run(sheep_world())
    sim.run("MageSheepFocusDB = nil")
    sim.load(ROOT + '/MageSheepFocus/MageSheepFocus.lua')
    sim.run("FIRE('PLAYER_LOGIN'); TICK()")
    sim.run("function UnitName(u) if u == 'focus' then return '%s' end return 'Testchar' end" % name)
    tex = "Interface\\\\Icons\\\\Spell_Nature_Polymorph"
    sim.run("""C_UnitAuras.GetAuraDataByIndex = function(u, i, f)
        if u == 'focus' and i == 1 then return { spellId = 118, name = 'Polymorph', duration = 50, expirationTime = GetTime() + SHEEP_LEFT, icon = '%s' } end end
      SHEEP_LEFT = 50""" % tex)
    sim.run("FIRE('UNIT_SPELLCAST_SUCCEEDED', 'player', 'guid', 118)")
    sim.run("TICK(2)")
    sim.run("FIRE('UNIT_AURA', 'focus')")
    for _ in range(int(50 - seconds)):
        sim.run("NOW = NOW + 1; SHEEP_LEFT = SHEEP_LEFT - 1; TICKERS_RUN(); for i = LIB_N0 + 1, #ALL do local f = ALL[i]; if f._scripts and f._scripts.OnUpdate then f._scripts.OnUpdate(f, 1) end end")
    sim.run("DRAW_BACKDROPS = true")
    return sim


def sheep_picture(seconds=31, scale=4, **kw):
    sim = sheep(seconds, **kw)
    items = sim.dump()[0]
    l = min(i['l'] for i in items); t = min(i['t'] for i in items); r = max(i['r'] for i in items); b = max(i['b'] for i in items)
    return sim.render((l - 24, t - 14, r + 24, b + 12), scale=scale, bg=TINT, items=items)


def sheep_alert(text='SHEEP BROKE (Mangy Wolf) - resheep!', scale=3):
    import sw_sim
    sim = sw_sim.build()
    gi.patch(sim)
    sim.run(sheep_world())
    sim.run("MageSheepFocusDB = nil")
    sim.load(ROOT + '/MageSheepFocus/MageSheepFocus.lua')
    sim.run("FIRE('PLAYER_LOGIN'); TICK()")
    sim.run("MageSheepFocusAlert.text:SetText(%r); MageSheepFocusAlert:SetAlpha(1); MageSheepFocusAlert:Show()" % text)
    items = [i for i in sim.dump()[0] if i['k'] != 'tex']
    l = min(i['l'] for i in items); t = min(i['t'] for i in items); r = max(i['r'] for i in items); b = max(i['b'] for i in items)
    cv = sim.render((l, t, r, b), scale=scale, bg=TINT, items=items)
    lum = np.abs(cv - np.array(TINT, np.float32)).max(axis=2)
    ys, xs = np.where(lum > 0.08)
    m = 26
    return cv[max(0, ys.min() - m):ys.max() + m, max(0, xs.min() - m):xs.max() + m]


# ------------------------------------------------------------------------------------------------------------------ Camera Distance, Wand Right-Click
def camera_sim(style='firstclass'):
    import mc_sim
    return mc_sim.build(style)


def wand_sim(style='firstclass'):
    import sw_sim
    src = open(HERE + '/tests_wand.py', encoding='utf-8').read()
    stubs = re.search(r'STUBS = r"""(.*?)"""', src, re.S).group(1)
    sim = sw_sim.build(style)
    sim.run(stubs)
    sim.load(ROOT + '/MageWand/MageWand.lua')
    sim.run("EVENT('PLAYER_LOGIN')")
    return sim


# ------------------------------------------------------------------------------------------------------------------ Warlock Drain
def drain_sim():
    import dr_sim
    return dr_sim.build(style='miami')


def drain_picture(setup, scale=4):
    """the Warlock Drain button after the target is set (the icon, the spell it will cast and the line under it)"""
    sim = drain_sim()
    gi.patch(sim)
    sim.run(setup)
    sim.run("TICK(3)")
    sim.run("DRAW_BACKDROPS = true")
    items = sim.dump()[0]
    l = min(i['l'] for i in items); t = min(i['t'] for i in items); r = max(i['r'] for i in items); b = max(i['b'] for i in items)
    return sim.render((l - 16, t - 16, r + 16, b + 16), scale=scale, bg=TINT, items=items)


# ------------------------------------------------------------------------------------------------------------------ Paladin Seals
def paladin_picture(sim, bg=TINT, scale=3, margin=(26, 20, 26, 16)):
    import ps_preview as ps
    ps.ICONS = {}                                    # (the icons come from gallery_icons)
    ps.BG = bg
    ps.SCALE = scale
    gi.patch(sim)
    return ps.picture(sim)


if __name__ == '__main__':
    from PIL import Image
    out = sys.argv[1] if len(sys.argv) > 1 else '/tmp/gallery_scenes'
    os.makedirs(out, exist_ok=True)

    def save(name, cv):
        Image.fromarray(np.clip(cv * 255 + 0.5, 0, 255).astype(np.uint8)).save('%s/%s.png' % (out, name))
        print(name, cv.shape[1], 'x', cv.shape[0])
    save('hub', hub())
    save('du', du())
