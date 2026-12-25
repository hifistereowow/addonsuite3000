-- Camera Distance (MageCamera): a longer camera, and a camera that moves by itself when you want it to.
--
--   * Maximum distance: the game's limit is a setting called cameraDistanceMaxZoomFactor (15 yards for every 1.0, from 1.0 to 2.6,
--     so 15 to 39 yards at most). This addon sets it, gives it back when you switch the addon off, and puts it back if the game
--     resets it (zoning, vehicles, cut scenes).
--   * Smart zoom: in the situations you choose (combat, mounted, talking to an NPC, a teleport cast, fishing, swimming, indoors,
--     in a city, AFK) the camera is pulled out or in to the distance you set, and goes back to where you had it afterwards.
--     "At least 30 yards" pulls it out when it is closer and leaves it when it is already farther; "at most 8 yards" works the other way.
--   * Peek key: hold it to look out to the maximum distance, let go to come back. Presets (close, standard, far, max) with keys.
--   * Feel: zoom speed, turn speeds, a shoulder offset and the silhouette behind walls, only when you change them.
--   * AFK: optionally turns the camera slowly around your character while you are away.
--
-- Nothing is hooked and nothing is written into the game's own tables. The camera moves with CameraZoomIn / CameraZoomOut and a
-- temporary zoom speed, which is given back at the end of every move (and repaired at the next login if the game crashed in between).
-- This file: settings, the game's camera settings, moving the camera, smart zoom. MageCameraUI.lua: the page in the suite and /mcam.

BINDING_HEADER_MAGECAMERA = "Camera Distance"
BINDING_NAME_MAGECAMERA_PEEK = "Peek: hold to look out to the maximum distance"
BINDING_NAME_MAGECAMERA_PRESET_NEXT = "Farther distance preset"
BINDING_NAME_MAGECAMERA_PRESET_PREV = "Closer distance preset"
BINDING_NAME_MAGECAMERA_SMART = "Smart zoom on / off"

MageCamera = MageCamera or {}
local M = MageCamera

local PREFIX = "|cff69ccf0Camera Distance|r: "
local function say(m) print(PREFIX .. tostring(m)) end
M.say = say
local function IsSecret(v) return issecretvalue ~= nil and issecretvalue(v) end
local function Now() return GetTime and GetTime() or 0 end

---------------------------------------------------------------- the game's settings (CVars) this addon knows
local YARDS_PER_FACTOR = 15
local MIN_YARDS, MAX_YARDS = 15, 39                       -- the game stops at 2.6 x 15
local CV_MAX, CV_MAX_OLD = "cameraDistanceMaxZoomFactor", "cameraDistanceMax"
local CV_SPEED = "cameraZoomSpeed"
local CV_YAW, CV_PITCH = "cameraYawMoveSpeed", "cameraPitchMoveSpeed"
local CV_SHOULDER = "test_cameraOverShoulder"
local CV_CENTERED, CV_REDUCE = "CameraKeepCharacterCentered", "cameraReduceUnexpectedMovement"
local CV_SILHOUETTE = "occludedSilhouettePlayer"
M.CV = { max = CV_MAX, speed = CV_SPEED, yaw = CV_YAW, pitch = CV_PITCH, shoulder = CV_SHOULDER, silhouette = CV_SILHOUETTE }

M.PRESETS = { { "Close", 21 }, { "Standard", 28.5 }, { "Far", 34 }, { "Max", 39 } }
local PRESETS = M.PRESETS

---------------------------------------------------------------- saved data
local DEFAULTS = {
  enabled = true,
  maxYards = 39, preset = "Max",
  smart = false, respectManual = true, animTime = 0.7, returnDelay = 3,
  zoom = { combat = 30, mount = 25, npc = 0, tele = 0, swim = 0, fish = 0, indoor = 0, city = 0, afk = 0 },       -- yards, 0 = not used
  place = { dungeon = 0, raid = 0, pvp = 0 },                  -- combat distance in other places, 0 = as in the open world
  afkSpin = false, afkSpeed = 6,
  feel = {},                                                   -- zoomSpeed, yaw, pitch: only what you changed
  shoulder = 0,
  orig = {}, ours = {},                                        -- the game's own value of a setting before this addon changed it / what it set
}
local db
local anim = { active = false, token = 0 }               -- the camera move that is running (see "moving the camera")
M.anim = anim

local function Merge(dst, src)
  for k, v in pairs(src) do
    if type(v) == "table" then
      if type(dst[k]) ~= "table" then dst[k] = {} end
      Merge(dst[k], v)
    elseif dst[k] == nil then
      dst[k] = v
    end
  end
end

function M.DB() return db end

---------------------------------------------------------------- reading and writing the game's settings
local applying = false                                -- SetCVar can send CVAR_UPDATE before it returns
local function CVGet(name)
  local ok, v
  if C_CVar and C_CVar.GetCVar then ok, v = pcall(C_CVar.GetCVar, name) else ok, v = pcall(GetCVar, name) end
  if ok and not IsSecret(v) then return v end
end
local function CVSet(name, value)
  applying = true
  local ok, r
  if C_CVar and C_CVar.SetCVar then ok, r = pcall(C_CVar.SetCVar, name, value) else ok, r = pcall(SetCVar, name, value) end
  applying = false
  return ok and r ~= false
end
local function CVDefault(name)
  local ok, v = pcall((C_CVar and C_CVar.GetCVarDefault) or GetCVarDefault, name)
  if ok then return v end
end
local function Has(name) return CVGet(name) ~= nil end
M.Has = Has
M.GetCVar = CVGet

local function Same(a, b)
  if a == nil or b == nil then return a == b end
  local x, y = tonumber(a), tonumber(b)
  if x and y then return math.abs(x - y) < 0.0051 end
  return tostring(a) == tostring(b)
end
local function Num(x) return tostring(math.floor(x * 1000 + 0.5) / 1000) end

-- what this addon wants the game's settings to be right now (name -> text)
local function Wanted()
  local w = {}
  if not (db and db.enabled) then return w end
  if Has(CV_MAX) then w[CV_MAX] = Num(db.maxYards / YARDS_PER_FACTOR)
  elseif Has(CV_MAX_OLD) then w[CV_MAX_OLD] = Num(db.maxYards) end
  local f = db.feel or {}
  if f.zoomSpeed then w[CV_SPEED] = Num(f.zoomSpeed) end
  if f.yaw then w[CV_YAW] = Num(f.yaw) end
  if f.pitch then w[CV_PITCH] = Num(f.pitch) end
  if (db.shoulder or 0) ~= 0 and Has(CV_SHOULDER) then
    w[CV_SHOULDER] = Num(db.shoulder)
    w[CV_CENTERED], w[CV_REDUCE] = "0", "0"            -- both switch the offset off
  end
  if db.silhouette ~= nil then w[CV_SILHOUETTE] = db.silhouette and "1" or "0" end
  return w
end

local wanted, lowered = {}, {}                        -- the last Wanted(), and its names in lower case (the game sends them in any case)
local refused = {}                                    -- name -> { want, got }: the game did not take the value
local retry = false                                   -- a change did not go through (combat?): try again when it ends

-- give one setting back: only when it still has the value this addon set (somebody else's change is left alone)
local function Restore(name)
  local orig, ours = db.orig[name], db.ours[name]
  if orig == nil then db.ours[name] = nil return true end
  local cur = CVGet(name)
  if cur ~= nil and ours ~= nil and Same(cur, ours) and not Same(cur, orig) then
    if not CVSet(name, orig) then return false end
  end
  db.orig[name], db.ours[name] = nil, nil
  return true
end

function M.Apply(why)
  if not db then return end
  wanted = Wanted()
  lowered = {}
  for n in pairs(wanted) do lowered[n:lower()] = n end
  for name in pairs(db.orig) do
    if wanted[name] == nil and not Restore(name) then retry = true end
  end
  for name, val in pairs(wanted) do
    local cur = CVGet(name)
    if cur ~= nil and not (name == CV_SPEED and anim.active) then       -- (a move in progress uses the zoom speed for itself)
      if db.orig[name] == nil then db.orig[name] = cur end
      if Same(cur, val) then
        db.ours[name] = val; refused[name] = nil
      elseif refused[name] and Same(refused[name].got, cur) and refused[name].want == val then
        -- the game took no notice of this value before and still holds the same one: no use to try again
      elseif CVSet(name, val) then
        db.ours[name] = val
        local back = CVGet(name)
        if Same(back, val) then refused[name] = nil else refused[name] = { want = val, got = back } end
      else
        retry = true
      end
    end
  end
end

-- at login: what this addon set last time but is not there any more was changed by somebody else, so it is not ours to give back
local function Reconcile()
  for name, ours in pairs(db.ours) do
    local cur = CVGet(name)
    if cur == nil or not Same(cur, ours) then db.orig[name], db.ours[name] = nil, nil end
  end
  for name in pairs(db.orig) do if db.ours[name] == nil then db.orig[name] = nil end end
end

---------------------------------------------------------------- the game resets settings: put ours back (not in a fight with another addon)
local guard = { stamps = {}, pausedUntil = 0, told = false }
local function OnCVar(name, value)
  if applying or not db or not db.enabled or type(name) ~= "string" then return end
  local key = lowered[name:lower()]
  if not key then return end
  if key == CV_SPEED and anim.active then return end
  if wanted[key] == nil or Same(value, wanted[key]) then return end
  if refused[key] and Same(refused[key].got, value) then return end
  local now = Now()
  if now < guard.pausedUntil then return end
  local s = guard.stamps
  for i = #s, 1, -1 do if now - s[i] > 10 then table.remove(s, i) end end
  s[#s + 1] = now
  if #s >= 5 then                                       -- something keeps changing it back: leave it alone for a minute
    guard.pausedUntil, guard.stamps = now + 60, {}
    if not guard.told then
      guard.told = true
      say(("the game or another addon keeps changing %s. I leave it alone for a minute (/mcam status shows what is going on)."):format(key))
    end
    return
  end
  C_Timer.After(0, function() M.Apply("guard") end)
end

local startGen = 0
local function Passes()                                  -- the game and other addons set things late: look again a few times
  startGen = startGen + 1
  local g = startGen
  for _, t in ipairs({ 0, 0.5, 1.5, 4, 8 }) do
    C_Timer.After(t, function() if g == startGen then M.Apply("startup") end end)
  end
end

---------------------------------------------------------------- moving the camera
local animF = CreateFrame("Frame")

local function Zoom()
  local ok, z = pcall(GetCameraZoom)
  if ok and type(z) == "number" and not IsSecret(z) then return z end
end
M.Zoom = Zoom

local function MaxEff()                                  -- how far the game lets the camera go right now
  local f = tonumber(CVGet(CV_MAX))
  if f then return math.min(MAX_YARDS, f * YARDS_PER_FACTOR) end
  local y = tonumber(CVGet(CV_MAX_OLD))
  if y then return y end
  return (db and db.maxYards) or 28.5
end
M.MaxEff = MaxEff

local function Baseline()                                -- the zoom speed to give back
  if db.feel and db.feel.zoomSpeed then return Num(db.feel.zoomSpeed) end
  return CVGet(CV_SPEED)
end

local function GiveSpeedBack()
  local saved = anim.saved
  if saved == nil and db then saved = db.pendingSpeed end
  if saved == nil then return end
  if CVSet(CV_SPEED, saved) then anim.saved = nil; if db then db.pendingSpeed = nil end
  else retry = true end                                  -- (db.pendingSpeed stays: it is repaired later)
end

local StartMove                                           -- (below)
local function AnimStop(reason)
  animF:SetScript("OnUpdate", nil)
  local q = anim.queued
  anim.queued = nil
  if not anim.active then return end
  anim.active, anim.reason = false, reason
  GiveSpeedBack()
  if q and (reason == "reached" or reason == "stalled" or reason == "timeout") then StartMove(q[1], q[2]) end
end

local function AnimPoll()
  if not anim.active then animF:SetScript("OnUpdate", nil) return end
  local now, z = Now(), Zoom()
  if not z then AnimStop("error") return end
  if (anim.target - z) * anim.dir <= 0.15 then AnimStop("reached") return end                 -- there (or a little past)
  if (z - anim.start) * anim.dir < -1 then AnimStop("user") return end                          -- it went the other way: you scrolled
  if math.abs(z - anim.lastZ) > 0.02 then anim.lastZ, anim.lastMove = z, now
  elseif now - anim.lastMove > 0.5 then AnimStop("stalled") return end                          -- it does not move any more (at its limit)
  if now - anim.t0 > anim.timeout then AnimStop("timeout") end
end

-- move the camera to `target` yards in about `seconds`. Returns false when there is nothing to move.
-- A zoom the game is still carrying out counts from where the camera is heading, not from where it is: so a move that is asked for
-- while another one runs waits until that one is over.
function M.Move(target, seconds)
  if not (db and db.enabled) then return false end
  if anim.active then anim.queued = { target, seconds }; return true end
  return StartMove(target, seconds)
end

function StartMove(target, seconds)
  if not (db and db.enabled) then return false end
  local z = Zoom()
  if not z then return false end
  target = math.max(0, math.min(MaxEff(), target))
  local change = target - z
  if math.abs(change) < 0.15 then return false end
  seconds = math.max(seconds or 0, 0.05)
  anim.saved = Baseline()
  if anim.saved ~= nil then db.pendingSpeed = anim.saved end          -- (written down in case the game ends in the middle of a move)
  anim.active, anim.target, anim.start, anim.dir = true, target, z, change > 0 and 1 or -1
  anim.t0, anim.timeout, anim.lastZ, anim.lastMove = Now(), seconds + 1.2, z, Now()
  anim.token = anim.token + 1
  local tok = anim.token
  if anim.saved ~= nil then CVSet(CV_SPEED, Num(math.max(0.002778, math.min(50, math.abs(change) / seconds)))) end
  C_Timer.After(0, function()                                          -- the new speed counts from the next frame on
    if not (anim.active and anim.token == tok) then return end
    local z2 = Zoom() or z
    local d = target - z2
    if math.abs(d) < 0.1 then AnimStop("reached") return end
    if d > 0 then pcall(CameraZoomOut, d, true) else pcall(CameraZoomIn, -d, true) end
    animF:SetScript("OnUpdate", AnimPoll)
  end)
  return true
end

function M.StopMove() AnimStop("stopped") end

---------------------------------------------------------------- what is going on
local interact = {}                                       -- interaction type -> true while that window is open
local function NpcOpen()
  if next(interact) == nil then return false end
  local mgr = C_PlayerInteractionManager
  if mgr and mgr.IsInteractingWithNpcOfType then
    for t in pairs(interact) do
      local ok, v = pcall(mgr.IsInteractingWithNpcOfType, t)
      if ok and v == false then interact[t] = nil end          -- the window closed without a message
    end
  end
  return next(interact) ~= nil
end

local TELEPORTS = { [8690] = true, [3561] = true, [3562] = true, [3563] = true, [3565] = true, [3566] = true, [3567] = true, [556] = true, [18960] = true }
local FISHING = { [7620] = true, [7731] = true, [7732] = true, [18248] = true, [51294] = true, [131474] = true, [131490] = true }
local function SpellName(id)
  if C_Spell and C_Spell.GetSpellName then local ok, n = pcall(C_Spell.GetSpellName, id); if ok then return n end end
  if GetSpellInfo then local ok, n = pcall(GetSpellInfo, id); if ok then return n end end
end
local fishName
local function Casting()                                   -- spell numbers of what you cast and channel now (nil, nil when idle)
  local c, ch
  if UnitCastingInfo then local r = { pcall(UnitCastingInfo, "player") }; if r[1] then c = r[10] end end
  if UnitChannelInfo then local r = { pcall(UnitChannelInfo, "player") }; if r[1] then ch = r[9] end end
  if c ~= nil and IsSecret(c) then c = nil end
  if ch ~= nil and IsSecret(ch) then ch = nil end
  return c, ch
end

local function B(f, ...)                                   -- a game question, answered true or false (an error or a secret counts as no)
  if not f then return false end
  local ok, v = pcall(f, ...)
  if not ok or v == nil or IsSecret(v) then return false end
  return v and true or false
end

local function InCombat() return B(UnitAffectingCombat, "player") end
local DETECT = {
  afk = function() return B(UnitIsAFK, "player") end,
  combat = InCombat,
  tele = function() local c = Casting(); return c ~= nil and TELEPORTS[c] == true end,
  npc = NpcOpen,
  swim = function() return B(IsSwimming) end,
  mount = function() return B(IsMounted) or B(UnitOnTaxi, "player") or B(UnitInVehicle, "player") end,
  fish = function()
    local _, ch = Casting()
    if ch == nil then return false end
    if FISHING[ch] then return true end
    fishName = fishName or SpellName(7620)
    return fishName ~= nil and SpellName(ch) == fishName
  end,
  indoor = function() return B(IsIndoors) end,
  city = function() return B(IsResting) end,
}
M.Detect = DETECT

-- in order of importance; rule: floor = at least this far, ceil = at most this far, set = exactly this far
local SITUATIONS = {
  { key = "afk",    rule = "set",   label = "Away from the keyboard" },
  { key = "combat", rule = "floor", label = "In combat" },
  { key = "tele",   rule = "ceil",  label = "Casting a teleport or hearthstone" },
  { key = "npc",    rule = "ceil",  label = "Talking to an NPC" },
  { key = "swim",   rule = "ceil",  label = "Swimming" },
  { key = "mount",  rule = "floor", label = "Mounted, on a flight path, in a vehicle" },
  { key = "fish",   rule = "ceil",  label = "Fishing" },
  { key = "indoor", rule = "ceil",  label = "Indoors" },
  { key = "city",   rule = "ceil",  label = "In a city or inn" },
}
M.SITUATIONS = SITUATIONS
local RULE = {}
for _, s in ipairs(SITUATIONS) do RULE[s.key] = s.rule end
local ENTER = { indoor = 0.6, city = 0.6, swim = 0.6 }      -- seconds a situation must last before the camera follows (doors, shores, borders)
local HOLD = { npc = 0.4, afk = 0.5 }                       -- seconds the camera stays after it ended (combat: your own setting)

-- the distance a situation asks for (0 = not used)
function M.Value(key)
  if not db then return 0 end
  if key == "combat" then
    local typ
    if IsInInstance then local ok, _, t = pcall(IsInInstance); if ok then typ = t end end
    local o
    if typ == "party" or typ == "scenario" then o = db.place.dungeon
    elseif typ == "raid" then o = db.place.raid
    elseif typ == "pvp" or typ == "arena" then o = db.place.pvp end
    if o and o > 0 then return o end
  end
  return db.zoom[key] or 0
end

local function Hold(key)
  if key == "combat" then return db.returnDelay or 3 end
  return HOLD[key] or 1
end

---------------------------------------------------------------- smart zoom
local track = {}                                           -- key -> { since, on, last }
local cur, base, ep = nil, nil, { }                         -- the situation the camera follows, the zoom to go back to, this stay
local quietUntil = 0                                        -- after zoning: wait for the game to settle
local peek = { active = false }

local function Satisfied(rule, z, tgt)
  if rule == "floor" then return z >= tgt - 0.3 end
  if rule == "ceil" then return z <= tgt + 0.3 end
  return math.abs(z - tgt) <= 0.3
end

local function Target(key, from)
  local v, rule = M.Value(key), RULE[key]
  if rule == "floor" then return math.max(from, v) end
  if rule == "ceil" then return math.min(from, v) end
  return v
end

local function Present(s, now)                              -- is this situation here (after the waits)?
  local st = track[s.key]
  if not st then st = {}; track[s.key] = st end
  local d = M.Value(s.key) > 0 and DETECT[s.key]() or false
  if d then
    st.since = st.since or now
    if now - st.since >= (ENTER[s.key] or 0) then st.on, st.last = true, now end
  else
    st.since = nil
  end
  if st.on and not d and now - (st.last or 0) >= Hold(s.key) then st.on = false end
  return st.on and true or false
end

-- slowly turning around you while you are AFK
local spin = { on = false }
local function SpinWanted()
  if not (db.enabled and db.afkSpin) then return false end
  if not B(UnitIsAFK, "player") then return false end
  if InCombat() or B(IsMounted) or B(UnitOnTaxi, "player") then return false end
  local c, ch = Casting()
  return c == nil and ch == nil
end
local function SpinUpdate()
  local want = SpinWanted()
  if want and not spin.on then
    local yaw = tonumber(CVGet(CV_YAW)) or 180
    if yaw < 1 then yaw = 180 end
    spin.on = pcall(MoveViewRightStart, (db.afkSpeed or 6) / yaw)
  elseif spin.on and not want then
    pcall(MoveViewRightStop); spin.on = false
  end
end
local function SpinStop() if spin.on then pcall(MoveViewRightStop); spin.on = false end end

local function ForgetSteering()
  cur, base, ep = nil, nil, {}
  track = {}
  for k in pairs(interact) do interact[k] = nil end
end

function M.Tick(now)
  if not (db and db.enabled) then return end
  if now < quietUntil then return end
  SpinUpdate()
  if peek.active then return end
  if anim.active then return end
  local z = Zoom()
  if not z then return end
  if not db.smart then return end
  if z < 0.5 and cur == nil then base = nil return end                    -- first person: nothing moves the camera out of it
  if anim.reason == "user" then anim.reason = nil; ep.moved = true end

  local best
  for _, s in ipairs(SITUATIONS) do
    if Present(s, now) and not best then best = s.key end
  end

  if best ~= cur then
    if cur and db.respectManual and ep.moved then base = z end              -- you took over: where you put it is the new normal
    cur, ep = best, { last = -9 }
    if cur == nil then
      if base then M.Move(base, db.animTime) end                          -- back to where it was
      return
    end
  end
  if cur == nil then base = z return end                                   -- nothing steers: this is where you have it
  if base == nil then base = z end

  if ep.fresh then ep.fresh, ep.zoom = false, z return end
  local tgt = math.min(Target(cur, base), MaxEff())
  if Satisfied(RULE[cur], z, tgt) then
    ep.enforced = true
    ep.zoom = ep.zoom or z
    if math.abs(z - ep.zoom) > 1 then ep.moved, ep.zoom = true, z end
  elseif ep.enforced and db.respectManual then
    ep.moved, ep.zoom = true, z                                             -- you pulled it away: it stays
  elseif now - ep.last >= 1 then
    ep.last, ep.enforced, ep.fresh = now, true, true
    M.Move(tgt, db.animTime)
  end
end

local drv = CreateFrame("Frame")
local acc = 0
local function OnUpdate(_, dt)
  acc = acc + dt
  if acc < 0.2 then return end
  acc = 0
  M.Tick(Now())
end

-- the ticker runs only while something needs it
function M.Refresh()
  local need = db and db.enabled and (db.smart or db.afkSpin)
  drv:SetScript("OnUpdate", need and OnUpdate or nil)
  if not need then
    SpinStop()
    if cur and base and not (db and db.respectManual and ep.moved) then M.Move(base, db and db.animTime or 0.7) end
    cur, base, ep, track = nil, nil, {}, {}
  end
end

---------------------------------------------------------------- the peek key
function M.Peek(down)
  if not (db and db.enabled) then return end
  if down then
    if peek.active then return end
    local z = Zoom()
    if not z then return end
    peek.active, peek.back = true, z
    M.Move(MaxEff(), db.animTime)
  elseif peek.active then
    peek.active = false
    M.Move(peek.back or 10, db.animTime)
  end
end
function MageCamera_Peek(down) M.Peek(down) end

---------------------------------------------------------------- distance, presets, switches
local function PresetNameFor(yards)
  for _, p in ipairs(PRESETS) do if math.abs(p[2] - yards) < 0.01 then return p[1] end end
end

function M.SetMax(yards, presetName)
  yards = tonumber(yards)
  if not (db and yards) then return false end
  yards = math.max(MIN_YARDS, math.min(MAX_YARDS, yards))
  yards = math.floor(yards * 2 + 0.5) / 2
  db.maxYards = yards
  db.preset = presetName or "custom"
  M.Apply("setting")
  return true
end

function M.PresetName() return (db and db.preset ~= "custom" and db.preset) or "Custom" end

function M.CyclePreset(dir)
  if not (db and db.enabled) then say("switched off. /mcam on switches it on again.") return end
  local cur, pick = db.maxYards, nil
  if dir > 0 then
    for _, p in ipairs(PRESETS) do if p[2] > cur + 0.01 then pick = p break end end
    pick = pick or PRESETS[1]
  else
    for i = #PRESETS, 1, -1 do if PRESETS[i][2] < cur - 0.01 then pick = PRESETS[i] break end end
    pick = pick or PRESETS[#PRESETS]
  end
  M.SetMax(pick[2], pick[1])
  say(("%s: %s yards."):format(pick[1], tostring(pick[2])))
end
function MageCamera_PresetNext() M.CyclePreset(1) end
function MageCamera_PresetPrev() M.CyclePreset(-1) end

function M.SetSmart(on)
  if not db then return end
  db.smart = on and true or false
  M.Refresh()
end
function M.ToggleSmart()
  if not (db and db.enabled) then say("switched off. /mcam on switches it on again.") return end
  M.SetSmart(not db.smart)
  say("smart zoom is " .. (db.smart and "on." or "off."))
end
function MageCamera_ToggleSmart() M.ToggleSmart() end

function M.SetSpin(on)
  if not db then return end
  db.afkSpin = on and true or false
  M.Refresh()
end

-- feel settings: nil gives the game's own value back
function M.SetFeel(key, v)
  if not db then return end
  db.feel[key] = v
  M.Apply("feel")
end
function M.SetShoulder(v) db.shoulder = v or 0; M.Apply("shoulder") end
function M.SetSilhouette(v) db.silhouette = v; M.Apply("silhouette") end
function M.ResetFeel()
  db.feel, db.shoulder, db.silhouette = {}, 0, nil
  M.Apply("feel")
end

function M.Enabled() return db ~= nil and db.enabled ~= false end

function M.SetEnabled(on)
  if not db then return end
  on = on and true or false
  db.enabled = on
  if not on then
    AnimStop("off"); SpinStop(); peek.active = false
    cur, base, ep, track = nil, nil, {}, {}
    drv:SetScript("OnUpdate", nil)
  end
  M.Apply("switch")                                       -- off: gives the game's own values back
  if on then Passes() end
  M.Refresh()
end

-- everything back to this addon's defaults (on / off stays)
function M.ResetSettings()
  local on = db.enabled
  local orig, ours, pend = db.orig, db.ours, db.pendingSpeed
  for k in pairs(db) do db[k] = nil end
  Merge(db, DEFAULTS)
  db.enabled, db.orig, db.ours, db.pendingSpeed = on, orig, ours, pend
  M.Apply("reset"); M.Refresh()
end

---------------------------------------------------------------- state for /mcam status and the tests
function M.State()
  return { cur = cur, base = base, ep = ep, anim = anim, spin = spin.on, peek = peek.active, refused = refused, wanted = wanted,
           guardPausedUntil = guard.pausedUntil, retry = retry, interact = interact }
end

---------------------------------------------------------------- events
local ev = CreateFrame("Frame")
for _, e in ipairs({ "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD", "CVAR_UPDATE", "PLAYER_REGEN_ENABLED", "PLAYER_LOGOUT",
                     "PLAYER_INTERACTION_MANAGER_FRAME_SHOW", "PLAYER_INTERACTION_MANAGER_FRAME_HIDE", "CINEMATIC_START", "CINEMATIC_STOP" }) do
  pcall(ev.RegisterEvent, ev, e)
end
ev:SetScript("OnEvent", function(_, e, a, b)
  if e == "PLAYER_LOGIN" then
    MageCameraDB = MageCameraDB or {}
    db = MageCameraDB
    Merge(db, DEFAULTS)
    if db.pendingSpeed ~= nil then                        -- the game ended in the middle of a move: the zoom speed goes back
      CVSet(CV_SPEED, db.pendingSpeed); db.pendingSpeed = nil
    end
    Reconcile()
    if M.RegisterWithSuite then pcall(M.RegisterWithSuite) end
    M.Apply("login"); Passes(); M.Refresh()
    return
  end
  if not db then return end
  if e == "CVAR_UPDATE" then OnCVar(a, b)
  elseif e == "PLAYER_ENTERING_WORLD" then
    AnimStop("zoning"); SpinStop(); peek.active = false
    ForgetSteering()
    quietUntil = Now() + 1.5
    if db.enabled then Passes() end
  elseif e == "PLAYER_REGEN_ENABLED" then
    if db.pendingSpeed ~= nil and not anim.active then
      if CVSet(CV_SPEED, db.pendingSpeed) then db.pendingSpeed = nil end
    end
    if retry then retry = false; M.Apply("combat over") end
  elseif e == "PLAYER_LOGOUT" then
    AnimStop("logout"); SpinStop()
  elseif e == "CINEMATIC_START" then                      -- a cut scene: the camera belongs to the game
    AnimStop("cinematic"); SpinStop(); peek.active = false
    ForgetSteering(); quietUntil = Now() + 600                 -- (the stop event ends it; ten minutes is only a net)
  elseif e == "CINEMATIC_STOP" then
    ForgetSteering(); quietUntil = Now() + 1.5
  elseif e == "PLAYER_INTERACTION_MANAGER_FRAME_SHOW" then
    if a ~= nil and not IsSecret(a) then interact[a] = true end
  elseif e == "PLAYER_INTERACTION_MANAGER_FRAME_HIDE" then
    if a ~= nil and not IsSecret(a) then interact[a] = nil end
  end
end)
