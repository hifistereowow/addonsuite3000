-- MageIntel: keeps your group buffed with Arcane Intellect / Arcane Brilliance.
--  * Watches yourself and every group member that uses mana (warriors, rogues and death knights are skipped).
--  * Shows who is missing the buff or about to lose it, warns once when someone becomes unbuffed,
--    and gives you one button that casts the right spell (Brilliance for several people, Intellect for one).
--  * Buff checks are paused in combat (the game hides other players' buffs from addons there) and
--    resume right after. Nothing runs per frame.

local _, class = UnitClass("player")
if class ~= "MAGE" then return end

BINDING_HEADER_MAGEINTEL = "Mage Intel"
_G["BINDING_NAME_CLICK MageIntelButton:LeftButton"] = "Cast Intellect / Brilliance on the next unbuffed member"

local PREFIX = "|cff69ccf0MageIntel|r: "
local function say(m) print(PREFIX .. tostring(m)) end

local DEFAULTS = { enabled = true, sound = true, warnMin = 3, hideWhenOk = true, preferBrilliance = true, scroll = true, groupFilter = false }
local CONFIRM = 2.5     -- seconds a buff must stay missing before it counts (auras load late after zoning, casts and roster changes)
local CLASS_DEFAULT = { MAGE = true, PRIEST = true, WARLOCK = true, DRUID = true, PALADIN = true, SHAMAN = true, HUNTER = true,
                        WARRIOR = false, ROGUE = false, DEATHKNIGHT = false }
local CLASS_ORDER = { "MAGE", "PRIEST", "WARLOCK", "DRUID", "PALADIN", "SHAMAN", "HUNTER", "WARRIOR", "ROGUE" }

local function Opt(k) local v = MageIntelDB and MageIntelDB[k]; if v == nil then return DEFAULTS[k] end return v end
local function UsesMana(c)
  local t = MageIntelDB and MageIntelDB.classes
  if t and t[c] ~= nil then return t[c] end
  local d = CLASS_DEFAULT[c]; if d == nil then return true end return d
end
local function Plain(v) if issecretvalue and issecretvalue(v) then return nil end return v end

---------------------------------------------------------------- spells
local AI_IDS = { 27126, 10157, 10156, 1461, 1460, 1459 }        -- Arcane Intellect, best rank first
local AB_IDS = { 27127, 23028 }                                  -- Arcane Brilliance
local POWDER = 17020                                             -- Arcane Powder (Brilliance reagent)

local function Known(id)
  return (IsPlayerSpell and IsPlayerSpell(id)) or (C_SpellBook and C_SpellBook.IsSpellKnown and C_SpellBook.IsSpellKnown(id))
      or (IsSpellKnown and IsSpellKnown(id)) or false
end
local function NameOf(id)
  return (C_Spell and C_Spell.GetSpellName and C_Spell.GetSpellName(id)) or (GetSpellInfo and (GetSpellInfo(id))) or nil
end
local function FirstKnown(ids)
  for _, id in ipairs(ids) do if Known(id) then return id, NameOf(id) end end
end

local NAMES, BUFF_ICON = {}, 135932
local function BuildNames()
  wipe(NAMES)
  local seen = {}
  local function add(n) if n and not seen[n] then seen[n] = true; NAMES[#NAMES + 1] = n end end
  for _, id in ipairs(AI_IDS) do add(NameOf(id)) end
  for _, id in ipairs(AB_IDS) do add(NameOf(id)) end
  add("Arcane Intellect"); add("Arcane Brilliance")
  if Opt("scroll") then add("Intellect") end                     -- Scroll of Intellect
  local info = C_Spell and C_Spell.GetSpellInfo and C_Spell.GetSpellInfo(1459)
  if info and info.iconID then BUFF_ICON = info.iconID end
end

---------------------------------------------------------------- scanning
local GetByName = C_UnitAuras and C_UnitAuras.GetAuraDataBySpellName
local GetByIndex = C_UnitAuras and C_UnitAuras.GetAuraDataByIndex

-- returns found (true/false), remaining seconds (nil = unknown or no expiry)
local function Check(unit)
  local a
  if GetByName then
    for _, n in ipairs(NAMES) do
      a = GetByName(unit, n, "HELPFUL")
      if a then break end
    end
  elseif GetByIndex then
    local set = {}
    for _, n in ipairs(NAMES) do set[n] = true end
    for i = 1, 40 do
      local d = GetByIndex(unit, i, "HELPFUL")
      if not d then break end
      local nm = Plain(d.name)
      if nm and set[nm] then a = d; break end
    end
  end
  if not a then return false end
  local exp = Plain(a.expirationTime)
  if type(exp) == "number" and exp > 0 then return true, exp - GetTime() end
  return true, nil
end

-- is the unit close enough for the cast right now? (true / false / nil = unknown)
local function InCastRange(u, spellName)
  if UnitIsUnit(u, "player") then return true end
  if spellName then
    local r
    if C_Spell and C_Spell.IsSpellInRange then r = C_Spell.IsSpellInRange(spellName, u)
    elseif IsSpellInRange then r = IsSpellInRange(spellName, u) end
    if r == true or r == 1 then return true end
    if r == false or r == 0 then return false end
  end
  return UnitInRange(u) and true or false
end

-- group helpers with fallbacks for clients that only have the old party/raid functions
local function InRaidNow()
  if IsInRaid then return IsInRaid() end
  return (GetNumRaidMembers and GetNumRaidMembers() or 0) > 0
end
local function NumMembers()
  if GetNumGroupMembers then return GetNumGroupMembers() end
  local r = GetNumRaidMembers and GetNumRaidMembers() or 0
  if r > 0 then return r end
  return (GetNumPartyMembers and GetNumPartyMembers() or 0) + 1
end

-- raid group filter: when on (and you are in a raid) only members of the ticked raid groups are tracked
local function GroupAllowed(i)
  if not Opt("groupFilter") or not GetRaidRosterInfo then return true end
  local _, _, sub = GetRaidRosterInfo(i)
  if not sub then return true end
  local g = MageIntelDB and MageIntelDB.groups
  if g and g[sub] ~= nil then return g[sub] end
  return true
end

local function GroupUnits()
  local list = {}
  local n = NumMembers()
  if InRaidNow() then
    for i = 1, n do
      if GroupAllowed(i) then
        local u = "raid" .. i
        list[#list + 1] = UnitIsUnit(u, "player") and "player" or u
      end
    end
  else
    list[1] = "player"
    for i = 1, n - 1 do list[#list + 1] = "party" .. i end
  end
  return list
end

local state = { rows = {}, missing = {}, known = {}, alerted = {}, pending = false }

local function Scan()
  wipe(state.rows); wipe(state.missing)
  state.firstMiss = state.firstMiss or {}
  state.unconfirmed = false
  local now = GetTime()
  local seen = {}
  local warn = Opt("warnMin") * 60
  local _, aiName = FirstKnown(AI_IDS)
  for _, u in ipairs(GroupUnits()) do
    if UnitExists(u) and UnitIsConnected(u) and not UnitIsDeadOrGhost(u) then
      local _, c = UnitClass(u)
      if c and UsesMana(c) then
        local key = UnitName(u) or u
        seen[key] = true
        local found, remain = Check(u)
        local present = UnitIsUnit(u, "player") or (UnitIsVisible(u) and true or false)      -- same area, loaded
        local inRange = present and InCastRange(u, aiName)
        local need = false
        if not present then
          state.firstMiss[key] = nil                       -- cannot see them: their auras cannot be trusted, so never report them
        elseif not found then
          state.firstMiss[key] = state.firstMiss[key] or now
          if now - state.firstMiss[key] >= CONFIRM then need = true else state.unconfirmed = true end
        else
          state.firstMiss[key] = nil
          need = (remain and remain > 0 and remain < warn) and true or false
        end
        local row = { unit = u, name = UnitName(u), class = c, need = need, remain = remain, range = inRange, present = present, found = found }
        state.rows[#state.rows + 1] = row
        if need then state.missing[#state.missing + 1] = row end
      end
    end
  end
  for k in pairs(state.firstMiss) do if not seen[k] then state.firstMiss[k] = nil end end
end

---------------------------------------------------------------- UI
local ui = {}
local ClassColor = function(c)
  local col = RAID_CLASS_COLORS and RAID_CLASS_COLORS[c]
  return col and ("|c" .. col.colorStr) or "|cffffffff"
end

local CLASSIC_H = 134            -- height of the Miami / plain window (room for four names, "+N more" and the line below)

local function Build()
  local T = MageSuite and MageSuite.Theme
  local FC = MageSuite and MageSuite.FirstClass
  local themed = T and T.Enabled()
  local f = CreateFrame("Frame", "MageIntelFrame", UIParent, "BackdropTemplate")
  f:SetSize(250, CLASSIC_H)
  f:SetPoint("CENTER", UIParent, "CENTER", 0, 140)
  f:SetFrameStrata("MEDIUM"); f:SetClampedToScreen(true); f:SetMovable(true)
  f:EnableMouse(true); f:RegisterForDrag("LeftButton")
  f:SetScript("OnDragStart", function(self) if IsShiftKeyDown() then self:StartMoving() end end)
  f:SetScript("OnDragStop", function(self)
    self:StopMovingOrSizing()
    local p, _, rp, x, y = self:GetPoint()
    MageIntelDB.pos = { p, rp, x, y }
  end)
  -- First Class look (the drive scene with a neon title and a glass panel, see MageSuite/ThemeFC.lua). If it cannot be built
  -- the window falls back to the Miami look (or the plain one) and says why.
  local fcui, FM
  if FC and FC.Active and FC.Active() and FC.BuildMI then
    local res, err = FC.BuildMI(f)
    if res then fcui, FM = res, FC.MI
    else
      f:SetSize(250, CLASSIC_H)
      say("the First Class look could not be built (" .. tostring(err) .. "). Using the Miami look.")
    end
  end
  if fcui then
    -- (the pictures are the window)
  elseif themed then
    T.Skin(f)
  else
    f:SetBackdrop({ bgFile = "Interface\\Buttons\\WHITE8X8", edgeFile = "Interface\\Buttons\\WHITE8X8", edgeSize = 1 })
    f:SetBackdropColor(0.05, 0.03, 0.1, 0.9); f:SetBackdropBorderColor(0.4, 0.8, 0.95, 1)
  end
  if MageIntelDB.pos then
    local p = MageIntelDB.pos
    f:ClearAllPoints(); f:SetPoint(p[1], UIParent, p[2], p[3], p[4])
  end
  -- everything that is read goes into P. In the First Class look that is a frame above the artwork.
  local P = f
  if fcui then P = CreateFrame("Frame", nil, f); P:SetAllPoints(f); P:SetFrameLevel(fcui.level) end

  if not fcui then                                              -- (in the First Class look the title is part of the picture)
    f.title = f:CreateFontString(nil, "OVERLAY", "GameFontNormal")
    f.title:SetPoint("TOP", 0, -8); f.title:SetText("Intellect")
    if themed then T.Title(f.title) end
  end

  local b = CreateFrame("Button", "MageIntelButton", f, "SecureActionButtonTemplate")
  b:SetSize(44, 44)
  if fcui then
    b:SetPoint("TOPLEFT", f, "TOPLEFT", FM.button.x, -FM.button.y); b:SetFrameLevel(fcui.level + 2)
  else
    b:SetPoint("TOPLEFT", 14, -34)
  end
  b:RegisterForClicks("AnyUp", "AnyDown")
  b:SetAttribute("type", "macro")
  b.icon = b:CreateTexture(nil, "ARTWORK"); b.icon:SetAllPoints(); b.icon:SetTexCoord(0.07, 0.93, 0.07, 0.93)
  b.hl = b:CreateTexture(nil, "HIGHLIGHT"); b.hl:SetAllPoints(); b.hl:SetColorTexture(1, 1, 1, 0.2)
  if fcui then
    b.border = FC.IconButton(b)                                 -- (rounded frame and glow; the colour is set in Refresh like the classic border)
  else
    b.border = CreateFrame("Frame", nil, b, "BackdropTemplate"); b.border:SetAllPoints()
    b.border:SetBackdrop({ edgeFile = "Interface\\Buttons\\WHITE8X8", edgeSize = 2 })
    b.border:SetBackdropBorderColor(1, 0.25, 0.4, 1)
  end
  b.count = b:CreateFontString(nil, "OVERLAY"); b.count:SetFont(STANDARD_TEXT_FONT, 14, "OUTLINE")
  b.count:SetPoint("BOTTOMRIGHT", fcui and -5 or -3, fcui and 5 or 3)
  ui.btn = b

  if fcui then
    f.names = P:CreateFontString(nil, "OVERLAY"); FC.Font(f.names, 12)
    f.names:SetTextColor(FC.txt[1], FC.txt[2], FC.txt[3])
    f.names:SetShadowColor(0, 0, 0, 0.9); f.names:SetShadowOffset(1, -1)          -- (dark class colours stay readable)
    f.names:SetPoint("TOPLEFT", f, "TOPLEFT", FM.names.x, -FM.names.y); f.names:SetWidth(FM.names.w)
  else
    f.names = f:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
    f.names:SetPoint("TOPLEFT", b, "TOPRIGHT", 10, 0); f.names:SetWidth(170)
  end
  f.names:SetJustifyH("LEFT"); f.names:SetJustifyV("TOP")
  f.names:SetSpacing(fcui and 1 or 2)
  if fcui then
    f.info = P:CreateFontString(nil, "OVERLAY"); FC.Font(f.info, 10)
    f.info:SetTextColor(FC.muted[1], FC.muted[2], FC.muted[3])
    f.info:SetPoint("TOPLEFT", f, "TOPLEFT", FM.info.x, -FM.info.y); f.info:SetWidth(FM.info.w); f.info:SetWordWrap(false)
  else
    f.info = f:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    f.info:SetPoint("BOTTOMLEFT", 14, 8); f.info:SetWidth(224)
  end
  f.info:SetJustifyH("LEFT")
  ui.f = f
  f:Hide()

  -- one-time top-of-screen alert
  local a = CreateFrame("Frame", nil, UIParent); a:SetSize(10, 10); a:SetPoint("TOP", 0, -140); a:SetFrameStrata("HIGH"); a:Hide()
  a.text = a:CreateFontString(nil, "OVERLAY"); a.text:SetFont(STANDARD_TEXT_FONT, 26, "OUTLINE"); a.text:SetPoint("CENTER")
  if themed then a.text:SetTextColor(T.cyan[1], T.cyan[2], T.cyan[3]); a.text:SetShadowColor(T.pink[1], T.pink[2], T.pink[3], 1); a.text:SetShadowOffset(2, -2)
  else a.text:SetTextColor(0.4, 0.8, 1) end
  ui.alert = a
  if themed and not fcui then T.Touch(f) end
end

local function Alert(msg)
  if not ui.alert then return end
  ui.alert.text:SetText(msg); ui.alert:Show()
  ui.alertToken = (ui.alertToken or 0) + 1
  local token = ui.alertToken
  C_Timer.After(3, function() if ui.alertToken == token then ui.alert:Hide() end end)
end

local function Format(r)
  local t = ClassColor(r.class) .. (r.name or "?") .. "|r"
  if r.found and r.remain then t = t .. " |cffffb333" .. math.max(0, math.floor(r.remain / 60 + 0.5)) .. "m|r" end
  if not r.present then t = t .. " |cff888888(away)|r" elseif not r.range then t = t .. " |cff888888(far)|r" end
  return t
end

local function Refresh()
  if not ui.f then return end
  local n = #state.missing
  if n == 0 then
    if Opt("hideWhenOk") then ui.f:Hide() else
      ui.f:Show(); ui.f.names:SetText("|cff40ff40Everyone is buffed|r"); ui.f.info:SetText("")
      ui.btn.count:SetText(""); ui.btn.border:SetBackdropBorderColor(0.2, 1, 0.75, 1)
      ui.btn.icon:SetTexture(BUFF_ICON); ui.btn.icon:SetDesaturated(true)
    end
    return
  end
  ui.f:Show()
  ui.btn.icon:SetTexture(BUFF_ICON); ui.btn.icon:SetDesaturated(not state.canCast)     -- grey = nobody to cast on right now
  if state.canCast then ui.btn.border:SetBackdropBorderColor(0.2, 1, 0.75, 1) else ui.btn.border:SetBackdropBorderColor(1, 0.25, 0.5, 1) end
  ui.btn.count:SetText(n > 1 and n or "")
  local lines = {}
  for i = 1, math.min(n, 4) do lines[#lines + 1] = Format(state.missing[i]) end
  if n > 4 then lines[#lines + 1] = "|cffaaaaaa+" .. (n - 4) .. " more|r" end
  ui.f.names:SetText(table.concat(lines, "\n"))
  ui.f.info:SetText(state.info or "")
end

-- decide the cast (secure attributes may only change out of combat)
local function ApplyButton()
  local inRangeMissing, first = 0, nil
  for _, r in ipairs(state.missing) do
    if r.range then inRangeMissing = inRangeMissing + 1; first = first or r end
  end
  local nearest = state.missing[1]
  local abId, abName = FirstKnown(AB_IDS)
  local aiId, aiName = FirstKnown(AI_IDS)
  local GetCount = (C_Item and C_Item.GetItemCount) or GetItemCount
  local powder = (GetCount and GetCount(POWDER)) or 0
  local macro, info
  if #state.missing == 0 then
    macro, info = "", ""
  elseif inRangeMissing == 0 then
    macro = ""
    info = "|cffff8888Nobody in range:|r move closer to " .. (nearest.name or "?")
  elseif abName and powder > 0 and (inRangeMissing >= 2 or (Opt("preferBrilliance") and inRangeMissing >= 1 and not aiName)) then
    macro = "/cast " .. abName
    info = ("Click: |cff66ccff%s|r (%d in range, %d powder)"):format(abName, inRangeMissing, powder)
  elseif aiName then
    macro = ("/cast [@%s,help,nodead] %s"):format(first.unit, aiName)
    info = ("Click: |cff66ccff%s|r on %s"):format(aiName, first.name or "?")
  elseif abName then
    macro = "/cast " .. abName; info = "Click: " .. abName .. " |cffff8888(no Arcane Powder)|r"
  else
    macro, info = "", "|cffff8888You don't know Arcane Intellect|r"
  end
  state.info = info
  state.canCast = macro ~= ""
  ui.btn:SetAttribute("macrotext", macro)
end

local Later
local function Update()
  if InCombatLockdown() then state.pending = true return end       -- other players' buffs are hidden in combat (and the cast button is a secure one)
  state.pending = false
  state.applied = Opt("enabled") and true or false
  if not state.applied then if ui.f then ui.f:Hide() end return end
  Scan()
  if state.unconfirmed then Later(CONFIRM + 0.3) end              -- look again once a "missing" has had time to be real
  ApplyButton()
  -- warn once for each member who newly needs the buff
  local fresh = {}
  for _, r in ipairs(state.missing) do
    local key = UnitGUID(r.unit) or r.name
    if not state.alerted[key] then fresh[#fresh + 1] = r.name or "?" end
    state.alerted[key] = true
  end
  local still = {}
  for _, r in ipairs(state.missing) do still[UnitGUID(r.unit) or r.name] = true end
  for k in pairs(state.alerted) do if not still[k] then state.alerted[k] = nil end end
  if #fresh > 0 then
    Alert("INTELLECT: " .. table.concat(fresh, ", ", 1, math.min(#fresh, 3)) .. (#fresh > 3 and " +" or ""))
    if Opt("sound") then PlaySound(8959) end
  end
  Refresh()
end

---------------------------------------------------------------- events
local timerSet
Later = function(d)
  if timerSet then return end
  timerSet = true
  C_Timer.After(d or 0.6, function() timerSet = false; Update() end)
end

local function IsGroupUnit(u) return type(u) == "string" and (u == "player" or u:find("^party") or u:find("^raid")) end

local ev = CreateFrame("Frame")
-- every event is registered inside pcall: a name this client doesn't know is skipped instead of aborting the addon
for _, e in ipairs({ "PLAYER_LOGIN", "PLAYER_REGEN_ENABLED", "PLAYER_ENTERING_WORLD", "SPELLS_CHANGED",
                     "BAG_UPDATE_DELAYED", "UNIT_AURA",
                     "GROUP_ROSTER_CHANGED", "PARTY_MEMBERS_CHANGED", "RAID_ROSTER_UPDATE", "PARTY_MEMBER_ENABLE" }) do
  pcall(ev.RegisterEvent, ev, e)
end
pcall(ev.RegisterUnitEvent, ev, "UNIT_SPELLCAST_SUCCEEDED", "player")
ev:SetScript("OnEvent", function(_, event, unit)
  if event ~= "PLAYER_LOGIN" and event ~= "PLAYER_REGEN_ENABLED" and not Opt("enabled") then return end      -- switched off: nothing to watch
  if event == "PLAYER_LOGIN" then
    MageIntelDB = MageIntelDB or {}
    if MageSuite then MageIntel_RegisterSuite() end                 -- register first, so the page exists even if something below fails
    local ok, err = pcall(function() BuildNames(); Build() end)
    if not ok then say("|cffff4040setup error:|r " .. tostring(err)) end
    say("loaded. Type /intel (or /mi) for status.")
    -- while the window is up, re-check every 2s so range changes update the button; otherwise every 16s (expiring buffs)
    local n = 0
    C_Timer.NewTicker(2, function()
      n = n + 1
      if InCombatLockdown() then return end
      if (ui.f and ui.f:IsShown()) or n % 8 == 0 then Update() end
    end)
    Later(1.5)
  elseif event == "UNIT_SPELLCAST_SUCCEEDED" then
    Later(0.4)                                                    -- after a cast, move on to the next member
  elseif event == "UNIT_AURA" then
    if IsGroupUnit(unit) then Later(1.0) end
  elseif event == "SPELLS_CHANGED" then
    BuildNames(); Later(0.5)
  else
    Later(0.5)
  end
end)

---------------------------------------------------------------- options + slash
function MageIntel_RegisterSuite()
  local opts = {
    { type = "header", label = "Tracking" },
    { type = "toggle", label = "Warning sound", get = function() return Opt("sound") end, set = function(v) MageIntelDB.sound = v end },
    { type = "toggle", label = "Hide window when everyone is buffed", get = function() return Opt("hideWhenOk") end,
      set = function(v) MageIntelDB.hideWhenOk = v; Update() end },
    { type = "toggle", label = "Count Scroll of Intellect as buffed", get = function() return Opt("scroll") end,
      set = function(v) MageIntelDB.scroll = v; BuildNames(); Update() end },
    { type = "stepper", label = "Rebuff when under (minutes)", min = 0, max = 15, step = 1, fmt = "%d",
      get = function() return Opt("warnMin") end, set = function(v) MageIntelDB.warnMin = v; Update() end },
    { type = "header", label = "Classes that need Intellect" },
    { type = "text", label = "Switch off classes that do not use mana. Warriors and rogues are off by default." },
  }
  for _, c in ipairs(CLASS_ORDER) do
    local label = (LOCALIZED_CLASS_NAMES_MALE and LOCALIZED_CLASS_NAMES_MALE[c]) or c:sub(1, 1) .. c:sub(2):lower()
    opts[#opts + 1] = { type = "toggle", label = label, get = function() return UsesMana(c) end,
      set = function(v) MageIntelDB.classes = MageIntelDB.classes or {}; MageIntelDB.classes[c] = v; Update() end }
  end
  opts[#opts + 1] = { type = "header", label = "Raid groups" }
  opts[#opts + 1] = { type = "toggle", label = "Only track the groups ticked below", tip = "In a raid, members of unticked groups are ignored. In a 5-man party nothing changes.",
    get = function() return Opt("groupFilter") end, set = function(v) MageIntelDB.groupFilter = v; Update() end }
  local chips = {}
  for i = 1, 8 do
    chips[i] = { label = "Group " .. i,
      get = function() local g = MageIntelDB and MageIntelDB.groups; return not (g and g[i] == false) end,
      set = function(v) MageIntelDB.groups = MageIntelDB.groups or {}; MageIntelDB.groups[i] = v; Update() end }
  end
  opts[#opts + 1] = { type = "chips", items = chips, perRow = 8 }
  opts[#opts + 1] = { type = "text", label = "Click a group to switch it on or off. The groups follow the raid roster, your own group counts like any other." }
  opts[#opts + 1] = { type = "header", label = "Window" }
  opts[#opts + 1] = { type = "button", label = "Reset position", func = function()
      MageIntelDB.pos = nil
      if ui.f then ui.f:ClearAllPoints(); ui.f:SetPoint("CENTER", UIParent, "CENTER", 0, 140) end end }
  opts[#opts + 1] = { type = "button", label = "Check group now", func = function() Update(); if ui.f and not ui.f:IsShown() then say("everyone is buffed") end end }
  MageSuite.Register("MageIntel", {
    title = "Intellect Buffs", shortTitle = "Intellect Buffs",
    icon = "Interface\\Icons\\Spell_Holy_MagicalSentry", version = (function() local f = (C_AddOns and C_AddOns.GetAddOnMetadata) or _G.GetAddOnMetadata; return f and f("MageIntel", "Version") or nil end)(),
    notes = "Watches Arcane Intellect and Arcane Brilliance on you and your group, skips classes that do not use mana, warns you when someone needs a rebuff and gives you one button to cast it.",
    commands = { "/intel  (or /mi)  - status", "/mi on | off", "/mi check", "/mi list  - who is tracked", "/mi groups 1 2 3  - track only these raid groups", "/mi groups all  - track every group", "/mi debug  - why someone counts as missing", "Shift+drag the window to move it" },
    switch = {
      label = "Buff tracking",
      help = "Off: nobody is tracked, the window and the cast button stay hidden. Your settings are kept.",
      get = function() return Opt("enabled") and true or false end,
      set = function(v) MageIntelDB.enabled = v and true or false; Update() end,
      note = function() if state.applied ~= nil and state.applied ~= (Opt("enabled") and true or false) then return "applies when combat ends" end end,
    },
    options = opts,
  })
end

SLASH_MAGEINTEL1 = "/mi"
SLASH_MAGEINTEL2 = "/intel"
SLASH_MAGEINTEL3 = "/mageintel"
SlashCmdList.MAGEINTEL = function(msg)
  msg = (msg or ""):lower()
  if msg == "on" or msg == "off" then
    MageIntelDB.enabled = (msg == "on"); Update(); say(msg == "on" and "on." or "off.")
  elseif msg == "list" then
    Scan()
    if #state.rows == 0 then say("nobody tracked") end
    for _, r in ipairs(state.rows) do
      say(("%s (%s): %s%s"):format(r.name or "?", r.class, r.found and "buffed" or "|cffff4040missing|r",
          r.remain and (" " .. math.floor(r.remain / 60 + 0.5) .. "m left") or ""))
    end
  elseif msg:find("^groups") then
    local arg = msg:gsub("^groups%s*", "")
    if arg == "all" or arg == "" then
      MageIntelDB.groupFilter = false; say("tracking every raid group")
    else
      MageIntelDB.groups = {}
      for i = 1, 8 do MageIntelDB.groups[i] = false end
      for d in arg:gmatch("%d") do local g = tonumber(d); if g >= 1 and g <= 8 then MageIntelDB.groups[g] = true end end
      MageIntelDB.groupFilter = true
      local on = {}
      for i = 1, 8 do if MageIntelDB.groups[i] then on[#on + 1] = i end end
      say("tracking raid groups " .. table.concat(on, ", ") .. " only")
    end
    Update()
  elseif msg == "debug" then
    Scan()
    local t = GetTime()
    say(("in raid: %s, groups filter: %s, tracked %d"):format(tostring(InRaidNow()), tostring(Opt("groupFilter")), #state.rows))
    for _, r in ipairs(state.rows) do
      local fm = state.firstMiss and state.firstMiss[r.name or r.unit]
      say(("%s (%s): buff=%s here=%s range=%s missing-for=%s counts-as-missing=%s"):format(r.name or "?", r.unit, tostring(r.found), tostring(r.present),
          tostring(r.range), fm and (string.format("%.1fs", t - fm)) or "-", tostring(r.need)))
    end
  elseif msg == "check" then
    Update(); say(#state.missing .. " need a buff")
  else
    say(("%s, %d tracked, %d need a buff. /mi list, /mi check"):format(Opt("enabled") and "on" or "off", #state.rows, #state.missing))
  end
  if InCombatLockdown() then say("(buff checks resume after combat)") end
end
