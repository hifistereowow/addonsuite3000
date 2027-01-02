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
--       switch  = {                                    -- optional: the ON/OFF button at the top of the page (and the status dot in the list)
--         label = "What the switch controls",          --   shown next to the button
--         help  = "What OFF does. Your settings are kept.",   -- (a muted line under it)
--         get = function() return true end,            --   is it on?
--         set = function(on) ... end,                  --   switch it (an addon with secure buttons waits for the end of combat inside this function)
--         note = function() return "waiting for combat to end" end,   -- optional: a short remark shown behind the label
--         why = "text for the tooltip of the grey dot",  -- optional
--         tip = "tooltip of the button",                 -- optional
--       },
--       active  = function() return true end,          -- optional, for anything else that can make an addon inactive (for example "mages only"):
--                                                      --   false (and a reason) = the dot in the list turns grey. An addon with a switch needs none.
--       commands = { "/my  - open", "/my help" },      -- optional: listed on the page
--       options = {                                    -- optional (table or function returning one)
--         { type = "header",  label = "General" },
--         { type = "text",    label = "Some explanatory text" },
--         { type = "toggle",  label = "Enable x", tip = "...", get = function() return ... end, set = function(v) ... end },
--         { type = "stepper", label = "Amount", min = 0, max = 10, step = 1, get = ..., set = ..., fmt = "%d",
--           show = function(v) if v == 0 then return "off" end end },   -- optional: text for a value (nil = use fmt)
--         { type = "choice",  label = "Mode", values = { "a", "b" }, get = ..., set = ... },
--         { type = "button",  label = "Do it", func = function() ... end, primary = true },   -- primary: filled pink button
--         { type = "chips",   items = { { label = "Group 1", get = function() return true end, set = function(v) ... end }, ... }, perRow = 8 },
--       },
--     })
--   end
--
--   MageSuite.IsActive(id)       -> on, why     (the same answer the dot shows)
--   MageSuite.SetSwitch(id, on)  -> true/false  (what the ON/OFF button does; /suite on NAME and /suite off NAME use it)
--   MageSuite.RefreshStatus()      repaints the dots at once (the open window also does it twice a second)

MageSuite = MageSuite or {}
local function Meta(name, key)
  local f = (C_AddOns and C_AddOns.GetAddOnMetadata) or _G.GetAddOnMetadata
  return f and f(name, key) or nil
end
local Suite = MageSuite
Suite.bundleVersion = Meta("MageSuite", "X-Bundle-Version") or Meta("MageSuite", "Version")
Suite.registry, Suite.order = {}, {}

local SUITE_ID = "_suite"
local FC = Suite.FirstClass            -- "First Class" window style (ThemeFC.lua)
local fcui                             -- set while the First Class window is in use

-- fit a button to its text; apply the neon skin when the theme is on
local function StyleBtn(b, minW, kind)
  if fcui then FC.Button(b, kind); FC.Fit(b, minW); return end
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

local STYLE_NAMES = { "First Class", "Miami", "Plain" }
local function StyleName()
  local s = FC and FC.Style() or (db().theme == false and "plain" or "miami")
  return s == "firstclass" and "First Class" or (s == "miami" and "Miami" or "Plain")
end
local function SetStyle(name)
  if name == "Plain" then db().theme = false
  else db().theme = true; db().style = (name == "Miami") and "miami" or "firstclass" end
  print("|cff69ccf0Addon Suite 3000|r: window style set to " .. name .. ". Type /reload to apply it.")
  Suite.ReloadPrompt()
  if Suite.styleBtn then Suite.styleBtn.SetStyleName(name) end
end
function Suite.CycleStyle()
  local cur = StyleName()
  for i, n in ipairs(STYLE_NAMES) do
    if n == cur then SetStyle(STYLE_NAMES[i % #STYLE_NAMES + 1]); return end
  end
  SetStyle(STYLE_NAMES[1])
end
---------------------------------------------------------------- Escape key and reload prompt
-- Nothing in the suite is written into a table or a global that the stock UI owns. UISpecialFrames (the Escape list) and
-- StaticPopupDialogs (the popup list) are shared with the game: a write from an addon marks them as tainted, and the game
-- then refuses actions that have nothing to do with the addon (Escape, action bar updates). So the windows close on Escape
-- through their own key handler, and the reload question is a small window of our own.
-- (For a window that holds secure buttons the keys go through a separate small frame instead, see Mage Scrolls.)
function Suite.CloseOnEscape(f)
  f:EnableKeyboard(true)
  f:SetPropagateKeyboardInput(true)
  f:SetScript("OnKeyDown", function(self, key)
    if key == "ESCAPE" then
      self:SetPropagateKeyboardInput(false)       -- this Escape closes the window and goes no further
      self:Hide()
    else
      self:SetPropagateKeyboardInput(true)        -- every other key goes on to the game
    end
  end)
end

local prompt
function Suite.ReloadPrompt()
  if not prompt then
    local f = CreateFrame("Frame", "MageSuiteReloadPrompt", UIParent, "BackdropTemplate")
    f:SetSize(390, 118); f:SetPoint("CENTER", 0, 170)
    f:SetFrameStrata("DIALOG"); f:SetClampedToScreen(true)
    f:SetBackdrop({ bgFile = "Interface\\Buttons\\WHITE8X8", edgeFile = "Interface\\Buttons\\WHITE8X8", edgeSize = 2 })
    f:SetBackdropColor(0.06, 0.03, 0.13, 0.97); f:SetBackdropBorderColor(1, 0.18, 0.62, 1)
    local t = f:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
    t:SetPoint("TOPLEFT", 18, -18); t:SetWidth(354); t:SetJustifyH("LEFT")
    t:SetText("Addon Suite 3000: reload the interface now to apply the new window style?")
    local yes = CreateFrame("Button", nil, f, "UIPanelButtonTemplate")
    yes:SetSize(130, 26); yes:SetPoint("BOTTOMRIGHT", f, "BOTTOM", -8, 16); yes:SetText("Reload now")
    local no = CreateFrame("Button", nil, f, "UIPanelButtonTemplate")
    no:SetSize(130, 26); no:SetPoint("BOTTOMLEFT", f, "BOTTOM", 8, 16); no:SetText("Later")
    StyleBtn(yes, 130, "primary"); StyleBtn(no, 130)
    yes:SetScript("OnClick", function() ReloadUI() end)
    no:SetScript("OnClick", function() f:Hide() end)
    Suite.CloseOnEscape(f)
    f:Hide()
    prompt = f
  end
  prompt:Show()
end

---------------------------------------------------------------- taint check (/suite taint)
-- Lists anything of ours that sits in a global or a table that the stock UI owns. The suite should list nothing: names that
-- belong to the suite itself (frames, saved variables, slash commands, key binding texts) are left out.
local OURS = { MageSuite = true, MageScrolls = true, MageGems = true, MageIntel = true, MageWand = true,
               MageSheepFocus = true, MageTrade = true, DungeonUpgrades = true, MageLibrary = true, MageReagents = true,
               MagePortals = true, MageCamera = true, WarlockDrain = true, WarlockStones = true, PaladinSeals = true, PaladinReagents = true,
               PaladinMacros = true, Tradecraft = true }
local function OwnName(k) return k:find("^Mage") or k:find("^DungeonUpgrades") or k:find("^WarlockDrain") or k:find("^WarlockStones") or k:find("^PaladinSeals") or k:find("^PaladinReagents") or k:find("^PaladinMacros") or k:find("^Tradecraft") or k:find("^SLASH_") or k:find("^BINDING_") end
function Suite.TaintReport()
  local say = function(m) print("|cff69ccf0Addon Suite 3000|r: " .. m) end
  if not issecurevariable then say("taint check: this game version has no issecurevariable."); return end
  local found, n = {}, 0
  local function Note(name, who)
    n = n + 1
    if n <= 20 then found[#found + 1] = "  " .. name .. "  (" .. who .. ")" end
  end
  for k in pairs(_G) do
    if type(k) == "string" and not OwnName(k) then
      local secure, who = issecurevariable(_G, k)
      if not secure and OURS[who or ""] then Note(k, who) end
    end
  end
  for _, tn in ipairs({ "UISpecialFrames", "StaticPopupDialogs" }) do
    local t = _G[tn]
    if type(t) == "table" then
      for key in pairs(t) do
        local secure, who = issecurevariable(t, key)
        if not secure and OURS[who or ""] then Note(tn .. "[" .. tostring(key) .. "]", who) end
      end
    end
  end
  if n == 0 then
    say("taint check: nothing of ours sits in a game global or table.")
  else
    say("taint check: " .. n .. " thing(s) of ours sit in game names (a game name is not ours to change):")
    for _, l in ipairs(found) do print(l) end
    if n > #found then print("  ... and " .. (n - #found) .. " more") end
  end
end

local function BuiltIn()
  return {
    id = SUITE_ID, title = "Suite settings", icon = "Interface\\Icons\\INV_Misc_Gear_01",
    notes = "Settings for this window. Every addon you add to the suite gets its own page in the list on the left.",
    commands = { "/suite  (or /ms)  - open or close this window", "/suite status  - which addons are switched on",
                 "/suite on NAME  or  /suite off NAME  - switch an addon from the chat", "/suite taint  - check that the suite leaves the game's own tables alone" },
    options = {
      { type = "toggle", label = "Show minimap button",
        get = function() return not db().minimap.hide end,
        set = function(v) db().minimap.hide = not v; if Suite.minimap then Suite.minimap:SetShown(v) end end },
      { type = "choice", label = "Window style (needs /reload)", values = STYLE_NAMES,
        tip = "First Class: sunset drive scene behind glass panels. Miami: the earlier neon look. Plain: no theme.",
        get = StyleName, set = SetStyle },
      { type = "toggle", label = "Animate the background",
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
local pageLive = {}         -- the parts of the open page that follow the addon's ON/OFF switch (the switch row, the Open button)
local pool = { fs = {}, toggle = {}, stepper = {}, choice = {}, button = {}, hdr = {}, chip = {}, tag = {}, switch = {} }
local used = { fs = 0, toggle = 0, stepper = 0, choice = 0, button = 0, hdr = 0, chip = 0, tag = 0, switch = 0 }
local scrollY, contentH = 0, 0
local DOT_ON, DOT_OFF = { 0.37, 0.88, 0.54 }, { 0.46, 0.46, 0.52 }      -- the status colours: green on, grey off (the dots in the list, the ON button)

-- The addon list on the left scrolls by whole rows: rows outside the visible range are hidden, the rest are placed from the top.
local listArea, listBar                  -- its mouse area (wheel, drag) and the scroll indicator
local listFirst, listCount = 1, 0        -- first visible row, number of rows
local CLASSIC_LIST = { x = 18, y = 52, step = 34, vis = 12 }          -- rows of the Miami and Plain looks (First Class: FC.LIST)
local function ListGeo()
  if fcui then return { x = FC.LIST.x, y = FC.LIST.y, step = FC.LIST.h + FC.LIST.gap, vis = FC.LIST.vis } end
  return CLASSIC_LIST
end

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
  wipe(widgets); wipe(pageLive)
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

local function RefreshWidgets()
  for _, w in ipairs(widgets) do w.Update() end
  if Suite.RefreshStatus then Suite.RefreshStatus() end
end

-- plain group chip for the classic looks (First Class has its own, see ThemeFC.lua)
local function ClassicChip(parent)
  local b = CreateFrame("Button", nil, parent, "UIPanelButtonTemplate"); b:SetSize(54, 24)
  function b.SetSel(on)
    local fs = b:GetFontString()
    if fs then if on then fs:SetTextColor(0.3, 1, 0.5) else fs:SetTextColor(1, 0.82, 0) end end
  end
  if Suite.Theme and Suite.Theme.Enabled() then Suite.Theme.Button(b) end
  return b
end

local function Layout(def)
  ReleaseAll()
  local fc = fcui
  local X0 = fc and FC.PANE.inset or 4
  local TW = fc and 470 or 480                     -- width of text blocks
  local y = fc and -(FC.PANE.top + 4) or -4
  local function place(obj, h, x)
    obj:ClearAllPoints(); obj:SetPoint("TOPLEFT", content, "TOPLEFT", x or X0, y); y = y - h
  end

  local t = FS("GameFontNormalLarge", TW)
  if fc then
    FC.TitleText(t); t:SetWidth(0); t:SetText(def.title); place(t, 30)
    if def.version then
      local tag = Acquire("tag", function() return FC.NewTag(content) end)
      tag:SetText("v" .. def.version)
      tag:ClearAllPoints(); tag:SetPoint("LEFT", t, "RIGHT", 10, -2)
    end
  else
    t:SetText(def.title .. (def.version and ("  |cff888888v" .. def.version .. "|r") or ""))
    place(t, 30)
  end
  if def.notes then
    local n = FS("GameFontHighlight", TW); n:SetText(def.notes)
    if fc then FC.Font(n, 11); n:SetTextColor(FC.muted[1], FC.muted[2], FC.muted[3])
    else n:SetTextColor(0.85, 0.85, 0.85) end
    place(n, n:GetStringHeight() + (fc and 14 or 10))
  end
  -- the ON/OFF button of the addon (see "switch" at the top of this file)
  local sw = def.switch
  if type(sw) == "table" and type(sw.get) == "function" and type(sw.set) == "function" then
    local row = Acquire("switch", function()
      local r = CreateFrame("Frame", nil, content)
      r:SetSize(TW, fc and 32 or 28)
      r.btn = CreateFrame("Button", nil, r, "UIPanelButtonTemplate")
      r.btn:SetSize(72, fc and 28 or 24); r.btn:SetPoint("LEFT", r, "LEFT", 0, 0)
      r.txt = r:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
      r.txt:SetPoint("LEFT", r.btn, "RIGHT", 14, 0); r.txt:SetWidth(TW - 90); r.txt:SetJustifyH("LEFT"); r.txt:SetWordWrap(false)
      if fc then FC.Font(r.txt, 13) end
      return r
    end)
    row.Update = function()
      local on = Suite.SwitchOn(def)
      local b = row.btn
      b:SetText(on and "ON" or "OFF")
      StyleBtn(b, 72, on and "on" or "off")
      if not fcui then
        local fs = b:GetFontString()
        if fs then if on then fs:SetTextColor(DOT_ON[1], DOT_ON[2], DOT_ON[3]) else fs:SetTextColor(0.62, 0.62, 0.68) end end
      end
      local ok, note = false, nil
      if type(sw.note) == "function" then ok, note = pcall(sw.note) end
      local label = sw.label or def.title
      if fc then
        if on then row.txt:SetTextColor(1, 1, 1) else row.txt:SetTextColor(FC.muted[1], FC.muted[2], FC.muted[3]) end
      else
        if on then row.txt:SetTextColor(1, 1, 1) else row.txt:SetTextColor(0.62, 0.62, 0.68) end
      end
      row.txt:SetText(label .. ((ok and note) and ("  |cffffb333(" .. tostring(note) .. ")|r") or ""))
    end
    row.btn:SetScript("OnClick", function()
      Suite.SetSwitch(def.id, not Suite.SwitchOn(def))
      RefreshWidgets()
    end)
    Tip(row.btn, sw.tip or "Switch this addon on or off. Your settings are kept.")
    pageLive[#pageLive + 1] = row
    row.Update()
    place(row, fc and 36 or 32)
    if sw.help then
      local h = FS("GameFontHighlightSmall", TW); h:SetText(sw.help)
      if fc then FC.Font(h, 11); h:SetTextColor(FC.muted[1], FC.muted[2], FC.muted[3]) else h:SetTextColor(0.7, 0.7, 0.7) end
      place(h, h:GetStringHeight() + 10)
    end
  end
  if def.open then
    local b = Acquire("button", function()
      local bb = CreateFrame("Button", nil, content, "UIPanelButtonTemplate"); bb:SetSize(150, fc and 30 or 24); return bb
    end)
    b:SetHeight(fc and 30 or 24); b:SetText("Open " .. (def.shortTitle or def.title)); StyleBtn(b, 110, "primary")
    b:SetScript("OnClick", function() if frame then frame:Hide() end; def.open() end); Tip(b, nil)
    b.Update = function()                                          -- an addon that is switched off cannot be opened
      local on = Suite.SwitchOn(def)
      b:SetEnabled(on); b:SetAlpha(on and 1 or 0.45)
    end
    pageLive[#pageLive + 1] = b
    b.Update()
    place(b, fc and 42 or 34)
  end
  if not fc and def.commands and #def.commands > 0 then
    local c = FS("GameFontNormalSmall", TW)
    c:SetText("|cffffd100Commands|r\n|cffaaaaaa" .. table.concat(def.commands, "\n") .. "|r")
    place(c, c:GetStringHeight() + 12)
  end

  local opts = def.options
  if type(opts) == "function" then opts = opts() end
  for _, o in ipairs(opts or {}) do
    if o.type == "header" then
      y = y - (fc and 12 or 6)
      if fc then
        local h = Acquire("hdr", function() return FC.NewHeader(content) end)
        h:SetText(o.label); place(h, 26)
      else
        local h = FS("GameFontNormal", TW); h:SetText(o.label); place(h, 22)
      end
    elseif o.type == "text" then
      local h = FS("GameFontHighlightSmall", TW); h:SetText(o.label)
      if fc then FC.Font(h, 11); h:SetTextColor(FC.muted[1], FC.muted[2], FC.muted[3]) else h:SetTextColor(0.7, 0.7, 0.7) end
      place(h, h:GetStringHeight() + 6)
    elseif o.type == "toggle" then
      local cb = Acquire("toggle", function()
        local c = CreateFrame("CheckButton", nil, content, "UICheckButtonTemplate")
        c.lbl = c:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
        c.lbl:SetPoint("LEFT", c, "RIGHT", 2, 1)
        if fc then FC.Toggle(c) end
        return c
      end)
      if not fc then cb:SetSize(26, 26) end
      cb.lbl:SetText(o.label)
      cb:SetScript("OnClick", function(self) o.set(self:GetChecked() and true or false); RefreshWidgets() end)
      cb.Update = function() cb:SetChecked(o.get() and true or false); if cb.fcRefresh then cb.fcRefresh() end end
      cb.Update(); Tip(cb, o.tip); widgets[#widgets + 1] = cb
      place(cb, 28)
    elseif o.type == "stepper" then
      local s = Acquire("stepper", function()
        if fc then return FC.NewStepper(content) end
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
        v = math.floor(v * 1000 + 0.5) / 1000                      -- (steps like 0.1 add up to 0.30000000000000004)
        o.set(v); RefreshWidgets()
      end
      s.minus:SetScript("OnClick", function() Set((o.get() or o.min) - step) end)
      s.plus:SetScript("OnClick", function() Set((o.get() or o.min) + step) end)
      s.Update = function()
        local v, txt = o.get(), nil
        if o.show and v ~= nil then local ok, r = pcall(o.show, v); if ok and r then txt = tostring(r) end end     -- show: a word for a value ("off")
        s.val:SetText(txt or (o.fmt or "%s"):format(v or "?"))
      end
      s.Update(); Tip(s, o.tip); widgets[#widgets + 1] = s
      place(s, fc and 32 or 28)
    elseif o.type == "choice" then
      local s = Acquire("choice", function()
        if fc then return FC.NewChoice(content) end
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
      s.Update = function() s.btn:SetText(tostring(o.get())); StyleBtn(s.btn, 110, "secondary") end
      s.Update(); Tip(s.btn, (o.tip and (o.tip .. "\n") or "") .. "Left click: next, right click: previous")
      widgets[#widgets + 1] = s
      place(s, fc and 34 or 28)
    elseif o.type == "button" then
      local b = Acquire("button", function()
        local bb = CreateFrame("Button", nil, content, "UIPanelButtonTemplate"); bb:SetSize(150, fc and 30 or 24); return bb
      end)
      b:SetHeight(fc and 30 or 24); b:SetText(o.label); b:SetEnabled(true); b:SetAlpha(1)
      StyleBtn(b, math.max(110, o.width or 0), o.primary and "primary" or "secondary")
      b:SetScript("OnClick", function() o.func(); RefreshWidgets() end); Tip(b, o.tip)
      place(b, fc and 40 or 32)
    elseif o.type == "chips" then
      local perRow = o.perRow or 8
      local rows = 0
      for i, item in ipairs(o.items or {}) do
        local c = Acquire("chip", function()
          if fc then return FC.NewChip(content) end
          return ClassicChip(content)
        end)
        local col, row = (i - 1) % perRow, math.floor((i - 1) / perRow)
        rows = math.max(rows, row + 1)
        c:SetText(item.label)
        c:ClearAllPoints(); c:SetPoint("TOPLEFT", content, "TOPLEFT", X0 + col * 60, y - row * (fc and 33 or 28))
        c:SetScript("OnClick", function() item.set(not item.get()); RefreshWidgets() end)
        c.Update = function() c.SetSel(item.get() and true or false) end
        c.Update(); Tip(c, item.tip); widgets[#widgets + 1] = c
      end
      y = y - rows * (fc and 33 or 28) - 4
    end
  end

  if fc and def.commands and #def.commands > 0 then
    y = y - 12
    local h = Acquire("hdr", function() return FC.NewHeader(content) end)
    h:SetText("Commands"); place(h, 24)
    local c = FS("GameFontNormalSmall", TW)
    FC.Font(c, 11); c:SetTextColor(FC.dim[1], FC.dim[2], FC.dim[3]); c:SetSpacing(3)
    c:SetText(table.concat(def.commands, "\n"))
    place(c, c:GetStringHeight() + 12)
  end
  contentH = -y + (fc and 22 or 10)
  scrollY = 0
  content:ClearAllPoints(); content:SetPoint("TOPLEFT", pane, "TOPLEFT", 0, 0)
  if fcui then fcui.SetScroll(0, contentH, fcui.paneH) end
end

-- mouse wheel on the options page
local function ScrollPane(delta)
  local ph = fcui and fcui.paneH or pane:GetHeight()
  local maxScroll = math.max(0, contentH - ph)
  scrollY = math.max(0, math.min(maxScroll, scrollY - delta * 40))
  content:ClearAllPoints(); content:SetPoint("TOPLEFT", pane, "TOPLEFT", 0, scrollY)
  if fcui then fcui.SetScroll(scrollY, contentH, ph) end
end

-- the addon list: show the rows from listFirst on, hide the others, update the scroll indicator
local function PlaceList()
  local g = ListGeo()
  for i, b in ipairs(listButtons) do
    if i > listCount or i < listFirst or i >= listFirst + g.vis then
      b:Hide()
    else
      b:ClearAllPoints()
      b:SetPoint("TOPLEFT", frame, "TOPLEFT", g.x, -(g.y + (i - listFirst) * g.step))
      b:Show()
    end
  end
  if fcui then fcui.SetListScroll(listFirst, listCount, g.vis)
  elseif listBar then listBar.Set(listFirst, listCount, g.vis) end
end

local function ScrollList(first)
  local g = ListGeo()
  first = math.max(1, math.min(first, math.max(1, listCount - g.vis + 1)))
  if first ~= listFirst then listFirst = first; PlaceList() end
end

local function ShowRow(id)           -- scroll the list just far enough for this row to be visible
  local g = ListGeo()
  for i = 1, listCount do
    local b = listButtons[i]
    if b and b.id == id then
      if i < listFirst then ScrollList(i) elseif i >= listFirst + g.vis then ScrollList(i - g.vis + 1) end
      return
    end
  end
end

local function Select(id)
  if clog then clog:Hide() end
  selected = id
  db().selected = id
  if frame then ShowRow(id) end
  for _, b in ipairs(listButtons) do
    if b.SetSelected then b.SetSelected(b.id == id) else b.sel:SetShown(b.id == id) end
  end
  local def = Def(id)
  if def and frame then Layout(def) end
  if frame and not fcui and Suite.Theme and Suite.Theme.Enabled() then Suite.Theme.Touch(frame) end
end

---------------------------------------------------------------- the status dot of a row
-- An addon registers a  switch = { get, set, label, help }  (its ON/OFF button on the page, see the top of this file). Switched off: its dot in
-- the list turns grey and the tooltip says what it controls. An addon may also pass  active = function() return true | false, "why" end  for anything
-- else that makes it inactive (for example a class check). No switch and no function, a function that fails, or an answer of nil: the addon counts as on.
function Suite.SwitchOn(def)
  local sw = def and def.switch
  if type(sw) ~= "table" or type(sw.get) ~= "function" then return true end
  local ok, on = pcall(sw.get)
  if not ok then return true end
  return on and true or false
end

function Suite.IsActive(id)
  local def = Suite.registry[id]
  if not def then return true end
  if not Suite.SwitchOn(def) then
    local sw = def.switch
    return false, sw.why or ((sw.label or def.title) .. " is switched off. Press ON on its page to switch it on again.")
  end
  if type(def.active) ~= "function" then return true end
  local ok, on, why = pcall(def.active)
  if not ok then return true end
  return on ~= false, why
end

-- what the ON/OFF button does (and /suite on NAME, /suite off NAME): true when the addon has a switch and it was set
function Suite.SetSwitch(id, on)
  local def = Suite.registry[id]
  local sw = def and def.switch
  if type(sw) ~= "table" or type(sw.set) ~= "function" then return false end
  local ok, err = pcall(sw.set, on and true or false)
  if not ok then print("|cff69ccf0Addon Suite 3000|r: |cffff4040" .. (def.title or id) .. " could not be switched: " .. tostring(err) .. "|r") return false end
  Suite.RefreshStatus()
  return true
end

local function PaintDot(b, on)
  if b.paintedOn == on then return end
  b.paintedOn = on
  if fcui then b.SetActive(on)                                -- First Class: round dot with a glow (ThemeFC.lua)
  else local c = on and DOT_ON or DOT_OFF; b.dot:SetVertexColor(c[1], c[2], c[3], 1) end
end

function Suite.RefreshStatus()
  for i = 1, listCount do
    local b = listButtons[i]
    if b and b.id then
      local on, why = Suite.IsActive(b.id)
      b.on, b.why = on, why
      PaintDot(b, on)
    end
  end
  for _, w in ipairs(pageLive) do w.Update() end                  -- the ON/OFF row and the Open button of the page that is open
end

local function RowTip(b)
  local def = b.id and b.id ~= SUITE_ID and Suite.registry[b.id]
  if not def then return end
  GameTooltip:SetOwner(b, "ANCHOR_RIGHT")
  GameTooltip:SetText(def.title or b.id, 1, 1, 1)
  local on, why = Suite.IsActive(b.id)
  if on then
    GameTooltip:AddLine("Active", DOT_ON[1], DOT_ON[2], DOT_ON[3])
    if def.switch then GameTooltip:AddLine("Switch it off with the ON/OFF button on its page.", 0.7, 0.7, 0.75, true)
    elseif type(def.active) ~= "function" then GameTooltip:AddLine("This addon has no on/off switch.", 0.7, 0.7, 0.75, true) end
  else
    GameTooltip:AddLine("Switched off", 0.8, 0.8, 0.85)
    if why then GameTooltip:AddLine(why, 0.7, 0.7, 0.75, true) end
  end
  GameTooltip:Show()
end

local function RebuildList()
  if not frame then return end
  local ids = AllIds()
  listCount = #ids
  for i, id in ipairs(ids) do
    local def = Def(id)
    local b = listButtons[i]
    if not b then
      b = CreateFrame("Button", nil, listArea)
      if fcui then
        b:SetFrameLevel(fcui.level + 1)
        b:SetSize(FC.LIST.w, FC.LIST.h)
        FC.Row(b)
      else
        b:SetSize(LIST_W - 10, 32)
        b.sel = b:CreateTexture(nil, "BACKGROUND"); b.sel:SetAllPoints(); b.sel:SetColorTexture(1, 0.82, 0, 0.18); b.sel:Hide()
        if Suite.Theme and Suite.Theme.Enabled() then b.sel:SetColorTexture(1, 0.18, 0.62, 0.28) end
        local hl = b:CreateTexture(nil, "HIGHLIGHT"); hl:SetAllPoints(); hl:SetColorTexture(1, 1, 1, 0.08)
        b.icon = b:CreateTexture(nil, "ARTWORK"); b.icon:SetSize(24, 24); b.icon:SetPoint("LEFT", 4, 0)
        b.text = b:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
        b.text:SetPoint("LEFT", b.icon, "RIGHT", 6, 0); b.text:SetWidth(LIST_W - 56); b.text:SetJustifyH("LEFT")
        b.dot = b:CreateTexture(nil, "ARTWORK"); b.dot:SetSize(6, 6); b.dot:SetPoint("RIGHT", b, "RIGHT", -5, 0)
        local media = Suite.FCData and Suite.FCData.media
        if media then b.dot:SetTexture(media .. "fc_disc.tga") else b.dot:SetColorTexture(1, 1, 1, 1) end
        b.dot:SetVertexColor(DOT_ON[1], DOT_ON[2], DOT_ON[3], 1)
      end
      b:SetScript("OnEnter", RowTip)
      b:SetScript("OnLeave", function() GameTooltip:Hide() end)
      listButtons[i] = b
    end
    b.id = id
    b.icon:SetTexture(def.icon or "Interface\\Icons\\INV_Misc_QuestionMark")
    if fcui then b.icon:SetTexCoord(0.08, 0.92, 0.08, 0.92) end
    b.text:SetText(def.title)
    b:SetScript("OnClick", function() Select(id) end)
    if fcui then b.SetSelected(id == selected) else b.sel:SetShown(id == selected) end
  end
  listFirst = math.max(1, math.min(listFirst, math.max(1, listCount - ListGeo().vis + 1)))
  PlaceList()
  Suite.RefreshStatus()
  if not fcui and Suite.Theme and Suite.Theme.Enabled() then Suite.Theme.Touch(frame) end
end
Suite.RefreshList = RebuildList
function Suite.ScrollState() return { pane = scrollY, list = listFirst, rows = listCount } end      -- (read-only, for the tests)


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
  if fcui then
    clogBtn:SetText("Changelog")
    FC.ChangelogButton(clogBtn, not seen)
    return
  end
  clogBtn:SetText(seen and "Changelog" or "Changelog |cffff5050NEW|r")
  StyleBtn(clogBtn, 90)
end

local function BuildChangelog()
  clog = CreateFrame("Frame", nil, frame)
  if fcui then
    clog:SetPoint("TOPLEFT", pane, "TOPLEFT", FC.PANE.inset - 6, 4 - FC.PANE.top); clog:SetPoint("BOTTOMRIGHT", pane, "BOTTOMRIGHT", 6, -4)
  else
    clog:SetPoint("TOPLEFT", pane, "TOPLEFT", -6, 4); clog:SetPoint("BOTTOMRIGHT", pane, "BOTTOMRIGHT", 6, -4)
  end
  clog:SetFrameLevel(frame:GetFrameLevel() + 20)
  clog.bg = clog:CreateTexture(nil, "BACKGROUND"); clog.bg:SetAllPoints(); clog.bg:SetColorTexture(0.06, 0.05, 0.1, 0.97)
  if fcui then FC.StyleOverlay(clog) end
  clog:EnableMouse(true); clog:EnableMouseWheel(true)
  local px, py = fcui and 14 or 6, fcui and 10 or 4
  local clip = CreateFrame("Frame", nil, clog); clip:SetPoint("TOPLEFT", px, -py); clip:SetPoint("BOTTOMRIGHT", -px, py)
  clip:SetClipsChildren(true)
  local inner = CreateFrame("Frame", nil, clip); inner:SetAllPoints(clip)          -- the text sits in a child frame, which is what gets clipped
  local text = inner:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
  text:SetPoint("TOPLEFT", 0, 0); text:SetWidth(fcui and (FC.PANE.w - FC.PANE.inset - 24) or (W - PANE_X - 48))
  text:SetJustifyH("LEFT"); text:SetJustifyV("TOP"); text:SetSpacing(2)
  clog.text, clog.clip, clog.scroll = text, clip, 0
  clog:SetScript("OnMouseWheel", function(self, delta)
    local maxScroll = math.max(0, text:GetStringHeight() - clip:GetHeight() + 10)
    self.scroll = math.max(0, math.min(maxScroll, self.scroll - delta * 40))
    text:ClearAllPoints(); text:SetPoint("TOPLEFT", 0, self.scroll)
  end)
  clog:Hide()
end

-- thin scroll indicator next to the list of the classic looks (First Class draws its own: fcui.SetListScroll)
local function MakeListBar(c)
  local g = ListGeo()
  local h = g.vis * g.step - 2
  local sb = CreateFrame("Frame", nil, frame)
  sb:SetPoint("TOPLEFT", frame, "TOPLEFT", g.x + LIST_W - 10 + 3, -g.y); sb:SetSize(3, h)
  sb:SetFrameLevel(frame:GetFrameLevel() + 4)
  local track = sb:CreateTexture(nil, "BACKGROUND"); track:SetAllPoints(sb); track:SetColorTexture(1, 1, 1, 0.08)
  local thumb = sb:CreateTexture(nil, "ARTWORK"); thumb:SetColorTexture(c[1], c[2], c[3], 0.85)
  sb.thumb = thumb
  sb:Hide()
  function sb.Set(first, total, vis)
    if total <= vis then sb:Hide(); return end
    sb:Show()
    local th = math.max(24, h * vis / total)
    thumb:SetSize(3, th)
    thumb:ClearAllPoints(); thumb:SetPoint("TOPLEFT", sb, "TOPLEFT", 0, -((h - th) * (first - 1) / (total - vis)))
  end
  return sb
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
  Suite.CloseOnEscape(frame)

  fcui = nil
  if FC and FC.Active() then
    local res, err = FC.Build(frame)
    if res then
      fcui = res; fcui.paneH = res.H - FC.PANE.y - FC.PANE.bottom
      W, H = res.W, res.H
    else
      frame:SetSize(W, H)
      if frame.bg then frame.bg:Show() end
      print("|cff69ccf0Addon Suite 3000|r: the First Class look could not be built (" .. tostring(err) .. "). Using the Miami look.")
    end
  end
  local TH = (not fcui) and Suite.Theme and Suite.Theme.Enabled() and Suite.Theme
  if TH then TH.Skin(frame) end
  local lvl = fcui and fcui.level

  if not fcui then
    local title = frame:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
    title:SetPoint("TOP", 0, -16); title:SetText("Addon Suite 3000" .. (Suite.bundleVersion and ("  |cff888888v" .. Suite.bundleVersion .. "|r") or ""))
    if TH then TH.Title(title) end
  end
  if fcui then FC.Close(frame, lvl)
  elseif TH then TH.CloseButton(frame)
  else CreateFrame("Button", nil, frame, "UIPanelCloseButton"):SetPoint("TOPRIGHT", -6, -6) end

  clogBtn = CreateFrame("Button", nil, frame, "UIPanelButtonTemplate")
  if fcui then
    clogBtn:SetHeight(26); clogBtn:SetPoint("TOPRIGHT", -52, -16); clogBtn:SetFrameLevel(lvl)
  else
    clogBtn:SetHeight(22); clogBtn:SetPoint("TOPRIGHT", -38, -6)
  end
  clogBtn:SetScript("OnClick", function() Suite.ShowChangelog() end)
  clogBtn:SetScript("OnEnter", function(self)
    GameTooltip:SetOwner(self, "ANCHOR_BOTTOM"); GameTooltip:SetText("What's new in this version"); GameTooltip:Show()
  end)
  clogBtn:SetScript("OnLeave", function() GameTooltip:Hide() end)
  MarkChangelog()

  if not fcui then
    local sep = frame:CreateTexture(nil, "ARTWORK")
    sep:SetColorTexture(1, 0.82, 0, 0.3); sep:SetWidth(1)
    if TH then sep:SetColorTexture(TH.cyan[1], TH.cyan[2], TH.cyan[3], 0.5) end
    sep:SetPoint("TOPLEFT", PANE_X - 12, -48); sep:SetPoint("BOTTOMLEFT", PANE_X - 12, 20)
  end

  pane = CreateFrame("Frame", nil, frame)
  if fcui then
    pane:SetFrameLevel(lvl)
    pane:SetPoint("TOPLEFT", FC.PANE.x, -FC.PANE.y); pane:SetPoint("BOTTOMRIGHT", -FC.PANE.right, FC.PANE.bottom)
  else
    pane:SetPoint("TOPLEFT", PANE_X, -52); pane:SetPoint("BOTTOMRIGHT", -24, 20)
  end
  pane:SetClipsChildren(true)
  content = CreateFrame("Frame", nil, pane)
  content:SetSize(fcui and FC.PANE.w or (W - PANE_X - 30), 10)
  content:SetPoint("TOPLEFT")

  if fcui then
    local _, styleBtn = FC.Footer(frame, lvl - 1, Suite.CycleStyle)
    styleBtn.SetStyleName(StyleName())
    Suite.styleBtn = styleBtn
  end

  frame:EnableMouseWheel(true)
  frame:SetScript("OnMouseWheel", function(_, delta) ScrollPane(delta) end)
  frame:SetScript("OnShow", function() RefreshWidgets() end)
  local tick, since = CreateFrame("Frame", nil, frame), 0           -- (runs only while the window is shown) a switch used elsewhere, such as /mw off, shows here
  tick:SetScript("OnUpdate", function(_, dt) since = since + dt; if since >= 0.5 then since = 0; Suite.RefreshStatus() end end)

  -- the addon list: an area for the mouse wheel (and for dragging the window) that holds the rows
  local g = ListGeo()
  listArea = CreateFrame("Frame", nil, frame)
  listArea:SetPoint("TOPLEFT", frame, "TOPLEFT", g.x - 6, -(g.y - 6))
  listArea:SetSize((fcui and FC.LIST.w or LIST_W - 10) + 12, g.vis * g.step - (fcui and FC.LIST.gap or 2) + 12)
  if fcui then listArea:SetFrameLevel(fcui.level) end
  listArea:EnableMouse(true); listArea:EnableMouseWheel(true)
  listArea:RegisterForDrag("LeftButton")
  listArea:SetScript("OnDragStart", function() frame:StartMoving() end)
  listArea:SetScript("OnDragStop", function() frame:StopMovingOrSizing() end)
  listArea:SetScript("OnMouseWheel", function(_, delta)
    if listCount > ListGeo().vis then ScrollList(listFirst - delta) else ScrollPane(delta) end   -- a list that fits does not take the wheel
  end)
  if not fcui then listBar = MakeListBar(TH and TH.cyan or { 1, 0.82, 0 }) end
  Suite.listArea, Suite.listBar = listArea, fcui and fcui.listBar or listBar          -- (the tests look at them)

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
  elseif msg == "status" then
    print("|cff69ccf0Addon Suite 3000|r: which addons are switched on")
    for _, id in ipairs(Suite.order) do
      local d = Suite.registry[id]
      local on, why = Suite.IsActive(id)
      print(("  %s  %s%s"):format(on and "|cff5fe08aon |r" or "|cff8a8a96off|r", d.title, (not on and why) and ("  |cff8a8a96- " .. why .. "|r") or ""))
    end
  elseif msg:match("^on%s") or msg:match("^off%s") then
    local want, name = msg:match("^(%a+)%s+(.+)$")
    local hit, n = nil, 0
    for _, id in ipairs(Suite.order) do
      local d = Suite.registry[id]
      local t = d.title:lower()
      if id:lower() == name or t == name or (d.shortTitle and d.shortTitle:lower() == name) then hit, n = id, 1 break end
      if t:find(name, 1, true) or id:lower():find(name, 1, true) then hit = id; n = n + 1 end
    end
    if n ~= 1 then print("|cff69ccf0Addon Suite 3000|r: " .. (n == 0 and "no addon with that name. /suite status lists them." or "more than one addon matches: be more exact.")) return end
    local d = Suite.registry[hit]
    if not d.switch then print("|cff69ccf0Addon Suite 3000|r: " .. d.title .. " has no on/off switch.") return end
    if Suite.SetSwitch(hit, want == "on") then
      print("|cff69ccf0Addon Suite 3000|r: " .. d.title .. (Suite.SwitchOn(d) and " is on." or " is off."))
    end
  elseif msg == "taint" then
    Suite.TaintReport()
  else
    for _, id in ipairs(Suite.order) do
      if id:lower() == msg or Suite.registry[id].title:lower() == msg then Suite.Open(id) return end
    end
    print("|cff69ccf0Addon Suite 3000|r: /suite  |  /suite minimap  |  /suite list  |  /suite status  |  /suite on|off <addon>  |  /suite version  |  /suite changelog  |  /suite taint  |  /suite <addon name>")
  end
end
