-- MageWand: right click a hostile, living monster = target it + wand attack (Shoot).
--
-- How it works (all secure, so it also works in combat):
--  * A state driver watches the macro condition [@mouseover,harm,nodead].
--  * While the mouse is over such a monster, the right mouse button is bound to a secure button
--    that targets it and casts !Shoot. The "!" only starts the wand, it never toggles it off.
--  * Everywhere else the binding is removed again, so camera turning, looting, talking to NPCs
--    and friendly units behave exactly as usual.
-- Nothing runs per frame: the game evaluates the condition itself.

if select(2, UnitClass("player")) ~= "MAGE" then return end   -- mage-only: not loaded, not listed in Addon Suite 3000 for other classes

local ADDON = ...
local DEFAULTS = { enabled = true, modifier = "none", target = true }
local MODS = { none = "", shift = "SHIFT-", ctrl = "CTRL-", alt = "ALT-" }
local MODLIST = { "none", "shift", "ctrl", "alt" }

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
end

local function Status()
  local key = (Opt("modifier") ~= "none" and (Opt("modifier"):upper() .. " + ") or "") .. "right click"
  print(("|cff69ccf0MageWand|r: %s  |  key: %s  |  target monster: %s"):format(
    Opt("enabled") and "|cff40ff40on|r" or "|cffff4040off|r", key, Opt("target") and "yes" or "no"))
end

function MageWand_RegisterSuite()
  MageSuite.Register("MageWand", {
    title = "Wand Right-Click", shortTitle = "Wand Right-Click",
    icon = "Interface\\Icons\\INV_Wand_07", version = (function() local f = (C_AddOns and C_AddOns.GetAddOnMetadata) or _G.GetAddOnMetadata; return f and f("MageWand", "Version") or nil end)(),
    notes = "Right click a hostile, living monster to target it and start your wand attack. Friendly units, NPCs, corpses and the empty world keep the normal right click, so looting and camera turning are unchanged.",
    commands = { "/mw  - status", "/mw on | off", "/mw mod none|shift|ctrl|alt" },
    options = {
      { type = "header", label = "Wand right click" },
      { type = "toggle", label = "Enabled", get = function() return Opt("enabled") end,
        set = function(v) MageWandDB.enabled = v; Apply() end },
      { type = "toggle", label = "Also target the monster", tip = "On: the click targets the monster you point at, then shoots.\nOff: shoots at the monster under the mouse without changing your target.",
        get = function() return Opt("target") end, set = function(v) MageWandDB.target = v; Apply() end },
      { type = "choice", label = "Modifier key", values = MODLIST,
        tip = "none = plain right click.\nWith a modifier only Shift/Ctrl/Alt + right click shoots; a normal right click stays untouched.",
        get = function() return Opt("modifier") end, set = function(v) MageWandDB.modifier = v; Apply() end },
      { type = "text", label = "Note: while the mouse is over a hostile monster, right-click-drag does not turn the camera. Use a modifier key above, or move the mouse off the monster, if that bothers you. Changes made in combat apply when combat ends." },
    },
  })
end

local ev = CreateFrame("Frame")
ev:RegisterEvent("PLAYER_LOGIN")
ev:RegisterEvent("PLAYER_REGEN_ENABLED")
ev:SetScript("OnEvent", function(_, event)
  if event == "PLAYER_LOGIN" then
    MageWandDB = MageWandDB or {}
    Apply()
    if MageSuite then MageWand_RegisterSuite() end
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
  end
  Status()
  if a == "" then print("  /mw on | off    /mw mod none|shift|ctrl|alt    /mw target on|off") end
  if pending then print("  (in combat: change applies when combat ends)") end
end
