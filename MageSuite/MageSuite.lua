-- MageSuite: a hub for your own addons.
--
-- Other addons register themselves (at PLAYER_LOGIN or later):
--
--   if MageSuite then
--     MageSuite.Register("MyAddon", {
--       title   = "My Addon",
--       notes   = "What it does.",
--       icon    = "Interface\\Icons\\INV_Misc_Gear_01",
--       version = "1.0",
--       open    = function() ... end,                  -- optional: shows an "Open" button
--       commands = { "/my  - open", "/my help" },      -- optional: listed on the page
--       options = {                                    -- optional (table or function returning one)
--         { type = "header",  label = "General" },
--         { type = "text",    label = "Some explanatory text" },
--         { type = "toggle",  label = "Enable x", tip = "...", get = function() return ... end, set = function(v) ... end },
--         { type = "stepper", label = "Amount", min = 0, max = 10, step = 1, get = ..., set = ..., fmt = "%d" },
--         { type = "choice",  label = "Mode", values = { "a", "b" }, get = ..., set = ... },
--         { type = "button",  label = "Do it", func = function() ... end },
--       },
--     })
--   end

MageSuite = MageSuite or {}
local function Meta(name, key)
  local f = (C_AddOns and C_AddOns.GetAddOnMetadata) or _G.GetAddOnMetadata
  return f and f(name, key) or nil
end
local Suite = MageSuite
Suite.bundleVersion = Meta("MageSuite", "X-Bundle-Version") or Meta("MageSuite", "Version")
Suite.registry, Suite.order = {}, {}

local SUITE_ID = "_suite"

-- fit a button to its text; apply the neon skin when the theme is on
local function StyleBtn(b, minW)
  local T = Suite.Theme
  if T and T.Enabled() then T.Button(b) end
  if T then T.Fit(b, minW) end
end
MageSuite.closeOnOpen = true
local selected

local function db()
  MageSuiteDB = MageSuiteDB or {}
  MageSuiteDB.minimap = MageSuiteDB.minimap or { angle = 3.6 }
  return MageSuiteDB
end

---------------------------------------------------------------- registry
function Suite.Register(id, def)
  def.id = id
  if not Suite.registry[id] then tinsert(Suite.order, id) end
  Suite.registry[id] = def
  if Suite.RefreshList then Suite.RefreshList() end
end

local function BuiltIn()
  return {
    id = SUITE_ID, title = "Suite settings", icon = "Interface\\Icons\\INV_Misc_Gear_01",
    notes = "Settings for this window. Every addon you add to the suite gets its own page in the list on the left.",
    commands = { "/suite  (or /ms)  - open or close this window" },
    options = {
      { type = "toggle", label = "Show minimap button",
        get = function() return not db().minimap.hide end,
        set = function(v) db().minimap.hide = not v; if Suite.minimap then Suite.minimap:SetShown(v) end end },
      { type = "toggle", label = "Miami synthwave theme (needs /reload)",
        get = function() return db().theme ~= false end,
        set = function(v) db().theme = v; print("|cff69ccf0Addon Suite 3000|r: type /reload to apply the theme change.") end },
      { type = "toggle", label = "Animate the background (driving toward the sun)",
        get = function() return db().animate ~= false end,
        set = function(v) db().animate = v; if Suite.Theme then Suite.Theme.SetAnimated(v) end end },
      { type = "button", label = "Reset minimap button position", func = function()
          db().minimap.angle = 3.6; if Suite.PlaceMinimap then Suite.PlaceMinimap() end end },
    },
  }
end

local function AllIds()
  local ids = {}
  for _, id in ipairs(Suite.order) do ids[#ids + 1] = id end
  ids[#ids + 1] = SUITE_ID
  return ids
end
local function Def(id) return id == SUITE_ID and (Suite.builtin or BuiltIn()) or Suite.registry[id] end

---------------------------------------------------------------- window
local W, H = 780, 500
local LIST_W, PANE_X = 200, 235
local frame, content, pane, listButtons = nil, nil, nil, {}
local clog, clogBtn          -- changelog overlay and its header button
local widgets = {}          -- active control widgets (for Update)
local pool = { fs = {}, toggle = {}, stepper = {}, choice = {}, button = {} }
local used = { fs = 0, toggle = 0, stepper = 0, choice = 0, button = 0 }
local scrollY, contentH = 0, 0

local function Acquire(kind, build)
  used[kind] = used[kind] + 1
  local w = pool[kind][used[kind]]
  if not w then w = build(); pool[kind][used[kind]] = w end
  w:Show()
  return w
end
local function ReleaseAll()
  for kind, list in pairs(pool) do
    for _, w in ipairs(list) do w:Hide() end
    used[kind] = 0
  end
  wipe(widgets)
end

local function Tip(w, text)
  w:SetScript("OnEnter", text and function(self)
    GameTooltip:SetOwner(self, "ANCHOR_RIGHT"); GameTooltip:SetText(text, 1, 1, 1, 1, true); GameTooltip:Show()
  end or nil)
  w:SetScript("OnLeave", text and GameTooltip_Hide or nil)
end

local function FS(font, width)
  local f = Acquire("fs", function()
    return content:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
  end)
  f:SetFontObject(font or "GameFontHighlight")
  f:SetWidth(width or 480); f:SetJustifyH("LEFT"); f:SetWordWrap(true)
  f:ClearAllPoints()
  return f
end

local function RefreshWidgets() for _, w in ipairs(widgets) do w.Update() end end

local function Layout(def)
  ReleaseAll()
  local y = -4
  local function place(obj, h, x)
    obj:ClearAllPoints(); obj:SetPoint("TOPLEFT", content, "TOPLEFT", x or 4, y); y = y - h
  end

  local t = FS("GameFontNormalLarge", 480)
  t:SetText(def.title .. (def.version and ("  |cff888888v" .. def.version .. "|r") or ""))
  place(t, 30)
  if def.notes then
    local n = FS("GameFontHighlight", 480); n:SetText(def.notes); n:SetTextColor(0.85, 0.85, 0.85)
    place(n, n:GetStringHeight() + 10)
  end
  if def.open then
    local b = Acquire("button", function()
      local bb = CreateFrame("Button", nil, content, "UIPanelButtonTemplate"); bb:SetSize(150, 24); return bb
    end)
    b:SetHeight(24); b:SetText("Open " .. (def.shortTitle or def.title)); StyleBtn(b, 110)
    b:SetScript("OnClick", function() if frame then frame:Hide() end; def.open() end); Tip(b, nil)
    place(b, 34)
  end
  if def.commands and #def.commands > 0 then
    local c = FS("GameFontNormalSmall", 480)
    c:SetText("|cffffd100Commands|r\n|cffaaaaaa" .. table.concat(def.commands, "\n") .. "|r")
    place(c, c:GetStringHeight() + 12)
  end

  local opts = def.options
  if type(opts) == "function" then opts = opts() end
  for _, o in ipairs(opts or {}) do
    if o.type == "header" then
      y = y - 6
      local h = FS("GameFontNormal", 480); h:SetText(o.label); place(h, 22)
    elseif o.type == "text" then
      local h = FS("GameFontHighlightSmall", 480); h:SetText(o.label); h:SetTextColor(0.7, 0.7, 0.7)
      place(h, h:GetStringHeight() + 6)
    elseif o.type == "toggle" then
      local cb = Acquire("toggle", function()
        local c = CreateFrame("CheckButton", nil, content, "UICheckButtonTemplate")
        c.lbl = c:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
        c.lbl:SetPoint("LEFT", c, "RIGHT", 2, 1)
        return c
      end)
      cb:SetSize(26, 26); cb.lbl:SetText(o.label)
      cb:SetScript("OnClick", function(self) o.set(self:GetChecked() and true or false); RefreshWidgets() end)
      cb.Update = function() cb:SetChecked(o.get() and true or false) end
      cb.Update(); Tip(cb, o.tip); widgets[#widgets + 1] = cb
      place(cb, 28)
    elseif o.type == "stepper" then
      local s = Acquire("stepper", function()
        local f = CreateFrame("Frame", nil, content); f:SetSize(480, 26)
        f.lbl = f:CreateFontString(nil, "OVERLAY", "GameFontHighlight"); f.lbl:SetPoint("LEFT", 4, 0)
        f.minus = CreateFrame("Button", nil, f, "UIPanelButtonTemplate"); f.minus:SetSize(24, 22); f.minus:SetText("-"); StyleBtn(f.minus, 24)
        f.plus = CreateFrame("Button", nil, f, "UIPanelButtonTemplate"); f.plus:SetSize(24, 22); f.plus:SetText("+"); StyleBtn(f.plus, 24)
        f.val = f:CreateFontString(nil, "OVERLAY", "GameFontNormal"); f.val:SetWidth(60)
        f.minus:SetPoint("LEFT", f, "LEFT", 300, 0)
        f.val:SetPoint("LEFT", f.minus, "RIGHT", 2, 0)
        f.plus:SetPoint("LEFT", f.val, "RIGHT", 2, 0)
        return f
      end)
      s.lbl:SetText(o.label)
      local step = o.step or 1
      local function Set(v)
        v = math.max(o.min, math.min(o.max, v))
        o.set(v); RefreshWidgets()
      end
      s.minus:SetScript("OnClick", function() Set((o.get() or o.min) - step) end)
      s.plus:SetScript("OnClick", function() Set((o.get() or o.min) + step) end)
      s.Update = function() s.val:SetText((o.fmt or "%s"):format(o.get() or "?")) end
      s.Update(); Tip(s, o.tip); widgets[#widgets + 1] = s
      place(s, 28)
    elseif o.type == "choice" then
      local s = Acquire("choice", function()
        local f = CreateFrame("Frame", nil, content); f:SetSize(480, 26)
        f.lbl = f:CreateFontString(nil, "OVERLAY", "GameFontHighlight"); f.lbl:SetPoint("LEFT", 4, 0)
        f.btn = CreateFrame("Button", nil, f, "UIPanelButtonTemplate"); f.btn:SetHeight(22)
        f.btn:SetPoint("LEFT", f, "LEFT", 300, 0)
        f.btn:RegisterForClicks("LeftButtonUp", "RightButtonUp")
        return f
      end)
      s.lbl:SetText(o.label)
      local function idx()
        for i, v in ipairs(o.values) do if v == o.get() then return i end end
        return 1
      end
      s.btn:SetScript("OnClick", function(_, mouse)
        local i = idx() + (mouse == "RightButton" and -1 or 1)
        if i > #o.values then i = 1 elseif i < 1 then i = #o.values end
        o.set(o.values[i]); RefreshWidgets()
      end)
      s.Update = function() s.btn:SetText(tostring(o.get())); StyleBtn(s.btn, 110) end
      s.Update(); Tip(s.btn, (o.tip and (o.tip .. "\n") or "") .. "Left click: next, right click: previous")
      widgets[#widgets + 1] = s
      place(s, 28)
    elseif o.type == "button" then
      local b = Acquire("button", function()
        local bb = CreateFrame("Button", nil, content, "UIPanelButtonTemplate"); bb:SetSize(150, 24); return bb
      end)
      b:SetHeight(24); b:SetText(o.label); StyleBtn(b, math.max(110, o.width or 0))
      b:SetScript("OnClick", function() o.func(); RefreshWidgets() end); Tip(b, o.tip)
      place(b, 32)
    end
  end
  contentH = -y + 10
  scrollY = 0
  content:ClearAllPoints(); content:SetPoint("TOPLEFT", pane, "TOPLEFT", 0, 0)
end

local function Select(id)
  if clog then clog:Hide() end
  selected = id
  db().selected = id
  for _, b in ipairs(listButtons) do b.sel:SetShown(b.id == id) end
  local def = Def(id)
  if def and frame then Layout(def) end
  if frame and Suite.Theme and Suite.Theme.Enabled() then Suite.Theme.Touch(frame) end
end

local function RebuildList()
  if not frame then return end
  for _, b in ipairs(listButtons) do b:Hide() end
  local ids = AllIds()
  for i, id in ipairs(ids) do
    local def = Def(id)
    local b = listButtons[i]
    if not b then
      b = CreateFrame("Button", nil, frame)
      b:SetSize(LIST_W - 10, 32)
      b.sel = b:CreateTexture(nil, "BACKGROUND"); b.sel:SetAllPoints(); b.sel:SetColorTexture(1, 0.82, 0, 0.18); b.sel:Hide()
      if Suite.Theme and Suite.Theme.Enabled() then b.sel:SetColorTexture(1, 0.18, 0.62, 0.28) end
      local hl = b:CreateTexture(nil, "HIGHLIGHT"); hl:SetAllPoints(); hl:SetColorTexture(1, 1, 1, 0.08)
      b.icon = b:CreateTexture(nil, "ARTWORK"); b.icon:SetSize(24, 24); b.icon:SetPoint("LEFT", 4, 0)
      b.text = b:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
      b.text:SetPoint("LEFT", b.icon, "RIGHT", 6, 0); b.text:SetWidth(LIST_W - 56); b.text:SetJustifyH("LEFT")
      listButtons[i] = b
    end
    b.id = id
    b:ClearAllPoints()
    b:SetPoint("TOPLEFT", frame, "TOPLEFT", 18, -52 - (i - 1) * 34)
    b.icon:SetTexture(def.icon or "Interface\\Icons\\INV_Misc_QuestionMark")
    b.text:SetText(def.title)
    b:SetScript("OnClick", function() Select(id) end)
    b.sel:SetShown(id == selected)
    b:Show()
  end
  if Suite.Theme and Suite.Theme.Enabled() then Suite.Theme.Touch(frame) end
end
Suite.RefreshList = RebuildList


---------------------------------------------------------------- changelog view
local function Colorize(s)
  s = s:gsub("%*%*(.-)%*%*", "|cff7fe3ff%1|r")
  s = s:gsub("`(.-)`", "|cffffd200%1|r")
  return s
end

local function ChangelogText()
  local log = Suite.changelog
  if not log or #log == 0 then return "No changelog found." end
  local out = {}
  for i, r in ipairs(log) do
    if i == 1 then
      out[#out + 1] = "|cffffd200What's new in v" .. r.v .. "|r" .. (r.date and ("   |cff888888" .. r.date .. "|r") or "") .. "\n"
      for _, it in ipairs(r.items) do out[#out + 1] = "|cff69ccf0*|r " .. Colorize(it) .. "\n" end
      if #log > 1 then out[#out + 1] = "|cffffd200Earlier releases|r\n" end
    else
      out[#out + 1] = "|cffffffffv" .. r.v .. "|r" .. (r.date and ("   |cff888888" .. r.date .. "|r") or "")
      for _, it in ipairs(r.items) do
        local lead = it:match("^%*%*(.-)%*%*") or it:sub(1, 70)
        out[#out + 1] = "   |cff69ccf0*|r " .. lead
      end
      out[#out + 1] = ""
    end
  end
  return table.concat(out, "\n")
end

local function MarkChangelog()
  if not clogBtn then return end
  local seen = db().seenLog == Suite.bundleVersion
  clogBtn:SetText(seen and "Changelog" or "Changelog |cffff5050NEW|r")
  StyleBtn(clogBtn, 90)
end

local function BuildChangelog()
  clog = CreateFrame("Frame", nil, frame)
  clog:SetPoint("TOPLEFT", pane, "TOPLEFT", -6, 4); clog:SetPoint("BOTTOMRIGHT", pane, "BOTTOMRIGHT", 6, -4)
  clog:SetFrameLevel(frame:GetFrameLevel() + 20)
  clog.bg = clog:CreateTexture(nil, "BACKGROUND"); clog.bg:SetAllPoints(); clog.bg:SetColorTexture(0.06, 0.05, 0.1, 0.97)
  clog:EnableMouse(true); clog:EnableMouseWheel(true)
  local clip = CreateFrame("Frame", nil, clog); clip:SetPoint("TOPLEFT", 6, -4); clip:SetPoint("BOTTOMRIGHT", -6, 4)
  clip:SetClipsChildren(true)
  local text = clip:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
  text:SetPoint("TOPLEFT", 0, 0); text:SetWidth(W - PANE_X - 48)
  text:SetJustifyH("LEFT"); text:SetJustifyV("TOP"); text:SetSpacing(2)
  clog.text, clog.clip, clog.scroll = text, clip, 0
  clog:SetScript("OnMouseWheel", function(self, delta)
    local maxScroll = math.max(0, text:GetStringHeight() - clip:GetHeight() + 10)
    self.scroll = math.max(0, math.min(maxScroll, self.scroll - delta * 40))
    text:ClearAllPoints(); text:SetPoint("TOPLEFT", 0, self.scroll)
  end)
  clog:Hide()
end

local function BuildWindow()
  frame = CreateFrame("Frame", "MageSuiteFrame", UIParent, "BackdropTemplate")
  frame:SetSize(W, H); frame:SetPoint("CENTER")
  frame:SetBackdrop({ edgeFile = "Interface\\DialogFrame\\UI-DialogBox-Border", edgeSize = 32,
                      insets = { left = 8, right = 8, top = 8, bottom = 8 } })
  frame.bg = frame:CreateTexture(nil, "BACKGROUND")
  frame.bg:SetPoint("TOPLEFT", 8, -8); frame.bg:SetPoint("BOTTOMRIGHT", -8, 8)
  frame.bg:SetColorTexture(0.06, 0.06, 0.08, 1)
  frame:SetMovable(true); frame:EnableMouse(true); frame:RegisterForDrag("LeftButton")
  frame:SetScript("OnDragStart", frame.StartMoving); frame:SetScript("OnDragStop", frame.StopMovingOrSizing)
  frame:SetFrameStrata("HIGH"); frame:SetClampedToScreen(true); frame:Hide()
  tinsert(UISpecialFrames, "MageSuiteFrame")
  local TH = Suite.Theme and Suite.Theme.Enabled() and Suite.Theme
  if TH then TH.Skin(frame) end

  local title = frame:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
  title:SetPoint("TOP", 0, -16); title:SetText("Addon Suite 3000" .. (Suite.bundleVersion and ("  |cff888888v" .. Suite.bundleVersion .. "|r") or ""))
  if TH then TH.Title(title) end
  if TH then TH.CloseButton(frame) else CreateFrame("Button", nil, frame, "UIPanelCloseButton"):SetPoint("TOPRIGHT", -6, -6) end

  clogBtn = CreateFrame("Button", nil, frame, "UIPanelButtonTemplate")
  clogBtn:SetHeight(22); clogBtn:SetPoint("TOPRIGHT", -38, -6)
  clogBtn:SetScript("OnClick", function() Suite.ShowChangelog() end)
  clogBtn:SetScript("OnEnter", function(self)
    GameTooltip:SetOwner(self, "ANCHOR_BOTTOM"); GameTooltip:SetText("What's new in this version"); GameTooltip:Show()
  end)
  clogBtn:SetScript("OnLeave", function() GameTooltip:Hide() end)
  MarkChangelog()

  local sep = frame:CreateTexture(nil, "ARTWORK")
  sep:SetColorTexture(1, 0.82, 0, 0.3); sep:SetWidth(1)
  if TH then sep:SetColorTexture(TH.cyan[1], TH.cyan[2], TH.cyan[3], 0.5) end
  sep:SetPoint("TOPLEFT", PANE_X - 12, -48); sep:SetPoint("BOTTOMLEFT", PANE_X - 12, 20)

  pane = CreateFrame("Frame", nil, frame)
  pane:SetPoint("TOPLEFT", PANE_X, -52); pane:SetPoint("BOTTOMRIGHT", -24, 20)
  pane:SetClipsChildren(true)
  content = CreateFrame("Frame", nil, pane)
  content:SetSize(W - PANE_X - 30, 10)
  content:SetPoint("TOPLEFT")

  frame:EnableMouseWheel(true)
  frame:SetScript("OnMouseWheel", function(_, delta)
    local maxScroll = math.max(0, contentH - pane:GetHeight())
    scrollY = math.max(0, math.min(maxScroll, scrollY - delta * 40))
    content:ClearAllPoints(); content:SetPoint("TOPLEFT", pane, "TOPLEFT", 0, scrollY)
  end)
  frame:SetScript("OnShow", function() RefreshWidgets() end)

  RebuildList()
  local ids = AllIds()
  local want = db().selected
  local ok = false
  for _, id in ipairs(ids) do if id == want then ok = true end end
  Select(ok and want or ids[1])
end

function Suite.ShowChangelog(on)
  if not frame then BuildWindow() end
  if not clog then BuildChangelog() end
  if on == nil then on = not clog:IsShown() end
  if on then
    clog.text:SetText(ChangelogText())
    clog.scroll = 0; clog.text:ClearAllPoints(); clog.text:SetPoint("TOPLEFT", 0, 0)
    clog:Show()
    db().seenLog = Suite.bundleVersion
    MarkChangelog()
  else
    clog:Hide()
  end
end

function Suite.Toggle()
  if not frame then BuildWindow() end
  if frame:IsShown() then frame:Hide() else frame:Show() end
end
function Suite.Open(id)
  if not frame then BuildWindow() end
  frame:Show()
  if id and Def(id) then Select(id) end
end

---------------------------------------------------------------- minimap button
local function atan2(y, x)
  if x > 0 then return math.atan(y / x)
  elseif x < 0 then return math.atan(y / x) + (y >= 0 and math.pi or -math.pi)
  else return y > 0 and math.pi / 2 or (y < 0 and -math.pi / 2 or 0) end
end

local function BuildMinimap()
  local b = CreateFrame("Button", "MageSuiteMinimapButton", Minimap)
  Suite.minimap = b
  b:SetSize(31, 31); b:SetFrameStrata("MEDIUM"); b:SetFrameLevel(8)
  b:RegisterForClicks("LeftButtonUp", "RightButtonUp"); b:RegisterForDrag("LeftButton")
  b:SetHighlightTexture("Interface\\Minimap\\UI-Minimap-ZoomButton-Highlight")
  local icon = b:CreateTexture(nil, "ARTWORK")
  icon:SetTexture("Interface\\Icons\\INV_Misc_Gear_01"); icon:SetSize(20, 20); icon:SetPoint("CENTER", 0, 1)
  local border = b:CreateTexture(nil, "OVERLAY")
  border:SetTexture("Interface\\Minimap\\MiniMap-TrackingBorder"); border:SetSize(53, 53); border:SetPoint("TOPLEFT")
  function Suite.PlaceMinimap()
    local angle = db().minimap.angle or 3.6
    local r = (Minimap:GetWidth() / 2) + 4
    b:ClearAllPoints(); b:SetPoint("CENTER", Minimap, "CENTER", math.cos(angle) * r, math.sin(angle) * r)
  end
  b:SetScript("OnDragStart", function(self)
    self:SetScript("OnUpdate", function()
      local mx, my = Minimap:GetCenter(); local cx, cy = GetCursorPosition(); local sc = Minimap:GetEffectiveScale()
      db().minimap.angle = atan2(cy / sc - my, cx / sc - mx); Suite.PlaceMinimap()
    end)
  end)
  b:SetScript("OnDragStop", function(self) self:SetScript("OnUpdate", nil) end)
  b:SetScript("OnClick", function(_, mouse)
    if mouse == "RightButton" then Suite.Open(SUITE_ID) else Suite.Toggle() end
  end)
  b:SetScript("OnEnter", function(self)
    GameTooltip:SetOwner(self, "ANCHOR_LEFT")
    GameTooltip:SetText("Addon Suite 3000" .. (Suite.bundleVersion and ("  v" .. Suite.bundleVersion) or ""), 1, 0.82, 0)
    for _, id in ipairs(Suite.order) do GameTooltip:AddLine(Suite.registry[id].title, 0.9, 0.9, 0.9) end
    GameTooltip:AddLine(" ")
    GameTooltip:AddLine("Click: open / close", 1, 1, 1)
    GameTooltip:AddLine("Right click: suite settings", 0.7, 0.7, 0.7)
    GameTooltip:AddLine("Drag: move button", 0.7, 0.7, 0.7)
    GameTooltip:Show()
  end)
  b:SetScript("OnLeave", GameTooltip_Hide)
  Suite.PlaceMinimap()
  b:SetShown(not db().minimap.hide)
end

---------------------------------------------------------------- bootstrap
-- binding target
local tbtn = CreateFrame("Button", "MageSuiteToggle", UIParent)
tbtn:SetScript("OnClick", function() Suite.Toggle() end)
_G["BINDING_HEADER_MAGESUITE"] = "Addon Suite 3000"
_G["BINDING_NAME_CLICK MageSuiteToggle:LeftButton"] = "Open / close Addon Suite 3000"

local ev = CreateFrame("Frame")
ev:RegisterEvent("PLAYER_LOGIN")
ev:SetScript("OnEvent", function()
  Suite.builtin = BuiltIn()
  BuildMinimap()
end)

SLASH_MAGESUITE1 = "/suite"
SLASH_MAGESUITE2 = "/ms"
SLASH_MAGESUITE3 = "/as3000"
SlashCmdList["MAGESUITE"] = function(msg)
  msg = (msg or ""):lower():match("^%s*(.-)%s*$")
  if msg == "" then Suite.Toggle()
  elseif msg == "minimap" then
    local m = db().minimap; m.hide = not m.hide
    if Suite.minimap then Suite.minimap:SetShown(not m.hide) end
  elseif msg == "version" or msg == "versions" then
    print("|cff69ccf0Addon Suite 3000|r: bundle v" .. tostring(Suite.bundleVersion))
    for _, id in ipairs(Suite.order) do
      local d = Suite.registry[id]
      print(("  %s  v%s"):format(d.title, tostring(d.version or "?")))
    end
  elseif msg == "changelog" or msg == "changes" or msg == "new" then
    Suite.Open(); Suite.ShowChangelog(true)
  elseif msg == "list" then
    for _, id in ipairs(Suite.order) do print("|cff69ccf0Addon Suite 3000|r: " .. Suite.registry[id].title) end
  else
    for _, id in ipairs(Suite.order) do
      if id:lower() == msg or Suite.registry[id].title:lower() == msg then Suite.Open(id) return end
    end
    print("|cff69ccf0Addon Suite 3000|r: /suite  |  /suite minimap  |  /suite list  |  /suite version  |  /suite changelog  |  /suite <addon name>")
  end
end
