"""Tradecraft: the replace-enchant question goes under the Enchant button (Professions window), under the trade window or below the mouse.

Runs the real addon Lua in a small game with the game's own question boxes (they are stacked at the top of the screen whenever another one
opens, and laid out after they are shown), the Professions window, the trade window, a mouse and a clock that is wound by hand (tc_sim.py).
    python tools/tests_tradecraft.py
"""
import os, sys, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tc_sim import *

passed = failed = 0


def check(name, cond, extra=''):
    global passed, failed
    if cond:
        passed += 1
    else:
        failed += 1
    print(('PASS ' if cond else 'FAIL ') + name + (' ' + str(extra) if extra and not cond else ''))
    return cond


def near(a, b, tol=0.01):
    return a is not None and b is not None and abs(float(a) - float(b)) <= tol


def cx(sim, f): return float(sim.run("local x = CXY(%s); return x" % f))
def rect(sim, f): return tuple(float(v) for v in sim.run("return R(%s)" % f))
def run(sim, s): sim.run("RUN(%s)" % s)
def db(sim, expr): return sim.run("return TradecraftDB.%s" % expr)
def chat_text(sim): return [re.sub(r'\|c[0-9a-fA-F]{8}|\|r', '', l) for l in chat(sim)]
def say_has(sim, t): return any(t in l for l in chat_text(sim))
def show(sim, which, a='Stamina +4', b='Strength +4'): return sim.run("return StaticPopup_Show('%s', '%s', '%s') ~= nil" % (which, a, b))
def point(sim, d='StaticPopup1'):
    """the first anchor of a box: (point, name of the frame it hangs on, its point, x, y)"""
    return sim.run("local p = %s._points[1]; return p.point, (p.rel._name or (p.rel == UIParent and 'UIParent') or (p.rel == ProfessionsFrame.CraftingPage.CreateButton and 'ENCHANT') or (p.rel == StaticPopup1 and 'StaticPopup1') or '?'), p.relPoint, p.x, p.y" % d)
def yes_x(sim, d='StaticPopup1'): return cx(sim, d + 'Button1')
def safe_show(sim, which): return sim.run("local ok = pcall(StaticPopup_Show, '%s', 'a', 'b'); return ok" % which) is True


def prof_world(dx=0, dy=0, **kw):
    """logged in, the Professions window open with the mouse on the Enchant button"""
    sim = build(**kw)
    sim.run("OPEN_PROFESSIONS(%s, %s); MOUSE_ON(ProfessionsFrame.CraftingPage.CreateButton)" % (dx, dy))
    return sim


BTN = 'ProfessionsFrame.CraftingPage.CreateButton'

# ====================================================================================================== 1. login
sim = build()
check('login: the settings are there with their defaults',
      db(sim, 'enabled') is True and db(sim, 'profession') is True and db(sim, 'trade') is True and db(sim, 'elsewhere') == 'mouse'
      and db(sim, 'alignYes') is True and db(sim, 'gap') == 6)
check('login: only settings are saved (no names of any kind)', sim.run("return KEYS(TradecraftDB)") == 'alignYes,elsewhere,enabled,gap,profession,trade')
check('login: both of the game\'s functions are followed', tuple(sim.run("return Tradecraft.Hooked()")) == (True, True))
check('login: the page is in the suite with a switch', sim.run("return MageSuite.registry.Tradecraft ~= nil and MageSuite.registry.Tradecraft.switch ~= nil") is True)
check('login: the dot is green', sim.run("local on = MageSuite.IsActive('Tradecraft'); return on") is True)
check('login: the page lists the commands', sim.run("return #MageSuite.registry.Tradecraft.commands") == 5)
sim.run("TAINT[_G] = { StaticPopup_Show = 'Tradecraft', TradecraftDB = 'Tradecraft', SLASH_TRADECRAFT1 = 'Tradecraft' }; CHAT = {}; MageSuite.TaintReport()")
txt = ' '.join(chat_text(sim))
check('login: the hub\'s taint check lists a game name that Tradecraft marked, and leaves its own names out', 'StaticPopup_Show' in txt and 'TradecraftDB' not in txt and 'SLASH_TRADECRAFT1' not in txt, txt)
sim.run("TAINT = {}; CHAT = {}")
new = sim.run("local n = {}; for k in pairs(_G) do if not GLOBALS_BEFORE[k] then n[#n + 1] = k end end; table.sort(n); return table.concat(n, ',')")
check('login: the only new globals are the addon\'s own', new == 'SLASH_TRADECRAFT1,SLASH_TRADECRAFT2,Tradecraft,TradecraftDB', new)
check('login: nothing was written into the game\'s question list or the Escape list',
      sim.run("return KEYS(StaticPopupDialogs) == DIALOGS_BEFORE and #UISpecialFrames == 0") is True)
check('login: no question open, nothing moved', sim.run("return Tradecraft.Last() == nil") is True)
names = sim.run("local t = {}; for k, v in pairs(TradecraftDB) do t[#t + 1] = tostring(v) end; return table.concat(t, ' ')")
check('login: nothing like a character or realm name in the saved data', 'Tester' not in names and 'Testrealm' not in names, names)
sim = prof_world()
sim.run("PLACES = 0; local orig = Tradecraft.Place; Tradecraft.Place = function(...) PLACES = PLACES + 1; return orig(...) end; FIRE('PLAYER_LOGIN'); FIRE('PLAYER_LOGIN')")
show(sim, 'REPLACE_TRADESKILL_ENCHANT')
n1 = int(sim.run("return PLACES")); run(sim, 0.1); n2 = int(sim.run("return PLACES"))
check('a second login event does not follow the game\'s functions a second time (placed once, and once more a moment later)', (n1, n2) == (1, 2), (n1, n2))

# ====================================================================================================== 2. which question is ours
kinds = sim.run("local t = {}; for _, n in ipairs({ 'REPLACE_TRADESKILL_ENCHANT', 'TRADE_REPLACE_ENCHANT', 'REPLACE_ENCHANT', 'TRADE_POTENTIAL_BIND_ENCHANT', 'QUIT', 'DELETE_ITEM', 'REPLACE_GLYPH', 'BIND_ENCHANT', 'replace_enchant' }) do t[#t + 1] = tostring(Tradecraft.KindOf(n)) end; return table.concat(t, ',')")
check('names: the three questions and nothing else', kinds == 'profession,trade,cast,nil,nil,nil,nil,nil,cast', kinds)
check('names: a number or nothing is not a name', sim.run("return Tradecraft.KindOf(nil) == nil and Tradecraft.KindOf(42) == nil") is True)

# ====================================================================================================== 3. Professions window: under the Enchant button
sim = prof_world()
check('window: the Enchant button is found', sim.run("local b, via = Tradecraft.EnchantButton(); return b == %s and via" % BTN) == 'ProfessionsFrame.CraftingPage.CreateButton')
check('window: the question opens', show(sim, 'REPLACE_TRADESKILL_ENCHANT') is True)
p = point(sim)
check('window: the box hangs on the bottom of the Enchant button, 6 pixels below it', tuple(p[:3]) == ('TOP', 'ENCHANT', 'BOTTOM') and near(p[4], -6), p)
bl, bb, br, bt = rect(sim, BTN)
dl, db_, dr, dt = rect(sim, 'StaticPopup1')
check('window: its top is 6 pixels under the button and it does not cover the button', near(dt, bb - 6) and dt < bb, (dt, bb))
check('window: the Yes button is straight below the Enchant button', near(yes_x(sim), cx(sim, BTN)), (yes_x(sim), cx(sim, BTN)))
check('window: the No button is to the right of Yes', cx(sim, 'StaticPopup1Button2') > yes_x(sim) + 100)
check('window: the box is on the screen', dl >= 0 and dr <= 1920 and db_ >= 0 and dt <= 1080)
check('window: it said nothing in the chat', len(chat(sim)) == 0, chat_text(sim))
last = sim.run("local l = Tradecraft.Last(); return l.mode, l.kind, l.via")
check('window: what was done is noted for /tcraft debug', tuple(last) == ('button', 'profession', 'ProfessionsFrame.CraftingPage.CreateButton'), last)
run(sim, 0.1)
check('window: a moment later it is still there', near(yes_x(sim), cx(sim, BTN)) and tuple(point(sim)[:3]) == ('TOP', 'ENCHANT', 'BOTTOM'))

# the game sizes the box after it has shown it: the Yes button is not where it was before that
sim = prof_world()
sim.run("BTNW = 150")
show(sim, 'REPLACE_TRADESKILL_ENCHANT')
check('layout: wider buttons (the game lays the box out after Show): Yes is still straight below the button', near(yes_x(sim), cx(sim, BTN)), (yes_x(sim), cx(sim, BTN)))
check('layout: the box was made wider (the game did that after Show)', near(rect(sim, 'StaticPopup1')[2] - rect(sim, 'StaticPopup1')[0], 350))
sim = prof_world()
show(sim, 'REPLACE_TRADESKILL_ENCHANT')
sim.run("BTNW = 170; StaticPopup_Resize(StaticPopup1)")
check('layout: the game lays it out again: Yes is off for a moment', not near(yes_x(sim), cx(sim, BTN), 1))
run(sim, 0.1)
check('layout: the second pass a moment later puts Yes straight below the button again', near(yes_x(sim), cx(sim, BTN)), (yes_x(sim), cx(sim, BTN)))

# the button moves with the window, and the box hangs on the button
sim = prof_world()
show(sim, 'REPLACE_TRADESKILL_ENCHANT')
sim.run("ProfessionsFrame:ClearAllPoints(); ProfessionsFrame:SetPoint('CENTER', UIParent, 'CENTER', -300, 50)")
check('window: the window is moved: the box comes along (it hangs on the button)', near(yes_x(sim), cx(sim, BTN)) and near(rect(sim, 'StaticPopup1')[3], rect(sim, BTN)[1] - 6))

# ====================================================================================================== 4. another box opens: the game puts every box at the top again
sim = prof_world()
show(sim, 'REPLACE_TRADESKILL_ENCHANT')
check('stack: a second box opens (Quit)', sim.run("return StaticPopup_Show('QUIT') ~= nil") is True)
check('stack: the question is put back under the Enchant button', near(yes_x(sim), cx(sim, BTN)) and tuple(point(sim)[:3]) == ('TOP', 'ENCHANT', 'BOTTOM'), point(sim))
p2 = point(sim, 'StaticPopup2')
check('stack: the other box hangs under the question, as the game made it', tuple(p2[:3]) == ('TOP', 'StaticPopup1', 'BOTTOM'), p2)
sim.run("ANSWER(StaticPopup2); StaticPopup_Show('DELETE_ITEM', 'the thing')")
check('stack: a third box later: the question is still under the button', near(yes_x(sim), cx(sim, BTN)))
check('stack: the other box was not moved by the addon', tuple(point(sim, 'StaticPopup2')[:3]) == ('TOP', 'StaticPopup1', 'BOTTOM'))

sim = prof_world()
sim.run("StaticPopup_Show('QUIT')")
show(sim, 'REPLACE_TRADESKILL_ENCHANT')
check('stack: the question is the second box: it is under the button, the first box stays at the top of the screen',
      near(yes_x(sim, 'StaticPopup2'), cx(sim, BTN)) and tuple(point(sim, 'StaticPopup1')[:3]) == ('TOP', 'UIParent', 'TOP') and near(point(sim, 'StaticPopup1')[4], -135), point(sim, 'StaticPopup1'))

# a box that is not the question is never touched
sim = prof_world()
sim.run("StaticPopup_Show('QUIT')")
p = point(sim)
check('other boxes: Quit stays where the game put it', tuple(p[:3]) == ('TOP', 'UIParent', 'TOP') and near(p[4], -135), p)
sim.run("ANSWER(StaticPopup1); StaticPopup_Show('TRADE_POTENTIAL_BIND_ENCHANT')")
check('other boxes: the bind question of a trade stays where the game put it', tuple(point(sim)[:3]) == ('TOP', 'UIParent', 'TOP'))
check('other boxes: nothing was noted', sim.run("return Tradecraft.Last() == nil") is True)

# ====================================================================================================== 5. an enchant cast at an item (the mouse decides)
sim = prof_world()
show(sim, 'REPLACE_ENCHANT')
check('cast: the mouse is over the Professions window: under the Enchant button', tuple(point(sim)[:3]) == ('TOP', 'ENCHANT', 'BOTTOM') and near(yes_x(sim), cx(sim, BTN)), point(sim))
sim.run("ANSWER(StaticPopup1); MOUSE(1500, 300)")
show(sim, 'REPLACE_ENCHANT')
p = point(sim)
check('cast: the mouse is somewhere else (a bag): below the mouse', tuple(p[:3]) == ('TOP', 'UIParent', 'BOTTOMLEFT'), p)
check('cast: the Yes button is straight below the mouse', near(yes_x(sim), 1500), yes_x(sim))
check('cast: the top of the box is 28 pixels under the mouse (22 + the gap of 6)', near(rect(sim, 'StaticPopup1')[3], 300 - 28), rect(sim, 'StaticPopup1'))
check('cast: the mouse is not on the box', not (rect(sim, 'StaticPopup1')[0] <= 1500 <= rect(sim, 'StaticPopup1')[2] and rect(sim, 'StaticPopup1')[1] <= 300 <= rect(sim, 'StaticPopup1')[3]))
check('cast: noted as "mouse", with the reason', tuple(sim.run("local l = Tradecraft.Last(); return l.mode, l.note")) == ('mouse', 'the mouse is not over the Professions window'))
run(sim, 0.1)
check('cast: the mouse moves on: the box stays where it was put', near(yes_x(sim), 1500))
sim.run("MOUSE(200, 900)")
sim.run("StaticPopup_Show('QUIT')")
check('cast: another box opens: the question stays below where the mouse was, not where the mouse is now', near(yes_x(sim), 1500))

sim = build()
sim.run("MOUSE(900, 500)")
show(sim, 'REPLACE_ENCHANT')
check('cast: no Professions window has been loaded at all: below the mouse', tuple(point(sim)[:3]) == ('TOP', 'UIParent', 'BOTTOMLEFT') and near(yes_x(sim), 900))
check('cast: the reason is noted', sim.run("return Tradecraft.Last().note") == 'no Enchant button found')

sim = prof_world()
sim.run("CLOSE_PROFESSIONS(); MOUSE(900, 500)")
show(sim, 'REPLACE_TRADESKILL_ENCHANT')
check('window closed: the Professions question comes to the mouse', tuple(point(sim)[:3]) == ('TOP', 'UIParent', 'BOTTOMLEFT') and near(yes_x(sim), 900))

# ====================================================================================================== 6. enchanting an item in a trade: under the trade window
sim = build()
sim.run("OPEN_TRADE(100, 150); MOUSE(150, 580)")
show(sim, 'TRADE_REPLACE_ENCHANT')
p = point(sim)
tl, tb, tr, tt = rect(sim, 'TradeFrame')
check('trade: the box hangs on the bottom of the trade window', tuple(p[:3]) == ('TOP', 'TradeFrame', 'BOTTOM') and near(p[4], -6), p)
check('trade: its top is 6 pixels under the window', near(rect(sim, 'StaticPopup1')[3], tb - 6))
check('trade: the Yes button is straight below the enchant slot', near(yes_x(sim), cx(sim, 'TradeRecipientItem7')), (yes_x(sim), cx(sim, 'TradeRecipientItem7')))
check('trade: the box is on the screen', rect(sim, 'StaticPopup1')[0] >= 0)
check('trade: noted as "trade"', sim.run("return Tradecraft.Last().mode") == 'trade')
sim.run("StaticPopup_Show('QUIT')")
check('trade: another box opens: it is still under the trade window', near(yes_x(sim), cx(sim, 'TradeRecipientItem7')))
sim = build()
sim.run("MOUSE(700, 400)")
show(sim, 'TRADE_REPLACE_ENCHANT')
check('trade: no trade window open: below the mouse', tuple(point(sim)[:3]) == ('TOP', 'UIParent', 'BOTTOMLEFT') and near(yes_x(sim), 700))
sim = build()
sim.run("OPEN_TRADE(100, 150); MOUSE(150, 580); OPEN_PROFESSIONS(0, 0)")
show(sim, 'TRADE_REPLACE_ENCHANT')
check('trade: the Professions window is open too: the trade question still goes under the trade window', tuple(point(sim)[:3]) == ('TOP', 'TradeFrame', 'BOTTOM'))

# ====================================================================================================== 7. switches
sim = prof_world()
sim.run("SlashCmdList.TRADECRAFT('off')")
show(sim, 'REPLACE_TRADESKILL_ENCHANT')
p = point(sim)
check('off: the game puts the question at the top of the screen', tuple(p[:3]) == ('TOP', 'UIParent', 'TOP') and near(p[4], -135), p)
check('off: the dot is grey', sim.run("local on = MageSuite.IsActive('Tradecraft'); return on") is False)
sim.run("ANSWER(StaticPopup1); MageSuite.registry.Tradecraft.switch.set(true)")
show(sim, 'REPLACE_TRADESKILL_ENCHANT')
check('on again (the switch in the suite): under the button', tuple(point(sim)[:3]) == ('TOP', 'ENCHANT', 'BOTTOM'))

sim = prof_world(); sim.run("TradecraftDB.profession = false")
show(sim, 'REPLACE_TRADESKILL_ENCHANT')
check('window switched off: the question comes to the mouse', tuple(point(sim)[:3]) == ('TOP', 'UIParent', 'BOTTOMLEFT') and near(yes_x(sim), cx(sim, BTN)))
check('window switched off: the reason is noted', sim.run("return Tradecraft.Last().note") == 'Professions window: switched off')
sim = prof_world(); sim.run("TradecraftDB.profession = false; TradecraftDB.elsewhere = 'game'")
show(sim, 'REPLACE_TRADESKILL_ENCHANT')
p = point(sim)
check('window switched off and "where the game puts it": not moved', tuple(p[:3]) == ('TOP', 'UIParent', 'TOP') and near(p[4], -135), p)
check('window switched off and "where the game puts it": noted as not moved', sim.run("return Tradecraft.Last().mode") == 'game')
sim = build(); sim.run("OPEN_TRADE(); TradecraftDB.trade = false; MOUSE(700, 400)")
show(sim, 'TRADE_REPLACE_ENCHANT')
check('trade switched off: the question comes to the mouse', tuple(point(sim)[:3]) == ('TOP', 'UIParent', 'BOTTOMLEFT') and near(yes_x(sim), 700))
sim = build(); sim.run("TradecraftDB.elsewhere = 'game'; MOUSE(1500, 300)")
show(sim, 'REPLACE_ENCHANT')
check('"where the game puts it" for everything else: a cast at an item is not moved', tuple(point(sim)[:3]) == ('TOP', 'UIParent', 'TOP'))
sim = prof_world(); sim.run("TradecraftDB.alignYes = false")
show(sim, 'REPLACE_TRADESKILL_ENCHANT')
check('Yes not aligned: the middle of the box is under the button', near(cx(sim, 'StaticPopup1'), cx(sim, BTN)) and not near(yes_x(sim), cx(sim, BTN), 10))
sim = prof_world(); sim.run("TradecraftDB.gap = 20")
show(sim, 'REPLACE_TRADESKILL_ENCHANT')
check('gap 20: the box is 20 pixels under the button', near(rect(sim, 'StaticPopup1')[3], rect(sim, BTN)[1] - 20))
sim = prof_world(); sim.run("TradecraftDB.gap = 0")
show(sim, 'REPLACE_TRADESKILL_ENCHANT')
check('gap 0: the box touches the bottom of the button and does not cover it', near(rect(sim, 'StaticPopup1')[3], rect(sim, BTN)[1]))

# ====================================================================================================== 8. edges of the screen
sim = prof_world(0, -210)
bb = rect(sim, BTN)[1]
show(sim, 'REPLACE_TRADESKILL_ENCHANT')
d = rect(sim, 'StaticPopup1')
p = point(sim)
check('edge: the button is almost at the bottom of the screen: the box goes above the button', tuple(p[:3]) == ('BOTTOM', 'ENCHANT', 'TOP'), (bb, p))
check('edge: above: 6 pixels over the button, on the screen, Yes still straight above the button', near(d[1], rect(sim, BTN)[3] + 6) and d[1] >= 0 and near(yes_x(sim), cx(sim, BTN)), d)
sim = prof_world(500, 0)
show(sim, 'REPLACE_TRADESKILL_ENCHANT')
d = rect(sim, 'StaticPopup1')
check('edge: the button is near the right edge: the box is pushed in, whole on the screen', d[2] <= 1916.01 and d[0] >= 0 and near(d[2], 1916), d)
check('edge: pushed in: still under the button', near(rect(sim, 'StaticPopup1')[3], rect(sim, BTN)[1] - 6))
sim = build(); sim.run("MOUSE(1915, 5)")
show(sim, 'REPLACE_ENCHANT')
d = rect(sim, 'StaticPopup1')
check('edge: the mouse is in the lower right corner: the box is pushed in on both sides', d[2] <= 1916.01 and d[1] >= 3.99, d)
sim = build(); sim.run("MOUSE(3, 1079)")
show(sim, 'REPLACE_ENCHANT')
d = rect(sim, 'StaticPopup1')
check('edge: the mouse is in the upper left corner: the box is pushed in', d[0] >= 3.99 and d[3] <= 1076.01, d)

# ====================================================================================================== 9. the game's own fields and lists are not touched
def fingerprint(enabled):
    s = prof_world()
    if not enabled:
        s.run("TradecraftDB.enabled = false")
    show(s, 'REPLACE_TRADESKILL_ENCHANT')
    return s.run("return KEYS(StaticPopup1) .. '|' .. KEYS(StaticPopup1.ButtonContainer) .. '|' .. KEYS(StaticPopup1Button1) .. '|' .. KEYS(StaticPopup1Button2) .. '|' .. KEYS(%s) .. '|' .. KEYS(ProfessionsFrame)" % BTN)
check('nothing is written into the boxes, their buttons or the Professions window', fingerprint(True) == fingerprint(False))
sim = prof_world(); show(sim, 'REPLACE_TRADESKILL_ENCHANT'); sim.run("StaticPopup_Show('QUIT'); StaticPopup_Hide('QUIT')")
check('nothing is written into the question list or the Escape list', sim.run("return KEYS(StaticPopupDialogs) == DIALOGS_BEFORE and #UISpecialFrames == 0") is True)
check('no error was kept', sim.run("return Tradecraft.lastError == nil") is True, sim.run("return Tradecraft.lastError"))
new = sim.run("local n = {}; for k in pairs(_G) do if not GLOBALS_BEFORE[k] then n[#n + 1] = k end end; table.sort(n); return table.concat(n, ',')")
check('after a whole session no more globals than at login (besides the windows the game makes)', set(new.split(',')) - {'ProfessionsFrame', 'SLASH_TRADECRAFT1', 'SLASH_TRADECRAFT2', 'Tradecraft', 'TradecraftDB'} == set(), new)

# ====================================================================================================== 10. the next question is decided again
sim = prof_world()
show(sim, 'REPLACE_TRADESKILL_ENCHANT')
sim.run("ANSWER(StaticPopup1); MOUSE(1500, 300)")
show(sim, 'REPLACE_ENCHANT')
check('again: the second question in the same box is decided again (mouse)', tuple(point(sim)[:3]) == ('TOP', 'UIParent', 'BOTTOMLEFT') and near(yes_x(sim), 1500))
sim.run("ANSWER(StaticPopup1); MOUSE_ON(%s)" % BTN)
show(sim, 'REPLACE_TRADESKILL_ENCHANT')
check('again: and the third one (button)', tuple(point(sim)[:3]) == ('TOP', 'ENCHANT', 'BOTTOM') and near(yes_x(sim), cx(sim, BTN)))
sim.run("StaticPopup_Show('QUIT'); ANSWER(StaticPopup2)")
sim.run("ANSWER(StaticPopup1); StaticPopup_Show('QUIT')")
check('again: the same box shows Quit afterwards: it is not put under the button', tuple(point(sim)[:3]) == ('TOP', 'UIParent', 'TOP'))
sim.run("StaticPopup_Show('DELETE_ITEM', 'x')")
check('again: a later box does not bring the old placing back', tuple(point(sim)[:3]) == ('TOP', 'UIParent', 'TOP'))

# ====================================================================================================== 11. the game is not what was expected
sim = prof_world(); sim.run("StaticPopup1.ButtonContainer = nil")
show(sim, 'REPLACE_TRADESKILL_ENCHANT')
check('no button container: the Yes button is found by its name', near(yes_x(sim), cx(sim, BTN)))
sim = prof_world(); sim.run("StaticPopup1.ButtonContainer = nil; StaticPopup1Button1 = nil")
ok = safe_show(sim, 'REPLACE_TRADESKILL_ENCHANT')
check('no Yes button anywhere: no error, the middle of the box is under the button', ok is True and near(cx(sim, 'StaticPopup1'), cx(sim, BTN)))
sim = prof_world(); sim.run("ProfessionsFrame.CraftingPage.CreateButton = nil")
sim.run("MOUSE(700, 400)")
ok = safe_show(sim, 'REPLACE_TRADESKILL_ENCHANT')
check('Enchant button not where it was: no error, below the mouse', ok is True and tuple(point(sim)[:3]) == ('TOP', 'UIParent', 'BOTTOMLEFT'))
sim = prof_world()
sim.run("ProfessionsFrame.CraftingPage = nil; CREATE_PROFESSION_ENCHANT = 'Enchant'")
sim.run("ProfessionsFrame.Tabs = CreateFrame('Frame', nil, ProfessionsFrame); ProfessionsFrame.Tabs:SetSize(50, 20); ProfessionsFrame.Tabs:SetPoint('TOPLEFT')")
found = sim.run("local b, via = Tradecraft.EnchantButton(); return b ~= nil and via")
check('Enchant button moved elsewhere in the window: found by its text', found == 'a button that says Enchant', found)
sim = prof_world(); sim.run("ProfessionsFrame.CraftingPage = nil; TradeSkillCreateButton = CreateFrame('Button', 'TradeSkillCreateButton', UIParent); TradeSkillCreateButton:SetSize(60, 20); TradeSkillCreateButton:SetPoint('CENTER', UIParent, 'CENTER', 0, -300); TradeSkillCreateButton:SetText('Create'); MOUSE_ON(TradeSkillCreateButton)")
show(sim, 'REPLACE_TRADESKILL_ENCHANT')
check('an older window (TradeSkillCreateButton): the box goes under that button', near(yes_x(sim), cx(sim, 'TradeSkillCreateButton')) and tuple(point(sim)[:2]) == ('TOP', 'TradeSkillCreateButton'), point(sim))
sim = prof_world(); sim.run("StaticPopup1.GetCenter = function() error('boom') end")
ok = safe_show(sim, 'REPLACE_TRADESKILL_ENCHANT')
check('a measuring call that fails: no error reaches the game', ok is True)
sim = prof_world(); sim.run("local orig = StaticPopup1.SetPoint; StaticPopup1.SetPoint = function(self, p, rel, ...) if rel == ProfessionsFrame.CraftingPage.CreateButton then error('boom') end return orig(self, p, rel, ...) end")
ok = safe_show(sim, 'REPLACE_TRADESKILL_ENCHANT')
check('placing that fails: no error reaches the game', ok is True)
sim = prof_world(); sim.run("function issecretvalue(v) return v == 777 end; GetCursorPosition = function() return 777, 777 end; ProfessionsFrame:Hide()")
ok = safe_show(sim, 'REPLACE_ENCHANT')
check('a mouse position that is secret: no error, the box is not moved', ok is True and tuple(point(sim)[:3]) == ('TOP', 'UIParent', 'TOP'), point(sim))
check('a mouse position that is secret: noted', 'no mouse position' in (sim.run("return Tradecraft.Last().note") or ''))
sim = prof_world(); sim.run("function issecretvalue(v) return v == 777 end; StaticPopup1.GetCenter = function() return 777, 777 end")
ok = safe_show(sim, 'REPLACE_TRADESKILL_ENCHANT')
check('a box position that is secret: no error', ok is True)
sim = build(ui=False)
check('without the page file: the addon still works', show(sim, 'REPLACE_TRADESKILL_ENCHANT') is True)

# the game loads the Professions window only when a profession is first opened
sim = build()
check('later load: before the window exists there is no button', sim.run("return Tradecraft.EnchantButton()") is None)
sim.run("OPEN_PROFESSIONS(0, 0); MOUSE_ON(%s)" % BTN)
show(sim, 'REPLACE_TRADESKILL_ENCHANT')
check('later load: once the window is there the box goes under the button', near(yes_x(sim), cx(sim, BTN)))

# ====================================================================================================== 12. the preview box
sim = prof_world()
sim.run("CHAT = {}; SlashCmdList.TRADECRAFT('test')")
pv = "Tradecraft.PreviewFrame()"
check('test: a preview box is shown', sim.run("return %s ~= nil and %s:IsShown()" % (pv, pv)) is True)
check('test: it hangs under the Enchant button with Yes straight below it', near(cx(sim, pv + '.ButtonContainer.Button1'), cx(sim, BTN)) and near(rect(sim, pv)[3], rect(sim, BTN)[1] - 6))
check('test: it says where it is', say_has(sim, 'preview box: under the Enchant button'), chat_text(sim))
check('test: it is not one of the game\'s boxes', sim.run("return %s ~= StaticPopup1 and Tradecraft.KindOf(%s.which) == nil" % (pv, pv)) is True)
check('test: no question of the game was opened', sim.run("return StaticPopup_FindVisible('REPLACE_TRADESKILL_ENCHANT') == nil and not StaticPopup1:IsShown()") is True)
run(sim, 11)
check('test: it goes away by itself after ten seconds', sim.run("return not %s:IsShown()" % pv) is True)
sim.run("SlashCmdList.TRADECRAFT('test')")
sim.run("%s.ButtonContainer.Button1:Click()" % pv)
check('test: a click on Yes closes it (and does nothing else)', sim.run("return not %s:IsShown()" % pv) is True)
sim.run("SlashCmdList.TRADECRAFT('test')")
sim.run("%s.ButtonContainer.Button2:Click()" % pv)
check('test: a click on No closes it', sim.run("return not %s:IsShown()" % pv) is True)
sim.run("CHAT = {}; CLOSE_PROFESSIONS(); OPEN_TRADE(100, 150); SlashCmdList.TRADECRAFT('test')")
check('test: with a trade open it goes under the trade window', say_has(sim, 'preview box: under the trade window') and near(cx(sim, pv + '.ButtonContainer.Button1'), cx(sim, 'TradeRecipientItem7')), chat_text(sim))
sim.run("CHAT = {}; CLOSE_TRADE(); MOUSE(800, 600); SlashCmdList.TRADECRAFT('test')")
check('test: with nothing open it is below the mouse and says what to open', say_has(sim, 'preview box: below the mouse') and say_has(sim, 'Open the Professions window'), chat_text(sim))
sim.run("TradecraftDB.elsewhere = 'game'; CHAT = {}; SlashCmdList.TRADECRAFT('test')")
check('test: "where the game puts it": at the top of the screen, and says so', say_has(sim, 'not moved') and near(cx(sim, pv), 960), chat_text(sim))
run(sim, 11)
sim.run("CHAT = {}; SlashCmdList.TRADECRAFT('off'); CHAT = {}; SlashCmdList.TRADECRAFT('test')")
check('test: switched off: no box, a remark', say_has(sim, 'switched off') and sim.run("return not %s:IsShown()" % pv) is True, chat_text(sim))

# ====================================================================================================== 13. slash commands and the page
sim = prof_world()
sim.run("CHAT = {}; SlashCmdList.TRADECRAFT('')")
check('/tcraft: status tells where the question goes', say_has(sim, 'under the Enchant button') and say_has(sim, 'under the trade window') and say_has(sim, 'below the mouse'), chat_text(sim))
check('/tcraft: status says the button is open', say_has(sim, 'The Enchant button is open now'))
sim.run("CHAT = {}; CLOSE_PROFESSIONS(); SlashCmdList.TRADECRAFT('status')")
check('/tcraft: status says how to see the real spot', say_has(sim, 'Open the Professions window'))
sim.run("CHAT = {}; SlashCmdList.TRADECRAFT('help')")
check('/tcraft help', len(chat_text(sim)) == 1 and '/tcraft test' in chat_text(sim)[0])
sim.run("CHAT = {}; SlashCmdList.TRADECRAFT('what')")
check('/tcraft what: unknown', say_has(sim, 'unknown command'))
sim.run("CHAT = {}; SlashCmdList.TRADECRAFT('off')")
check('/tcraft off', db(sim, 'enabled') is False and say_has(sim, 'off.'))
sim.run("CHAT = {}; SlashCmdList.TRADECRAFT('status')")
check('/tcraft: status when off', say_has(sim, 'switched off'))
sim.run("CHAT = {}; SlashCmdList.TRADECRAFT('on')")
check('/tcraft on', db(sim, 'enabled') is True)
sim.run("TradecraftDB.gap = 30; TradecraftDB.trade = false; TradecraftDB.elsewhere = 'game'; SlashCmdList.TRADECRAFT('off'); SlashCmdList.TRADECRAFT('reset')")
check('/tcraft reset: the defaults are back, on / off stays', db(sim, 'gap') == 6 and db(sim, 'trade') is True and db(sim, 'elsewhere') == 'mouse' and db(sim, 'enabled') is False)
sim.run("SlashCmdList.TRADECRAFT('on'); OPEN_PROFESSIONS(0, 0); MOUSE_ON(%s)" % BTN)
show(sim, 'REPLACE_TRADESKILL_ENCHANT')
sim.run("CHAT = {}; SlashCmdList.TRADECRAFT('debug')")
txt = '\n'.join(chat_text(sim))
check('/tcraft debug: the hooks, the window, the button, the last question', 'StaticPopup_Show yes' in txt and 'StaticPopup_SetUpPosition yes' in txt and 'Professions window: open' in txt
      and 'Enchant button: found (ProfessionsFrame.CraftingPage.CreateButton)' in txt and 'text "Enchant"' in txt and 'last question: REPLACE_TRADESKILL_ENCHANT (profession): under the Enchant button' in txt, txt)
check('/tcraft debug: the offset of the Yes button and the anchor', 'the Yes button is 65 to the left' in txt and 'anchored: TOP of the question to BOTTOM of' in txt, txt)
sim = build()
sim.run("CHAT = {}; SlashCmdList.TRADECRAFT('debug')")
txt = '\n'.join(chat_text(sim))
check('/tcraft debug: before the window was ever opened', 'not loaded yet' in txt and 'Enchant button: not found' in txt and 'no replace-enchant question has come up' in txt, txt)
check('/tcraft debug: no boxes yet: the list of boxes is left out', 'the last boxes' not in txt, txt)
sim = build()
for w in ['QUIT', 'DELETE_ITEM', 'REPLACE_TRADESKILL_ENCHANT', 'QUIT', 'TRADE_POTENTIAL_BIND_ENCHANT', 'DELETE_ITEM', 'QUIT', 'REPLACE_ENCHANT']:
    sim.run("StaticPopup_Show('%s', 'a', 'b'); StaticPopup_Hide('%s')" % (w, w))
names = sim.run("return table.concat(Tradecraft.Recent(), ',')")
check('recent boxes: the last six names of the game\'s boxes, oldest first', names == 'REPLACE_TRADESKILL_ENCHANT,QUIT,TRADE_POTENTIAL_BIND_ENCHANT,DELETE_ITEM,QUIT,REPLACE_ENCHANT', names)
sim.run("CHAT = {}; SlashCmdList.TRADECRAFT('debug')")
check('/tcraft debug: lists the last boxes the game showed', any('the last boxes the game showed: REPLACE_TRADESKILL_ENCHANT, QUIT' in l for l in chat_text(sim)), chat_text(sim))
sim = build()
sim.run("TradecraftDB = nil; Tradecraft.DB = function() return nil end; CHAT = {}; SlashCmdList.TRADECRAFT('status')")
check('commands before login say that the game is not ready', say_has(sim, 'not ready yet'))

sim = prof_world()
labels = sim.run("local t = {}; for _, o in ipairs(MageSuite.registry.Tradecraft.options()) do t[#t + 1] = o.type .. ':' .. (o.label or '') end; return table.concat(t, '|')")
check('page: headers, the two switches, the choice, the look-and-feel settings, the preview and help buttons',
      all(s in labels for s in ['header:Where the question goes', 'toggle:Professions window: under the Enchant button', 'toggle:Enchanting in a trade: under the trade window',
                                'choice:Any other time', 'toggle:Yes button straight below the button', 'stepper:Distance from the button (pixels)',
                                'button:Show a preview box', 'button:Show status in the chat', 'button:This addon\'s settings back to default']), labels)


def opt(sim, label):
    return "(function() for _, o in ipairs(MageSuite.registry.Tradecraft.options()) do if o.label == %r then return o end end end)()" % label


sim.run("local o = %s; o.set(false)" % opt(sim, 'Professions window: under the Enchant button'))
check('page: the window switch', db(sim, 'profession') is False and sim.run("return %s.get()" % opt(sim, 'Professions window: under the Enchant button')) is False)
sim.run("local o = %s; o.set(false)" % opt(sim, 'Enchanting in a trade: under the trade window'))
check('page: the trade switch', db(sim, 'trade') is False)
sim.run("%s.set('Where the game puts it')" % opt(sim, 'Any other time'))
check('page: "Where the game puts it"', db(sim, 'elsewhere') == 'game' and sim.run("return %s.get()" % opt(sim, 'Any other time')) == 'Where the game puts it')
sim.run("%s.set('Below the mouse')" % opt(sim, 'Any other time'))
check('page: "Below the mouse"', db(sim, 'elsewhere') == 'mouse' and sim.run("return %s.get()" % opt(sim, 'Any other time')) == 'Below the mouse')
sim.run("%s.set(14)" % opt(sim, 'Distance from the button (pixels)'))
check('page: the gap', db(sim, 'gap') == 14)
sim.run("%s.set(false)" % opt(sim, 'Yes button straight below the button'))
check('page: the Yes alignment', db(sim, 'alignYes') is False)
sim.run("CHAT = {}; %s.func()" % opt(sim, 'Show status in the chat'))
check('page: the status button', len(chat_text(sim)) > 0)
sim.run("%s.func()" % opt(sim, "This addon's settings back to default"))
check('page: the reset button', db(sim, 'gap') == 6 and db(sim, 'alignYes') is True and db(sim, 'profession') is True)
sim.run("CHAT = {}; %s.func()" % opt(sim, 'Show a preview box'))
check('page: the preview button', say_has(sim, 'preview box'))
step = sim.run("local o = %s; return o.min, o.max, o.step" % opt(sim, 'Distance from the button (pixels)'))
check('page: the gap goes from 0 to 40', tuple(step) == (0, 40, 2), step)

# ====================================================================================================== 14. settings of an earlier session
sim = build(saved="{ enabled = true, gap = 12, alignYes = false, profession = true, trade = true, elsewhere = 'game', extra = 5 }")
check('saved: an earlier session\'s settings are kept', db(sim, 'gap') == 12 and db(sim, 'alignYes') is False and db(sim, 'elsewhere') == 'game')
sim = build(saved="{ gap = 3 }")
check('saved: settings that are missing get their defaults', db(sim, 'gap') == 3 and db(sim, 'enabled') is True and db(sim, 'trade') is True and db(sim, 'elsewhere') == 'mouse')

print('\n%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
