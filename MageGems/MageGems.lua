-- MageGems: one button that conjures the next missing mana gem.
--  * Shows the gem it will conjure next, how many are missing, and whether your mana covers all of them.
--  * Hides itself when every gem you can conjure is in your bags, and comes back when one is missing.
--  * Left click (or the keybind) casts. Shift+drag moves it.
-- Secure buttons can't be changed in combat, so everything that touches the button waits until combat ends.
-- The ON/OFF button on the addon's page (and /mg on|off): off = the button is hidden, its key does nothing and the bags are not scanned.

local _, class = UnitClass("player")
if class ~= "MAGE" then return end

local PREFIX = "|cff69ccf0MageGems|r: "
local function say(m) print(PREFIX .. tostring(m)) end
local function Opt(k, d) local v = MageGemsDB and MageGemsDB[k]; if v == nil then return d end return v end
local function Enabled() return Opt("enabled", true) and true or false end

-- best gem first. IDs are a fallback: the spell is looked up by name first.
local GEMS = {
  { name = "Conjure Mana Emerald", spell = 27101, item = 22044, gem = "Mana Emerald" },
  { name = "Conjure Mana Ruby",    spell = 10054, item = 8008,  gem = "Mana Ruby" },
  { name = "Conjure Mana Citrine", spell = 10053, item = 8007,  gem = "Mana Citrine" },
  { name = "Conjure Mana Jade",    spell = 3552,  item = 5513,  gem = "Mana Jade" },
  { name = "Conjure Mana Agate",   spell = 759,   item = 5514,  gem = "Mana Agate" },
}

---------------------------------------------------------------- helpers
local function SpellInfo(g)
  local info = C_Spell and C_Spell.GetSpellInfo and C_Spell.GetSpellInfo(g.name)
  local id = (info and info.spellID) or g.spell
  local known = (IsPlayerSpell and IsPlayerSpell(id))
             or (C_SpellBook and C_SpellBook.IsSpellKnown and C_SpellBook.IsSpellKnown(id))
             or (IsSpellKnown and IsSpellKnown(id)) or false
  return id, known and true or false
end

local function Count(g)
  local GetCount = (C_Item and C_Item.GetItemCount) or GetItemCount
  local n = GetCount(g.item) or 0
  if n == 0 then n = GetCount(g.gem) or 0 end
  return n
end

local function ManaCost(id)
  local costs = C_Spell and C_Spell.GetSpellPowerCost and C_Spell.GetSpellPowerCost(id)
  if type(costs) == "table" then
    for _, c in ipairs(costs) do
      if c.type == 0 then return c.cost or c.minCost or 0 end
    end
  end
  return 0
end

local function Plain(v) if issecretvalue and issecretvalue(v) then return nil end return v end

---------------------------------------------------------------- the button
local btn = CreateFrame("Button", "MageGemsButton", UIParent, "SecureActionButtonTemplate,BackdropTemplate")
btn:SetSize(46, 46)
btn:SetPoint("CENTER", UIParent, "CENTER", 0, -180)
btn:RegisterForClicks("AnyUp", "AnyDown")
btn:SetAttribute("type", "spell")
btn:SetMovable(true); btn:SetClampedToScreen(true); btn:RegisterForDrag("LeftButton")
btn:SetBackdrop({ edgeFile = "Interface\\Buttons\\WHITE8X8", edgeSize = 2 })
btn:SetBackdropBorderColor(0.41, 0.8, 0.94, 1)
btn:SetHighlightTexture("Interface\\Buttons\\ButtonHilight-Square", "ADD")
btn.icon = btn:CreateTexture(nil, "ARTWORK")
btn.icon:SetPoint("TOPLEFT", 2, -2); btn.icon:SetPoint("BOTTOMRIGHT", -2, 2)
btn.icon:SetTexCoord(0.07, 0.93, 0.07, 0.93)
btn.count = btn:CreateFontString(nil, "OVERLAY")
btn.count:SetFont(STANDARD_TEXT_FONT, 12, "OUTLINE"); btn.count:SetPoint("TOPRIGHT", -3, -3)
btn.need = btn:CreateFontString(nil, "OVERLAY")          -- missing mana, centred inside the icon
btn.need:SetFont(STANDARD_TEXT_FONT, 16, "OUTLINE"); btn.need:SetPoint("CENTER", 0, 0)
btn.need:SetShadowOffset(1, -1); btn.need:SetShadowColor(0, 0, 0, 1)
btn.line1 = btn:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
btn.line1:SetPoint("TOP", btn, "BOTTOM", 0, -3)
btn.line2 = btn:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
btn.line2:SetPoint("TOP", btn.line1, "BOTTOM", 0, -1)
btn.line3 = btn:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
btn.line3:SetPoint("TOP", btn.line2, "BOTTOM", 0, -1)
-- solid backdrop behind the three text lines (sized to the visible text)
btn.textbg = btn:CreateTexture(nil, "BACKGROUND")
btn.textbg:SetColorTexture(0, 0, 0, 1)
btn.textbg:SetPoint("TOP", btn.line1, "TOP", 0, 4)
local function FitBg()
  local last, w = btn.line1, btn.line1:GetStringWidth()
  for _, l in ipairs({ btn.line2, btn.line3 }) do
    if (l:GetText() or "") ~= "" then last = l; w = math.max(w, l:GetStringWidth()) end
  end
  btn.textbg:ClearAllPoints()
  btn.textbg:SetPoint("TOP", btn.line1, "TOP", 0, 4)
  btn.textbg:SetPoint("BOTTOM", last, "BOTTOM", 0, -4)
  btn.textbg:SetWidth(math.max(w, 46) + 14)
end
btn.FitBg = FitBg

-- Miami colours (applied once, when MageSuite's theme is available and enabled)
local COL_OK, COL_BAD, COL_IDLE, COL_NEED = { 0.25, 1, 0.25 }, { 1, 0.25, 0.25 }, { 0.41, 0.8, 0.94 }, { 1, 0.25, 0.25 }
local styled
local function Style()
  if styled then return end
  local T = MageSuite and MageSuite.Theme
  if not (T and T.Enabled()) then return end
  styled = true
  COL_OK, COL_BAD, COL_IDLE, COL_NEED = T.mint, T.pink, T.cyan, T.pink
  btn.textbg:SetColorTexture(0.07, 0.01, 0.16, 1)
  local top = btn:CreateTexture(nil, "BORDER"); top:SetColorTexture(T.pink[1], T.pink[2], T.pink[3], 1)
  top:SetPoint("TOPLEFT", btn.textbg, "TOPLEFT"); top:SetPoint("TOPRIGHT", btn.textbg, "TOPRIGHT"); top:SetHeight(1)
  local bot = btn:CreateTexture(nil, "BORDER"); bot:SetColorTexture(T.cyan[1], T.cyan[2], T.cyan[3], 1)
  bot:SetPoint("BOTTOMLEFT", btn.textbg, "BOTTOMLEFT"); bot:SetPoint("BOTTOMRIGHT", btn.textbg, "BOTTOMRIGHT"); bot:SetHeight(1)
  btn.need:SetShadowColor(T.pink[1], T.pink[2], T.pink[3], 1)
end

-- gentle pulse while a gem is missing
btn.pulse = btn:CreateAnimationGroup(); btn.pulse:SetLooping("BOUNCE")
do
  local a = btn.pulse:CreateAnimation("Alpha")
  if a.SetFromAlpha then a:SetFromAlpha(1); a:SetToAlpha(0.65) elseif a.SetChange then a:SetChange(-0.35) end
  a:SetDuration(0.9); a:SetSmoothing("IN_OUT")
end

btn:SetScript("OnDragStart", function(self)
  if IsShiftKeyDown() and not InCombatLockdown() then self:StartMoving() end
end)
btn:SetScript("OnDragStop", function(self)
  self:StopMovingOrSizing()
  local p, _, rp, x, y = self:GetPoint()
  MageGemsDB.pos = { p, rp, x, y }
end)

---------------------------------------------------------------- state
local state = { missing = {}, total = 0, pending = false }

local function Scan()
  local missing, total = {}, 0
  for _, g in ipairs(GEMS) do
    local id, known = SpellInfo(g)
    if known and Count(g) == 0 then
      local cost = ManaCost(id)
      missing[#missing + 1] = { g = g, id = id, cost = cost }
      total = total + cost
    end
  end
  return missing, total
end

-- Current mana as a plain number, or nil. Tries, in order:
--   1) UnitPower                       (fails when the client hides power values from addons)
--   2) UnitPowerPercent * UnitPowerMax (percent API that may stay readable)
--   3) the player power bar / status bar widgets of the default UI cannot be read either, so give up
local function CurrentMana()
  local v = UnitPower("player", 0)
  v = Plain(v)
  if type(v) == "number" then return v, "UnitPower" end
  if UnitPowerPercent then
    local max = Plain(UnitPowerMax("player", 0))
    if type(max) == "number" and max > 0 then
      local scale = CurveConstants and CurveConstants.ScaleTo100
      local ok, pct = pcall(UnitPowerPercent, "player", 0, false, scale)
      if not ok then ok, pct = pcall(UnitPowerPercent, "player", 0) end
      pct = ok and Plain(pct) or nil
      if type(pct) == "number" then
        if scale or pct > 1 then pct = pct / 100 end
        return math.floor(pct * max + 0.5), "UnitPowerPercent"
      end
    end
  end
  return nil
end

local last = { n = -1, p = -1, total = -1, cost = -1, show = nil, nm = nil }

-- "not enough mana" without needing the mana number (works even if the client hides power values from addons)
local function NoMana(id)
  if C_Spell and C_Spell.IsSpellUsable then
    local usable, insufficient = C_Spell.IsSpellUsable(id)
    return insufficient and true or false
  end
  return false
end


-- Mana bar above the icon. StatusBar and FontString accept hidden ("secret") values, so this works
-- even when the client will not let the addon read or calculate with the player's mana.
local bar = CreateFrame("StatusBar", nil, btn)
bar:SetPoint("BOTTOMLEFT", btn, "TOPLEFT", 0, 3); bar:SetPoint("BOTTOMRIGHT", btn, "TOPRIGHT", 0, 3)
bar:SetHeight(10)
bar:SetStatusBarTexture("Interface\\Buttons\\WHITE8X8")
bar:SetStatusBarColor(0.1, 0.4, 1)
btn:HookScript("OnShow", function() local T = MageSuite and MageSuite.Theme; if T and T.Enabled() then bar:SetStatusBarColor(T.cyan[1], T.cyan[2], T.cyan[3]) end end)
bar.bg = bar:CreateTexture(nil, "BACKGROUND"); bar.bg:SetAllPoints(); bar.bg:SetColorTexture(0, 0, 0, 0.7)
bar.text = bar:CreateFontString(nil, "OVERLAY")
bar.text:SetFont(STANDARD_TEXT_FONT, 9, "OUTLINE"); bar.text:SetPoint("CENTER", 0, 0)
local function UpdateBar()
  if not Opt("showMana", true) then bar:Hide(); return end
  bar:Show()
  pcall(function()
    bar:SetMinMaxValues(0, UnitPowerMax("player", 0))
    bar:SetValue(UnitPower("player", 0))
  end)
  local ok = false
  if UnitPowerPercent then
    ok = pcall(function()
      local scale = CurveConstants and CurveConstants.ScaleTo100
      bar.text:SetFormattedText("%d%%", UnitPowerPercent("player", 0, false, scale))
    end)
  end
  if not ok then
    ok = pcall(function()
      local m = UnitPowerMax("player", 0)
      if issecretvalue and (issecretvalue(m) or issecretvalue(UnitPower("player", 0))) then error("secret") end
      bar.text:SetText(math.floor(UnitPower("player", 0) / m * 100 + 0.5) .. "%")
    end)
  end
  if not ok then bar.text:SetText("") end
end
btn:HookScript("OnShow", UpdateBar)

local function UpdateText(force)
  local missing, total = state.missing, state.total
  local n = #missing
  if n == 0 then return end
  local cur = missing[1]
  local show = Opt("showMana", true)
  local p = show and CurrentMana() or false
  local nm = (show and not p) and NoMana(cur.id) or false
  -- nothing changed since the last update: no string work at all
  if not force and last.n == n and last.p == p and last.total == total and last.cost == cur.cost
     and last.show == show and last.nm == nm then return end
  last.n, last.p, last.total, last.cost, last.show, last.nm = n, p, total, cur.cost, show, nm

  btn.count:SetText(n)
  btn.line1:SetText(n == 1 and "1 gem missing" or (n .. " gems missing"))
  if show then
    local cost = cur.cost
    local ready, needText
    if p then
      ready = p >= cost
      needText = (not ready) and (cost - p) or nil              -- exact mana still missing
    else
      ready = not nm                                            -- number unavailable: use the game's own "not enough mana" flag
      needText = (not ready) and (cost > 0 and cost or "!") or nil -- show the gem's cost instead
    end
    if ready then
      btn.need:SetText("")
      btn.line2:SetText(cost > 0 and ("|cff40ff40Ready|r  (" .. cost .. " mana)") or "|cff40ff40Ready|r")
    else
      btn.need:SetText(needText)
      if p then
        btn.need:SetTextColor(COL_NEED[1], COL_NEED[2], COL_NEED[3])   -- exact missing mana
        btn.line2:SetText("")
      else
        btn.need:SetTextColor(1, 0.7, 0.2)                           -- only the gem's cost is known
        btn.line2:SetText("|cffffb333cost " .. cost .. " (current mana unreadable)|r")
      end
    end
    if p and n > 1 and total > cost then
      btn.line3:SetText(("All %d: %d mana  %s"):format(n, total, p >= total and "|cff40ff40ok|r" or ("|cffff4040need " .. (total - p) .. " more|r")))
    else
      btn.line3:SetText("")
    end
    btn.icon:SetDesaturated(not ready)
    local c = ready and COL_OK or COL_BAD; btn:SetBackdropBorderColor(c[1], c[2], c[3], 1)
  else
    btn.need:SetText("")
    btn.line2:SetText(""); btn.line3:SetText("")
    btn.icon:SetDesaturated(false); btn:SetBackdropBorderColor(COL_IDLE[1], COL_IDLE[2], COL_IDLE[3], 1)
  end
  btn.FitBg()
end

local applied                                    -- the switch as the button shows it (the button can only change out of combat)
local function Apply()
  Style()
  if InCombatLockdown() then state.pending = true return end
  state.pending = false
  applied = Enabled()
  if not applied then                              -- switched off: nothing on screen, the key has nothing to press
    state.missing, state.total = {}, 0
    btn.pulse:Stop(); btn:SetAttribute("type", nil); btn:Hide()
    return
  end
  btn:SetAttribute("type", "spell")
  state.missing, state.total = Scan()
  if #state.missing == 0 then
    btn.pulse:Stop()
    btn:Hide()
    return
  end
  local first = state.missing[1]
  btn:SetAttribute("type", "spell")
  btn:SetAttribute("spell", first.g.name)
  local tex = C_Spell and C_Spell.GetSpellTexture and C_Spell.GetSpellTexture(first.id)
  btn.icon:SetTexture(tex or "Interface\\Icons\\INV_Misc_Gem_Variety_02")
  btn:Show()
  if not btn.pulse:IsPlaying() then btn.pulse:Play() end
  UpdateText(true)
end

btn:SetScript("OnEnter", function(self)
  GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
  GameTooltip:SetText("Mage Gems", 1, 0.82, 0)
  for _, m in ipairs(state.missing) do
    local c = ManaCost(m.id)
    GameTooltip:AddLine(("%s%s"):format(m.g.gem, c > 0 and ("  (" .. c .. " mana)") or ""), 1, 1, 1)
  end
  GameTooltip:AddLine(" ")
  GameTooltip:AddLine("Click: conjure the next missing gem", 0.7, 0.7, 0.7)
  GameTooltip:AddLine("Shift+drag: move", 0.7, 0.7, 0.7)
  GameTooltip:Show()
end)
btn:SetScript("OnLeave", GameTooltip_Hide)
local saidOff = 0
btn:HookScript("PostClick", function()                      -- (a key press arrives as a click down and a click up)
  if not Enabled() and GetTime() - saidOff > 1 then saidOff = GetTime(); say("switched off. /mg on switches it on again.") end
end)

---------------------------------------------------------------- events
local ev = CreateFrame("Frame")
for _, e in ipairs({ "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD", "BAG_UPDATE_DELAYED", "SPELLS_CHANGED", "PLAYER_LEVEL_UP",
                     "PLAYER_REGEN_ENABLED" }) do ev:RegisterEvent(e) end
ev:RegisterUnitEvent("UNIT_SPELLCAST_SUCCEEDED", "player")
ev:RegisterUnitEvent("UNIT_POWER_UPDATE", "player")
ev:RegisterUnitEvent("UNIT_MAXPOWER", "player")

local queued = false
local function Later(delay)
  if queued or not Enabled() then return end
  queued = true
  C_Timer.After(delay or 0.3, function() queued = false; Apply() end)
end

ev:SetScript("OnEvent", function(_, event, unit, powerType)
  if event == "PLAYER_LOGIN" then
    local p = MageGemsDB.pos
    if p then btn:ClearAllPoints(); btn:SetPoint(p[1], UIParent, p[2], p[3], p[4]) end
    btn:SetScale(Opt("scale", 1))
    if MageSuite then MageGems_RegisterSuite() end
    if Enabled() then Later(1.5) else Apply() end
  elseif not Enabled() then
    if event == "PLAYER_REGEN_ENABLED" and applied ~= false then Apply() end         -- a switch pressed in combat takes effect now
  elseif event == "UNIT_POWER_UPDATE" or event == "UNIT_MAXPOWER" then
    if powerType == "MANA" and btn:IsShown() then UpdateBar(); UpdateText() end
  elseif event == "UNIT_SPELLCAST_SUCCEEDED" then
    if unit == "player" then Later(0.6) end
  elseif event == "PLAYER_REGEN_ENABLED" then
    Apply()
  else
    Later(0.3)
  end
end)

---------------------------------------------------------------- Addon Suite 3000 + slash
-- the ON/OFF switch (the page button, /mg on|off). The button is a secure one: in combat the change waits for the end of combat.
local function SetEnabled(on)
  on = on and true or false
  MageGemsDB.enabled = on
  if InCombatLockdown() then say(on and "will switch on when combat ends." or "will switch off when combat ends.") end
  Apply()
end

function MageGems_RegisterSuite()
  MageSuite.Register("MageGems", {
    title = "Mana Gems", shortTitle = "Mana Gems",
    switch = {
      label = "Mana gem button",
      help = "Off: the button is hidden, its key does nothing and your bags are not looked at. Your settings are kept.",
      get = Enabled, set = SetEnabled,
      note = function() if applied ~= nil and applied ~= Enabled() then return "applies when combat ends" end end,
    },
    icon = "Interface\\Icons\\INV_Misc_Gem_Variety_02", version = (function() local f = (C_AddOns and C_AddOns.GetAddOnMetadata) or _G.GetAddOnMetadata; return f and f("MageGems", "Version") or nil end)(),
    notes = "One button conjures every mana gem you are missing. It shows how many are missing and whether your mana is enough for all of them, and hides when every gem is in your bags.",
    commands = { "/mg  - status and help", "/mg on | off", "/mg debug  - gem diagnostics", "/mg scale 1.2", "/mg reset  - reset position", "Shift+drag the button to move it" },
    options = {
      { type = "header", label = "Button" },
      { type = "toggle", label = "Show mana needed", get = function() return Opt("showMana", true) end,
        set = function(v) MageGemsDB.showMana = v; UpdateText(true) end },
      { type = "stepper", label = "Button size", min = 50, max = 250, step = 10, fmt = "%d%%",
        get = function() return math.floor(Opt("scale", 1) * 100 + 0.5) end,
        set = function(v) MageGemsDB.scale = v / 100; if not InCombatLockdown() then btn:SetScale(v / 100) end end },
      { type = "button", label = "Reset position", func = function()
          if InCombatLockdown() then return end
          MageGemsDB.pos = nil; btn:ClearAllPoints(); btn:SetPoint("CENTER", UIParent, "CENTER", 0, -180) end },
      { type = "button", label = "Check bags now", func = function() Apply() end },
      { type = "header", label = "Keys" },
      { type = "text", label = "Bind a key under Esc > Options > Keybindings > AddOns > Mage Gems, or just click the button. Shift+drag moves it." },
    },
  })
end

SLASH_MAGEGEMS1 = "/mg"
SlashCmdList["MAGEGEMS"] = function(msg)
  msg = (msg or ""):lower()
  local cmd, a = msg:match("^(%S*)%s*(%S*)")
  if cmd == "on" or cmd == "off" then
    SetEnabled(cmd == "on")
    say(cmd == "on" and "on." or "off.")
  elseif cmd == "scale" and tonumber(a) then
    MageGemsDB.scale = math.max(0.5, math.min(2.5, tonumber(a)))
    if not InCombatLockdown() then btn:SetScale(MageGemsDB.scale) end
    say("scale " .. MageGemsDB.scale)
  elseif cmd == "reset" then
    if InCombatLockdown() then say("not in combat.") return end
    MageGemsDB.pos = nil; btn:ClearAllPoints(); btn:SetPoint("CENTER", UIParent, "CENTER", 0, -180)
  elseif cmd == "debug" then
    local raw = UnitPower("player", 0)
    say(("showMana=%s  UnitPower=%s  secret=%s  max=%s  UnitPowerPercent exists=%s"):format(tostring(Opt("showMana", true)), tostring(Plain(raw)),
        tostring(issecretvalue and issecretvalue(raw) or false), tostring(Plain(UnitPowerMax("player", 0))), tostring(UnitPowerPercent ~= nil)))
    local m, how = CurrentMana()
    say("CurrentMana() = " .. tostring(m) .. "  via " .. tostring(how))
    local cur = state.missing[1]
    if cur then
      say(("current gem: %s  cost=%d  noMana flag=%s  button shown=%s"):format(cur.g.gem, cur.cost, tostring(NoMana(cur.id)), tostring(btn:IsShown())))
    end
    for _, g in ipairs(GEMS) do
      local id, known = SpellInfo(g)
      say(("%s: spell %s known=%s  in bags=%d  mana cost=%d"):format(g.gem, tostring(id), tostring(known), Count(g), ManaCost(id)))
    end
  else
    Apply()
    if not Enabled() then say("switched off. /mg on switches it on again.") return end
    local miss = {}
    for _, m in ipairs(state.missing) do miss[#miss + 1] = m.g.gem end
    say(#miss == 0 and "all gems you can conjure are in your bags." or ("missing: " .. table.concat(miss, ", ")))
    say("/mg scale 1.2  |  /mg reset  |  /mg on | off  |  Shift+drag the button to move it")
  end
end

MageGemsDB = MageGemsDB or {}
btn:Hide()
