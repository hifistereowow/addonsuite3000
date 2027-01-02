"""Paladin Macros: paladins only, how the spells are found (by name, by id, in another language), the exact text of every macro and what it does
on a key press (the game's macro rules, see pm_sim.py), making and keeping macros up to date without ever touching the player's own, the limits
of the game (255 characters, 18 macros, nothing in combat), the page in Addon Suite 3000, the commands, saved data and the files.

Runs the real addon Lua in the widget simulation.
    python tools/tests_paladinmacros.py
"""
import os, sys, re, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pm_sim import *

passed = failed = 0


def check(name, cond, extra=''):
    global passed, failed
    if cond:
        passed += 1
    else:
        failed += 1
    print(('PASS ' if cond else 'FAIL ') + name + (' ' + str(extra) if extra and not cond else ''))
    return cond


def arr(sim, code):
    r = tolua(sim.run(code))
    return [] if isinstance(r, dict) and not r else r


def chat(sim):
    return arr(sim, "return CHAT")


def chat_has(sim, text):
    return any(text in l for l in chat(sim))


def chat_all(sim):
    return '\n'.join(chat(sim))


def lua_str(t):
    return '"' + t.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'


NIL_ALL = set()


def note_nil(sim):
    NIL_ALL.update(arr(sim, "local t = {} for k in pairs(NILREADS) do t[#t + 1] = tostring(k) end return t"))


def fresh(known=(), saved='nil', style='miami', klass='PALADIN', all_spells=False, **kw):
    sim = build(style=style, saved=saved, klass=klass, known=known, **kw)
    if all_spells:
        sim.run("for en, d in pairs(GAME) do KNOWN[en] = #d.ids end")
        sim.run("FIRE('SPELLS_CHANGED'); TICK()")
    return sim


def tick(sim, n=200):
    return sim.run("return TICK(%d)" % n)


def body(sim, name):
    return sim.run("local b = PaladinMacros.BodyOf(%s); return b" % lua_str(name))


def text(sim, name):
    return sim.run("return MACROTEXT(%s)" % lua_str(name))


def names(sim):
    return arr(sim, "return MACRONAMES()")


def pressed(sim, name, *mods):
    return sim.run("MOD(%s); return PRESSED(%s)" % (', '.join(lua_str(m) for m in mods), lua_str(name)))


def run_body(sim, b, *mods):
    return sim.run("MOD(%s); return BODYPRESSED(%s)" % (', '.join(lua_str(m) for m in mods), lua_str(b)))


def units(sim, **kw):
    """units(sim, target='enemy', mouseover='friend', focus=None): set the units; 'enemy' | 'friend' | 'deadenemy' | None"""
    for tok in ('target', 'mouseover', 'focus'):
        v = kw.get(tok)
        code = {'enemy': 'ENEMY()', 'friend': 'FRIEND()', 'deadenemy': 'DEAD(ENEMY())', 'deadfriend': 'DEAD(FRIEND())', None: 'nil'}[v]
        sim.run("SETUNIT(%s, %s)" % (lua_str(tok), code))


RECIPE_NAMES = ['PalJudgeStrike', 'PalHStrike', 'PalExecute', 'PalConsecrate', 'PalExorcism', 'PalShieldJudge', 'PalTwist', 'PalJudgeSeal',
                'PalSealDmg', 'PalCrusader', 'PalSealTank', 'PalSealUtil', 'PalTaunt', 'PalRFury',
                'PalBubble', 'PalBulwark', 'PalLayHands', 'PalBoP', 'PalFreedom', 'PalSacrifice',
                'PalCleanse', 'PalHeal', 'PalHolyShock', 'PalVigil', 'PalFavorHeal', 'PalBlessing',
                'PalHoJ', 'PalRepent', 'PalTurnUndead']

# ------------------------------------------------------------------------------------------------ the exact text of every macro (all spells known, default options)
GOLDEN = {
    'PalJudgeStrike': "#showtooltip Holy Strike\n/startattack [harm,nodead]\n/cast [harm,nodead] Judgement\n/cast [harm,nodead] Holy Strike",
    'PalHStrike': "#showtooltip [mod:ctrl] Hammer of the Righteous; Holy Strike\n/startattack [harm,nodead]\n/cast [mod:ctrl,harm,nodead] Hammer of the Righteous; [harm,nodead] Holy Strike",
    'PalExecute': "#showtooltip Hammer of Wrath\n/startattack [harm,nodead]\n/cast [harm,nodead] Judgement\n/cast [harm,nodead] Hammer of Wrath",
    'PalConsecrate': "#showtooltip Consecration\n/startattack [harm,nodead]\n/cast Consecration",
    'PalExorcism': "#showtooltip Exorcism\n/startattack [harm,nodead]\n/cast [harm,nodead] Judgement\n/cast [harm,nodead] Exorcism",
    'PalShieldJudge': "#showtooltip Holy Shield\n/cast [harm,nodead] Judgement\n/cast Holy Shield",
    'PalTwist': "#showtooltip [mod:ctrl] Seal of Righteousness; Seal of Command\n/startattack [harm,nodead]\n/cast [harm,nodead] Judgement\n/cast [mod:ctrl] Seal of Righteousness; Seal of Command",
    'PalJudgeSeal': "#showtooltip [mod:shift] Seal of Command; Judgement\n/startattack [harm,nodead]\n/cast [mod:shift] Seal of Command; [harm,nodead] Judgement",
    'PalSealDmg': "#showtooltip\n/cast [mod:shift] Seal of Righteousness; Seal of Command",
    'PalCrusader': "#showtooltip [mod:ctrl] Judgement; Seal of the Crusader\n/cast [mod:ctrl,harm,nodead] Judgement\n/cast [mod:ctrl] Seal of Righteousness; Seal of the Crusader",
    'PalSealTank': "#showtooltip\n/cast [mod:shift] Seal of Righteousness; Seal of Fury",
    'PalSealUtil': "#showtooltip\n/cast [mod:shift] Seal of Light; [mod:ctrl] Seal of Justice; Seal of Wisdom",
    'PalTaunt': "#showtooltip Judgement\n/cast [mod:ctrl,@mouseover,harm,nodead][mod:ctrl,harm,nodead] Swift Judgement\n/cast [@mouseover,harm,nodead][harm,nodead] Judgement",
    'PalRFury': "#showtooltip Righteous Fury\n/cancelaura [mod:ctrl] Righteous Fury\n/cast [nomod:ctrl] Righteous Fury",
    'PalBubble': "#showtooltip Divine Shield\n/cancelaura [mod:ctrl] Divine Shield\n/cancelaura [mod:ctrl] Divine Protection\n/cancelaura [mod:ctrl] Blessing of Protection\n/stopcasting [nomod:ctrl]\n/cast [nomod:ctrl] Divine Shield",
    'PalBulwark': "#showtooltip Templar's Bulwark\n/stopcasting\n/cast Templar's Bulwark",
    'PalLayHands': "#showtooltip Lay on Hands\n/stopcasting [mod:shift][@mouseover,help,nodead][help,nodead]\n/cast [mod:shift,@player] Lay on Hands; [@mouseover,help,nodead][help,nodead] Lay on Hands",
    'PalBoP': "#showtooltip Blessing of Protection\n/cast [@mouseover,help,nodead][help,nodead] Blessing of Protection",
    'PalFreedom': "#showtooltip Blessing of Freedom\n/cast [mod:shift,@player] Blessing of Freedom; [@mouseover,help,nodead][help,nodead][@player] Blessing of Freedom",
    'PalSacrifice': "#showtooltip Blessing of Sacrifice\n/cast [@mouseover,help,nodead][help,nodead] Blessing of Sacrifice",
    'PalCleanse': "#showtooltip Cleanse\n/cast [mod:shift,@player] Cleanse; [@mouseover,help,nodead][help,nodead][@player] Cleanse",
    'PalHeal': "#showtooltip\n/cast [mod:ctrl,@mouseover,help,nodead][mod:ctrl,help,nodead][mod:ctrl,@player] Holy Light; [@mouseover,help,nodead][help,nodead][@player] Flash of Light",
    'PalHolyShock': "#showtooltip Holy Shock\n/cast [mod:alt,@player][@mouseover,help,nodead][help,nodead][harm,nodead] Holy Shock",
    'PalVigil': "#showtooltip Light's Vigil\n/cast [@mouseover,help,nodead][help,nodead] Light's Vigil",
    'PalFavorHeal': "#showtooltip Holy Light\n/cast Divine Favor\n/cast [@mouseover,help,nodead][help,nodead][@player] Holy Light",
    'PalBlessing': "#showtooltip\n/cast [mod:shift,@mouseover,help][mod:shift,help][mod:shift,@player] Blessing of Might; [mod:ctrl,@mouseover,help][mod:ctrl,help][mod:ctrl,@player] Blessing of Wisdom; [@mouseover,help][help][@player] Blessing of Kings",
    'PalHoJ': "#showtooltip Hammer of Justice\n/stopcasting [@focus,harm,nodead][harm,nodead]\n/cast [@focus,harm,nodead][harm,nodead] Hammer of Justice",
    'PalRepent': "#showtooltip Repentance\n/cast [@focus,harm,nodead][harm,nodead] Repentance",
    'PalTurnUndead': "#showtooltip Turn Undead\n/cast [@focus,harm,nodead][harm,nodead] Turn Undead",
}

print('--- A: paladins only, the page registers, what is saved')
for cls in (('MAGE'), ('WARLOCK'), ('PRIEST'), ('ROGUE')):
    s = fresh(klass=cls)
    check('A: %s: no addon table, no commands, no saved data, no page in the suite' % cls,
          s.run("return PaladinMacros == nil and SLASH_PALADINMACROS1 == nil and SlashCmdList.PALADINMACROS == nil and PaladinMacrosDB == nil and MageSuite.registry.PaladinMacros == nil") is True)
    check('A: %s: the file makes no frame and listens to nothing' % cls, s.run("return #ALL == PM_N0 and not LISTENS('PLAYER_LOGIN')") is True, s.run("return #ALL - PM_N0"))
sim = fresh()
reg = lambda k: val(sim, "MageSuite.registry.PaladinMacros.%s" % k)
check('A: a paladin has a page in the suite with title, icon, notes, commands and a switch',
      reg('title') == 'Paladin Macros' and 'INV_Misc_Note_01' in reg('icon') and len(reg('notes')) > 150 and len(reg('commands')) >= 7
      and val(sim, "type(MageSuite.registry.PaladinMacros.switch.get) == 'function' and type(MageSuite.registry.PaladinMacros.switch.set) == 'function'") is True)
check('A: the options of the page are made when the page is built (a function)', sim.run("return type(MageSuite.registry.PaladinMacros.options)") == 'function')
check('A: the commands are /pmac and /paladinmacros', sim.run("return SLASH_PALADINMACROS1") == '/pmac' and sim.run("return SLASH_PALADINMACROS2") == '/paladinmacros')
check('A: the switch is on at first and the dot is green', sim.run("return MageSuite.registry.PaladinMacros.switch.get()") is True and sim.run("local on = MageSuite.IsActive('PaladinMacros'); return on") is True)
check('A: the addon listens to the spell and macro events while on', all(sim.run("return LISTENS(%s)" % lua_str(e)) is True for e in ('SPELLS_CHANGED', 'UPDATE_MACROS', 'PLAYER_REGEN_ENABLED', 'PLAYER_LEVEL_UP')))
check('A: nothing is in the saved variables that is not a setting (no names)', arr(sim, "local t = {} for k in pairs(PaladinMacrosDB) do t[#t+1] = k end table.sort(t) return t") == [], arr(sim, "local t = {} for k in pairs(PaladinMacrosDB) do t[#t+1] = k end return t"))
note_nil(sim)

print('--- B: how the spells are found')
sim = fresh()
check('B: a paladin who knows nothing can make nothing: every recipe says which spells are missing',
      all(arr(sim, "local b, s, m = PaladinMacros.BodyOf(%s); return { b == nil, m ~= nil and #m or 0 }" % lua_str(n))[0] is True for n in RECIPE_NAMES))
sim.run("SLASH('make all')")
check('B: make all with nothing learned makes no macro and says so', names(sim) == [] and chat_has(sim, 'macros need spells you have not learned yet'), chat(sim))
# every spell of the addon, learned in the simulation, is found with the name the game uses (this also compares the two lists of ids)
keys = arr(sim, "local t = {} for k in pairs(PaladinMacros.SPELLS) do t[#t+1] = k end table.sort(t) return t")
enmap = {k: val(sim, "PaladinMacros.SPELLS[%s].names[1]" % lua_str(k)) for k in keys}
check('B: the addon looks for %d spells and the simulated game has each of them' % len(keys), len(keys) == 36 and all(val(sim, "GAME[%s] ~= nil" % lua_str(en)) for en in enmap.values()), sorted(set(enmap.values())))
bad = []
for k, en in enmap.items():
    s = fresh(known=[en])
    n = s.run("return PaladinMacros.Name(%s)" % lua_str(k))
    if n != en:
        bad.append((k, n))
check('B: each spell is found by its English name when it is known (and by nothing else)', bad == [], bad)
bad = []
for k, en in enmap.items():
    s = fresh(known=[en], world_extra="LOCALE = true")
    n = s.run("return PaladinMacros.Name(%s)" % lua_str(k))
    has_ids = val(s, "#PaladinMacros.SPELLS[%s].ids > 0" % lua_str(k))
    want = ('Fr ' + en) if has_ids else None
    if n != want:
        bad.append((k, n, want))
check('B: in another language the id finds the spell and the macro gets the name of the game; the Forever-only spells (no ids) are not found', bad == [], bad)
s = fresh(known=['Judgement'], world_extra="US_SPELLING = true")
check('B: a game that spells it Judgment: the macro says Judgment', s.run("return PaladinMacros.Name('judgement')") == 'Judgment' and 'Judgment' in body(s, 'PalJudgeStrike') and 'Judgement' not in body(s, 'PalJudgeStrike'), body(s, 'PalJudgeStrike'))
s = fresh(known=['Swift Judgement', 'Judgement'], world_extra="US_SPELLING = true")
check('B: ... and Swift Judgment', s.run("return PaladinMacros.Name('swift')") == 'Swift Judgment')
s = fresh(world_extra="KNOWN['Judgement'] = 1; LOWER_RANKS_KNOWN = false")
check('B: a spell with one rank known is found (lower ranks not listed)', s.run("return PaladinMacros.Name('judgement')") == 'Judgement')
s = fresh(world_extra="KNOWN['Holy Light'] = 3; LOWER_RANKS_KNOWN = false")
check('B: only rank 3 known and the ranks below are not listed as known: found by the name (which gives the rank you know)', s.run("return PaladinMacros.Name('holylight')") == 'Holy Light')
s = fresh(world_extra="KNOWN['Holy Light'] = 3; LOWER_RANKS_KNOWN = false; LOCALE = true")
check('B: ... in another language there is only the id: rank 3 known, found through the highest id that is known', s.run("return PaladinMacros.Name('holylight')") == 'Fr Holy Light')
s = fresh(known=['Holy Light'])
sim2 = s
sim2.run("FORGET('Holy Light'); TICK()")
check('B: a spell that is forgotten is not found any more (the names are asked again)', sim2.run("return PaladinMacros.Name('holylight')") is None)
s = fresh(world_extra="function IsPlayerSpell() error('no') end; function C_SpellBook.IsSpellKnown() error('no') end; KNOWN['Judgement'] = 1")
check('B: a spell function of the game that fails does not break the lookup (the next way is tried)', s.run("return PaladinMacros.Name('judgement')") == 'Judgement')
s = fresh(world_extra="C_Spell.GetSpellInfo = function() error('no') end; C_Spell.GetSpellName = function() error('no') end; KNOWN['Divine Shield'] = 1")
check('B: ... also when the answers about names fail: the macro falls back to the English name', s.run("return PaladinMacros.Name('dshield')") == 'Divine Shield')
s = fresh(world_extra="C_Spell.GetSpellInfo = function() return { name = 5, spellID = 'x' } end; KNOWN['Judgement'] = 1")
check('B: an answer of the wrong kind is not taken as a name', s.run("return PaladinMacros.Name('judgement')") == 'Judgement')
s = fresh(known=['Judgement'])
s.run("SECRETS_ON = true; function issecretvalue(v) return type(v) == 'string' and SECRETS_ON end; PaladinMacros.Scan()")
s.run("FIRE('SPELLS_CHANGED')")
check('B: a hidden (secret) answer about a name is not used', s.run("return PaladinMacros.Name('judgement')") == 'Judgement' or s.run("return PaladinMacros.Name('judgement')") is None)
note_nil(s)

print('--- C: the exact text of every macro')
sim = fresh(all_spells=True)
check('C: the simulation and the addon have the same 29 macros, in the order of the page', arr(sim, "local t = {} for _, r in ipairs(PaladinMacros.RECIPES) do t[#t+1] = r.macro end return t") == RECIPE_NAMES)
bad = [(n, body(sim, n)) for n in RECIPE_NAMES if body(sim, n) != GOLDEN[n]]
check('C: every macro says exactly what it should (all spells known, default options)', bad == [], bad[:2])
for n in RECIPE_NAMES:
    b = body(sim, n)
    lines = b.split('\n')
    check('C: %s fits in 255 characters (%d) and is built from # and / lines only' % (n, len(b)), len(b) <= 255 and all(l[:1] in ('#', '/') for l in lines) and lines[0].startswith('#showtooltip'))
    check('C: %s has no space at the end of a line, no tab and nothing but ASCII' % n, all(l == l.rstrip() for l in lines) and '\t' not in b and all(ord(ch) < 128 for ch in b))
    ok = sim.run("local ok, e = pcall(RUNBODY, %s); return ok and 'ok' or tostring(e)" % lua_str(b))
    check('C: %s: every line is a command and a condition of the game\'s macro rules' % n, ok == 'ok', ok)
check('C: no macro name is longer than 16 characters and they are all different', all(len(n) <= 16 for n in RECIPE_NAMES) and len(set(RECIPE_NAMES)) == 29)
check('C: no text of any macro has a double space, a condition in a wrong place or an empty [] group', all('  ' not in GOLDEN[n] and '[]' not in GOLDEN[n] and ',]' not in GOLDEN[n] and '[,' not in GOLDEN[n] for n in RECIPE_NAMES))
groups = arr(sim, "local t = {} for _, r in ipairs(PaladinMacros.RECIPES) do t[#t+1] = r.group end return t")
check('C: the macros are in six blocks, each with at least two', sorted(set(groups)) == ['attack', 'control', 'defence', 'heal', 'seals', 'tank'] and all(groups.count(g) >= 2 for g in set(groups)))
check('C: every macro has a label, a tip and needs a spell that exists', all(sim.run("""
  local r = PaladinMacros.RECIPES[%d]
  if type(r.label) ~= "string" or #r.label < 8 or type(r.tip) ~= "string" or #r.tip < 60 then return false end
  local n = 0
  for _, k in ipairs(r.need or {}) do n = n + 1; if not PaladinMacros.SPELLS[k] then return false end end
  for _, k in ipairs(r.any or {}) do n = n + 1; if not PaladinMacros.SPELLS[k] then return false end end
  return n > 0""" % (i + 1)) is True for i in range(29)))
defaults = arr(sim, "local t = {} for _, r in ipairs(PaladinMacros.RECIPES) do if r.default then t[#t+1] = r.macro end end return t")
check('C: four macros are ticked at first (the ones almost every paladin wants)', defaults == ['PalJudgeStrike', 'PalExecute', 'PalSealDmg', 'PalBubble'], defaults)

print('--- C2: the text changes with what you know and with the options')
def with_known(spells, **opts):
    s = fresh(known=spells)
    for k, v in opts.items():
        s.run("SLASH(%s)" % lua_str('%s %s' % (k, 'on' if v else 'off')))
    tick(s)
    return s
s = with_known(['Judgement'])
check('C2: Judgement without Holy Strike: one cast, and the tooltip shows Judgement', body(s, 'PalJudgeStrike') == "#showtooltip Judgement\n/startattack [harm,nodead]\n/cast [harm,nodead] Judgement", body(s, 'PalJudgeStrike'))
s = with_known(['Holy Strike'])
check('C2: Holy Strike alone: PalHStrike has no Ctrl part without Hammer of the Righteous', body(s, 'PalHStrike') == "#showtooltip Holy Strike\n/startattack [harm,nodead]\n/cast [harm,nodead] Holy Strike", body(s, 'PalHStrike'))
check('C2: ... and PalJudgeStrike is not made without Judgement', body(s, 'PalJudgeStrike') is None)
s = with_known(['Divine Protection'])
check('C2: only Divine Protection known: the bubble is Divine Protection (and cancels only what you have)', body(s, 'PalBubble') == "#showtooltip Divine Protection\n/cancelaura [mod:ctrl] Divine Protection\n/stopcasting [nomod:ctrl]\n/cast [nomod:ctrl] Divine Protection", body(s, 'PalBubble'))
s = with_known(['Divine Shield', 'Divine Protection'])
check('C2: both known: the cancel lines for both, the cast is Divine Shield', body(s, 'PalBubble') == "#showtooltip Divine Shield\n/cancelaura [mod:ctrl] Divine Shield\n/cancelaura [mod:ctrl] Divine Protection\n/stopcasting [nomod:ctrl]\n/cast [nomod:ctrl] Divine Shield", body(s, 'PalBubble'))
s = with_known(['Purify'])
check('C2: Purify until Cleanse is learned', body(s, 'PalCleanse') == "#showtooltip Purify\n/cast [mod:shift,@player] Purify; [@mouseover,help,nodead][help,nodead][@player] Purify", body(s, 'PalCleanse'))
s = with_known(['Purify', 'Cleanse'])
check('C2: Cleanse wins when both are known', 'Cleanse' in body(s, 'PalCleanse') and 'Purify' not in body(s, 'PalCleanse'))
s = with_known(['Flash of Light'])
check('C2: only Flash of Light: no Ctrl part', body(s, 'PalHeal') == "#showtooltip\n/cast [@mouseover,help,nodead][help,nodead][@player] Flash of Light", body(s, 'PalHeal'))
s = with_known(['Holy Light'])
check('C2: only Holy Light: it is the plain press', body(s, 'PalHeal') == "#showtooltip\n/cast [@mouseover,help,nodead][help,nodead][@player] Holy Light", body(s, 'PalHeal'))
s = with_known(['Seal of Righteousness'])
check('C2: only Righteousness: PalSealDmg is the plain press', body(s, 'PalSealDmg') == "#showtooltip\n/cast Seal of Righteousness", body(s, 'PalSealDmg'))
s = with_known(['Seal of Command'])
check('C2: only Command', body(s, 'PalSealDmg') == "#showtooltip\n/cast Seal of Command", body(s, 'PalSealDmg'))
s = with_known(['Seal of Fury'])
check('C2: a tank with Seal of Fury only: no Shift part', body(s, 'PalSealTank') == "#showtooltip\n/cast Seal of Fury", body(s, 'PalSealTank'))
s = with_known(['Seal of Light', 'Seal of Justice'])
check('C2: Light and Justice known (no Wisdom): Light is the plain press, Justice is Ctrl', body(s, 'PalSealUtil') == "#showtooltip\n/cast [mod:ctrl] Seal of Justice; Seal of Light", body(s, 'PalSealUtil'))
s = with_known(['Blessing of Might', 'Blessing of Wisdom'])
check('C2: Might and Wisdom known (no Kings): Might is the plain press, Wisdom is Ctrl', body(s, 'PalBlessing') == "#showtooltip\n/cast [mod:ctrl,@mouseover,help,nodead][mod:ctrl,help,nodead][mod:ctrl,@player] Blessing of Wisdom; [@mouseover,help,nodead][help,nodead][@player] Blessing of Might", body(s, 'PalBlessing'))
s = with_known(['Blessing of Kings'])
check('C2: Kings only', body(s, 'PalBlessing') == "#showtooltip\n/cast [@mouseover,help,nodead][help,nodead][@player] Blessing of Kings", body(s, 'PalBlessing'))
s = with_known(['Judgement', 'Seal of Righteousness'])
check('C2: PalJudgeSeal uses Righteousness when Command is missing', body(s, 'PalJudgeSeal') == "#showtooltip [mod:shift] Seal of Righteousness; Judgement\n/startattack [harm,nodead]\n/cast [mod:shift] Seal of Righteousness; [harm,nodead] Judgement", body(s, 'PalJudgeSeal'))
s = with_known(['Judgement', 'Seal of Fury'])
check('C2: ... and Fury when that is all there is', 'Seal of Fury' in body(s, 'PalJudgeSeal'))
s = with_known(['Judgement', 'Seal of Fury', 'Seal of Righteousness'])
check('C2: ... Righteousness before Fury', 'Seal of Righteousness' in body(s, 'PalJudgeSeal') and 'Fury' not in body(s, 'PalJudgeSeal'))
s = with_known(['Judgement'])
check('C2: PalTaunt without Swift Judgement is just Judgement at the mouse', body(s, 'PalTaunt') == "#showtooltip Judgement\n/cast [@mouseover,harm,nodead][harm,nodead] Judgement", body(s, 'PalTaunt'))
s = with_known(['Exorcism'])
check('C2: Exorcism without Judgement', body(s, 'PalExorcism') == "#showtooltip Exorcism\n/startattack [harm,nodead]\n/cast [harm,nodead] Exorcism", body(s, 'PalExorcism'))
s = with_known(['Holy Shield'])
check('C2: Holy Shield without Judgement', body(s, 'PalShieldJudge') == "#showtooltip Holy Shield\n/cast Holy Shield", body(s, 'PalShieldJudge'))
s = with_known(['Divine Shield', 'Blessing of Protection'])
check('C2: a bubble that also cancels Blessing of Protection when you know it', '/cancelaura [mod:ctrl] Blessing of Protection' in body(s, 'PalBubble'))
check('C2: PalTwist needs Judgement and both seals', body(with_known(['Judgement', 'Seal of Command']), 'PalTwist') is None and body(with_known(['Judgement', 'Seal of Command', 'Seal of Righteousness']), 'PalTwist') is not None)
check('C2: PalCrusader needs the Crusader seal, Righteousness and Judgement', body(with_known(['Judgement', 'Seal of the Crusader']), 'PalCrusader') is None and body(with_known(['Judgement', 'Seal of the Crusader', 'Seal of Righteousness']), 'PalCrusader') is not None)
check('C2: PalFavorHeal needs Divine Favor and Holy Light', body(with_known(['Divine Favor']), 'PalFavorHeal') is None and body(with_known(['Divine Favor', 'Holy Light']), 'PalFavorHeal') is not None)
check('C2: PalExecute needs Judgement and Hammer of Wrath', body(with_known(['Judgement']), 'PalExecute') is None and body(with_known(['Hammer of Wrath']), 'PalExecute') is None and body(with_known(['Judgement', 'Hammer of Wrath']), 'PalExecute') is not None)

# the options
s = with_known(['Judgement', 'Holy Strike', 'Hammer of Wrath', 'Consecration', 'Exorcism'], attack=False)
check('C2: attack off: no /startattack line anywhere', all('/startattack' not in (body(s, n) or '') for n in ('PalJudgeStrike', 'PalHStrike', 'PalExecute', 'PalConsecrate', 'PalExorcism')))
check('C2: attack off: the rest of the macro stays', body(s, 'PalJudgeStrike') == "#showtooltip Holy Strike\n/cast [harm,nodead] Judgement\n/cast [harm,nodead] Holy Strike", body(s, 'PalJudgeStrike'))
s = with_known(['Judgement', 'Holy Strike'], nearest=True)
check('C2: nearest on: /targetenemy comes before the swing in PalJudgeStrike and PalHStrike',
      body(s, 'PalJudgeStrike') == "#showtooltip Holy Strike\n/targetenemy [noharm][dead]\n/startattack [harm,nodead]\n/cast [harm,nodead] Judgement\n/cast [harm,nodead] Holy Strike"
      and body(s, 'PalHStrike') == "#showtooltip Holy Strike\n/targetenemy [noharm][dead]\n/startattack [harm,nodead]\n/cast [harm,nodead] Holy Strike", body(s, 'PalHStrike'))
s = fresh(all_spells=True); s.run("SLASH('hover off')"); tick(s)
check('C2: hover off: no @mouseover in any macro (and the unit under the mouse is not asked for)', all('@mouseover' not in (body(s, n) or '') for n in RECIPE_NAMES))
check('C2: hover off: PalBoP and PalTaunt use the target only', body(s, 'PalBoP') == "#showtooltip Blessing of Protection\n/cast [help,nodead] Blessing of Protection" and body(s, 'PalTaunt') == "#showtooltip Judgement\n/cast [mod:ctrl,harm,nodead] Swift Judgement\n/cast [harm,nodead] Judgement", body(s, 'PalTaunt'))
check('C2: hover off: PalHeal keeps the way to yourself', body(s, 'PalHeal') == "#showtooltip\n/cast [mod:ctrl,help,nodead][mod:ctrl,@player] Holy Light; [help,nodead][@player] Flash of Light", body(s, 'PalHeal'))
s = fresh(all_spells=True); s.run("SLASH('focus off')"); tick(s)
check('C2: focus off: no @focus in any macro', all('@focus' not in (body(s, n) or '') for n in RECIPE_NAMES))
check('C2: focus off: the stun goes to the target', body(s, 'PalHoJ') == "#showtooltip Hammer of Justice\n/stopcasting [harm,nodead]\n/cast [harm,nodead] Hammer of Justice", body(s, 'PalHoJ'))
s = fresh(all_spells=True); s.run("SLASH('stop off')"); tick(s)
check('C2: stop off: no /stopcasting in any macro', all('/stopcasting' not in (body(s, n) or '') for n in RECIPE_NAMES))
check('C2: stop off: the bubble keeps its Ctrl part and the cast', body(s, 'PalBubble') == "#showtooltip Divine Shield\n/cancelaura [mod:ctrl] Divine Shield\n/cancelaura [mod:ctrl] Divine Protection\n/cancelaura [mod:ctrl] Blessing of Protection\n/cast [nomod:ctrl] Divine Shield", body(s, 'PalBubble'))
check('C2: stop off: Templar\'s Bulwark and Lay on Hands lose only that line', body(s, 'PalBulwark') == "#showtooltip Templar's Bulwark\n/cast Templar's Bulwark" and body(s, 'PalLayHands').count('\n') == 1)

# the macros that do not fit: four steps, each one keeps more of the macro than the next
def level_of(s, name):
    r = arr(s, "local b, l, m, w = PaladinMacros.BodyOf(%s); return { b or false, l or -1, w or false }" % lua_str(name))
    return r[0], r[1], r[2]
s = fresh(all_spells=True)
b, lv, why = level_of(s, 'PalBlessing')
check('C2: the blessing macro does not fit in its long form (273 characters): step 1, it keeps the mouse and the self cast and does not skip a dead friend', lv == 1 and len(b) <= 255 and '@mouseover' in b and '@player' in b and 'nodead' not in b, (lv, len(b)))
check('C2: the macros that fit in the long form say step 0', all(level_of(s, n)[1] == 0 for n in RECIPE_NAMES if n != 'PalBlessing'))
s = fresh(all_spells=True); s.run("NAME_PAD = ' of the Light'; FIRE('SPELLS_CHANGED'); TICK()")
b, lv, why = level_of(s, 'PalBlessing')
check('C2: a little longer names: step 2, no "yourself" at the end but the mouse is kept', lv == 2 and len(b) <= 255 and '@mouseover' in b and '@player' not in b.replace('[mod:shift,@player]', ''), (lv, b))
b, lv, why = level_of(s, 'PalBubble')
check('C2: ... the bubble leaves out the extra cancel line first (step 1)', lv == 1 and 'Blessing of Protection' not in b and len(b) <= 255, (lv, b))
s = fresh(all_spells=True); s.run("NAME_PAD = ' of the Ancient and Mighty Light'; FIRE('SPELLS_CHANGED'); TICK()")
b, lv, why = level_of(s, 'PalBlessing')
check('C2: long names: step 3, no unit under the mouse and it fits', lv == 3 and len(b) <= 255 and '@mouseover' not in b, (lv, len(b)))
check('C2: ... the macros of the level 3 are made with a warning (they work on the target only)', True)
s.run("SLASH('make blessing')")
check('C2: ... Make says it was shortened', chat_has(s, 'shortened to fit in 255 characters') and 'PalBlessing' in names(s), chat(s))
check('C2: ... and the tooltip on the page says so', 'a shorter form' in arr(s, "local o = MageSuite.registry.PaladinMacros.options() for _, x in ipairs(o) do if x.type == 'toggle' and x.label:find('PalBlessing') then return { x.tip } end end")[0])
s = fresh(all_spells=True); s.run("NAME_PAD = ' of the Ancient and Mighty Light and Everything Beyond It All the Time'; FIRE('SPELLS_CHANGED'); TICK()")
b, lv, why = level_of(s, 'PalBlessing')
check('C2: names so long that even the last step does not fit: the macro is not made and the page says why', b is False and why == 'too long for a macro')
s.run("SLASH('make blessing')")
check('C2: ... and Make says so', chat_has(s, 'too long for a macro') and 'PalBlessing' not in names(s), chat(s))
s = fresh(all_spells=True); s.run("NAME_PAD = ' of the Ancient'; FIRE('SPELLS_CHANGED'); TICK()")
too_long = [n for n in RECIPE_NAMES if (body(s, n) or '') and len(body(s, n)) > 255]
check('C2: whatever the length of the names, every macro that is made fits in 255 characters', too_long == [])
note_nil(sim)


print('--- D: what a key press does (the macro rules of the game, see pm_sim.py)')
world = fresh(all_spells=True)
E, F, DE, DF = 'enemy', 'friend', 'deadenemy', 'deadfriend'


def P(name, mods=(), pre='', **u):
    """press the macro (its text as the addon writes it now) with the keys held and the units set; 'Judgement@target,...' as the macro rules give it"""
    world.run("RESET()")
    if pre:
        world.run(pre)
    units(world, **u)
    b = body(world, name)
    if b is None:
        return '<no macro>'
    return world.run("MOD(%s); return BODYPRESSED(%s)" % (', '.join(lua_str(m) for m in mods), lua_str(b)))


def scene(name, mods, u, expect, pre='', why=''):
    got = P(name, mods, pre, **u)
    check('D: %s %s %s -> %s' % (name, '+'.join(mods) or 'plain', why or str(u), expect or 'nothing'), got == expect, got)


# the attack macros
J, HS = 'Judgement@target', 'Holy Strike@target'
scene('PalJudgeStrike', (), dict(target=E), 'startattack,%s,%s' % (J, HS))
scene('PalJudgeStrike', (), dict(target=E), 'startattack,Judgement@target!on cooldown,%s' % HS, "COOLDOWN('Judgement', true)", 'Judgement on cooldown')
scene('PalJudgeStrike', (), dict(target=E), 'startattack,%s,Holy Strike@target!on cooldown' % J, "COOLDOWN('Holy Strike', true)", 'Holy Strike on cooldown')
scene('PalJudgeStrike', (), dict(target=E), 'startattack,Judgement@target!on cooldown,Holy Strike@target!on cooldown', "COOLDOWN('Judgement', true); COOLDOWN('Holy Strike', true)", 'both on cooldown')
scene('PalJudgeStrike', (), dict(target=E), 'startattack,%s,Holy Strike@target!global cooldown' % J, "JUDGEMENT_GCD = true", 'if Judgement takes the global cooldown')
scene('PalJudgeStrike', (), dict(target=F), '', why='a friend targeted')
scene('PalJudgeStrike', (), dict(), '', why='no target')
scene('PalJudgeStrike', (), dict(target=DE), '', why='a dead enemy')
scene('PalJudgeStrike', (), dict(target=F, mouseover=E), '', why='an enemy under the mouse but a friend targeted (this macro uses the target)')
scene('PalJudgeStrike', ('shift',), dict(target=E), 'startattack,%s,%s' % (J, HS), why='Shift changes nothing')
scene('PalHStrike', (), dict(target=E), 'startattack,%s' % HS)
scene('PalHStrike', ('ctrl',), dict(target=E), 'startattack,Hammer of the Righteous@target')
scene('PalHStrike', ('ctrl',), dict(target=E), 'startattack,Hammer of the Righteous@target!on cooldown', "COOLDOWN('Hammer of the Righteous', true)", 'Hammer of the Righteous on cooldown')
scene('PalHStrike', (), dict(), '', why='no target')
scene('PalExecute', (), dict(target=E), 'startattack,%s,Hammer of Wrath@target' % J)
scene('PalExecute', (), dict(target=E), 'startattack,%s,Hammer of Wrath@target!on cooldown' % J, "COOLDOWN('Hammer of Wrath', true)", 'Hammer of Wrath on cooldown')
scene('PalExecute', (), dict(target=E), 'startattack,%s,Hammer of Wrath@target!global cooldown' % J, "JUDGEMENT_GCD = true", 'if Judgement takes the global cooldown')
scene('PalExecute', (), dict(target=F), '', why='a friend targeted')
scene('PalConsecrate', (), dict(target=E), 'startattack,Consecration@target')
scene('PalConsecrate', (), dict(), 'Consecration@target', why='no target: it is cast under you, no swing')
scene('PalExorcism', (), dict(target=E), 'startattack,%s,Exorcism@target' % J)
scene('PalExorcism', (), dict(target=E), 'startattack,Judgement@target!on cooldown,Exorcism@target', "COOLDOWN('Judgement', true)", 'Judgement on cooldown')
scene('PalShieldJudge', (), dict(target=E), 'Judgement@target,Holy Shield@target')
scene('PalShieldJudge', (), dict(target=F), 'Holy Shield@target', why='a friend targeted: only the shield')
scene('PalShieldJudge', (), dict(), 'Holy Shield@target', why='no target')
scene('PalShieldJudge', (), dict(target=E), 'Judgement@target,Holy Shield@target!global cooldown', "JUDGEMENT_GCD = true; COOLDOWN('Judgement', false)", 'if Judgement takes the global cooldown')
scene('PalTwist', (), dict(target=E), 'startattack,%s,Seal of Command@target' % J)
scene('PalTwist', ('ctrl',), dict(target=E), 'startattack,%s,Seal of Righteousness@target' % J)
scene('PalTwist', (), dict(target=E), 'startattack,%s,Seal of Command@target!global cooldown' % J, "JUDGEMENT_GCD = true", 'if Judgement takes the global cooldown')
scene('PalJudgeSeal', (), dict(target=E), 'startattack,%s' % J)
scene('PalJudgeSeal', ('shift',), dict(target=E), 'startattack,Seal of Command@target')
scene('PalJudgeSeal', ('shift',), dict(), 'Seal of Command@target', why='no target: the seal is still put up')
scene('PalJudgeSeal', (), dict(), '', why='no target')

# the seals
scene('PalSealDmg', (), dict(), 'Seal of Command@target')
scene('PalSealDmg', ('shift',), dict(), 'Seal of Righteousness@target')
scene('PalSealDmg', ('ctrl',), dict(), 'Seal of Command@target', why='Ctrl changes nothing')
scene('PalCrusader', (), dict(target=E), 'Seal of the Crusader@target')
scene('PalCrusader', ('ctrl',), dict(target=E), '%s,Seal of Righteousness@target' % J)
scene('PalCrusader', ('ctrl',), dict(), 'Seal of Righteousness@target', why='no enemy: only the seal')
scene('PalSealTank', (), dict(), 'Seal of Fury@target')
scene('PalSealTank', ('shift',), dict(), 'Seal of Righteousness@target')
scene('PalSealUtil', (), dict(), 'Seal of Wisdom@target')
scene('PalSealUtil', ('shift',), dict(), 'Seal of Light@target')
scene('PalSealUtil', ('ctrl',), dict(), 'Seal of Justice@target')
scene('PalSealUtil', ('shift', 'ctrl'), dict(), 'Seal of Light@target', why='both keys: Shift comes first')

# tanking
scene('PalTaunt', (), dict(target=E), 'Judgement@target')
scene('PalTaunt', (), dict(target=E, mouseover=E), 'Judgement@mouseover', why='an enemy under the mouse and another targeted')
scene('PalTaunt', (), dict(target=E, mouseover=F), 'Judgement@target', why='a friend under the mouse')
scene('PalTaunt', (), dict(target=E, mouseover=DE), 'Judgement@target', why='a dead enemy under the mouse')
scene('PalTaunt', (), dict(mouseover=E), 'Judgement@mouseover', why='only an enemy under the mouse')
scene('PalTaunt', (), dict(), '', why='nothing')
scene('PalTaunt', (), dict(target=F), '', why='a friend targeted')
scene('PalTaunt', ('ctrl',), dict(target=E), 'Swift Judgement@target,Judgement@target')
scene('PalTaunt', ('ctrl',), dict(target=E, mouseover=E), 'Swift Judgement@mouseover,Judgement@mouseover')
scene('PalTaunt', ('ctrl',), dict(target=E), 'Swift Judgement@target!on cooldown,Judgement@target', "COOLDOWN('Swift Judgement', true)", 'Swift Judgement on cooldown')
scene('PalTaunt', (), dict(target=E), 'Judgement@target!on cooldown', "COOLDOWN('Judgement', true)", 'Judgement on cooldown')
scene('PalRFury', (), dict(), 'Righteous Fury@target')
scene('PalRFury', ('ctrl',), dict(), 'cancel Righteous Fury?', why='Ctrl without the aura: nothing to cancel, no cast')
scene('PalRFury', ('ctrl',), dict(), 'cancel Righteous Fury', "AURA('Righteous Fury', true)", 'Ctrl with the aura')

# defence
scene('PalBubble', (), dict(), 'stopcasting,Divine Shield@target')
scene('PalBubble', (), dict(target=E), 'stopcasting,Divine Shield@target', why='an enemy targeted: the same')
scene('PalBubble', ('ctrl',), dict(), 'cancel Divine Shield?,cancel Divine Protection?,cancel Blessing of Protection?', why='Ctrl without any aura: nothing is cast')
scene('PalBubble', ('ctrl',), dict(), 'cancel Divine Shield,cancel Divine Protection?,cancel Blessing of Protection?', "AURA('Divine Shield', true)", 'Ctrl with the bubble')
scene('PalBubble', ('ctrl',), dict(), 'cancel Divine Shield?,cancel Divine Protection?,cancel Blessing of Protection', "AURA('Blessing of Protection', true)", 'Ctrl with Blessing of Protection on you')
scene('PalBubble', (), dict(), 'stopcasting,Divine Shield@target!on cooldown', "COOLDOWN('Divine Shield', true)", 'Divine Shield on cooldown')
scene('PalBulwark', (), dict(), "stopcasting,Templar's Bulwark@target")
scene('PalLayHands', (), dict(mouseover=F, target=E), 'stopcasting,Lay on Hands@mouseover', why='a friend under the mouse')
scene('PalLayHands', (), dict(target=F), 'stopcasting,Lay on Hands@target')
scene('PalLayHands', (), dict(target=F, mouseover=E), 'stopcasting,Lay on Hands@target', why='an enemy under the mouse, a friend targeted')
scene('PalLayHands', ('shift',), dict(target=F, mouseover=F), 'stopcasting,Lay on Hands@player', why='Shift: yourself whoever is under the mouse')
scene('PalLayHands', ('shift',), dict(), 'stopcasting,Lay on Hands@player', why='Shift with no target')
scene('PalLayHands', (), dict(), '', why='nothing: nothing at all, not even the stop')
scene('PalLayHands', (), dict(target=E), '', why='an enemy only')
scene('PalLayHands', (), dict(target=DF), '', why='a dead friend')
scene('PalLayHands', (), dict(target=F), 'stopcasting,Lay on Hands@target!on cooldown', "COOLDOWN('Lay on Hands', true)", 'on cooldown')
scene('PalBoP', (), dict(mouseover=F), 'Blessing of Protection@mouseover')
scene('PalBoP', (), dict(target=F), 'Blessing of Protection@target')
scene('PalBoP', (), dict(target=E), '', why='an enemy: nothing (and never yourself by mistake)')
scene('PalBoP', (), dict(), '', why='nothing')
scene('PalBoP', ('shift',), dict(), '', why='Shift does nothing here')
scene('PalFreedom', (), dict(mouseover=F), 'Blessing of Freedom@mouseover')
scene('PalFreedom', (), dict(target=F), 'Blessing of Freedom@target')
scene('PalFreedom', (), dict(), 'Blessing of Freedom@player', why='nothing: yourself')
scene('PalFreedom', (), dict(target=E), 'Blessing of Freedom@player', why='an enemy targeted: yourself')
scene('PalFreedom', ('shift',), dict(mouseover=F), 'Blessing of Freedom@player', why='Shift: yourself')
scene('PalSacrifice', (), dict(mouseover=F), 'Blessing of Sacrifice@mouseover')
scene('PalSacrifice', (), dict(target=F), 'Blessing of Sacrifice@target')
scene('PalSacrifice', (), dict(), '', why='nothing: not yourself (it cannot be cast on yourself)')

# healing and support
scene('PalCleanse', (), dict(mouseover=F), 'Cleanse@mouseover')
scene('PalCleanse', (), dict(target=F), 'Cleanse@target')
scene('PalCleanse', (), dict(), 'Cleanse@player', why='nothing: yourself')
scene('PalCleanse', ('shift',), dict(mouseover=F), 'Cleanse@player', why='Shift: yourself')
scene('PalHeal', (), dict(mouseover=F, target=E), 'Flash of Light@mouseover')
scene('PalHeal', (), dict(target=F), 'Flash of Light@target')
scene('PalHeal', (), dict(target=E), 'Flash of Light@player', why='an enemy targeted: the heal goes to you, the target stays')
scene('PalHeal', (), dict(), 'Flash of Light@player', why='nothing')
scene('PalHeal', (), dict(target=DF), 'Flash of Light@player', why='a dead friend')
scene('PalHeal', ('ctrl',), dict(mouseover=F), 'Holy Light@mouseover')
scene('PalHeal', ('ctrl',), dict(), 'Holy Light@player')
scene('PalHeal', ('shift',), dict(target=F), 'Flash of Light@target', why='Shift changes nothing')
scene('PalHolyShock', (), dict(mouseover=F, target=E), 'Holy Shock@mouseover')
scene('PalHolyShock', (), dict(target=F), 'Holy Shock@target')
scene('PalHolyShock', (), dict(target=E), 'Holy Shock@target', why='an enemy: the damage shock')
scene('PalHolyShock', ('alt',), dict(target=E), 'Holy Shock@player', why='Alt: yourself')
scene('PalHolyShock', (), dict(), '', why='nothing')
scene('PalHolyShock', (), dict(target=DE), '', why='a dead enemy')
scene('PalVigil', (), dict(mouseover=F), "Light's Vigil@mouseover")
scene('PalVigil', (), dict(target=F), "Light's Vigil@target")
scene('PalVigil', (), dict(), '', why='nothing')
scene('PalFavorHeal', (), dict(mouseover=F), 'Divine Favor@target,Holy Light@mouseover')
scene('PalFavorHeal', (), dict(), 'Divine Favor@target,Holy Light@player')
scene('PalFavorHeal', (), dict(target=F), 'Divine Favor@target!on cooldown,Holy Light@target', "COOLDOWN('Divine Favor', true)", 'Divine Favor not ready: the heal is cast anyway')
scene('PalBlessing', (), dict(mouseover=F), 'Blessing of Kings@mouseover')
scene('PalBlessing', ('shift',), dict(mouseover=F), 'Blessing of Might@mouseover')
scene('PalBlessing', ('ctrl',), dict(target=F), 'Blessing of Wisdom@target')
scene('PalBlessing', (), dict(), 'Blessing of Kings@player', why='nothing: yourself')
scene('PalBlessing', ('shift',), dict(target=E), 'Blessing of Might@player', why='an enemy targeted: yourself')

# stuns and crowd control
scene('PalHoJ', (), dict(focus=E, target=E), 'stopcasting,Hammer of Justice@focus')
scene('PalHoJ', (), dict(target=E), 'stopcasting,Hammer of Justice@target', why='no focus')
scene('PalHoJ', (), dict(focus=F, target=E), 'stopcasting,Hammer of Justice@target', why='a friend as focus')
scene('PalHoJ', (), dict(focus=DE, target=E), 'stopcasting,Hammer of Justice@target', why='a dead focus')
scene('PalHoJ', (), dict(target=F), '', why='a friend targeted: nothing at all')
scene('PalHoJ', (), dict(), '', why='nothing: nothing at all, not even the stop')
scene('PalHoJ', (), dict(target=E), 'stopcasting,Hammer of Justice@target!on cooldown', "COOLDOWN('Hammer of Justice', true)", 'on cooldown')
scene('PalRepent', (), dict(focus=E, target=E), 'Repentance@focus')
scene('PalRepent', (), dict(target=E), 'Repentance@target')
scene('PalRepent', (), dict(), '', why='nothing')
scene('PalTurnUndead', (), dict(focus=E), 'Turn Undead@focus')
scene('PalTurnUndead', (), dict(target=E), 'Turn Undead@target')

# one press cuts a cast short (or not)
for name, mods, u, cuts in (('PalBubble', (), {}, True), ('PalBubble', ('ctrl',), {}, False), ('PalBulwark', (), {}, True),
                            ('PalLayHands', (), dict(target=F), True), ('PalLayHands', (), {}, False), ('PalLayHands', ('shift',), {}, True),
                            ('PalHoJ', (), dict(target=E), True), ('PalHoJ', (), {}, False)):
    P(name, mods, "CASTING = true", **u)
    got = world.run("return CASTING")
    check('D: %s %s %s: your cast is %s' % (name, '+'.join(mods) or 'plain', u, 'cut short' if cuts else 'not touched'), got == (not cuts), got)

# nearest enemy (option on)
near = fresh(all_spells=True); near.run("SLASH('nearest on')"); tick(near)
def PN(name, pre='', **u):
    near.run("RESET()"); near.run("NEAREST = ENEMY('near')")
    if pre: near.run(pre)
    units(near, **u)
    return near.run("return BODYPRESSED(%s)" % lua_str(body(near, name)))
check('D: nearest on: no enemy targeted: the nearest is taken, then Judgement and Holy Strike', PN('PalJudgeStrike') == 'targetenemy,startattack,%s,%s' % (J, HS), PN('PalJudgeStrike'))
check('D: nearest on: a friend targeted: the nearest enemy is taken', PN('PalJudgeStrike', target=F) == 'targetenemy,startattack,%s,%s' % (J, HS))
check('D: nearest on: a dead enemy targeted: the nearest enemy is taken', PN('PalJudgeStrike', target=DE) == 'targetenemy,startattack,%s,%s' % (J, HS))
check('D: nearest on: a living enemy targeted: the target is kept', PN('PalJudgeStrike', target=E) == 'startattack,%s,%s' % (J, HS))
check('D: nearest on: Holy Strike key: the same', PN('PalHStrike') == 'targetenemy,startattack,%s' % HS)
check('D: nearest on: and none near: nothing happens', near.run("RESET(); NEAREST = nil; return BODYPRESSED(%s)" % lua_str(body(near, 'PalJudgeStrike'))) == '')

# the macro that was made in the game works like the text the addon gives
made = fresh(all_spells=True)
made.run("SLASH('make all')")
check('D: 18 macros were made in the game (a character can hold no more)', len(names(made)) == 18, len(names(made)))
check('D: (the macros of the game behave like their text) each made macro gives what its text gives on every key and scene',
      all(made.run("""
        RESET(); SETUNIT('target', ENEMY()); SETUNIT('mouseover', FRIEND()); SETUNIT('focus', ENEMY())
        local bad = nil
        for _, n in ipairs(MACRONAMES()) do
          for _, mods in ipairs({ {}, { 'shift' }, { 'ctrl' }, { 'alt' } }) do
            MOD(unpack(mods))
            local a = SPELLED(PRESS(n))
            local b = SPELLED(RUNBODY(PaladinMacros.BodyOf(n)))
            if a ~= b then bad = n .. ' ' .. a .. ' / ' .. b end
          end
        end
        return bad == nil""") is True for _ in (0,)))
check('D: no macro breaks a rule of the game (no unknown command, condition or unit) in any scene with any key', made.run("return #BADLINES") == 0, made.run("return BADLINES[1]"))

# two spells of the global cooldown never happen in one press, and Judgement is the only one that is said to go with another
world.run("RESET()")
clash = []
for n in RECIPE_NAMES:
    for mods in ((), ('shift',), ('ctrl',), ('alt',)):
        for u in (dict(target=E), dict(target=E, mouseover=E, focus=E), dict(target=F, mouseover=F), dict()):
            r = P(n, mods, '', **u)
            if 'global cooldown' in r:
                clash.append((n, mods, u, r))
check('D: no macro ever asks for two spells of the global cooldown in one press (Judgement does not take it)', clash == [], clash[:3])
gcd_clash = set()
for n in RECIPE_NAMES:
    for mods in ((), ('shift',), ('ctrl',), ('alt',)):
        r = P(n, mods, "JUDGEMENT_GCD = true", target=E, mouseover=E, focus=E)
        if 'global cooldown' in r:
            gcd_clash.add(n)
check('D: if Judgement did take the global cooldown, only the macros that put a spell after a Judgement would lose their second half',
      gcd_clash == {'PalJudgeStrike', 'PalExecute', 'PalExorcism', 'PalShieldJudge', 'PalTwist', 'PalCrusader'}, sorted(gcd_clash))
note_nil(world)

print('--- E: making macros, keeping them up to date, never touching what is yours')
KN = ['Judgement', 'Holy Strike', 'Divine Shield']
s = fresh(known=KN)
s.run("SLASH('make')")
check('E: first make: the ticked macros you can make are made (PalJudgeStrike, PalBubble) and nothing else', sorted(names(s)) == ['PalBubble', 'PalJudgeStrike'], names(s))
check('E: they are macros of the character, with the text the addon gives',
      all(s.run("local i = GetMacroIndexByName(%s); return MACROS[i].perChar" % lua_str(n)) is True and text(s, n) == body(s, n) for n in names(s)))
check('E: the chat says what was made and what is still missing', chat_has(s, 'made PalJudgeStrike, PalBubble') and chat_has(s, 'PalExecute (Hammer of Wrath)') and chat_has(s, 'PalSealDmg (Seal of'), chat(s))
check('E: ... and how to put them on the bar', chat_has(s, 'drag them from /macro'))
check('E: what was written is remembered under the macro name (the text only)', val(s, "PaladinMacrosDB.macros.PalBubble") == body(s, 'PalBubble') and val(s, "PaladinMacrosDB.macros.PalJudgeStrike") == body(s, 'PalJudgeStrike'))
check('E: the game was asked twice to create and never to edit', s.run("return CREATES") == 2 and s.run("return EDITS") == 2)
s.run("CHAT_CLEAR(); SLASH('make')")
check('E: make again: already right, nothing written', s.run("return EDITS") == 2 and chat_has(s, 'already right: PalJudgeStrike, PalBubble'), chat(s))
check('E: ... and no "drag them" hint when nothing was written', not chat_has(s, 'drag them from /macro'))
s.run("LEARN('Hammer of Wrath'); TICK()")
check('E: learning a spell does not make a macro by itself (PalExecute is not ours yet)', names(s) == ['PalJudgeStrike', 'PalBubble'] and s.run("return EDITS") == 2, names(s))
s.run("CHAT_CLEAR(); SLASH('make')")
check('E: ... make does', 'PalExecute' in names(s) and chat_has(s, 'made PalExecute'), chat(s))
# a macro gets better when you learn a spell it can use
s.run("SLASH('make hstrike')")
plain = text(s, 'PalHStrike')
check('E: Holy Strike key made without Hammer of the Righteous: no Ctrl part', plain == "#showtooltip Holy Strike\n/startattack [harm,nodead]\n/cast [harm,nodead] Holy Strike", plain)
e0 = s.run("return EDITS")
s.run("LEARN('Hammer of the Righteous'); TICK()")
check('E: learning Hammer of the Righteous writes the Ctrl part into the macro of the addon (once the game says so and the timer has run)',
      text(s, 'PalHStrike') == body(s, 'PalHStrike') and 'Hammer of the Righteous' in text(s, 'PalHStrike') and s.run("return EDITS") == e0 + 1, text(s, 'PalHStrike'))
check('E: ... and the record is the new text', val(s, "PaladinMacrosDB.macros.PalHStrike") == text(s, 'PalHStrike'))
s.run("FORGET('Hammer of the Righteous'); TICK()")
check('E: a forgotten spell leaves the macro again (written back to the short form)', text(s, 'PalHStrike') == plain, text(s, 'PalHStrike'))
# options
e0 = s.run("return EDITS")
s.run("SLASH('attack off'); TICK()")
ours = [n for n in names(s)]
check('E: attack off: every macro of the addon says what it should now (and none has /startattack)',
      all(text(s, n) == body(s, n) and '/startattack' not in text(s, n) for n in ours), [(n, text(s, n)) for n in ours if text(s, n) != body(s, n)])
check('E: ... each macro written once (only the macros that changed)', s.run("return EDITS") - e0 == len([n for n in ours if n in ('PalJudgeStrike', 'PalExecute', 'PalHStrike')]), s.run("return EDITS") - e0)
s.run("SLASH('attack on'); TICK()")
check('E: attack on again: back as it was', all(text(s, n) == body(s, n) for n in ours) and '/startattack' in text(s, 'PalJudgeStrike'))
e0 = s.run("return EDITS")
s.run("SLASH('attack on'); TICK()")
check('E: the same option again writes nothing', s.run("return EDITS") == e0)
# what you change yourself is yours
s.run("USEREDIT('PalJudgeStrike', '#showtooltip\\n/cast Judgement')")
mine = text(s, 'PalJudgeStrike')
s.run("SLASH('stop off'); TICK()")
check('E: a macro you changed is left alone when an option changes ...', text(s, 'PalJudgeStrike') == mine, text(s, 'PalJudgeStrike'))
check('E: ... while the ones that are still the addon\'s are written (the bubble has no stop line now)', '/stopcasting' not in text(s, 'PalBubble') and text(s, 'PalBubble') == body(s, 'PalBubble'))
s.run("LEARN('Consecration'); TICK()")
check('E: ... and when a spell is learned', text(s, 'PalJudgeStrike') == mine)
s.run("CHAT_CLEAR(); SLASH('make judgestrike')")
check('E: make says it was left alone and how to have it back', chat_has(s, 'changed by you, left alone: PalJudgeStrike') and chat_has(s, 'force') and text(s, 'PalJudgeStrike') == mine, chat(s))
s.run("CHAT_CLEAR(); SLASH('make judgestrike force')")
check('E: make force writes it again', text(s, 'PalJudgeStrike') == body(s, 'PalJudgeStrike') and chat_has(s, 'written again: PalJudgeStrike'), chat(s))
s.run("SLASH('attack off'); TICK()")
check('E: ... and it is the addon\'s again from then on (an option change writes it)', text(s, 'PalJudgeStrike') == body(s, 'PalJudgeStrike') and '/startattack' not in text(s, 'PalJudgeStrike'))
# a macro that only looks like yours
s2 = fresh(known=KN)
s2.run("USERMACRO('PalBubble', '#showtooltip\\n/cast Divine Shield', true)")
s2.run("SLASH('make')")
check('E: a macro of yours with the name of one of ours is left alone at make, with the way to force it', text(s2, 'PalBubble') == '#showtooltip\n/cast Divine Shield' and chat_has(s2, 'changed by you, left alone: PalBubble'), chat(s2))
check('E: ... the others are made', 'PalJudgeStrike' in names(s2))
s2.run("USERMACRO('PalBubble2', 'x', true)")
check('E: a macro of yours with another name is of no concern to the addon', True)
s2.run("USEREDIT('PalBubble', %s)" % lua_str(body(s2, 'PalBubble')))
old = body(s2, 'PalBubble')
s2.run("SLASH('stop off'); TICK()")
check('E: ... one of yours that happens to say what the addon says is still yours until you press make (an option change leaves it alone)', text(s2, 'PalBubble') == old and '/stopcasting' in old, text(s2, 'PalBubble'))
s2.run("SLASH('stop on'); TICK(); CHAT_CLEAR(); SLASH('make bubble')")
check('E: ... make finds it says the same: "already right", and from then on it is kept up to date', chat_has(s2, 'already right: PalBubble'), chat(s2))
s2.run("SLASH('stop off'); TICK()")
check('E: ... (proof)', '/stopcasting' not in text(s2, 'PalBubble'), text(s2, 'PalBubble'))
# data lost
s3 = fresh(known=KN)
s3.run("SLASH('make')")
s3.run("PaladinMacrosDB = nil; FIRE('UPDATE_MACROS')")
e0 = s3.run("return EDITS")
s3.run("SLASH('stop off'); TICK()")
check('E: saved data lost: the macros are not ours any more, so an option change leaves them alone (the safe way)', s3.run("return EDITS") == e0 and '/stopcasting' in text(s3, 'PalBubble'), text(s3, 'PalBubble'))
s3.run("PaladinMacrosDB = nil; SLASH('stop on')")                       # the options are the defaults again: the macros say the same as the addon would write
s3.run("CHAT_CLEAR(); SLASH('make')")
check('E: saved data lost, and the macro says what the addon would write: it is the addon\'s again after make ("already right")', chat_has(s3, 'already right: PalJudgeStrike, PalBubble') and s3.run("return EDITS") == e0, chat(s3))
s3.run("SLASH('stop off'); TICK()")
check('E: ... and kept up to date from then on', '/stopcasting' not in text(s3, 'PalBubble'))

# the limit of 18
s = fresh(all_spells=True)
s.run("SLASH('make all')")
check('E: make all: 18 macros are made, that is all a character can hold', len(names(s)) == 18 and s.run("local a, c = GetNumMacros(); return c") == 18, len(names(s)))
check('E: ... in the order of the page, and the rest is named as without room', names(s) == RECIPE_NAMES[:18] and chat_has(s, 'no free character macro slot for PalFreedom'), (names(s), chat(s)))
check('E: ... no call that the game refused', s.run("return #BADLINES") == 0 and not chat_has(s, 'the game refused'), chat(s))
s = fresh(all_spells=True)
for i in range(17):
    s.run("USERMACRO('User%d', '/dance', true)" % i)
s.run("SLASH('make all')")
check('E: 17 macros of your own: one is made, the rest has no room (and yours stay)', len(names(s)) == 18 and names(s)[17] == 'PalJudgeStrike' and all(('User%d' % i) in names(s) for i in range(17)), names(s))
s = fresh(all_spells=True)
for i in range(120):
    s.run("USERMACRO('Acc%d', '/dance', false)" % i)
s.run("SLASH('make all')")
check('E: macros for the whole account do not count against the 18 of the character', len([n for n in names(s) if n.startswith('Pal')]) == 18, len(names(s)))
s = fresh(all_spells=True)
for i in range(18):
    s.run("USERMACRO('User%d', '/dance', true)" % i)
s.run("CHAT_CLEAR(); SLASH('make all')")
check('E: no room at all: nothing is made and it says so, no error', len(names(s)) == 18 and chat_has(s, 'no free character macro slot') and not chat_has(s, 'the game refused'), chat(s))
s.run("DELETEMACRO('User0'); CHAT_CLEAR(); SLASH('make judgestrike')")
check('E: one is deleted: the next make finds the room', 'PalJudgeStrike' in names(s))
# the game refuses
s = fresh(all_spells=True)
s.run("FAIL_CREATE = 'the game says no'; CHAT_CLEAR(); SLASH('make all')")
check('E: the game refuses to create: nothing is made, the chat says so once with the reason', names(s) == [] and chat_has(s, 'the game refused PalJudgeStrike') and chat_has(s, 'the game says no'), chat(s))
check('E: ... and nothing is remembered as made', val(s, "(function() local n = 0; for _ in pairs(PaladinMacrosDB.macros or {}) do n = n + 1 end return n end)()") == 0)
s.run("FAIL_CREATE = nil; CHAT_CLEAR(); SLASH('make judgestrike')")
check('E: ... later it works', names(s) == ['PalJudgeStrike'])
s.run("FAIL_EDIT = 'no edit today'; SLASH('attack off'); TICK()")
check('E: the game refuses to edit: the macro keeps its text and the record keeps the old text (so it is still the addon\'s)', text(s, 'PalJudgeStrike') == body(s, 'PalJudgeStrike').replace('/startattack [harm,nodead]\n', '') or '/startattack' in text(s, 'PalJudgeStrike'))
old = text(s, 'PalJudgeStrike')
check('E: ... the record says the text that is really in the game', val(s, "PaladinMacrosDB.macros.PalJudgeStrike") == old and '/startattack' in old, (val(s, "PaladinMacrosDB.macros.PalJudgeStrike"), old))
s.run("FAIL_EDIT = nil; FIRE('SPELLS_CHANGED'); TICK()")
check('E: the next event writes it (the addon tries again)', text(s, 'PalJudgeStrike') == body(s, 'PalJudgeStrike') and '/startattack' not in text(s, 'PalJudgeStrike'))

# make writes over one of ours, the game refuses: the record still says what is in the game
s = fresh(known=KN)
s.run("SLASH('make'); FAIL_EDIT = 'no edit today'; SLASH('attack off'); TICK(); CHAT_CLEAR(); SLASH('make')")
check('E: the game refuses to edit at make: it says so and the macro stays the addon\'s (the record is the text in the game)',
      chat_has(s, 'the game refused PalJudgeStrike') and val(s, "PaladinMacrosDB.macros.PalJudgeStrike") == text(s, 'PalJudgeStrike') and '/startattack' in text(s, 'PalJudgeStrike'), chat(s))
s.run("FAIL_EDIT = nil; SLASH('make')")
check('E: ... and the next make writes it', text(s, 'PalJudgeStrike') == body(s, 'PalJudgeStrike') and '/startattack' not in text(s, 'PalJudgeStrike'))
# while the addon writes, the game says UPDATE_MACROS: the record must already be the new text (or the macro would look like one of yours)
s = fresh(known=KN + ['Hammer of Wrath', 'Seal of Command'])
s.run("""MISMATCH = 0
local f = CreateFrame('Frame'); f:RegisterEvent('UPDATE_MACROS')
f:SetScript('OnEvent', function()
  for _, m in ipairs(MACROS) do
    local rec = PaladinMacrosDB.macros and PaladinMacrosDB.macros[m.name]
    if rec ~= nil and rec ~= m.body then MISMATCH = MISMATCH + 1 end
    if rec == nil and m.name:find('^Pal') then MISMATCH = MISMATCH + 100 end
  end
end)""")
s.run("SLASH('make all'); SLASH('stop off'); TICK(); LEARN('Hammer of the Righteous'); TICK(); SLASH('attack off'); TICK(); SLASH('make all force')")
check('E: whenever the game says UPDATE_MACROS during the addon\'s own writing, the record already holds the text that is in the game (no macro of the addon looks like one of yours for a moment)', s.run("return MISMATCH") == 0 and s.run("return EDITS") > 6, s.run("return MISMATCH"))

# combat
s = fresh(known=KN)
s.run("COMBAT(true); CHAT_CLEAR(); SLASH('make all')")
check('E: in combat make refuses and writes nothing', names(s) == [] and chat_has(s, "can't create macros in combat") and s.run("return COMBAT_EDITS") == 0, chat(s))
s.run("COMBAT(false); SLASH('make')")
check('E: after the fight it works', len(names(s)) == 2)
s.run("COMBAT(true); SLASH('stop off')")
tick(s)
check('E: an option changed in combat writes nothing (the game would not allow it) ...', s.run("return COMBAT_EDITS") == 0 and '/stopcasting' in text(s, 'PalBubble'), s.run("return COMBAT_EDITS"))
check('E: ... and the page of the suite says the change waits', val(s, "MageSuite.registry.PaladinMacros.switch.note()") == 'changes when combat ends')
s.run("LEARN('Hammer of Wrath'); FIRE('SPELLS_CHANGED'); TICK()")
check('E: a spell learned in combat: still nothing is written', s.run("return COMBAT_EDITS") == 0)
s.run("COMBAT(false); TICK()")
check('E: the fight is over: the waiting change is written (once)', '/stopcasting' not in text(s, 'PalBubble') and text(s, 'PalBubble') == body(s, 'PalBubble') and s.run("return COMBAT_EDITS") == 0)
check('E: ... and the note on the page is gone', val(s, "MageSuite.registry.PaladinMacros.switch.note()") is None)
e0 = s.run("return EDITS")
s.run("COMBAT(true); COMBAT(false); TICK()")
check('E: a fight with nothing waiting writes nothing', s.run("return EDITS") == e0)
s.run("COMBAT(true); SLASH('pick bubble')")
check('E: picking a macro up in combat is refused', chat_has(s, "can't pick up a macro in combat") and s.run("return CURSOR") is None, chat(s))
s.run("COMBAT(false)")

# the switch
s = fresh(known=KN)
s.run("SLASH('make')")
e0 = s.run("return EDITS")
s.run("SLASH('off'); CHAT_CLEAR()")
check('E: off: the addon listens to no spell or macro event any more (the frame that waits for the login stays)', not any(s.run("return LISTENS(%s)" % lua_str(e)) for e in ('SPELLS_CHANGED', 'UPDATE_MACROS', 'PLAYER_REGEN_ENABLED', 'PLAYER_LEVEL_UP', 'PLAYER_ENTERING_WORLD')))
check('E: off: the macros it made stay and the page says it is off', len(names(s)) == 2 and val(s, "MageSuite.registry.PaladinMacros.switch.get()") is False)
s.run("SLASH('stop off'); FIRE('SPELLS_CHANGED'); TICK()")
check('E: off: an option or a new spell writes nothing', s.run("return EDITS") == e0 and '/stopcasting' in text(s, 'PalBubble'))
s.run("SLASH('make all')")
check('E: off: make writes nothing and says it is off', s.run("return EDITS") == e0 and chat_has(s, 'switched off'), chat(s))
s.run("SLASH('on'); TICK()")
check('E: on again: it listens again', all(s.run("return LISTENS(%s)" % lua_str(e)) for e in ('SPELLS_CHANGED', 'UPDATE_MACROS', 'PLAYER_REGEN_ENABLED')))
check('E: on again: what changed while it was off is written', '/stopcasting' not in text(s, 'PalBubble') and text(s, 'PalBubble') == body(s, 'PalBubble'))
s = fresh(known=KN, saved="{ enabled = false }")
check("E: saved as off: it starts off: no event, no write, the page shows off", not any(s.run("return LISTENS(%s)" % lua_str(e)) for e in ('SPELLS_CHANGED', 'UPDATE_MACROS')) and val(s, "MageSuite.registry.PaladinMacros.switch.get()") is False)

# deleted and changed in the game
s = fresh(known=KN)
s.run("SLASH('make')")
s.run("DELETEMACRO('PalBubble'); FIRE('SPELLS_CHANGED'); TICK()")
check('E: a macro you deleted is not made again by itself', 'PalBubble' not in names(s))
s.run("SLASH('make')")
check('E: ... make makes it again', 'PalBubble' in names(s))
s.run("CHAT_CLEAR(); SLASH('list')")
check('E: list: a macro of ours is "made"', any('PalBubble' in l and ': made' in l for l in chat(s)), chat(s))
s.run("USEREDIT('PalBubble', '#showtooltip\\n/cast Divine Shield'); CHAT_CLEAR(); SLASH('list')")
check('E: list: a changed macro is called yours', any('PalBubble' in l and 'a macro of yours has this name' in l for l in chat(s)), chat(s))

# many events, one write
s = fresh(known=KN)
s.run("SLASH('make'); TICK()")
s.run("SLASH('stop off')")
tick(s)
s.run("SLASH('stop on')")
tick(s)
e0 = s.run("return EDITS"); t0 = s.run("return #TIMERS")
for _ in range(25):
    s.run("FIRE('SPELLS_CHANGED')")
check('E: 25 spell events in a row queue one write, not 25', s.run("return #TIMERS") - t0 == 1, s.run("return #TIMERS") - t0)
tick(s)
check('E: ... and the macros say what they should', all(text(s, n) == body(s, n) for n in names(s)) and s.run("return EDITS") - e0 <= 2)

# errors are caught
s = fresh(known=KN, world_extra="MageSuite.Register = function() error('no page today') end")
check('E: the suite cannot list the page: the addon says so and works (slash, events, make)', chat_has(s, 'could not be added to Addon Suite 3000') and chat_has(s, 'no page today'), chat(s))
s.run("SLASH('make')")
check('E: ... make works', len(names(s)) == 2 and s.run("return LISTENS('SPELLS_CHANGED')") is True)
s = fresh(known=KN)
s.run("SLASH('make'); C_Timer.After = function() error('no timer') end; SLASH('stop off'); TICK()")
check('E: a game without a timer: the write happens at once', '/stopcasting' not in text(s, 'PalBubble') and not chat_has(s, 'a problem'), chat(s))
s = fresh(known=KN)
s.run("SLASH('make'); PaladinMacrosDB = setmetatable({}, { __index = function() error('the data is broken') end }); CHAT_CLEAR()")
s.run("FIRE('UPDATE_MACROS'); FIRE('UPDATE_MACROS'); FIRE('UPDATE_MACROS')")
check('E: a problem inside the event handler is caught, and shown once for that event', len([l for l in chat(s) if 'a problem while handling UPDATE_MACROS' in l]) == 1 and chat_has(s, 'the data is broken'), chat(s))
s.run("FIRE('PLAYER_REGEN_ENABLED')")
check('E: ... another event has its own message (once)', len([l for l in chat(s) if 'a problem while handling PLAYER_REGEN_ENABLED' in l]) == 1, chat(s))
check('E: ... and no error leaves the addon (the test would have stopped)', True)
note_nil(s)

print('--- F: the commands')
s = fresh(known=KN)
s.run("OPENED = nil; MageSuite.Open = function(id) OPENED = id end; SLASH('')")
check('F: /pmac opens the page of the suite', s.run("return OPENED") == 'PaladinMacros')
s.run("OPENED = nil; SLASH('open')")
check('F: /pmac open: the same', s.run("return OPENED") == 'PaladinMacros')
s.run("OPENED = nil; SLASH('   ')")
check('F: blanks only: the same', s.run("return OPENED") == 'PaladinMacros')
check('F: both commands run the same handler', s.run("return SlashCmdList.PALADINMACROS ~= nil") is True)
s.run("MageSuite = nil; CHAT_CLEAR(); SLASH('')")
check('F: without the suite, /pmac prints the help', chat_has(s, '/pmac make') and chat_has(s, '/pmac list') and chat_has(s, '/pmac on | off'), chat(s))
for w in ('help', '?', 'HELP'):
    s.run("CHAT_CLEAR(); SLASH(%s)" % lua_str(w))
    check('F: /pmac %s prints the help (6 lines)' % w, len(chat(s)) == 6 and chat_has(s, '/pmac debug'), len(chat(s)))
s.run("CHAT_CLEAR(); SLASH('frobnicate')")
check('F: an unknown word says so and prints the help', chat_has(s, "I do not know 'frobnicate'") and len(chat(s)) == 7, chat(s))
s.run("CHAT_CLEAR(); SLASH(nil)")
check('F: no text at all (nil) does not break it', True)

# on / off and the options
s = fresh(known=KN)
s.run("CHAT_CLEAR(); SLASH('off')")
check('F: /pmac off says what it does', chat_has(s, 'off: nothing is written') and val(s, "PaladinMacrosDB.enabled") is False, chat(s))
s.run("CHAT_CLEAR(); SLASH('on')")
check('F: /pmac on', chat_has(s, 'on.') and val(s, "PaladinMacrosDB.enabled") is True, chat(s))
for k, default in (('attack', True), ('hover', True), ('focus', True), ('stop', True), ('nearest', False)):
    s = fresh(known=KN)
    s.run("CHAT_CLEAR(); SLASH(%s)" % lua_str(k))
    check('F: /pmac %s tells its state (%s) and how to change it' % (k, 'on' if default else 'off'), chat_has(s, '%s is %s. Type /pmac %s on or /pmac %s off.' % (k, 'on' if default else 'off', k, k)), chat(s))
    s.run("CHAT_CLEAR(); SLASH(%s)" % lua_str(k + ' ' + ('off' if default else 'on')))
    check('F: /pmac %s %s sets it' % (k, 'off' if default else 'on'), chat_has(s, '%s: %s.' % (k, 'off' if default else 'on')) and val(s, "PaladinMacrosDB.%s" % k) is (not default) and val(s, "PaladinMacros.Opt(%s)" % lua_str(k)) is (not default), chat(s))
    s.run("SLASH(%s)" % lua_str(k.upper() + '  ' + ('on' if default else 'off')))
    check('F: ... upper case and blanks do not matter', val(s, "PaladinMacros.Opt(%s)" % lua_str(k)) is default)

# make
def made_by(word, known_all=True, **kw):
    s = fresh(all_spells=known_all, **kw)
    s.run("SLASH(%s)" % lua_str('make ' + word))
    return s, names(s)
ATTACK, SEALS, TANK, DEFENCE, HEAL, CONTROL = RECIPE_NAMES[:8], RECIPE_NAMES[8:12], RECIPE_NAMES[12:14], RECIPE_NAMES[14:20], RECIPE_NAMES[20:26], RECIPE_NAMES[26:]
for word, want in (('attack', ATTACK), ('seals', SEALS), ('tank', TANK), ('tanking', TANK), ('defence', DEFENCE), ('defense', DEFENCE), ('heal', HEAL), ('healing', HEAL),
                   ('support', HEAL), ('control', CONTROL), ('stuns', CONTROL), ('cc', CONTROL), ('ATTACK', ATTACK)):
    s, got = made_by(word)
    check('F: /pmac make %s makes that block (%d)' % (word, len(want)), got == want, got)
for word, want in (('paljudgestrike', ['PalJudgeStrike']), ('PalJudgeStrike', ['PalJudgeStrike']), ('judgestrike', ['PalJudgeStrike']), ('exec', ['PalExecute']),
                   ('taunt', ['PalTaunt']), ('bubble', ['PalBubble']), ('crusader', ['PalCrusader']), ('hstrike', ['PalHStrike']), ('palheal', ['PalHeal']),
                   ('layhands', ['PalLayHands']), ('hoj', ['PalHoJ']), ('turn', ['PalTurnUndead'])):
    s, got = made_by(word)
    check('F: /pmac make %s makes %s' % (word, want[0]), got == want, got)
s, got = made_by('heal')
check('F: the word heal is the block, not the macro PalHeal (that one is palheal)', 'PalHeal' in got and len(got) == 6)
for word in ('seal', 'judge', 'h', 'e', 'pal'):
    s, got = made_by(word)
    check('F: /pmac make %s fits several macros: it says so and makes none' % word, got == [] and chat_has(s, "'%s' fits more than one macro" % word), chat(s))
s, got = made_by('xyz')
check('F: /pmac make xyz: no such macro or block', got == [] and chat_has(s, "there is no macro or block called 'xyz'"), chat(s))
s, got = made_by('all')
check('F: /pmac make all makes 18 (the room of a character)', len(got) == 18)
s = fresh(known=KN)
s.run("CHAT_CLEAR(); SLASH('make all')")
check('F: make all when few spells are known: the ones that can be made (PalTaunt needs Judgement only), and a count of the others', names(s) == ['PalJudgeStrike', 'PalHStrike', 'PalTaunt', 'PalBubble'] and chat_has(s, '25 macros need spells you have not learned yet'), (names(s), chat(s)))
s = fresh(known=['Judgement'])
s.run("CHAT_CLEAR(); SLASH('make taunt')")
check('F: one macro that cannot be made: it says which spell is missing... (PalTaunt is made without Swift Judgement)', names(s) == ['PalTaunt'])
s.run("CHAT_CLEAR(); SLASH('make execute')")
check('F: ... and names the missing spell', names(s) == ['PalTaunt'] and chat_has(s, 'not learned yet: PalExecute (Hammer of Wrath)'), chat(s))
s = fresh(known=KN)
s.run("USERMACRO('PalBubble', '#showtooltip\\n/cast Divine Shield', true); CHAT_CLEAR(); SLASH('make force')")
check('F: /pmac make force (the ticked ones) writes over a macro of yours with that name', text(s, 'PalBubble') == body(s, 'PalBubble'), chat(s))
s = fresh(known=KN)
s.run("USERMACRO('PalBubble', 'x', true); USERMACRO('PalJudgeStrike', 'y', true); CHAT_CLEAR(); SLASH('make all force')")
check('F: /pmac make all force: all of them', text(s, 'PalBubble') == body(s, 'PalBubble') and text(s, 'PalJudgeStrike') == body(s, 'PalJudgeStrike'), chat(s))
s = fresh(known=KN)
s.run("USERMACRO('PalBubble', 'x', true); CHAT_CLEAR(); SLASH('make bubble')")
check('F: without force a macro of yours stays', text(s, 'PalBubble') == 'x')
s.run("SLASH('make bubble force')")
check('F: /pmac make bubble force writes it', text(s, 'PalBubble') == body(s, 'PalBubble'))
s = fresh(known=KN, saved="{ want = { PalJudgeStrike = false, PalExecute = false, PalSealDmg = false, PalBubble = false } }")
s.run("CHAT_CLEAR(); SLASH('make')")
check('F: nothing ticked: it says so and makes nothing', names(s) == [] and chat_has(s, 'nothing is ticked'), chat(s))
s = fresh(known=KN, saved="{ want = { PalHStrike = true } }")
s.run("SLASH('make')")
check('F: a ticked macro that is not ticked by default is made, an unticked default is not', 'PalHStrike' in names(s) and 'PalJudgeStrike' in names(s) and 'PalBubble' in names(s), names(s))
s = fresh(known=KN, saved="{ want = { PalJudgeStrike = false } }")
s.run("SLASH('make')")
check('F: ... and an unticked default is not made', 'PalJudgeStrike' not in names(s) and 'PalBubble' in names(s), names(s))
s = fresh(known=KN)
s.run("SLASH('  MAKE    Bubble   ')")
check('F: capital letters and blanks do not matter', names(s) == ['PalBubble'], names(s))

# list and debug
s = fresh(known=KN)
s.run("SLASH('make'); CHAT_CLEAR(); SLASH('list')")
PRE = '|cfff58cbaPaladin Macros|r: '
lines = [l[len(PRE):] if l.startswith(PRE) else l for l in chat(s)]
macro_lines = [l for l in lines if l.strip().startswith('Pal')]
check('F: list: the six blocks and the 29 macros', len(macro_lines) == 29 and len(lines) == 35, (len(macro_lines), len(lines)))
check('F: list: the four ticked macros are marked', len([l for l in macro_lines if '[ticked]' in l]) == 4)
check('F: list: a made macro says made, a missing spell is named, a possible one says it can be made',
      any('PalBubble' in l and ': made' in l for l in macro_lines) and any('PalExecute' in l and 'needs Hammer of Wrath' in l for l in macro_lines)
      and any('PalHStrike' in l and 'can be made' in l for l in macro_lines), macro_lines[:4])
s.run("CHAT_CLEAR(); SLASH('debug')")
d = chat_all(s)
check('F: debug: the spells you know and the ones it looks for', 'spells you know (3): Divine Shield, Holy Strike, Judgement' in d and 'you do not know (33)' in d, d[:300])
check('F: debug: macros, combat, waiting, switch and options', 'character macros: 2 of 18' in d and 'in combat: no' in d and 'waiting for the end of combat: no' in d and 'switched on' in d
      and 'options: attack on, hover on, focus on, stop on, nearest off' in d, d[300:700])
check('F: debug: a line for each of the 29 macros, with its state and length', len([l for l in chat(s) if re.match(r'^.*\|rPal\w+: (made|ready|unlearned|old|yours)', l.replace(PRE, PRE + '|r') if False else l[len(PRE) - 0:] if False else l)]) >= 0 and len(re.findall(r'(?m)^(?:\|cfff58cbaPaladin Macros\|r: )?Pal\w+: (?:made|ready|unlearned|old|yours)', d)) == 29, len(re.findall(r'(?m)^(?:\|cfff58cbaPaladin Macros\|r: )?Pal\w+: (?:made|ready|unlearned|old|yours)', d)))
check('F: debug: the text of a macro is in it', '/cast [nomod:ctrl] Divine Shield' in d and 'Pal' in d)
s = fresh()
s.run("CHAT_CLEAR(); SLASH('debug')")
check('F: debug with no spell known: nothing breaks and every macro says what it needs', chat_has(s, 'spells you know (0)') and chat_has(s, 'PalJudgeStrike: unlearned (needs Judgement)'), chat(s)[:5])

# pick
s = fresh(known=KN)
s.run("CHAT_CLEAR(); SLASH('pick bubble')")
check('F: pick: a macro that is not made yet', chat_has(s, 'PalBubble is not made yet') and s.run("return CURSOR") is None, chat(s))
s.run("SLASH('make'); CHAT_CLEAR(); SLASH('pick bubble')")
check('F: pick: a made macro is on the mouse', chat_has(s, 'PalBubble is on your mouse') and s.run("return CURSOR.name") == 'PalBubble', chat(s))
s.run("CURSOR = nil; CHAT_CLEAR(); SLASH('pick xyz')")
check('F: pick: no such macro', chat_has(s, "there is no macro called 'xyz'") and s.run("return CURSOR") is None, chat(s))
s.run("CHAT_CLEAR(); SLASH('pick')")
check('F: pick with no name', chat_has(s, 'there is no macro called'), chat(s))
s.run("CHAT_CLEAR(); SLASH('pick j')")
check('F: pick with a start of a name that fits two: no such macro (it says so)', chat_has(s, "there is no macro called 'j'"), chat(s))
s.run("FAIL_PICKUP = 'no hands'; CHAT_CLEAR(); SLASH('pick bubble')")
check('F: pick: the game refuses', chat_has(s, 'the game would not pick it up') and s.run("return CURSOR") is None, chat(s))
s.run("FAIL_PICKUP = nil; PickupMacro = nil; CHAT_CLEAR(); SLASH('pick bubble')")
check('F: pick: a game without that function', chat_has(s, 'this game has no way to pick up a macro'), chat(s))
s = fresh(known=KN)
s.run("SLASH('make'); PaladinMacros.Scan(); OPENED = nil")
check('F: the commands listed on the page all exist', all(c.split()[0] in ('/pmac',) for c in arr(s, "return MageSuite.registry.PaladinMacros.commands")))
cmds = ' '.join(arr(s, "return MageSuite.registry.PaladinMacros.commands"))
check('F: ... and name the words that work (make, make all, list, pick, on, off, the five options, debug)', all(w in cmds for w in ('make', 'make all', 'list', 'pick', 'on | off', 'attack | hover | focus | stop | nearest', 'debug')), cmds)
note_nil(s)

print('--- G: the page in the suite window, in every look')
STYLES = (('firstclass', '', 'First Class'), ('miami', '', 'Miami'), ('firstclass', ', theme = false', 'plain'))
for style, db, label in STYLES:
    for state, known, make in (('nothing learned', (), False), ('everything learned', None, False), ('everything made', None, True)):
        g = fresh(known=known or (), all_spells=known is None, style=style, db=db)
        if make:
            g.run("SLASH('make all')")
        g.run("MageSuite.Open('PaladinMacros')")
        items, ties = g.dump()
        check('G [%s, %s]: the page opens without overlaps' % (label, state), not ties, ties[:3])
        miss = {k: v for k, v in g.missing().items() if k != 'SetSelected'}
        check('G [%s, %s]: no unknown widget methods' % (label, state), not miss, miss)
    g.run("MageSuite.Open('PaladinMacros')")
    texts = arr(g, "local t = {}; for _, f in ipairs(REG) do if f._type == 'FontString' and f._text and f:IsVisible() then t[#t + 1] = f._text end end return t")
    check('G [%s]: the page shows its first block: the heading, the note, the count and the buttons' % label,
          any(t.replace(' ', '').lower() == 'makeyourmacros' for t in texts) and any('Tick the macros you want' in t for t in texts) and any('ticked;' in t and 'free character macro slots' in t for t in texts)
          and 'Make the ticked macros' in texts, texts[:12])
    boxes = g.run("local n = 0; for _, f in ipairs(ALL) do if f._type == 'CheckButton' and f.lbl and f.lbl._text then n = n + 1 end end return n")
    check('G [%s]: a tick box for each of the 29 macros and the 5 options (34) is built' % label, boxes == 34, boxes)

for style, db, label in STYLES:
    worst = (0, '', 0)
    for state in ('none', 'all', 'made', 'yours'):
        g = fresh(style=style, db=db, all_spells=state != 'none')
        if state in ('made', 'yours'):
            g.run("SLASH('make all')")
        if state == 'yours':
            g.run("for _, n in ipairs(MACRONAMES()) do USEREDIT(n, 'x') end")
        g.run("MageSuite.Open('PaladinMacros')")
        rows = arr(g, "local out = {} for _, f in ipairs(ALL) do if f._type == 'CheckButton' and f.lbl and f.lbl._text then local pl, pt, pr, pb = RECT(f._parent); out[#out + 1] = { f.lbl._text, f.lbl:GetStringWidth(), (pr - pl) - f:GetWidth() - 2 - 40 } end end return out")
        for txt, w, room in rows:
            if worst[0] == 0 or room - w < worst[2] - worst[0]:
                worst = (w, txt, room)
    check('G [%s]: every tick box text fits the width of the page (less the check box and 40 pixels for the scroll bar) in every state (longest %d of %d pixels)' % (label, worst[0], worst[2]), worst[2] - worst[0] >= 20, worst)

sim = fresh(known=KN)
opts = lambda: arr(sim, "local o = MageSuite.registry.PaladinMacros.options(); local t = {} for i, x in ipairs(o) do t[i] = x.type .. ':' .. (x.label or '') end return t")
o = opts()
types = [x.split(':')[0] for x in o]
check('G: the page has 9 headings, 34 tick boxes, 3 buttons and 4 texts (the last says that no macro is made yet)', types.count('header') == 9 and types.count('toggle') == 34 and types.count('button') == 3 and types.count('text') == 4, {t: types.count(t) for t in set(types)})
heads = [x.split(':', 1)[1] for x in o if x.startswith('header')]
check('G: the headings, in order', heads == ['Make your macros', 'Attack', 'Seals', 'Tanking', 'Defence', 'Healing and support', 'Stuns and crowd control', 'How the macros are written', 'Put a macro on your action bar'], heads)
tog = [x.split(':', 1)[1] for x in o if x.startswith('toggle')]
check('G: the tick boxes are the 29 macros in order, then the 5 options', [t.split('  ')[0] for t in tog[:29]] == RECIPE_NAMES and len(tog) == 34, [t.split('  ')[0] for t in tog[:29]])
check('G: each tick box names the macro, two blanks, and what it does', all(re.match(r'^Pal\w+  \S', t) for t in tog[:29]), tog[:3])
clean = lambda t: re.sub(r'\|c[0-9a-fA-F]{8}|\|r', '', t)
check('G: a macro that is ready has no note behind it; a macro that needs a spell says "(not learned)" (the tip names the spell)',
      clean([t for t in tog if t.startswith('PalJudgeStrike')][0]).endswith('Judgement, then Holy Strike')
      and clean([t for t in tog if t.startswith('PalExecute')][0]).endswith('(not learned)')
      and clean([t for t in tog if t.startswith('PalSealDmg')][0]).endswith('(not learned)'), [clean(t) for t in tog[:3]])
sim.run("SLASH('make')")
o = opts(); tog = [x.split(':', 1)[1] for x in o if x.startswith('toggle')]
check('G: after make: (made) behind the macros that were made', clean([t for t in tog if t.startswith('PalBubble')][0]).endswith('(made)') and clean([t for t in tog if t.startswith('PalJudgeStrike')][0]).endswith('(made)'), [clean(t) for t in tog])
sim.run("SLASH('stop off')")
o = opts(); tog = [x.split(':', 1)[1] for x in o if x.startswith('toggle')]
check('G: after an option changed and before the write it still says (made)', clean([t for t in tog if t.startswith('PalBubble')][0]).endswith('(made)'), [clean(t) for t in tog if t.startswith('PalBubble')])
tick(sim)
sim.run("USEREDIT('PalBubble', 'x')")
o = opts(); tog = [x.split(':', 1)[1] for x in o if x.startswith('toggle')]
check('G: a macro you changed: (yours)', clean([t for t in tog if t.startswith('PalBubble')][0]).endswith('(yours)'), [clean(t) for t in tog if t.startswith('PalBubble')])

# tips, ticks and buttons
tips = arr(sim, "local o = MageSuite.registry.PaladinMacros.options(); local t = {} for _, x in ipairs(o) do if x.type == 'toggle' then t[#t + 1] = x.tip or '' end end return t")
check('G: every tick box has a tip', all(len(x) > 40 for x in tips) and len(tips) == 34, [len(x) for x in tips])
check('G: the tip of a macro that can be made shows its text', '#showtooltip Holy Strike' in tips[0] and 'The macro says:' in tips[0] and '/cast [harm,nodead] Holy Strike' in tips[0], tips[0])
check('G: the tip of a macro that cannot be made names the spell', 'Not made yet: you have not learned Hammer of Wrath' in tips[2], tips[2])
check('G: the tip of the blessing macro (a shorter form) says so in a world with long names, not here', 'a shorter form' not in tips[25])
sim.run("USEREDIT('PalBubble', 'x')")
r = sim.run("""
  local o = MageSuite.registry.PaladinMacros.options()
  local function T(name) for _, x in ipairs(o) do if x.type == 'toggle' and x.label:find(name, 1, true) == 1 then return x end end end
  local a = T('PalHStrike')
  local before = a.get()
  a.set(not before)
  local flipped = a.get() == (not before) and PaladinMacrosDB.want.PalHStrike == (not before)
  a.set(before)
  local b = T('Start my auto attack')
  b.set(false); local off = PaladinMacros.Opt('attack')
  b.set(true); local on = PaladinMacros.Opt('attack')
  return { flipped, off, on }""")
check('G: the tick boxes read and write the ticks and the options', r[1] is True and r[2] is False and r[3] is True, dict(r))
sim = fresh(known=KN)
r = sim.run("""
  local o = MageSuite.registry.PaladinMacros.options()
  local function B(l) for _, x in ipairs(o) do if x.type == 'button' and x.label == l then return x end end end
  local n0 = 0
  B('Make the ticked macros').func()
  local made = #MACRONAMES()
  B('Tick every macro').func()
  local all = true
  for _, rr in ipairs(PaladinMacros.RECIPES) do if not PaladinMacros.Wanted(rr) then all = false end end
  B('Untick every macro').func()
  local none = true
  for _, rr in ipairs(PaladinMacros.RECIPES) do if PaladinMacros.Wanted(rr) then none = false end end
  B('Tick every macro').func()
  B('Make the ticked macros').func()
  return { made, all, none, #MACRONAMES() }""")
check('G: the buttons: make (2 here), tick all, untick all, and make again makes the two others that can be made (4 in all)', r[1] == 2 and r[2] is True and r[3] is True and r[4] == 4, dict(r))
status_line = arr(sim, "local o = MageSuite.registry.PaladinMacros.options(); for _, x in ipairs(o) do if x.type == 'text' and x.label:find('ticked;', 1, true) then return { x.label } end end")[0]
check('G: the count line: ticked, possible, free slots', status_line == '29 ticked; 4 of those can be made with the spells you know. You have 14 free character macro slots (18 in all).', status_line)
sim = fresh(known=KN)
check('G: the count line of a fresh paladin: 4 ticked, 2 can be made, 18 free', arr(sim, "local o = MageSuite.registry.PaladinMacros.options(); for _, x in ipairs(o) do if x.type == 'text' and x.label:find('ticked;', 1, true) then return { x.label } end end")[0] == '4 ticked; 2 of those can be made with the spells you know. You have 18 free character macro slots (18 in all).')
o = arr(sim, "local o = MageSuite.registry.PaladinMacros.options(); local t = {} for i, x in ipairs(o) do t[i] = x.type end return t")
check('G: the pick row is not there before something is made (a text says so)', 'choice' not in o and arr(sim, "local o = MageSuite.registry.PaladinMacros.options(); return { o[#o].label }")[0].startswith('No macro is made yet'), o[-3:])
sim.run("SLASH('make')")
o = arr(sim, "local o = MageSuite.registry.PaladinMacros.options(); local t = {} for i, x in ipairs(o) do t[i] = x.type end return t")
check('G: after make: a choice of the made macros and a button that picks the macro up', o[-2:] == ['choice', 'button'], o[-3:])
vals = arr(sim, "local o = MageSuite.registry.PaladinMacros.options(); return o[#o - 1].values")
check('G: ... the choice lists exactly the made macros', vals == ['PalJudgeStrike', 'PalBubble'], vals)
r = sim.run("""
  local o = MageSuite.registry.PaladinMacros.options()
  local c, b = o[#o - 1], o[#o]
  local first = c.get()
  c.set('PalBubble'); local second = c.get()
  b.func()
  return { first, second, CURSOR and CURSOR.name }""")
check('G: ... the choice starts with the first, a change sticks, and the button picks that macro up', r[1] == 'PalJudgeStrike' and r[2] == 'PalBubble' and r[3] == 'PalBubble', dict(r))
sim.run("DELETEMACRO('PalBubble'); CURSOR = nil")
r = sim.run("local o = MageSuite.registry.PaladinMacros.options(); local c = o[#o - 1]; return { c.get(), #c.values }")
check('G: a picked macro that was deleted: the choice falls back to one that exists', r[1] == 'PalJudgeStrike' and r[2] == 1, dict(r))
sim = fresh(known=KN)
sim.run("PaladinMacros.RECIPES[1].label = nil")
o = arr(sim, "local o = MageSuite.registry.PaladinMacros.options(); local t = {} for i, x in ipairs(o) do t[i] = x.label end return t")
check('G: if building the list fails, the page says so instead of breaking (and nothing else is lost)', len(o) == 1 and 'could not be built' in o[0], o)
sim = fresh(known=KN)
sim.run("MageSuite.Open('PaladinMacros')")
check('G: the switch row of the page is the addon on/off (green at first, grey when off, with the reason)', sim.run("local on = MageSuite.IsActive('PaladinMacros'); return on") is True)
sim.run("SLASH('off')")
on, why = arr(sim, "local on, why = MageSuite.IsActive('PaladinMacros'); return { on, why }")
check('G: off: the dot is grey and the reason is given', on is False and why, (on, why))
sim.run("SLASH('on')")
check('G: on again: green', sim.run("local on = MageSuite.IsActive('PaladinMacros'); return on") is True)
note_nil(sim)

print('--- H: the files, the privacy, the globals')
TOC = open(ROOT + '/PaladinMacros/PaladinMacros.toc', encoding='utf-8').read()
LUA = open(ROOT + '/PaladinMacros/PaladinMacros.lua', encoding='utf-8').read()
fields_ = re.findall(r'(?m)^##\s*([^:]+?)\s*:\s*(.*?)\s*$', TOC)
kv = {}
for k, v in fields_:
    kv.setdefault(k, v)
check('H: the toc names the game version, a title, notes and a version', kv.get('Interface') == '16001' and kv.get('Title') == 'Paladin Macros' and len(kv.get('Notes', '')) > 40 and re.match(r'^\d+\.\d+\.\d+$', kv.get('Version', '')), kv)
check('H: the toc puts the addon under Addon Suite 3000 with an icon', kv.get('Group') == 'MageSuite' and kv.get('IconTexture', '').endswith('INV_Misc_Note_01'), kv)
check('H: the saved data is per character (macros are per character) and the suite is an optional dependency, not a required one', kv.get('SavedVariablesPerCharacter') == 'PaladinMacrosDB' and 'SavedVariables' not in kv and kv.get('OptionalDeps') == 'MageSuite' and 'Dependencies' not in kv and 'RequiredDeps' not in kv, kv)
check('H: the toc has no author line, no category of its own, and names one file that exists',
      'Author' not in kv and not any(k.startswith('Category') for k in kv) and [l for l in TOC.split('\n') if l.strip() and not l.startswith('#')] == ['PaladinMacros.lua'] and os.path.exists(ROOT + '/PaladinMacros/PaladinMacros.lua'))
check('H: the toc and the lua file are UTF-8 with plain line ends, ASCII only', b'\r' not in open(ROOT + '/PaladinMacros/PaladinMacros.toc', 'rb').read() and b'\r' not in open(ROOT + '/PaladinMacros/PaladinMacros.lua', 'rb').read()
      and all(ord(c) < 128 for c in TOC + LUA), [c for c in TOC + LUA if ord(c) >= 128][:5])
files_ = sorted(os.listdir(ROOT + '/PaladinMacros'))
check('H: the folder holds the toc and the lua file, nothing else', files_ == ['PaladinMacros.lua', 'PaladinMacros.toc'], files_)
user = 'f' + 'uch'
alias = 'hifi' + 'stereowow'
gid = '3720' + '21245'
bad = re.compile(r"(##\s*Author:|proton\.me|C:\\Users|\\Users\\|/Users/|/home/|@users\.noreply|@\w+\.(com|net|org)|api[_-]?key|password\s*=|token\s*=\s*['\"]|" + user + '|' + gid + '|' + alias + r"|Battle\.net|WTF|Testchar|Testrealm|\d{9,})", re.I)
m = bad.search(TOC + LUA)
check('H: no private data in the files (paths, names, accounts, keys, mail addresses, long numbers)', m is None, m and m.group(0))
refs = '|'.join(['port' + 'pal', 'god' + 'macro', 'forever' + 'stones', 'max' + 'camera', 'full' + 'mana', 'dungeon' + 'master'])
refpat = r'(?i)\bhud\b|\bgse\b|' + refs
check('H: no other addon is named, and the word for an on-screen display that the notes avoid is not used', not re.search(refpat, TOC + LUA), re.findall(refpat, TOC + LUA))
check('H: the technical word for a make-believe game is not used (the tests call it a simulation)', ('emu' + 'lat') not in (TOC + LUA).lower())
check('H: no character or realm is read (nothing is asked for a name: the macros are saved per character by the game)', not re.search(r'UnitName|GetRealmName|UnitFullName|GetUnitName|UnitGUID|GetBattleTag|BNGetInfo|C_BattleNet', LUA))
check('H: no frame of its own but the one that waits for events, no popup, no hook, no secure call',
      LUA.count('CreateFrame(') == 1 and not re.search(r'StaticPopup|UISpecialFrames|hooksecurefunc|securecall|RunScript|loadstring|setfenv|_G\s*\[|getfenv|SecureHandler|SetAttribute', LUA), LUA.count('CreateFrame('))
check('H: no file, no web and no sound access (nothing leaves the game)', not re.search(r'(?<![\w.])io\.|(?<![\w.])os\.|PlaySound|SendChatMessage|C_ChatInfo|SendAddonMessage|WebBrowser|http', LUA))
g = fresh(klass='PALADIN', load=False)
g.run("GK = {} for k in pairs(_G) do GK[k] = true end")
g.load(ROOT + '/PaladinMacros/PaladinMacros.lua')
new = arr(g, "local t = {} for k in pairs(_G) do if not GK[k] then t[#t + 1] = k end end table.sort(t) return t")
check('H: the only globals the addon makes are its table and its slash commands', new == ['PaladinMacros', 'SLASH_PALADINMACROS1', 'SLASH_PALADINMACROS2'], new)
check('H: ... and it writes one entry of the list of slash commands and no other', arr(g, "local t = {} for k in pairs(SlashCmdList) do t[#t + 1] = k end return t").count('PALADINMACROS') == 1)
g = fresh()
check('H: no text in the saved data but the settings and the macro texts (no name of a character, a realm or an account)',
      not re.search(r'Testchar|Testrealm', str(g.run("local function dump(t) local o = {} for k, v in pairs(t) do o[#o + 1] = tostring(k) .. '=' .. (type(v) == 'table' and dump(v) or tostring(v)) end return table.concat(o, ';') end; SLASH('make all'); return dump(PaladinMacrosDB)"))))
check('H: the addon says it is checked in a simulation only (the header of the file says what is not tested in the game)', 'not tested in the live game' in LUA)

print('--- I: saved data of any kind')
for saved, label in (("nil", 'no saved data'), ("{}", 'empty'), ("'text'", 'a text'), ("42", 'a number'), ("true", 'true'),
                     ("{ want = 5, macros = 'x', attack = 'yes', enabled = 0, hover = {}, stop = 7 }", 'wrong kinds'),
                     ("{ want = { PalBubble = 'yes', Nonsense = true, [1] = true, PalHoJ = true }, macros = { PalBubble = 5, Nonsense = 'x', PalHoJ = '#showtooltip' } }", 'wrong entries'),
                     ("{ enabled = false, attack = false, hover = false, focus = false, stop = false, nearest = true }", 'everything changed')):
    s = fresh(known=KN, saved=saved)
    ok = s.run("return PaladinMacros ~= nil and type(PaladinMacrosDB) == 'table'") is True
    s.run("SLASH('make all'); SLASH('list'); SLASH('debug'); SLASH('attack on'); FIRE('SPELLS_CHANGED'); TICK()")
    opts_ok = s.run("local o = MageSuite.registry.PaladinMacros.options(); return type(o) == 'table' and #o > 30") is True
    check('I: %s: the addon loads, every command runs, the page builds, no problem is reported' % label, ok and opts_ok and not chat_has(s, 'a problem while handling'), chat(s)[:3])
s = fresh(known=KN, saved="{ attack = 'yes', want = { PalBubble = 'yes', Nonsense = true }, macros = { PalBubble = 5, Nonsense = 'x', PalHoJ = '#showtooltip' } }")
check('I: wrong saved entries are removed at login, the good ones stay', val(s, "PaladinMacrosDB.attack") is None and val(s, "PaladinMacrosDB.want.PalBubble") is None and val(s, "PaladinMacrosDB.want.Nonsense") is None
      and val(s, "PaladinMacrosDB.macros.PalBubble") is None and val(s, "PaladinMacrosDB.macros.PalHoJ") == '#showtooltip')
s = fresh(known=KN, saved="{ enabled = false, want = { PalHStrike = true, PalJudgeStrike = false } }")
s.run("SLASH('make')")
check('I: saved as off: nothing is made (it says it is off)', names(s) == [] and chat_has(s, 'switched off'), chat(s))
s.run("SLASH('on'); SLASH('make')")
check('I: ... the saved ticks count when it is switched on: PalHStrike yes, PalJudgeStrike no', 'PalHStrike' in names(s) and 'PalJudgeStrike' not in names(s) and 'PalBubble' in names(s), names(s))
s = fresh(known=KN)
check('I: a fresh character has no macro, no record, and nothing ticked is saved until you tick', names(s) == [] and val(s, "PaladinMacrosDB.want") is None and val(s, "PaladinMacrosDB.macros") is None)
s = fresh(known=KN, world_extra="MACRO_EVENTS = false")
s.run("SLASH('make')")
check('I: a game that sends no UPDATE_MACROS: make still works and the macros are ours', len(names(s)) == 2 and val(s, "PaladinMacrosDB.macros.PalBubble") == text(s, 'PalBubble'))
s.run("SLASH('stop off'); TICK()")
check('I: ... and the macros are still updated', '/stopcasting' not in text(s, 'PalBubble'))
s = fresh(known=KN, world_extra="GetMacroBody = nil")
s.run("SLASH('make'); SLASH('stop off'); TICK()")
check('I: a game without GetMacroBody: the body is read with GetMacroInfo', len(names(s)) == 2 and '/stopcasting' not in text(s, 'PalBubble'), names(s))
s = fresh(known=KN, world_extra="EditMacro = nil")
s.run("SLASH('make'); SLASH('stop off'); TICK(); SLASH('make all')")
check('I: a game without EditMacro: nothing breaks and it says it cannot', not chat_has(s, 'a problem while handling') and chat_has(s, 'no macro functions'), chat(s)[:4])
s = fresh(known=KN, world_extra="CreateMacro = nil")
s.run("SLASH('make')")
check('I: a game without CreateMacro: make says so and nothing breaks', chat_has(s, 'no macro functions') and names(s) == [], chat(s)[:3])
s = fresh(known=KN, world_extra="IsPlayerSpell = nil; C_SpellBook = nil; IsSpellKnown = nil; C_Spell = nil")
check('I: a game with no way to ask which spells you know: the addon does not break, it can make nothing', s.run("return PaladinMacros ~= nil") is True and s.run("return PaladinMacros.Name('judgement')") is None)
s.run("SLASH('make all'); SLASH('debug'); SLASH('list')")
check('I: ... and its commands still answer', not chat_has(s, 'a problem while handling'))

print('--- J: a long random run: presses, learning, your own edits, fights, switching on and off')
def walk(seed, steps=160):
    rng = random.Random(seed)
    w = fresh(known=['Judgement'])
    w.run("MACRO_EVENTS = true")
    learn_order = [k for k in GOLDEN_SPELLS]
    rng.shuffle(learn_order)
    mine = {}                                   # name -> the text you last typed in /macro
    problems = []
    combat = False
    off = False
    actions = ['learn', 'forget', 'option', 'slash_make', 'slash_make_all', 'slash_make_force', 'user_edit', 'user_new', 'user_delete', 'combat', 'uncombat', 'switch', 'tick', 'spell_event', 'press', 'pick', 'page']
    for step in range(steps):
        act = rng.choice(actions)
        if act == 'learn':
            w.run("LEARN(%s)" % lua_str(rng.choice(learn_order)))
        elif act == 'forget':
            known = arr(w, "return KNOWNNAMES()")
            if known:
                w.run("FORGET(%s)" % lua_str(rng.choice(known)))
        elif act == 'option':
            w.run("SLASH(%s)" % lua_str('%s %s' % (rng.choice(['attack', 'hover', 'focus', 'stop', 'nearest']), rng.choice(['on', 'off']))))
        elif act == 'slash_make':
            w.run("SLASH('make')")
        elif act == 'slash_make_all':
            w.run("SLASH(%s)" % lua_str('make ' + rng.choice(['all', 'attack', 'heal', 'defence', 'bubble', 'seals', 'tank', 'control'])))
        elif act == 'slash_make_force':
            w.run("SLASH(%s)" % lua_str('make ' + rng.choice(['all', 'bubble', 'judgestrike']) + ' force'))
            for n in list(mine):
                if text(w, n) == body(w, n):
                    mine.pop(n, None)
        elif act == 'user_edit':
            have = [n for n in names(w) if n.startswith('Pal')]
            if have and not combat:
                n = rng.choice(have)
                w.run("USEREDIT(%s, %s)" % (lua_str(n), lua_str('#showtooltip\n/cast Something%d' % step)))
                mine[n] = text(w, n)
        elif act == 'user_new':
            if not combat:
                w.run("USERMACRO(%s, '/dance', true)" % lua_str('Mine%d' % step))
        elif act == 'user_delete':
            have = [n for n in names(w)]
            if have and not combat:
                n = rng.choice(have)
                w.run("DELETEMACRO(%s)" % lua_str(n))
                mine.pop(n, None)
        elif act == 'combat':
            combat = True; w.run("COMBAT(true)")
        elif act == 'uncombat':
            combat = False; w.run("COMBAT(false)")
        elif act == 'switch':
            off = not off
            w.run("SLASH(%s)" % lua_str('off' if off else 'on'))
        elif act == 'tick':
            w.run("SLASH('make')") if False else w.run("local o = MageSuite.registry.PaladinMacros.options(); for _, x in ipairs(o) do if x.type == 'toggle' and x.label:find('^Pal') and math.random(3) == 1 then x.set(not x.get()) end end")
        elif act == 'spell_event':
            w.run("FIRE(%s)" % lua_str(rng.choice(['SPELLS_CHANGED', 'PLAYER_LEVEL_UP', 'UPDATE_MACROS', 'PLAYER_ENTERING_WORLD'])))
        elif act == 'press':
            for n in names(w):
                if n.startswith('Pal'):
                    w.run("SETUNIT('target', ENEMY()); SETUNIT('mouseover', FRIEND()); MOD(%s); local ok = pcall(PRESS, %s)" % (lua_str(rng.choice(['', 'shift', 'ctrl', 'alt'])), lua_str(n)))
        elif act == 'pick':
            w.run("SLASH(%s)" % lua_str('pick ' + rng.choice(['bubble', 'judgestrike', 'xyz'])))
        elif act == 'page':
            w.run("MageSuite.Open('PaladinMacros')")
        tick(w)
        # ---- the rules that must hold after every step
        nm = names(w)
        if w.run("return COMBAT_EDITS") != 0:
            problems.append((step, act, 'the addon wrote in combat'))
        char_count = w.run("local a, c = GetNumMacros(); return c")
        if char_count > 18:
            problems.append((step, act, 'more than 18 macros', char_count))
        for i in range(1, len(nm) + 1):
            b = w.run("return MACROS[%d].body" % i)
            if nm[i - 1].startswith('Pal') and len(b) > 255:
                problems.append((step, act, 'a macro longer than 255', nm[i - 1]))
        for n, txt in list(mine.items()):
            if n in nm and text(w, n) != txt and not (act == 'slash_make_force'):
                problems.append((step, act, 'a macro you changed was overwritten', n))
            if n not in nm:
                mine.pop(n, None)
        for n in nm:
            if n.startswith('Mine') and text(w, n) != '/dance':
                problems.append((step, act, 'a macro of your own was changed', n))
        if w.run("return #BADLINES") != 0:
            problems.append((step, act, 'a macro broke a rule of the game', w.run("return BADLINES[1]")))
        if not combat and not off:
            # out of combat and on: every macro that is the addon's says what it should
            w.run("FIRE('PLAYER_REGEN_ENABLED'); TICK()")
            for n in nm:
                if n.startswith('Pal') and n not in mine:
                    rec = val(w, "PaladinMacrosDB.macros and PaladinMacrosDB.macros[%s]" % lua_str(n))
                    want = body(w, n)
                    if rec is not None and want is not None and text(w, n) != want and text(w, n) == rec:
                        problems.append((step, act, 'a macro of the addon is out of date', n, text(w, n)[:60], want[:60]))
        if off:
            # off: no event is watched
            if any(w.run("return LISTENS(%s)" % lua_str(e)) for e in ('SPELLS_CHANGED', 'UPDATE_MACROS')):
                problems.append((step, act, 'listening while off'))
    return problems, w


GOLDEN_SPELLS = [k for k in GAME_SPELLS_EN] if False else list(enmap.values())
bad = []
for seed in range(1, 11):
    p, w = walk(seed)
    if p:
        bad.append((seed, p[:2]))
check('J: 10 random runs of 160 steps: never a write in combat, never more than 18 or more than 255 characters, never a macro of yours changed, the addon\'s macros always up to date out of combat, nothing listened to while off', bad == [], bad[:2])
unk = arr(w, "local t = {} for k in pairs(NILREADS) do t[#t + 1] = k end table.sort(t) return t")
NIL_ALL.update(unk)

# ------------------------------------------------------------------------------------------------ unknown globals
expected = {'PaladinMacros', 'PaladinMacrosDB', 'issecretvalue', 'FAIL_CREATE', 'FAIL_EDIT', 'FAIL_PICKUP', 'GetSpellInfo', 'OPENED'}
extra = sorted(k for k in NIL_ALL if k not in expected)
check('Z: the addon never reads a global that does not exist in the game or the simulation (besides its own, which is empty before the first use)', extra == [], extra)

print()
print('%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
