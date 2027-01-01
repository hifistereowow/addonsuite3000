"""Escape handling, the reload prompt and /suite taint.

The suite must not write into tables or globals that the game's own code uses (UISpecialFrames, StaticPopupDialogs): on WoW
Forever such a write makes the game refuse Escape and action bar updates and name the addon in the error. These checks run the
three windows (Addon Suite 3000, Dungeon Upgrades, Mage Scrolls) in the widget simulation and prove that
  * the game's lists stay untouched (UISpecialFrames empty, StaticPopupDialogs absent, no StaticPopup_Show call),
  * Escape still closes each window, other keys still reach the game, and Mage Scrolls (secure rows) is left alone in combat,
  * the reload question is our own window with working buttons,
  * /suite taint lists things of ours that sit in game names, and stays quiet otherwise.
"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wowsim import *
from preview import PAGES
import du_preview

BUNDLE = json.load(open(ROOT + '/versions.json'))['bundle']

LUAHELP = """
function BTEXT(f)
  if f._fs then return f._fs._text end
  for _, r in ipairs(f._regions) do if r._type == 'FontString' then return r._text end end
end
function CLICK(text)
  local n = 0
  for _, f in ipairs(ALL) do
    if (f._type == 'Button' or f._type == 'CheckButton') and BTEXT(f) == text and f:IsVisible() then f:Click(); n = n + 1 end
  end
  return n
end
function ESC(frame, key) frame:Fire('OnKeyDown', key or 'ESCAPE') end
"""

# the game's own tables as the game leaves them, and a record of what gets added to the global table
PRELUDE = r'''
PRINTS = {}
function print(...)
  local t = {}
  for i = 1, select('#', ...) do t[#t + 1] = tostring((select(i, ...))) end
  PRINTS[#PRINTS + 1] = table.concat(t, ' ')
end
UISpecialFrames = {}
StaticPopupDialogs = nil
StaticPopup_Show = nil
G0 = {}
for k in pairs(_G) do G0[k] = true end
G0.G0 = true; G0.NEWGLOBALS = true; G0.KB = true; G0.SHOWHIDE_EVENTS = true      -- (the test's own helpers)
function NEWGLOBALS()
  local out = {}
  for k in pairs(_G) do
    if type(k) == 'string' and not G0[k] and not k:find('^Mage') and not k:find('^DungeonUpgrades') and not k:find('^SLASH_')
       and not k:find('^BINDING_') and k ~= 'DU_N0' and k ~= 'SRC' then out[#out + 1] = k end
  end
  table.sort(out)
  return table.concat(out, ',')
end
'''

passed = failed = 0


def check(name, cond, extra=''):
    global passed, failed
    if cond:
        passed += 1
    else:
        failed += 1
    print(('PASS ' if cond else 'FAIL ') + name + (' ' + str(extra) if (extra and not cond) else ''))
    return cond


def new_sim():
    sim = Sim(bundle=BUNDLE)
    sim.run(LUAHELP)
    sim.run(PRELUDE)
    return sim


def missing(sim):
    # (SetSelected is only looked up as a feature probe in the classic window styles, never called on a game widget)
    return {k: v for k, v in sim.missing().items() if k != 'SetSelected'}


def load_suite(sim, style='firstclass', db=''):
    sim.run("MageSuiteDB = { style = '%s'%s }" % (style, db))
    for f in ['Theme', 'ThemeFCData', 'ThemeFC', 'ChangelogData', 'MageSuite']:
        sim.load(ROOT + '/MageSuite/%s.lua' % f)
    sim.run(PAGES)


def game_lists_untouched(sim, label):
    check(label + ': UISpecialFrames is still empty', sim.run("return #UISpecialFrames") == 0, sim.run("return table.concat(UISpecialFrames, ',')"))
    check(label + ': StaticPopupDialogs was not created', sim.run("return StaticPopupDialogs == nil") is True)
    check(label + ': no StaticPopup_Show call', sim.run("return CALLS.popup == nil") is True)
    check(label + ': no new globals outside the suite names', sim.run("return NEWGLOBALS()") == '', sim.run("return NEWGLOBALS()"))


def escape_cycle(sim, frame, label, show, keyframe=None, combat_closes=True):
    """Escape closes the window, other keys leave it open and go on to the game; the propagate flag heals itself.
    keyframe: the frame that receives the keys when that is not the window itself (Mage Scrolls)."""
    kf = keyframe or frame
    check(label + ': keyboard is on', sim.run("return %s._kb" % kf) is True)
    check(label + ': keys go on to the game while the window is idle', sim.run("return %s._prop" % kf) is True)
    if keyframe:
        check(label + ': key frame is hidden while the window is closed', sim.run("return %s:IsShown()" % kf) is False)
    sim.run(show)
    check(label + ': window is open', sim.run("return %s:IsShown()" % frame) is True)
    if keyframe:
        check(label + ': key frame is on while the window is open', sim.run("return %s:IsShown()" % kf) is True)
    sim.run("ESC(%s, 'A')" % kf)
    check(label + ': another key does not close it', sim.run("return %s:IsShown()" % frame) is True)
    check(label + ': another key goes on to the game', sim.run("return %s._prop" % kf) is True)
    sim.run("ESC(%s, 'ESCAPE')" % kf)
    check(label + ': Escape closes it', sim.run("return %s:IsShown()" % frame) is False)
    check(label + ': that Escape stops here', sim.run("return %s._prop" % kf) is False)
    if keyframe:
        check(label + ': key frame goes off with the window', sim.run("return %s:IsShown()" % kf) is False)
    sim.run(show)
    sim.run("ESC(%s, 'W')" % kf)
    check(label + ': the next key restores key passing', sim.run("return %s._prop" % kf) is True)
    sim.run("ESC(%s, 'ESCAPE')" % kf)
    check(label + ': Escape works again after reopening', sim.run("return %s:IsShown()" % frame) is False)
    # open again, and now the fight starts
    sim.run(show)
    sim.run("IN_COMBAT = true; ESC(%s, 'ESCAPE')" % kf)
    shown = sim.run("return %s:IsShown()" % frame)
    if combat_closes:
        check(label + ': Escape closes it in combat too', shown is False)
    else:
        check(label + ': in combat the window is left alone (secure rows)', shown is True)
        check(label + ': in combat Escape goes on to the game', sim.run("return %s._prop" % kf) is True)
    sim.run("IN_COMBAT = false")
    sim.run("ESC(%s, 'ESCAPE')" % kf)
    check(label + ': closes again after combat', sim.run("return %s:IsShown()" % frame) is False)
    if not combat_closes:
        # the hole to avoid: Escape closed the window (flag false), the window is opened in combat, and a game key must not be eaten
        check(label + ': flag is down after the Escape close', sim.run("return %s._prop" % kf) is False)
        sim.run("IN_COMBAT = true; " + show)
        sim.run("ESC(%s, 'W')" % kf)
        check(label + ': a game key pressed in combat is not eaten', sim.run("return %s._prop" % kf) is True)
        sim.run("IN_COMBAT = false; ESC(%s, 'ESCAPE')" % kf)
        check(label + ': and it closes once combat is over', sim.run("return %s:IsShown()" % frame) is False)


# ------------------------------------------------------------------ 1. Addon Suite 3000 window, all three styles
for style, db in [('firstclass', ''), ('miami', ''), ('firstclass', ', theme = false')]:
    label = 'suite window (%s)' % ('plain' if db else style)
    sim = new_sim()
    load_suite(sim, style, db)
    sim.run("MageSuite.Open('MageIntel')")
    check(label + ': built', sim.run("return MageSuiteFrame ~= nil") is True)
    game_lists_untouched(sim, label)
    escape_cycle(sim, 'MageSuiteFrame', label, "MageSuite.Open('MageIntel')")
    check(label + ': no missing widget methods', not missing(sim), missing(sim))

# ------------------------------------------------------------------ 2. the reload question
for style, db in [('firstclass', ''), ('miami', ''), ('firstclass', ', theme = false')]:
    label = 'reload prompt (%s)' % ('plain' if db else style)
    sim = new_sim()
    load_suite(sim, style, db)
    sim.run("MageSuite.Open('MageIntel')")
    sim.run("MageSuite.CycleStyle()")
    check(label + ': appears', sim.run("return MageSuiteReloadPrompt ~= nil and MageSuiteReloadPrompt:IsShown()") is True)
    check(label + ': asks about the reload', 'reload the interface' in (sim.run("return BTEXT(MageSuiteReloadPrompt)") or ''), sim.run("return BTEXT(MageSuiteReloadPrompt)"))
    check(label + ': chat line still printed', 'Type /reload' in sim.run("return table.concat(PRINTS, '\\n')"))
    check(label + ': the game popup list is not used', sim.run("return CALLS.popup == nil and StaticPopupDialogs == nil") is True)
    check(label + ': Later is a button', sim.run("return CLICK('Later')") == 1)
    check(label + ': Later closes it without reloading', sim.run("return not MageSuiteReloadPrompt:IsShown() and CALLS.reload == nil") is True)
    n0 = sim.run("local n = 0; for _, f in ipairs(ALL) do if f._name == 'MageSuiteReloadPrompt' then n = n + 1 end end return n")
    sim.run("MageSuite.CycleStyle()")
    n1 = sim.run("local n = 0; for _, f in ipairs(ALL) do if f._name == 'MageSuiteReloadPrompt' then n = n + 1 end end return n")
    check(label + ': a second change reuses the same window', n0 == 1 and n1 == 1, (n0, n1))
    check(label + ': it opens again', sim.run("return MageSuiteReloadPrompt:IsShown()") is True)
    check(label + ': Escape closes it', (sim.run("ESC(MageSuiteReloadPrompt, 'ESCAPE'); return not MageSuiteReloadPrompt:IsShown()")) is True)
    sim.run("MageSuite.CycleStyle()")
    check(label + ': Reload now reloads', sim.run("return CLICK('Reload now')") == 1 and sim.run("return CALLS.reload") is True)
    game_lists_untouched(sim, label)
    check(label + ': no missing widget methods', not missing(sim), missing(sim))

# the prompt also works when the main window was never built (style set from a script, say)
sim = new_sim()
load_suite(sim)
sim.run("MageSuite.ReloadPrompt()")
check('reload prompt without the main window: shows', sim.run("return MageSuiteReloadPrompt:IsShown()") is True)
check('reload prompt without the main window: buttons work', sim.run("return CLICK('Later')") == 1 and sim.run("return not MageSuiteReloadPrompt:IsShown()") is True)

# ------------------------------------------------------------------ 3. Dungeon Upgrades window
for style in ('firstclass', 'miami'):
    label = 'dungeon upgrades (%s)' % style
    sim = du_preview.build(style=style)
    sim.run(LUAHELP)
    check(label + ': UISpecialFrames is still empty', sim.run("return #UISpecialFrames") == 0, sim.run("return table.concat(UISpecialFrames, ',')"))
    check(label + ': StaticPopupDialogs has no entry of ours', sim.run("return next(StaticPopupDialogs) == nil") is True)
    escape_cycle(sim, 'DungeonUpgradesFrame', label, "DungeonUpgradesFrame:Show(); DungeonUpgradesFrame:Fire('OnShow')")

# ------------------------------------------------------------------ 4. Mage Scrolls list (secure rows: hands off in combat)
sim = new_sim()
sim.run("MageScrollsDB = {}; BankFrame = CreateFrame('Frame', 'BankFrame', UIParent); G0.BankFrame = true")
sim.load(ROOT + '/MageScrolls/MageScrolls.lua')
sim.run("for _, f in ipairs(ALL) do if f._scripts and f._scripts.OnEvent then f:Fire('OnEvent', 'PLAYER_LOGIN') end end")
sim.run("SHOWHIDE_EVENTS = true")                 # (from here on, showing or hiding a frame runs its OnShow / OnHide handlers)
check('mage scrolls: built without an error', 'setup error' not in sim.run("return table.concat(PRINTS, '\\n')"), sim.run("return table.concat(PRINTS, '\\n')"))
check('mage scrolls: list exists', sim.run("return MageScrollsFrame ~= nil") is True)
sim.run("KB = nil; for _, f in ipairs(ALL) do if f._scripts and f._scripts.OnKeyDown then KB = f end end")
check('mage scrolls: one separate frame catches the keys', sim.run("return KB ~= nil and KB ~= MageScrollsFrame") is True)
check('mage scrolls: the list itself never takes keyboard input', sim.run("return MageScrollsFrame._kb == nil and MageScrollsFrame._prop == nil") is True)
check('mage scrolls: the key frame is a plain frame of its own (anchored to the screen only, no children)',
      sim.run("return #KB._points == 1 and KB._points[1].rel == UIParent and KB._parent == UIParent and #KB._kids == 0") is True)
game_lists_untouched(sim, 'mage scrolls')
escape_cycle(sim, 'MageScrollsFrame', 'mage scrolls', "MageScrollsFrame:Show()", keyframe='KB', combat_closes=False)
check('mage scrolls: closing the list by other means also switches the key frame off',
      sim.run("MageScrollsFrame:Show(); local on = KB:IsShown(); MageScrollsFrame:Hide(); return on and not KB:IsShown()") is True)
check('mage scrolls: no marker written into the bank frame', sim.run("return BankFrame.__msc == nil") is True)
check('mage scrolls: bank frame hooked exactly once', sim.run("return #(BankFrame._hooks.OnShow or {})") == 1, sim.run("return #(BankFrame._hooks.OnShow or {})"))
check('mage scrolls: no missing widget methods', not missing(sim), missing(sim))

# ------------------------------------------------------------------ 5. /suite taint
sim = new_sim()
load_suite(sim)
sim.run("MageSuite.Open('MageIntel')")
sim.run("PRINTS = {}; SlashCmdList.MAGESUITE('taint')")
out = sim.run("return table.concat(PRINTS, '\\n')")
check('taint: clean install says so', 'nothing of ours sits' in out, out)

sim.run("""
  PRINTS = {}
  SomeGameGlobal = 1; OtherAddonGlobal = 2; MageSuiteOwnName = 3
  UISpecialFrames[1] = 'GameFrame'; UISpecialFrames[2] = 'ForeignFrame'
  StaticPopupDialogs = { GAME_POPUP = {} }
  TAINT[_G] = { SomeGameGlobal = 'MageScrolls', OtherAddonGlobal = 'SomeOtherAddon', MageSuiteOwnName = 'MageSuite' }
  TAINT[UISpecialFrames] = { [1] = 'DungeonUpgrades', [2] = 'SomeOtherAddon' }
  TAINT[StaticPopupDialogs] = { GAME_POPUP = 'MageSuite' }
  SlashCmdList.MAGESUITE('taint')
""")
out = sim.run("return table.concat(PRINTS, '\\n')")
check('taint: reports our global in a game name', 'SomeGameGlobal' in out and 'MageScrolls' in out, out)
check('taint: reports our entry in the Escape list', 'UISpecialFrames[1]' in out and 'DungeonUpgrades' in out, out)
check('taint: reports our entry in the popup list', 'StaticPopupDialogs[GAME_POPUP]' in out, out)
check('taint: ignores other addons', 'OtherAddonGlobal' not in out and 'UISpecialFrames[2]' not in out, out)
check('taint: ignores the suite\'s own names', 'MageSuiteOwnName' not in out, out)
check('taint: counts three', '3 thing(s)' in out, out)

sim.run("""
  PRINTS = {}
  for i = 1, 25 do local k = 'ZzTainted' .. i; _G[k] = i; TAINT[_G][k] = 'MageSuite' end
  SlashCmdList.MAGESUITE('taint')
""")
lines = sim.run("return table.concat(PRINTS, '\\n')").split('\n')
check('taint: output is capped at 20 lines plus a summary', len(lines) == 1 + 20 + 1 and 'more' in lines[-1], len(lines))

sim.run("issecurevariable = nil; PRINTS = {}; SlashCmdList.MAGESUITE('taint')")
out = sim.run("return table.concat(PRINTS, '\\n')")
check('taint: says so when the game has no issecurevariable', 'no issecurevariable' in out, out)
sim.run("SlashCmdList.MAGESUITE('nonsense')")
check('taint: help line lists the new command', '/suite taint' in sim.run("return PRINTS[#PRINTS]"))

# ------------------------------------------------------------------ 6. nothing in the shipped Lua mentions the game's tables any more
import re, glob
hits = []
calls = []
# Tradecraft follows two of the game's popup functions with hooksecurefunc (a hook writes nothing into the game's tables and never
# shows a popup); those lines and the chat text that names them are the only mentions allowed
FOLLOW = [r'hooksecurefunc\("StaticPopup_(Show|SetUpPosition)"', r'type\(_G\.StaticPopup_(Show|SetUpPosition)\) == "function"',
          r'^\s*say\(\("following the game: StaticPopup_Show']
for path in glob.glob(ROOT + '/*/*.lua'):
    if '/tools/' in path:
        continue
    mine = '/Tradecraft/' in path.replace(os.sep, '/')
    for n, line in enumerate(open(path, encoding='utf-8'), 1):
        code = line.split('--')[0]
        if mine and any(re.search(f, code) for f in FOLLOW):
            continue
        if re.search(r'tinsert\(\s*UISpecialFrames|StaticPopup_Show|StaticPopupDialogs\s*\[|StaticPopupDialogs\s*=|table\.insert\(\s*UISpecialFrames', code):
            hits.append('%s:%d' % (os.path.relpath(path, ROOT), n))
        if mine and re.search(r'StaticPopup_(Show|Hide|Queue|SetUpPosition)\s*\(|StaticPopupDialogs|UISpecialFrames', code):
            calls.append('%s:%d' % (os.path.relpath(path, ROOT), n))
check('source: no write to UISpecialFrames or StaticPopupDialogs, no StaticPopup_Show', not hits, hits)
check('source: Tradecraft follows the popup functions with hooksecurefunc and never calls them or touches the game\'s lists', not calls, calls)

print('\n%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
