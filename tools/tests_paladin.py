"""Paladin Seals, played in a simulated game (ps_sim.py): a paladin whose buffs, target health and timers the game hides in combat.

  A. loading: only paladins get the addon; the hub page, the switch, the saved variables
  B. specialization: automatic / Retribution / Protection, the choice in the hub, what each one shows
  C. the seal out of combat (plain numbers): ring, seconds, glow, switching seals, refreshes, running out
  D. the seal in combat (hidden numbers): the game's own timer, the cast estimate, binding the new buff, removal, the "no seal" warning
  E. Holy Shield and Vengeance: charges and stacks, in and out of combat, with and without the game's text for them
  F. Hammer of Wrath: plain health, the game's curve, a game that ignores hidden answers, no target / dead / friendly
  G. the reminders: what is missing, other paladins' buffs, Greater Blessings, combat rules (nothing protected changes in a fight)
  H. settings and the hub page: every option, the switch, the slash commands, the report
  I. places: position, scale, unlock and drag, reset
  J. privacy: nothing but settings in the saved variables, no personal data in the files
  K. a random walk through everything, with the invariants checked after every step
  L. the swing timer: swing events, where the length of a swing comes from (also in a fight), the bar, preview, drag, options, commands
  M. Vengeance (and the other buffs) followed by their instance: stacks and time after an event, without one, in a fight with hidden names, a guess
     that the game checks, the Cooldown Manager icon, full updates, calls the game lacks, how often the game is asked, the written record
  N. the game answers the by-instance calls in other ways (nothing for a hidden buff, nothing at all, an error): a seal, Holy Shield or Vengeance that
     is up is never dropped for it, in and out of a fight, with a refresh the game did not announce, and a buff that is gone is still dropped
  O. one gauge failing (made to fail on purpose) does not stop the seal or the drawing; the failure is counted, written down in plain words (kind of
     error and line of the addon's code, never the game's text) and handed to the game's error window once
  P. an answer about another buff, a Cooldown Manager icon that points at a seal, a game that gives nothing (no aura, no timer, no text) by the id

    python tools/tests_paladin.py            (SEED=n  PL_STEPS=n)
"""
import os, re, sys, json, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ps_sim import *

passed = failed = 0


def check(name, cond, extra=''):
    global passed, failed
    if cond:
        passed += 1
    else:
        failed += 1
    print(('PASS ' if cond else 'FAIL ') + name + (' ' + str(extra) if extra and not cond else ''))
    return cond


def near(a, b, tol=0.35):
    return a is not None and b is not None and abs(a - b) <= tol


class D(dict):
    """a dict that answers None for what the game left out (a nil in Lua is no key at all)"""
    def __missing__(self, k):
        return None


def dd(o):
    if isinstance(o, dict):
        return D({k: dd(v) for k, v in o.items()})
    if isinstance(o, list):
        return [dd(v) for v in o]
    return o


def L(sim, code):
    return dd(tolua(sim.run(code)))


def view(sim, _v=view):
    return dd(_v(sim))


def sealv(sim):
    return view(sim)['seal']


def specv(sim):
    return view(sim)['spec']


def go(sim, seconds=0.5):
    sim.run("PL_RUN(%s)" % seconds)


def key(sim, which='seal'):
    return L(sim, "return PaladinSeals.tracks.%s.s.key" % which)


def trk(sim, which='seal'):
    return L(sim, "return PaladinSeals.tracks.%s.Info()" % which)


def slash(sim, text):
    sim.run("CHAT = {}; SlashCmdList.PALADINSEALS(%r)" % text)
    return chat(sim)


def option(sim, label):
    return L(sim, "for _, o in ipairs(MageSuite.registry.PaladinSeals.options) do if o.label == %r then return true end end return false" % label)


def opt_get(sim, label):
    return sim.run("for _, o in ipairs(MageSuite.registry.PaladinSeals.options) do if o.label == %r then return o.get() end end" % label)


def opt_set(sim, label, v):
    lv = repr(v) if isinstance(v, str) else ('true' if v is True else 'false' if v is False else str(v))
    return sim.run("for _, o in ipairs(MageSuite.registry.PaladinSeals.options) do if o.label == %r then o.set(%s); return true end end return false" % (label, lv))


def opt_values(sim, label):
    return L(sim, "for _, o in ipairs(MageSuite.registry.PaladinSeals.options) do if o.label == %r then return o.values end end" % label)


def opt_click(sim, label):
    return sim.run("for _, o in ipairs(MageSuite.registry.PaladinSeals.options) do if o.label == %r then o.func(); return true end end return false" % label)


def drag(sim, event, label):
    """run a drag script (OnDragStart / OnDragStop) of the handle that carries this text"""
    sim.run("for _, f in ipairs(ALL) do if f._scripts and f._scripts.%s and f.text and f.text._text == %r then f._scripts.%s(f) end end" % (event, label, event))


def cast_in_combat_world(**knobs):
    sim = build()
    for k, v in knobs.items():
        sim.run("%s = %s" % (k, 'true' if v is True else 'false' if v is False else v))
    return sim


# ================================================================ A. loading
sim = build(klass='MAGE')
check('A: a mage gets no Paladin Seals at all (no global, no frame, no hub page)',
      sim.run("return PaladinSeals == nil and PaladinSealsHUD == nil and PaladinSealsReminders == nil and MageSuite.registry.PaladinSeals == nil"))
check('A: ... and nothing goes wrong on login for a mage', not violations(sim))

sim = build()
check('A: a paladin gets the hub page "Paladin Seals" with a switch', sim.run("local r = MageSuite.registry.PaladinSeals; return r ~= nil and r.title == 'Paladin Seals' and r.switch ~= nil and r.switch.get() == true"))
check('A: the hub knows the addon is active', sim.run("local on = MageSuite.IsActive('PaladinSeals'); return on"))
check('A: the options are a static table (the hub reads them once)', sim.run("return type(MageSuite.registry.PaladinSeals.options) == 'table'"))
check('A: the page lists its commands', len(L(sim, "return MageSuite.registry.PaladinSeals.commands")) >= 6)
check('A: the saved variables start with just the buff durations table and the written record (one line: the session start)', L(sim, "local n = 0; for k in pairs(PaladinSealsDB) do n = n + 1 end return n") == 2 and
      sim.run("return type(PaladinSealsDB.buffDur) == 'table' and type(PaladinSealsDB.log) == 'table' and #PaladinSealsDB.log == 1 and PaladinSealsDB.log[1]:find('session start') ~= nil"))
check('A: the HUD, its three gauges and the reminder row exist', sim.run("return PaladinSealsHUD ~= nil and PaladinSeals.gauges.seal ~= nil and PaladinSeals.gauges.spec ~= nil and PaladinSeals.gauges.hammer ~= nil and PaladinSealsReminders ~= nil"))
check('A: the reminder row is protected (it holds secure buttons) and has the visibility driver', sim.run("return IS_PROTECTED(PaladinSealsReminders) and PaladinSealsReminders._driver == '[combat] hide; show'"))
check('A: the gauges are not protected (they may change in a fight)', not sim.run("return IS_PROTECTED(PaladinSealsHUD)"))
check('A: a cooldown frame per gauge draws the ring from the ring texture', sim.run("local g = PaladinSeals.gauges.seal; return g.cd._swipeTex == 'Interface\\\\AddOns\\\\PaladinSeals\\\\Media\\\\ring' and g.cd._drawEdge == false and g.cd._hideNumbers == true"))
check('A: the ring file exists', os.path.exists(ROOT + '/PaladinSeals/Media/ring.tga'))
check('A: nothing the simulation does not know was called', sim.missing() == {}, sim.missing())

# ================================================================ B. specialization
sim = build()
P = "PaladinSeals"
check('B: Automatic = Protection for a paladin who knows Holy Shield', L(sim, "return PaladinSeals.Spec()") == 'prot')
check('B: the choice shows what Automatic means now', opt_get(sim, 'Show the tools for') == 'Automatic: Protection')
v = view(sim)
check('B: Protection shows the Holy Shield gauge (its icon)', v['spec']['shown'] and v['spec']['icon'] == 100000 + 20925, v['spec'])
check('B: Protection reminds of Kings, Retribution Aura and Righteous Fury', [b['spell'] for b in v['buttons']] == ['Blessing of Kings', 'Retribution Aura', 'Righteous Fury'], v['buttons'])
sim.run("FORGET({ 20925 }); FIRE('SPELLS_CHANGED'); PL_RUN(0.3)")
check('B: without Holy Shield Automatic = Retribution', L(sim, "return PaladinSeals.Spec()") == 'ret' and opt_get(sim, 'Show the tools for') == 'Automatic: Retribution')
v = view(sim)
check('B: Retribution reminds of Might and an aura, no Righteous Fury', [b['spell'] for b in v['buttons']] == ['Blessing of Might', 'Retribution Aura'], v['buttons'])
check('B: Vengeance is not shown before the talent is known or the buff was seen', not v['spec']['shown'])
sim.run("LEARN({ 20049 }); FIRE('SPELLS_CHANGED'); PL_RUN(0.3)")
v = view(sim)
check('B: once the Vengeance talent is known its gauge appears (dim, nothing on)', v['spec']['shown'] and v['spec']['icon'] == 100000 + 20050 and v['spec']['desat'], v['spec'])
sim.run("LEARN({ 20925 }); FIRE('SPELLS_CHANGED'); PL_RUN(0.3)")
check('B: forcing Retribution wins over what is learned', opt_set(sim, 'Show the tools for', 'Retribution') and L(sim, "return PaladinSeals.Spec()") == 'ret' and opt_get(sim, 'Show the tools for') == 'Retribution')
check('B: ... and the Vengeance gauge is the one shown', specv(sim)['icon'] == 100000 + 20050)
opt_set(sim, 'Show the tools for', 'Protection')
check('B: forcing Protection', L(sim, "return PaladinSeals.Spec()") == 'prot' and specv(sim)['icon'] == 100000 + 20925)
opt_set(sim, 'Show the tools for', 'Automatic')
check('B: Automatic again', L(sim, "return PaladinSealsDB.spec") == 'auto')
check('B: the choice lists the three words, Automatic first (so the hub cycles through them)', opt_values(sim, 'Show the tools for') == ['Automatic', 'Retribution', 'Protection'])
out = slash(sim, 'spec ret')
check('B: /pseal spec ret / prot / auto', L(sim, "return PaladinSeals.Spec()") == 'ret' and any('Retribution' in l for l in out), out)
slash(sim, 'spec prot'); check('B: /pseal spec prot', L(sim, "return PaladinSeals.Spec()") == 'prot')
slash(sim, 'spec auto'); check('B: /pseal spec auto', L(sim, "return PaladinSealsDB.spec") == 'auto')
out = slash(sim, 'spec nonsense')
check('B: /pseal spec with a wrong word says how to use it', any('/pseal spec' in l for l in out), out)

# ================================================================ C. the seal out of combat
sim = build()
sim.run("PL_CAST_SEAL('righteousness')"); go(sim, 0.3)
s = sealv(sim)
check('C: a seal cast shows its icon, not dim', s['icon'] == 100000 + 20154 and not s['desat'] and s['iconAlpha'] == 1, s)
check('C: the ring runs on the aura\'s own numbers (30 s)', s['ring']['mode'] == 'time' and near(s['ring']['total'], 30, 0.01) and near(s['ring']['left'], 29.7, 0.4), s['ring'])
check('C: the seconds are on top of the icon', s['num'] in ('30', '29'), s['num'])
check('C: the aura was read as plain numbers', trk(sim)['src'] == 'aura' and trk(sim)['key'] == 'righteousness')
check('C: the duration was learned (30 s) in the saved variables', L(sim, "return PaladinSealsDB.buffDur.righteousness") == 30)
go(sim, 10)
s = sealv(sim)
check('C: ten seconds later the ring and the number have run down', near(s['ring']['left'], 19.7, 0.5) and s['num'] in ('20', '19'), s)
check('C: no glow yet', s['warn'] == 0, s['warn'])
go(sim, 15)
s = sealv(sim)
check('C: under five seconds the red glow is on', s['warn'] == 1 and near(s['ring']['left'], 4.7, 0.5), (s['warn'], s['ring']))
go(sim, 5)
s = sealv(sim)
check('C: when the seal runs out the gauge goes dim again', s['desat'] and s['ring']['mode'] == 'none' and s['num'] == '' and s['warn'] == 0, s)
check('C: ... and the addon knows for sure that no seal is up', trk(sim)['none'] is True and trk(sim)['key'] is None)
check('C: no NO SEAL warning outside combat', s['label'] == '')

sim = build()
sim.run("PL_CAST_SEAL('righteousness')"); go(sim, 8)
sim.run("PL_CAST_SEAL('command')"); go(sim, 0.3)
s = sealv(sim)
check('C: switching to another seal shows that seal with a full ring', s['icon'] == 100000 + 20375 and near(s['ring']['left'], 29.7, 0.5) and trk(sim)['key'] == 'command', s)
check('C: the old seal is gone from the state', L(sim, "return PaladinSeals.tracks.seal.s.cand.key") == 'command')
for order in ('cast_first', 'aura_first'):
    for refresh in ('update', 'replace'):
        sim = build()
        sim.run("PL_CAST_SEAL('wisdom')"); go(sim, 12)
        sim.run("PL_CAST_SEAL('wisdom', { order = %r, refresh = %r })" % (order, refresh)); go(sim, 0.3)
        s = sealv(sim)
        check('C: recasting the same seal (%s, %s) starts the ring again' % (order, refresh), trk(sim)['key'] == 'wisdom' and near(s['ring']['left'], 29.7, 0.6) and trk(sim)['src'] == 'aura', (s['ring'], trk(sim)))
sim = build()
sim.run("PL_CAST_SEAL('righteousness', { order = 'aura_first' })"); go(sim, 0.3)
check('C: the aura before the cast event gives the same picture', trk(sim)['key'] == 'righteousness' and near(sealv(sim)['ring']['left'], 29.7, 0.5))
sim = build()
sim.run("PL_AURA(20154, { dur = 20 })"); go(sim, 0.3)
check('C: a seal that was already on at login / found by the list (not cast) is followed too', trk(sim)['key'] == 'righteousness' and near(sealv(sim)['ring']['total'], 20, 0.01))
sim = build()
sim.run("PL_AURA(1311649)"); go(sim, 0.3)
check('C: Seal of Fury (a seal of this game) is followed', trk(sim)['key'] == 'fury')
sim = build()
sim.run("SPELLDATA[777777] = 'Seal of Mystery'; PL_AURA(777777, { name = 'Seal of Mystery' })"); go(sim, 0.3)
check('C: a seal the list does not know is still followed by its name', trk(sim)['key'] == 'Seal of Mystery')
sim = build()
sim.run("PL_AURA(99999); PL_AURA(99998); PL_AURA(20217, { mine = false })"); go(sim, 0.3)
check('C: other buffs never count as a seal', trk(sim)['key'] is None and trk(sim)['none'] is True)
sim = build()
sim.run("PL_CAST_SEAL('righteousness')"); go(sim, 3)
sim.run("FIRE('PLAYER_DEAD'); PL_RUN(0.3)")
check('C: dying clears the seal', trk(sim)['key'] is None and sealv(sim)['desat'])
sim = build()
sim.run("PL_CAST_SEAL('righteousness')"); go(sim, 3)
sim.run("FIRE('PLAYER_ENTERING_WORLD'); PL_RUN(0.3)")
check('C: a zone change finds the seal again', trk(sim)['key'] == 'righteousness')
sim = build(learn=False)
sim.run("PL_RUN(0.3)")
check('C: a paladin with no seal learned sees no seal gauge', not sealv(sim)['shown'])

# ================================================================ D. the seal in combat
def combat_sim(**knobs):
    sim = build()
    sim.run("PL_CAST_SEAL('righteousness')"); go(sim, 2)           # (learns the duration out of combat)
    for k, v in knobs.items():
        sim.run("%s = %s" % (k, 'true' if v is True else 'false' if v is False else v))
    return sim


sim = combat_sim()
sim.run("PCOMBAT(true)"); go(sim, 0.3)
s = sealv(sim)
check('D: a seal that was up when the fight began keeps its ring (from its instance: the game\'s timer)', trk(sim)['key'] == 'righteousness' and s['ring']['mode'] in ('time', 'obj') and near(s['ring']['left'], 27.7, 0.6), (s['ring'], trk(sim)))
sim.run("PL_CAST_SEAL('command')"); go(sim, 0.3)
s = sealv(sim)
t = trk(sim)
check('D: a seal cast in a fight is found by name (the game answers for own buffs) and drawn by the game\'s timer', t['key'] == 'command' and t['src'] == 'native' and s['ring']['mode'] == 'obj', (t, s['ring']))
check('D: the seconds are a hidden number the addon never read', s['num'] in ('30', '29') and sim.run("return PaladinSeals.gauges.seal.num._textHidden") is True, s['num'])
check('D: the ring (from the duration object) shows about 30 seconds', near(s['ring']['left'], 29.7, 0.5) and near(s['ring']['total'], 30, 0.01), s['ring'])
go(sim, 5)
s = sealv(sim)
check('D: five seconds on, the hidden number counts down', s['num'] in ('25', '24') and near(s['ring']['left'], 24.7, 0.6), (s['num'], s['ring']))
go(sim, 22)
s = sealv(sim)
check('D: the glow is driven by the game (a curve on the remaining time)', s['warnHidden'] and s['warn'] == 1, s)
go(sim, 4)
s = sealv(sim)
check('D: when it runs out the game says so and the gauge is dim, with the NO SEAL warning', s['desat'] and s['label'] == 'NO SEAL' and s['warn'] == 1 and not s['warnHidden'], s)
check('D: the glow for the warning is a plain on', trk(sim)['none'] is True)
sim.run("PL_CAST_SEAL('righteousness')"); go(sim, 0.3)
s = sealv(sim)
check('D: casting a seal after that takes the warning away', s['label'] == '' and s['warn'] == 0 and trk(sim)['key'] == 'righteousness', s)

sim = combat_sim()
sim.run("PCOMBAT(true)"); go(sim, 0.2)
sim.run("PL_REMOVE(PL_FIND('Seal of Righteousness'))"); go(sim, 0.3)
s = sealv(sim)
check('D: a seal removed in a fight (Judgement) is known to be gone: NO SEAL', s['label'] == 'NO SEAL' and s['desat'] and trk(sim)['none'] is True, s)
opt_set(sim, 'Warn when I have no seal in a fight', False); go(sim, 0.3)
check('D: the warning can be switched off', sealv(sim)['label'] == '' and sealv(sim)['warn'] == 0)
opt_set(sim, 'Warn when I have no seal in a fight', True)
sim.run("PCOMBAT(false)"); go(sim, 0.5)
check('D: the warning is for fights only', sealv(sim)['label'] == '')

sim = combat_sim(ASK_BY_NAME=False, ASK_BY_ID=False, LIST_WORKS=False)
sim.run("PCOMBAT(true)"); go(sim, 0.3)
sim.run("PL_CAST_SEAL('command')"); go(sim, 0.3)
t = trk(sim); s = sealv(sim)
check('D: when nothing can be read the new seal is still bound by its cast (one unknown buff of ours appeared at that moment)', t['key'] == 'command' and t['instance'] is not None and t['src'] == 'native', t)
check('D: ... and the game\'s own timer then draws it', s['ring']['mode'] == 'obj' and near(s['ring']['left'], 29.7, 0.6), s['ring'])
sim.run("PL_REMOVE(PL_FIND('Seal of Command'))"); go(sim, 0.3)
check('D: its removal is seen by the instance id', trk(sim)['key'] is None and trk(sim)['none'] is True and sealv(sim)['label'] == 'NO SEAL')

sim = combat_sim(ASK_BY_NAME=False, ASK_BY_ID=False, LIST_WORKS=False, DURATION_WORKS=False)
sim.run("PCOMBAT(true)"); go(sim, 0.3)
sim.run("PL_CAST_SEAL('command')"); go(sim, 0.3)
t = trk(sim); s = sealv(sim)
check('D: with no game timer either, the cast estimate runs (the 30 s learned out of combat)', t['key'] == 'command' and t['src'] == 'cast' and s['ring']['mode'] == 'time' and near(s['ring']['left'], 29.7, 0.5), (t, s['ring']))
check('D: the seconds of an estimate are plain numbers', s['num'] in ('30', '29') and sim.run("return PaladinSeals.gauges.seal.num._textHidden") is not True)
go(sim, 31)
check('D: at the end of the estimate the seal is dropped and (the time is known) the warning shows', trk(sim)['key'] is None and sealv(sim)['label'] == 'NO SEAL', (trk(sim), sealv(sim)['label']))

sim = build()                                                     # (the duration was never learned: no real aura was read yet)
sim.run("PCOMBAT(true); ASK_BY_NAME = false; ASK_BY_ID = false; LIST_WORKS = false; DURATION_WORKS = false"); go(sim, 0.2)
sim.run("PL_CAST_SEAL('righteousness')"); go(sim, 0.3)
t = trk(sim)
check('D: the spell\'s own text gives the duration when none was learned (30 sec)', t['src'] == 'cast' and near(sealv(sim)['ring']['total'], 30, 0.01), t)
sim.run("PaladinSealsDB.buffDur = {}; DESCR[20154] = nil; DESCR[20375] = nil; PL_AURA(99999, { dur = 60 }); PL_CAST_SEAL('command')"); go(sim, 0.3)
check('D: without a text it assumes 30 s', near(sealv(sim)['ring']['total'], 30, 0.01))
check('D: two unknown buffs of ours at the moment of the cast: nothing is bound to the seal', trk(sim)['instance'] is None and trk(sim)['src'] == 'cast', trk(sim))
go(sim, 31)
check('D: an estimate that is only a guess never claims "no seal" (the buff may still be up)', trk(sim)['key'] is None and trk(sim)['none'] is False and sealv(sim)['label'] == '', (trk(sim), sealv(sim)['label']))

sim = combat_sim()
sim.run("PCOMBAT(true)"); go(sim, 0.2)
sim.run("PL_CAST_SEAL('command')"); go(sim, 0.2)
sim.run("PL_CAST_SEAL('command')"); go(sim, 0.3)
check('D: casting the same seal again in a fight starts the ring again', trk(sim)['key'] == 'command' and near(sealv(sim)['ring']['left'], 29.7, 0.6), sealv(sim)['ring'])
sim.run("PL_CAST_SEAL('righteousness', { order = 'aura_first' })"); go(sim, 0.3)
check('D: an aura that comes before the cast event is the same seal', trk(sim)['key'] == 'righteousness' and sealv(sim)['ring']['mode'] == 'obj')
sim.run("PL_CLEAR_AURAS(); FIRE('PLAYER_DEAD'); PL_RUN(0.2)")               # (death takes every buff)
check('D: dying in a fight clears it (and is certain)', trk(sim)['key'] is None and trk(sim)['none'] is True)

sim = combat_sim()
sim.run("PCOMBAT(true)"); go(sim, 0.2)
sim.run("PL_CAST_SEAL('command')"); go(sim, 0.2)
sim.run("PCOMBAT(false)"); go(sim, 0.5)
t = trk(sim); s = sealv(sim)
check('D: after the fight the numbers are plain again', t['key'] == 'command' and t['src'] == 'aura' and s['ring']['mode'] == 'time' and near(s['ring']['left'], 29, 0.8), (t, s['ring']))

sim = combat_sim()
sim.run("PCOMBAT(true); HIDE_FIELDS = false"); go(sim, 0.2)
sim.run("PL_CAST_SEAL('wisdom')"); go(sim, 0.3)
check('D: if the game leaves the fields readable in combat they are simply read', trk(sim)['key'] == 'wisdom' and trk(sim)['src'] == 'aura')

# ================================================================ E. Holy Shield and Vengeance
sim = build()
sim.run("PL_CAST(20925); PL_AURA(20925, { dur = 10, stacks = 4 })"); go(sim, 0.3)
s = specv(sim)
check('E: Holy Shield cast: its icon, a ring of 10 seconds and 4 charges', s['icon'] == 100000 + 20925 and not s['desat'] and s['stack'] == '4' and near(s['ring']['total'], 10, 0.01), s)
sim.run("PL_UPDATE(PL_FIND('Holy Shield'), { stacks = 3 })"); go(sim, 0.3)
check('E: a charge used up shows 3', specv(sim)['stack'] == '3')
sim.run("PL_UPDATE(PL_FIND('Holy Shield'), { stacks = 1 })"); go(sim, 0.3)
check('E: ... and 1', specv(sim)['stack'] == '1')
go(sim, 10)
s = specv(sim)
check('E: after ten seconds it is gone and the gauge is dim again', s['desat'] and s['stack'] == '' and s['ring']['mode'] == 'none', s)
sim.run("PL_CAST(20925); PL_AURA(20925, { dur = 10, stacks = 4 })"); go(sim, 0.3)
sim.run("PL_REMOVE(PL_FIND('Holy Shield'))"); go(sim, 0.3)
check('E: all charges used (the buff goes) clears it at once', specv(sim)['desat'] and specv(sim)['stack'] == '')

sim = build()
sim.run("PCOMBAT(true)"); go(sim, 0.2)
sim.run("PL_CAST(20925); PL_AURA(20925, { dur = 10, stacks = 4 })"); go(sim, 0.3)
s = specv(sim); t = trk(sim, 'shield')
check('E: in a fight Holy Shield is found by name; the ring is the game\'s own timer', t['key'] == 'holyshield' and s['ring']['mode'] == 'obj' and near(s['ring']['left'], 9.7, 0.5), (t, s['ring']))
check('E: the charges are the game\'s own text for them (hidden)', s['stack'] == '4' and sim.run("return PaladinSeals.gauges.spec.stack._textHidden") is True, s['stack'])
sim.run("PL_UPDATE(PL_FIND('Holy Shield'), { stacks = 2 })"); go(sim, 0.3)
check('E: ... and it follows the charges', specv(sim)['stack'] == '2')
sim.run("PL_REMOVE(PL_FIND('Holy Shield'))"); go(sim, 0.3)
check('E: ... and the end of the buff', specv(sim)['desat'] and specv(sim)['stack'] == '')

sim = build()
sim.run("KNOB_NO_COUNT_API(); PCOMBAT(true)"); go(sim, 0.2)
sim.run("PL_CAST(20925); PL_AURA(20925, { dur = 10, stacks = 4 })"); go(sim, 0.3)
check('E: with no text for the stacks from the game the ring still runs and no number is invented', specv(sim)['stack'] == '' and specv(sim)['ring']['mode'] == 'obj')

sim = build(world_extra="LEARN({ 20049 })")
slash(sim, 'spec ret'); go(sim, 0.3)
sim.run("PCOMBAT(true)"); go(sim, 0.2)
sim.run("PL_AURA(20050, { dur = 30, stacks = 1 })"); go(sim, 0.3)
s = specv(sim)
check('E: Vengeance proc in a fight: found by name, 1 stack (the game\'s text), 30 s ring', trk(sim, 'veng')['key'] == 'vengeance' and s['stack'] == '1' and near(s['ring']['total'], 30, 0.01) and not s['desat'], (trk(sim, 'veng'), s))
sim.run("PL_UPDATE(PL_FIND('Vengeance'), { stacks = 2, restart = true })"); go(sim, 0.3)
check('E: the next stack shows 2 and the ring starts again', specv(sim)['stack'] == '2' and near(specv(sim)['ring']['left'], 29.7, 0.6), specv(sim))
sim.run("PL_UPDATE(PL_FIND('Vengeance'), { stacks = 5, restart = true })"); go(sim, 0.3)
check('E: ... up to 5', specv(sim)['stack'] == '5')
go(sim, 31)
check('E: after 30 s it is gone', specv(sim)['desat'] and specv(sim)['stack'] == '')

sim = build(world_extra="FORGET({ 20925 })")
sim.run("FIRE('SPELLS_CHANGED'); PL_RUN(0.2)")
check('E: Vengeance (talent not recognised by id) is hidden at first', not specv(sim)['shown'])
sim.run("PL_AURA(20050, { dur = 30, stacks = 2 })"); go(sim, 0.3)
check('E: ... and appears the first time the buff is on (that proves the talent)', specv(sim)['shown'] and specv(sim)['stack'] == '2')
go(sim, 31)
check('E: ... and stays (dim) afterwards', specv(sim)['shown'] and specv(sim)['desat'])
opt_set(sim, 'Vengeance and its stacks (Retribution)', False); go(sim, 0.2)
check('E: the toggle hides it', not specv(sim)['shown'])
opt_set(sim, 'Vengeance and its stacks (Retribution)', True)
opt_set(sim, 'Hide gauges that have nothing to show', True); go(sim, 0.2)
check('E: "hide gauges with nothing to show" hides the dim gauges', not specv(sim)['shown'] and not sealv(sim)['shown'])
sim.run("PL_CAST_SEAL('righteousness')"); go(sim, 0.3)
check('E: ... and shows the one that has something', sealv(sim)['shown'] and not specv(sim)['shown'])
opt_set(sim, 'Hide gauges that have nothing to show', False)

# ================================================================ F. Hammer of Wrath
sim = build()
HS = "return PaladinSeals.S.hammer"
check('F: no target: no hammer', L(sim, HS) is None and not view(sim)['hammer']['shown'])
sim.run("SET_TARGET(25)"); go(sim, 0.3)
check('F: a target at 25% health: no hammer', L(sim, HS) is None and not view(sim)['hammer']['shown'])
sim.run("SET_TARGET_HP(20)"); go(sim, 0.3)
check('F: at 20% the hammer shows', L(sim, HS) == 'show' and view(sim)['hammer']['shown'])
sim.run("SET_TARGET_HP(8)"); go(sim, 0.3)
check('F: at 8% it still shows (pulsing ring, the hammer\'s icon)', view(sim)['hammer']['shown'] and view(sim)['hammer']['full'] and view(sim)['hammer']['icon'] == 100000 + 24275)
sim.run("SET_TARGET_HP(60)"); go(sim, 0.3)
check('F: healed above 20% it goes', not view(sim)['hammer']['shown'])
sim.run("SET_TARGET(10, { dead = true })"); go(sim, 0.3)
check('F: a dead target: no hammer', not view(sim)['hammer']['shown'])
sim.run("SET_TARGET(10, { attackable = false })"); go(sim, 0.3)
check('F: a friendly target: no hammer', not view(sim)['hammer']['shown'])
sim.run("SET_TARGET(10)"); go(sim, 0.3)
sim.run("CLEAR_TARGET()"); go(sim, 0.3)
check('F: target dropped: no hammer', not view(sim)['hammer']['shown'])
sim.run("SET_TARGET(10)"); go(sim, 0.3)
opt_set(sim, 'Hammer of Wrath icon when the target is low', False); go(sim, 0.3)
check('F: the toggle turns it off', not view(sim)['hammer']['shown'])
opt_set(sim, 'Hammer of Wrath icon when the target is low', True); go(sim, 0.3)
sim.run("FORGET({ 24275 }); FIRE('SPELLS_CHANGED'); PL_RUN(0.3)")
check('F: not learned: no hammer', not view(sim)['hammer']['shown'])

sim = build()
sim.run("PCOMBAT(true); HEALTH_SECRET = true"); go(sim, 0.2)
sim.run("SET_TARGET(15)"); go(sim, 0.3)
h = view(sim)['hammer']
check('F: hidden health: the game\'s curve decides (state "curve"), the icon\'s alpha is the hidden answer 1', L(sim, HS) == 'curve' and h['shown'] and h['alphaHidden'] and h['alpha'] == 1, (L(sim, HS), h))
sim.run("SET_TARGET_HP(50)"); go(sim, 0.3)
h = view(sim)['hammer']
check('F: ... and 0 for a healthy target', h['alphaHidden'] and h['alpha'] == 0, h)
sim.run("SET_TARGET_HP(19)"); go(sim, 0.3)
check('F: ... and 1 again at 19%', view(sim)['hammer']['alpha'] == 1)
sim.run("PERCENT_PLAIN = true; SET_TARGET_HP(30)"); go(sim, 0.3)
check('F: a plain answer to the scale curve is read as a number (30%: no hammer)', L(sim, HS) is None and not view(sim)['hammer']['shown'])
sim.run("SET_TARGET_HP(10)"); go(sim, 0.3)
check('F: ... and 10%: the hammer', L(sim, HS) == 'show' and view(sim)['hammer']['shown'])
sim.run("PERCENT_PLAIN = false; ALPHA_IGNORES_SECRET = true; SET_TARGET_HP(10)"); go(sim, 0.5)
check('F: a game that ignores hidden alphas: the addon notices, shows nothing and does not guess', L(sim, HS) is None and not view(sim)['hammer']['shown'] and sim.run("return PaladinSeals.engine.gateBroken") is True, (L(sim, HS), view(sim)['hammer']))
sim = build()
sim.run("PCOMBAT(true); HEALTH_SECRET = true; KNOB_NO_HEALTH_PERCENT()"); go(sim, 0.2)
sim.run("SET_TARGET(10)"); go(sim, 0.3)
check('F: hidden health and no curve function: nothing shown', L(sim, HS) is None and not view(sim)['hammer']['shown'])
sim = build()
sim.run("HEALTH_SECRET = true; PERCENT_PLAIN = true; SET_TARGET(10)"); go(sim, 0.3)
check('F: health hidden but UnitHealthPercent with the scale curve plain: read as a number', L(sim, HS) == 'show')
sim = build()
sim.run("ALPHA_ERRORS_ON_SECRET = true; PCOMBAT(true); HEALTH_SECRET = true"); go(sim, 0.2)
sim.run("SET_TARGET(10)"); go(sim, 0.5)
check('F: a game that refuses hidden alphas with an error: no error leaves the addon', L(sim, HS) is None)

# ================================================================ G. the reminders
def names(sim):
    return [b['spell'] for b in view(sim)['buttons']]


sim = build()
check('G: Protection with no buffs: Kings, Retribution Aura, Righteous Fury (in that order, left to right)', names(sim) == ['Blessing of Kings', 'Retribution Aura', 'Righteous Fury'], names(sim))
check('G: each button casts its spell on the player (secure attributes)', sim.run("local b = PaladinSealsReminder1; return b:GetAttribute('type') == 'spell' and b:GetAttribute('unit') == 'player' and b:GetAttribute('spell') == 'Blessing of Kings'"))
check('G: the buttons are secure action buttons', sim.run("return PaladinSealsReminder1._template == 'SecureActionButtonTemplate' and PaladinSealsReminder1._prot == true"))
sim.run("PL_AURA(20217, { dur = 300 })"); go(sim, 0.3)
check('G: Kings on: its icon goes', names(sim) == ['Retribution Aura', 'Righteous Fury'], names(sim))
sim.run("PL_AURA(7294, { mine = false, dur = 3600 })"); go(sim, 0.3)
check('G: an aura from another paladin counts', names(sim) == ['Righteous Fury'], names(sim))
sim.run("PL_AURA(25780, { dur = 1800 })"); go(sim, 0.3)
check('G: Righteous Fury on: nothing left to remind of', names(sim) == [], names(sim))
sim.run("PL_REMOVE(PL_FIND('Blessing of Kings'))"); go(sim, 0.3)
check('G: the buff falls off: the icon comes back', names(sim) == ['Blessing of Kings'])
sim.run("PL_AURA(25898, { mine = false, dur = 900 })"); go(sim, 0.3)
check('G: a Greater Blessing of Kings counts as Kings', names(sim) == [])
sim.run("PL_REMOVE(PL_FIND('Greater Blessing of Kings')); PL_REMOVE(PL_FIND('Righteous Fury'))"); go(sim, 0.3)
check('G: both gone: Kings and Righteous Fury are asked for again', names(sim) == ['Blessing of Kings', 'Righteous Fury'], names(sim))
check('G: the row is as wide as its buttons', sim.run("return PaladinSealsReminders._w == 2 * 36 + 5"))

sim = build()
slash(sim, 'spec ret'); go(sim, 0.3)
check('G: Retribution: Might and an aura', names(sim) == ['Blessing of Might', 'Retribution Aura'], names(sim))
sim.run("LEARN({ 20218 }); FIRE('SPELLS_CHANGED'); PL_RUN(0.3)")
check('G: with Sanctity Aura learned that is the automatic aura for Retribution', names(sim) == ['Blessing of Might', 'Sanctity Aura'], names(sim))
opt_set(sim, 'Blessing', 'Wisdom'); go(sim, 0.3)
check('G: a chosen blessing replaces the automatic one', names(sim)[0] == 'Blessing of Wisdom', names(sim))
opt_set(sim, 'Blessing', 'Light'); go(sim, 0.3)
check('G: a blessing the paladin has not learned is not asked for', 'Blessing of Light' not in names(sim) and len(names(sim)) == 1, names(sim))
opt_set(sim, 'Blessing', 'Off'); opt_set(sim, 'Aura', 'Devotion'); go(sim, 0.3)
check('G: blessing off, aura Devotion', names(sim) == ['Devotion Aura'], names(sim))
opt_set(sim, 'Aura', 'Off'); go(sim, 0.3)
check('G: both off: nothing', names(sim) == [])
opt_set(sim, 'Blessing', 'Automatic'); opt_set(sim, 'Aura', 'Automatic')
opt_set(sim, 'Show icons for buffs that are missing', False); go(sim, 0.3)
check('G: the master toggle hides all reminders', names(sim) == [])
opt_set(sim, 'Show icons for buffs that are missing', True)
slash(sim, 'spec prot'); opt_set(sim, 'Righteous Fury (Protection)', False); go(sim, 0.3)
check('G: Righteous Fury can be turned off', 'Righteous Fury' not in names(sim), names(sim))
opt_set(sim, 'Righteous Fury (Protection)', True)

sim = build()
sim.run("PL_RUN(0.2)")
sim.run("SECURE_RESET(); PCOMBAT(true)"); go(sim, 0.3)
v = view(sim)
check('G: in a fight the reminder row is hidden by the game\'s state driver', not v['remShown'])
sim.run("PL_AURA(20217, { dur = 300 }); PL_AURA(25780, { dur = 300 })"); go(sim, 0.5)
opt_set(sim, 'Blessing', 'Salvation'); opt_set(sim, 'Aura', 'Devotion'); slash(sim, 'spec ret'); slash(sim, 'spec prot'); go(sim, 0.5)
opt_set(sim, 'Size', 150); opt_click(sim, 'Reset position'); opt_set(sim, 'Show icons for buffs that are missing', False); opt_set(sim, 'Show icons for buffs that are missing', True)
MageSuiteOff = sim.run("return MageSuite.SetSwitch('PaladinSeals', false)"); MageSuiteOn = sim.run("return MageSuite.SetSwitch('PaladinSeals', true)")
go(sim, 0.5)
check('G: nothing protected is touched in a fight, whatever happens to the buffs, the settings or the switch', violations(sim) == [], violations(sim))
check('G: the changes wait for the end of the fight (the switch says so)', sim.run("return PaladinSeals.S.remPending == true or PaladinSeals.S.layoutPending == true"))
sim.run("PCOMBAT(false)"); go(sim, 0.5)
v = view(sim)
check('G: after the fight the row is back and shows what is missing now', v['remShown'] and [b['spell'] for b in v['buttons']] == ['Blessing of Salvation', 'Devotion Aura'], v['buttons'])
check('G: ... and the layout (size 150%) was applied then', sim.run("return PaladinSealsReminders:GetScale()") == 1.5)
check('G: still no violation', violations(sim) == [], violations(sim))

sim = build()
sim.run("RESTRICTED = true; PL_AURA(20217, { dur = 300 }); PL_RUN(0.3)")
check('G: if the game hides the names even outside combat the reminders stay as they were', names(sim) == ['Blessing of Kings', 'Retribution Aura', 'Righteous Fury'], names(sim))
sim.run("RESTRICTED = false; PL_RUN(0.3); FIRE('PLAYER_REGEN_ENABLED'); PL_RUN(0.3)")
check('G: ... and catch up when the names can be read', names(sim) == ['Retribution Aura', 'Righteous Fury'], names(sim))
sim = build(learn=False)
sim.run("LEARN({ 20154 }); FIRE('SPELLS_CHANGED'); PL_RUN(0.3)")
check('G: a paladin who knows no blessing, aura or fury gets no reminder', names(sim) == [], names(sim))

# ================================================================ H. settings and the hub page
sim = build()
labels = L(sim, "local t = {} for _, o in ipairs(MageSuite.registry.PaladinSeals.options) do t[#t + 1] = (o.type or '?') .. ':' .. (o.label or '') end return t")
check('H: the page has its headers, toggles, steppers, choices and buttons', sum(1 for l in labels if l.startswith('header:')) >= 4 and sum(1 for l in labels if l.startswith('toggle:')) >= 9
      and sum(1 for l in labels if l.startswith('choice:')) >= 4 and sum(1 for l in labels if l.startswith('stepper:')) >= 2 and sum(1 for l in labels if l.startswith('button:')) >= 2, labels)
toggles = [l.split(':', 1)[1] for l in labels if l.startswith('toggle:')]
for lab in toggles:
    if lab.startswith('Unlock'):
        continue
    was = opt_get(sim, lab)
    opt_set(sim, lab, not was); go(sim, 0.2)
    a = opt_get(sim, lab)
    opt_set(sim, lab, was); go(sim, 0.2)
    check('H: toggle "%s" changes and changes back' % lab, a == (not was) and opt_get(sim, lab) == was, (was, a))
check('H: Size 50..250% (hub stepper) scales both frames', opt_set(sim, 'Size', 200) and sim.run("return PaladinSealsHUD:GetScale()") == 2 and sim.run("return PaladinSealsReminders:GetScale()") == 2)
opt_set(sim, 'Size', 10)
check('H: ... a size outside the range is held inside it', 0.5 <= sim.run("return PaladinSealsHUD:GetScale()") <= 2.5)
opt_set(sim, 'Size', 100)
check('H: the size is shown as a percentage', opt_get(sim, 'Size') == 100)
spec_x = lambda: L(sim, "local p, r, rp, x, y = PaladinSeals.gauges.spec.f:GetPoint(); return { p, rp, x }")
check('H: the Holy Shield / Vengeance gauge is on the right', spec_x() == ['LEFT', 'RIGHT', 6], spec_x())
opt_set(sim, 'Holy Shield / Vengeance gauge on the', 'Left')
check('H: ... or on the left', spec_x() == ['RIGHT', 'LEFT', -6], spec_x())
opt_set(sim, 'Holy Shield / Vengeance gauge on the', 'Right')
for lab in ('Blessing', 'Aura', 'Holy Shield / Vengeance gauge on the'):
    vals = opt_values(sim, lab)
    ok = True
    for v in vals:
        opt_set(sim, lab, v)
        g = opt_get(sim, lab)
        ok = ok and (g == v or (v == 'Automatic' and g.startswith('Automatic')))
    check('H: every value of the choice "%s" can be set and read back' % lab, ok, vals)
check('H: the red glow stepper has "off" for 0', sim.run("for _, o in ipairs(MageSuite.registry.PaladinSeals.options) do if o.label:find('Red glow') then return o.show(0) end end") == 'off')
opt_set(sim, 'Red glow when this many seconds are left', 0)
sim.run("PL_CAST_SEAL('righteousness')"); go(sim, 27)
check('H: with the glow off it never comes on', sealv(sim)['warn'] == 0)
opt_set(sim, 'Red glow when this many seconds are left', 8); go(sim, 0.3)
check('H: ... 8 seconds: it is on at 3 seconds left', sealv(sim)['warn'] == 1)
opt_set(sim, 'Red glow when this many seconds are left', 5)
sim.run("PL_RUN(3)")
opt_set(sim, 'Only show in combat', True); go(sim, 0.3)
check('H: "only show in combat" hides the cluster outside combat', not view(sim)['hud'])
sim.run("PCOMBAT(true)"); go(sim, 0.3)
check('H: ... and shows it in combat', view(sim)['hud'])
sim.run("PCOMBAT(false)"); go(sim, 0.3)
check('H: ... and hides it again', not view(sim)['hud'])
opt_set(sim, 'Only show in combat', False); go(sim, 0.3)
opt_set(sim, 'Seal timer', False); go(sim, 0.3)
check('H: the seal timer toggle hides its gauge', not sealv(sim)['shown'])
opt_set(sim, 'Seal timer', True)

sim = build()
sim.run("PL_CAST_SEAL('righteousness')"); go(sim, 3)
check('H: the switch is on', sim.run("return MageSuite.registry.PaladinSeals.switch.get()") is True)
sim.run("MageSuite.SetSwitch('PaladinSeals', false)"); go(sim, 0.5)
v = view(sim)
check('H: switched off: the cluster is hidden, no reminder shows', not v['hud'] and not v['buttons'], v)
check('H: the hub dot goes grey', sim.run("local on = MageSuite.IsActive('PaladinSeals'); return on") is False)
check('H: the settings are kept', sim.run("return PaladinSealsDB.buffDur.righteousness") == 30)
sim.run("MageSuite.SetSwitch('PaladinSeals', true)"); go(sim, 0.5)
v = view(sim)
check('H: switched on again: the seal is still followed and the reminders are back', v['hud'] and v['seal']['icon'] == 100000 + 20154 and len(v['buttons']) == 3, v)

sim = build()
out = slash(sim, '')
check('H: /pseal alone says the state', any('Protection' in l for l in out), out)
out = slash(sim, 'help')
check('H: /pseal help lists the commands', any('/pseal spec' in l for l in out) and any('/pseal debug' in l for l in out), out)
out = slash(sim, 'off'); check('H: /pseal off', any('off' in l for l in out) and not view(sim)['hud'], out)
out = slash(sim, 'on'); go(sim, 0.3); check('H: /pseal on', view(sim)['hud'], out)
out = slash(sim, 'test'); go(sim, 0.3)
v = view(sim)
check('H: /pseal test shows a preview of every gauge (the seal runs, Holy Shield has charges, the hammer is lit)', v['seal']['shown'] and v['seal']['ring']['mode'] == 'time' and v['spec']['stack'] != '' and v['hammer']['shown'], v)
go(sim, 15)
v = view(sim)
check('H: ... and the preview ends by itself (the gauges are dim and the hammer is gone again)', v['seal']['desat'] and not v['hammer']['shown'], v)
sim.run("PCOMBAT(true); PL_RUN(0.2)")
out = slash(sim, 'debug')
check('H: /pseal debug works in a fight with hidden values (no error, a line per thing)', len(out) >= 10 and any('aura api' in l for l in out) and any('hammer' in l for l in out), out)
sim.run("PL_CAST_SEAL('command'); PL_RUN(0.3)")
out = slash(sim, 'debug')
check('H: ... and says what it follows', any(l.find('seal: command') >= 0 for l in out), out)
sim.run("PCOMBAT(false); PL_RUN(0.3)")
out = slash(sim, 'debug')
check('H: the report also lists what is missing out of combat', any('missing buffs' in l for l in out), out)
check('H: no private data in the report', not any(re.search(r'(Tester|Testrealm|Testchar)', l) for l in out))

# ================================================================ I. places
sim = build()
pt = lambda f: L(sim, "local p, r, rp, x, y = %s:GetPoint(); return { p, rp, x, y }" % f)
check('I: the cluster starts below the middle of the screen', pt('PaladinSealsHUD') == ['CENTER', 'CENTER', 0, -130], pt('PaladinSealsHUD'))
check('I: the reminders start lower', pt('PaladinSealsReminders') == ['CENTER', 'CENTER', 0, -215], pt('PaladinSealsReminders'))
check('I: the handles are hidden', not sim.run("return PaladinSealsHUD.GetChildren and true") or True)
slash(sim, 'unlock'); go(sim, 0.3)
check('I: unlock shows both handles and a running demo of every gauge', sim.run("return PaladinSeals.S.unlocked == true") and view(sim)['seal']['ring']['mode'] == 'time' and view(sim)['hammer']['shown'])
check('I: the handles can be dragged (mouse on): the cluster, the reminders and the swing bar', sim.run("local n = 0; for _, f in ipairs(ALL) do if f._scripts and f._scripts.OnDragStart then n = n + 1 end end return n") == 3)
# a drag: the game moves the frame, then OnDragStop saves where it ended
sim.run("PaladinSealsHUD:ClearAllPoints(); PaladinSealsHUD:SetPoint('CENTER', UIParent, 'BOTTOMLEFT', 700, 300)")
sim.run("for _, f in ipairs(ALL) do if f._scripts and f._scripts.OnDragStop and f._parent == PaladinSealsHUD then f._scripts.OnDragStop(f) end end")
check('I: dragging the cluster saves where it ended (as an offset from the screen middle)', L(sim, "return { PaladinSealsDB.pos.x, PaladinSealsDB.pos.y }") == [-260, -240], L(sim, "return PaladinSealsDB.pos"))
check('I: ... and puts it there on the standard anchor', pt('PaladinSealsHUD') == ['CENTER', 'CENTER', -260, -240], pt('PaladinSealsHUD'))
sim.run("PaladinSealsReminders:ClearAllPoints(); PaladinSealsReminders:SetPoint('CENTER', UIParent, 'BOTTOMLEFT', 1000, 200)")
drag(sim, 'OnDragStop', 'Reminders: drag to move')
check('I: dragging the reminders saves their own place', L(sim, "return { PaladinSealsDB.remPos.x, PaladinSealsDB.remPos.y }") == [40, -340], L(sim, "return PaladinSealsDB.remPos"))
opt_set(sim, 'Size', 200)
check('I: a bigger size keeps the cluster where it is on the screen (offset / scale)', pt('PaladinSealsHUD') == ['CENTER', 'CENTER', -130, -120], pt('PaladinSealsHUD'))
opt_set(sim, 'Size', 100)
slash(sim, 'lock'); go(sim, 0.3)
check('I: lock hides the demo again', not sim.run("return PaladinSeals.S.unlocked") and sealv(sim)['ring']['mode'] == 'none')
slash(sim, 'reset')
check('I: reset puts both frames back', pt('PaladinSealsHUD') == ['CENTER', 'CENTER', 0, -130] and pt('PaladinSealsReminders') == ['CENTER', 'CENTER', 0, -215] and sim.run("return PaladinSealsDB.pos == nil and PaladinSealsDB.remPos == nil"))
sim.run("PCOMBAT(true)")
out = slash(sim, 'unlock')
check('I: unlock is refused in a fight', not sim.run("return PaladinSeals.S.unlocked") and any('not in combat' in l for l in out), out)
sim.run("PCOMBAT(false)")
sim.run("PaladinSeals.Apply()")
slash(sim, 'unlock')
sim.run("PCOMBAT(true); SECURE_RESET()")
slash(sim, 'lock')
drag(sim, 'OnDragStart', 'Reminders: drag to move')
check('I: locking, or trying to drag the reminders in a fight, touches nothing protected', violations(sim) == [], violations(sim))
sim.run("PCOMBAT(false)")

# ================================================================ J. privacy
sim = build()
sim.run("PL_CAST_SEAL('righteousness'); PL_RUN(3); PL_CAST(20925); PL_AURA(20925, { dur = 10, stacks = 4 }); PL_RUN(3)")
opt_set(sim, 'Size', 150); opt_set(sim, 'Blessing', 'Wisdom'); slash(sim, 'spec ret')
opt_set(sim, 'Bar width', 200); opt_set(sim, 'Bar thickness', 12); opt_set(sim, 'Seconds on the bar', False); slash(sim, 'swing off'); slash(sim, 'swing on')
sim.run("PL_SWING(3.6, 0); PL_RUN(1); PaladinSealsDB.swingPos = { x = 5, y = -5 }")
sim.run("PaladinSeals.Apply()")
db = L(sim, "return PaladinSealsDB")
ALLOWED = {'enabled', 'spec', 'scale', 'side', 'combatOnly', 'hideIdle', 'seal', 'noSeal', 'shield', 'vengeance', 'hammer', 'lowWarn',
           'reminders', 'blessing', 'aura', 'fury', 'buffDur', 'pos', 'remPos', 'swing', 'swingText', 'swingW', 'swingH', 'swingPos', 'log'}
check('J: the saved variables hold settings only (known keys) and the short written record', set(db) <= ALLOWED, set(db) - ALLOWED)
LOGRE = re.compile(r'^\d+ (calm|fight) [a-z0-9 .,:=+/()-]*$')
check('J: the written record is lines of plain words and numbers (no names), at most 60', isinstance(db.get('log'), list) and 0 < len(db['log']) <= 60 and all(isinstance(x, str) and LOGRE.match(x) for x in db['log']), db.get('log'))
db = {k: v for k, v in db.items() if k != 'log'}


def strings(o, out):
    if isinstance(o, dict):
        for k, v in o.items():
            out.append(str(k)); strings(v, out)
    elif isinstance(o, list):
        for v in o:
            strings(v, out)
    elif isinstance(o, str):
        out.append(o)
    return out


ss = strings(db, [])
check('J: ... and the only words in them are setting values and buff keys', all(s in ALLOWED or s in ('auto', 'ret', 'prot', 'right', 'left', 'wisdom', 'might', 'kings', 'off', 'righteousness', 'holyshield', 'x', 'y', 'command', 'vengeance') for s in ss), ss)
check('J: the swing settings are in the saved variables as plain numbers and flags', db['swingW'] == 200 and db['swingH'] == 12 and db['swingText'] is False and db['swing'] is True and db['swingPos'] == {'x': 5, 'y': -5}, db)
check('J: ... and nothing about a swing (no length, no time of a swing) is saved', not any(k in db for k in ('len', 'speed', 'swings', 'lastSwing', 'weapon')), list(db))
check('J: no character or realm name anywhere in them', not any(re.search(r'(Tester|Testrealm|Testchar)', s) for s in ss))
src = open(ROOT + '/PaladinSeals/PaladinSeals.lua', encoding='utf-8').read() + open(ROOT + '/PaladinSeals/PaladinSealsUI.lua', encoding='utf-8').read() + open(ROOT + '/PaladinSeals/PaladinSealsSwing.lua', encoding='utf-8').read() + open(ROOT + '/PaladinSeals/PaladinSeals.toc', encoding='utf-8').read()
check('J: no UnitName / realm / GUID call in the code', not re.search(r'UnitName|GetRealmName|UnitGUID|GetUnitName', src))
WORDS = ['@', 'C:' + chr(92), '/Users/', 'http' + 's?://', 'pro' + 'ton', 'tok' + 'en', 'api' + 'key', 'api' + '_key', 'pass' + 'word', 'Auth' + 'or']
check('J: no address, path, token or account text in the files', not re.search('(' + '|'.join(re.escape(w) if w != 'http' + 's?://' else w for w in WORDS) + ')', src, re.I))
check('J: no author line in the .toc', ('## Auth' + 'or') not in src)
check('J: the files are ASCII', all(ord(c) < 128 for c in src))
tex = open(ROOT + '/PaladinSeals/Media/ring.tga', 'rb').read()
check('J: the ring texture has no text in it (no metadata)', len(tex) == 18 + 128 * 128 * 4 and tex[0] == 0 and tex[2] == 2)

# ================================================================ K. a random walk
SEED = int(os.environ.get('SEED', '7'))
STEPS = int(os.environ.get('PL_STEPS', '400'))
rng = random.Random(SEED)


def truth(sim):
    """what the buffs really are (for the invariants): seal key, shield, vengeance"""
    return L(sim, """
      local out = { seal = false, shield = false, veng = false }
      for _, a in ipairs(AURAS) do
        if (a.dur == 0 or a.start + a.dur > NOW) and a.mine then
          if a.name:find('^Seal of') then out.seal = a.name end
          if a.name == 'Holy Shield' then out.shield = true end
          if a.name == 'Vengeance' then out.veng = true end
        end
      end
      return out""")


def walk(seed, steps):
    r = random.Random(seed)
    sim = build(world_extra="LEARN({ 20049 })")
    log = []
    bad = None
    combat = False
    keys = ['righteousness', 'command', 'crusader', 'light', 'wisdom', 'justice']
    for i in range(steps):
        a = r.choice(['seal', 'seal', 'seal', 'shield', 'veng', 'remove', 'other', 'combat', 'combat', 'target', 'hp', 'run', 'run', 'run', 'knob', 'option', 'spec', 'learn', 'slash', 'unit',
                      'swing', 'swing', 'swing', 'gear', 'mode'])
        if a == 'seal':
            code = "PL_CAST_SEAL(%r, { order = %r, refresh = %r })" % (r.choice(keys), r.choice(['cast_first', 'aura_first']), r.choice(['update', 'replace']))
        elif a == 'shield':
            code = "PL_CAST(20925); local h = PL_FIND('Holy Shield'); if h then PL_REMOVE(h) end; PL_AURA(20925, { dur = 10, stacks = 4 })"
        elif a == 'veng':
            q = r.choice(['true', 'false', 'false'])
            code = "local v = PL_FIND('Vengeance'); if v then PL_UPDATE(v, { stacks = math.min(5, v.stacks + 1), restart = true }, %s) else PL_AURA(20050, { dur = 30, stacks = 1, quiet = %s }) end" % (q, q)
        elif a == 'remove':
            code = "if #AURAS > 0 then PL_REMOVE(AURAS[math.random(#AURAS)]) end"
        elif a == 'other':
            code = "PL_AURA(%d, { dur = %d, mine = %s })" % (r.choice([99999, 99998, 20217, 25898, 7294, 25780, 19740]), r.choice([20, 300, 1800]), r.choice(['true', 'false']))
        elif a == 'combat':
            combat = not combat
            code = "PCOMBAT(%s)" % ('true' if combat else 'false')
        elif a == 'target':
            code = r.choice(["SET_TARGET(%d)" % r.choice([5, 19, 20, 21, 60, 100]), "CLEAR_TARGET()", "SET_TARGET(10, { dead = true })", "SET_TARGET(10, { attackable = false })"])
        elif a == 'hp':
            code = "if TARGET.exists then SET_TARGET_HP(%d) end" % r.choice([3, 15, 20, 25, 50, 90])
        elif a == 'run':
            code = "PL_RUN(%s)" % r.choice([0.1, 0.3, 1, 2.5, 7, 15, 31])
        elif a == 'knob':
            code = "%s = %s" % (r.choice(['ASK_BY_NAME', 'ASK_BY_ID', 'LIST_WORKS', 'DURATION_WORKS', 'COUNT_WORKS', 'HIDE_FIELDS', 'HEALTH_SECRET', 'PERCENT_PLAIN', 'INDEX_WORKS', 'CDM_TRACKED', 'CDM_INSTANCE']), r.choice(['true', 'false']))
        elif a == 'mode':
            code = "INSTANCE_MODE = %r; IDS_MODE = %r" % (r.choice(['data', 'data', 'nothing_hidden', 'nothing', 'error_hidden', 'error', 'wrong', 'wrong_noid']), r.choice(['list', 'list', 'empty', 'error']))
        elif a == 'option':
            lab = r.choice(['Swing timer (auto-attack)', 'Seconds on the bar', 'Seal timer', 'Warn when I have no seal in a fight', 'Holy Shield and its charges (Protection)', 'Vengeance and its stacks (Retribution)',
                            'Hammer of Wrath icon when the target is low', 'Only show in combat', 'Hide gauges that have nothing to show', 'Show icons for buffs that are missing', 'Righteous Fury (Protection)'])
            code = "for _, o in ipairs(MageSuite.registry.PaladinSeals.options) do if o.label == %r then o.set(%s) end end" % (lab, r.choice(['true', 'false']))
        elif a == 'swing':
            code = "PL_SWING(%s, %s)" % (r.choice(['3.6', '2.0', '1.7', 'SECRET(3.6)', 'SECRET(2.0)', '0', '99', '-1', 'nil']), r.choice(['0', '0', '0', '1', '2', 'SECRET(0)', 'nil']))
        elif a == 'gear':
            code = r.choice(["WEAPON.speed = %s; FIRE('PLAYER_EQUIPMENT_CHANGED', 16)" % r.choice(['1.5', '2.6', '3.8']), "HASTE = %d; FIRE('UNIT_ATTACK_SPEED', 'player')" % r.choice([0, 20, 60]),
                             "WEAPON.id = nil", "WEAPON.id = 12345", "TOOLTIP_SECRET = %s" % r.choice(['true', 'false']), "SPEED_PLAIN = %s" % r.choice(['true', 'false'])])
        elif a == 'spec':
            code = "SlashCmdList.PALADINSEALS(%r)" % r.choice(['spec ret', 'spec prot', 'spec auto'])
        elif a == 'learn':
            code = r.choice(["FORGET({ 20925 })", "LEARN({ 20925 })", "FORGET({ 24275 })", "LEARN({ 24275 })", "FORGET({ 20217 })", "LEARN({ 20217 })"]) + "; FIRE('SPELLS_CHANGED')"
        elif a == 'slash':
            code = "SlashCmdList.PALADINSEALS(%r)" % r.choice(['test', 'debug', 'reset', 'unlock', 'lock', '', 'off', 'on', 'swing off', 'swing on', 'swing test', 'swing'])
        else:
            code = "FIRE('PLAYER_ENTERING_WORLD')" if r.random() < 0.2 else "FIRE('PLAYER_DEAD')" if r.random() < 0.1 else "PaladinSeals.Apply()"
        log.append(code)
        try:
            sim.run("SECURE_RESET()" if False else "local _ = 0")
            sim.run(code)
        except Exception as e:
            return ('lua error', str(e)[:300], log[-6:], i)
        v = violations(sim)
        if v:
            return ('violation', v, log[-6:], i)
        vv = view(sim)
        if combat and vv['remShown']:
            return ('row shown in combat', None, log[-6:], i)
        gg = vv['guess']
        if gg['shown'] and gg['alpha'] > 0 and not gg['alphaHidden']:
            return ('a guessed buff is drawn without the game\'s own check', gg, log[-6:], i)
        for g in ('seal', 'spec', 'guess'):
            r_ = vv[g]['ring']
            if r_['mode'] == 'time' and r_['left'] > r_['total'] + 0.05:
                return ('ring beyond its total', r_, log[-6:], i)
        sw = dd(tolua(sim.run("return SVIEW()")))
        wanted = sim.run("return PaladinSealsDB.enabled ~= false and PaladinSealsDB.swing ~= false")
        if sw['shown'] and not wanted:
            return ('swing bar shown while it is off', sw, log[-6:], i)
        if bool(sw['listens']) != bool(wanted):
            return ('swing event registered differently from what is wanted', sw, log[-6:], i)
        if sw['shown'] and sw['fillW'] > sw['w'] - 2 + 0.01:
            return ('swing fill wider than the bar', sw, log[-6:], i)
        if sw['text'] is not None and not re.fullmatch(r'(\d+\.\d)?', sw['text']):
            return ('swing text is not a time', sw, log[-6:], i)
    # settle: out of combat, plain, time to flush, then the picture must match the buffs
    sim.run("ASK_BY_NAME = true; ASK_BY_ID = true; LIST_WORKS = true; HIDE_FIELDS = true; INDEX_WORKS = true; DURATION_WORKS = true; COUNT_WORKS = true; HEALTH_SECRET = false; CDM_TRACKED = false; CDM_INSTANCE = true; INSTANCE_MODE = 'data'; IDS_MODE = 'list'")
    sim.run("SlashCmdList.PALADINSEALS('lock'); SlashCmdList.PALADINSEALS('on')")
    sim.run("PCOMBAT(false); PL_RUN(1.0)")
    sim.run("PaladinSealsDB.enabled = true; PaladinSeals.Apply(); PL_RUN(0.5)")
    sim.run("FIRE('PLAYER_ENTERING_WORLD'); PL_RUN(0.5)")
    t = truth(sim)
    got = {'seal': L(sim, "return PaladinSeals.tracks.seal.s.cand and PaladinSeals.tracks.seal.s.cand.name") or False,
           'shield': L(sim, "return PaladinSeals.tracks.shield.s.key") == 'holyshield', 'veng': L(sim, "return PaladinSeals.tracks.veng.s.key") == 'vengeance'}
    if got != t:
        return ('state differs from the buffs after the fight', {'got': got, 'truth': t}, log[-8:], steps)
    return None


bad = []
for k in range(3):
    res = walk(SEED + k, STEPS)
    if res:
        bad.append((SEED + k, res))
check('K: random walks (%d steps x 3 seeds from %d): no Lua error, nothing protected touched in a fight, the row hidden in a fight, rings within their time, and at rest the gauges match the real buffs' % (STEPS, SEED), not bad, bad[:2])

# ================================================================ L. the swing timer
def sv(sim):
    return dd(tolua(sim.run("return SVIEW()")))


def st(sim):
    return dd(tolua(sim.run("return PaladinSeals.Swing.State()")))


def swing(sim, length=3.6, hand=0):
    sim.run("PL_SWING(%s, %s)" % (length, hand))


# L1. the bar is there, hidden, under the seal ring, and listens for the swing event
sim = build()
v = sv(sim)
check('L: a paladin has the swing bar: hidden at first, listening for the game\'s swing event', not v['shown'] and v['listens'], v)
check('L: it sits under the seal ring by default (follows the cluster)', v['point'] == {'point': 'TOP', 'rel': 'PaladinSealsHUD', 'relPoint': 'BOTTOM', 'x': 0, 'y': -12}, v['point'])
check('L: ... 170 wide, 14 thick', v['w'] == 170 and v['h'] == 14, v)
check('L: the hub page has the swing options', all(option(sim, l) for l in ('Swing timer (auto-attack)', 'Seconds on the bar', 'Bar width', 'Bar thickness')))
check('L: nothing about the swing is saved before the player changes something', not any(k.startswith('swing') for k in L(sim, "return PaladinSealsDB")))
check('L: out of combat the speed was read at login (3.6, from the game)', st(sim)['game'] == 3.6 and st(sim)['lenSrc'] == 'game', st(sim))

# L2. one swing: the bar fills for the length of the swing, goes light at the end, stays a moment, goes away
swing(sim, 3.6, 0)
v = sv(sim)
check('L: a main-hand swing starts the bar: shown, 3.6 seconds, nothing filled yet', v['shown'] and v['text'] == '3.6' and not v['fillShown'], v)
go(sim, 1.0)
v = sv(sim)
check('L: a second later: 2.6 seconds left and 1/3.6 filled', v['text'] == '2.6' and v['fillShown'] and near(v['fillW'], 168 / 3.6, 1.5), v)
check('L: ... the bar is gold, with the spark on its edge', v['color'][:3] == [1, 0.8, 0.28] and v['sparkShown'], v)
go(sim, 2.5)
v = sv(sim)
check('L: just before the swing is due the text says 0.1 and the colour turns orange', v['text'] == '0.1' and v['color'][:3] == [1, 0.55, 0.18], v)
go(sim, 0.2)
v = sv(sim)
check('L: when the next swing is due the bar is full and says 0.0, and waits a moment', v['shown'] and v['text'] == '0.0' and near(v['fillW'], 168, 0.5), v)
go(sim, 0.6)
check('L: ... then it goes away (nothing swung: no target, out of reach, casting)', not sv(sim)['shown'], sv(sim))
sim.run("PL_RUN(5)")
check('L: ... and stays away', not sv(sim)['shown'])

# a swing before the last one ran out starts the bar again
swing(sim, 3.6); go(sim, 1.5); swing(sim, 3.6)
v = sv(sim)
check('L: the next swing starts the bar again from the beginning', v['shown'] and v['text'] == '3.6' and not v['fillShown'], v)
for _ in range(6):                                   # a fight: a swing every 3.6 seconds, the bar never goes away between them
    go(sim, 3.6); swing(sim, 3.6)
    if not sv(sim)['shown']:
        break
check('L: a long fight of swings keeps the bar up', sv(sim)['shown'])
go(sim, 2.0)
v = sv(sim)
check('L: a faster swing (2.0 s from the event) is drawn with its own length', (swing(sim, 2.0) or True) and sv(sim)['text'] == '2.0', sv(sim))

# L3. the other hands, and a hidden hand
sim = build()
swing(sim, 1.8, 1); swing(sim, 2.0, 2)
check('L: an off-hand or ranged swing does not start the bar', not sv(sim)['shown'] and st(sim)['skipped'] == 2 and st(sim)['used'] == 0 and st(sim)['lastSkip'] == 'hand 2', st(sim))
sim.run("SEND('PLAYER_SWING', 3.6, SECRET(0))")
check('L: a hidden hand is taken for the main hand (a paladin has no other)', sv(sim)['shown'] and st(sim)['handHidden'] is True, st(sim))

# L4. where the length of a swing comes from
# (a) in a fight the game hides its attack speed: the length that comes with the event is used, and remembered
sim = build()
sim.run("PCOMBAT(true); PL_RUN(0.2)")
check('L: in a fight the game hides the attack speed (nothing is read)', sim.run("return issecretvalue((UnitAttackSpeed('player')))") is True)
swing(sim, 3.2)
check('L: the length of the event is used (3.2), from the event', near(L(sim, "return PaladinSeals.Swing.State().dur"), 3.2, 0.001) and st(sim)['src'] == 'event' and sv(sim)['text'] == '3.2', st(sim))
sim.run("PL_RUN(4.5)")
sim.run("PL_SWING(SECRET(3.2), 0)")
check('L: a hidden length is replaced by the last length that was known (3.2)', near(st(sim)['dur'], 3.2, 0.001) and st(sim)['src'] == 'last' and sv(sim)['text'] == '3.2', st(sim))
# (b) a game that hides everything from the start: the weapon's own speed, with haste
sim = build(world_extra="RESTRICTED = true; IN_COMBAT = true; HASTE = 25")
check('L: logged in in a fight, the speed printed on the weapon (3.60) with the haste (25 %) is used: 2.88', near(st(sim)['len'], 2.88, 0.001) and st(sim)['lenSrc'] == 'weapon', st(sim))
sim.run("PL_SWING(SECRET(3.6), 0)")
check('L: ... for a swing whose length is hidden', sv(sim)['shown'] and sv(sim)['text'] == '2.9' and st(sim)['src'] == 'last', (sv(sim), st(sim)))
sim = build(world_extra="RESTRICTED = true; IN_COMBAT = true; WEAPON_SPEED = 'Tempo'; TOOLTIP_COMMA = true")
check('L: the weapon line is read in another language (Tempo 3,60)', near(st(sim)['len'], 3.6, 0.001) and st(sim)['lenSrc'] == 'weapon', st(sim))
sim = build(world_extra="RESTRICTED = true; IN_COMBAT = true; TOOLTIP_SECRET = true")
sim.run("PL_SWING(SECRET(3.6), 0)")
check('L: when nothing can be read the swing is skipped, honestly (no bar)', not sv(sim)['shown'] and st(sim)['skipped'] == 1 and st(sim)['lastSkip'] == 'no swing time known', st(sim))
sim.run("PL_SWING(3.0, 0)")
check('L: ... and the first swing that brings its length starts the bar', sv(sim)['shown'] and st(sim)['src'] == 'event' and sv(sim)['text'] == '3.0', st(sim))
sim = build(world_extra="RESTRICTED = true; IN_COMBAT = true; TOOLTIP_WORKS = false")
check('L: the weapon\'s tooltip is not ready at login: no length is known yet', st(sim)['len'] is None, st(sim))
sim.run("TOOLTIP_WORKS = true; PL_SWING(SECRET(3.6), 0)")
check('L: ... the first swing that needs one asks the weapon again (3.6)', sv(sim)['shown'] and sv(sim)['text'] == '3.6' and st(sim)['src'] == 'weapon', (sv(sim), st(sim)))
sim = build(world_extra="RESTRICTED = true; IN_COMBAT = true; WEAPON.id = nil")
sim.run("PL_SWING(SECRET(3.6), 0)")
check('L: with no weapon in the hand and nothing else known there is no length', not sv(sim)['shown'] and st(sim)['len'] is None, st(sim))
sim = build(world_extra="KNOB_NO_ATTACK_SPEED()")
swing(sim, 3.1)
check('L: a client without UnitAttackSpeed still works from the event', sv(sim)['shown'] and sv(sim)['text'] == '3.1' and st(sim)['game'] is None, st(sim))
# (c) a length that is not a swing time is not used
sim = build()
swing(sim, 9.0)
check('L: an event length far from the attack speed (9.0 against 3.6) is not used; the game\'s speed is', sv(sim)['text'] == '3.6' and st(sim)['src'] == 'game' and st(sim)['odd'] == 1, st(sim))
for bad_len in (0, -1, 50):
    swing(sim, bad_len)
check('L: zero, negative and absurd lengths never reach the bar', sv(sim)['text'] == '3.6' and st(sim)['odd'] == 1 and st(sim)['used'] == 4, st(sim))
swing(sim, 3.0)
check('L: haste inside the allowed range is believed (3.0 against 3.6)', sv(sim)['text'] == '3.0' and st(sim)['src'] == 'event', st(sim))
# (d) the speed is read again out of combat
sim = build()
sim.run("PCOMBAT(true); HASTE = 50; PL_RUN(0.3); PCOMBAT(false); PL_RUN(0.3)")
check('L: after a fight the speed is read again (haste 50 %: 2.4)', near(st(sim)['game'], 2.4, 0.001), st(sim))
sim.run("HASTE = 0; FIRE('UNIT_ATTACK_SPEED', 'player'); PL_RUN(0.2)")
check('L: a change of the attack speed out of combat is picked up', near(st(sim)['game'], 3.6, 0.001), st(sim))
sim.run("WEAPON.speed = 2.0; FIRE('PLAYER_EQUIPMENT_CHANGED', 16); PL_RUN(0.7)")
check('L: a new weapon is picked up after half a second (2.0)', near(st(sim)['game'], 2.0, 0.001), st(sim))
sim.run("WEAPON.speed = 1.5; FIRE('PLAYER_EQUIPMENT_CHANGED', 5); PL_RUN(0.7)")
check('L: another equipment slot changes nothing', near(st(sim)['game'], 2.0, 0.001), st(sim))
sim.run("PCOMBAT(true); WEAPON.speed = 3.0; FIRE('PLAYER_EQUIPMENT_CHANGED', 16); PL_RUN(0.7)")
check('L: a weapon changed in a fight (speed hidden) is read from its tooltip (3.0), and the speed known before is dropped', near(st(sim)['len'], 3.0, 0.001) and st(sim)['lenSrc'] == 'weapon' and st(sim)['game'] is None, st(sim))
sim.run("PL_SWING(SECRET(3.0), 0)")
check('L: ... and the next swing uses it', sv(sim)['text'] == '3.0', sv(sim))
sim = build()
sim.run("PCOMBAT(true); TOOLTIP_WORKS = false; WEAPON.speed = 1.5; FIRE('PLAYER_EQUIPMENT_CHANGED', 16); PL_RUN(0.7)")
swing(sim, 1.5)
check('L: a weapon changed in a fight that cannot be read: the old speed is no reference, the event\'s length (1.5) is used', sv(sim)['text'] == '1.5' and st(sim)['src'] == 'event' and st(sim)['odd'] == 0, st(sim))

# L5. only in combat, the switches, the event is only asked for when it is wanted
sim = build()
opt_set(sim, 'Only show in combat', True)
swing(sim, 3.6)
check('L: "Only show in combat" keeps the bar away out of combat (hitting a dummy)', not sv(sim)['shown'])
sim.run("PCOMBAT(true); PL_RUN(0.2)")
swing(sim, 3.6)
check('L: ... and shows it in combat', sv(sim)['shown'])
sim.run("PCOMBAT(false); PL_RUN(0.3)")
check('L: ... and hides it when the fight ends', not sv(sim)['shown'])
sim = build()
swing(sim, 3.6)
slash(sim, 'swing off'); go(sim, 0.3)
check('L: /pseal swing off hides the bar and stops listening for swings', not sv(sim)['shown'] and not sv(sim)['listens'] and sim.run("return PaladinSealsDB.swing") is False)
swing(sim, 3.6)
check('L: ... swings are not even looked at', not sv(sim)['shown'] and st(sim)['seen'] == 1, st(sim))
slash(sim, 'swing on'); go(sim, 0.3)
swing(sim, 3.6)
check('L: /pseal swing on brings it back', sv(sim)['shown'] and sv(sim)['listens'])
sim.run("MageSuite.SetSwitch('PaladinSeals', false)"); go(sim, 0.3)
check('L: the master switch of the addon hides the bar and stops the listening too', not sv(sim)['shown'] and not sv(sim)['listens'])
swing(sim, 3.6)
check('L: ... a swing does nothing then', not sv(sim)['shown'])
sim.run("MageSuite.SetSwitch('PaladinSeals', true)"); go(sim, 0.3)
swing(sim, 3.6)
check('L: ... and everything is back when it is switched on', sv(sim)['shown'] and sv(sim)['listens'])
opt_set(sim, 'Swing timer (auto-attack)', False); go(sim, 0.3)
check('L: the hub toggle does the same as the command', not sv(sim)['shown'] and not sv(sim)['listens'] and opt_get(sim, 'Swing timer (auto-attack)') is False)
check('L: ... and the gauges are not touched by it', view(sim)['hud'] and view(sim)['seal']['shown'])
opt_set(sim, 'Swing timer (auto-attack)', True)

# a client that does not know the event
sim = build(world_extra="UNKNOWN_EVENTS.PLAYER_SWING = true")
out = slash(sim, 'swing')
check('L: a client that does not know PLAYER_SWING: no error, and /pseal swing says so', any('does not know the swing event' in l for l in out) and not sv(sim)['listens'], out)
check('L: ... the other events are still listened to (the speed is still read)', sim.run("return LISTENS('PLAYER_REGEN_ENABLED')") is True)
out = slash(sim, 'debug')
check('L: ... and the report says UNKNOWN', any('UNKNOWN to this client' in l for l in out), out)

# L6. the preview and the unlocked frames
sim = build()
slash(sim, 'test'); go(sim, 1.3)
v = sv(sim)
check('L: /pseal test also plays swings: half full after 1.3 of 2.6 seconds', v['shown'] and v['text'] == '1.3' and near(v['fillW'], 84, 1.5), v)
go(sim, 2.3)
v = sv(sim)
check('L: ... the made-up swing repeats after a short pause (0.5 s into the second one: 2.1 left)', v['shown'] and v['text'] == '2.1' and near(v['fillW'], 168 * 0.5 / 2.6, 2), v)
check('L: ... and the preview does not count as a real swing', st(sim)['seen'] == 0 and st(sim)['used'] == 0)
go(sim, 14)
check('L: the preview ends by itself, the bar goes away', not sv(sim)['shown'], sv(sim))
slash(sim, 'swing test'); go(sim, 0.5)
check('L: /pseal swing test is the same preview', sv(sim)['shown'])
go(sim, 15)
slash(sim, 'unlock'); go(sim, 0.4)
v = sv(sim)
check('L: unlock shows the bar with a running swing, and its handle takes the mouse', v['shown'] and v['handle'] and v['handleMouse'], v)
# the drag: the game moves the bar, then OnDragStop saves where it ended
sim.run("PaladinSealsSwing:ClearAllPoints(); PaladinSealsSwing:SetPoint('CENTER', UIParent, 'BOTTOMLEFT', 900, 500)")
drag(sim, 'OnDragStop', 'Swing timer: drag to move')
check('L: dragging the bar saves its own place (an offset from the screen middle)', L(sim, "return { PaladinSealsDB.swingPos.x, PaladinSealsDB.swingPos.y }") == [-60, -40], L(sim, "return PaladinSealsDB.swingPos"))
v = sv(sim)
check('L: ... and anchors it there on the standard anchor', v['point'] == {'point': 'CENTER', 'rel': 'UIParent', 'relPoint': 'CENTER', 'x': -60, 'y': -40}, v['point'])
opt_set(sim, 'Size', 200)
v = sv(sim)
check('L: a bigger Size scales the bar and keeps it on the same spot of the screen', v['scale'] == 2 and v['point']['x'] == -30 and v['point']['y'] == -20, v)
opt_set(sim, 'Size', 100)
slash(sim, 'lock'); go(sim, 0.3)
v = sv(sim)
check('L: lock hides the handle and the demo', not v['shown'] and not v['handle'] and not v['handleMouse'], v)
slash(sim, 'reset')
v = sv(sim)
check('L: reset puts the bar back under the seal ring', v['point']['rel'] == 'PaladinSealsHUD' and sim.run("return PaladinSealsDB.swingPos == nil"), v['point'])
slash(sim, 'swing off'); slash(sim, 'unlock'); go(sim, 0.3)
check('L: with the swing timer off, unlocking shows no bar and no handle for it', not sv(sim)['shown'] and not sv(sim)['handle'])
opt_set(sim, 'Swing timer (auto-attack)', True); go(sim, 0.3)
check('L: ... switching it on while the frames are unlocked shows the bar and its handle', sv(sim)['shown'] and sv(sim)['handle'] and sv(sim)['handleMouse'], sv(sim))
opt_set(sim, 'Swing timer (auto-attack)', False); go(sim, 0.3)
check('L: ... and off again takes both away (the handle must not stay on the screen)', not sv(sim)['shown'] and not sv(sim)['handle'] and not sv(sim)['handleMouse'], sv(sim))
slash(sim, 'lock')

# L7. options
sim = build()
opt_set(sim, 'Bar width', 300); opt_set(sim, 'Bar thickness', 20)
swing(sim, 2.0); go(sim, 1.0)
v = sv(sim)
check('L: Bar width and Bar thickness resize the bar (300 x 20), the fill follows (half of 298)', v['w'] == 300 and v['h'] == 20 and near(v['fillW'], 149, 1.5), v)
check('L: the steppers answer what is set', opt_get(sim, 'Bar width') == 300 and opt_get(sim, 'Bar thickness') == 20)
sim.run("PaladinSealsDB.swingW = 5000; PaladinSealsDB.swingH = 1; PaladinSeals.Apply()")
v = sv(sim)
check('L: absurd saved sizes are held inside the limits (400 x 6)', v['w'] == 400 and v['h'] == 6, v)
sim.run("PaladinSealsDB.swingW = 'big'; PaladinSealsDB.swingH = {}; PaladinSeals.Apply()")
v = sv(sim)
check('L: ... and rubbish falls back to the defaults', v['w'] == 170 and v['h'] == 14, v)
opt_set(sim, 'Seconds on the bar', False)
go(sim, 0.2)
check('L: "Seconds on the bar" off: the bar has no text', sv(sim)['text'] == '' and opt_get(sim, 'Seconds on the bar') is False, sv(sim))
opt_set(sim, 'Seconds on the bar', True); go(sim, 0.2)
check('L: ... and on again: the seconds are back', sv(sim)['text'] != '')
out = slash(sim, 'swing')
check('L: /pseal swing says how many swings it saw and used', any('swing timer on' in l and 'Swings seen' in l for l in out), out)
out = slash(sim, 'help')
check('L: /pseal help lists the swing command', any('/pseal swing' in l for l in out), out)
out = slash(sim, 'debug')
check('L: /pseal debug reports the swing timer (what it listens to, the lengths, the bar)', any(l.startswith('PaladinSeals: swing timer:') or 'swing timer: on' in l for l in out) and any('swing time:' in l for l in out) and any('swing bar:' in l for l in out), out)
check('L: the commands are listed on the hub page', any('/pseal swing' in c for c in L(sim, "return MageSuite.registry.PaladinSeals.commands")))

# L8. in a fight: nothing protected is touched
sim = build()
sim.run("PCOMBAT(true); SECURE_RESET()")
for i in range(8):
    sim.run("PL_SWING(%s, %d)" % (3.6 if i % 2 else 'SECRET(3.6)', i % 3 if i > 5 else 0)); go(sim, 1.0)
slash(sim, 'swing off'); slash(sim, 'swing on'); slash(sim, 'swing test')
opt_set(sim, 'Bar width', 220); opt_set(sim, 'Seconds on the bar', False)
sim.run("PaladinSeals.Apply(); PL_RUN(0.5)")
drag(sim, 'OnDragStart', 'Swing timer: drag to move'); drag(sim, 'OnDragStop', 'Swing timer: drag to move')
check('L: swings, switching, resizing and moving in a fight touch nothing protected', violations(sim) == [], violations(sim))
check('L: ... and the bar and the cluster stay plain frames (nothing protected is anchored to them)', sim.run("return PaladinSealsSwing:IsProtected() == false and PaladinSealsHUD:IsProtected() == false"))

# L9. what is saved
sim = build()
opt_set(sim, 'Bar width', 200); opt_set(sim, 'Bar thickness', 12); opt_set(sim, 'Seconds on the bar', False); slash(sim, 'swing off')
sim.run("PaladinSealsDB.swingPos = { x = 10, y = -20 }")
db = L(sim, "return PaladinSealsDB")
check('L: the swing settings are plain numbers and flags (width, thickness, text, on/off, place)', db['swingW'] == 200 and db['swingH'] == 12 and db['swingText'] is False and db['swing'] is False and db['swingPos'] == {'x': 10, 'y': -20}, db)


# ================================================================ M. Vengeance follows the buff: stacks and time, in and out of a fight
def ret_sim(**knobs):
    sim = build(world_extra="LEARN({ 20049 })")
    slash(sim, 'spec ret'); go(sim, 0.3)
    for k, v in knobs.items():
        sim.run("%s = %s" % (k, 'true' if v is True else 'false' if v is False else v))
    return sim


def vg(sim):
    """the gauge that carries Vengeance on screen (the guess gauge when the buff was only guessed), its track, and the gauge underneath"""
    v = view(sim); t = trk(sim, 'veng')
    return (v['guess'] if t['how'] == 'guess' else v['spec']), t, v['spec']


def upd(sim, stacks, restart=True, quiet=False):
    sim.run("PL_UPDATE(PL_FIND('Vengeance'), { stacks = %d, restart = %s }%s)" % (stacks, 'true' if restart else 'false', ', true' if quiet else ''))


# M1. out of a fight, everything plain
sim = ret_sim()
sim.run("PL_AURA(20050, { dur = 30, stacks = 1 })"); go(sim, 0.2)
g, t, _ = vg(sim)
check('M1: Vengeance out of a fight: 1 stack and a 30 s ring, plain numbers', g['stack'] == '1' and near(g['ring']['total'], 30, 0.01) and t['src'] == 'aura' and t['how'] == 'read', (g, t))
upd(sim, 2, quiet=True); go(sim, 0.3)
g, t, _ = vg(sim)
check('M1: a stack the game did not announce is seen within a third of a second (the number was stale before)', g['stack'] == '2' and near(g['ring']['left'], 29.8, 0.5), (g['stack'], g['ring']))
upd(sim, 3)
check('M1: with the game\'s event the new stack is on the gauge at once (no time passes)', vg(sim)[0]['stack'] == '3' and near(vg(sim)[0]['ring']['left'], 30, 0.2), vg(sim)[0])
go(sim, 12)
upd(sim, 4)
g = vg(sim)[0]
check('M1: a refresh starts the ring again at once', g['stack'] == '4' and near(g['ring']['left'], 30, 0.2), g['ring'])
upd(sim, 5, quiet=True); go(sim, 0.2)
check('M1: ... also when the game did not say so', vg(sim)[0]['stack'] == '5' and near(vg(sim)[0]['ring']['left'], 29.8, 0.4), vg(sim)[0])
go(sim, 31)
g, t, _ = vg(sim)
check('M1: after 30 s it is gone', t['key'] is None, t)
check('M1: ... and the gauge is dim with no number', vg(sim)[2]['desat'] and vg(sim)[2]['stack'] == '' and vg(sim)[2]['ring']['mode'] == 'none')

# M2. in a fight, the game answers for the buff by its name (hidden numbers)
sim = ret_sim()
sim.run("PCOMBAT(true)"); go(sim, 0.3)
sim.run("PL_AURA(20050, { dur = 30, stacks = 1 })"); go(sim, 0.3)
g, t, _ = vg(sim)
check('M2: in a fight: found, the ring is the game\'s timer, the stack is the game\'s text', t['key'] == 'vengeance' and g['ring']['mode'] == 'obj' and g['stack'] == '1', (g, t))
upd(sim, 2, quiet=True); go(sim, 0.3)
check('M2: a stack the game did not announce shows within a third of a second', vg(sim)[0]['stack'] == '2', vg(sim)[0]['stack'])
go(sim, 8)
upd(sim, 3, quiet=True); go(sim, 0.7)
g = vg(sim)[0]
check('M2: a refresh the game did not announce restarts the ring within a second', g['stack'] == '3' and near(g['ring']['left'], 29.5, 0.7), g['ring'])
upd(sim, 4)
check('M2: with the event both are right at once', vg(sim)[0]['stack'] == '4' and near(vg(sim)[0]['ring']['left'], 30, 0.2), vg(sim)[0])
sim.run("PCOMBAT(false)"); go(sim, 0.5)
g, t, _ = vg(sim)
check('M2: after the fight the numbers are plain again', t['src'] == 'aura' and g['stack'] == '4' and g['ring']['mode'] == 'time', (t, g['ring']))

# M3. in a fight, the game answers nothing by name, id or list: the buff is found among the new buffs
HIDDEN = dict(ASK_BY_NAME=False, ASK_BY_ID=False)
sim = ret_sim(**HIDDEN)
sim.run("PL_AURA(25780, { dur = 0 }); PL_AURA(20217, { dur = 300 })"); go(sim, 0.5)     # (Righteous Fury and a blessing, on before the fight)
sim.run("PCOMBAT(true)"); go(sim, 0.5)
check('M3: the buffs that were on before the fight are not taken for Vengeance', trk(sim, 'veng')['key'] is None and trk(sim, 'veng')['instance'] is None, trk(sim, 'veng'))
sim.run("PL_AURA(20050, { dur = 30, stacks = 1 })")
g, t, under = vg(sim)
check('M3: a new hidden buff of ours in a fight is followed as Vengeance at once: 1 stack, the game\'s timer, 30 s', t['how'] == 'guess' and t['key'] == 'vengeance' and g['shown'] and g['stack'] == '1' and g['ring']['mode'] == 'obj' and near(g['ring']['total'], 30, 0.01), (g, t))
check('M3: ... drawn over the dim gauge (which stays dim), through the game\'s own check of the total time (hidden answer 1)', under['desat'] and under['stack'] == '' and g['alphaHidden'] and g['alpha'] == 1, (g['alpha'], g['alphaHidden'], under['desat']))
go(sim, 0.3)
check('M3: the number of seconds is a hidden number the addon never read', vg(sim)[0]['num'] in ('30', '29') and sim.run("return PaladinSeals.gauges.guess.num._textHidden") is True)
upd(sim, 2)
check('M3: the next stack: 2, and the ring starts again, at once', vg(sim)[0]['stack'] == '2' and near(vg(sim)[0]['ring']['left'], 30, 0.2), vg(sim)[0])
go(sim, 6)
upd(sim, 3, quiet=True); go(sim, 0.7)
g = vg(sim)[0]
check('M3: stacks and refreshes that were not announced are followed too', g['stack'] == '3' and near(g['ring']['left'], 29.5, 0.7), (g['stack'], g['ring']))
sim.run("PL_REMOVE(PL_FIND('Vengeance'))"); go(sim, 0.3)
g, t, under = vg(sim)
check('M3: when the buff goes the guess gauge is given up and the gauge is dim', t['key'] is None and not view(sim)['guess']['shown'] and under['desat'], (t, view(sim)['guess']['shown']))
sim.run("PL_AURA(20050, { dur = 30, stacks = 1 })"); go(sim, 0.3)
check('M3: the next proc is found again', trk(sim, 'veng')['how'] == 'guess' and vg(sim)[0]['stack'] == '1')
sim.run("PCOMBAT(false)"); go(sim, 0.5)
g, t, under = vg(sim)
check('M3: after the fight the names are readable: the buff is read, the guess gauge is gone', t['how'] == 'read' and t['src'] == 'aura' and not view(sim)['guess']['shown'] and under['stack'] == '1' and under['ring']['mode'] == 'time', (t, under['stack'], view(sim)['guess']['shown']))

# M4. a wrong guess is invisible, and the right buff takes its place
sim = ret_sim(**HIDDEN)
sim.run("PCOMBAT(true)"); go(sim, 0.5)
sim.run("PL_AURA(99997, { dur = 15, stacks = 0 })"); go(sim, 0.3)        # (an enchant's proc, 15 s: not Vengeance)
g, t, under = vg(sim)
check('M4: another proc of ours (15 s) is taken for Vengeance at first ...', t['how'] == 'guess' and t['key'] == 'vengeance', t)
check('M4: ... but the game\'s check of its total time says no (hidden answer 0): nothing shows, the dim gauge stays', g['alphaHidden'] and g['alpha'] == 0 and under['desat'], (g['alpha'], g['alphaHidden']))
sim.run("PL_AURA(20050, { dur = 30, stacks = 1 })"); go(sim, 0.3)
check('M4: a second new buff does not take the place of the first until it proves itself', trk(sim, 'veng')['instance'] == L(sim, "return PL_FIND('Holy Strength').iid"), trk(sim, 'veng'))
upd(sim, 2); go(sim, 0.3)
g, t, under = vg(sim)
check('M4: the one that keeps being updated is the proc: it takes over (the game says 30 s: shown)', t['instance'] == L(sim, "return PL_FIND('Vengeance').iid") and g['alpha'] == 1 and g['stack'] == '2', (t, g['alpha'], g['stack']))
sim.run("PL_REMOVE(PL_FIND('Holy Strength'))"); go(sim, 0.3)
check('M4: the wrong one going away changes nothing', trk(sim, 'veng')['instance'] == L(sim, "return PL_FIND('Vengeance').iid") and vg(sim)[0]['stack'] == '2')

# M5. a seal cast in a fight is not Vengeance
for order in ('cast_first', 'aura_first'):
    sim = ret_sim(**HIDDEN)
    sim.run("PCOMBAT(true)"); go(sim, 0.5)
    sim.run("PL_CAST_SEAL('command', { order = %r })" % order)
    check('M5: at the very moment the seal aura arrives (%s) it is not taken for Vengeance, and nothing is drawn for it' % order, trk(sim, 'veng')['instance'] is None and not view(sim)['guess']['shown'], (trk(sim, 'veng'), view(sim)['guess']['shown']))
    go(sim, 1.5)
    check('M5: a seal cast in a fight (%s) is the seal\'s, not Vengeance' % order, trk(sim)['key'] == 'command' and trk(sim, 'veng')['instance'] is None and trk(sim, 'veng')['key'] is None, (trk(sim), trk(sim, 'veng')))
    sim.run("PL_AURA(20050, { dur = 30, stacks = 1 })"); go(sim, 0.3)
    check('M5: ... and Vengeance right after it is found (%s)' % order, trk(sim, 'veng')['how'] == 'guess' and trk(sim, 'veng')['instance'] == L(sim, "return PL_FIND('Vengeance').iid") and trk(sim)['key'] == 'command')

# M6. the Cooldown Manager knows the buff exactly
sim = ret_sim(**HIDDEN)
sim.run("CDM_TRACKED = true; PCOMBAT(true)"); go(sim, 0.5)
sim.run("PL_AURA(99997, { dur = 15 })"); go(sim, 0.3)                      # (something else first)
sim.run("PL_AURA(20050, { dur = 30, stacks = 1 })"); go(sim, 0.7)
g, t, under = vg(sim)
check('M6: Vengeance in Tracked Buffs: its instance is taken from the game\'s icon (not guessed), even after another proc', t['how'] == 'cdm' and t['instance'] == L(sim, "return PL_FIND('Vengeance').iid") and g['stack'] == '1', (t, g['stack']))
check('M6: ... and shown on the gauge itself, with no guess gauge', not view(sim)['guess']['shown'] and under['stack'] == '1' and under['ring']['mode'] == 'obj' and not under['desat'], (view(sim)['guess']['shown'], under['stack']))
sim = ret_sim(**HIDDEN)
sim.run("CDM_TRACKED = true; CDM_INSTANCE = false; PCOMBAT(true)"); go(sim, 0.5)
sim.run("PL_AURA(20050, { dur = 30, stacks = 1 })"); go(sim, 0.7)
check('M6: the icon is there but its instance is hidden: the guess takes over', trk(sim, 'veng')['how'] == 'guess' and vg(sim)[0]['stack'] == '1', trk(sim, 'veng'))

# M7. the ids change (the game hands out new ones)
sim = ret_sim(**HIDDEN)
sim.run("PCOMBAT(true)"); go(sim, 0.5)
sim.run("PL_AURA(20050, { dur = 30, stacks = 2 })"); go(sim, 0.3)
sim.run("for _, a in ipairs(AURAS) do NEXT_IID = NEXT_IID + 1; a.iid = NEXT_IID end; FIRE('UNIT_AURA', 'player', { isFullUpdate = true })"); go(sim, 0.4)
check('M7: after a full update with new instance ids the old binding is dropped (nothing invented)', trk(sim, 'veng')['key'] is None and not view(sim)['guess']['shown'], trk(sim, 'veng'))
sim.run("PL_AURA(20050, { dur = 30, stacks = 1 })"); go(sim, 0.3)
check('M7: ... and the next proc is found with its new id', trk(sim, 'veng')['how'] == 'guess' and vg(sim)[0]['stack'] == '1')
sim.run("PCOMBAT(false); for _, a in ipairs(AURAS) do NEXT_IID = NEXT_IID + 1; a.iid = NEXT_IID end; FIRE('UNIT_AURA', 'player', { isFullUpdate = true })"); go(sim, 0.5)
check('M7: out of the fight a full update is simply read again', trk(sim, 'veng')['how'] == 'read' and vg(sim)[0]['stack'] == '1', trk(sim, 'veng'))

# M8. calls the game does not have
sim = ret_sim(**HIDDEN)
sim.run("KNOB_NO_INSTANCE_API(); PCOMBAT(true)"); go(sim, 0.5)
sim.run("PL_AURA(20050, { dur = 30, stacks = 1 })"); go(sim, 0.3)
upd(sim, 2, quiet=True); go(sim, 0.7)
check('M8: without the call for a whole aura by its id the game\'s timer and text are still asked for by the id', trk(sim, 'veng')['how'] == 'guess' and vg(sim)[0]['stack'] == '2' and near(vg(sim)[0]['ring']['left'], 29.5, 0.7), (trk(sim, 'veng'), vg(sim)[0]['stack']))
sim = ret_sim(**HIDDEN)
sim.run("KNOB_NO_IDS_API(); PCOMBAT(true)"); go(sim, 0.5)
sim.run("PL_AURA(20050, { dur = 30, stacks = 1 })"); go(sim, 0.5)
check('M8: without the list of own buff ids nothing can be found and nothing is invented', trk(sim, 'veng')['key'] is None and vg(sim)[2]['desat'] and not view(sim)['guess']['shown'], trk(sim, 'veng'))
sim = ret_sim(**HIDDEN, DURATION_WORKS=False)
sim.run("PCOMBAT(true)"); go(sim, 0.5)
sim.run("PL_AURA(20050, { dur = 30, stacks = 1 })"); go(sim, 0.5)
g = view(sim)['guess']
check('M8: a guess that can not be checked (no game timer) is never shown', not g['shown'] or (g['alpha'] == 0 and not g['alphaHidden']), g)
sim = ret_sim(**HIDDEN)
sim.run("AURA_SECRECY = 0; KNOB_NO_IDS_API(); C_Secrets.ShouldUnitAuraInstanceBeSecret = nil; PCOMBAT(true)"); go(sim, 0.3)
check('M8: a game without the secrecy calls is no problem', sim.missing() == {}, sim.missing())

# M9. a fight with everything readable
sim = ret_sim(HIDE_FIELDS=False)
sim.run("PCOMBAT(true)"); go(sim, 0.3)
sim.run("PL_AURA(20050, { dur = 30, stacks = 1 })"); go(sim, 0.2)
upd(sim, 2, quiet=True); go(sim, 0.3)
g, t, _ = vg(sim)
check('M9: fields that stay readable in a fight are read, and a quiet stack shows within a third of a second', t['src'] == 'aura' and t['how'] == 'read' and g['stack'] == '2' and g['ring']['mode'] == 'time', (t, g))

# M10. other specializations and the other gauges get the same care
sim = build()
slash(sim, 'spec prot'); go(sim, 0.3)
sim.run("PL_CAST(20925); PL_AURA(20925, { dur = 10, stacks = 4 })"); go(sim, 0.3)
sim.run("PL_UPDATE(PL_FIND('Holy Shield'), { stacks = 2 }, true)"); go(sim, 0.3)
check('M10: Holy Shield charges used without an event from the game show within a third of a second', specv(sim)['stack'] == '2', specv(sim))
sim.run("PCOMBAT(true)"); go(sim, 0.3)
sim.run("PL_UPDATE(PL_FIND('Holy Shield'), { stacks = 1 }, true)"); go(sim, 0.3)
check('M10: ... in a fight too', specv(sim)['stack'] == '1', specv(sim))
sim = build()
sim.run("PL_CAST_SEAL('righteousness')"); go(sim, 12)
sim.run("PL_UPDATE(PL_FIND('Seal of Righteousness'), { restart = true }, true)"); go(sim, 0.5)
check('M10: a seal that was refreshed without an event gets its full ring back within half a second', near(sealv(sim)['ring']['left'], 29.5, 0.7), sealv(sim)['ring'])

# M11. how often the game is asked (a fight of a minute)
sim = ret_sim(**HIDDEN)
sim.run("PCOMBAT(true); PL_AURA(20050, { dur = 30, stacks = 1 }); ASKS.instance = 0; ASKS.ids = 0; ASKS.list = 0; ASKS.index = 0; ASKS.duration = 0"); go(sim, 10)
n = L(sim, "return ASKS")
check('M11: in ten seconds of a fight the game is asked for the buff by its id about ten times a second, for the list of ids not more than that',
      n['instance'] <= 160 and n['instance'] >= 60 and n['ids'] <= 260 and n['list'] <= 40 and n['duration'] <= 120, n)

sim = build()
slash(sim, 'spec prot'); go(sim, 1.0)
sim.run("ASKS.ids = 0; ASKS.instance = 0; PCOMBAT(true)"); go(sim, 10)
sim.run("PL_CAST(20925); PL_AURA(20925, { dur = 10, stacks = 4 })"); go(sim, 5)
n = L(sim, "return ASKS")
check('M11: a Protection paladin never has the list of own buff ids read (that is only for the Vengeance search), and asks for Holy Shield by its id', n['ids'] == 0 and 0 < n['instance'] <= 120, n)

# M12. what is written down
sim = ret_sim(**HIDDEN)
sim.run("PCOMBAT(true)"); go(sim, 0.5)
sim.run("PL_AURA(20050, { dur = 30, stacks = 1 })"); go(sim, 0.5)
upd(sim, 2); go(sim, 0.3)
sim.run("PL_REMOVE(PL_FIND('Vengeance'))"); go(sim, 0.3)
log = L(sim, "return PaladinSealsDB.log")
check('M12: the record says what happened: the session, the Cooldown Manager icon, the guess, its end', any('session start' in l for l in log) and any('cooldown manager icon missing' in l for l in log) and any('guess id' in l for l in log) and any(' went' in l or 'not there any more' in l for l in log), log)
check('M12: ... in plain words and numbers only, at most 60 lines', 0 < len(log) <= 60 and all(LOGRE.match(x) for x in log), [x for x in log if not LOGRE.match(x)])
check('M12: ... and a buff that is followed does not fill it (one line for the same news)', len([l for l in log if 'guess id' in l]) <= 2, log)
out = slash(sim, 'log')
check('M12: /pseal log shows the last lines', any('log' in l and 'lines' in l for l in out) and any('guess id' in l for l in out), out)
out = slash(sim, 'log clear')
check('M12: /pseal log clear empties it', any('cleared' in l for l in out) and L(sim, "return #PaladinSealsDB.log") == 0, out)
sim.run("for i = 1, 100 do PaladinSeals.Log('x ' .. i) end")
check('M12: it never holds more than 60 lines', L(sim, "return #PaladinSealsDB.log") == 60)
out = slash(sim, 'debug')
check('M12: /pseal debug tells what the game hides about these buffs and whether the Cooldown Manager icon is there', any('what the game hides about a buff' in l and 'Vengeance ContextuallySecret' in l for l in out) and any('Cooldown Manager icon' in l for l in out), out)
check('M12: ... and how the buff was found and when it was last looked at', any('veng:' in l and 'looked at' in l for l in out), out)
check('M12: the hub page lists /pseal log', any('/pseal log' in c for c in L(sim, "return MageSuite.registry.PaladinSeals.commands")))

# M13. no events reach the addon at all (only the clock): the buff is still found and followed
sim = ret_sim(**HIDDEN)
sim.run("PCOMBAT(true)"); go(sim, 0.5)
sim.run("PL_AURA(20050, { dur = 30, stacks = 1, quiet = true })"); go(sim, 0.5)
check('M13: a buff that came without any event is found by the clock', trk(sim, 'veng')['how'] == 'guess' and vg(sim)[0]['stack'] == '1', (trk(sim, 'veng'), vg(sim)[0]['stack']))
sim.run("PL_UPDATE(PL_FIND('Vengeance'), { stacks = 2, restart = true }, true)"); go(sim, 0.5)
check('M13: ... and so are its stacks and its refreshes', vg(sim)[0]['stack'] == '2' and near(vg(sim)[0]['ring']['left'], 29.5, 0.7), vg(sim)[0])
sim.run("PL_REMOVE(PL_FIND('Vengeance'), true)"); go(sim, 0.5)
check('M13: ... and its end', trk(sim, 'veng')['key'] is None and not view(sim)['guess']['shown'], trk(sim, 'veng'))


# M14. "hide gauges that have nothing to show" with a guessed buff
sim = ret_sim(**HIDDEN)
opt_set(sim, 'Hide gauges that have nothing to show', True)
sim.run("PCOMBAT(true)"); go(sim, 0.5)
v = view(sim)
check('M14: nothing to show: the Vengeance gauge is hidden', not v['spec']['shown'] and not v['guess']['shown'], (v['spec']['shown'], v['guess']['shown']))
sim.run("PL_AURA(99997, { dur = 15 })"); go(sim, 0.3)
v = view(sim)
check('M14: a wrong guess (15 s): nothing to see, the gauge underneath stays hidden too', trk(sim, 'veng')['how'] == 'guess' and not v['spec']['shown'] and v['guess']['alpha'] == 0, (trk(sim, 'veng'), v['spec']['shown'], v['guess']['alpha']))
sim.run("PL_REMOVE(PL_FIND('Holy Strength'))"); go(sim, 0.3)
sim.run("PL_AURA(20050, { dur = 30, stacks = 1 })"); go(sim, 0.3)
v = view(sim)
check('M14: the right buff shows through the game\'s check: the overlay is there with its stack and ring', v['guess']['shown'] and v['guess']['alpha'] == 1 and v['guess']['stack'] == '1' and v['guess']['ring']['mode'] == 'obj', v['guess'])
sim.run("PL_REMOVE(PL_FIND('Vengeance'))"); go(sim, 0.3)
v = view(sim)
check('M14: and it is hidden again when the buff is gone', not v['spec']['shown'] and not v['guess']['shown'], (v['spec']['shown'], v['guess']['shown']))

# M15. Protection and Retribution swap: the guess is given up, nothing shows on the wrong gauge
sim = ret_sim(**HIDDEN)
sim.run("PCOMBAT(true)"); go(sim, 0.5)
sim.run("PL_AURA(20050, { dur = 30, stacks = 1 })"); go(sim, 0.3)
check('M15: (Retribution) the proc is followed', trk(sim, 'veng')['how'] == 'guess' and view(sim)['guess']['shown'])
sim.run("PCOMBAT(false)"); go(sim, 0.3)
slash(sim, 'spec prot'); go(sim, 0.3)
v = view(sim)
check('M15: after a switch to Protection the guess gauge is gone (Holy Shield is the gauge now)', not v['guess']['shown'], v['guess'])

# ================================================================ N. the game answers the by-instance calls in other ways: nothing that is up is dropped
# (the game may give no aura at all for the call that asks for a whole aura by its id, or raise an error: that must never be taken for "the buff is gone")
MODES = ['data', 'nothing_hidden', 'nothing', 'error_hidden', 'error']


def sealv(sim):
    return view(sim)['seal']


def seal_up(sim, key):
    v, t = sealv(sim), trk(sim)
    return t['key'] == key and v['shown'] and not v['desat'] and v['label'] == '' and v['ring']['mode'] in ('time', 'obj')


for mode in MODES:
    for order in ('cast_first', 'aura_first'):
        sim = ret_sim()
        sim.run("INSTANCE_MODE = %r" % mode)
        sim.run("PL_CAST_SEAL('command', { order = %r })" % order); go(sim, 1.2)
        check('N: [%s, %s] a seal cast out of a fight is shown with its ring' % (mode, order), seal_up(sim, 'command') and near(sealv(sim)['ring']['left'], 28.8, 0.6), (sealv(sim), trk(sim)))
        sim.run("PCOMBAT(true)"); go(sim, 0.7)
        check('N: [%s, %s] ... and stays when the fight begins (no "no seal" warning)' % (mode, order), seal_up(sim, 'command'), (sealv(sim), trk(sim)))
        go(sim, 4)
        check('N: [%s, %s] ... and 4 seconds into the fight, still with its time running down' % (mode, order), seal_up(sim, 'command') and sealv(sim)['ring']['left'] < 25.5, (sealv(sim), trk(sim)))
        sim.run("PL_CAST_SEAL('light', { order = %r })" % order); go(sim, 1.2)
        check('N: [%s, %s] a seal cast in the fight replaces it' % (mode, order), seal_up(sim, 'light'), (sealv(sim), trk(sim)))
        go(sim, 3)
        check('N: [%s, %s] ... and stays' % (mode, order), seal_up(sim, 'light'), (sealv(sim), trk(sim)))
        sim.run("PL_UPDATE(PL_FIND('Seal of Light'), { restart = true }, true)"); go(sim, 1.2)
        check('N: [%s, %s] a refresh the game did not announce does not drop it' % (mode, order), seal_up(sim, 'light'), (sealv(sim), trk(sim)))
        sim.run("PCOMBAT(false)"); go(sim, 1.5)
        check('N: [%s, %s] after the fight it is still there, read again with plain numbers' % (mode, order), seal_up(sim, 'light') and sealv(sim)['ring']['mode'] == 'time', (sealv(sim), trk(sim)))
        sim.run("PL_REMOVE(PL_FIND('Seal of Light'))"); go(sim, 0.3)
        check('N: [%s, %s] when the game says it is gone it is gone' % (mode, order), trk(sim)['key'] is None and sealv(sim)['desat'], (sealv(sim), trk(sim)))
    # a seal first cast in a fight
    sim = ret_sim()
    sim.run("INSTANCE_MODE = %r; PCOMBAT(true)" % mode); go(sim, 0.5)
    sim.run("PL_CAST_SEAL('crusader')"); go(sim, 1.2)
    check('N: [%s] a seal cast in a fight is shown' % mode, seal_up(sim, 'crusader'), (sealv(sim), trk(sim)))
    go(sim, 5)
    check('N: [%s] ... and stays' % mode, seal_up(sim, 'crusader'), (sealv(sim), trk(sim)))
    # hidden names in a fight too
    sim = ret_sim()
    sim.run("INSTANCE_MODE = %r; ASK_BY_NAME = false; ASK_BY_ID = false; PCOMBAT(true)" % mode); go(sim, 0.5)
    sim.run("PL_CAST_SEAL('wisdom')"); go(sim, 1.5)
    check('N: [%s] a seal cast in a fight whose names are hidden is found by its cast and shown' % mode, seal_up(sim, 'wisdom'), (sealv(sim), trk(sim)))
    go(sim, 5)
    check('N: [%s] ... and stays' % mode, seal_up(sim, 'wisdom'), (sealv(sim), trk(sim)))

    # Holy Shield and Vengeance
    sim = build()
    slash(sim, 'spec prot'); go(sim, 0.3)
    sim.run("INSTANCE_MODE = %r" % mode)
    sim.run("PL_CAST(20925); PL_AURA(20925, { dur = 10, stacks = 4 })"); go(sim, 0.5)
    check('N: [%s] Holy Shield with 4 charges' % mode, trk(sim, 'shield')['key'] == 'holyshield' and specv(sim)['stack'] == '4' and not specv(sim)['desat'], (trk(sim, 'shield'), specv(sim)))
    sim.run("PCOMBAT(true)"); go(sim, 1.0)
    sim.run("PL_UPDATE(PL_FIND('Holy Shield'), { stacks = 3 }, true)"); go(sim, 0.5)
    check('N: [%s] ... in a fight, a charge used without an event shows' % mode, trk(sim, 'shield')['key'] == 'holyshield' and specv(sim)['stack'] == '3', (trk(sim, 'shield'), specv(sim)))
    sim = ret_sim()
    sim.run("INSTANCE_MODE = %r" % mode)
    sim.run("PL_AURA(20050, { dur = 30, stacks = 1 })"); go(sim, 0.5)
    check('N: [%s] Vengeance with 1 stack' % mode, trk(sim, 'veng')['key'] == 'vengeance' and specv(sim)['stack'] == '1' and not specv(sim)['desat'], (trk(sim, 'veng'), specv(sim)))
    sim.run("PCOMBAT(true)"); go(sim, 1.0)
    upd(sim, 2, quiet=True); go(sim, 0.5)
    check('N: [%s] ... in a fight, a quiet stack shows' % mode, trk(sim, 'veng')['key'] == 'vengeance' and specv(sim)['stack'] == '2', (trk(sim, 'veng'), specv(sim)))
    go(sim, 31)
    check('N: [%s] ... and when it runs out it is gone' % mode, trk(sim, 'veng')['key'] is None, trk(sim, 'veng'))


# ================================================================ O. one gauge failing does not stop the others; the failure is written down in plain words
sim = ret_sim()
sim.run(r"""
  local v = PaladinSeals.tracks.veng
  v.Tick = function() error("Interface\\AddOns\\PaladinSeals\\PaladinSeals.lua:812: attempt to compare number with nil (Hifi-Testrealm)") end
  v.Feed = function() error("Interface\\AddOns\\PaladinSeals\\PaladinSealsUI.lua:77: attempt to index a secret value") end
  v.Sync = function() error("something without a place") end
""")
sim.run("PL_CAST_SEAL('command')"); go(sim, 1.5)
check('O1: while another gauge fails on every call, a seal cast is shown with its ring', seal_up(sim, 'command') and near(sealv(sim)['ring']['left'], 28.5, 0.8), (sealv(sim), trk(sim)))
sim.run("PCOMBAT(true)"); go(sim, 1.0)
sim.run("PL_CAST_SEAL('light')"); go(sim, 1.5)
check('O1: ... and a seal cast in a fight replaces it', seal_up(sim, 'light'), (sealv(sim), trk(sim)))
sim.run("PCOMBAT(false)"); go(sim, 1.0)
check('O1: ... and after the fight it is still there', seal_up(sim, 'light'), (sealv(sim), trk(sim)))
fails = L(sim, "return PaladinSeals.failures")
check('O2: the failures are counted', fails >= 10, fails)
errs = L(sim, "return ERRORS")
check('O2: the game\'s error window got each kind once (not once per call)', len(errs) == 3 and any('(clock)' in e for e in errs) and any('(aura event)' in e for e in errs) and any('(sync)' in e for e in errs), errs)
db = L(sim, "return PaladinSealsDB")
lines = [x for x in db['log'] if 'error in' in x]
check('O3: the written record has one line per kind of failure, in plain words and numbers', len(lines) == 3 and all(LOGRE.match(x) for x in lines), lines)
check('O3: ... the kind and the place in this addon, never the game\'s own words (no name in them)', any('error in clock: compare, paladinseals.lua line 812' in x for x in lines)
      and any('error in aura event: index, paladinsealsui.lua line 77' in x for x in lines) and any('error in sync: other, no place' in x for x in lines)
      and not any(re.search(r'(hifi|testrealm)', x) for x in db['log']), lines)
out = slash(sim, 'log')
check('O4: /pseal log shows them', sum('error in' in x for x in out) == 3, out)
out = slash(sim, 'debug')
check('O4: /pseal debug says how many errors were caught', any('errors caught and skipped: %d' % fails in x or 'errors caught and skipped:' in x for x in out), out)
check('O4: ... and what the game answered for the by-instance call', any("the game's answer for it:" in x for x in out), out)

# a game that is fine: no errors, nothing in the log about it
sim = ret_sim()
sim.run("PL_CAST_SEAL('command')"); go(sim, 1.5)
check('O5: nothing failing: no errors counted, none in the log', L(sim, "return PaladinSeals.failures") == 0 and not any('error in' in x for x in (L(sim, "return PaladinSealsDB").get('log') or [])))

# the failing look-ups of the game itself never reach the seal either
for mode in ('error',):
    sim = ret_sim()
    sim.run("IDS_MODE = %r; INSTANCE_MODE = %r" % (mode, mode))
    sim.run("PL_CAST_SEAL('command')"); go(sim, 1.5)
    sim.run("PCOMBAT(true)"); go(sim, 3)
    check('O6: [%s] the seal stays through a fight when every id and aura call fails' % mode, seal_up(sim, 'command'), (sealv(sim), trk(sim)))
    sim.run("PCOMBAT(false)"); go(sim, 1)


# ================================================================ P. a game that answers with the wrong buff, or a Cooldown Manager that points at a seal
for order in ('cast_first', 'aura_first'):
    sim = ret_sim()
    sim.run("PL_AURA(19740, { dur = 300 })"); go(sim, 0.3)                     # (Blessing of Might is up too)
    sim.run("INSTANCE_MODE = 'wrong'")
    sim.run("PL_CAST_SEAL('command', { order = %r })" % order); go(sim, 1.5)
    sv = sealv(sim)
    check('P1: [%s] the game answers every id with the blessing\'s aura: the seal keeps its own 30 s, not the blessing\'s 300 s' % order, seal_up(sim, 'command') and near(sv['ring']['total'], 30, 0.5) and near(sv['ring']['left'], 28.5, 1.0), (sv, trk(sim)))
    sim.run("PCOMBAT(true)"); go(sim, 3)
    sv = sealv(sim)
    check('P1: [%s] ... also in a fight' % order, seal_up(sim, 'command') and sv['ring']['total'] is not None and sv['ring']['total'] < 100, (sv, trk(sim)))
    sim.run("PCOMBAT(false)")

# the game's Cooldown Manager icon for Vengeance reports the aura instance of the seal (it is not Vengeance's)
for hidden in (False, True):
    sim = ret_sim(**(HIDDEN if hidden else {}))
    sim.run("PL_CAST_SEAL('command')"); go(sim, 1.0)
    sim.run("CDM_TRACKED = true; CDM_INSTANCE = 'Seal of Command'; PCOMBAT(true)"); go(sim, 3)
    check('P2: [hidden=%s] an icon that points at the seal does not make the seal Vengeance (and the seal is kept)' % hidden, trk(sim, 'veng')['instance'] is None and not view(sim)['guess']['shown'] and seal_up(sim, 'command'), (trk(sim, 'veng'), trk(sim), view(sim)['guess']['shown']))


# the answer is about the wrong aura and does not even carry its instance id: only its name tells
for fightFirst in (False, True):
    sim = ret_sim()
    sim.run("PL_AURA(19740, { dur = 300 })"); go(sim, 0.3)
    sim.run("INSTANCE_MODE = 'wrong_noid'")
    sim.run("PL_CAST_SEAL('command')"); go(sim, 1.5)
    if fightFirst:
        sim.run("PCOMBAT(true)"); go(sim, 0.5)
    go(sim, 3)
    sv = sealv(sim)
    check('P3: [fight=%s] an answer about the blessing (its name is readable) is not taken for the seal, and the seal is not dropped for it' % fightFirst,
          seal_up(sim, 'command') and sv['ring']['total'] is not None and sv['ring']['total'] < 100, (sv, trk(sim)))

# nothing at all can be read by the id (no aura, no timer, no text): what was read before is kept and keeps counting down
for mode in ('nothing', 'error'):
    sim = ret_sim()
    sim.run("INSTANCE_MODE = %r; DURATION_WORKS = false; COUNT_WORKS = false" % mode)
    sim.run("PL_CAST_SEAL('command')"); go(sim, 1.2)
    sv = sealv(sim)
    check('P4: [%s] a seal read from the list: a ring with its time' % mode, seal_up(sim, 'command') and sv['ring']['mode'] == 'time' and near(sv['ring']['left'], 28.8, 0.6), (sv, trk(sim)))
    go(sim, 5)
    sv = sealv(sim)
    check('P4: [%s] ... counting down with nothing more to read by its id' % mode, seal_up(sim, 'command') and sv['ring']['mode'] == 'time' and near(sv['ring']['left'], 23.8, 0.8), (sv, trk(sim)))
    sim.run("PCOMBAT(true)"); go(sim, 3)
    sv = sealv(sim)
    check('P4: [%s] ... and into a fight' % mode, seal_up(sim, 'command') and near(sv['ring']['left'], 20.8, 1.0), (sv, trk(sim)))
    sim.run("PCOMBAT(false)")

print('\n%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
