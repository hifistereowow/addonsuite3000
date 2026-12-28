-- MageWand: right click a hostile, living monster = target it + wand attack (Shoot).
-- It is for every class that can use a wand: mage, priest and warlock. Any other class does not load it
-- and Addon Suite 3000 does not list it for them.
--
-- How it works (all secure, so it also works in combat):
--  * A state driver watches the macro condition [@mouseover,harm,nodead].
--  * While the mouse is over such a monster, the right mouse button is bound to a secure button
--    that targets it and casts !Shoot. The "!" only starts the wand, it never toggles it off.
--  * Everywhere else the binding is removed again, so camera turning, looting, talking to NPCs
--    and friendly units behave exactly as usual.
--
-- Camera help (not secure, optional, on by default):
--  * While the right mouse button belongs to the wand, the game's own "hold the button and move the
--    mouse to turn the camera" does not start. So when a press that the wand took is dragged, the
--    addon starts the game's mouse look (MouselookStart) and ends it again (MouselookStop) as soon
--    as the right button is let go. A plain click never starts it.
--  * It checks the right mouse button once per frame; while the button is up that is all it does.
--  * /mw debug on makes it tell in the chat what it does (for a bug report).

local WAND_CLASSES = { MAGE = true, PRIEST = true, WARLOCK = true }   -- the classes that can use a wand (the "Shoot" spell, 5019)
if not WAND_CLASSES[select(2, UnitClass("player"))] then return end    -- other classes: not loaded, not listed in Addon Suite 3000

local ADDON = ...
local DEFAULTS = { enabled = true, modifier = "none", target = true, camera = true }
local MODS = { none = "", shift = "SHIFT-", ctrl = "CTRL-", alt = "ALT-" }
local MODLIST = { "none", "shift", "ctrl", "alt" }
local DRAG = 6          -- screen pixels the mouse has to travel with the button held before the camera follows

local function SpellName()
  local n = C_Spell and C_Spell.GetSpellName and C_Spell.GetSpellName(5019)
  return n or (GetSpellInfo and GetSpellInfo(5019)) or "Shoot"
end

local function Opt(k)
  local v = MageWandDB and MageWandDB[k]
  if v == nil then return DEFAULTS[k] end
  return v
end

-- the secure button that does the work
local btn = CreateFrame("Button", "MageWandButton", UIParent, "SecureActionButtonTemplate")
btn:RegisterForClicks("AnyUp", "AnyDown")
btn:SetAttribute("type", "macro")

-- the state driver that binds / unbinds the mouse button
local drv = CreateFrame("Frame", "MageWandDriver", UIParent, "SecureHandlerStateTemplate")
drv:SetAttribute("bindkey", "BUTTON2")
drv:SetAttribute("_onstate-wand", [[
  self:ClearBindings()
  if newstate == "on" then
    self:SetBindingClick(true, self:GetAttribute("bindkey"), "MageWandButton")
  end
]])

local pending, running = false, false

-------------------------------------------------------------------- camera help
local cam = CreateFrame("Frame")   -- looks at the right mouse button once per frame (hidden = does nothing)
cam:Hide()
local track            -- the press being watched: { x, y, ours, pre, saw, on0, flip, started, tries, miss }
local prevDown = false -- was the right button down in the last frame?
local broken = false   -- the game did not follow: camera help stays off until the next /reload (or /mw camera on)
local settle = 0       -- frames left until a mouse look that the game left on after a release is cleared
local idleLook = false  -- was mouse look on while the right button was up? (so a camera turn of the game can be told from one that was on before)
local verbose = false    -- /mw debug on: the camera help says what it does in the chat (not saved)

local function Say(fmt, ...)
  if not verbose then return end
  local a, n = { ... }, select("#", ...)
  for i = 1, n do a[i] = tostring(a[i]) end
  print("|cff69ccf0MageWand|r camera: " .. fmt:format(unpack(a, 1, n)))
end

local function CamOn()
  return running and not broken and Opt("camera") and IsMouselooking and MouselookStart and MouselookStop and true or false
end

local function ButtonDown(b)
  local ok, v = pcall(IsMouseButtonDown, b)
  return ok and v and true or false
end

local function RightDown() return ButtonDown("RightButton") end

local function Looking()
  return IsMouselooking and IsMouselooking() and true or false
end

-- the right button is up (or we stop watching): hand the camera back
local function EndLook()
  local t = track
  track = nil
  if t then Say("right button up: %s", t.started and "mouse look stopped" or "nothing to stop") end
  if t and t.started then pcall(MouselookStop) end
end

-- a press starts being watched. ours = the wand took it (the click reached MageWandButton)
local function Begin(ours)
  if not CamOn() then return end
  if track then
    if ours and not track.ours then track.ours = true; Say("... the wand took that press") end
    return
  end
  if not ours and Opt("modifier") ~= "none" then return end   -- the wand never touched this press
  local x, y = GetCursorPosition()
  local pre = idleLook
  track = { x = x or 0, y = y or 0, ours = ours and true or false, pre = pre, saw = pre, on0 = drv:GetAttribute("state-wand") == "on",
            flip = false, started = false, tries = 0, miss = 0 }
  Say("right button down: %s, mouse look was on: %s, wand binding: %s", ours and "taken by the wand" or "normal turn", pre, track.on0 and "on" or "off")
end

local function StartLook(t)
  t.tries = t.tries + 1
  if t.tries > 3 then                       -- three tries and the game still is not in mouse look: give up quietly
    broken = true
    EndLook()
    cam:Hide()
    print("|cff69ccf0MageWand|r: the camera help could not start mouse look and is off for now. Use a modifier key (/mw mod shift) to keep the camera free instead. /mw camera on tries again.")
    return
  end
  t.started = true
  Say("starting mouse look (try %d, %s)", t.tries, t.ours and "drag on a monster" or "the game dropped its turn")
  pcall(MouselookStart)
end

local function Step()
  if not RightDown() then
    prevDown = false
    local t = track
    if t and t.started then
      EndLook()
    elseif t then
      track = nil
      -- the game was turning the camera and the wand took the button in the middle (a monster came under the cursor):
      -- if the game never got to end that turn, end it a moment later, so the camera cannot stay stuck to the mouse
      if not t.ours and not t.pre and t.saw and t.flip then settle = 3 end
    end
    if settle > 0 then
      settle = settle - 1
      if settle == 0 and Looking() and not ButtonDown("LeftButton") then Say("the game left mouse look on after the release: cleared"); pcall(MouselookStop) end
    end
    idleLook = Looking()
    return
  end
  settle = 0
  if not track and not prevDown then Begin(false) end   -- a new press the wand did not take: only watch it
  prevDown = true
  local t = track
  if not t then return end

  local looking = Looking()
  if looking then
    if t.started and not t.said then t.said = true; Say("mouse look is on") end
    t.saw = true; t.tries = 0; t.miss = 0
  end
  if not t.on0 and not t.flip and drv:GetAttribute("state-wand") == "on" then
    t.flip = true
    Say("a monster came under the cursor during the turn (mouse look: %s)", looking)
  end

  local want
  if t.started then
    want = true                             -- we drive the camera: keep it going until the button is up
  elseif t.ours then
    local x, y = GetCursorPosition()        -- the wand took the press: the camera follows once the mouse is dragged
    local dx, dy = (x or 0) - t.x, (y or 0) - t.y
    want = dx * dx + dy * dy >= DRAG * DRAG
  else
    want = t.saw and t.flip                 -- the game turned the camera, then dropped it when the wand took the button
  end

  if want and not looking then
    t.miss = t.miss + 1
    if t.miss >= ((t.started or not t.ours) and 2 or 1) then   -- (a restart waits two frames, so a button let go this frame is not mistaken)
      t.miss = 0
      StartLook(t)
    end
  else
    t.miss = 0
  end
end

cam:SetScript("OnUpdate", function()
  local ok, err = pcall(Step)
  if not ok then                        -- never leave the camera stuck, never repeat an error every frame
    broken = true
    pcall(EndLook)
    cam:Hide()
    print("|cff69ccf0MageWand|r: the camera help stopped after an error (" .. tostring(err) .. "). /mw camera on tries again.")
  end
end)

btn:HookScript("PostClick", function(_, _, down)
  if down == false then return end      -- the release is noticed by the watcher, a binding change must not end a drag
  Begin(true)
end)

-- the right button goes up over the world: hand the camera back right away, before the game looks at the release
-- (the watcher would do it one frame later; this keeps the release from being taken for a click on whatever is under the cursor)
if WorldFrame and WorldFrame.HookScript then
  pcall(WorldFrame.HookScript, WorldFrame, "OnMouseUp", function(_, button)
    if button == "RightButton" and track and track.started then EndLook() end
  end)
end

local function CamRefresh()
  if CamOn() then
    cam:Show()
  else
    cam:Hide()
    prevDown = false
    settle = 0
    EndLook()
  end
end

-------------------------------------------------------------------- the wand
local function Apply()
  if InCombatLockdown() then pending = true return end
  pending = false
  local shoot = SpellName()
  local text = Opt("target") and ("/target [@mouseover,harm,nodead]\n/cast !" .. shoot)
                              or ("/cast [@mouseover,harm,nodead] !" .. shoot)
  btn:SetAttribute("macrotext", text)
  drv:SetAttribute("bindkey", (MODS[Opt("modifier")] or "") .. "BUTTON2")
  if running then
    UnregisterStateDriver(drv, "wand")
    drv:Execute("self:ClearBindings()")
    running = false
  end
  if Opt("enabled") then
    RegisterStateDriver(drv, "wand", "[@mouseover,harm,nodead] on; off")
    running = true
  end
  CamRefresh()
end

local function Status()
  local key = (Opt("modifier") ~= "none" and (Opt("modifier"):upper() .. " + ") or "") .. "right click"
  local camera = not Opt("camera") and "no" or (broken and "|cffff4040failed|r" or "yes")
  print(("|cff69ccf0MageWand|r: %s  |  key: %s  |  target monster: %s  |  camera follows a drag: %s"):format(
    Opt("enabled") and "|cff40ff40on|r" or "|cffff4040off|r", key, Opt("target") and "yes" or "no", camera))
end

function MageWand_RegisterSuite()
  MageSuite.Register("MageWand", {
    title = "Wand Right-Click", shortTitle = "Wand Right-Click",
    icon = "Interface\\Icons\\INV_Wand_07", version = (function() local f = (C_AddOns and C_AddOns.GetAddOnMetadata) or _G.GetAddOnMetadata; return f and f("MageWand", "Version") or nil end)(),
    notes = "Right click a hostile, living monster to target it and start your wand attack. It works for every class that can use a wand: mage, priest and warlock. Friendly units, NPCs, corpses and the empty world keep the normal right click, so looting and camera turning work as usual. Hold the button and drag on a monster and the camera turns as well.",
    switch = {
      label = "Wand right-click",
      help = "Off: a right click works as the game does it (no wand attack, no targeting). Your settings are kept.",
      get = function() return Opt("enabled") and true or false end,
      set = function(v) MageWandDB.enabled = v and true or false; Apply() end,
      note = function() if pending then return "applies when combat ends" end end,
    },
    commands = { "/mw  - status", "/mw on | off", "/mw mod none|shift|ctrl|alt", "/mw target on|off", "/mw camera on|off", "/mw debug on|off  - camera messages in the chat" },
    options = {
      { type = "header", label = "Wand right click" },
      { type = "toggle", label = "Also target the monster", tip = "On: the click targets the monster you point at, then shoots.\nOff: shoots at the monster under the mouse without changing your target.",
        get = function() return Opt("target") end, set = function(v) MageWandDB.target = v; Apply() end },
      { type = "toggle", label = "Camera follows a drag", tip = "On: press the right button on a monster and move the mouse, and the camera turns as it always does (the click itself still targets and shoots).\nOff: with the mouse over a monster the right button only does the wand attack.",
        get = function() return Opt("camera") end, set = function(v) MageWandDB.camera = v; if v then broken = false end; CamRefresh() end },
      { type = "choice", label = "Modifier key", values = MODLIST,
        tip = "none = plain right click.\nWith a modifier only Shift/Ctrl/Alt + right click shoots; a normal right click stays untouched.",
        get = function() return Opt("modifier") end, set = function(v) MageWandDB.modifier = v; Apply() end },
      { type = "text", label = "Note: a right-click-drag that starts on a hostile monster targets and shoots it first (that is the click), then the camera follows the mouse. With a modifier key above only Shift/Ctrl/Alt + right click shoots, so a normal drag never touches the monster. Changes made in combat apply when combat ends." },
    },
  })
end

local ev = CreateFrame("Frame")
ev:RegisterEvent("PLAYER_LOGIN")
ev:RegisterEvent("PLAYER_REGEN_ENABLED")
ev:RegisterEvent("PLAYER_LEAVING_WORLD")
ev:SetScript("OnEvent", function(_, event)
  if event == "PLAYER_LOGIN" then
    MageWandDB = MageWandDB or {}
    Apply()
    if MageSuite then MageWand_RegisterSuite() end
  elseif event == "PLAYER_LEAVING_WORLD" then
    settle = 0
    EndLook()
  elseif pending then
    Apply()
  end
end)

SLASH_MAGEWAND1 = "/mw"
SlashCmdList.MAGEWAND = function(msg)
  msg = (msg or ""):lower()
  local a, b = msg:match("^(%S*)%s*(%S*)")
  if a == "on" or a == "off" then MageWandDB.enabled = (a == "on"); Apply()
  elseif a == "mod" and MODS[b] then MageWandDB.modifier = b; Apply()
  elseif a == "target" and (b == "on" or b == "off") then MageWandDB.target = (b == "on"); Apply()
  elseif a == "camera" and (b == "on" or b == "off") then
    MageWandDB.camera = (b == "on")
    if b == "on" then broken = false end
    CamRefresh()
  elseif a == "debug" and (b == "on" or b == "off") then
    verbose = (b == "on")
    print("|cff69ccf0MageWand|r: camera messages " .. (verbose and "on (until /reload)" or "off"))
  end
  Status()
  if a == "" then print("  /mw on | off    /mw mod none|shift|ctrl|alt    /mw target on|off    /mw camera on|off    /mw debug on|off") end
  if pending then print("  (in combat: change applies when combat ends)") end
end
