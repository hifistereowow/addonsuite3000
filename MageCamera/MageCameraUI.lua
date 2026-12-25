-- Camera Distance: the page in Addon Suite 3000, the slash commands and the status text.
-- (The camera itself is in MageCamera.lua.)

local M = MageCamera
if not M then return end
local say = M.say

local function Yards(v) return ("%g"):format(v) end

---------------------------------------------------------------- status in the chat
local SIT_TEXT = {
  afk = "away from the keyboard", combat = "in combat", tele = "casting a teleport or hearthstone", npc = "talking to an NPC",
  swim = "swimming", mount = "mounted or travelling", fish = "fishing", indoor = "indoors", city = "in a city or inn",
}
local RULE_TEXT = { floor = "at least", ceil = "at most", set = "exactly" }

function M.Status()
  local db = M.DB()
  if not db then say("not ready yet: try again after the game has loaded.") return end
  if not db.enabled then say("switched off. The game's own camera settings are back. /mcam on switches it on again.") return end
  local f = tonumber(M.GetCVar(M.CV.max))
  say(("maximum distance %s yards (%s)%s."):format(Yards(db.maxYards), M.PresetName():lower(),
      f and ("; the game says %s = %s yards"):format(Yards(math.floor(f * 1000 + 0.5) / 1000), Yards(math.floor(f * 15 * 10 + 0.5) / 10)) or "; this game has no such setting"))
  local st = M.State()
  if db.smart then
    local line = "smart zoom is on"
    if st.cur then
      local rule
      for _, s in ipairs(M.SITUATIONS) do if s.key == st.cur then rule = s.rule end end
      line = line .. (": now " .. (SIT_TEXT[st.cur] or st.cur) .. ", " .. RULE_TEXT[rule or "set"] .. " " .. Yards(M.Value(st.cur)) .. " yards")
    else
      line = line .. ", nothing to follow now"
    end
    say(line .. ".")
  else
    say("smart zoom is off (/mcam smart on).")
  end
  for name, r in pairs(st.refused) do
    say(("the game did not take %s = %s; it keeps %s."):format(name, tostring(r.want), tostring(r.got)))
  end
  if st.guardPausedUntil > (GetTime and GetTime() or 0) then say("watching the game's resets is paused for a moment (something keeps changing a setting).") end
end

function M.Debug()
  local db = M.DB()
  if not db then return end
  local st = M.State()
  say(("zoom %s, game maximum %s yards, situation %s, base %s, moving %s, peek %s, spin %s"):format(
      tostring(M.Zoom()), tostring(M.MaxEff()), tostring(st.cur), tostring(st.base), tostring(st.anim.active), tostring(st.peek), tostring(st.spin)))
  for _, s in ipairs(M.SITUATIONS) do
    local v = M.Value(s.key)
    if v > 0 then say(("  %-7s %s %s yards, now %s"):format(s.key, RULE_TEXT[s.rule], Yards(v), tostring(M.Detect[s.key]()))) end
  end
  local names = {}
  for n in pairs(st.wanted) do names[#names + 1] = n end
  table.sort(names)
  for _, n in ipairs(names) do
    say(("  %s: wanted %s, game has %s, was %s before"):format(n, tostring(st.wanted[n]), tostring(M.GetCVar(n)), tostring(db.orig[n])))
  end
end

---------------------------------------------------------------- the page
local function Options()
  local db = M.DB()
  local CV = M.CV
  local o = {}
  local function add(t) o[#o + 1] = t end

  add({ type = "header", label = "Maximum distance" })
  if M.Has(CV.max) or M.Has("cameraDistanceMax") then
    add({ type = "stepper", label = "Maximum distance (yards)", min = 15, max = 39, step = 1, fmt = "%g",
          tip = "How far you can zoom out with the mouse wheel. The game allows 39 yards at most.",
          get = function() return db.maxYards end, set = function(v) M.SetMax(v) end })
    add({ type = "choice", label = "Distance preset", values = { "Close", "Standard", "Far", "Max", "Custom" },
          tip = "Close 21 yards, Standard 28.5 (the game's own), Far 34, Max 39. Keys for the next and the previous one are in the key bindings.",
          get = function() return M.PresetName() end,
          set = function(v)
            if v == "Custom" then db.preset = "custom" return end
            for _, p in ipairs(M.PRESETS) do if p[1] == v then M.SetMax(p[2], v) end end
          end })
    add({ type = "text", label = "If the game or another addon resets the camera setting, your value is put back. While this addon is on, use the stepper here instead of the game's own camera slider." })
  else
    add({ type = "text", label = "This version of the game has no setting for the maximum distance that I know of, so only the other functions work." })
  end

  add({ type = "header", label = "Smart zoom" })
  add({ type = "toggle", label = "Move the camera by itself", tip = "In the situations below the camera goes to the distance you set, and back to where you had it afterwards.",
        get = function() return db.smart end, set = function(v) M.SetSmart(v) end })
  add({ type = "text", label = "At least: pulled out if it is closer, left alone if it is farther. At most: pulled in if it is farther. Off = not used. Combat and mounted are on to start with, the others wait for you." })
  local function row(key, label, tip)
    add({ type = "stepper", label = label, min = 0, max = 39, step = 1, fmt = "%g", tip = tip,
          show = function(v) if v == 0 then return "off" end end,
          get = function() return db.zoom[key] end, set = function(v) db.zoom[key] = v end })
  end
  local function place(key, label)
    add({ type = "stepper", label = label, min = 0, max = 39, step = 1, fmt = "%g",
          tip = "The distance in combat in this kind of place. Same = the value of the open world above.",
          show = function(v) if v == 0 then return "same" end end,
          get = function() return db.place[key] end, set = function(v) db.place[key] = v end })
  end
  row("combat", "In combat: at least (yards)", "Open world. The next three lines can use another distance in dungeons, raids and battlegrounds.")
  place("dungeon", "Combat in dungeons (yards)")
  place("raid", "Combat in raids (yards)")
  place("pvp", "Combat in battlegrounds (yards)")
  row("mount", "Mounted or flying: at least", "On a mount, on a flight path or in a vehicle.")
  row("npc", "NPC window: at most", "Zooms in while a vendor, quest, gossip or trainer window is open.")
  row("tele", "Hearthstone cast: at most", "While you cast a hearthstone or a city teleport (group portals are not included).")
  row("swim", "Swimming: at most")
  row("fish", "Fishing: at most")
  row("indoor", "Indoors: at most", "Houses, caves and the like (what the game calls indoors).")
  row("city", "City or inn: at most", "Places where you are rested.")
  add({ type = "stepper", label = "Time to move (seconds)", min = 0.2, max = 3, step = 0.1, fmt = "%g",
        get = function() return db.animTime end, set = function(v) db.animTime = v end })
  add({ type = "stepper", label = "Back after combat (seconds)", min = 0, max = 15, step = 1, fmt = "%g",
        tip = "How long the camera stays where it is after a fight before it goes back.",
        get = function() return db.returnDelay end, set = function(v) db.returnDelay = v end })
  add({ type = "toggle", label = "Keep the distance I scroll to",
        tip = "When you zoom yourself during a situation, the camera does not go back to the old distance afterwards and is not pushed again.",
        get = function() return db.respectManual end, set = function(v) db.respectManual = v and true or false end })

  add({ type = "header", label = "When away (AFK)" })
  add({ type = "toggle", label = "Turn slowly around my character",
        tip = "Only while you are AFK, not mounted, not in combat and not casting.",
        get = function() return db.afkSpin end, set = function(v) M.SetSpin(v) end })
  add({ type = "stepper", label = "Turning speed (degrees/sec)", min = 1, max = 30, step = 1, fmt = "%g",
        get = function() return db.afkSpeed end, set = function(v) db.afkSpeed = v end })
  row("afk", "AFK distance (yards)", "Needs smart zoom to be on. Off = the camera is not moved.")

  local feel = {}
  local function num(name, fallback) return tonumber(M.GetCVar(name)) or fallback end
  if M.Has(CV.speed) then
    feel[#feel + 1] = { type = "stepper", label = "Zoom speed", min = 1, max = 50, step = 1, fmt = "%g",
      tip = "How fast the camera moves in and out.", get = function() return db.feel.zoomSpeed or num(CV.speed, 20) end, set = function(v) M.SetFeel("zoomSpeed", v) end }
  end
  if M.Has(CV.yaw) then
    feel[#feel + 1] = { type = "stepper", label = "Turning speed, sideways", min = 30, max = 360, step = 10, fmt = "%g",
      get = function() return db.feel.yaw or num(CV.yaw, 180) end, set = function(v) M.SetFeel("yaw", v) end }
  end
  if M.Has(CV.pitch) then
    feel[#feel + 1] = { type = "stepper", label = "Turning speed, up and down", min = 15, max = 180, step = 5, fmt = "%g",
      get = function() return db.feel.pitch or num(CV.pitch, 90) end, set = function(v) M.SetFeel("pitch", v) end }
  end
  if M.Has(CV.shoulder) then
    feel[#feel + 1] = { type = "stepper", label = "Shoulder offset", min = -10, max = 10, step = 0.5, fmt = "%g",
      tip = "Moves your character to one side of the screen. The sign decides which side. 0 = centered (the game's own camera).",
      show = function(v) if v == 0 then return "off" end end,
      get = function() return db.shoulder end, set = function(v) M.SetShoulder(v) end }
  end
  if M.Has(CV.silhouette) then
    feel[#feel + 1] = { type = "toggle", label = "Show my character behind walls",
      tip = "A silhouette of your character when something is in front of it.",
      get = function() if db.silhouette ~= nil then return db.silhouette end return M.GetCVar(CV.silhouette) == "1" end,
      set = function(v) M.SetSilhouette(v and true or false) end }
  end
  if #feel > 0 then
    add({ type = "header", label = "Feel" })
    add({ type = "text", label = "Only what you change here is taken over from the game's settings. The button gives them all back." })
    for _, t in ipairs(feel) do add(t) end
    add({ type = "button", label = "Give the game's values back", tip = "Zoom speed, turning speeds, shoulder offset and silhouette go back to what the game had.",
          func = function() M.ResetFeel() end })
  end

  add({ type = "header", label = "Keys and help" })
  add({ type = "text", label = "Keys: Game menu > Key Bindings > AddOns > Camera Distance. Peek (hold it to look out to the maximum distance, let go to come back), farther / closer preset, smart zoom on / off." })
  add({ type = "button", label = "Show status in the chat", func = function() M.Status() end })
  add({ type = "button", label = "This addon's settings back to default", tip = "Does not change on / off.", func = function() M.ResetSettings() end })
  return o
end

function M.RegisterWithSuite()
  if not (MageSuite and MageSuite.Register) then return false end
  MageSuite.Register("MageCamera", {
    title = "Camera Distance", shortTitle = "Camera Distance",
    icon = "Interface\\Icons\\INV_Misc_Eye_01",
    version = (function() local f = (C_AddOns and C_AddOns.GetAddOnMetadata) or _G.GetAddOnMetadata; return f and f("MageCamera", "Version") or nil end)(),
    notes = "Sets how far the camera can zoom out (up to 39 yards), with presets and a peek key. Smart zoom can move the camera by itself when you fight, ride, talk to an NPC, fish, swim, go indoors or into a city, and bring it back afterwards. Works on every class.",
    switch = {
      label = "Camera control",
      help = "Off: the game's own camera settings are back, smart zoom and the keys do nothing. Your settings here are kept.",
      get = function() return M.Enabled() end, set = function(v) M.SetEnabled(v) end,
    },
    commands = { "/mcam  - status", "/mcam on | off", "/mcam max 36  - maximum distance in yards", "/mcam preset next | prev | close | standard | far | max",
                 "/mcam smart on | off", "/mcam reset  - this addon's settings back to default", "/mcam debug  - what the camera is doing" },
    options = Options,
  })
  return true
end

---------------------------------------------------------------- slash
SLASH_MAGECAMERA1 = "/mcam"
SLASH_MAGECAMERA2 = "/magecamera"
SlashCmdList["MAGECAMERA"] = function(msg)
  local db = M.DB()
  if not db then say("not ready yet: try again after the game has loaded.") return end
  local cmd, a = (msg or ""):match("^(%S*)%s*(%S*)")
  cmd, a = (cmd or ""):lower(), (a or ""):lower()
  if cmd == "on" or cmd == "off" then
    M.SetEnabled(cmd == "on"); say(cmd == "on" and "on." or "off. The game's own camera settings are back.")
  elseif cmd == "help" or cmd == "?" then
    say("/mcam  - status    /mcam on | off    /mcam max 36    /mcam preset next | prev | close | standard | far | max")
    say("/mcam smart on | off    /mcam reset    /mcam debug")
  elseif not db.enabled then
    say("switched off. /mcam on switches it on again.")
  elseif cmd == "" or cmd == "status" then M.Status()
  elseif cmd == "max" then
    local n = tonumber(a)
    if not n then say("use /mcam max and a number of yards, for example /mcam max 36 (15 to 39).") return end
    M.SetMax(n); say(("maximum distance %s yards."):format(Yards(db.maxYards)))
    if n < 15 or n > 39 then say("(the game allows 15 to 39 yards)") end
  elseif cmd == "preset" then
    if a == "next" then M.CyclePreset(1)
    elseif a == "prev" or a == "previous" then M.CyclePreset(-1)
    else
      local hit
      for _, p in ipairs(M.PRESETS) do if p[1]:lower() == a then hit = p end end
      if hit then M.SetMax(hit[2], hit[1]); say(("%s: %s yards."):format(hit[1], Yards(hit[2])))
      else say("presets: close, standard, far, max, or next / prev.") end
    end
  elseif cmd == "smart" then
    if a == "on" or a == "off" then M.SetSmart(a == "on"); say("smart zoom is " .. a .. ".")
    else M.ToggleSmart() end
  elseif cmd == "reset" then
    M.ResetSettings(); say("this addon's settings are back to the defaults.")
  elseif cmd == "debug" then M.Debug()
  else
    say("unknown command. /mcam help")
  end
end
