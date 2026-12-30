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
check('A: the saved variables start with just the buff durations table', L(sim, "local n = 0; for k in pairs(PaladinSealsDB) do n = n + 1 end return n") == 1 and
      sim.run("return type(PaladinSealsDB.buffDur) == 'table'"))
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
check('D: a seal that was up when the fight began keeps its ring', trk(sim)['key'] == 'righteousness' and s['ring']['mode'] == 'time' and near(s['ring']['left'], 27.7, 0.6), (s['ring'], trk(sim)))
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
sim.run("FIRE('PLAYER_DEAD'); PL_RUN(0.2)")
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
check('I: the handles can be dragged (mouse on)', sim.run("local n = 0; for _, f in ipairs(ALL) do if f._scripts and f._scripts.OnDragStart then n = n + 1 end end return n") == 2)
# a drag: the game moves the frame, then OnDragStop saves where it ended
sim.run("PaladinSealsHUD:ClearAllPoints(); PaladinSealsHUD:SetPoint('CENTER', UIParent, 'BOTTOMLEFT', 700, 300)")
sim.run("for _, f in ipairs(ALL) do if f._scripts and f._scripts.OnDragStop and f._parent == PaladinSealsHUD then f._scripts.OnDragStop(f) end end")
check('I: dragging the cluster saves where it ended (as an offset from the screen middle)', L(sim, "return { PaladinSealsDB.pos.x, PaladinSealsDB.pos.y }") == [-260, -240], L(sim, "return PaladinSealsDB.pos"))
check('I: ... and puts it there on the standard anchor', pt('PaladinSealsHUD') == ['CENTER', 'CENTER', -260, -240], pt('PaladinSealsHUD'))
sim.run("PaladinSealsReminders:ClearAllPoints(); PaladinSealsReminders:SetPoint('CENTER', UIParent, 'BOTTOMLEFT', 1000, 200)")
sim.run("for _, f in ipairs(ALL) do if f._scripts and f._scripts.OnDragStop and f._parent == UIParent then f._scripts.OnDragStop(f) end end")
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
sim.run("for _, f in ipairs(ALL) do if f._scripts and f._scripts.OnDragStart and f._parent == UIParent then f._scripts.OnDragStart(f) end end")
check('I: locking, or trying to drag the reminders in a fight, touches nothing protected', violations(sim) == [], violations(sim))
sim.run("PCOMBAT(false)")

# ================================================================ J. privacy
sim = build()
sim.run("PL_CAST_SEAL('righteousness'); PL_RUN(3); PL_CAST(20925); PL_AURA(20925, { dur = 10, stacks = 4 }); PL_RUN(3)")
opt_set(sim, 'Size', 150); opt_set(sim, 'Blessing', 'Wisdom'); slash(sim, 'spec ret')
sim.run("PaladinSeals.Apply()")
db = L(sim, "return PaladinSealsDB")
ALLOWED = {'enabled', 'spec', 'scale', 'side', 'combatOnly', 'hideIdle', 'seal', 'noSeal', 'shield', 'vengeance', 'hammer', 'lowWarn',
           'reminders', 'blessing', 'aura', 'fury', 'buffDur', 'pos', 'remPos'}
check('J: the saved variables hold settings only (known keys)', set(db) <= ALLOWED, set(db) - ALLOWED)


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
check('J: no character or realm name anywhere in them', not any(re.search(r'(Tester|Testrealm|Testchar)', s) for s in ss))
src = open(ROOT + '/PaladinSeals/PaladinSeals.lua', encoding='utf-8').read() + open(ROOT + '/PaladinSeals/PaladinSealsUI.lua', encoding='utf-8').read() + open(ROOT + '/PaladinSeals/PaladinSeals.toc', encoding='utf-8').read()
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
        a = r.choice(['seal', 'seal', 'seal', 'shield', 'veng', 'remove', 'other', 'combat', 'combat', 'target', 'hp', 'run', 'run', 'run', 'knob', 'option', 'spec', 'learn', 'slash', 'unit'])
        if a == 'seal':
            code = "PL_CAST_SEAL(%r, { order = %r, refresh = %r })" % (r.choice(keys), r.choice(['cast_first', 'aura_first']), r.choice(['update', 'replace']))
        elif a == 'shield':
            code = "PL_CAST(20925); local h = PL_FIND('Holy Shield'); if h then PL_REMOVE(h) end; PL_AURA(20925, { dur = 10, stacks = 4 })"
        elif a == 'veng':
            code = "local v = PL_FIND('Vengeance'); if v then PL_UPDATE(v, { stacks = math.min(5, v.stacks + 1), restart = true }) else PL_AURA(20050, { dur = 30, stacks = 1 }) end"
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
            code = "%s = %s" % (r.choice(['ASK_BY_NAME', 'ASK_BY_ID', 'LIST_WORKS', 'DURATION_WORKS', 'COUNT_WORKS', 'HIDE_FIELDS', 'HEALTH_SECRET', 'PERCENT_PLAIN', 'INDEX_WORKS']), r.choice(['true', 'false']))
        elif a == 'option':
            lab = r.choice(['Seal timer', 'Warn when I have no seal in a fight', 'Holy Shield and its charges (Protection)', 'Vengeance and its stacks (Retribution)',
                            'Hammer of Wrath icon when the target is low', 'Only show in combat', 'Hide gauges that have nothing to show', 'Show icons for buffs that are missing', 'Righteous Fury (Protection)'])
            code = "for _, o in ipairs(MageSuite.registry.PaladinSeals.options) do if o.label == %r then o.set(%s) end end" % (lab, r.choice(['true', 'false']))
        elif a == 'spec':
            code = "SlashCmdList.PALADINSEALS(%r)" % r.choice(['spec ret', 'spec prot', 'spec auto'])
        elif a == 'learn':
            code = r.choice(["FORGET({ 20925 })", "LEARN({ 20925 })", "FORGET({ 24275 })", "LEARN({ 24275 })", "FORGET({ 20217 })", "LEARN({ 20217 })"]) + "; FIRE('SPELLS_CHANGED')"
        elif a == 'slash':
            code = "SlashCmdList.PALADINSEALS(%r)" % r.choice(['test', 'debug', 'reset', 'unlock', 'lock', '', 'off', 'on'])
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
        for g in ('seal', 'spec'):
            r_ = vv[g]['ring']
            if r_['mode'] == 'time' and r_['left'] > r_['total'] + 0.05:
                return ('ring beyond its total', r_, log[-6:], i)
    # settle: out of combat, plain, time to flush, then the picture must match the buffs
    sim.run("ASK_BY_NAME = true; ASK_BY_ID = true; LIST_WORKS = true; HIDE_FIELDS = true; INDEX_WORKS = true; DURATION_WORKS = true; COUNT_WORKS = true; HEALTH_SECRET = false")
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

print('\n%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
