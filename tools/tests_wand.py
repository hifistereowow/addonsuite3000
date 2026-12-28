"""Checks for Mage Wand (Wand Right-Click): the wand binding as before, and the camera help that keeps the right-mouse-drag
camera turn working when the press started on a monster.  The game is simulated: a right button, a cursor, mouse look and the
state driver.  Run: python3 tools/tests_wand.py   (prints PASS / FAIL lines and ALL OK at the end)."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wowsim import Sim, ROOT

WAND = os.environ.get('WAND_LUA', ROOT + '/MageWand/MageWand.lua')   # (a changed copy of the addon file can be tested instead)

STUBS = r"""
IN_COMBAT = false
function InCombatLockdown() return IN_COMBAT end
SAID = {}
function print(...)
  local t = {}
  for i = 1, select('#', ...) do t[#t + 1] = tostring((select(i, ...))) end
  SAID[#SAID + 1] = table.concat(t, ' ')
end
DRIVERS = {}
function RegisterStateDriver(f, name, cond) DRIVERS[name] = cond end
function UnregisterStateDriver(f, name) DRIVERS[name] = nil end
getmetatable(UIParent).__index.Execute = function(self, code) EXEC = code end
WorldFrame = CreateFrame("Frame", "WorldFrame")

-- the mouse: the right button, the cursor (a cursor that mouse look has hidden stays where it was) and mouse look
MOUSE = false
CUR = { 500, 400 }
LMB = false
function IsMouseButtonDown(b) if b == 'RightButton' then return MOUSE end; if b == 'LeftButton' then return LMB end; return false end
function GetCursorPosition() return CUR[1], CUR[2] end
LOOK = false
LOG = {}
START_WORKS = true
function IsMouselooking() return LOOK end
function MouselookStart() LOG[#LOG + 1] = 'start'; if START_WORKS then LOOK = true end end
function MouselookStop() LOG[#LOG + 1] = 'stop'; LOOK = false end

function CAM() for _, f in ipairs(ALL) do if f._scripts and f._scripts.OnUpdate then return f end end end
function TICK(n) local f = CAM(); for _ = 1, n or 1 do if f:IsShown() then f._scripts.OnUpdate(f, 0.016) end end end
-- ours: the wand took the press (the click reaches MageWandButton). native: the game starts its own camera turn
function PRESS(ours, native)
  MOUSE = true
  if ours then MageWandButton:Fire('PostClick', 'LeftButton', true) elseif native then LOOK = true end
end
function MOVE(dx, dy) if not LOOK then CUR[1] = CUR[1] + dx; CUR[2] = CUR[2] + dy end end
function JUMP(dx, dy) CUR[1] = CUR[1] + dx; CUR[2] = CUR[2] + dy end
function RELEASE(ours, native)
  MOUSE = false
  if ours then MageWandButton:Fire('PostClick', 'LeftButton', false) end
  if native then LOOK = false end
end
function EVENT(name) for _, f in ipairs(ALL) do if f._scripts and f._scripts.OnEvent then f:Fire('OnEvent', name) end end end
function LASTSAID() return SAID[#SAID] end
"""

ok = True
count = [0, 0]


def check(name, cond, extra=''):
    global ok
    count[0 if cond else 1] += 1
    print(('PASS ' if cond else 'FAIL ') + name + (' ' + str(extra) if extra and not cond else ''))
    ok &= bool(cond)
    return cond


def new(db='', pre='', login=True):
    sim = Sim(bundle='9.9.9')
    sim.run(STUBS)
    if pre:
        sim.run(pre)
    sim.run("MageWandDB = %s" % (('{ %s }' % db) if db is not None else 'nil'))
    n0 = int(sim.run("return #ALL"))
    sim.run("N0 = %d" % n0)
    sim.load(WAND)
    if login:
        sim.run("for i = N0 + 1, #ALL do local f = ALL[i]; if f._scripts and f._scripts.OnEvent then f:Fire('OnEvent', 'PLAYER_LOGIN') end end")
    return sim


def log(sim):
    return [str(x) for x in sim.run("return LOG").values()]


def clear(sim):
    sim.run("LOG = {}; SAID = {}")


def slash(sim, msg):
    sim.run("SlashCmdList.MAGEWAND(%r)" % msg.replace("'", ""))


def said(sim):
    return [str(x) for x in sim.run("return SAID").values()]


def cam_shown(sim):
    return bool(sim.run("return CAM():IsShown()"))


# ------------------------------------------------------------------ the wand, as before
sim = new()
check('the state driver watches the hostile monster under the mouse', sim.run("return DRIVERS.wand") == '[@mouseover,harm,nodead] on; off')
check('the macro targets, then casts the wand', sim.run("return MageWandButton._attr.macrotext") == '/target [@mouseover,harm,nodead]\n/cast !Shoot')
check('the key is the right mouse button', sim.run("return MageWandDriver._attr.bindkey") == 'BUTTON2')
check('the state snippet binds and unbinds the button', 'SetBindingClick(true' in sim.run("return MageWandDriver._attr['_onstate-wand']"))
check('the camera help is on after login', cam_shown(sim))
check('one PostClick hook on the wand button', int(sim.run("return #MageWandButton._hooks.PostClick")) == 1)
check('the saved settings were created', bool(sim.run("return type(MageWandDB) == 'table'")))
sim2 = new(db="target = false, modifier = 'shift'")
check('"Also target" off: one cast line without /target', sim2.run("return MageWandButton._attr.macrotext") == '/cast [@mouseover,harm,nodead] !Shoot')
check('modifier shift: the key is SHIFT-BUTTON2', sim2.run("return MageWandDriver._attr.bindkey") == 'SHIFT-BUTTON2')

# ------------------------------------------------------------------ a plain click never starts mouse look
sim = new()
sim.run("PRESS(true); TICK(); MOVE(2, 1); TICK(); RELEASE(true); TICK(2)")
check('plain click on a monster: mouse look is never touched', log(sim) == [], log(sim))
sim.run("PRESS(true); RELEASE(true); TICK(3)")
check('a tap that ends before the next frame: nothing happens', log(sim) == [] and not sim.run("return LOOK"), log(sim))
sim.run("PRESS(true); MOVE(4, 4); TICK(2)")
check('5.7 pixels of movement is still a click', log(sim) == [], log(sim))
sim.run("MOVE(1, 1); TICK()")
check('7 pixels: the camera follows', log(sim) == ['start'] and bool(sim.run("return LOOK")), log(sim))
sim.run("RELEASE(true); TICK()")
check('... and is handed back when the button goes up', log(sim) == ['start', 'stop'] and not sim.run("return LOOK"), log(sim))

# ------------------------------------------------------------------ a drag that starts on a monster
sim = new()
sim.run("PRESS(true); TICK(); MOVE(3, 0); TICK()")
check('3 pixels: not yet', log(sim) == [], log(sim))
sim.run("MOVE(4, 0); TICK()")
check('7 pixels: mouse look starts once', log(sim) == ['start'] and bool(sim.run("return LOOK")), log(sim))
sim.run("MOVE(30, 10); TICK(5); JUMP(80, 40); TICK(5)")
check('further movement does not start it again', log(sim) == ['start'], log(sim))
sim.run("RELEASE(true); TICK()")
check('release: mouse look stops once', log(sim) == ['start', 'stop'] and not sim.run("return LOOK"), log(sim))
sim.run("TICK(5)")
check('nothing more happens after the release', log(sim) == ['start', 'stop'], log(sim))
sim.run("PRESS(true); TICK(); MOVE(10, 0); TICK(); RELEASE(true); TICK()")
check('the next drag works the same way', log(sim) == ['start', 'stop', 'start', 'stop'], log(sim))

sim = new()
sim.run("PRESS(true); MOVE(10, 0); TICK()")
sim.run("MageWandButton:Fire('PostClick', 'LeftButton', false)")
sim.run("TICK(3)")
check('an "up" from the binding changing mid-drag does not end the drag', log(sim) == ['start'] and bool(sim.run("return LOOK")), log(sim))
sim.run("RELEASE(false); TICK()")
check('the real release (button up) does', log(sim) == ['start', 'stop'], log(sim))

sim = new()
sim.run("MOUSE = true; TICK(); MageWandButton:Fire('PostClick', 'LeftButton', true); MOVE(10, 0); TICK()")
check('the frame sees the press before the click arrives: still works', log(sim) == ['start'], log(sim))
sim.run("RELEASE(true); TICK()")

sim = new(db="modifier = 'shift'")
sim.run("MOUSE = true; TICK(); MageWandButton:Fire('PostClick', 'LeftButton', true); MOVE(10, 0); TICK()")
check('with a modifier key the drag works as well', log(sim) == ['start'], log(sim))
sim.run("RELEASE(true); TICK()")
check('... and ends', log(sim) == ['start', 'stop'], log(sim))

sim = new()
sim.run("LOOK = true; PRESS(true); JUMP(40, 0); TICK(3); RELEASE(true); TICK()")
check('mouse look already on (another addon): left alone, start and stop', log(sim) == [], log(sim))
sim.run("LOOK = false")

# a hold that the wand did not take and that is no camera turn (for example over a window) is not touched
sim = new()
sim.run("PRESS(false, false); MOVE(30, 0); TICK(3); RELEASE(false)")
sim.run("TICK()")
check('a press the wand did not take is not turned into a camera drag', log(sim) == [], log(sim))

# ------------------------------------------------------------------ camera help off
sim = new(db="camera = false")
check('camera = false: the watcher is off', not cam_shown(sim))
sim.run("PRESS(true); MOVE(20, 0); TICK(3); RELEASE(true); TICK()")
check('camera off: the old behaviour, no mouse look', log(sim) == [], log(sim))
slash(sim, 'camera on')
check('/mw camera on: the watcher is on', cam_shown(sim))
check('... the status line says so', 'camera follows a drag: yes' in said(sim)[-1], said(sim)[-1])
sim.run("PRESS(true); MOVE(20, 0); TICK(); RELEASE(true); TICK()")
check('... and the drag works', log(sim) == ['start', 'stop'], log(sim))
clear(sim)
sim.run("PRESS(true); MOVE(20, 0); TICK()")
slash(sim, 'camera off')
check('/mw camera off in the middle of a drag hands the camera back', log(sim) == ['start', 'stop'] and not sim.run("return LOOK"), log(sim))
check('... the watcher is off, the status line says no', not cam_shown(sim) and 'camera follows a drag: no' in said(sim)[-1], said(sim)[-1])
sim.run("TICK(3); RELEASE(true)")
check('... and nothing starts again', log(sim) == ['start', 'stop'], log(sim))

# ------------------------------------------------------------------ the game's own camera turn, the wand takes the button in the middle
sim = new()
sim.run("PRESS(false, true); TICK(3); RELEASE(false, true); TICK()")
check('a normal camera turn is left alone', log(sim) == [], log(sim))

sim.run("PRESS(false, true); TICK()")
sim.run("MageWandDriver:SetAttribute('state-wand', 'on'); TICK(); LOOK = false; TICK()")
check('the game drops its camera turn when a monster comes under the cursor: one frame of waiting', log(sim) == [], log(sim))
sim.run("TICK()")
check('... then the camera help carries on', log(sim) == ['start'] and bool(sim.run("return LOOK")), log(sim))
sim.run("TICK(4)")
check('... once', log(sim) == ['start'], log(sim))
sim.run("RELEASE(false, false); TICK()")
check('... and stops at the release', log(sim) == ['start', 'stop'] and not sim.run("return LOOK"), log(sim))
sim.run("MageWandDriver:SetAttribute('state-wand', 'off')")

clear(sim)
sim.run("PRESS(false, true); TICK(); MageWandDriver:SetAttribute('state-wand', 'on'); TICK(3)")
sim.run("RELEASE(false, true); TICK(); MageWandDriver:SetAttribute('state-wand', 'off')")
check('a monster comes under the cursor but the camera turn goes on: nothing to do', log(sim) == [], log(sim))

sim.run("PRESS(false, true); TICK(2); LOOK = false; TICK(4); RELEASE(false, false); TICK()")
check('the game ends its turn for another reason (no monster): not restarted', log(sim) == [], log(sim))

sim.run("PRESS(false, true); TICK(); MageWandDriver:SetAttribute('state-wand', 'on'); TICK(); LOOK = false; MOUSE = false; TICK(4)")
check('the button goes up in the same frame the game ends its turn: no restart', log(sim) == [], log(sim))
sim.run("MageWandDriver:SetAttribute('state-wand', 'off')")

sim = new(db="modifier = 'shift'")
sim.run("PRESS(false, true); TICK(); MageWandDriver:SetAttribute('state-wand', 'on'); TICK(); LOOK = false; TICK(5); RELEASE(false, false); TICK()")
check('with a modifier key a normal right-button turn is never touched', log(sim) == [], log(sim))

# the game did not end its own camera turn at the release (the wand took the button in the middle of it)
sim = new()
sim.run("PRESS(false, true); TICK(); MageWandDriver:SetAttribute('state-wand', 'on'); TICK(2); MOUSE = false; TICK()")
check('camera turn left on by the game after the release: not touched at once', log(sim) == [] and bool(sim.run("return LOOK")), log(sim))
sim.run("TICK(3)")
check('... cleared a few frames later, so the camera is not stuck to the mouse', log(sim) == ['stop'] and not sim.run("return LOOK"), log(sim))
sim.run("TICK(5); MageWandDriver:SetAttribute('state-wand', 'off')")
check('... only once', log(sim) == ['stop'], log(sim))

sim = new()
sim.run("PRESS(false, true); TICK(); MageWandDriver:SetAttribute('state-wand', 'on'); TICK(2); RELEASE(false, true); TICK(6)")
check('the game ended its turn itself: nothing to clear', log(sim) == [], log(sim))

sim = new()
sim.run("PRESS(false, true); TICK(2); RELEASE(false, false); TICK(6)")
check('no monster came under the cursor: a leftover is not our business', log(sim) == [], log(sim))

sim = new()
sim.run("LOOK = true; TICK(2); PRESS(false, false); TICK(); MageWandDriver:SetAttribute('state-wand', 'on'); TICK(2); RELEASE(false, false); TICK(6)")
check('mouse look was on before the press (another addon): left alone', log(sim) == [] and bool(sim.run("return LOOK")), log(sim))
sim.run("LOOK = false")

sim = new()
sim.run("PRESS(false, true); TICK(); MageWandDriver:SetAttribute('state-wand', 'on'); TICK(2); MOUSE = false; LMB = true; TICK(6)")
check('the left button is still down (camera drag with it): left alone', log(sim) == [], log(sim))
sim.run("LMB = false; LOOK = false")

sim = new()
sim.run("PRESS(false, true); TICK(); MageWandDriver:SetAttribute('state-wand', 'on'); TICK(2); MOUSE = false; TICK(); MOUSE = true; TICK(5); MOUSE = false; TICK(6)")
check('a new press before the clearing cancels it (the new hold had no monster change)', log(sim) == [], log(sim))

sim = new()
sim.run("PRESS(false, true); TICK(); MageWandDriver:SetAttribute('state-wand', 'on'); TICK(2); MOUSE = false; TICK(); EVENT('PLAYER_LEAVING_WORLD'); TICK(6)")
check('leaving the world cancels the clearing', log(sim) == [], log(sim))

# /mw debug on: the camera help tells what it does
sim = new()
sim.run("PRESS(true); MOVE(10, 0); TICK(2); RELEASE(true); TICK()")
check('debug off: the camera help is silent', said(sim) == [], said(sim))
slash(sim, 'debug on')
check('/mw debug on says so and is not saved', any('camera messages on' in x for x in said(sim)) and sim.run("return MageWandDB.debug") is None, said(sim))
clear(sim)
sim.run("PRESS(true); TICK(); MOVE(10, 0); TICK(2); RELEASE(true); TICK()")
lines = [re.sub(r'\|cff[0-9a-f]{6}|\|r', '', x) for x in said(sim)]
check('a drag on a monster is told step by step', len(lines) == 4 and 'taken by the wand' in lines[0] and 'starting mouse look (try 1, drag on a monster)' in lines[1]
      and lines[2].endswith('mouse look is on') and 'mouse look stopped' in lines[3], lines)
clear(sim)
sim.run("PRESS(false, true); TICK(); MageWandDriver:SetAttribute('state-wand', 'on'); TICK(); LOOK = false; TICK(3); RELEASE(false, false); TICK(); MageWandDriver:SetAttribute('state-wand', 'off')")
lines = [re.sub(r'\|cff[0-9a-f]{6}|\|r', '', x) for x in said(sim)]
check('a camera turn that a monster interrupts is told', any('normal turn' in x for x in lines) and any('a monster came under the cursor' in x for x in lines)
      and any('the game dropped its turn' in x for x in lines) and any('mouse look stopped' in x for x in lines), lines)
clear(sim)
sim.run("PRESS(false, true); TICK(); MageWandDriver:SetAttribute('state-wand', 'on'); TICK(2); MOUSE = false; TICK(5); MageWandDriver:SetAttribute('state-wand', 'off')")
lines = [re.sub(r'\|cff[0-9a-f]{6}|\|r', '', x) for x in said(sim)]
check('a leftover mouse look that is cleared is told', any('left mouse look on after the release: cleared' in x for x in lines), lines)
slash(sim, 'debug off')
clear(sim)
sim.run("PRESS(true); MOVE(10, 0); TICK(2); RELEASE(true); TICK()")
check('/mw debug off: silent again', said(sim) == [], said(sim))
slash(sim, '')
check('the help line lists /mw debug', any('/mw debug on|off' in x for x in said(sim)), said(sim))

# ------------------------------------------------------------------ safety
sim = new()
sim.run("START_WORKS = false; PRESS(true); MOVE(10, 0); TICK(7)")
check('the game does not follow: three tries, then the camera help gives up', log(sim) == ['start', 'start', 'start', 'stop'], log(sim))
check('... says so once in the chat', sum('could not start mouse look' in s for s in said(sim)) == 1, said(sim))
check('... and switches itself off', not cam_shown(sim))
sim.run("TICK(5)")
check('... without repeating the message', sum('could not start mouse look' in s for s in said(sim)) == 1)
sim.run("RELEASE(true); TICK(); START_WORKS = true; PRESS(true); MOVE(20, 0); TICK(3); RELEASE(true); TICK()")
check('later drags are left alone', log(sim) == ['start', 'start', 'start', 'stop'], log(sim))
slash(sim, 'camera')
check('the status line shows the failure', 'failed' in said(sim)[-2] or 'failed' in said(sim)[-1], said(sim)[-2:])
clear(sim)
slash(sim, 'camera on')
check('/mw camera on tries again', cam_shown(sim))
sim.run("PRESS(true); MOVE(20, 0); TICK(); RELEASE(true); TICK()")
check('... and now it works', log(sim) == ['start', 'stop'], log(sim))

sim = new()
sim.run("PRESS(true); MOVE(10, 0); TICK(); IsMouselooking = function() error('boom') end; TICK()")
check('an error in the watcher stops mouse look and the watcher', log(sim) == ['start', 'stop'] and not cam_shown(sim), log(sim))
sim.run("TICK(3)")
check('... and is not repeated', log(sim) == ['start', 'stop'], log(sim))
check('... the chat shows the error once', sum('stopped after an error' in x and 'boom' in x for x in said(sim)) == 1, said(sim))

sim = new()
sim.run("PRESS(true); MOVE(10, 0); TICK(); EVENT('PLAYER_LEAVING_WORLD')")
check('leaving the world hands the camera back', log(sim) == ['start', 'stop'] and not sim.run("return LOOK"), log(sim))
sim.run("TICK(3)")
check('... and the held button does not start it again', log(sim) == ['start', 'stop'], log(sim))
sim.run("RELEASE(true); TICK(); PRESS(true); MOVE(10, 0); TICK(); RELEASE(true); TICK()")
check('... the next drag works', log(sim) == ['start', 'stop', 'start', 'stop'], log(sim))

sim = new(pre="IsMouselooking = nil")
check('no IsMouselooking in the game: the watcher stays off', not cam_shown(sim))
sim.run("PRESS(true); MOVE(20, 0); TICK(3); RELEASE(true); TICK()")
check('... and nothing breaks', log(sim) == [], log(sim))

# ------------------------------------------------------------------ on / off, combat
sim = new()
slash(sim, 'off')
check('/mw off: no state driver and no watcher', sim.run("return DRIVERS.wand") is None and not cam_shown(sim))
sim.run("PRESS(true); MOVE(20, 0); TICK(3); RELEASE(true); TICK()")
check('... no mouse look', log(sim) == [], log(sim))
slash(sim, 'on')
check('/mw on: both are back', sim.run("return DRIVERS.wand") == '[@mouseover,harm,nodead] on; off' and cam_shown(sim))

sim = new()
sim.run("IN_COMBAT = true")
slash(sim, 'camera off')
check('in combat: the camera switch applies at once (nothing secure changes)', not cam_shown(sim) and not any('in combat' in s for s in said(sim)), said(sim))
slash(sim, 'camera on')
slash(sim, 'mod shift')
check('in combat: a modifier change waits', any('in combat' in s for s in said(sim)) and sim.run("return MageWandDriver._attr.bindkey") == 'BUTTON2')
sim.run("IN_COMBAT = false; EVENT('PLAYER_REGEN_ENABLED')")
check('... and applies when combat ends', sim.run("return MageWandDriver._attr.bindkey") == 'SHIFT-BUTTON2' and cam_shown(sim))

sim = new()
sim.run("IN_COMBAT = true")
sim.run("PRESS(true); MOVE(10, 0); TICK(); RELEASE(true); TICK()")
check('works in combat too', log(sim) == ['start', 'stop'], log(sim))

# ------------------------------------------------------------------ the release over the world frame
sim = new()
check('one OnMouseUp hook on the world frame', int(sim.run("return #WorldFrame._hooks.OnMouseUp")) == 1)
sim.run("PRESS(true); MOVE(10, 0); TICK()")
sim.run("WorldFrame:Fire('OnMouseUp', 'LeftButton')")
check('a left button release over the world changes nothing', log(sim) == ['start'] and bool(sim.run("return LOOK")), log(sim))
sim.run("WorldFrame:Fire('OnMouseUp', 'RightButton')")
check('the right button release ends the drag at once (before the next frame)', log(sim) == ['start', 'stop'] and not sim.run("return LOOK"), log(sim))
sim.run("RELEASE(true); TICK(3)")
check('... and the watcher does not stop it a second time', log(sim) == ['start', 'stop'], log(sim))
sim.run("PRESS(true); TICK(); WorldFrame:Fire('OnMouseUp', 'RightButton'); RELEASE(true); TICK()")
check('a click (no drag) is left alone by the release hook', log(sim) == ['start', 'stop'], log(sim))
sim.run("PRESS(false, true); TICK(2); WorldFrame:Fire('OnMouseUp', 'RightButton'); RELEASE(false, true); TICK()")
check('the game\'s own camera turn is left alone by the release hook', log(sim) == ['start', 'stop'], log(sim))
sim = new(pre="WorldFrame = nil")
check('no world frame: the addon still loads and works', cam_shown(sim))
sim.run("PRESS(true); MOVE(10, 0); TICK(); RELEASE(true); TICK()")
check('... drags work through the watcher alone', log(sim) == ['start', 'stop'], log(sim))

# ------------------------------------------------------------------ the page in Addon Suite 3000
sim = new(pre="SUITE = {}; MageSuite = { Register = function(name, def) SUITE[name] = def end }")
page = sim.run("return SUITE.MageWand")
check('the suite page is registered', page is not None)
opts = [dict(o.items()) for o in page['options'].values()]
labels = [o.get('label') for o in opts]
check('the page has the camera switch', 'Camera follows a drag' in labels, labels)
tog = [o for o in opts if o.get('label') == 'Camera follows a drag'][0]
check('... on by default', bool(tog['get']()))
tog['set'](False)
check('... off: saved, the watcher stops', sim.run("return MageWandDB.camera") is False and not cam_shown(sim))
check('... get reflects it', not tog['get']())
tog['set'](True)
check('... on again', sim.run("return MageWandDB.camera") is True and cam_shown(sim))
note = [o for o in opts if o.get('type') == 'text'][0]['label']
check('the note explains the drag and the modifier key', 'drag' in note and 'modifier' in note and 'drag does not turn' not in note, note)
# the ON/OFF switch of the page (and with it the status dot of the suite list): on while the wand is on, off after /mw off
sw = page['switch']
check('the page has an ON/OFF switch (get and set)', sw is not None and sw['get'] is not None and sw['set'] is not None)
check('... no "Enabled" box left in the options (the switch replaces it)', 'Enabled' not in labels, labels)
check('... on by default', sw['get']() is True)
sim.run("SlashCmdList.MAGEWAND('off')")
check('... /mw off: the switch reads off', sw['get']() is False)
sim.run("SlashCmdList.MAGEWAND('on')")
check('... /mw on: on again', sw['get']() is True)
sw['set'](False)
check('... pressing OFF on the page: saved and the right click is released',
      sim.run("return MageWandDB.enabled") is False and sw['get']() is False and sim.run("return DRIVERS.wand") is None)
sw['set'](True)
check('... pressing ON: back, the right click is taken over again', sim.run("return MageWandDB.enabled") is True and sw['get']() is True and sim.run("return DRIVERS.wand") is not None)
check('... the page states what off means', 'right click works as the game does it' in sw['help'], sw['help'])
sim.run("IN_COMBAT = true")
sw['set'](False)
check('... in combat the change waits and the page says so', sw['note']() is not None and 'combat' in sw['note'](), sw['note']())
sim.run("IN_COMBAT = false; EVENT('PLAYER_REGEN_ENABLED')")
check('... after combat it is applied and the remark is gone', sw['note']() is None and sw['get']() is False)
sw['set'](True)
cmds = [str(c) for c in page['commands'].values()]
check('the commands list has /mw camera and /mw target', '/mw camera on|off' in cmds and '/mw target on|off' in cmds, cmds)
check('... and /mw debug', any(c.startswith('/mw debug on|off') for c in cmds), cmds)

# ------------------------------------------------------------------ which classes get the wand
# (the wand is for every class that can use one: mage, priest, warlock. Any other class: the file loads nothing at all)
def as_class(cls, suite=True):
    """A fresh game with a character of this class (None: the game gives no class); the addon file is loaded, then the login event fires."""
    sim = Sim(bundle='9.9.9')
    sim.run(STUBS)
    sim.run("PLAYER_CLASS = %s" % (("'%s'" % cls) if cls else 'nil'))
    if suite:
        sim.run("SUITE = {}; MageSuite = { Register = function(name, def) SUITE[name] = def end }")
    sim.run("N0 = #ALL")
    sim.load(WAND)
    sim.run("for i = N0 + 1, #ALL do local f = ALL[i]; if f._scripts and f._scripts.OnEvent then f:Fire('OnEvent', 'PLAYER_LOGIN') end end")
    return sim


src = open(WAND, encoding='utf-8').read()
gate = re.search(r'WAND_CLASSES\s*=\s*\{([^}]*)\}', src)
names = sorted(re.findall(r'([A-Z]+)\s*=\s*true', gate.group(1))) if gate else []
check('the class list in the file is exactly mage, priest, warlock', names == ['MAGE', 'PRIEST', 'WARLOCK'], names)
check('... and no other class check is left in the file', len(re.findall(r'UnitClass', src)) == 1, re.findall(r'.*UnitClass.*', src))

for cls in ('MAGE', 'PRIEST', 'WARLOCK'):
    sim = as_class(cls)
    check('%s: the wand button and the state driver exist' % cls, bool(sim.run("return MageWandButton ~= nil and MageWandDriver ~= nil")))
    check('%s: the driver watches the hostile monster under the mouse' % cls, sim.run("return DRIVERS.wand") == '[@mouseover,harm,nodead] on; off')
    check('%s: the macro targets, then casts the wand' % cls, sim.run("return MageWandButton._attr.macrotext") == '/target [@mouseover,harm,nodead]\n/cast !Shoot')
    check('%s: the right mouse button is the key' % cls, sim.run("return MageWandDriver._attr.bindkey") == 'BUTTON2')
    check('%s: /mw works' % cls, bool(sim.run("return SlashCmdList.MAGEWAND ~= nil")))
    page = sim.run("return SUITE.MageWand")
    check('%s: the page is listed in Addon Suite 3000' % cls, page is not None and page['title'] == 'Wand Right-Click')
    check('%s: its switch is on, and off turns the right click back to the game' % cls,
          page['switch']['get']() is True and (page['switch']['set'](False) or True) and sim.run("return DRIVERS.wand") is None and page['switch']['get']() is False)
    page['switch']['set'](True)
    check('%s: ... and on takes it over again' % cls, sim.run("return DRIVERS.wand") is not None and page['switch']['get']() is True)
    check('%s: the page says who it is for' % cls, 'priest' in page['notes'] and 'warlock' in page['notes'] and 'mage' in page['notes'], page['notes'])
    sim.run("PRESS(true); TICK(); MOVE(10, 0); TICK(); RELEASE(true); TICK()")
    check('%s: a drag that starts on a monster still turns the camera' % cls, log(sim) == ['start', 'stop'], log(sim))
    check('%s: the settings are created' % cls, bool(sim.run("return type(MageWandDB) == 'table' and MageWandDB.enabled == true")))
    check('%s: nothing is printed at login' % cls, said(sim) == [], said(sim))

for cls in ('WARRIOR', 'ROGUE', 'HUNTER', 'DRUID', 'SHAMAN', 'PALADIN', None):
    tag = cls or 'no class yet'
    sim = as_class(cls)
    check('%s: no frame is created' % tag, int(sim.run("return #ALL")) == int(sim.run("return N0")))
    check('%s: no button, no driver, no saved settings, no suite hook' % tag,
          bool(sim.run("return MageWandButton == nil and MageWandDriver == nil and MageWandDB == nil and MageWand_RegisterSuite == nil")))
    check('%s: no /mw command' % tag, bool(sim.run("return SlashCmdList.MAGEWAND == nil and SLASH_MAGEWAND1 == nil")))
    check('%s: no state driver, nothing listed in Addon Suite 3000, nothing printed' % tag,
          sim.run("return DRIVERS.wand") is None and sim.run("return SUITE.MageWand") is None and said(sim) == [])

# ------------------------------------------------------------------ no stray globals, nothing left over
sim = Sim(bundle='9.9.9')
sim.run(STUBS)
sim.run("MageWandDB = nil")
sim.run("""
WRITES, READS = {}, {}
local allowed = { MageWandButton = 1, MageWandDriver = 1, MageWandDB = 1, MageWand_RegisterSuite = 1, SLASH_MAGEWAND1 = 1, N0 = 1, SRC = 1 }   -- (SRC: the loader of the simulation)
setmetatable(_G, { __newindex = function(t, k, v) if not allowed[k] then WRITES[#WRITES + 1] = tostring(k) end rawset(t, k, v) end,
                   __index = function(t, k) READS[#READS + 1] = tostring(k) end })
""")
sim.load(WAND)
sim.run("EVENT('PLAYER_LOGIN'); PRESS(true); MOVE(10, 0); TICK(2); RELEASE(true); TICK(); SlashCmdList.MAGEWAND(''); SlashCmdList.MAGEWAND('camera off')")
writes = [str(x) for x in sim.run("return WRITES").values()]
reads = sorted(set(str(x) for x in sim.run("return READS").values()))
check('the addon creates no global besides its own', writes == [], writes)
print('     (names read that the simulation does not define: %s)' % ', '.join(reads))
unexpected = [r for r in reads if r not in ('C_Spell', 'GetSpellInfo', 'MageSuite', 'C_AddOns', 'GetAddOnMetadata', 'MageWandDB')]   # (MageWandDB: the addon's own saved settings, empty before login)
check('... all of them are game functions that the addon tests for or the stubs lack on purpose', unexpected == [], unexpected)
miss = sim.missing()
check('no unknown widget methods called', not miss, miss)

print('\n%d checks passed, %d failed' % tuple(count))
print('ALL OK' if ok else 'SOME FAILED')
sys.exit(0 if ok else 1)
