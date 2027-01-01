-- Tradecraft: the page in Addon Suite 3000, the slash commands, the status text and the preview box.
-- (Finding the question and placing it is in Tradecraft.lua.)

local M = Tradecraft
if not M then return end
local say = M.say

local WHERE = {
  button = "under the Enchant button", trade = "under the trade window", mouse = "below the mouse",
  game = "not moved (where the game puts it)",
}

---------------------------------------------------------------- status in the chat
function M.Status()
  local db = M.DB()
  if not db then say("not ready yet: try again after the game has loaded.") return end
  if not db.enabled then say("switched off. The game shows the question at the top of the screen. /tcraft on switches it on again.") return end
  say("on. The question \"Do you want to replace this enchant?\" goes:")
  say("  Professions window: " .. (db.profession and "under the Enchant button" or "not moved"))
  say("  enchanting an item in a trade: " .. (db.trade and "under the trade window" or "not moved"))
  say("  any other time: " .. (db.elsewhere == "game" and "not moved (where the game puts it)" or "below the mouse"))
  if M.EnchantButton() then
    say("The Enchant button is open now: /tcraft test shows the real spot.")
  else
    say("Open the Professions window (an enchanting recipe) and /tcraft test shows the real spot.")
  end
end

-- what was found and done: to send along when the box is not where it should be
function M.Debug()
  local db = M.DB()
  if not db then say("not ready yet.") return end
  local hs, hp = M.Hooked()
  say(("following the game: StaticPopup_Show %s, StaticPopup_SetUpPosition %s"):format(hs and "yes" or "NO", hp and "yes" or "NO"))
  local win = _G.ProfessionsFrame
  say("Professions window: " .. (type(win) ~= "table" and "not loaded yet (the game loads it when you first open a profession)"
      or (win:IsVisible() and "open" or "closed")))
  local b, via = M.EnchantButton()
  if b then
    local ok, t = pcall(b.GetText, b)
    say(("Enchant button: found (%s), text \"%s\""):format(via, ok and tostring(t) or "?"))
  else
    say("Enchant button: not found (window closed, or it looks different in this version)")
  end
  local tf = _G.TradeFrame
  say("trade window: " .. ((type(tf) == "table" and tf:IsVisible()) and "open" or "closed"))
  local l = M.Last()
  if l then
    say(("last question: %s (%s): %s%s"):format(tostring(l.which), l.kind, WHERE[l.mode] or tostring(l.mode), l.note and (" - " .. l.note) or ""))
    if l.via then say("  button found as: " .. l.via) end
    if l.shift then say(("  the Yes button is %g to the %s of the middle of the question"):format(math.abs(math.floor(l.shift * 10 + 0.5) / 10), l.shift < 0 and "left" or "right")) end
    if l.spot then
      local rel = l.spot[2] and (l.spot[2].GetName and l.spot[2]:GetName()) or nil
      say(("  anchored: %s of the question to %s of %s, offset %g / %g"):format(l.spot[1], l.spot[3], rel or "a frame", l.spot[4], l.spot[5]))
    end
  else
    say("no replace-enchant question has come up in this session yet.")
  end
  local recent = M.Recent()
  if #recent > 0 then say("the last boxes the game showed: " .. table.concat(recent, ", ")) end
  if M.lastError then say("last error: " .. M.lastError) end
end

---------------------------------------------------------------- the preview box (a harmless look-alike: never one of the game's own boxes)
local preview, token = nil, 0

local function Button(parent, text)
  local ok, b = pcall(CreateFrame, "Button", nil, parent, "UIPanelButtonTemplate")
  if not ok or not b then
    b = CreateFrame("Button", nil, parent)
    local bg = b:CreateTexture(nil, "BACKGROUND"); bg:SetAllPoints(); bg:SetColorTexture(0.5, 0.1, 0.1, 1)
    pcall(b.SetNormalFontObject, b, "GameFontNormal")
  end
  b:SetSize(120, 22)
  b:SetText(text)
  return b
end

local function BuildPreview()
  if preview then return preview end
  local f = CreateFrame("Frame", nil, UIParent)
  f:SetSize(320, 112)
  f:SetFrameStrata("DIALOG")
  f:Hide()
  local bg = f:CreateTexture(nil, "BACKGROUND"); bg:SetAllPoints(); bg:SetColorTexture(0.04, 0.04, 0.08, 0.96)
  local function edge(p1, p2, horizontal)
    local t = f:CreateTexture(nil, "BORDER")
    t:SetColorTexture(1, 0.82, 0, 1)
    t:SetPoint(p1); t:SetPoint(p2)
    if horizontal then t:SetHeight(1) else t:SetWidth(1) end
  end
  edge("TOPLEFT", "TOPRIGHT", true); edge("BOTTOMLEFT", "BOTTOMRIGHT", true)
  edge("TOPLEFT", "BOTTOMLEFT", false); edge("TOPRIGHT", "BOTTOMRIGHT", false)
  local title = f:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
  title:SetPoint("TOPLEFT", 8, -6); title:SetText("Tradecraft preview (not the real question)")
  local text = f:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
  text:SetPoint("TOP", 0, -26); text:SetWidth(290)
  local fmt = (type(_G.REPLACE_ENCHANT) == "string" and _G.REPLACE_ENCHANT) or "Do you want to replace \"%s\" with \"%s\"?"
  local ok, s = pcall(string.format, fmt, "Stamina +4", "Strength +4")
  text:SetText(ok and s or fmt)
  local bc = CreateFrame("Frame", nil, f)
  bc:SetSize(250, 22); bc:SetPoint("BOTTOM", f, "BOTTOM", 0, 16)
  local yes, no = Button(bc, _G.YES or "Yes"), Button(bc, _G.NO or "No")
  yes:SetPoint("TOPLEFT", bc, "TOPLEFT", 0, 0)
  no:SetPoint("TOPLEFT", yes, "TOPRIGHT", 10, 0)
  local function close() f:Hide() end
  yes:SetScript("OnClick", close); no:SetScript("OnClick", close)
  f.ButtonContainer = bc
  bc.Button1, bc.Button2 = yes, no
  preview = f
  return f
end

function M.PreviewFrame() return preview end

-- show the box where the real question would go now
function M.Test()
  local db = M.DB()
  if not db then say("not ready yet: try again after the game has loaded.") return end
  if not db.enabled then say("switched off: /tcraft on first.") return end
  local kind = "cast"
  if M.EnchantButton() then kind = "profession"
  elseif _G.TradeFrame and _G.TradeFrame:IsVisible() then kind = "trade" end
  local f = BuildPreview()
  f:ClearAllPoints()
  f:SetPoint("TOP", UIParent, "TOP", 0, -135)                    -- (the game's own place, for the case that it is not moved)
  f:Show()
  M.Place(f, kind)
  token = token + 1
  local mine = token
  if C_Timer and C_Timer.After then C_Timer.After(10, function() if token == mine then f:Hide() end end) end
  local l = M.Last()
  local where = l and WHERE[l.mode] or "not moved"
  say("preview box: " .. where .. (l and l.note and (" (" .. l.note .. ")") or "") .. ". It goes away by itself, or click Yes or No.")
  if l and l.mode == "mouse" then
    say("Open the Professions window (or a trade) first to see the spot under the Enchant button (or the trade window).")
  end
end

---------------------------------------------------------------- the page
local function Options()
  local db = M.DB()
  local o = {}
  local function add(t) o[#o + 1] = t end

  add({ type = "header", label = "Where the question goes" })
  add({ type = "text", label = "When you enchant an item that already has an enchant, the game asks \"Do you want to replace it?\" at the top of the screen. Here that box is moved next to where you are working, so the mouse hardly moves. Yes and No stay your click." })
  add({ type = "toggle", label = "Professions window: under the Enchant button",
        tip = "The question appears right below the Enchant button, with the Yes button straight below it.",
        get = function() return db.profession end, set = function(v) db.profession = v and true or false end })
  add({ type = "toggle", label = "Enchanting in a trade: under the trade window",
        tip = "When you enchant an item of the person you trade with: below the trade window, the Yes button below the enchant slot.",
        get = function() return db.trade end, set = function(v) db.trade = v and true or false end })
  add({ type = "choice", label = "Any other time", values = { "Below the mouse", "Where the game puts it" },
        tip = "An enchant cast at an item in your bags or from a macro, or the window is not open.",
        get = function() return db.elsewhere == "game" and "Where the game puts it" or "Below the mouse" end,
        set = function(v) db.elsewhere = (v == "Where the game puts it") and "game" or "mouse" end })

  add({ type = "header", label = "Fine tuning" })
  add({ type = "toggle", label = "Yes button straight below the button",
        tip = "On: the question sits so that its Yes button is right below the Enchant button (or the enchant slot of the trade). Off: the middle of the question is.",
        get = function() return db.alignYes end, set = function(v) db.alignYes = v and true or false end })
  add({ type = "stepper", label = "Distance from the button (pixels)", min = 0, max = 40, step = 2, fmt = "%g",
        tip = "The gap between the button (or the window) and the question. It never covers the button.",
        get = function() return db.gap end, set = function(v) db.gap = v end })
  add({ type = "button", label = "Show a preview box",
        tip = "A harmless box that shows where the question goes. Open the Professions window or a trade first to see the real spot.",
        func = function() M.Test() end })

  add({ type = "header", label = "Help" })
  add({ type = "button", label = "Show status in the chat", func = function() M.Status() end })
  add({ type = "button", label = "This addon's settings back to default", tip = "Does not change on / off.", func = function() M.ResetSettings() end })
  return o
end

function M.RegisterWithSuite()
  if not (MageSuite and MageSuite.Register) then return false end
  MageSuite.Register("Tradecraft", {
    title = "Tradecraft", shortTitle = "Tradecraft",
    icon = "Interface\\Icons\\Trade_Engraving",
    version = (function() local f = (C_AddOns and C_AddOns.GetAddOnMetadata) or _G.GetAddOnMetadata; return f and f("Tradecraft", "Version") or nil end)(),
    notes = "Puts the \"Do you want to replace this enchant?\" question (Yes / No) right under the Enchant button of the Professions window, or under the trade window when you enchant an item in a trade, so the mouse hardly has to move. Works on every class.",
    switch = {
      label = "Enchant question placing",
      help = "Off: the game shows the question at the top of the screen as usual. Your settings here are kept.",
      get = function() return M.Enabled() end, set = function(v) M.SetEnabled(v) end,
    },
    commands = { "/tcraft  - status", "/tcraft on | off", "/tcraft test  - show a preview box where the question goes",
                 "/tcraft reset  - this addon's settings back to default", "/tcraft debug  - what it found and did last" },
    options = Options,
  })
  return true
end

---------------------------------------------------------------- slash
SLASH_TRADECRAFT1 = "/tcraft"
SLASH_TRADECRAFT2 = "/tradecraft"
SlashCmdList["TRADECRAFT"] = function(msg)
  local db = M.DB()
  if not db then say("not ready yet: try again after the game has loaded.") return end
  local cmd = ((msg or ""):match("^(%S*)") or ""):lower()
  if cmd == "on" or cmd == "off" then
    M.SetEnabled(cmd == "on")
    say(cmd == "on" and "on." or "off. The game shows the question at the top of the screen.")
  elseif cmd == "help" or cmd == "?" then
    say("/tcraft  - status    /tcraft on | off    /tcraft test  - preview box    /tcraft reset    /tcraft debug")
  elseif cmd == "" or cmd == "status" then M.Status()
  elseif cmd == "test" then M.Test()
  elseif cmd == "reset" then
    M.ResetSettings(); say("this addon's settings are back to the defaults.")
  elseif cmd == "debug" then M.Debug()
  else
    say("unknown command. /tcraft help")
  end
end
