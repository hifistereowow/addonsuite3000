-- Mage Portals: the windows. A list of everybody who asks for a portal (left-click: whisper your price), a small queue that
-- can stay next to your chat, a right-click menu, a price hint at the trade window, and the page in the Addon Suite 3000 window.

local D, M = MagePortals_Data, MagePortals
if not (D and M and M.Cfg) then return end

local FONT = STANDARD_TEXT_FONT or "Fonts\\FRIZQT__.TTF"
local say = M.say
local Money = M.Money
local C                                       -- the settings (known after login)
local ui, queue                              -- the big window and the small queue, once built

local function IsSecret(v) return issecretvalue ~= nil and issecretvalue(v) end
local function Paint(t, c, a) t:SetColorTexture(c[1], c[2], c[3], a or c[4] or 1) end
local function Hex(c) return ("|cff%02x%02x%02x"):format(math.floor(c[1] * 255 + 0.5), math.floor(c[2] * 255 + 0.5), math.floor(c[3] * 255 + 0.5)) end

-- Escape closes a window through its own key handler. Nothing is written into the game's own tables (UISpecialFrames is shared
-- with the stock UI, and a write from an addon marks it as tainted).
local function CloseOnEscape(f)
  f:EnableKeyboard(true)
  f:SetPropagateKeyboardInput(true)
  f:SetScript("OnKeyDown", function(self, key)
    if key == "ESCAPE" then self:SetPropagateKeyboardInput(false); self:Hide()
    else self:SetPropagateKeyboardInput(true) end
  end)
end

local function AgeText(s)
  s = math.floor(s or 0)
  if s < 60 then return s .. "s" end
  if s < 3600 then return math.floor(s / 60) .. "m" end
  return math.floor(s / 3600) .. "h"
end

local function ShowTip(owner, lines, anchor)
  GameTooltip:SetOwner(owner, anchor or "ANCHOR_RIGHT")
  for i, l in ipairs(lines) do
    if i == 1 then GameTooltip:SetText(l[1], l[2], l[3], l[4])
    else GameTooltip:AddLine(l[1], l[2], l[3], l[4], true) end
  end
  GameTooltip:Show()
end
local function HideTip() GameTooltip:Hide() end

local function CityName(key) local d = key and D.byKey[key]; return d and d.name or nil end

---------------------------------------------------------------- the look: colours and small widgets for any parent
local function Palette(FC, fcui, TH)
  if fcui then
    return { txt = FC.txt, muted = FC.muted, head = FC.cyan, gold = FC.gold, pink = FC.pink, dim = FC.dim,
             good = { 0.37, 0.88, 0.54 }, bad = { 1, 0.45, 0.50 }, line = FC.cyan }
  elseif TH then
    return { txt = { 1, 1, 1 }, muted = { 0.78, 0.74, 0.9 }, head = TH.cyan, gold = TH.orange, pink = TH.pink, dim = { 0.6, 0.56, 0.72 },
             good = { 0.35, 1, 0.55 }, bad = { 1, 0.4, 0.5 }, line = TH.pink }
  end
  return { txt = { 1, 1, 1 }, muted = { 0.72, 0.72, 0.72 }, head = { 1, 0.82, 0 }, gold = { 1, 0.82, 0 }, pink = { 0.9, 0.5, 0.2 }, dim = { 0.55, 0.55, 0.55 },
           good = { 0.35, 1, 0.35 }, bad = { 1, 0.4, 0.4 }, line = { 0.5, 0.5, 0.5 } }
end

local function Kit(PAL)
  local K = {}
  function K.FS(parent, size, col, just, w, flags)
    local fs = parent:CreateFontString(nil, "OVERLAY", "GameFontNormal")
    fs:SetFont(FONT, size, flags or "")
    fs:SetTextColor(col[1], col[2], col[3], col[4] or 1)
    fs:SetJustifyH(just or "LEFT")
    if w then fs:SetWidth(w); fs:SetWordWrap(false) end
    return fs
  end
  function K.Edges(parent, w, h, col, a)
    local e = {}
    for i, d in ipairs({ { "TOPLEFT", w, 1 }, { "BOTTOMLEFT", w, 1 }, { "TOPLEFT", 1, h }, { "TOPRIGHT", 1, h } }) do
      local t = parent:CreateTexture(nil, "BORDER"); t:SetSize(d[2], d[3]); t:SetPoint(d[1], parent, d[1], 0, 0)
      t:SetColorTexture(col[1], col[2], col[3], a or 1); e[i] = t
    end
    return e
  end
  function K.Chip(parent, text, w, h, fn)
    local b = CreateFrame("Button", nil, parent)
    b:SetSize(w, h)
    b.bg = b:CreateTexture(nil, "BACKGROUND"); b.bg:SetAllPoints(b)
    b.hl = b:CreateTexture(nil, "HIGHLIGHT"); b.hl:SetAllPoints(b); Paint(b.hl, PAL.head, 0.14)
    b.fs = K.FS(b, 11, PAL.txt, "CENTER"); b.fs:SetPoint("CENTER", 0, 0); b.fs:SetText(text); b:SetFontString(b.fs)
    function b.SetOn(on)
      b.on = on
      if on then Paint(b.bg, PAL.head, 0.28); b.fs:SetTextColor(PAL.txt[1], PAL.txt[2], PAL.txt[3])
      else Paint(b.bg, { 0, 0, 0 }, 0.35); b.fs:SetTextColor(PAL.muted[1], PAL.muted[2], PAL.muted[3]) end
    end
    b:SetScript("OnClick", fn)
    b.SetOn(false)
    return b
  end
  -- a box to type in: text (prices, messages) or a number
  function K.Box(parent, w, h, onDone, numeric, just)
    local eb = CreateFrame("EditBox", nil, parent)
    eb:SetSize(w, h or 20)
    eb:SetAutoFocus(false)
    if numeric then eb:SetNumeric(true); eb:SetMaxLetters(4) else eb:SetMaxLetters(240) end
    eb:SetFont(FONT, 12, ""); eb:SetJustifyH(just or "CENTER"); eb:SetTextColor(PAL.txt[1], PAL.txt[2], PAL.txt[3], 1)
    eb:SetTextInsets(4, 4, 0, 0)
    eb.bg = eb:CreateTexture(nil, "BACKGROUND"); eb.bg:SetAllPoints(eb); Paint(eb.bg, { 0, 0, 0 }, 0.5)
    eb.edge = K.Edges(eb, w, h or 20, PAL.dim, 0.6)
    eb:SetScript("OnEnterPressed", function(self) self:ClearFocus() end)
    eb:SetScript("OnEscapePressed", function(self) self.cancel = true; self:ClearFocus() end)
    eb:SetScript("OnEditFocusGained", function(self) if self.HighlightText then self:HighlightText() end end)
    eb:SetScript("OnEditFocusLost", function(self)
      local cancel = self.cancel; self.cancel = nil
      onDone(self, cancel and true or false)
    end)
    return eb
  end
  return K
end

---------------------------------------------------------------- the right-click menu (our own: no use of the game's menus)
local menu
local function CloseMenu()
  if menu then menu:Hide(); menu.catcher:Hide() end
end
local function OpenMenu(r)
  if not r then return end
  if not menu then
    menu = CreateFrame("Frame", "MagePortalsMenu", UIParent, "BackdropTemplate")
    menu:SetFrameStrata("FULLSCREEN_DIALOG"); menu:SetClampedToScreen(true); menu:EnableMouse(true)
    menu:SetBackdrop({ bgFile = "Interface\\Buttons\\WHITE8X8", edgeFile = "Interface\\Buttons\\WHITE8X8", edgeSize = 1 })
    menu:SetBackdropColor(0.04, 0.02, 0.1, 0.96); menu:SetBackdropBorderColor(1, 0.18, 0.62, 1)
    menu.catcher = CreateFrame("Button", nil, UIParent)
    menu.catcher:SetAllPoints(UIParent); menu.catcher:SetFrameStrata("FULLSCREEN")
    menu.catcher:RegisterForClicks("AnyUp"); menu.catcher:SetScript("OnClick", CloseMenu)
    menu.items = {}
    menu:Hide(); menu.catcher:Hide()
  end
  local entries = {
    { "Whisper my price", function() local ok, why = M.Quote(r); if not ok and why then say(why) end end },
    { "Send the price again", function() local ok, why = M.Quote(r, true); if not ok and why then say(why) end end },
    { r.inGroup and "Remove from my group" or "Invite to my group", function()
        if r.inGroup then M.Uninvite(r) else local ok, why = M.Invite(r); if not ok and why then say(r.short .. ": " .. why) end end
      end },
    { "Write a whisper...", function() M.Whisper(r) end },
    { "Dismiss", function() M.Dismiss(r) end },
    { "Ignore this player", function() M.IgnorePlayer(r) end },
  }
  local W, H = 190, 8 + #entries * 22
  menu:SetSize(W, H)
  for i, e in ipairs(entries) do
    local b = menu.items[i]
    if not b then
      b = CreateFrame("Button", nil, menu)
      b:SetSize(W - 8, 22)
      b.hl = b:CreateTexture(nil, "HIGHLIGHT"); b.hl:SetAllPoints(b); b.hl:SetColorTexture(0.15, 0.9, 1, 0.22)
      b.fs = b:CreateFontString(nil, "OVERLAY", "GameFontNormal"); b.fs:SetFont(FONT, 12, ""); b.fs:SetPoint("LEFT", 8, 0); b.fs:SetTextColor(1, 1, 1)
      b:SetFontString(b.fs)
      menu.items[i] = b
    end
    b:ClearAllPoints(); b:SetPoint("TOPLEFT", menu, "TOPLEFT", 4, -4 - (i - 1) * 22)
    b.fs:SetText(e[1])
    b:SetScript("OnClick", function() CloseMenu(); e[2]() end)
    b:Show()
  end
  for i = #entries + 1, #menu.items do menu.items[i]:Hide() end
  local x, y = GetCursorPosition()
  local s = UIParent.GetEffectiveScale and UIParent:GetEffectiveScale() or 1
  if type(s) ~= "number" or s <= 0 then s = 1 end
  menu:ClearAllPoints(); menu:SetPoint("TOPLEFT", UIParent, "BOTTOMLEFT", (x or 0) / s, (y or 0) / s)
  menu.catcher:Show(); menu:Show()
end

---------------------------------------------------------------- the rows of requests (shared by the window and the small queue)
-- While the mouse is over a list the order does not change: a row that goes away stays (dimmed) until the mouse leaves, and new
-- ones are added at the end, so a click always lands on the row you were aiming at.
local function Orderer()
  local o = { frozen = false, last = {}, gone = {} }
  function o.Get()
    local fresh = M.Sorted()
    if not o.frozen then o.last = fresh; o.gone = {}; return fresh end
    local present, out, seen = {}, {}, {}
    for _, r in ipairs(fresh) do present[r] = true end
    for _, r in ipairs(o.last) do
      out[#out + 1] = r; seen[r] = true
      if not present[r] then o.gone[r] = true end
    end
    for _, r in ipairs(fresh) do if not seen[r] then out[#out + 1] = r end end
    o.last = out
    return out
  end
  function o.Hold(on) o.frozen = on and true or false end
  return o
end

local function DotColor(PAL, r)
  if r.state == "done" then return PAL.dim end
  if r.state == "paid" then return PAL.good end
  if r.replied then return PAL.pink end
  if r.state == "quoted" then return PAL.gold end
  return PAL.head
end
local function StateColor(PAL, name) return PAL[name] or PAL.txt end

local function RowTip(owner, r, anchor)
  local d = r.dest and D.byKey[r.dest]
  local lines = { { r.short .. (d and (" wants a portal to " .. d.name) or " wants a portal (no city named)"), 1, 1, 1 } }
  lines[#lines + 1] = { "\"" .. (r.text or "") .. "\"", 0.8, 0.8, 0.9 }
  lines[#lines + 1] = { ("Asked in %s%s, %d time%s, %s ago."):format(r.where or "chat", M.Here(r) and " (here)" or "", r.count, r.count == 1 and "" or "s", AgeText(M.Age(r))), 0.8, 0.8, 0.9 }
  if r.from and CityName(r.from) then lines[#lines + 1] = { "Says they are in " .. CityName(r.from) .. ".", 0.8, 0.8, 0.9 } end
  if r.offer then lines[#lines + 1] = { "Offers " .. Money(r.offer) .. (r.tip and " and a tip" or "") .. ". Your price: " .. Money(M.PriceFor(r.dest, r)) .. ".", 0.8, 0.8, 0.9 }
  elseif r.tip then lines[#lines + 1] = { "Promises a tip.", 0.8, 0.8, 0.9 }
  elseif r.free then lines[#lines + 1] = { "Asks for a free portal.", 1, 0.6, 0.5 } end
  if r.replied and r.replyText then lines[#lines + 1] = { "They answered: \"" .. r.replyText .. "\"", 1, 0.45, 0.8 } end
  if r.state == "quoted" and r.short_pay then lines[#lines + 1] = { "They paid " .. Money(r.paid or 0) .. ", " .. Money(r.short_pay) .. " is missing.", 1, 0.8, 0.3 } end
  if r.note then lines[#lines + 1] = { r.note, 1, 0.45, 0.5 } end
  if r.state == "paid" then lines[#lines + 1] = { "Paid. Cast the portal now: everybody in your group can use it for a minute.", 0.4, 1, 0.55 }
  elseif r.state ~= "done" then
    lines[#lines + 1] = { "Left-click: whisper " .. Money(M.PriceFor(r.dest, r)) .. (C.invite == "quote" and r.dest and " and invite" or "") .. ". Shift-click: send again. Ctrl-click: write your own whisper. Right-click: more.", 0.6, 0.9, 1 }
  end
  ShowTip(owner, lines, anchor or "ANCHOR_RIGHT")
end

local function Say(text, bad)
  if ui and ui.Notice then ui.Notice(text, bad) end
  if bad then say(text) end
end

local function ClickRow(r, button)
  if not r then return end
  if button == "RightButton" then OpenMenu(r); return end
  if IsControlKeyDown and IsControlKeyDown() then M.Whisper(r); return end
  local ok, why = M.Quote(r, IsShiftKeyDown and IsShiftKeyDown() or false)
  if ok then Say("price sent to " .. r.short .. ": " .. Money(M.PriceFor(r.dest, r)))
  else Say(why or "nothing sent", true) end
end

---------------------------------------------------------------- the full window
local ROWS, ROW_H = 11, 26
local LX, LY, RW = 10, 88, 792
local PW, PH = 828, 448
local VIEWS = { { "req", "Requests" }, { "price", "Prices" }, { "msg", "Message" }, { "stats", "Stats" } }
local INVITE_LABEL = { quote = "Invite when I send the price", pay = "Invite after they paid", never = "Never invite" }
local INVITE_ORDER = { "quote", "pay", "never" }

local function BuildWindow(useFC)
  local FC, FM, fcui = MageSuite and MageSuite.FirstClass, nil, nil
  local f = CreateFrame("Frame", "MagePortalsFrame", UIParent, "BackdropTemplate")
  local W, H = 860, 514
  f:SetSize(W, H)
  f:SetPoint("CENTER")
  f:SetBackdrop({ edgeFile = "Interface\\DialogFrame\\UI-DialogBox-Border", edgeSize = 32, insets = { left = 8, right = 8, top = 8, bottom = 8 } })
  f.bg = f:CreateTexture(nil, "BACKGROUND")
  f.bg:SetPoint("TOPLEFT", 8, -8); f.bg:SetPoint("BOTTOMRIGHT", -8, 8)
  f.bg:SetColorTexture(0.06, 0.06, 0.08, 1)
  f:SetMovable(true); f:EnableMouse(true); f:RegisterForDrag("LeftButton")
  f:SetScript("OnDragStart", f.StartMoving); f:SetScript("OnDragStop", f.StopMovingOrSizing)
  f:SetFrameStrata("HIGH"); f:SetClampedToScreen(true)
  f:Hide()
  CloseOnEscape(f)

  if useFC then
    local res, err = FC.BuildMP(f)
    if not res then error(err or "unknown error", 0) end
    fcui, FM = res, FC.MP
    W, H = FM.W, FM.H
  end
  local TH = not fcui and MageSuite and MageSuite.Theme and MageSuite.Theme.Enabled and MageSuite.Theme.Enabled() and MageSuite.Theme or nil
  if TH then TH.Skin(f) end

  local P = f
  if fcui then P = CreateFrame("Frame", nil, f); P:SetAllPoints(f); P:SetFrameLevel(fcui.level) end
  local ORG = fcui and { x = FM.panel.x, y = FM.panel.y } or { x = 16, y = 50 }

  local PAL = Palette(FC, fcui, TH)
  local K = Kit(PAL)
  local FS, Chip, Edges, Box = K.FS, K.Chip, K.Edges, K.Box

  f.ApplyAlpha = function()
    local a = math.max(0.2, math.min(1, C.alpha or 1))
    if fcui then fcui.SetAlpha(a) return end
    if TH then TH.SetAlpha(f, a) return end
    f.bg:SetAlpha(a)
    f:SetBackdropBorderColor(1, 1, 1, math.max(a, 0.35))
  end
  f.ApplyAlpha()

  if fcui then
    FC.Close(f, fcui.level + 2)
  else
    local title = f:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
    title:SetPoint("TOP", 0, -16); title:SetText("Mage Portals")
    if TH then TH.Title(title) end
    if TH then TH.CloseButton(f) else CreateFrame("Button", nil, f, "UIPanelCloseButton"):SetPoint("TOPRIGHT", -6, -6) end
    local pb = f:CreateTexture(nil, "BACKGROUND", nil, 7)
    pb:SetPoint("TOPLEFT", f, "TOPLEFT", ORG.x, -ORG.y); pb:SetSize(PW, PH)
    if TH then pb:SetColorTexture(0.03, 0.01, 0.08, 0.82) else pb:SetColorTexture(0.02, 0.02, 0.03, 0.55) end
    local function edge(w, h, p1, p2, x, y)
      local e = f:CreateTexture(nil, "BORDER", nil, 1)
      e:SetSize(w, h); e:SetPoint(p1, pb, p2 or p1, x or 0, y or 0)
      if TH then e:SetColorTexture(TH.pink[1], TH.pink[2], TH.pink[3], 0.7) else e:SetColorTexture(1, 1, 1, 0.18) end
    end
    edge(PW, 1, "TOPLEFT"); edge(PW, 1, "BOTTOMLEFT"); edge(1, PH, "TOPLEFT"); edge(1, PH, "TOPRIGHT")
  end

  local function At(obj, x, y, rel)
    obj:ClearAllPoints()
    obj:SetPoint("TOPLEFT", rel or P, "TOPLEFT", (rel and 0 or ORG.x) + x, -((rel and 0 or ORG.y) + y))
    return obj
  end
  local CG, CGOLD, CMUTED, CBAD, CHEAD = Hex(PAL.good), Hex(PAL.gold), Hex(PAL.muted), Hex(PAL.bad), Hex(PAL.head)

  local function FitBtn(b, minW)
    if fcui then FC.Fit(b, minW)
    elseif TH then TH.Fit(b, minW)
    else b:SetWidth(math.max(minW or 0, math.ceil(b:GetTextWidth()) + 22)) end
  end
  local function Btn(parent, text, w, x, y, fn, primary)
    local b = CreateFrame("Button", nil, parent, "UIPanelButtonTemplate")
    b:SetHeight(fcui and 24 or 22); At(b, x, y); b:SetText(text); b:SetScript("OnClick", fn)
    if fcui then FC.Button(b, primary and "primary" or "secondary") elseif TH then TH.Button(b) end
    FitBtn(b, w)
    return b
  end
  local function After(obj, prev, gap)
    obj:ClearAllPoints(); obj:SetPoint("LEFT", prev, "RIGHT", gap, 0)
    return obj
  end

  ---------------------------------------------------------- the header
  local heading = FS(P, 14, PAL.head, "LEFT", 400, "OUTLINE"); At(heading, 12, 9)
  local runeFS = FS(P, 11, PAL.muted, "RIGHT", 200); At(runeFS, PW - 12 - 150 - 12 - 200, 12)
  local watchChip = Chip(P, "", 150, 22, function() M.SetWatch(not C.watch) end)
  At(watchChip, PW - 12 - 150, 8)
  watchChip:SetScript("OnEnter", function(self)
    ShowTip(self, { { "Watch the chat", 1, 1, 1 }, { "On: the channels you chose (General, Trade, ...) are read and portal requests appear in the list. Off: nothing is read.", 0.8, 0.8, 0.9 } }, "ANCHOR_LEFT")
  end)
  watchChip:SetScript("OnLeave", HideTip)

  local view = "req"
  local tabs = {}
  local V = {}                                      -- the four panels
  local function SetView(name)
    view = name
    for _, v in ipairs(VIEWS) do
      tabs[v[1]].SetOn(v[1] == name)
      V[v[1]]:SetShown(v[1] == name)
    end
    f.Refresh()
  end
  local tx = 12
  for _, v in ipairs(VIEWS) do
    local id = v[1]
    local c = Chip(P, v[2], 90, 24, function() SetView(id) end)
    At(c, tx, 35); tx = tx + 94
    tabs[id] = c
  end
  local inviteChip = Chip(P, "", 214, 24, function()
    local i = 1
    for k, v in ipairs(INVITE_ORDER) do if v == C.invite then i = k end end
    C.invite = INVITE_ORDER[i % #INVITE_ORDER + 1]
    f.Refresh()
  end)
  At(inviteChip, PW - 12 - 214, 35)
  inviteChip:SetScript("OnEnter", function(self)
    ShowTip(self, { { "Group invite", 1, 1, 1 },
      { "On WoW Forever only the mage's group can use his portal. When you whisper the price the player can be invited at once, or only after they paid, or never. Click to change.", 0.8, 0.8, 0.9 } }, "ANCHOR_LEFT")
  end)
  inviteChip:SetScript("OnLeave", HideTip)
  local queueChip = Chip(P, "", 126, 24, function() M.ToggleQueue() end)
  queueChip:ClearAllPoints(); queueChip:SetPoint("RIGHT", inviteChip, "LEFT", -8, 0)
  queueChip:SetScript("OnEnter", function(self) ShowTip(self, { { "Small queue", 1, 1, 1 }, { "A small movable window with the requests, to keep next to your chat.", 0.8, 0.8, 0.9 } }, "ANCHOR_BOTTOM") end)
  queueChip:SetScript("OnLeave", HideTip)

  -- the four panels fill the area under the tabs
  for _, v in ipairs(VIEWS) do
    local pnl = CreateFrame("Frame", nil, P)
    pnl:SetSize(PW, PH - 62); At(pnl, 0, 62); pnl:SetFrameLevel(P:GetFrameLevel() + 1)
    V[v[1]] = pnl
  end

  ---------------------------------------------------------- requests
  local COL = { dot = 8, name = 22, nameW = 148, icon = 176, city = 200, cityW = 104, where = 308, whereW = 112, offer = 424, offerW = 92,
                count = 520, countW = 34, wait = 558, waitW = 44, status = 612, statusW = 176 }
  local order = Orderer()
  do
    local function Head(text, x, w, just) local t = FS(V.req, 10, PAL.dim, just or "LEFT", w); At(t, LX + x, 6, V.req); t:SetText(text) end
    Head("PLAYER", COL.name, 120); Head("CITY", COL.city, 90); Head("ASKED IN", COL.where, 90); Head("OFFER", COL.offer, 80)
    Head("TIMES", COL.count - 6, COL.countW + 8, "CENTER"); Head("WAIT", COL.wait, COL.waitW, "RIGHT"); Head("STATUS", COL.status, 100)
    if not fcui then local hl = V.req:CreateTexture(nil, "ARTWORK"); hl:SetSize(RW, 1); At(hl, LX, 21, V.req); Paint(hl, PAL.line, 0.28) end
  end
  local list, offset = {}, 0
  local rows = {}
  for i = 1, ROWS do
    local r = CreateFrame("Button", nil, V.req)
    r:SetSize(RW, ROW_H); At(r, LX, 26 + (i - 1) * ROW_H, V.req); r:SetFrameLevel(V.req:GetFrameLevel() + 1)
    r:RegisterForClicks("LeftButtonUp", "RightButtonUp")
    r.stripe = r:CreateTexture(nil, "BACKGROUND"); r.stripe:SetAllPoints(r); r.stripe:SetColorTexture(1, 1, 1, i % 2 == 0 and 0.035 or 0)
    r.hl = r:CreateTexture(nil, "HIGHLIGHT"); r.hl:SetAllPoints(r); Paint(r.hl, PAL.txt, 0.07)
    r.dot = r:CreateTexture(nil, "ARTWORK"); r.dot:SetSize(8, 8); r.dot:SetPoint("LEFT", COL.dot - 4, 0)
    r.name = FS(r, 12, PAL.txt, "LEFT", COL.nameW); r.name:SetPoint("LEFT", COL.name, 0)
    r.icon = r:CreateTexture(nil, "ARTWORK"); r.icon:SetSize(18, 18); r.icon:SetPoint("LEFT", COL.icon, 0); r.icon:SetTexCoord(0.07, 0.93, 0.07, 0.93)
    r.city = FS(r, 12, PAL.txt, "LEFT", COL.cityW); r.city:SetPoint("LEFT", COL.city, 0)
    r.where = FS(r, 11, PAL.muted, "LEFT", COL.whereW); r.where:SetPoint("LEFT", COL.where, 0)
    r.offer = FS(r, 11, PAL.muted, "LEFT", COL.offerW); r.offer:SetPoint("LEFT", COL.offer, 0)
    r.count = FS(r, 11, PAL.muted, "CENTER", COL.countW); r.count:SetPoint("LEFT", COL.count, 0)
    r.wait = FS(r, 11, PAL.muted, "RIGHT", COL.waitW); r.wait:SetPoint("LEFT", COL.wait, 0)
    r.status = FS(r, 11, PAL.txt, "LEFT", COL.statusW); r.status:SetPoint("LEFT", COL.status, 0)
    r:SetScript("OnEnter", function(self) order.Hold(true); if self.entry then RowTip(self, self.entry) end end)
    r:SetScript("OnLeave", function() HideTip(); order.Hold(false); f.RefreshLater() end)
    r:SetScript("OnClick", function(self, button)
      local e = self.entry
      if not e or order.gone[e] then return end
      ClickRow(e, button)
    end)
    rows[i] = r
  end
  local empty = FS(V.req, 12, PAL.muted, "CENTER", 600); At(empty, LX + 96, 110, V.req); empty:SetWordWrap(true); empty:SetHeight(100)
  empty:Hide()

  local sbar
  if not fcui then
    sbar = CreateFrame("Frame", nil, V.req); sbar:SetSize(3, ROWS * ROW_H); At(sbar, LX + RW + 4, 26, V.req)
    local tr = sbar:CreateTexture(nil, "BACKGROUND"); tr:SetAllPoints(sbar); tr:SetColorTexture(1, 1, 1, 0.08)
    sbar.thumb = sbar:CreateTexture(nil, "ARTWORK"); sbar.thumb:SetColorTexture(PAL.gold[1], PAL.gold[2], PAL.gold[3], 0.8)
    sbar.thumb:SetSize(3, 40); sbar.thumb:SetPoint("TOPLEFT", sbar, "TOPLEFT", 0, 0)
    sbar:Hide()
  end
  local function SetScroll(first, total, visible)
    if fcui then fcui.SetScroll(first, total, visible) return end
    if total <= visible then sbar:Hide() return end
    sbar:Show()
    local h = ROWS * ROW_H
    local th = math.max(24, h * visible / total)
    sbar.thumb:SetHeight(th)
    sbar.thumb:ClearAllPoints(); sbar.thumb:SetPoint("TOPLEFT", sbar, "TOPLEFT", 0, -((h - th) * math.min(1, first / (total - visible))))
  end

  ---------------------------------------------------------- prices
  local pv = V.price
  local PROW = 34
  local priceRows = {}
  local function PriceBox(parent, onDone)
    return Box(parent, 96, 22, onDone, false, "CENTER")
  end
  do
    local function Head(text, x, w, just) local t = FS(pv, 10, PAL.dim, just or "LEFT", w); At(t, x, 6, pv); t:SetText(text) end
    Head("CITY", 46, 120); Head("YOUR PRICE", 276, 140, "CENTER"); Head("OTHER MAGES ASK", 506, 150); Head("SERVED TODAY", 712, 90)
    if not fcui then local hl = pv:CreateTexture(nil, "ARTWORK"); hl:SetSize(RW, 1); At(hl, LX, 21, pv); Paint(hl, PAL.line, 0.28) end
  end
  local function StepPrice(key, dir, big)
    local cur = M.BasePrice(key)
    local step = (big and 100000) or 10000
    M.SetPrice(key, math.max(0, cur + dir * step))
  end
  local function MakePriceRow(i, key)
    local r = CreateFrame("Frame", nil, pv)
    r:SetSize(RW, PROW); At(r, LX, 26 + (i - 1) * PROW, pv)
    r.stripe = r:CreateTexture(nil, "BACKGROUND"); r.stripe:SetAllPoints(r); r.stripe:SetColorTexture(1, 1, 1, i % 2 == 0 and 0.035 or 0)
    r.key = key
    r.icon = r:CreateTexture(nil, "ARTWORK"); r.icon:SetSize(24, 24); r.icon:SetPoint("LEFT", 8, 0); r.icon:SetTexCoord(0.07, 0.93, 0.07, 0.93)
    r.name = FS(r, 13, PAL.txt, "LEFT", 220); r.name:SetPoint("TOPLEFT", 40, -4)
    r.info = FS(r, 10, PAL.muted, "LEFT", 220); r.info:SetPoint("TOPLEFT", 40, -20)
    r.minus = Chip(r, "-", 22, 22, function() StepPrice(key, -1, IsShiftKeyDown and IsShiftKeyDown()) end); r.minus:SetPoint("LEFT", 262, 0)
    r.box = PriceBox(r, function(self, cancel)
      if not cancel then
        local c = M.ParsePrice(self:GetText())
        if c then M.SetPrice(key, c) else Say("could not read that price: try 5, 2.5, 5g or 50s", true) end
      end
      f.Refresh()
    end)
    r.box:SetPoint("LEFT", 288, 0)
    r.plus = Chip(r, "+", 22, 22, function() StepPrice(key, 1, IsShiftKeyDown and IsShiftKeyDown()) end); r.plus:SetPoint("LEFT", 390, 0)
    r.reset = Chip(r, "default", 58, 20, function() M.ClearPrice(key) end); r.reset:SetPoint("LEFT", 422, 0)
    for _, b in ipairs({ r.minus, r.plus }) do
      b:SetScript("OnEnter", function(self) ShowTip(self, { { self == r.minus and "One gold less" or "One gold more", 1, 1, 1 }, { "Shift-click: ten gold. You can also type a price: 2.5, 5g, 50s, free.", 0.8, 0.8, 0.9 } }, "ANCHOR_TOP") end)
      b:SetScript("OnLeave", HideTip)
    end
    r.market = FS(r, 11, PAL.muted, "LEFT", 150); r.market:SetPoint("LEFT", 496, 0)
    r.use = Chip(r, "use", 44, 20, function()
      local mid = M.Market(key)
      if mid then M.SetPrice(key, mid) end
    end)
    r.use:SetPoint("LEFT", 650, 0)
    r.use:SetScript("OnEnter", function(self) ShowTip(self, { { "Use their middle price", 1, 1, 1 }, { "Copies the middle price of the other mages who offered this city in the last half hour.", 0.8, 0.8, 0.9 } }, "ANCHOR_TOP") end)
    r.use:SetScript("OnLeave", HideTip)
    r.served = FS(r, 12, PAL.txt, "CENTER", 90); r.served:SetPoint("LEFT", 706, 0)
    return r
  end
  priceRows[0] = MakePriceRow(1, nil)
  priceRows[0].icon:SetTexture("Interface\\Icons\\INV_Misc_Coin_01")
  priceRows[0].name:SetText("Every other city")
  priceRows[0].reset:Hide(); priceRows[0].use:Hide(); priceRows[0].market:SetText("")
  local pi = 2
  for _, d in ipairs(D.dest) do
    local row = MakePriceRow(pi, d.key)
    row.icon:SetTexture(d.icon); row.name:SetText(d.name); row.dest = d
    priceRows[#priceRows + 1] = row; pi = pi + 1
  end
  -- friends and guild: a percentage
  local discLbl = FS(pv, 12, PAL.txt, "LEFT", 300); At(discLbl, LX + 8, 26 + pi * PROW + 6, pv); discLbl:SetText("Friends and guild members pay this much less:")
  local discMinus = Chip(pv, "-", 22, 22, function() C.discount = math.max(0, (C.discount or 0) - (IsShiftKeyDown() and 25 or 5)); f.Refresh() end)
  At(discMinus, LX + 330, 26 + pi * PROW + 3, pv)
  local discBox = Box(pv, 60, 22, function(self, cancel)
    if not cancel then local v = tonumber((self:GetText():gsub("%%", ""))); if v then C.discount = math.max(0, math.min(100, math.floor(v))) end end
    f.Refresh()
  end, false, "CENTER")
  After(discBox, discMinus, 6)
  local discPlus = Chip(pv, "+", 22, 22, function() C.discount = math.min(100, (C.discount or 0) + (IsShiftKeyDown() and 25 or 5)); f.Refresh() end)
  After(discPlus, discBox, 6)
  local priceNote = FS(pv, 11, PAL.muted, "LEFT", RW - 20); At(priceNote, LX + 8, 26 + pi * PROW + 40, pv); priceNote:SetWordWrap(true); priceNote:SetHeight(70)
  priceNote:SetText("The price is whispered to the player when you left-click their request. Cities you did not set use the price of the first row. "
    .. "The column on the right is what other mages ask in the channels you watch: it only fills up while the addon sees their adverts.")

  ---------------------------------------------------------- the message
  local mv = V.msg
  local msgBox, askBox, msgPrev, askPrev
  local function SamplePreview(template)
    local d = D.byKey[(select(1, UnitFactionGroup("player")) == "Horde") and "OG" or "SW"]
    return M.Fill(template, { short = "Aldric", dest = d and d.key or "SW" })
  end
  local function MsgEditor(y, label, field)
    local lbl = FS(mv, 12, PAL.head, "LEFT", RW); At(lbl, LX + 4, y, mv); lbl:SetText(label)
    local box = Box(mv, RW - 8, 24, function(self, cancel)
      if not cancel then
        local t = self:GetText():gsub("^%s+", ""):gsub("%s+$", "")
        if t ~= "" then C[field] = t:sub(1, 240) end
      end
      f.Refresh()
    end, false, "LEFT")
    At(box, LX + 4, y + 20, mv)
    local prev = FS(mv, 11, PAL.muted, "LEFT", RW - 8); At(prev, LX + 4, y + 50, mv); prev:SetWordWrap(true); prev:SetHeight(30)
    box:SetScript("OnTextChanged", function(self, user)
      if user then prev:SetText(CMUTED .. "Example: |r" .. SamplePreview(self:GetText())) end
    end)
    return box, prev
  end
  msgBox, msgPrev = MsgEditor(2, "What I whisper when a request names a city:", "msg")
  askBox, askPrev = MsgEditor(84, "What I whisper when no city was named:", "ask")
  local wordsFS = FS(mv, 11, PAL.dim, "LEFT", RW - 8); At(wordsFS, LX + 4, 168, mv)
  wordsFS:SetText("Words you can use: {name}  {dest} (their city)  {price}  {city} (the city you stand in)  {from} (the city they say they are in).   Up to 240 letters.")
  local inviteHdr = FS(mv, 12, PAL.head, "LEFT", RW); At(inviteHdr, LX + 4, 198, mv); inviteHdr:SetText("Group invite (on WoW Forever only your group can use your portal):")
  local inviteChips = {}
  local ix = LX + 4
  for _, k in ipairs(INVITE_ORDER) do
    local c = Chip(mv, INVITE_LABEL[k], 214, 24, function() C.invite = k; f.Refresh() end)
    At(c, ix, 220, mv); ix = ix + 220
    inviteChips[k] = c
  end
  local kickChip = Chip(mv, "", 360, 24, function() C.kick = not C.kick; f.Refresh() end)
  At(kickChip, LX + 4, 254, mv)
  kickChip:SetScript("OnEnter", function(self) ShowTip(self, { { "Clear the group after the portal", 1, 1, 1 },
    { "Only players this addon invited are removed, a little while after your portal was cast (the portal itself stays open for a minute). Needs you to lead the group.", 0.8, 0.8, 0.9 } }, "ANCHOR_RIGHT") end)
  kickChip:SetScript("OnLeave", HideTip)
  local kickMinus = Chip(mv, "-", 22, 22, function() C.kickAfter = math.max(20, (C.kickAfter or 45) - 5); f.Refresh() end)
  kickMinus:ClearAllPoints(); kickMinus:SetPoint("LEFT", kickChip, "RIGHT", 10, 0)
  local kickVal = FS(mv, 12, PAL.txt, "CENTER", 70); kickVal:SetPoint("LEFT", kickMinus, "RIGHT", 4, 0)
  local kickPlus = Chip(mv, "+", 22, 22, function() C.kickAfter = math.min(120, (C.kickAfter or 45) + 5); f.Refresh() end)
  kickPlus:ClearAllPoints(); kickPlus:SetPoint("LEFT", kickVal, "RIGHT", 4, 0)
  local resetMsg = Btn(mv, "Reset both messages", 150, 0, 0, function()
    C.msg, C.ask = M.Default("msg"), M.Default("ask"); f.Refresh()
  end)
  At(resetMsg, LX + 4, 288, mv)

  ---------------------------------------------------------- statistics
  local sv = V.stats
  local statCols = { { "This session", 330 }, { "Today", 470 }, { "All time", 610 } }
  local statRows = { { "portals", "Portals cast" }, { "customers", "Customers served" }, { "quotes", "Prices whispered" }, { "gold", "Gold received" },
                     { "runes", "Runes of Portals used" }, { "cost", "Cost of the runes" }, { "net", "Profit" } }
  local statCell = {}
  do
    for _, c in ipairs(statCols) do local t = FS(sv, 10, PAL.dim, "RIGHT", 120); At(t, c[2], 6, sv); t:SetText(string.upper(c[1])) end
    if not fcui then local hl = sv:CreateTexture(nil, "ARTWORK"); hl:SetSize(RW, 1); At(hl, LX, 21, sv); Paint(hl, PAL.line, 0.28) end
    for i, r in ipairs(statRows) do
      local y = 28 + (i - 1) * 30
      local lbl = FS(sv, 13, PAL.txt, "LEFT", 280); At(lbl, LX + 14, y, sv); lbl:SetText(r[2])
      statCell[r[1]] = {}
      for j, c in ipairs(statCols) do
        local t = FS(sv, 13, PAL.txt, "RIGHT", 120); At(t, c[2], y, sv)
        statCell[r[1]][j] = t
      end
    end
  end
  local runeLine = FS(sv, 12, PAL.muted, "LEFT", RW - 20); At(runeLine, LX + 14, 28 + #statRows * 30 + 12, sv)
  local resetStats = Btn(sv, "Reset totals", 110, 0, 0, function(self)
    if f.resetArmed then
      f.resetArmed = false
      self:SetText("Reset totals")
      M.ResetStats()
    else
      f.resetArmed = true
      self:SetText("Click again to reset")
      C_Timer.After(4, function() f.resetArmed = false; self:SetText("Reset totals") end)
    end
  end)
  At(resetStats, LX + 14, 28 + #statRows * 30 + 44, sv)

  ---------------------------------------------------------- the footer
  local foot1 = FS(P, 11, PAL.txt, "LEFT", PW - 130); At(foot1, 12, 382)
  local foot2 = FS(P, 11, PAL.muted, "LEFT", PW - 24); At(foot2, 12, 402)
  local foot3 = FS(P, 10, PAL.dim, "LEFT", PW - 130); At(foot3, 12, 424)
  foot3:SetText("Left-click a request: whisper your price. Shift-click: send it again. Right-click: more.   /mport help")
  local clearBtn = Btn(P, "Clear the list", 100, PW - 12 - 110, 418, function() M.ClearAll() end)
  local notice
  f.Notice = function(text, bad) notice = { text = text, bad = bad, t = GetTime and GetTime() or 0 }; f.Refresh() end

  ---------------------------------------------------------- refresh
  local function ClassColor(r)
    local c = r.class and RAID_CLASS_COLORS and RAID_CLASS_COLORS[r.class]
    if c then return { c.r, c.g, c.b } end
    return PAL.txt
  end
  local function ChannelsText()
    local t = {}
    for _, k in ipairs({ { "general", "General" }, { "trade", "Trade" }, { "services", "Services" }, { "lfg", "Looking For Group" }, { "other", "other channels" },
                         { "say", "Say" }, { "yell", "Yell" }, { "whisper", "whispers" } }) do
      if C.ch[k[1]] then t[#t + 1] = k[2] end
    end
    return table.concat(t, ", ")
  end

  local function RefreshRequests()
    list = order.Get()
    local maxOff = math.max(0, #list - ROWS)
    if offset > maxOff then offset = maxOff end
    for i = 1, ROWS do
      local r, e = rows[i], list[offset + i]
      r.entry = e
      if e then
        local gone = order.gone[e]
        r:Show()
        r:SetAlpha(gone and 0.4 or 1)
        local dc = DotColor(PAL, e); Paint(r.dot, dc, 1)
        local nc = ClassColor(e)
        r.name:SetText(e.short); r.name:SetTextColor(nc[1], nc[2], nc[3])
        local d = e.dest and D.byKey[e.dest]
        if d then r.icon:SetTexture(d.icon); r.icon:Show(); r.city:SetText(d.name); r.city:SetTextColor(PAL.txt[1], PAL.txt[2], PAL.txt[3])
        else r.icon:Hide(); r.city:SetText("?"); r.city:SetTextColor(PAL.dim[1], PAL.dim[2], PAL.dim[3]) end
        r.where:SetText((e.where or "") .. (M.Here(e) and (" " .. CG .. "here|r") or ""))
        local off = ""
        local oc = PAL.muted
        if e.offer then
          off = Money(e.offer) .. (e.tip and " +tip" or "")
          oc = (e.offer >= M.PriceFor(e.dest, e)) and PAL.good or PAL.gold
        elseif e.tip then off = "tip"; oc = PAL.gold
        elseif e.free then off = "free?"; oc = PAL.bad end
        r.offer:SetText(off); r.offer:SetTextColor(oc[1], oc[2], oc[3])
        r.count:SetText(e.count > 1 and ("x" .. e.count) or "")
        r.wait:SetText(AgeText(M.Age(e)))
        local st, col = M.StateText(e)
        local sc = StateColor(PAL, col)
        r.status:SetText(st); r.status:SetTextColor(sc[1], sc[2], sc[3])
      else
        r:Hide()
      end
    end
    SetScroll(offset, #list, ROWS)
    local waiting, open = M.Counts()
    heading:SetText(("%d waiting for a price, %d in the list"):format(waiting, open))
    if #list == 0 then
      if not C.watch then empty:SetText("Watching is off. Press the button at the top right to watch the chat again.")
      elseif not M.Ready() then empty:SetText("Mage Portals is for mages.")
      else empty:SetText("Nobody is asking for a portal right now.\nWhen somebody does in " .. ChannelsText() .. ", they appear here.\n\n/mport mock adds three sample requests to try the buttons.") end
      empty:Show()
    else empty:Hide() end
  end

  local function RefreshPrices()
    local faction = UnitFactionGroup and UnitFactionGroup("player")
    local a = priceRows[0]
    if not (a.box.HasFocus and a.box:HasFocus()) then a.box:SetText(Money(C.price)) end
    a.info:SetText("used for every city without a price of its own")
    a.served:SetText("")
    local _, day = M.Stats()
    local shown = 0
    for _, row in ipairs(priceRows) do
      local d = row.dest
      local mine = (not faction) or d.faction == faction
      row:SetShown(mine)
      if mine then
        shown = shown + 1
        At(row, LX, 26 + shown * PROW, pv)
        row.stripe:SetColorTexture(1, 1, 1, (shown + 1) % 2 == 0 and 0.035 or 0)
        if not (row.box.HasFocus and row.box:HasFocus()) then row.box:SetText(Money(M.BasePrice(d.key))) end
        row.reset:SetShown(C.prices[d.key] ~= nil)
        local known = M.Known(d.key)
        local note, ok
        if not M.SpellsFound() then note, ok = ("learned at level %d"):format(d.level), true
        elseif known then note, ok = "portal learned", true
        else note, ok = ("not learned yet (level %d)"):format(d.level), false end
        row.info:SetText(note)
        local nc = ok and PAL.muted or PAL.bad; row.info:SetTextColor(nc[1], nc[2], nc[3])
        local mid, cnt = M.Market(d.key)
        if mid then row.market:SetText(("%s  (%d mage%s)"):format(Money(mid), cnt, cnt == 1 and "" or "s")); row.market:SetTextColor(PAL.txt[1], PAL.txt[2], PAL.txt[3])
        else row.market:SetText("no adverts seen"); row.market:SetTextColor(PAL.dim[1], PAL.dim[2], PAL.dim[3]) end
        row.use:SetShown(mid ~= nil)
        local n = day["city_" .. d.key] or 0
        row.served:SetText(n > 0 and tostring(n) or "-")
      end
    end
    local y = 26 + (shown + 1) * PROW
    At(discLbl, LX + 8, y + 6, pv); At(discMinus, LX + 330, y + 3, pv); At(priceNote, LX + 8, y + 40, pv)
    if not (discBox.HasFocus and discBox:HasFocus()) then discBox:SetText((C.discount or 0) .. "%") end
  end

  local function RefreshMessage()
    if not (msgBox.HasFocus and msgBox:HasFocus()) then msgBox:SetText(C.msg) end
    if not (askBox.HasFocus and askBox:HasFocus()) then askBox:SetText(C.ask) end
    msgPrev:SetText(CMUTED .. "Example: |r" .. SamplePreview(C.msg))
    askPrev:SetText(CMUTED .. "Example: |r" .. SamplePreview(C.ask))
    for k, c in pairs(inviteChips) do c.SetOn(C.invite == k) end
    kickChip.fs:SetText(C.kick and "Remove customers from my group after their portal: ON" or "Remove customers from my group after their portal: OFF")
    kickChip.SetOn(C.kick and true or false)
    kickVal:SetText((C.kickAfter or 45) .. " s")
    kickMinus:SetAlpha(C.kick and 1 or 0.45); kickPlus:SetAlpha(C.kick and 1 or 0.45); kickVal:SetAlpha(C.kick and 1 or 0.45)
  end

  local function RefreshStats()
    local s, d, a = M.Stats()
    local sets = { s, d, a }
    for j, st in ipairs(sets) do
      local g, runes = st.gold or 0, st.runes or 0
      local c = runes * D.runeCost
      statCell.portals[j]:SetText(tostring(st.portals or 0))
      statCell.customers[j]:SetText(tostring(st.customers or 0))
      statCell.quotes[j]:SetText(tostring(st.quotes or 0))
      statCell.gold[j]:SetText(Money(g))
      statCell.runes[j]:SetText(tostring(runes))
      statCell.cost[j]:SetText(c > 0 and Money(c) or "0")
      local net = g - c
      statCell.net[j]:SetText((net < 0 and "-" or "") .. (net == 0 and "0" or Money(math.abs(net))))
      local col = net > 0 and PAL.good or (net < 0 and PAL.bad or PAL.muted)
      statCell.net[j]:SetTextColor(col[1], col[2], col[3])
    end
    local n, free = M.Runes()
    if free then runeLine:SetText("Reagent Economy is learned: portals need no Rune of Portals, so the rune cost above is zero from then on.")
    else runeLine:SetText(("You carry %d Rune%s of Portals. Every portal uses one (a reagent vendor sells them for %s)."):format(n, n == 1 and "" or "s", Money(D.runeCost))) end
  end

  local function RefreshFooter()
    local n, free = M.Runes()
    if free then runeFS:SetText(CMUTED .. "Runes: not needed|r")
    else
      local low = n < (C.runeWarn or 3)
      runeFS:SetText((low and CBAD or CMUTED) .. ("Runes of Portals: %d|r"):format(n))
    end
    watchChip.fs:SetText(C.watch and "Watching chat: ON" or "Watching chat: OFF"); watchChip.SetOn(C.watch and true or false)
    queueChip.fs:SetText(C.queueShow and "Small queue: ON" or "Small queue: OFF"); queueChip.SetOn(C.queueShow and true or false)
    inviteChip.fs:SetText(INVITE_LABEL[C.invite] or C.invite); inviteChip.SetOn(C.invite ~= "never")
    local t = {}
    if not M.Ready() then foot1:SetText(CMUTED .. "This character is not a mage: nothing is watched.|r")
    elseif not C.watch then foot1:SetText(CMUTED .. "Not watching the chat.|r")
    else foot1:SetText(CG .. "Watching:|r " .. ChannelsText()) end
    if notice and (GetTime and GetTime() or 0) - notice.t < 10 then
      foot2:SetText((notice.bad and CBAD or CG) .. notice.text .. "|r")
    elseif not M.SpellsFound() then
      foot2:SetText(CMUTED .. "No portal spell found in your spellbook (they come at level 40): every request is shown.|r")
    else
      foot2:SetText(CMUTED .. "Portals last a minute and only your group can use them: the invite goes out with the price.|r")
    end
    clearBtn:SetShown(view == "req")
    foot3:SetShown(view == "req")
    foot1:SetShown(true)
  end

  local function Refresh()
    if not C then return end
    if view == "req" then RefreshRequests()
    elseif view == "price" then heading:SetText("Your prices"); RefreshPrices()
    elseif view == "msg" then heading:SetText("What you whisper"); RefreshMessage()
    else heading:SetText("Your portals"); RefreshStats() end
    RefreshFooter()
  end
  local pendingRefresh = false
  f.RefreshLater = function()
    if pendingRefresh then return end
    pendingRefresh = true
    C_Timer.After(0.1, function() pendingRefresh = false; if f:IsShown() then Refresh() end end)
  end

  f:EnableMouseWheel(true)
  f:SetScript("OnMouseWheel", function(_, delta)
    if view ~= "req" then return end
    offset = math.max(0, offset - delta * 3)
    Refresh()
  end)
  f:SetScript("OnShow", function() Refresh() end)
  f:SetScript("OnHide", function() CloseMenu() end)
  local acc = 0
  f:SetScript("OnUpdate", function(_, dt)             -- the waiting times: once a second, and only while the window is open
    acc = acc + dt
    if acc >= 1 then acc = 0; if view == "req" or view == "stats" then Refresh() end end
  end)

  ui = f
  f.fcui, f.rows = fcui, rows
  f.Refresh = Refresh
  f.SetView, f.View = SetView, function() return view end
  f.tabs, f.watchChip, f.inviteChip, f.queueChip, f.clearButton = tabs, watchChip, inviteChip, queueChip, clearBtn
  f.priceRows, f.msgBox, f.askBox, f.inviteChips, f.kickChip, f.discBox, f.resetStats = priceRows, msgBox, askBox, inviteChips, kickChip, discBox, resetStats
  f.panels, f.statCell = V, statCell
  f.Offset = function(v) if v then offset = v end return offset end
  f.Foot = function() return foot1:GetText(), foot2:GetText() end
  f.order = order
  SetView("req")
  return f
end

---------------------------------------------------------------- the small queue
local QW, QROW, QMAX = 300, 22, 12
local function BuildQueue()
  local TH = MageSuite and MageSuite.Theme and MageSuite.Theme.Enabled and MageSuite.Theme.Enabled() and MageSuite.Theme or nil
  local PAL = Palette(nil, nil, TH)
  local K = Kit(PAL)
  local FS, Chip = K.FS, K.Chip
  local q = CreateFrame("Frame", "MagePortalsQueue", UIParent, "BackdropTemplate")
  q:SetSize(QW, 26 + 6 * QROW + 22)
  q:SetBackdrop({ bgFile = "Interface\\Buttons\\WHITE8X8", edgeFile = "Interface\\Buttons\\WHITE8X8", edgeSize = 1 })
  q:SetBackdropColor(0.03, 0.01, 0.09, 0.88)
  local bc = TH and TH.pink or { 0.6, 0.6, 0.6 }
  q:SetBackdropBorderColor(bc[1], bc[2], bc[3], 1)
  q:SetFrameStrata("MEDIUM"); q:SetClampedToScreen(true); q:SetMovable(true); q:EnableMouse(true)
  q:RegisterForDrag("LeftButton")
  q:SetScript("OnDragStart", q.StartMoving)
  q:SetScript("OnDragStop", function(self)
    self:StopMovingOrSizing()
    local p, _, rp, x, y = self:GetPoint()
    if p then C.qpos = { p, rp or p, math.floor((x or 0) + 0.5), math.floor((y or 0) + 0.5) } end
  end)
  local pos = C.qpos
  q:ClearAllPoints()
  if type(pos) == "table" and pos[1] then q:SetPoint(pos[1], UIParent, pos[2] or pos[1], pos[3] or 0, pos[4] or 0)
  else q:SetPoint("TOPLEFT", UIParent, "TOPLEFT", 24, -240) end
  q:Hide()

  local order = Orderer()
  local title = FS(q, 12, PAL.head, "LEFT", 190, "OUTLINE"); title:SetPoint("TOPLEFT", 8, -6)
  local listBtn = Chip(q, "list", 38, 16, function() M.ToggleWindow() end); listBtn:SetPoint("TOPRIGHT", -30, -5)
  local closeBtn = Chip(q, "x", 18, 16, function() C.queueShow = false; M.RefreshQueue(); if ui and ui.Refresh then ui.Refresh() end end); closeBtn:SetPoint("TOPRIGHT", -8, -5)
  listBtn:SetScript("OnEnter", function(self) ShowTip(self, { { "Open the full list", 1, 1, 1 } }, "ANCHOR_BOTTOM") end); listBtn:SetScript("OnLeave", HideTip)
  closeBtn:SetScript("OnEnter", function(self) ShowTip(self, { { "Hide the queue", 1, 1, 1 }, { "/mport queue brings it back.", 0.8, 0.8, 0.9 } }, "ANCHOR_BOTTOM") end); closeBtn:SetScript("OnLeave", HideTip)
  local line = q:CreateTexture(nil, "ARTWORK"); line:SetPoint("TOPLEFT", 6, -24); line:SetPoint("TOPRIGHT", -6, -24); line:SetHeight(1); Paint(line, PAL.line, 0.35)

  local rows = {}
  for i = 1, QMAX do
    local r = CreateFrame("Button", nil, q)
    r:SetSize(QW - 12, QROW); r:SetPoint("TOPLEFT", 6, -26 - (i - 1) * QROW)
    r:RegisterForClicks("LeftButtonUp", "RightButtonUp")
    r.stripe = r:CreateTexture(nil, "BACKGROUND"); r.stripe:SetAllPoints(r); r.stripe:SetColorTexture(1, 1, 1, i % 2 == 0 and 0.04 or 0)
    r.hl = r:CreateTexture(nil, "HIGHLIGHT"); r.hl:SetAllPoints(r); Paint(r.hl, PAL.txt, 0.09)
    r.dot = r:CreateTexture(nil, "ARTWORK"); r.dot:SetSize(7, 7); r.dot:SetPoint("LEFT", 2, 0)
    r.name = FS(r, 12, PAL.txt, "LEFT", 104); r.name:SetPoint("LEFT", 14, 0)
    r.icon = r:CreateTexture(nil, "ARTWORK"); r.icon:SetSize(16, 16); r.icon:SetPoint("LEFT", 122, 0); r.icon:SetTexCoord(0.07, 0.93, 0.07, 0.93)
    r.city = FS(r, 11, PAL.txt, "LEFT", 30); r.city:SetPoint("LEFT", 142, 0)
    r.status = FS(r, 10, PAL.muted, "RIGHT", 112); r.status:SetPoint("RIGHT", -2, 0)
    r:SetScript("OnEnter", function(self) order.Hold(true); if self.entry then RowTip(self, self.entry, "ANCHOR_LEFT") end end)
    r:SetScript("OnLeave", function() HideTip(); order.Hold(false); q.RefreshLater() end)
    r:SetScript("OnClick", function(self, button)
      local e = self.entry
      if not e or order.gone[e] then return end
      ClickRow(e, button)
    end)
    rows[i] = r
  end
  local empty = FS(q, 11, PAL.muted, "CENTER", QW - 24); empty:SetPoint("TOP", 0, -34); empty:SetWordWrap(true); empty:SetHeight(60)
  local foot = FS(q, 10, PAL.dim, "LEFT", QW - 16); foot:SetPoint("BOTTOMLEFT", 8, 6)

  local offset = 0
  local function Refresh()
    if not C then return end
    local n = math.max(3, math.min(QMAX, C.queueRows or 6))
    q:SetHeight(26 + n * QROW + 22)
    local list = order.Get()
    local maxOff = math.max(0, #list - n)
    if offset > maxOff then offset = maxOff end
    local waiting = M.Counts()
    title:SetText(waiting > 0 and ("Portals: " .. waiting .. " waiting") or "Portals")
    for i = 1, QMAX do
      local r, e = rows[i], (i <= n) and list[offset + i] or nil
      r.entry = e
      if e then
        r:Show(); r:SetAlpha(order.gone[e] and 0.4 or 1)
        Paint(r.dot, DotColor(PAL, e), 1)
        local c = e.class and RAID_CLASS_COLORS and RAID_CLASS_COLORS[e.class]
        if c then r.name:SetTextColor(c.r, c.g, c.b) else r.name:SetTextColor(PAL.txt[1], PAL.txt[2], PAL.txt[3]) end
        r.name:SetText(e.short)
        local d = e.dest and D.byKey[e.dest]
        if d then r.icon:SetTexture(d.icon); r.icon:Show(); r.city:SetText(d.key) else r.icon:Hide(); r.city:SetText("?") end
        local st, col = M.StateText(e)
        local sc = StateColor(PAL, col)
        if e.state == "new" and not e.note then st = (e.offer and ("offers " .. Money(e.offer))) or (e.tip and "tip") or Money(M.PriceFor(e.dest, e)); sc = e.offer and PAL.good or PAL.muted end
        r.status:SetText(st); r.status:SetTextColor(sc[1], sc[2], sc[3])
      else r:Hide() end
    end
    empty:SetShown(#list == 0)
    if #list == 0 then empty:SetText(C.watch and "No requests yet.\nLeft-click a request to whisper your price." or "Not watching the chat.") end
    local runes, free = M.Runes()
    foot:SetText(free and "runes: not needed" or ("runes: " .. runes))
  end
  local pending = false
  q.RefreshLater = function()
    if pending then return end
    pending = true
    C_Timer.After(0.1, function() pending = false; if q:IsShown() then Refresh() end end)
  end
  q:EnableMouseWheel(true)
  q:SetScript("OnMouseWheel", function(_, delta) offset = math.max(0, offset - delta); Refresh() end)
  q:SetScript("OnShow", Refresh)
  local acc = 0
  q:SetScript("OnUpdate", function(_, dt) acc = acc + dt; if acc >= 1 then acc = 0; Refresh() end end)
  q.Refresh, q.rows, q.order, q.empty, q.title, q.closeBtn, q.listBtn = Refresh, rows, order, empty, title, closeBtn, listBtn
  return q
end

function M.RefreshQueue()
  if not C then return end
  local want = C.queueShow and C.watch and M.IsMage()
  if want and not queue then
    local ok, res = pcall(BuildQueue)
    if not ok then say("the small queue could not be built: " .. tostring(res)); return end
    queue = res
  end
  if queue then
    if want then queue:Show(); queue.Refresh() else queue:Hide() end
  end
end

function M.ToggleQueue()
  if not C or not M.IsMage() then return end
  C.queueShow = not C.queueShow
  if C.queueShow and not C.watch then M.SetWatch(true) end
  M.RefreshQueue()
  if ui and ui.Refresh then ui.Refresh() end
  say("the small queue is " .. (C.queueShow and "shown." or "hidden."))
end

---------------------------------------------------------------- trade window: the price at hand
local hint
local function UpdateHint()
  if not C then return end
  local t = M.Trade()
  local tf = _G.TradeFrame
  local r = t and t.name and M.FindReq(t.name, t.guid) or nil
  if not (C.tradeHint and r and tf and tf.IsShown and tf:IsShown()) then
    if hint then hint:Hide() end
    return
  end
  if not hint then
    hint = CreateFrame("Frame", "MagePortalsTradeHint", UIParent, "BackdropTemplate")
    hint:SetSize(330, 40); hint:SetFrameStrata("HIGH")
    hint:SetBackdrop({ bgFile = "Interface\\Buttons\\WHITE8X8", edgeFile = "Interface\\Buttons\\WHITE8X8", edgeSize = 1 })
    hint:SetBackdropColor(0.03, 0.01, 0.09, 0.9); hint:SetBackdropBorderColor(1, 0.18, 0.62, 1)
    hint.l1 = hint:CreateFontString(nil, "OVERLAY", "GameFontNormal"); hint.l1:SetFont(FONT, 12, ""); hint.l1:SetPoint("TOPLEFT", 8, -6); hint.l1:SetWidth(314); hint.l1:SetJustifyH("LEFT")
    hint.l2 = hint:CreateFontString(nil, "OVERLAY", "GameFontNormal"); hint.l2:SetFont(FONT, 12, ""); hint.l2:SetPoint("TOPLEFT", 8, -22); hint.l2:SetWidth(314); hint.l2:SetJustifyH("LEFT")
  end
  hint:ClearAllPoints(); hint:SetPoint("TOP", tf, "BOTTOM", 0, -2)
  local d = r.dest and D.byKey[r.dest]
  local price = r.price or M.PriceFor(r.dest, r)
  hint.l1:SetText(("|cff6fe6f0Portal%s|r for %s: |cffffd100%s|r"):format(d and (" to " .. d.name) or "", r.short, Money(price)))
  local have = t.money or 0
  if have <= 0 then hint.l2:SetText("|cffaaaaaaNo gold offered yet.|r")
  elseif have >= price then hint.l2:SetText(("|cff5ee088They offer %s: enough.|r"):format(Money(have)))
  else hint.l2:SetText(("|cffffd100They offer %s: %s short.|r"):format(Money(have), Money(price - have))) end
  hint:Show()
end
M.OnTrade = UpdateHint

---------------------------------------------------------------- opening and closing
local function BuildUI()
  local FC = MageSuite and MageSuite.FirstClass
  if FC and FC.Active and FC.Active() and FC.BuildMP then
    local ok, res = pcall(BuildWindow, true)
    if ok and res then return res end
    say("the First Class look could not be built (" .. tostring(res) .. "). Using the Miami look.")
    if MagePortalsFrame then MagePortalsFrame:Hide() end
  end
  return BuildWindow(false)
end

function M.ToggleWindow()
  if not C then return end
  if not ui then
    local ok, res = pcall(BuildUI)
    if not ok then say("the window could not be built: " .. tostring(res)); return end
    ui = res
  end
  if ui:IsShown() then ui:Hide() else ui:Show() end
end
function M.ShowWindow(view)
  if not C then return end
  if not (ui and ui:IsShown()) then M.ToggleWindow() end
  if ui and view then ui.SetView(view) end
end
function M.ClearAll()
  for _, r in ipairs(M.Requests()) do r.dismissed = true end
  M.Prune()
  M.Changed()
end
function MagePortals_Toggle() M.ToggleWindow() end
function MagePortals_ToggleQueue() M.ToggleQueue() end
function MagePortals_QuoteNext()
  if not (C and M.IsMage()) then return end
  local r = M.Next()
  if not r then say("no request is waiting for a price."); return end
  local ok, why = M.Quote(r)
  if ok then Say("price sent to " .. r.short .. ": " .. Money(M.PriceFor(r.dest, r))) else Say(why or "nothing sent", true) end
end

M.IsVisible = function() return (ui and ui:IsShown()) or (queue and queue:IsShown()) or false end

-- the core says when something changed: whatever is on screen is redrawn a moment later
local redraw = false
M.Listen(function()
  if redraw then return end
  redraw = true
  C_Timer.After(0.1, function()
    redraw = false
    if ui and ui:IsShown() then ui.Refresh() end
    if queue and queue:IsShown() then queue.Refresh() end
  end)
end)

---------------------------------------------------------------- Addon Suite 3000 integration
local function RegisterWithSuite()
  if not MageSuite or not MageSuite.Register then return false end
  local function Chan(id, label, tip) return { label = label, tip = tip, get = function() return C.ch[id] end, set = function(v) C.ch[id] = v and true or false end } end
  MageSuite.Register("MagePortals", {
    title = "Mage Portals", shortTitle = "Mage Portals",
    icon = "Interface\\Icons\\Spell_Arcane_PortalStormWind",
    version = (function() local f = (C_AddOns and C_AddOns.GetAddOnMetadata) or _G.GetAddOnMetadata; return f and f("MagePortals", "Version") or nil end)(),
    notes = "Watches the chat for people who ask for a portal and lists them. Left-click a request and the player gets your price as a whisper (and a group invite: on WoW Forever only your group can use your portal). The trade window and your cast tell you when it is paid and done.",
    open = function() M.ToggleWindow() end,
    switch = {
      label = "Watching the chat for requests",
      help = "Off: no requests are collected. The window, your prices and the queue stay as they are. Your settings are kept.",
      get = function() return (C and C.watch) and true or false end,
      set = function(v) M.SetWatch(v) end,
      why = "Not watching the chat for requests. Press ON on its page or type /mport on.",
    },
    active = function()
      if not M.IsMage() then return false, "Mage Portals is for mages: it does nothing on this character." end
      return true
    end,
    commands = { "/mport  - the list of requests", "/mport queue  - the small queue", "/mport on | off  - watch the chat", "/mport price [CITY] 5g  - your price",
                 "/mport msg TEXT  - the whisper ({name} {dest} {price} {city})", "/mport invite quote | pay | never", "/mport next  - whisper the price to the first request",
                 "/mport list | quote NAME | ignore NAME | stats | clear", "/mport test LINE  - what the addon makes of a chat line", "/mport mock  - three sample requests", "/mport debug" },
    options = {
      { type = "header", label = "Listening" },
      { type = "chips", perRow = 8, items = {
        Chan("general", "General", "General: the people in your zone, so a request there is from somebody close by."), Chan("trade", "Trade"), Chan("services", "Services"),
        Chan("lfg", "LFG", "Looking For Group"), Chan("say", "Say"), Chan("yell", "Yell"), Chan("whisper", "Whisper", "Whispers to you that ask for a portal (and answers to your prices)"),
        Chan("other", "Other", "Any other channel, for example a world channel") } },
      { type = "text", label = "Choose the channels to read. A line that offers portals (another mage) is never a request; those prices fill the Prices page." },
      { type = "stepper", label = "Forget a request after (minutes)", min = 1, max = 15, step = 1, fmt = "%d",
        tip = "A request disappears this long after its last line. Requests you sent a price to stay twice as long.",
        get = function() return C.expire end, set = function(v) C.expire = v end },
      { type = "header", label = "Your price" },
      { type = "stepper", label = "Price for a portal (gold)", min = 0, max = 500, step = 1, fmt = "%dg",
        tip = "The price for every city that has none of its own. Prices for single cities, silver and the text of the whisper are in the window.",
        get = function() return math.floor(C.price / 10000 + 0.5) end, set = function(v) M.SetPrice(nil, v * 10000) end },
      { type = "stepper", label = "Friends and guild pay this much less", min = 0, max = 100, step = 5, fmt = "%d%%",
        get = function() return C.discount or 0 end, set = function(v) C.discount = v end },
      { type = "choice", label = "Invite the player to my group", values = { "quote", "pay", "never" },
        tip = "quote: together with the price. pay: after the gold arrived. never: you invite yourself. (Only the group of the mage can use his portal.)",
        get = function() return C.invite end, set = function(v) C.invite = v end },
      { type = "toggle", label = "Remove the players I invited from my group after their portal", get = function() return C.kick end, set = function(v) C.kick = v and true or false end },
      { type = "header", label = "Which requests" },
      { type = "toggle", label = "Only portals I have learned", get = function() return C.onlyKnown end, set = function(v) C.onlyKnown = v and true or false end },
      { type = "toggle", label = "Show requests that do not name a city", get = function() return C.unknown end, set = function(v) C.unknown = v and true or false end },
      { type = "toggle", label = "Hide requests for a free portal", get = function() return C.hideFree end, set = function(v) C.hideFree = v and true or false end },
      { type = "toggle", label = "Skip requests to the city I stand in", get = function() return C.skipHere end, set = function(v) C.skipHere = v and true or false end },
      { type = "toggle", label = "Only requests from the city I stand in (when they say where they are)", get = function() return C.hereOnly end, set = function(v) C.hereOnly = v and true or false end },
      { type = "header", label = "Alerts" },
      { type = "toggle", label = "Play a sound for a new request", get = function() return C.sound end, set = function(v) C.sound = v and true or false end },
      { type = "toggle", label = "... even when no list is on screen", get = function() return C.soundHidden end, set = function(v) C.soundHidden = v and true or false end },
      { type = "toggle", label = "Play a sound when somebody has paid", get = function() return C.paySound end, set = function(v) C.paySound = v and true or false end },
      { type = "toggle", label = "Write a line in the chat for a new request", get = function() return C.chatLine end, set = function(v) C.chatLine = v and true or false end },
      { type = "toggle", label = "Flash the game icon in the taskbar for a new request", get = function() return C.flash end, set = function(v) C.flash = v and true or false end },
      { type = "stepper", label = "Warn when fewer Runes of Portals than", min = 0, max = 20, step = 1, fmt = "%d",
        get = function() return C.runeWarn end, set = function(v) C.runeWarn = v end },
      { type = "header", label = "Display" },
      { type = "toggle", label = "Show the small queue", get = function() return C.queueShow end, set = function(v) C.queueShow = v and true or false; M.RefreshQueue() end },
      { type = "stepper", label = "Rows in the small queue", min = 3, max = 12, step = 1, fmt = "%d",
        get = function() return C.queueRows end, set = function(v) C.queueRows = v; M.RefreshQueue() end },
      { type = "toggle", label = "Show the price at the trade window", get = function() return C.tradeHint end, set = function(v) C.tradeHint = v and true or false; UpdateHint() end },
      { type = "stepper", label = "Window opacity", min = 20, max = 100, step = 10, fmt = "%d%%",
        get = function() return math.floor((C.alpha or 1) * 100 + 0.5) end,
        set = function(v) C.alpha = v / 100; if ui and ui.ApplyAlpha then ui.ApplyAlpha() end end },
      { type = "button", label = "Open the list", func = function() M.ToggleWindow() end, primary = true },
      { type = "button", label = "Clear the list", func = function() M.ClearAll() end },
      { type = "text", label = "Portals last a minute and only the members of your group can use them, so the people you quote need to be in your group (the invite does that). A portal uses one Rune of Portals unless you have the Reagent Economy talent." },
    },
  })
  return true
end

M.OnReady = function()
  C = M.Cfg()
  RegisterWithSuite()
  if M.IsMage() then M.RefreshQueue() end
end

-- test access
M.UI = function() return ui end
M.Queue = function() return queue end
M.UpdateHint = UpdateHint
M.OpenMenu = OpenMenu
M.Menu = function() return menu end
M.ClickRow = ClickRow
