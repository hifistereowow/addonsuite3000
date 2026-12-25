"""A small game for Camera Distance: settings (CVars) that can be reset, a camera that moves at the zoom speed, a clock you wind by hand,
and every situation the addon looks at (combat, mount, NPC window, teleport cast, fishing, swimming, indoors, city, AFK).

    sim = build()            # the suite plus the camera addon, logged in
    sim.run("RUN(2)")        # two seconds pass: frames update, timers run, the camera moves
Shared by tests_camera.py and mc_preview.py."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wowsim import *

BUNDLE = json.load(open(ROOT + '/versions.json'))['bundle']

WORLD = r'''
NOW = 1000
function GetTime() return NOW end
TIMERS, TSEQ = {}, 0
C_Timer.After = function(d, fn) TSEQ = TSEQ + 1; TIMERS[#TIMERS + 1] = { at = NOW + (d or 0), fn = fn, id = TSEQ } end
C_Timer.NewTicker = function(d, fn) local t = { cancelled = false }; function t:Cancel() self.cancelled = true end return t end
local function RunDue()
  while true do
    table.sort(TIMERS, function(a, b) if a.at ~= b.at then return a.at < b.at end return a.id < b.id end)
    local t = TIMERS[1]
    if not (t and t.at <= NOW) then return end
    table.remove(TIMERS, 1); t.fn()
  end
end

-- the game's settings
CV = { cameraDistanceMaxZoomFactor = "1.9", cameraZoomSpeed = "20", cameraYawMoveSpeed = "180", cameraPitchMoveSpeed = "90",
       test_cameraOverShoulder = "0", CameraKeepCharacterCentered = "1", cameraReduceUnexpectedMovement = "0", occludedSilhouettePlayer = "0" }
CVDEF = {}; for k, v in pairs(CV) do CVDEF[k] = v end
SETS = {}                         -- every SetCVar: { name, value }
SYNC_EVENTS = true                -- CVAR_UPDATE arrives before SetCVar returns (as it can in the game)
LIMIT_FACTOR = 2.6                -- the game does not take a bigger factor (keeps the old value without saying so)
SET_FAILS = false                 -- SetCVar does not work (as in some combat situations)
function GetCVar(n) return CV[n] end
function GetCVarDefault(n) return CVDEF[n] end
function SetCVar(n, v)
  if CV[n] == nil then return false end
  if SET_FAILS then return false end
  v = tostring(v)
  SETS[#SETS + 1] = { n, v }
  if n == "cameraDistanceMaxZoomFactor" and (tonumber(v) or 0) > LIMIT_FACTOR + 0.0001 then return true end
  CV[n] = v
  if SYNC_EVENTS then FIRE("CVAR_UPDATE", n, v) end
  return true
end
function GAME_SETS(n, v)                    -- the game (or another addon) changes a setting (the event may carry the name in any case)
  local real
  for k in pairs(CV) do if k:lower() == n:lower() then real = k end end
  CV[real or n] = tostring(v); FIRE("CVAR_UPDATE", n, tostring(v))
end
function NSETS(n) local c = 0; for _, s in ipairs(SETS) do if s[1] == n then c = c + 1 end end return c end

-- the camera
ZOOM, ZTARGET = 10, nil
ZCALLS = {}                       -- every CameraZoomIn / CameraZoomOut: { "in" | "out", yards, automated }
function MAXZ() return math.min(39, (tonumber(CV.cameraDistanceMaxZoomFactor) or 1.9) * 15) end
function GetCameraZoom() return ZOOM end
function CameraZoomOut(d, auto) ZCALLS[#ZCALLS + 1] = { "out", d, auto }; ZTARGET = math.min(MAXZ(), (ZTARGET or ZOOM) + d) end
function CameraZoomIn(d, auto) ZCALLS[#ZCALLS + 1] = { "in", d, auto }; ZTARGET = math.max(0, (ZTARGET or ZOOM) - d) end
function USER_SCROLL(to) ZOOM = to; ZTARGET = nil end         -- you turn the mouse wheel
SPIN = nil                        -- the camera turns: speed given to MoveViewRightStart, or nil
SPINS = {}
function MoveViewRightStart(s) SPIN = s; SPINS[#SPINS + 1] = "start " .. tostring(s) end
function MoveViewRightStop() SPIN = nil; SPINS[#SPINS + 1] = "stop" end

-- what the player is doing
W = { mounted = false, taxi = false, vehicle = false, swim = false, indoors = false, resting = false, combat = false, afk = false,
      inst = "none", cast = nil, channel = nil, npc = {} }
function IsMounted() return W.mounted end
function UnitOnTaxi() return W.taxi end
function UnitInVehicle() return W.vehicle end
function IsSwimming() return W.swim end
function IsIndoors() return W.indoors end
function IsResting() return W.resting end
function UnitAffectingCombat() return W.combat end
function UnitIsAFK() return W.afk end
function IsInInstance() return W.inst ~= "none", W.inst end
function UnitCastingInfo() if W.cast then return "Cast", "", 1, 0, 0, false, "c", false, W.cast end end
function UnitChannelInfo() if W.channel then return "Channel", "", 1, 0, 0, false, false, W.channel end end
C_PlayerInteractionManager = { IsInteractingWithNpcOfType = function(t) return W.npc[t] == true end }
SPELLNAME = { [7620] = "Fishing", [999999] = "Fishing" }
C_Spell = { GetSpellName = function(id) return SPELLNAME[id] end }
function OPEN_NPC(t) W.npc[t or 1] = true; FIRE("PLAYER_INTERACTION_MANAGER_FRAME_SHOW", t or 1) end
function CLOSE_NPC(t) W.npc[t or 1] = nil; FIRE("PLAYER_INTERACTION_MANAGER_FRAME_HIDE", t or 1) end
function FIGHT(on) W.combat = on; FIRE(on and "PLAYER_REGEN_DISABLED" or "PLAYER_REGEN_ENABLED") end

-- events go to the frames of the addon (not the suite)
function FIRE(e, ...)
  for i = LIB_N0 + 1, #ALL do local f = ALL[i]; if f._scripts and f._scripts.OnEvent then f:Fire("OnEvent", e, ...) end end
end

-- time passes: the camera moves at the zoom speed, frames run their OnUpdate, timers that are due run
function STEP(dt)
  NOW = NOW + dt
  if ZTARGET then
    local sp = tonumber(CV.cameraZoomSpeed) or 20
    local d = ZTARGET - ZOOM
    local m = sp * dt
    if math.abs(d) <= m then ZOOM = ZTARGET; ZTARGET = nil else ZOOM = ZOOM + (d > 0 and m or -m) end
  end
  for i = LIB_N0 + 1, #ALL do local f = ALL[i]; if f._scripts and f._scripts.OnUpdate then f._scripts.OnUpdate(f, dt) end end
  RunDue()
end
function RUN(seconds, dt)
  dt = dt or 0.05
  local n = math.floor(seconds / dt + 0.5)
  for _ = 1, n do STEP(dt) end
end

CHAT = {}
print = function(...) local t = {}; for i = 1, select("#", ...) do t[#t + 1] = tostring((select(i, ...))) end; CHAT[#CHAT + 1] = table.concat(t, " ") end
function ZNEAR(x, tol) return math.abs(ZOOM - x) <= (tol or 0.3) end
STANDARD_TEXT_FONT = "Fonts\\FRIZQT__.TTF"
'''


def build(style='firstclass', db='', saved='', login=True, extra='', ui=True):
    """the suite, the game world and Camera Distance. saved = the text of MageCameraDB (a table in Lua) from an earlier session."""
    sim = Sim(bundle=BUNDLE)
    sim.run("MageSuiteDB = { style = '%s'%s }" % (style, db))
    for f in ['Theme', 'ThemeFCData', 'ThemeFC', 'ChangelogData', 'MageSuite']:
        sim.load(ROOT + '/MageSuite/%s.lua' % f)
    sim.run("LIB_N0 = #ALL")
    sim.run(WORLD)
    if extra:
        sim.run(extra)
    sim.run("MageCameraDB = %s" % (saved or "nil"))
    sim.load(ROOT + '/MageCamera/MageCamera.lua')
    if ui:
        sim.load(ROOT + '/MageCamera/MageCameraUI.lua')
    if login:
        sim.run("FIRE('PLAYER_LOGIN'); FIRE('PLAYER_ENTERING_WORLD'); RUN(10)")      # (the start-up passes and the quiet time after zoning are over)
    return sim


def chat(sim):
    return list(sim.run("return CHAT").values())
