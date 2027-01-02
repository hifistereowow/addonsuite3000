import sys
"""The ON/OFF button on the page of every addon in the suite, and what OFF means for each addon.

  A. the hub: the row at the top of a page (button, label, help, note), the dot, the Open button, /suite status|on|off, all three window styles
  B. each addon: off = what it should stop doing; on again = back; a switch pressed in combat waits for the end of combat; the setting is saved

    python tools/tests_switch.py
"""
import os, sys, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wowsim import Sim, ROOT
import sw_sim, ml_sim, mr_sim, pr_sim, mp_sim, secure_sim, pm_sim

passed = failed = 0


def check(name, cond, extra=''):
    global passed, failed
    if cond:
        passed += 1
    else:
        failed += 1
    print(('PASS ' if cond else 'FAIL ') + name + (' ' + str(extra) if extra and not cond else ''))
    return cond


# ====================================================================================================== A. the hub
HUB = r'''
STATE = { on = true, other = true }
NOTE = nil
OPENED = 0
local Suite = MageSuite
Suite.Register("AddonX", { title = "X addon", icon = "Interface\\Icons\\INV_Misc_Gear_01", version = "1", notes = "notes",
  open = function() OPENED = OPENED + 1 end,
  switch = { label = "The x thing", help = "Off: nothing happens.", get = function() return STATE.on end, set = function(v) STATE.on = v end,
             note = function() return NOTE end },
  options = { { type = "button", label = "Do it", func = function() DID = (DID or 0) + 1 end } } })
Suite.Register("AddonY", { title = "Y active only", icon = "Interface\\Icons\\INV_Misc_Gear_01", version = "1", notes = "n",
  active = function() return STATE.other, "Y says no." end, options = {} })
Suite.Register("AddonZ", { title = "Z both", icon = "Interface\\Icons\\INV_Misc_Gear_01", version = "1", notes = "n", options = {},
  switch = { get = function() return STATE.z ~= false end, set = function(v) STATE.z = v end },
  active = function() return STATE.zactive ~= false, "Z is inactive." end })
Suite.Register("AddonB", { title = "B broken get", icon = "Interface\\Icons\\INV_Misc_Gear_01", version = "1", notes = "n", options = {},
  switch = { get = function() error("boom") end, set = function() error("bang") end } })
Suite.Register("AddonN", { title = "N no switch", icon = "Interface\\Icons\\INV_Misc_Gear_01", version = "1", notes = "n", options = {} })
function SWROW() for _, f in ipairs(ALL) do if f.btn and f.txt and f._shown ~= false and f._parent and f._parent._shown ~= false and f._parent == MageSuiteFrame._content then return f end end end
function ROW(title) for _, b in ipairs({ MageSuite.listArea:GetChildren() }) do if b.text and b.text:GetText() == title then return b end end end
function DOT(title)
  local b = ROW(title); local fc = b.fc
  local t = (fc and fc.dot) or b.dot
  local c = t._vc
  return (c[2] > 0.8 and c[1] < 0.5) and "green" or "grey"
end
TIPLINES = {}
GameTooltip.SetOwner = function() TIPLINES = {} end
GameTooltip.SetText = function(_, t) TIPLINES[#TIPLINES + 1] = t end
GameTooltip.AddLine = function(_, t) TIPLINES[#TIPLINES + 1] = t end
function TIP(title) TIPLINES = {}; ROW(title):Fire('OnEnter'); return table.concat(TIPLINES, " | ") end
function TICKER_RUN(dt) for _, ch in ipairs({ MageSuiteFrame:GetChildren() }) do if ch._scripts and ch._scripts.OnUpdate then ch._scripts.OnUpdate(ch, dt) end end end
CHAT = {}
print = function(...) local t = {}; for i = 1, select("#", ...) do t[#t + 1] = tostring((select(i, ...))) end; CHAT[#CHAT + 1] = table.concat(t, " ") end
'''


def hub(style, db=''):
    sim = Sim(bundle='9.9.9')
    sim.run("MageSuiteDB = { style = '%s'%s }" % (style, db))
    for f in ['Theme', 'ThemeFCData', 'ThemeFC', 'ChangelogData', 'MageSuite']:
        sim.load(ROOT + '/MageSuite/%s.lua' % f)
    sim.run(HUB)
    sim.run("MageSuite.Open('AddonX')")
    return sim


def row_text(sim):
    r = sim.run("local r = SWROW(); return { r and r.btn:GetText(), r and r.txt:GetText() }")
    return r[1], r[2]


def press(sim):
    sim.run("local r = SWROW(); r.btn._scripts.OnClick(r.btn)")


for style, db, label in (('firstclass', '', 'First Class'), ('miami', '', 'Miami'), ('firstclass', ', theme = false', 'Plain')):
    sim = hub(style, db)
    sim.run("MageSuiteFrame._content = nil")
    # (the page content frame: find it from the row's parent)
    sim.run("for _, f in ipairs(ALL) do if f.btn and f.txt then MageSuiteFrame._content = f._parent end end")
    check('[%s] the page has the ON/OFF row' % label, sim.run("return SWROW() ~= nil") is True)
    btn, txt = row_text(sim)
    check('[%s] it says ON and what it controls' % label, btn == 'ON' and txt == 'The x thing', (btn, txt))
    check('[%s] its dot in the list is green' % label, sim.run("return DOT('X addon')") == 'green')
    check('[%s] the row sits above the Open button' % label, sim.run('''
      local r = SWROW(); local open
      for _, f in ipairs(ALL) do if f._type == "Button" and f._shown ~= false and f.GetText and f:GetText() == "Open X addon" then open = f end end
      local _, _, _, _, ry = r:GetPoint(); local _, _, _, _, oy = open:GetPoint()
      return ry > oy''') is True)
    check('[%s] the help line is on the page' % label, sim.run('''
      for _, f in ipairs(ALL) do for _, rg in ipairs(f._regions or {}) do if rg._type == "FontString" and rg._text == "Off: nothing happens." and f._shown ~= false then return true end end end return false''') is True)
    press(sim)
    btn, txt = row_text(sim)
    check('[%s] pressing it switches off: the addon got set(false)' % label, sim.run("return STATE.on") is False and btn == 'OFF', (btn, txt))
    check('[%s] ... the dot turns grey at once' % label, sim.run("return DOT('X addon')") == 'grey')
    check('[%s] ... the Open button is greyed out' % label, sim.run('''
      for _, f in ipairs(ALL) do if f._type == "Button" and f._shown ~= false and f.GetText and f:GetText() == "Open X addon" then return f:IsEnabled() == false and f:GetAlpha() < 1 end end''') is True)
    check('[%s] ... tooltip of the row names the switch' % label, 'The x thing is switched off' in sim.run("return TIP('X addon')"), sim.run("return TIP('X addon')"))
    check('[%s] ... the other option buttons are not greyed' % label, sim.run('''
      for _, f in ipairs(ALL) do if f._type == "Button" and f._shown ~= false and f.GetText and f:GetText() == "Do it" then return f:IsEnabled() == true and f:GetAlpha() == 1 end end''') is True)
    press(sim)
    btn, _ = row_text(sim)
    check('[%s] pressing again switches on, the dot is green' % label, sim.run("return STATE.on") is True and btn == 'ON' and sim.run("return DOT('X addon')") == 'green')
    check('[%s] ... the Open button works again' % label, sim.run('''
      for _, f in ipairs(ALL) do if f._type == "Button" and f._shown ~= false and f.GetText and f:GetText() == "Open X addon" then return f:IsEnabled() == true and f:GetAlpha() == 1 end end''') is True)

    # a switch used elsewhere (a slash command) shows within half a second, on the page and in the list
    sim.run("STATE.on = false")
    check('[%s] nothing changes before the next look' % label, row_text(sim)[0] == 'ON')
    sim.run("TICKER_RUN(0.6)")
    check('[%s] after half a second the page row and the dot follow' % label, row_text(sim)[0] == 'OFF' and sim.run("return DOT('X addon')") == 'grey')
    sim.run("STATE.on = true; NOTE = 'applies when combat ends'; TICKER_RUN(0.6)")
    check('[%s] a remark from the addon is shown behind the label' % label, 'applies when combat ends' in row_text(sim)[1], row_text(sim))
    sim.run("NOTE = nil; TICKER_RUN(0.6)")
    check('[%s] ... and goes away again' % label, 'combat' not in row_text(sim)[1], row_text(sim))

    # other pages
    sim.run("MageSuite.Open('AddonN')")
    check('[%s] a page without a switch has no row' % label, sim.run("return SWROW() == nil") is True)
    sim.run("MageSuite.Open('AddonX')")
    check('[%s] coming back, the row is there again with the right state' % label, row_text(sim)[0] == 'ON')

    # the dot and the API
    check('[%s] IsActive: a failing get counts as on (never greys an addon by mistake)' % label, sim.run("local on = MageSuite.IsActive('AddonB'); return on") is True)
    check('[%s] IsActive: an addon with only active() still works' % label, sim.run("STATE.other = false; local on, why = MageSuite.IsActive('AddonY'); return on == false and why == 'Y says no.'") is True)
    check('[%s] IsActive: switch on, active() false = grey with the reason of active()' % label, sim.run("STATE.zactive = false; local on, why = MageSuite.IsActive('AddonZ'); return on == false and why == 'Z is inactive.'") is True)
    check('[%s] IsActive: switch off beats active()' % label, sim.run("STATE.z = false; STATE.zactive = true; local on, why = MageSuite.IsActive('AddonZ'); return on == false and why:find('switched off') ~= nil") is True)
    check('[%s] SetSwitch: switches, tells the truth' % label, sim.run("return MageSuite.SetSwitch('AddonX', false) == true and STATE.on == false and MageSuite.SwitchOn(MageSuite.registry.AddonX) == false") is True)
    check('[%s] SetSwitch: no switch or unknown addon = false' % label, sim.run("return MageSuite.SetSwitch('AddonN', true) == false and MageSuite.SetSwitch('Nobody', true) == false") is True)
    check('[%s] SetSwitch: a failing set is caught and said in the chat' % label, sim.run("CHAT = {}; local ok = MageSuite.SetSwitch('AddonB', true); return ok == false and #CHAT == 1 and CHAT[1]:find('could not be switched') ~= nil") is True)
    check('[%s] tooltip of a row with a switch tells where to switch it' % label, 'ON/OFF button' in sim.run("STATE.on = true; return TIP('X addon')"))
    check('[%s] tooltip of a row without any switch says so' % label, 'no on/off switch' in sim.run("return TIP('N no switch')"))

    # /suite status, /suite on|off NAME
    sim.run("CHAT = {}; STATE.on = true; STATE.z = true; STATE.zactive = true; STATE.other = true; SlashCmdList.MAGESUITE('status')")
    lines = [re.sub(r'\|c[0-9a-fA-F]{8}|\|r', '', l) for l in sim.run("return CHAT").values()]
    check('[%s] /suite status: one line per addon with on or off' % label, len(lines) == 6 and any(l.strip().startswith('on') and 'X addon' in l for l in lines), lines)
    sim.run("CHAT = {}; SlashCmdList.MAGESUITE('off x addon')")
    check('[%s] /suite off x addon: switches it off and says so' % label, sim.run("return STATE.on") is False and any('X addon is off' in l for l in list(sim.run("return CHAT").values())))
    sim.run("CHAT = {}; SlashCmdList.MAGESUITE('on AddonX')")
    check('[%s] /suite on AddonX: by id, back on' % label, sim.run("return STATE.on") is True and any('X addon is on' in l for l in list(sim.run("return CHAT").values())))
    sim.run("CHAT = {}; SlashCmdList.MAGESUITE('on addon')")
    check('[%s] /suite on addon: several match -> asks to be exact' % label, any('more than one' in l for l in list(sim.run("return CHAT").values())))
    sim.run("CHAT = {}; SlashCmdList.MAGESUITE('off nothing here')")
    check('[%s] /suite off nothing here: no such addon' % label, any('no addon with that name' in l for l in list(sim.run("return CHAT").values())))
    sim.run("CHAT = {}; SlashCmdList.MAGESUITE('off n')")          # (matches "N no switch", "AddonN"... and others: exact enough only for one)
    sim.run("CHAT = {}; SlashCmdList.MAGESUITE('off n no switch')")
    check('[%s] /suite off on an addon without a switch says so' % label, any('no on/off switch' in l for l in list(sim.run("return CHAT").values())))
    miss = {k: v for k, v in sim.missing().items() if k != 'SetSelected'}
    check('[%s] no missing widget methods' % label, not miss, miss)

print('\n%d passed, %d failed (part A)' % (passed, failed))

# ====================================================================================================== B. each addon
def chat_lines(sim):
    return list(sim.run("return CHAT").values())


def chat_has(sim, text):
    return any(text in l for l in chat_lines(sim))


# ------------------------------------------------------------------------------------------ Mana Gems
GEMS_WORLD = r'''
KNOWN = { [27101] = true, [10054] = true }
ITEMS = {}
C_Spell = { GetSpellInfo = function(n) return nil end, GetSpellPowerCost = function() return { { type = 0, cost = 300 } } end, IsSpellUsable = function() return true, false end,
            GetSpellTexture = function() return "Interface\\Icons\\x" end }
function IsPlayerSpell(id) return KNOWN[id] == true end
C_Item = { GetItemCount = function(id) return ITEMS[id] or 0 end }
function UnitPower() return 500 end
function UnitPowerMax() return 1000 end
STANDARD_TEXT_FONT = "Fonts\\FRIZQT__.TTF"
'''


def gems(saved='nil'):
    sim = sw_sim.build()
    sim.run(GEMS_WORLD)
    sim.run("MageGemsDB = %s" % saved)
    sim.load(ROOT + '/MageGems/MageGems.lua')
    sim.run("FIRE('PLAYER_LOGIN'); TICK()")
    return sim


def gem_state(sim):
    r = sim.run("return { MageGemsButton:IsShown(), MageGemsButton:GetAttribute('type') or '', MageGemsButton:GetAttribute('spell') or '' }")
    return bool(r[1]), r[2], r[3]


sim = gems()
check('Mana Gems: on by default, the button shows and casts the best missing gem', gem_state(sim) == (True, 'spell', 'Conjure Mana Emerald'), gem_state(sim))
sw = sim.run("return MageSuite.registry.MageGems.switch")
check('Mana Gems: the page has a switch with label, help, get and set', sw is not None and sw['label'] == 'Mana gem button' and 'hidden' in sw['help'], dict(sw) if sw else None)
check('Mana Gems: the dot is green', sim.run("local on = MageSuite.IsActive('MageGems'); return on") is True)
sim.run("MageSuite.registry.MageGems.switch.set(false)")
check('Mana Gems: OFF hides the button and takes the spell off the key', gem_state(sim) == (False, '', 'Conjure Mana Emerald') or gem_state(sim)[:2] == (False, ''), gem_state(sim))
check('Mana Gems: OFF is saved', sim.run("return MageGemsDB.enabled") is False)
check('Mana Gems: the dot is grey with the reason', sim.run("local on, why = MageSuite.IsActive('MageGems'); return on == false and why:find('Mana gem button') ~= nil") is True)
check('Mana Gems: the pulse animation stopped', sim.run("return MageGemsButton.pulse:IsPlaying()") is False)
sim.run("ITEMS = {}; FIRE('BAG_UPDATE_DELAYED'); FIRE('SPELLS_CHANGED'); FIRE('UNIT_POWER_UPDATE', 'player', 'MANA'); FIRE('PLAYER_LEVEL_UP'); TICK()")
check('Mana Gems: OFF: bag changes and the like do not bring it back', gem_state(sim)[0] is False)
check('Mana Gems: OFF: no timer left waiting', sim.run("return #TIMERS") == 0)
sim.run("CHAT = {}; NOW = NOW + 5; MageGemsButton:Fire('PostClick', 'LeftButton'); MageGemsButton:Fire('PostClick', 'LeftButton')")
check('Mana Gems: a key press while OFF says so (once for the down and the up)', len(chat_lines(sim)) == 1 and 'switched off' in chat_lines(sim)[0], chat_lines(sim))
sim.run("CHAT = {}; SlashCmdList.MAGEGEMS('')")
check('Mana Gems: /mg while OFF says it is off', chat_has(sim, 'switched off'))
sim.run("SlashCmdList.MAGEGEMS('on'); TICK()")
check('Mana Gems: /mg on brings it back', gem_state(sim) == (True, 'spell', 'Conjure Mana Emerald') and sim.run("return MageGemsDB.enabled") is True, gem_state(sim))
sim.run("SlashCmdList.MAGEGEMS('off')")
check('Mana Gems: /mg off hides it again', gem_state(sim)[0] is False and sim.run("return MageGems_RegisterSuite ~= nil") is True)
sim.run("MageSuite.registry.MageGems.switch.set(true); TICK()")

# combat: the button is a secure one, nothing may change until combat is over
sim.run("COMBAT(true); CHAT = {}")
sim.run("MageSuite.registry.MageGems.switch.set(false)")
check('Mana Gems: OFF in combat: the button stays (it cannot be hidden now) and the chat says why', gem_state(sim) == (True, 'spell', 'Conjure Mana Emerald') and chat_has(sim, 'when combat ends'), (gem_state(sim), chat_lines(sim)))
check('Mana Gems: ... the page row shows a remark', sim.run("return MageSuite.registry.MageGems.switch.note()") == 'applies when combat ends')
check('Mana Gems: ... and the setting is already saved', sim.run("return MageGemsDB.enabled") is False)
sim.run("COMBAT(false); TICK()")
check('Mana Gems: ... after combat it is hidden, the key is empty, the remark is gone', gem_state(sim)[:2] == (False, '') and sim.run("return MageSuite.registry.MageGems.switch.note()") is None, gem_state(sim))
sim.run("COMBAT(true)")
sim.run("MageSuite.registry.MageGems.switch.set(true)")
check('Mana Gems: ON in combat: still hidden until combat ends', gem_state(sim)[0] is False and sim.run("return MageSuite.registry.MageGems.switch.note()") == 'applies when combat ends')
sim.run("COMBAT(false); TICK()")
check('Mana Gems: ... then it is back', gem_state(sim) == (True, 'spell', 'Conjure Mana Emerald'), gem_state(sim))

# saved as off: stays off after a login
sim = gems('{ enabled = false }')
check('Mana Gems: saved as OFF, a new login keeps it off', gem_state(sim)[:2] == (False, '') and sim.run("local on = MageSuite.IsActive('MageGems'); return on") is False, gem_state(sim))
check('Mana Gems: ... no timer from the login', sim.run("return #TIMERS") == 0)
sim.run("MageSuite.registry.MageGems.switch.set(true); TICK()")
check('Mana Gems: ... and ON starts it', gem_state(sim)[0] is True)
sim = gems()
sim.run("ITEMS[22044] = 1; ITEMS[8008] = 1; FIRE('BAG_UPDATE_DELAYED'); TICK()")
check('Mana Gems: everything in the bags: hidden as before', gem_state(sim)[0] is False)
check('Mana Gems: no private data in the saved variables', sim.run("local s = ''; for k, v in pairs(MageGemsDB) do s = s .. tostring(k) end; return s:find('Testchar') == nil and s:find('Testrealm') == nil") is True)
miss = {k: v for k, v in sim.missing().items() if k not in ('SetStatusBarTexture', 'SetStatusBarColor')}
check('Mana Gems: no unknown widget methods', not miss, miss)


# ------------------------------------------------------------------------------------------ Mage Scrolls
SCROLLS_WORLD = r'''
BAGITEMS = { [1] = { itemID = 4001, stackCount = 2, iconFileID = 1, hyperlink = "|cffffffff|Hitem:4001|h[Scroll: Frost Ward]|h|r", itemName = "Scroll: Frost Ward" } }
C_Container = { GetContainerNumSlots = function(bag) return bag == 0 and 4 or 0 end,
                GetContainerItemInfo = function(bag, slot) if bag == 0 then return BAGITEMS[slot] end end }
C_TooltipInfo = { GetBagItem = function(bag, slot) if bag == 0 and BAGITEMS[slot] then return { lines = { { leftText = "Scroll: Frost Ward" }, { leftText = "Classes: Mage" } } } end end }
function GetInventoryItemID() return nil end
function GetNumSkillLines() return 0 end
C_Spell = { GetSpellInfo = function() return nil end }
NUM_BAG_SLOTS = 4
'''


def scrolls(saved='nil'):
    sim = sw_sim.build()
    sim.run(SCROLLS_WORLD)
    secure_sim.install(sim)                          # (the button and the list are secure frames: clicks run the game's snippet)
    sim.run("MageScrollsDB = %s" % saved)
    sim.load(ROOT + '/MageScrolls/MageScrolls.lua')
    sim.run("FIRE('PLAYER_LOGIN'); TICK()")
    return sim


def sc_state(sim):
    r = sim.run("return { MageScrollsButton and MageScrollsButton:IsShown() or false, MageScrollsFrame and MageScrollsFrame:IsShown() or false }")
    return bool(r[1]), bool(r[2])


sim = scrolls()
check('Mage Scrolls: on by default, the scroll button shows', sc_state(sim)[0] is True, sc_state(sim))
sw = sim.run("return MageSuite.registry.MageScrolls.switch")
check('Mage Scrolls: the page has a switch', sw is not None and sw['label'] == 'Scroll button and list')
sim.run("SCLICK(MageScrollsButton)")
check('Mage Scrolls: the list opens with a click', sc_state(sim) == (True, True), sc_state(sim))
sim.run("MageSuite.registry.MageScrolls.switch.set(false)")
check('Mage Scrolls: OFF hides the button and the list', sc_state(sim) == (False, False), sc_state(sim))
check('Mage Scrolls: OFF is saved, the dot is grey', sim.run("return MageScrollsDB.enabled") is False and sim.run("local on = MageSuite.IsActive('MageScrolls'); return on") is False)
sim.run("FIRE('BAG_UPDATE_DELAYED'); FIRE('PLAYER_EQUIPMENT_CHANGED'); FIRE('SPELLS_CHANGED'); FIRE('BANKFRAME_OPENED'); TICK()")
check('Mage Scrolls: OFF: bag events and the bank do not bring anything back', sc_state(sim) == (False, False) and sim.run("return MageScrollsBankFrame == nil or MageScrollsBankFrame:IsShown() == false") is True, sc_state(sim))
check('Mage Scrolls: OFF: no timer left waiting', sim.run("return #TIMERS") == 0, sim.run("return #TIMERS"))
sim.run("CHAT = {}; SlashCmdList.MAGESCROLLS('')")
check('Mage Scrolls: /scrolls while OFF says so and opens nothing', chat_has(sim, 'switched off') and sc_state(sim) == (False, False))
sim.run("CHAT = {}; SlashCmdList.MAGESCROLLS('debug')")
check('Mage Scrolls: ... the other commands too', chat_has(sim, 'switched off'))
sim.run("SlashCmdList.MAGESCROLLS('on'); TICK()")
check('Mage Scrolls: /scrolls on brings the button back', sc_state(sim)[0] is True and sim.run("return MageScrollsDB.enabled") is True, sc_state(sim))
sim.run("SlashCmdList.MAGESCROLLS('off')")
check('Mage Scrolls: /scrolls off', sc_state(sim) == (False, False))
sim.run("MageSuite.registry.MageScrolls.switch.set(true); TICK()")
check('Mage Scrolls: back on', sc_state(sim)[0] is True)
sim.run("COMBAT(true); CHAT = {}; MageSuite.registry.MageScrolls.switch.set(false)")
check('Mage Scrolls: OFF in combat: nothing changes yet, the chat and the page say why', sc_state(sim)[0] is True and chat_has(sim, 'when combat ends') and sim.run("return MageSuite.registry.MageScrolls.switch.note()") == 'applies when combat ends', (sc_state(sim), chat_lines(sim)))
sim.run("COMBAT(false); TICK()")
check('Mage Scrolls: ... after combat it is hidden', sc_state(sim) == (False, False) and sim.run("return MageSuite.registry.MageScrolls.switch.note()") is None)
sim = scrolls('{ enabled = false }')
check('Mage Scrolls: saved as OFF, a new login keeps it off', sc_state(sim) == (False, False) and sim.run("local on = MageSuite.IsActive('MageScrolls'); return on") is False, sc_state(sim))
sim.run("MageSuite.registry.MageScrolls.switch.set(true); TICK()")
check('Mage Scrolls: ... ON shows it', sc_state(sim)[0] is True)
miss = sim.missing()
check('Mage Scrolls: no unknown widget methods', not miss, miss)

# ------------------------------------------------------------------------------------------ Sheep Focus
SHEEP_WORLD = r'''
SOUNDKIT = { RAID_WARNING = 1, ALARM_CLOCK_WARNING_2 = 2, IG_QUEST_LOG_ABANDON_QUEST = 3 }
SOUNDS = {}
function PlaySound(id) SOUNDS[#SOUNDS + 1] = id end
C_Spell = { GetSpellName = function(id) return id == 118 and "Polymorph" or nil end, GetSpellTexture = function() return "Interface\\Icons\\Spell_Nature_Polymorph" end }
FOCUS = true
function UnitExists(u) return u == "focus" and FOCUS end
function UnitIsDead() return false end
function UnitAffectingCombat() return true end
function UnitCanAttack() return true end
function UnitIsVisible() return true end
function GetMacroIndexByName() return 0 end
C_UnitAuras = { GetUnitAuraBySpellID = function() return nil end, GetAuraDataByIndex = function() return nil end }
'''


def sheep(saved='nil'):
    sim = sw_sim.build()
    sim.run(SHEEP_WORLD)
    sim.run("MageSheepFocusDB = %s" % saved)
    sim.load(ROOT + '/MageSheepFocus/MageSheepFocus.lua')
    sim.run("FIRE('PLAYER_LOGIN'); TICK()")
    return sim


def keys(sim):
    r = sim.run("return { MageSheepFocusButton:GetAttribute('type') or '', MageSheepResheepButton:GetAttribute('type') or '' }")
    return r[1], r[2]


def cast_sheep(sim):
    sim.run("FIRE('UNIT_SPELLCAST_SUCCEEDED', 'player', 'guid', 118)")


sim = sheep()
check('Sheep Focus: on by default, both keys are macros', keys(sim) == ('macro', 'macro'), keys(sim))
sim.run("function UPDATERS() local n = 0; for i = LIB_N0 + 1, #ALL do if ALL[i]._scripts and ALL[i]._scripts.OnUpdate then n = n + 1 end end return n end; U0 = UPDATERS()")
cast_sheep(sim)
check('Sheep Focus: a polymorph starts the timer (its clock runs)', sim.run("return UPDATERS() - U0") == 1, sim.run("return UPDATERS() - U0"))
sim.run("SlashCmdList.MAGESHEEPFOCUS('test')")
check('Sheep Focus: the test timer shows the sheep icon', sim.run("return MageSheepFocusBar:IsShown()") is True)
sw = sim.run("return MageSuite.registry.MageSheepFocus.switch")
check('Sheep Focus: the page has a switch', sw is not None and sw['label'] == 'Sheep timer and keys')
sim.run("MageSuite.registry.MageSheepFocus.switch.set(false)")
check('Sheep Focus: OFF: the two keys do nothing', keys(sim) == ('', ''), keys(sim))
check('Sheep Focus: OFF is saved, the dot is grey', sim.run("return MageSheepFocusDB.enabled") is False and sim.run("local on = MageSuite.IsActive('MageSheepFocus'); return on") is False)
check('Sheep Focus: OFF stops a running timer: icon gone, clock stopped', sim.run("return MageSheepFocusBar:IsShown()") is False and sim.run("return UPDATERS() - U0") == 0)
cast_sheep(sim)
check('Sheep Focus: OFF: a polymorph starts no timer', sim.run("return UPDATERS() - U0") == 0 and sim.run("return MageSheepFocusBar:IsShown()") is False)
sim.run("CHAT = {}; NOW = NOW + 5; MageSheepFocusButton:Fire('PostClick', 'LeftButton'); MageSheepFocusButton:Fire('PostClick', 'LeftButton'); MageSheepResheepButton:Fire('PostClick', 'LeftButton')")
check('Sheep Focus: a key press while OFF says so (not on every click)', len(chat_lines(sim)) == 1 and 'switched off' in chat_lines(sim)[0], chat_lines(sim))
sim.run("CHAT = {}; SlashCmdList.MAGESHEEPFOCUS('test')")
check('Sheep Focus: /msf test while OFF says so', chat_has(sim, 'switched off') and sim.run("return MageSheepFocusBar:IsShown()") is False)
sim.run("SlashCmdList.MAGESHEEPFOCUS('on')")
check('Sheep Focus: /msf on gives the keys back', keys(sim) == ('macro', 'macro') and sim.run("return MageSheepFocusDB.enabled") is True)
sim.run("SlashCmdList.MAGESHEEPFOCUS('off')")
check('Sheep Focus: /msf off takes them away', keys(sim) == ('', ''))
sim.run("MageSuite.registry.MageSheepFocus.switch.set(true)")
sim.run("COMBAT(true); CHAT = {}; MageSuite.registry.MageSheepFocus.switch.set(false)")
check('Sheep Focus: OFF in combat: the keys stay (protected buttons), the chat and the page say why', keys(sim) == ('macro', 'macro') and chat_has(sim, 'when combat ends') and 'combat' in (sim.run("return MageSuite.registry.MageSheepFocus.switch.note()") or ''), (keys(sim), chat_lines(sim)))
cast_sheep(sim)
check('Sheep Focus: ... but the timer is already off', sim.run("return UPDATERS() - U0") == 0)
sim.run("COMBAT(false)")
check('Sheep Focus: ... after combat the keys are empty and the remark is gone', keys(sim) == ('', '') and sim.run("return MageSuite.registry.MageSheepFocus.switch.note()") is None, keys(sim))
sim.run("COMBAT(true); MageSuite.registry.MageSheepFocus.switch.set(true)")
check('Sheep Focus: ON in combat: the keys wait', keys(sim) == ('', ''))
sim.run("COMBAT(false)")
check('Sheep Focus: ... and come back after combat', keys(sim) == ('macro', 'macro'), keys(sim))
sim = sheep('{ enabled = false }')
check('Sheep Focus: saved as OFF, a new login keeps the keys empty', keys(sim) == ('', '') and sim.run("local on = MageSuite.IsActive('MageSheepFocus'); return on") is False, keys(sim))
miss = {k: v for k, v in sim.missing().items() if k not in ('SetDrawEdge', 'SetDrawBling', 'SetHideCountdownNumbers')}      # (a cooldown sweep: the simulation does not know it)
check('Sheep Focus: no unknown widget methods', not miss, miss)


# ------------------------------------------------------------------------------------------ Mage Library
def lib(handed=(), bags=(), ldb=''):
    sim = ml_sim.build(ldb=ldb)
    ml_sim.book_quests(sim, list(handed))
    for bag, item, name in bags:
        sim.run("BAGS[%d] = BAGS[%d] or { n = 8 }; table.insert(BAGS[%d], { %d, %s })" % (bag, bag, bag, item, ml_sim.lua_str(name)))
    ml_sim.load_lib(sim)
    sim.run("TICK(); ANSWER(true); TICK()")
    return sim


def lib_counts(sim):
    r = sim.run("local c = MageLibrary.Counts(); return { c.handed, c.waiting, c.earlier, c.implied, c.total }")
    return [int(v) for v in r.values()]


sim = lib(handed=['Goaz Scrolls'])
sw = sim.run("return MageSuite.registry.MageLibrary.switch")
check('Mage Library: the page has a switch', sw is not None and sw['label'] == 'Bookcase tracking' and 'kept' in sw['help'])
check('Mage Library: on by default, the dot is green', sim.run("local on = MageSuite.IsActive('MageLibrary'); return on") is True)
sim.run("MageLibrary.Toggle()")
check('Mage Library: the bookcase opens', sim.run("return MageLibraryFrame:IsShown()") is True)
sim.run("MageSuite.registry.MageLibrary.switch.set(false)")
check('Mage Library: OFF closes the bookcase', sim.run("return MageLibraryFrame:IsShown()") is False)
check('Mage Library: OFF is saved, the dot is grey', sim.run("return MageLibraryDB.cfg.enabled") is False and sim.run("local on = MageSuite.IsActive('MageLibrary'); return on") is False)
sim.run("CHAT = {}; MageLibrary.Toggle()")
check('Mage Library: OFF: it will not open and says why', sim.run("return MageLibraryFrame:IsShown()") is False and chat_has(sim, 'switched off'), chat_lines(sim))
sim.run("CHAT = {}; SlashCmdList.MAGELIBRARY(''); SlashCmdList.MAGELIBRARY('next'); SlashCmdList.MAGELIBRARY('list')")
check('Mage Library: OFF: the slash commands only say it is off', len(chat_lines(sim)) == 3 and all('switched off' in l for l in chat_lines(sim)), chat_lines(sim))
before = lib_counts(sim)
sim.run("function NREQ() local n = 0; for _, v in pairs(REQUESTED) do n = n + v end return n end; REQ0 = NREQ()")
sim.run("CHAT = {}; DONE[90000] = true; TITLE[90000] = 'Fury of the Land'; CACHE[90000] = 'Fury of the Land'; FIRE('QUEST_TURNED_IN', 90000, 100, 200); TICK()")
sim.run("table.insert(BAGS[0], { 55555, 'Bewitchments and Glamours' }); FIRE('BAG_UPDATE_DELAYED'); FIRE('BANKFRAME_OPENED'); FIRE('PLAYER_LEVEL_UP'); TICK(); TICK()")
check('Mage Library: OFF: a hand-in and a new book change nothing and nothing is announced', lib_counts(sim) == before and not chat_lines(sim), (lib_counts(sim), before, chat_lines(sim)))
check('Mage Library: OFF: no quest is asked for, no timer left waiting', sim.run("return NREQ() == REQ0") is True and sim.run("return #TIMERS") == 0, (sim.run("return NREQ() - REQ0"), sim.run("return #TIMERS")))
sim.run("CHAT = {}; SlashCmdList.MAGELIBRARY('on'); TICK(); ANSWER(true); TICK()")
c = lib_counts(sim)
check('Mage Library: /mlib on: what happened meanwhile is found now (hand-in counted, book in the bags)', c[0] == 2 and c[1] == 1, c)
check('Mage Library: ... and nothing is announced for it', not any('handed in' in l or 'Garion' in l for l in chat_lines(sim)), chat_lines(sim))
sim.run("CHAT = {}; table.insert(BAGS[0], { 77777, 'Everyday Etiquette' }); FIRE('BAG_UPDATE_DELAYED'); TICK()")
check('Mage Library: ON again: tracking and announcing work as before', lib_counts(sim)[1] == 2 and any('Everyday Etiquette' in l for l in chat_lines(sim)), (lib_counts(sim), chat_lines(sim)))
sim.run("SlashCmdList.MAGELIBRARY('off')")
check('Mage Library: /mlib off', sim.run("return MageLibraryDB.cfg.enabled") is False)
sim.run("MageSuite.registry.MageLibrary.switch.set(true)")
check('Mage Library: the page switch turns it on', sim.run("return MageLibraryDB.cfg.enabled") is True)
sim.run("MageLibrary.Toggle()")
check('Mage Library: ... and the bookcase opens again', sim.run("return MageLibraryFrame:IsShown()") is True)
sim = lib(handed=['Goaz Scrolls'], ldb='cfg = { enabled = false }')
check('Mage Library: saved as OFF, a new login keeps it off: no scan, no timer', lib_counts(sim)[0] == 0 and sim.run("return #TIMERS") == 0 and sim.run("local on = MageSuite.IsActive('MageLibrary'); return on") is False, (lib_counts(sim), sim.run("return #TIMERS")))
miss = {k: v for k, v in sim.missing().items() if k != 'SetSelected'}
check('Mage Library: no unknown widget methods', not miss, miss)

# ------------------------------------------------------------------------------------------ Dungeon Upgrades
import du_preview

DU_WORLD = r'''
TIMERS, TICKERS = {}, {}
C_Timer.After = function(dt, fn) TIMERS[#TIMERS + 1] = { dt = dt, fn = fn } end
function TICK() local q = TIMERS; TIMERS = {}; for _, t in ipairs(q) do t.fn() end end
C_Timer.NewTicker = function(dt, fn) local t = { fn = fn, cancelled = false }; t.Cancel = function(self) self.cancelled = true end; TICKERS[#TICKERS + 1] = t; return t end
CHAT = {}
print = function(...) local t = {}; for i = 1, select("#", ...) do t[#t + 1] = tostring((select(i, ...))) end; CHAT[#CHAT + 1] = table.concat(t, " ") end
function LIVE() local n = 0; for _, t in ipairs(TICKERS) do if not t.cancelled then n = n + 1 end end return n end
function DUEV(e) for i = DU_N0 + 1, #ALL do local f = ALL[i]; if f._scripts and f._scripts.OnEvent then f:Fire('OnEvent', e) end end end
'''


def du(ddb=''):
    sim = du_preview.build(ddb=ddb, drop=DU_WORLD)
    sim.run("TICK()")                  # (the loader starts three seconds after the login)
    return sim


def du_shown(sim):
    return sim.run("return DungeonUpgradesFrame:IsShown()") is True


sim = du()
sw = sim.run("return MageSuite.registry.DungeonUpgrades.switch")
check('Dungeon Upgrades: the page has a switch', sw is not None and sw['label'] == 'Dungeon scoring' and 'nothing is loaded' in sw['help'])
check('Dungeon Upgrades: on by default, the loader runs, the dot is green', sim.run("return LIVE()") == 1 and sim.run("local on = MageSuite.IsActive('DungeonUpgrades'); return on") is True, sim.run("return LIVE()"))
sim.run("MageSuite.registry.DungeonUpgrades.open()")
check('Dungeon Upgrades: the window opens from the page', du_shown(sim))
sim.run("MageSuite.registry.DungeonUpgrades.switch.set(false)")
check('Dungeon Upgrades: OFF closes the window', not du_shown(sim))
check('Dungeon Upgrades: OFF is saved, the dot is grey', sim.run("return DungeonUpgradesDB.cfg.enabled") is False and sim.run("local on = MageSuite.IsActive('DungeonUpgrades'); return on") is False)
sim.run("for _, t in ipairs(TICKERS) do if not t.cancelled then t.fn() end end")
check('Dungeon Upgrades: OFF: a loader that is still running stops at its next beat', sim.run("return LIVE()") == 0)
sim.run("CHAT = {}; MageSuite.registry.DungeonUpgrades.open(); SlashCmdList.DUNGEONUPGRADES(''); SlashCmdList.DUNGEONUPGRADES('debug')")
check('Dungeon Upgrades: OFF: the page, /du and the other commands say it is off and open nothing', not du_shown(sim) and len(chat_lines(sim)) == 3 and all('switched off' in l for l in chat_lines(sim)), chat_lines(sim))
sim.run("TIMERS = {}; DUEV('GET_ITEM_INFO_RECEIVED'); DUEV('PLAYER_EQUIPMENT_CHANGED'); DUEV('PLAYER_LEVEL_UP')")
check('Dungeon Upgrades: OFF: events start no timer and no work', sim.run("return #TIMERS") == 0 and sim.run("return LIVE()") == 0, sim.run("return #TIMERS"))
sim.run("CHAT = {}; SlashCmdList.DUNGEONUPGRADES('on'); TICK()")
check('Dungeon Upgrades: /du on: the loader starts again (half a second later)', sim.run("return LIVE()") == 1 and sim.run("return DungeonUpgradesDB.cfg.enabled") is True, sim.run("return LIVE()"))
sim.run("SlashCmdList.DUNGEONUPGRADES('')")
check('Dungeon Upgrades: ... and /du opens the window', du_shown(sim))
sim.run("SlashCmdList.DUNGEONUPGRADES('off')")
check('Dungeon Upgrades: /du off closes it', not du_shown(sim) and sim.run("return DungeonUpgradesDB.cfg.enabled") is False)
sim.run("MageSuite.registry.DungeonUpgrades.switch.set(true); TICK()")
check('Dungeon Upgrades: the page switch turns it on', sim.run("return DungeonUpgradesDB.cfg.enabled") is True and sim.run("return LIVE()") >= 1)
sim = du('cfg = { enabled = false }')
check('Dungeon Upgrades: saved as OFF, a new login loads nothing and the dot is grey', sim.run("return LIVE()") == 0 and sim.run("local on = MageSuite.IsActive('DungeonUpgrades'); return on") is False, sim.run("return LIVE()"))
sim.run("MageSuite.registry.DungeonUpgrades.switch.set(true); TICK()")
check('Dungeon Upgrades: ... turning it on starts the loader', sim.run("return LIVE()") == 1)
miss = sim.missing()
check('Dungeon Upgrades: no unknown widget methods', not miss, miss)

# ------------------------------------------------------------------------------------------ Trade Food and Water
TRADE_WORLD = r'''
TradeFrame = CreateFrame("Frame", "TradeFrame", UIParent)
BAG = { [0] = { { id = 1, n = 20, name = "Conjured Spring Water" }, { id = 2, n = 20, name = "Conjured Sourdough" } } }
C_Container = { GetContainerNumSlots = function(b) return 4 end,
  GetContainerItemInfo = function(b, s) local e = BAG[b] and BAG[b][s]; if not e then return nil end return { itemID = e.id, stackCount = e.n, iconFileID = 1, itemName = e.name, isLocked = false } end }
C_Item = { GetItemInfoInstant = function(id) return id, "x", "y", "z", 1, 0 end, GetItemInfo = function() return "n", nil, nil, nil, 0 end }
C_Spell = { GetSpellInfo = function(n) return { name = n, iconID = 1 } end }
NUM_BAG_SLOTS = 4
function GetTradePlayerItemInfo() return nil end
function CursorHasItem() return false end
function ClearCursor() end
'''


def trade(saved='nil'):
    sim = sw_sim.build()
    sim.run(TRADE_WORLD)
    sim.run("MageTradeDB = %s" % saved)
    sim.load(ROOT + '/MageTrade/MageTrade.lua')
    sim.run("FIRE('PLAYER_LOGIN'); TICK()")
    return sim


def bar(sim):
    return sim.run("return MageTradeBar ~= nil and MageTradeBar:IsShown() or false") is True


sim = trade()
sw = sim.run("return MageSuite.registry.MageTrade.switch")
check('Trade: the page has a switch', sw is not None and sw['label'] == 'Trade buttons' and 'no buttons' in sw['help'])
sim.run("FIRE('TRADE_SHOW'); TICK()")
check('Trade: on by default: a trade window brings the buttons, the dot is green', bar(sim) and sim.run("local on = MageSuite.IsActive('MageTrade'); return on") is True)
sim.run("MageSuite.registry.MageTrade.switch.set(false)")
check('Trade: OFF while trading takes the buttons away at once, saved, dot grey', not bar(sim) and sim.run("return MageTradeDB.enabled") is False and sim.run("local on = MageSuite.IsActive('MageTrade'); return on") is False)
sim.run("FIRE('TRADE_CLOSED'); FIRE('TRADE_SHOW'); FIRE('BAG_UPDATE_DELAYED'); FIRE('TRADE_PLAYER_ITEM_CHANGED'); TICK()")
check('Trade: OFF: a new trade brings no buttons', not bar(sim))
sim.run("MageSuite.registry.MageTrade.switch.set(true)")
check('Trade: ON during a trade brings them back', bar(sim))
sim.run("CHAT = {}; SlashCmdList.MAGETRADE('off')")
check('Trade: /mt off agrees with the page: grey dot and no buttons', not bar(sim) and sim.run("local on = MageSuite.IsActive('MageTrade'); return on") is False)
sim.run("SlashCmdList.MAGETRADE('on')")
check('Trade: /mt on', bar(sim) and sim.run("return MageSuite.registry.MageTrade.switch.get()") is True)
sim = trade('{ enabled = false }')
sim.run("FIRE('TRADE_SHOW'); TICK()")
check('Trade: saved as OFF: no buttons after a new login', not bar(sim) and sim.run("local on = MageSuite.IsActive('MageTrade'); return on") is False)
miss = sim.missing()
check('Trade: no unknown widget methods', not miss, miss)

# ------------------------------------------------------------------------------------------ Mage Portals
REGREC = r"""
do
  local FM = getmetatable(UIParent).__index
  function FM:RegisterEvent(e) self._ev = self._ev or {}; self._ev[e] = true end
  function FM:UnregisterEvent(e) if self._ev then self._ev[e] = nil end end
end
function LISTENS(e) for i = LIB_N0 + 1, #ALL do local f = ALL[i]; if f._ev and f._ev[e] then return true end end return false end
"""


def portals(cls=('Mage', 'MAGE')):
    sim = mp_sim.build(cls=cls)
    sim.run(REGREC)
    mp_sim.load_addon(sim)
    sim.run("TICK()")
    return sim


def reagents(mod, cls):
    """the reagent buyer of mod (mr_sim: Mage Reagents, pr_sim: Paladin Reagents) on a character of class cls, recording which events it listens to"""
    sim = mod.build(cls=cls)
    sim.run(REGREC)
    mod.load_reg(sim)
    sim.run("TICK()")
    return sim


def nrows(sim):
    return int(sim.run("return #MagePortals.Sorted()"))


sim = portals()
sw = sim.run("return MageSuite.registry.MagePortals.switch")
check('Portals: the page has a switch', sw is not None and sw['label'] == 'Watching the chat for requests' and 'Not watching' in sw['why'], dict(sw) if sw else None)
check('Portals: watching on by default, the dot is green, the chat events are listened to', sim.run("local on = MageSuite.IsActive('MagePortals'); return on") is True and sim.run("return LISTENS('CHAT_MSG_CHANNEL') and LISTENS('CHAT_MSG_SAY') and LISTENS('CHAT_MSG_WHISPER')") is True)
sim.run("SAYC('WTB port to SW pls', 'Aldric', 'Trade - City', 'Player-1-A1')")
n1 = nrows(sim)
check('Portals: a request is collected', n1 == 1, n1)
sim.run("MageSuite.registry.MagePortals.switch.set(false)")
check('Portals: OFF = not watching, saved, the dot is grey with the addon\'s own reason', sim.run("return MagePortals.Cfg().watch") is False and sim.run("local on, why = MageSuite.IsActive('MagePortals'); return on == false and why:find('/mport on') ~= nil") is True)
check('Portals: OFF: the chat events are no longer listened to', sim.run("return LISTENS('CHAT_MSG_CHANNEL') or LISTENS('CHAT_MSG_SAY') or LISTENS('CHAT_MSG_YELL') or LISTENS('CHAT_MSG_WHISPER')") is False)
check('Portals: OFF: what was collected stays on the list', nrows(sim) == n1)
sim.run("SAYC('LF mage port IF? 3g', 'Brynn', 'General - Stormwind City', 'Player-1-B2')")
check('Portals: OFF: a new request is not collected (even if an event slips through)', nrows(sim) == n1, nrows(sim))
sim.run("MageSuite.registry.MagePortals.switch.set(true)")
check('Portals: ON: watching again, events back', sim.run("return MagePortals.Cfg().watch") is True and sim.run("return LISTENS('CHAT_MSG_CHANNEL') and LISTENS('CHAT_MSG_WHISPER')") is True)
sim.run("SAYC('LF mage port IF? 3g', 'Brynn', 'General - Stormwind City', 'Player-1-B2')")
check('Portals: ON: new requests are collected again', nrows(sim) == n1 + 1, nrows(sim))
sim.run("SlashCmdList.MAGEPORTALS('off')")
check('Portals: /mport off agrees with the page (dot grey, switch off)', sim.run("return MageSuite.registry.MagePortals.switch.get()") is False and sim.run("local on = MageSuite.IsActive('MagePortals'); return on") is False)
sim.run("SlashCmdList.MAGEPORTALS('on')")
check('Portals: /mport on', sim.run("return MageSuite.registry.MagePortals.switch.get()") is True)
miss = {k: v for k, v in sim.missing().items() if k != 'SetSelected'}
check('Portals: no unknown widget methods', not miss, miss)
sim = portals(('Warrior', 'WARRIOR'))
check('Portals: a character that is not a mage has no page and no switch, and nothing is listened to', sim.run("return MageSuite.registry.MagePortals") is None and sim.run("return LISTENS('CHAT_MSG_CHANNEL')") is False and sim.run("return LISTENS('CHAT_MSG_WHISPER')") is False)

# ------------------------------------------------------------------------------------------ Mage Reagents (automatic buying)
sim = mr_sim.make()
sw = sim.run("return MageSuite.registry.MageReagents.switch")
check('Reagents: the page has a switch', sw is not None and sw['label'] == 'Automatic buying at vendors' and 'Buy now' in sw['help'], dict(sw) if sw else None)
check('Reagents: on by default, the dot is green', sim.run("local on = MageSuite.IsActive('MageReagents'); return on") is True)
sim.run("MageSuite.registry.MageReagents.switch.set(false)")
check('Reagents: OFF = automatic buying off, the dot is grey with the reason', sim.run("return MageReagents.Config().auto") is False and sim.run("local on, why = MageSuite.IsActive('MageReagents'); return on == false and why:find('Automatic buying at vendors is switched off') ~= nil") is True)
sim.run("MageSuite.registry.MageReagents.switch.set(true)")
check('Reagents: ON again', sim.run("return MageReagents.Config().auto") is True and sim.run("local on = MageSuite.IsActive('MageReagents'); return on") is True)
sim = reagents(mr_sim, ('Mage', 'MAGE'))
check('Reagents: a mage: vendors are watched', sim.run("return LISTENS('MERCHANT_SHOW')") is True)
sim = reagents(mr_sim, ('Paladin', 'PALADIN'))
check('Reagents: mages only: a paladin has no Mage Reagents page and no switch, and no vendor is watched', sim.run("return MageSuite.registry.MageReagents") is None and sim.run("return LISTENS('MERCHANT_SHOW')") is False)

# ------------------------------------------------------------------------------------------ Paladin Reagents (automatic buying)
sim = reagents(pr_sim, ('Paladin', 'PALADIN'))
sw = sim.run("return MageSuite.registry.PaladinReagents.switch")
check('Paladin Reagents: the page has a switch', sw is not None and sw['label'] == 'Automatic buying at vendors' and 'Buy now' in sw['help'], dict(sw) if sw else None)
check('Paladin Reagents: on by default, the dot is green, vendors are watched', sim.run("local on = MageSuite.IsActive('PaladinReagents'); return on") is True and sim.run("return LISTENS('MERCHANT_SHOW')") is True)
sim.run("MageSuite.registry.PaladinReagents.switch.set(false)")
check('Paladin Reagents: OFF = automatic buying off, the dot is grey with the reason', sim.run("return PaladinReagents.Config().auto") is False and sim.run("local on, why = MageSuite.IsActive('PaladinReagents'); return on == false and why:find('Automatic buying at vendors is switched off') ~= nil") is True)
sim.run("MageSuite.registry.PaladinReagents.switch.set(true)")
check('Paladin Reagents: ON again', sim.run("return PaladinReagents.Config().auto") is True and sim.run("local on = MageSuite.IsActive('PaladinReagents'); return on") is True)
sim = reagents(pr_sim, ('Mage', 'MAGE'))
check('Paladin Reagents: paladins only: a mage has no Paladin Reagents page and no switch, and no vendor is watched', sim.run("return MageSuite.registry.PaladinReagents") is None and sim.run("return LISTENS('MERCHANT_SHOW')") is False)

# ------------------------------------------------------------------------------------------ Paladin Macros (keeping the macros up to date)
sim = pm_sim.build(known=['Judgement', 'Holy Strike', 'Divine Shield'])
sw = sim.run("return MageSuite.registry.PaladinMacros.switch")
check('Paladin Macros: the page has a switch', sw is not None and sw['label'] == 'Keep my macros up to date' and 'macros it made stay' in sw['help'], dict(sw) if sw else None)
check('Paladin Macros: on by default, the dot is green, spells and macros are watched', sim.run("local on = MageSuite.IsActive('PaladinMacros'); return on") is True and sim.run("return LISTENS('SPELLS_CHANGED') and LISTENS('UPDATE_MACROS')") is True)
sim.run("SLASH('make')")
made = int(sim.run("return #MACRONAMES()"))
sim.run("MageSuite.registry.PaladinMacros.switch.set(false)")
check('Paladin Macros: OFF = no event is watched any more, the dot is grey with the reason, and the macros that were made stay',
      sim.run("return LISTENS('SPELLS_CHANGED') or LISTENS('UPDATE_MACROS') or LISTENS('PLAYER_REGEN_ENABLED')") is False
      and sim.run("local on, why = MageSuite.IsActive('PaladinMacros'); return on == false and why:find('Keep my macros up to date is switched off') ~= nil") is True and int(sim.run("return #MACRONAMES()")) == made and made == 2)
sim.run("e0 = EDITS; SLASH('stop off'); FIRE('SPELLS_CHANGED'); TICK()")
check('Paladin Macros: OFF: a changed option or a new spell writes nothing', sim.run("return EDITS == e0") is True and '/stopcasting' in sim.run("return MACROTEXT('PalBubble')"))
sim.run("MageSuite.registry.PaladinMacros.switch.set(true); TICK()")
check('Paladin Macros: ON again: the events are back, the dot is green, and what changed while it was off is written', sim.run("local on = MageSuite.IsActive('PaladinMacros'); return on") is True and sim.run("return LISTENS('SPELLS_CHANGED')") is True
      and '/stopcasting' not in sim.run("return MACROTEXT('PalBubble')"))
sim.run("COMBAT(true); SLASH('stop on'); TICK()")
check('Paladin Macros: a change in combat waits: the page says so, nothing is written in combat', sim.run("local n = MageSuite.registry.PaladinMacros.switch.note(); return n") == 'changes when combat ends' and sim.run("return COMBAT_EDITS") == 0)
sim.run("COMBAT(false); TICK()")
check('Paladin Macros: ... and it is written when the fight is over', sim.run("return MageSuite.registry.PaladinMacros.switch.note()") is None and '/stopcasting' in sim.run("return MACROTEXT('PalBubble')") and sim.run("return COMBAT_EDITS") == 0)
sim.run("SLASH('off')")
check('Paladin Macros: /pmac off agrees with the page (dot grey, switch off)', sim.run("return MageSuite.registry.PaladinMacros.switch.get()") is False and sim.run("local on = MageSuite.IsActive('PaladinMacros'); return on") is False)
sim.run("SLASH('on')")
check('Paladin Macros: /pmac on', sim.run("return MageSuite.registry.PaladinMacros.switch.get()") is True)
for cls in ('MAGE', 'WARLOCK', 'PRIEST'):
    sim = pm_sim.build(klass=cls)
    check('Paladin Macros: paladins only: a %s has no page and no switch, and nothing is watched' % cls.lower(), sim.run("return MageSuite.registry.PaladinMacros") is None and sim.run("return LISTENS('SPELLS_CHANGED')") is False and sim.run("return LISTENS('UPDATE_MACROS')") is False)

print('\n%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
