-- MageSheepFocus
--  * Main key: ALWAYS focus current target -> Polymorph it -> back to previous target.
--  * Resheep key/macro: only ever re-sheeps the focus, never touches focus/target.
--  * Animated sheep icon with countdown, alerts on resist / break / expiry.
-- Auto-recasting on break is not possible: casts need a keypress. You get an
-- alert (text + sound + flashing bar) and one press of either key resheeps.

if select(2, UnitClass("player")) ~= "MAGE" then return end   -- mage-only: not loaded, not listed in Addon Suite 3000 for other classes

local SPELL = "Polymorph"
local RegisterWithSuite
local function Opt(k, d) local v = MageSheepFocusDB and MageSheepFocusDB[k]; if v == nil then return d end return v end
local DEFAULT_DURATION = 50   -- fallback; see Opt("duration")
local WARN_AT = 5

local SHEEP = {
  [118]=true,[28272]=true,[28271]=true,[61025]=true,[61305]=true,[61721]=true,
  [61780]=true,[126819]=true,[161353]=true,[161354]=true,[161355]=true,
  [161372]=true,[277787]=true,[277792]=true,[391622]=true,
}
local function IsSheepSpell(id, name)
  if id and not (issecretvalue and issecretvalue(id)) and SHEEP[id] then return true end
  if name and not (issecretvalue and issecretvalue(name)) and name:find("^Polymorph") then return true end
  return false
end

local PREFIX = "|cff69ccf0MageSheepFocus|r: "
local function say(m) print(PREFIX .. m) end

---------------------------------------------------------------- secure buttons
local MAIN_MACRO = table.concat({
  "/focus [harm,nodead]",
  "/cast [@target,harm,nodead] " .. SPELL,
  "/targetlasttarget",
}, "\n")
local RESHEEP_MACRO = "/cast [@focus,harm,nodead] " .. SPELL

local function MakeButton(name, macro)
  local b = CreateFrame("Button", name, UIParent, "SecureActionButtonTemplate")
  b:RegisterForClicks("AnyUp", "AnyDown")
  b:SetAttribute("type", "macro")
  b:SetAttribute("macrotext", macro)
  return b
end
local mainBtn = MakeButton("MageSheepFocusButton", MAIN_MACRO)
local resheepBtn = MakeButton("MageSheepResheepButton", RESHEEP_MACRO)
local function Enabled() return Opt("enabled", true) and true or false end

-- The ON/OFF switch (the page button, /msf on|off). Off = no sheep timer, no alerts and the two keys do nothing. The keys are secure
-- buttons: they only change out of combat, so a switch pressed in combat waits for the end of it.
local keysDone
local function ApplyKeys()
  if InCombatLockdown() then return end
  local on = Enabled()
  for _, b in ipairs({ mainBtn, resheepBtn }) do b:SetAttribute("type", on and "macro" or nil) end
  keysDone = on
end
local saidOff = 0
for _, b in ipairs({ mainBtn, resheepBtn }) do
  b:HookScript("PostClick", function()                       -- (a key press arrives as a click down and a click up)
    if not Enabled() and GetTime() - saidOff > 1 then saidOff = GetTime(); print("|cff69ccf0MageSheepFocus|r: switched off. /msf on switches it on again.") end
  end)
end

_G["BINDING_HEADER_MAGESHEEPFOCUS"] = "Mage Sheep Focus"
_G["BINDING_NAME_CLICK MageSheepFocusButton:LeftButton"] = "Focus + Polymorph (return target)"
_G["BINDING_NAME_CLICK MageSheepResheepButton:LeftButton"] = "Resheep focus only"

---------------------------------------------------------------- timer bar
MageSheepFocusDB = MageSheepFocusDB or {}

local FALLBACK_ICON = "Interface\\Icons\\Spell_Nature_Polymorph"
local ICON = 56

-- the sheep icon: spell icon of the polymorph you cast, cooldown-style sweep, countdown number below, gentle bobbing
local bar = CreateFrame("Frame", "MageSheepFocusBar", UIParent, "BackdropTemplate")
bar:SetSize(ICON + 16, ICON + 46)
bar:SetPoint("CENTER", UIParent, "CENTER", 0, 200)
bar:SetMovable(true); bar:EnableMouse(false); bar:RegisterForDrag("LeftButton")
bar:SetClampedToScreen(true)

bar.holder = CreateFrame("Frame", nil, bar, "BackdropTemplate")
bar.holder:SetSize(ICON, ICON)
bar.holder:SetPoint("TOP", 0, -4)
bar.holder:SetBackdrop({ edgeFile = "Interface\\Buttons\\WHITE8X8", edgeSize = 2 })
bar.holder:SetBackdropBorderColor(0.41, 0.8, 0.94, 1)
bar.icon = bar.holder:CreateTexture(nil, "ARTWORK")
bar.icon:SetPoint("TOPLEFT", 2, -2); bar.icon:SetPoint("BOTTOMRIGHT", -2, 2)
bar.icon:SetTexCoord(0.07, 0.93, 0.07, 0.93)
bar.icon:SetTexture(FALLBACK_ICON)

bar.cd = CreateFrame("Cooldown", nil, bar.holder, "CooldownFrameTemplate")
bar.cd:SetPoint("TOPLEFT", 2, -2); bar.cd:SetPoint("BOTTOMRIGHT", -2, 2)
bar.cd:SetDrawEdge(false)
if bar.cd.SetHideCountdownNumbers then bar.cd:SetHideCountdownNumbers(true) end
if bar.cd.SetDrawBling then bar.cd:SetDrawBling(false) end

bar.time = bar:CreateFontString(nil, "OVERLAY")
bar.time:SetFont(STANDARD_TEXT_FONT, 22, "OUTLINE")
bar.time:SetPoint("TOP", bar.holder, "BOTTOM", 0, -2)
bar.text = bar:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
bar.text:SetPoint("TOP", bar.time, "BOTTOM", 0, -1)
bar.text:SetWidth(ICON + 40)
do  -- Miami look (shared theme from MageSuite, if present: it loads later, so apply on first show)
  local done
  bar:HookScript("OnShow", function()
    local T = not done and MageSuite and MageSuite.Theme
    if not (T and T.Enabled()) then return end
    done = true
    bar.holder:SetBackdropBorderColor(T.pink[1], T.pink[2], T.pink[3], 1)
    bar.time:SetShadowColor(T.pink[1], T.pink[2], T.pink[3], 1); bar.time:SetShadowOffset(2, -2)
    bar.text:SetTextColor(T.cyan[1], T.cyan[2], T.cyan[3])
    local p, sz = bar.text:GetFont(); if p then bar.text:SetFont(p, sz, "OUTLINE") end
  end)
end

-- animations: slow bob always, fast pulse when the sheep is about to break
bar.bob = bar.holder:CreateAnimationGroup()
bar.bob:SetLooping("BOUNCE")
do
  local t = bar.bob:CreateAnimation("Translation")
  t:SetOffset(0, 5); t:SetDuration(0.7); t:SetSmoothing("IN_OUT")
end
bar.pulse = bar.holder:CreateAnimationGroup()
bar.pulse:SetLooping("BOUNCE")
do
  local a = bar.pulse:CreateAnimation("Alpha")
  if a.SetFromAlpha then a:SetFromAlpha(1); a:SetToAlpha(0.3) elseif a.SetChange then a:SetChange(-0.7) end
  a:SetDuration(0.25)
end

local function SetIcon(spellID)
  local tex = spellID and C_Spell and C_Spell.GetSpellTexture and C_Spell.GetSpellTexture(spellID)
  bar.icon:SetTexture(tex or FALLBACK_ICON)
end

local function ShowBar()
  bar.icon:SetVertexColor(1, 1, 1)
  bar.holder:SetBackdropBorderColor(0.41, 0.8, 0.94, 1)
  bar.holder:SetAlpha(1)
  bar:Show()
  bar.bob:Play()
end
local function HideBar()
  bar.bob:Stop(); bar.pulse:Stop()
  bar.cd:Clear()
  bar:Hide()
end

bar:SetScript("OnDragStart", bar.StartMoving)
bar:SetScript("OnDragStop", function(self)
  self:StopMovingOrSizing()
  local p, _, rp, x, y = self:GetPoint()
  MageSheepFocusDB.pos = { p, rp, x, y }
end)
bar:Hide()

---------------------------------------------------------------- state
local S = { active = false, start = 0, duration = DEFAULT_DURATION, confirmed = false, warned = false,
            unknownAura = false, poll = 0, missing = 0, since = 0, token = 0,
            wasInCombat = false, offCombat = 0, unattackable = 0, unseen = 0, fake = false, shown = false }

-- one single on-screen message at the top, gone after 3 seconds (a new alert replaces the old one)
local alertFrame = CreateFrame("Frame", "MageSheepFocusAlert", UIParent)
alertFrame:SetSize(600, 50); alertFrame:SetPoint("TOP", UIParent, "TOP", 0, -140); alertFrame:SetFrameStrata("FULLSCREEN_DIALOG")
alertFrame.text = alertFrame:CreateFontString(nil, "OVERLAY")
alertFrame.text:SetFont(STANDARD_TEXT_FONT, 30, "OUTLINE"); alertFrame.text:SetPoint("CENTER")
alertFrame.text:SetTextColor(1, 0.3, 0.3)
alertFrame:Hide()
local lastMsg, lastAt = nil, 0
local function Alert(msg, sound)
  local now = GetTime()
  if msg == lastMsg and now - lastAt < 3 then return end        -- never repeat the same alert
  lastMsg, lastAt = msg, now
  S.token = S.token + 1
  local mine = S.token
  alertFrame.text:SetText(msg)
  alertFrame:SetAlpha(1); alertFrame:Show()
  C_Timer.After(3, function() if S.token == mine then alertFrame:Hide() end end)
  if sound and Opt("sound", true) then PlaySound(sound) end
end

local function IsSheepAura(a)
  local id = a.spellId
  if issecretvalue and issecretvalue(id) then return nil end
  if id and SHEEP[id] then return true end
  local n = a.name
  if n and not (issecretvalue and issecretvalue(n)) and n:find("^Polymorph") then return true end
  return false
end

local function FindSheepAura()
  -- returns aura (or nil), unknown(bool: aura data hidden from addons)
  if not UnitExists("focus") then return nil, false end
  for i = 1, 40 do
    local ok, a = pcall(C_UnitAuras.GetAuraDataByIndex, "focus", i, "HARMFUL")
    if not ok then return nil, true end
    if not a then return nil, false end
    local m = IsSheepAura(a)
    if m == nil then return nil, true end
    if m then return a, false end
  end
  return nil, false
end

local driver = CreateFrame("Frame")
local OnUpdate
local function Stop() S.active = false; S.shown = false; HideBar(); driver:SetScript("OnUpdate", nil) end

local function Finish(msg, sound)
  local was = S.active
  Stop()
  if msg and was then Alert(msg, sound) end
end

-- show the icon of the polymorph that is really on the target (sheep, pig, hog, turtle, ...)
local function IconFromAura(a)
  local ic = a.icon
  if ic == nil and a.spellId and C_Spell and C_Spell.GetSpellTexture and not (issecretvalue and issecretvalue(a.spellId)) then
    ic = C_Spell.GetSpellTexture(a.spellId)
  end
  if ic and not (issecretvalue and issecretvalue(ic)) and S.auraIcon ~= ic then
    S.auraIcon = ic
    bar.icon:SetTexture(ic)
  end
end

local function SyncFromAura(a)
  IconFromAura(a)
  local d, e = a.duration, a.expirationTime
  if issecretvalue and (issecretvalue(d) or issecretvalue(e)) then return end
  if d and d > 0 and e and e > 0 and (math.abs((e - d) - S.start) > 0.3 or math.abs(d - S.duration) > 0.3) then
    S.duration = d; S.start = e - d; bar.cd:SetCooldown(S.start, S.duration)
  end
end

local function Reveal()
  if S.shown then return end
  S.shown = true
  S.textT = 1                                  -- refresh the number on the very next frame
  ShowBar()
  bar.cd:SetCooldown(S.start, S.duration)
end

OnUpdate = function(self, dt)
  if not S.active then return end
  local now = GetTime()
  if not S.fake and (not UnitExists("focus") or UnitIsDead("focus")) then Stop() return end
  local left = S.start + S.duration - now
  if S.shown and left <= 0 then
    Finish("SHEEP EXPIRED - resheep!", SOUNDKIT.RAID_WARNING)
    return
  end

  S.poll = S.poll + dt
  if S.poll >= 0.25 and not S.fake then
    S.poll = 0

    -- 1) the mob reset / evaded / ran away: these work even when aura data is unreadable
    if UnitAffectingCombat("focus") then
      S.wasInCombat, S.offCombat = true, 0
    elseif S.wasInCombat then
      S.offCombat = S.offCombat + 1
      if S.offCombat >= 3 then Finish("SHEEP LOST - target reset (evade)", SOUNDKIT.RAID_WARNING) return end
    end
    if not UnitCanAttack("player", "focus") then
      S.unattackable = S.unattackable + 1
      if S.unattackable >= 2 then Finish("SHEEP LOST - target evading", SOUNDKIT.RAID_WARNING) return end
    else
      S.unattackable = 0
    end
    if UnitIsVisible and not UnitIsVisible("focus") then
      S.unseen = S.unseen + 1
      if S.unseen >= 3 then Finish("SHEEP LOST - target out of range", SOUNDKIT.RAID_WARNING) return end
    else
      S.unseen = 0
    end

    -- 2) the sheep aura itself (an unreadable aura gives no verdict this round, we simply ask again)
    local a, unknown = FindSheepAura()
    if unknown then
      S.unknownAura = true
      if not S.shown and now - S.since > 1.0 then Reveal() end   -- cannot verify: best effort, start the timer
    elseif a then
      S.unknownAura = false
      S.confirmed, S.missing = true, 0
      if not S.shown then S.start = now end                      -- count from the moment it is confirmed
      SyncFromAura(a)
      Reveal()
      left = S.start + S.duration - now
    elseif S.confirmed then
      S.missing = S.missing + 1
      if S.missing >= 2 then                       -- gone for two checks in a row: it is really off
        Finish("SHEEP BROKE (" .. (UnitName("focus") or "focus") .. ") - resheep!", SOUNDKIT.RAID_WARNING)
        return
      end
    elseif now - S.since > 1.6 then               -- never showed up: the cast was resisted
      Finish("SHEEP RESISTED - press again", SOUNDKIT.IG_QUEST_LOG_ABANDON_QUEST)
      return
    end
  end

  if not S.shown then return end
  S.textT = (S.textT or 0) + dt
  if S.textT >= 0.1 then                       -- the number only needs to refresh ~10x per second
    S.textT = 0
    self.time:SetText(left >= 10 and ("%d"):format(math.ceil(left)) or ("%.1f"):format(math.max(left, 0)))
  end
  local warn = left <= Opt("warn", WARN_AT)
  if warn and not S.warned then
    S.warned = true
    if Opt("sound", true) then PlaySound(SOUNDKIT.ALARM_CLOCK_WARNING_2) end
    self.bob:Stop(); self.pulse:Play()
    self.icon:SetVertexColor(1, 0.45, 0.45)
    self.holder:SetBackdropBorderColor(1, 0.2, 0.2, 1)
    self.time:SetTextColor(1, 0.3, 0.3)
  elseif not warn and S.warned then
    S.warned = false
    self.time:SetTextColor(1, 1, 1)
  end
end

local function Begin(spellID)
  local now = GetTime()
  S.active, S.start, S.duration, S.confirmed, S.warned, S.unknownAura, S.poll, S.missing, S.since =
    true, now, Opt("duration", DEFAULT_DURATION), false, false, false, 0, 0, now
  S.wasInCombat, S.offCombat, S.unattackable, S.unseen, S.fake, S.shown = false, 0, 0, 0, false, false
  HideBar()                                   -- no icon until the sheep is confirmed on the target
  S.auraIcon = nil
  SetIcon(spellID)
  bar.text:SetText(UnitName("focus") or "focus")
  bar.time:SetTextColor(1, 1, 1)
  driver:SetScript("OnUpdate", function(_, dt) OnUpdate(bar, dt) end)
end

local function SetEnabled(on)
  on = on and true or false
  MageSheepFocusDB.enabled = on
  if not on and S.active then Stop() end
  if InCombatLockdown() then print(PREFIX .. (on and "the keys switch on when combat ends." or "the keys switch off when combat ends.")) end
  ApplyKeys()
end

---------------------------------------------------------------- events
local ev = CreateFrame("Frame")
ev:RegisterEvent("PLAYER_LOGIN")
ev:RegisterUnitEvent("UNIT_SPELLCAST_SUCCEEDED", "player")
ev:RegisterEvent("PLAYER_FOCUS_CHANGED")
ev:RegisterEvent("PLAYER_ENTERING_WORLD")
ev:RegisterEvent("PLAYER_REGEN_ENABLED")
ev:SetScript("OnEvent", function(_, event, unit, arg2, arg3)
  if event == "PLAYER_LOGIN" then
    local p = MageSheepFocusDB.pos
    if p then bar:ClearAllPoints(); bar:SetPoint(p[1], UIParent, p[2], p[3], p[4]) end
    ApplyKeys()
    RegisterWithSuite()
  elseif event == "PLAYER_REGEN_ENABLED" then
    if keysDone ~= Enabled() then ApplyKeys() end                -- a switch pressed in combat takes effect now
  elseif event == "UNIT_SPELLCAST_SUCCEEDED" then
    if unit ~= "player" or not Enabled() then return end
    local name = C_Spell and C_Spell.GetSpellName and C_Spell.GetSpellName(arg3)
    if IsSheepSpell(arg3, name) and UnitExists("focus") then Begin(arg3) end
  elseif event == "PLAYER_FOCUS_CHANGED" or event == "PLAYER_ENTERING_WORLD" then
    if S.active then Stop() end   -- different focus / zoned: old timer no longer meaningful
  end
end)


---------------------------------------------------------------- Addon Suite 3000 integration
RegisterWithSuite = function()
  if not MageSuite then return end
  MageSuiteBarUnlocked = false
  MageSuite.Register("MageSheepFocus", {
    title = "Sheep Focus", shortTitle = "Sheep Focus",
    switch = {
      label = "Sheep timer and keys",
      help = "Off: no sheep icon and no alerts, and the two keys (and macros) do nothing. Your settings and key bindings are kept.",
      get = Enabled, set = SetEnabled,
      note = function() if keysDone ~= nil and keysDone ~= Enabled() then return "the keys change when combat ends" end end,
    },
    icon = "Interface\\Icons\\Spell_Nature_Polymorph", version = (function() local f = (C_AddOns and C_AddOns.GetAddOnMetadata) or _G.GetAddOnMetadata; return f and f("MageSheepFocus", "Version") or nil end)(),
    notes = "One key focuses your target, Polymorphs it and returns you to your previous target. A second key re-sheeps the focus. An animated sheep icon with a countdown and alerts tell you when the sheep breaks.",
    commands = { "/msf  - help", "/msf on | off", "/msf macro  - create the SheepFocus and SheepAgain macros", "/msf unlock | lock  - move the sheep icon", "/msf test  - fake timer" },
    options = {
      { type = "header", label = "Keys" },
      { type = "text", label = "Bind keys under Esc > Options > Keybindings > AddOns > Mage Sheep Focus, or create the two action bar macros below." },
      { type = "button", label = "Create macros", width = 170, func = function() SlashCmdList["MAGESHEEPFOCUS"]("macro") end },
      { type = "header", label = "Sheep icon and alerts" },
      { type = "toggle", label = "Play alert sounds", get = function() return Opt("sound", true) end,
        set = function(v) MageSheepFocusDB.sound = v end },
      { type = "stepper", label = "Warn when this many seconds are left", min = 0, max = 15, step = 1, fmt = "%ds",
        get = function() return Opt("warn", WARN_AT) end, set = function(v) MageSheepFocusDB.warn = v end },
      { type = "stepper", label = "Assumed sheep duration (if unreadable)", min = 8, max = 60, step = 2, fmt = "%ds",
        get = function() return Opt("duration", DEFAULT_DURATION) end, set = function(v) MageSheepFocusDB.duration = v end },
      { type = "toggle", label = "Unlock sheep icon (drag it, then untick)", get = function() return MageSuiteBarUnlocked end,
        set = function(v) MageSuiteBarUnlocked = v; SlashCmdList["MAGESHEEPFOCUS"](v and "unlock" or "lock") end },
      { type = "button", label = "Show test timer", func = function() SlashCmdList["MAGESHEEPFOCUS"]("test") end },
    },
  })
end

---------------------------------------------------------------- slash / macros
local function MakeMacro(macroName, body)
  if InCombatLockdown() then say("can't create macros in combat.") return end
  local idx = GetMacroIndexByName(macroName)
  if idx and idx > 0 then
    EditMacro(idx, macroName, nil, body)
  else
    local _, numChar = GetNumMacros()
    if numChar >= 18 then say("character macro slots are full.") return end
    CreateMacro(macroName, "INV_MISC_QUESTIONMARK", body, true)
  end
end

SLASH_MAGESHEEPFOCUS1 = "/msf"
SLASH_MAGESHEEPFOCUS2 = "/sheepfocus"
SlashCmdList["MAGESHEEPFOCUS"] = function(msg)
  msg = (msg or ""):lower()
  if msg == "on" or msg == "off" then
    SetEnabled(msg == "on"); say(msg == "on" and "on." or "off.")
  elseif msg == "test" and not Enabled() then
    say("switched off. /msf on switches it on again.")
  elseif msg == "macro" then
    MakeMacro("SheepFocus", "#showtooltip " .. SPELL .. "\n/click MageSheepFocusButton")
    MakeMacro("SheepAgain", "#showtooltip " .. SPELL .. "\n/click MageSheepResheepButton")
    say("macros 'SheepFocus' (focus+sheep+return) and 'SheepAgain' (resheep focus) are ready - drag them from /macro.")
  elseif msg == "unlock" then
    bar:EnableMouse(true); SetIcon(nil); bar.text:SetText("drag me"); bar.time:SetText("50"); bar.time:SetTextColor(1, 1, 1); ShowBar()
    say("drag the sheep icon, then '/msf lock'.")
  elseif msg == "lock" then
    bar:EnableMouse(false); if not S.active then HideBar() end
  elseif msg == "test" then
    Begin(); S.fake = true; Reveal()     -- fake timer: no focus needed, only the countdown
  else
    say("/msf macro  - create the two macros")
    say("/msf on | off  - switch the timer and the keys (now " .. (Enabled() and "on" or "off") .. ")")
    say("/msf unlock | lock  - move the sheep icon")
    say("/msf test  - start a fake timer")
    say("^ = sheep current target (new focus). Resheep key = resheep existing focus.")
    say("Or bind keys under Options > Keybindings > AddOns.")
  end
end
