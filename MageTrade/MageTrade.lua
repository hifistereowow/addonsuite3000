-- MageTrade: while a trade window is open, show a water button and a food button next to it
-- (lower right corner). Each click puts one stack of your conjured water / food into the trade.
--  * Both buttons always show while trading. A button with nothing in your bags is greyed out; right-click
--    on it casts Conjure Water / Conjure Food (highest rank you know), then left-click trades the new stack.
--  * Left click: add one stack of the selected type.   Shift + left click: fill every free trade slot.
--  * Hover: a list of the water (or food) you carry opens beside the button. A left click on a line selects that type
--    (for example Conjured Water <-> Conjured Spring Water). Nothing picked = the best one you carry. A pick is kept as an
--    item id and lasts as long as that item is in your bags; picking the top line goes back to "the best one you carry".
--  * Shift + right click: switch to the next type you carry (the same as picking the next line of the list).
-- Nothing runs per frame. The bags are only read when they change or a trade opens.

if select(2, UnitClass("player")) ~= "MAGE" then return end   -- mage-only

local DEFAULTS = { enabled = true, scale = 1.0, side = "right" }
local function Opt(k) local v = MageTradeDB and MageTradeDB[k]; if v == nil then return DEFAULTS[k] end return v end
local function say(m) print("|cff69ccf0MageTrade|r: " .. m) end

-- known conjured items, lowest to highest (so the best one is picked first). Unknown ones use their required level.
local WATER = { "Conjured Water", "Conjured Fresh Water", "Conjured Purified Water", "Conjured Spring Water",
                "Conjured Mineral Water", "Conjured Sparkling Water", "Conjured Crystal Water", "Conjured Glacier Water" }
local FOOD  = { "Conjured Muffin", "Conjured Bread", "Conjured Rye", "Conjured Pumpernickel", "Conjured Sourdough",
                "Conjured Sweet Roll", "Conjured Cinnamon Roll", "Conjured Mana Biscuit" }
local RANK = {}
for i, n in ipairs(WATER) do RANK[n:lower()] = i end
for i, n in ipairs(FOOD) do RANK[n:lower()] = i end

local NumSlots = (C_Container and C_Container.GetContainerNumSlots) or GetContainerNumSlots
local function SlotInfo(bag, slot)
  local i = C_Container and C_Container.GetContainerItemInfo and C_Container.GetContainerItemInfo(bag, slot)
  if not i then return end
  local name = i.itemName or (i.hyperlink and i.hyperlink:match("%[(.-)%]"))
  return i.itemID, i.stackCount or 1, i.iconFileID, name, i.isLocked
end

local function Kind(id, name)
  if not name then return nil end
  local low = name:lower()
  if not low:find("^conjured ") then return nil end
  if C_Item and C_Item.GetItemInfoInstant then          -- must be a consumable (class 0); skips conjured gear or gems
    local _, _, _, _, _, classID = C_Item.GetItemInfoInstant(id)
    if classID and classID ~= 0 then return nil end
  end
  return low:find("water", 1, true) and "water" or "food"
end

-- state.types[kind] = list of { id, name, icon, total, rank, stacks = { {bag,slot,count}, ... } } sorted best first
-- state.pick[kind] = the line of that list the button uses. What you picked from the menu is saved as an item id in
-- MageTradeDB.choice[kind] (nothing saved = the best one you carry, which is line 1).
local state = { types = { water = {}, food = {} }, pick = { water = 1, food = 1 }, asked = {} }
local function Chosen(kind) local c = MageTradeDB and MageTradeDB.choice; return c and c[kind] or nil end
local function Choose(kind, id)
  if not MageTradeDB then return end
  MageTradeDB.choice = MageTradeDB.choice or {}
  MageTradeDB.choice[kind] = id
end

local function Scan()
  local byKind = { water = {}, food = {} }
  local order = { water = {}, food = {} }
  state.waiting = false                                   -- true while the game has not told us the level of some item yet
  for bag = 0, (NUM_BAG_SLOTS or 4) do
    for slot = 1, (NumSlots(bag) or 0) do
      local id, count, icon, name, locked = SlotInfo(bag, slot)
      if id then
        local k = Kind(id, name)
        if k then
          local e = byKind[k][id]
          if not e then
            local minLevel, level = 0, nil                -- level: the level the item needs (0 = none; nil = the game has not told us yet)
            if C_Item and C_Item.GetItemInfo then local _, _, _, _, lvl = C_Item.GetItemInfo(id); if lvl then minLevel = lvl; level = lvl end end
            if level == nil then                           -- ask for it (once); GET_ITEM_INFO_RECEIVED reads the bags again
              state.waiting = true
              if not state.asked[id] then
                state.asked[id] = true
                if C_Item and C_Item.RequestLoadItemDataByID then pcall(C_Item.RequestLoadItemDataByID, id) end
              end
            end
            e = { id = id, name = name, icon = icon, level = level, total = 0, rank = RANK[name:lower()] or (minLevel / 10), stacks = {} }
            byKind[k][id] = e; order[k][#order[k] + 1] = e
          end
          e.total = e.total + count
          if not locked then e.stacks[#e.stacks + 1] = { bag = bag, slot = slot, count = count } end
        end
      end
    end
  end
  for _, k in ipairs({ "water", "food" }) do
    table.sort(order[k], function(a, b) if a.rank ~= b.rank then return a.rank > b.rank end return a.id > b.id end)
    for _, e in ipairs(order[k]) do table.sort(e.stacks, function(a, b) return a.count > b.count end) end
    state.types[k] = order[k]
    local want, at = Chosen(k), nil
    if want then for i, e in ipairs(order[k]) do if e.id == want then at = i; break end end end
    if want and not at and #order[k] > 0 then Choose(k, nil) end      -- the one you picked is gone: back to the best you carry
    state.pick[k] = at or 1
  end
end

-- conjure spells: casting by name always uses the highest rank you know
local CONJURE = { water = "Conjure Water", food = "Conjure Food" }
local FALLBACK_ICON = { water = "Interface\\Icons\\INV_Drink_18", food = "Interface\\Icons\\INV_Misc_Food_33" }
local function SpellInfo(name)
  if C_Spell and C_Spell.GetSpellInfo then
    local ok, i = pcall(C_Spell.GetSpellInfo, name)
    if ok and type(i) == "table" then return i.name, i.iconID end
  end
  if GetSpellInfo then local n, _, ic = GetSpellInfo(name); return n, ic end
end
local function InCombat() return InCombatLockdown and InCombatLockdown() end

-- trade slots -------------------------------------------------------------------------------------
local usedAt = {}      -- slot -> time we dropped something there (the trade window updates a moment later)
local function FreeTradeSlot()
  local now = GetTime()
  for i = 1, 6 do
    local taken = GetTradePlayerItemInfo and GetTradePlayerItemInfo(i)
    if not taken and not (usedAt[i] and now - usedAt[i] < 0.6) then return i end
  end
end

local function AddStack(entry)
  local slotNo = FreeTradeSlot()
  if not slotNo then say("the trade window is full.") return false end
  local st
  for _, s in ipairs(entry.stacks) do if not s.used then st = s; break end end
  if not st then return false end
  if ClearCursor then ClearCursor() end
  local ok = pcall(C_Container.PickupContainerItem, st.bag, st.slot)
  if not ok or not (CursorHasItem and CursorHasItem()) then if ClearCursor then ClearCursor() end return false end
  pcall(ClickTradeButton, slotNo)
  if CursorHasItem and CursorHasItem() then ClearCursor() end      -- never leave an item on the cursor
  usedAt[slotNo] = GetTime(); st.used = true
  return true
end

-- UI ----------------------------------------------------------------------------------------------
local ui = {}
local function Theme() return MageSuite and MageSuite.Theme end

-- pick menu: hover a button and a list of what you carry opens beside it (to the right of the button, or to the left when the
-- buttons sit on the left side of the trade window, so it never covers the trade). A left click on a line selects that type.
-- Only plain frames are used here: choosing is allowed in combat, and nothing secure is touched.
local ROW_H, PAD, BRIDGE, CLOSE_DELAY = 26, 6, 14, 0.3
-- (BRIDGE: an empty strip between the button and the list. It belongs to the list's frame, so the list stays open while the mouse crosses it,
--  and the list starts clear of the label under the other button.)
local menus, closing = {}, {}
local function OpensRight() return Opt("side") ~= "left" end

local function Pick(kind, index)
  local e = state.types[kind][index]
  if not e then return end
  Choose(kind, index > 1 and e.id or nil)            -- the top line is the automatic setting, so a better rank you conjure later is used
  state.pick[kind] = index
  ui.Refresh()
end

local function PaintRow(r)
  r.bg:SetColorTexture(1, 0.25, 0.7, r.selected and 0.35 or (r.hot and 0.18 or 0))
  r.check:SetShown(r.selected and true or false)
end

local function RowTip(r)
  local e = r.entry
  if not e then return end
  GameTooltip:SetOwner(r, OpensRight() and "ANCHOR_RIGHT" or "ANCHOR_LEFT")
  local ok = pcall(GameTooltip.SetHyperlink, GameTooltip, "item:" .. e.id)
  if not ok then GameTooltip:SetText(e.name) end
  local best = r.index == 1
  GameTooltip:AddLine(r.selected and (best and "Selected: the best one you carry" or "Selected")
    or (best and "Left-click: use the best one you carry (automatic)" or "Left-click: use this one"), 0.4, 1, 0.8)
  GameTooltip:Show()
end

local function MakeRow(menu)
  local r = CreateFrame("Button", nil, menu)
  r:SetHeight(ROW_H)
  r:RegisterForClicks("LeftButtonUp")                -- only the left button selects
  r.bg = r:CreateTexture(nil, "BACKGROUND"); r.bg:SetAllPoints()
  r.check = r:CreateTexture(nil, "ARTWORK"); r.check:SetSize(12, 12); r.check:SetPoint("LEFT", 4, 0)
  r.check:SetTexture("Interface\\Buttons\\UI-CheckBox-Check")
  r.icon = r:CreateTexture(nil, "ARTWORK"); r.icon:SetSize(20, 20); r.icon:SetPoint("LEFT", 20, 0)
  r.icon:SetTexCoord(0.07, 0.93, 0.07, 0.93)
  r.count = r:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall"); r.count:SetPoint("RIGHT", -6, 0)
  r.name = r:CreateFontString(nil, "OVERLAY", "GameFontHighlight"); r.name:SetPoint("LEFT", r.icon, "RIGHT", 6, 0)
  r.name:SetJustifyH("LEFT")
  r.level = r:CreateFontString(nil, "OVERLAY", "GameFontNormal"); r.level:SetJustifyH("LEFT")      -- the level the item needs, in a column after the names
  r:SetScript("OnClick", function(self, btn)
    if btn ~= "LeftButton" or not self.index then return end
    local kind = self.kind
    Pick(kind, self.index)
    if menus[kind] then menus[kind]:Hide() end
    GameTooltip:Hide()
  end)
  r:SetScript("OnEnter", function(self) self.hot = true; PaintRow(self); RowTip(self) end)
  r:SetScript("OnLeave", function(self)
    self.hot = false; PaintRow(self); GameTooltip:Hide()
    if ui.LeaveMenu then ui.LeaveMenu(self.kind) end
  end)
  return r
end

local function MakeMenu(kind)
  local m = CreateFrame("Frame", "MageTradeMenu" .. kind, ui.bar)
  m:SetFrameStrata("DIALOG"); m:SetClampedToScreen(true); m:EnableMouse(true)
  m.kind = kind; m.rows = {}
  m.panel = CreateFrame("Frame", nil, m, "BackdropTemplate")
  m.panel:SetBackdrop({ bgFile = "Interface\\Buttons\\WHITE8X8", edgeFile = "Interface\\Buttons\\WHITE8X8", edgeSize = 2 })
  m.panel:SetBackdropColor(0.07, 0.01, 0.16, 0.97); m.panel:SetBackdropBorderColor(1, 0.25, 0.7, 1)
  m:SetScript("OnLeave", function(self) ui.LeaveMenu(self.kind) end)
  m:Hide()
  menus[kind] = m
  return m
end

local NAME_X = 46                                           -- where a name starts inside a row (check mark, picture)
local function LayoutMenu(kind)
  local m, list = menus[kind], state.types[kind]
  if not m then return end
  local nameW, levelW, countW = 0, 0, 0
  for i, e in ipairs(list) do
    local r = m.rows[i]
    if not r then r = MakeRow(m.panel); m.rows[i] = r end
    r.kind, r.index, r.entry, r.selected = kind, i, e, (i == state.pick[kind])
    r.icon:SetTexture(e.icon); r.name:SetText(e.name); r.count:SetText(e.total)
    r.level:SetText((e.level and e.level > 0) and ("Lvl " .. e.level) or "")
    PaintRow(r)
    r:ClearAllPoints()
    r:SetPoint("TOPLEFT", m.panel, "TOPLEFT", PAD, -PAD - (i - 1) * ROW_H)
    r:SetPoint("TOPRIGHT", m.panel, "TOPRIGHT", -PAD, -PAD - (i - 1) * ROW_H)
    r:Show()
    nameW = math.max(nameW, r.name:GetStringWidth()); levelW = math.max(levelW, r.level:GetStringWidth()); countW = math.max(countW, r.count:GetStringWidth())
  end
  local levelX = NAME_X + nameW + 12                      -- the level column starts right after the longest name
  for i = 1, #list do
    local r = m.rows[i]
    r.level:ClearAllPoints(); r.level:SetPoint("LEFT", r, "LEFT", levelX, 0)
  end
  local width = math.max(140, levelX + levelW + (levelW > 0 and 14 or 0) + countW + 6 + 2 * PAD)
  for i = #list + 1, #m.rows do m.rows[i]:Hide() end
  m:SetSize(math.ceil(width) + BRIDGE, math.max(1, #list) * ROW_H + 2 * PAD)
  m.panel:ClearAllPoints()
  if OpensRight() then
    m.panel:SetPoint("TOPLEFT", m, "TOPLEFT", BRIDGE, 0); m.panel:SetPoint("BOTTOMRIGHT", m, "BOTTOMRIGHT", 0, 0)
  else
    m.panel:SetPoint("TOPLEFT", m, "TOPLEFT", 0, 0); m.panel:SetPoint("BOTTOMRIGHT", m, "BOTTOMRIGHT", -BRIDGE, 0)
  end
end

local function OpenMenu(kind)
  local b = ui[kind]
  if not b or #state.types[kind] == 0 then return end
  for k, other in pairs(menus) do if k ~= kind then other:Hide() end end
  local m = menus[kind] or MakeMenu(kind)
  for _, r in ipairs(m.rows) do r.hot = false end           -- (a row that was hidden under the mouse never told us it was left)
  LayoutMenu(kind)
  m:ClearAllPoints()
  if OpensRight() then m:SetPoint("LEFT", b, "RIGHT", 0, 0) else m:SetPoint("RIGHT", b, "LEFT", 0, 0) end
  m:Show()
end

local function CloseMenus() for _, m in pairs(menus) do m:Hide() end end

-- the mouse left the button or the list: a moment later the list closes, unless the mouse is on the other one by then
function ui.LeaveMenu(kind)
  if closing[kind] then return end
  closing[kind] = true
  C_Timer.After(CLOSE_DELAY, function()
    closing[kind] = nil
    local m = menus[kind]
    if m and m:IsShown() and not (m:IsMouseOver() or (ui[kind] and ui[kind]:IsMouseOver())) then m:Hide() end
  end)
end

local function RefreshMenus()                        -- the bags changed while a list is open
  for kind, m in pairs(menus) do
    if m:IsShown() then
      if #state.types[kind] == 0 then m:Hide() else LayoutMenu(kind) end
    end
  end
end

local function MakeButton(kind, label)
  -- secure button: right-click can cast the conjure spell (only set while the bags hold none of that kind)
  local b = CreateFrame("Button", "MageTradeButton" .. kind, ui.bar, "SecureActionButtonTemplate,BackdropTemplate")
  b:SetSize(44, 44)
  b:SetBackdrop({ bgFile = "Interface\\Buttons\\WHITE8X8", edgeFile = "Interface\\Buttons\\WHITE8X8", edgeSize = 2 })
  b:SetBackdropColor(0.07, 0.01, 0.16, 0.95); b:SetBackdropBorderColor(1, 0.25, 0.7, 1)
  b.icon = b:CreateTexture(nil, "ARTWORK"); b.icon:SetPoint("TOPLEFT", 3, -3); b.icon:SetPoint("BOTTOMRIGHT", -3, 3)
  b.icon:SetTexCoord(0.07, 0.93, 0.07, 0.93)
  b.count = b:CreateFontString(nil, "OVERLAY", "NumberFontNormal"); b.count:SetPoint("BOTTOMRIGHT", -4, 4)
  b.count:SetFont(STANDARD_TEXT_FONT, 13, "OUTLINE")
  b.tag = b:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall"); b.tag:SetPoint("TOP", b, "BOTTOM", 0, -2)
  b.tag:SetFont(STANDARD_TEXT_FONT, 11, "OUTLINE"); b.tag:SetText(label)
  b.kind = kind
  b:RegisterForClicks("AnyUp", "AnyDown")
  b:HookScript("OnClick", function(self, btn, down)
    if not down then return end           -- one action per click, never both press and release
    local now = GetTime()
    if self.lastClick and now - self.lastClick < 0.15 then return end
    self.lastClick = now
    local list = state.types[self.kind]
    if #list == 0 then
      if btn == "LeftButton" then say("no conjured " .. self.kind .. " in your bags. Right-click the button to conjure some.") end
      return
    end
    if btn == "RightButton" then          -- plain right-click casts the conjure spell (secure attribute)
      if not (IsShiftKeyDown and IsShiftKeyDown()) then return end
      if #list > 1 then Pick(self.kind, state.pick[self.kind] % #list + 1) end
      return
    end
    local entry = list[state.pick[self.kind]]
    if not entry then return end
    if IsShiftKeyDown and IsShiftKeyDown() then
      -- fill every free slot, one stack per tick so the trade window can keep up
      local n = 0
      local t
      t = C_Timer.NewTicker(0.25, function()
        n = n + 1
        if n > 6 or not AddStack(entry) then t:Cancel() end
      end)
    else
      AddStack(entry)
    end
  end)
  b:SetScript("OnEnter", function(self)
    OpenMenu(self.kind)                              -- the list of what you carry opens beside the button
    local e = state.types[self.kind][state.pick[self.kind]]
    GameTooltip:SetOwner(self, OpensRight() and "ANCHOR_LEFT" or "ANCHOR_RIGHT")      -- the other side from the list
    local spell = CONJURE[self.kind]
    if not e then
      GameTooltip:SetText("No conjured " .. self.kind .. " in your bags")
      if SpellInfo(spell) then
        GameTooltip:AddLine("Right-click: cast " .. spell .. " (highest rank you know)", 0.4, 1, 0.8)
        GameTooltip:AddLine("Then left-click to add the stack to the trade", 0.4, 1, 0.8)
      else
        GameTooltip:AddLine("You have not learned " .. spell .. " yet.", 1, 0.5, 0.5)
      end
      GameTooltip:Show()
      return
    end
    GameTooltip:SetText(e.name)
    GameTooltip:AddLine(e.total .. " in your bags (" .. #e.stacks .. " stack" .. (#e.stacks == 1 and "" or "s") .. ")", 1, 1, 1)
    GameTooltip:AddLine("Click: add one stack to the trade", 0.4, 1, 0.8)
    GameTooltip:AddLine("Shift-click: fill all free trade slots", 0.4, 1, 0.8)
    GameTooltip:AddLine("Right-click: conjure more (" .. spell .. ", highest rank)", 0.4, 1, 0.8)
    GameTooltip:AddLine("Pick which one from the list beside the button", 0.7, 0.7, 1)
    if #state.types[self.kind] > 1 then GameTooltip:AddLine("Shift-right-click: next type (" .. #state.types[self.kind] .. " in bags)", 0.7, 0.7, 1) end
    GameTooltip:Show()
  end)
  b:SetScript("OnLeave", function(self) GameTooltip:Hide(); ui.LeaveMenu(self.kind) end)
  return b
end

local function Build()
  if ui.bar then return end
  local bar = CreateFrame("Frame", "MageTradeBar", UIParent)
  bar:SetSize(52, 112); bar:SetFrameStrata("HIGH"); bar:Hide()
  ui.bar = bar
  ui.water = MakeButton("water", "Water")
  ui.food = MakeButton("food", "Food")
  ui.food:SetPoint("BOTTOM", bar, "BOTTOM", 0, 14)
  ui.water:SetPoint("BOTTOM", ui.food, "TOP", 0, 18)
end

local function Place()
  if not ui.bar then return end
  ui.bar:ClearAllPoints()
  ui.bar:SetScale(Opt("scale"))
  local tf = _G.TradeFrame
  if tf then
    if Opt("side") == "left" then ui.bar:SetPoint("BOTTOMRIGHT", tf, "BOTTOMLEFT", -2, 28)
    else ui.bar:SetPoint("BOTTOMLEFT", tf, "BOTTOMRIGHT", 2, 28) end
  else
    ui.bar:SetPoint("CENTER", UIParent, "CENTER", 330, -60)
  end
end

function ui.Refresh()
  if not ui.bar then return end
  local locked = InCombat()
  if locked then state.dirty = true end
  for _, k in ipairs({ "water", "food" }) do
    local b = ui[k]
    local e = state.types[k][state.pick[k]]
    local label = k == "water" and "Water" or "Food"
    if e then
      b.icon:SetTexture(e.icon); b.icon:SetDesaturated(false); b.count:SetText(e.total)
      b.tag:SetText(label .. (#state.types[k] > 1 and (" " .. state.pick[k] .. "/" .. #state.types[k]) or ""))
      b:SetBackdropBorderColor(1, 0.25, 0.7, 1)
    else
      local _, spellIcon = SpellInfo(CONJURE[k])
      b.icon:SetTexture(spellIcon or FALLBACK_ICON[k]); b.icon:SetDesaturated(true); b.count:SetText("0")
      b.tag:SetText(label .. " (empty)")
      b:SetBackdropBorderColor(0.45, 0.45, 0.5, 1)
    end
    if not locked then          -- secure attributes can't change in combat; redone when combat ends
      b:SetAttribute("type2", "spell"); b:SetAttribute("spell2", CONJURE[k])       -- right-click always conjures
      b:SetAttribute("shift-type2", "macro"); b:SetAttribute("shift-macrotext2", "")  -- shift+right-click only switches type
    end
  end
  if not locked then state.dirty = false end
  RefreshMenus()
end

local tradeOpen = false
local function Update()
  if not Opt("enabled") or not tradeOpen then CloseMenus(); if ui.bar then ui.bar:Hide() end return end
  Build(); Scan(); Place(); ui.Refresh()
  ui.bar:Show()                                   -- always shown while trading, even with empty bags
end

local timerSet = false
local function Later()
  if timerSet then return end
  timerSet = true
  C_Timer.After(0.2, function() timerSet = false; Update() end)
end

function MageTrade_RegisterSuite()
  MageSuite.Register("MageTrade", {
    title = "Trade Food and Water", shortTitle = "Trade Food and Water",
    icon = "Interface\\Icons\\INV_Misc_Food_73CinnamonRoll", version = (function() local f = (C_AddOns and C_AddOns.GetAddOnMetadata) or _G.GetAddOnMetadata; return f and f("MageTrade", "Version") or nil end)(),
    notes = "When a trade window is open, a water button and a food button always appear next to it. Left-click puts a stack into the trade. Hover a button to open a list of the water or food you carry and left-click one to use it. Right-click always casts the highest rank of Conjure Water or Conjure Food.",
    switch = {
      label = "Trade buttons",
      help = "Off: no buttons appear next to the trade window. Your settings are kept.",
      get = function() return Opt("enabled") and true or false end,
      set = function(v) MageTradeDB.enabled = v and true or false; Update() end,
    },
    commands = { "/mt  - status", "/mt scan  - list the conjured items found in your bags", "/mt side left|right", "/mt scale 1.2" },
    options = {
      { type = "header", label = "Trade buttons" },
      { type = "choice", label = "Side of the trade window", values = { "right", "left" },
        get = function() return Opt("side") end, set = function(v) MageTradeDB.side = v; Place() end },
      { type = "stepper", label = "Button size", min = 60, max = 200, step = 10, fmt = "%d%%",
        get = function() return math.floor(Opt("scale") * 100 + 0.5) end,
        set = function(v) MageTradeDB.scale = v / 100; Place() end },
      { type = "text", label = "Hover a button = a list of the water or food you carry opens beside it; left-click a line to use that one (the top line is the best one and follows new ranks). Click = one stack. Shift-click = fill all free trade slots. Right-click = conjure more (highest rank you know). Shift-right-click = next type you carry." },
    },
  })
end

local ev = CreateFrame("Frame")
for _, e in ipairs({ "PLAYER_LOGIN", "TRADE_SHOW", "TRADE_CLOSED", "BAG_UPDATE_DELAYED", "TRADE_PLAYER_ITEM_CHANGED", "PLAYER_REGEN_ENABLED", "GET_ITEM_INFO_RECEIVED" }) do
  pcall(ev.RegisterEvent, ev, e)
end
ev:SetScript("OnEvent", function(_, event)
  if event == "PLAYER_LOGIN" then
    MageTradeDB = MageTradeDB or {}
    if MageSuite then pcall(MageTrade_RegisterSuite) end
  elseif event == "TRADE_SHOW" then
    tradeOpen = true; wipe(usedAt); CloseMenus(); Update()
  elseif event == "TRADE_CLOSED" then
    tradeOpen = false; CloseMenus(); if ui.bar then ui.bar:Hide() end
  elseif event == "PLAYER_REGEN_ENABLED" then
    if tradeOpen and state.dirty then Later() end
  elseif event == "GET_ITEM_INFO_RECEIVED" then
    if tradeOpen and state.waiting then Later() end            -- only while some level is still unknown: the bags are read again
  elseif tradeOpen then
    Later()
  end
end)

SLASH_MAGETRADE1 = "/mt"
SLASH_MAGETRADE2 = "/magetrade"
SlashCmdList.MAGETRADE = function(msg)
  msg = (msg or ""):lower()
  local cmd, a = msg:match("^(%S*)%s*(%S*)")
  if cmd == "scan" then
    Scan()
    for _, k in ipairs({ "water", "food" }) do
      if #state.types[k] == 0 then say(k .. ": none in bags") end
      for i, e in ipairs(state.types[k]) do
        say(("%s %d: %s%s x%d (%d stacks)%s"):format(k, i, e.name, (e.level and e.level > 0) and (" (level " .. e.level .. ")") or "", e.total, #e.stacks, i == state.pick[k] and "  <- selected" or ""))
      end
    end
  elseif cmd == "side" and (a == "left" or a == "right") then MageTradeDB.side = a; Place(); say("side: " .. a)
  elseif cmd == "scale" and tonumber(a) then MageTradeDB.scale = math.max(0.5, math.min(2, tonumber(a))); Place(); say("scale " .. MageTradeDB.scale)
  elseif cmd == "on" or cmd == "off" then MageTradeDB.enabled = (cmd == "on"); Update(); say(cmd)
  else
    say(("%s | side %s | scale %.1f  (/mt scan, /mt side left|right, /mt scale 1.2, /mt on|off)"):format(Opt("enabled") and "on" or "off", Opt("side"), Opt("scale")))
  end
end
