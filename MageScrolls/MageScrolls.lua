-- MageScrolls: one scroll button. Click it to open a list of
--   * deciphered mage scrolls in your bags      (click a row = use it)
--   * undeciphered scrolls ("Scroll: KEEP CLEF FOCI") (click a row = Comprehend Scroll on it)
-- Bags are scanned only when they change and only out of combat. Item tooltips are read once per item and cached.
-- The button and the list are secure frames: they open, close and can be clicked in a fight. Secure rows can't be rebuilt in combat,
-- so the list keeps its rows until the fight ends; in the meantime the counts on the rows and on the button follow your bags.

if select(2, UnitClass("player")) ~= "MAGE" then return end

BINDING_HEADER_MAGESCROLLS = "Mage Scrolls"
_G["BINDING_NAME_CLICK MageScrollsButton:LeftButton"] = "Open / close the scroll list"

local PREFIX = "|cff69ccf0MageScrolls|r: "
local function say(m) print(PREFIX .. tostring(m)) end

-- Escape closes the list through its own key handler. Nothing is written into the game's own tables (UISpecialFrames is
-- shared with the stock UI, and a write from an addon marks it as tainted). The list is a secure frame that only the game's own code may
-- hide in combat: the keys are caught by a small plain frame that is shown while the list is open, and in combat Escape goes on to the game.
local function CloseOnEscape(list)
  local kb = CreateFrame("Frame", nil, UIParent)
  kb:SetSize(1, 1); kb:SetPoint("TOPLEFT", UIParent, "TOPLEFT")      -- (a real place on screen, nothing is anchored to it)
  kb:EnableKeyboard(true)
  kb:SetPropagateKeyboardInput(true)
  kb:Hide()
  kb:SetScript("OnKeyDown", function(self, key)
    if key == "ESCAPE" and not InCombatLockdown() then
      self:SetPropagateKeyboardInput(false)       -- this Escape closes the list and goes no further
      list:Hide()
    else
      self:SetPropagateKeyboardInput(true)        -- every other key, and Escape during combat, goes on to the game
    end
  end)
  list:HookScript("OnShow", function() kb:Show() end)
  list:HookScript("OnHide", function() kb:Hide() end)
  if list:IsShown() then kb:Show() end
end

local DEFAULTS = { enabled = true, hideWhenNone = true, closeAfterUse = false, scale = 1, weaponFilter = true, bankOffer = true, restockTo = 5, hideUtility = true, minLevel = 0 }
local function Opt(k) local v = MageScrollsDB and MageScrollsDB[k]; if v == nil then return DEFAULTS[k] end return v end

local Later                                -- defined in the update loop below
local applied                              -- the switch as the screen shows it (the button and the list are secure frames: they only change out of combat)
local MAX_ROWS = 14
local COMPREHEND = "Comprehend Scroll"

---------------------------------------------------------------- bag access (with fallbacks)
local function NumSlots(bag)
  if C_Container and C_Container.GetContainerNumSlots then return C_Container.GetContainerNumSlots(bag) end
  return GetContainerNumSlots and GetContainerNumSlots(bag) or 0
end
local function SlotInfo(bag, slot)
  if C_Container and C_Container.GetContainerItemInfo then
    local i = C_Container.GetContainerItemInfo(bag, slot)
    if i then return i.itemID, i.stackCount or 1, i.iconFileID, i.hyperlink, i.itemName end
    return nil
  end
  local icon, count, _, _, _, _, link, _, _, id = GetContainerItemInfo(bag, slot)
  if id then return id, count or 1, icon, link, nil end
end

local tip
local function TooltipText(bag, slot)
  local out = {}
  if C_TooltipInfo and C_TooltipInfo.GetBagItem then
    local data = C_TooltipInfo.GetBagItem(bag, slot)
    if data and data.lines then
      if TooltipUtil and TooltipUtil.SurfaceArgs then pcall(TooltipUtil.SurfaceArgs, data) end
      for _, l in ipairs(data.lines) do
        if l.leftText then out[#out + 1] = l.leftText end
      end
    end
  else
    tip = tip or CreateFrame("GameTooltip", "MageScrollsTip", UIParent, "GameTooltipTemplate")
    tip:SetOwner(UIParent, "ANCHOR_NONE"); tip:ClearLines(); tip:SetBagItem(bag, slot)
    for i = 1, tip:NumLines() do
      local fs = _G["MageScrollsTipTextLeft" .. i]
      if fs and fs:GetText() then out[#out + 1] = fs:GetText() end
    end
  end
  return table.concat(out, "\n")
end

---------------------------------------------------------------- classification (cached per itemID)
local KIND = {}      -- itemID -> { kind = "ready"|"cipher"|false, need = skill requirement }

-- weapon words to look for in an imbue scroll's text, and a name-based fallback (from the community scroll guide)
local WEAPON_WORDS = { "staff", "staves", "dagger", "sword", "mace", "axe", "fist", "polearm", "wand" }
local NAME_WEAPON = {
  ["imbue lesser flame"] = "staff", ["imbue frost"] = "staff", ["imbue striking"] = "staff", ["imbue baleflame"] = "staff",
  ["imbue accuracy"] = "staff", ["imbue quickening"] = "staff", ["imbue balefrost"] = "staff", ["imbue flame"] = "staff",
  ["imbue greater flame"] = "staff", ["imbue greater frost"] = "staff", ["imbue precision"] = "staff", ["imbue spellbreak"] = "staff",
  ["imbue chillknife"] = "dagger", ["imbue iceknife"] = "dagger", ["imbue manablade"] = "dagger",
  ["imbue spark"] = "sword",
}
local function WeaponFromScroll(name, text)
  local low = text:lower()
  for line in low:gmatch("[^\n]+") do                       -- the line that talks about imbuing: first weapon word in it
    if line:find("imbue") then
      local best, pos
      for _, w in ipairs(WEAPON_WORDS) do
        local at = line:find(w, 1, true)
        if at and (not pos or at < pos) then best, pos = w, at end
      end
      if best then return best end
    end
  end
  local key = name:lower():gsub("^scroll of ", ""):gsub("^scroll: ", "")
  return NAME_WEAPON[key]
end

local function Classify(id, name, bag, slot)
  local k = KIND[id]
  if k ~= nil then return k end
  name = name or ""
  local lower = name:lower()
  local scrolly = lower:find("^scroll") or lower:find("^spell notes") or (lower:find("bundle") and lower:find("scroll"))
  if not scrolly then KIND[id] = false return false end
  local text = TooltipText(bag, slot)
  if text == "" then return nil end                    -- tooltip not loaded yet: ask again next scan
  local mage = text:find("Classes:[^\n]*Mage") ~= nil
  local rest = name:match("^[Ss]croll:%s*(.+)$") or name:match("^[Ss]pell [Nn]otes:%s*(.+)$")
  local garbled = rest and not rest:find("%l")         -- ALL CAPS scrambled name = undeciphered
  local cipher = garbled or text:lower():find("decipher") ~= nil
  local need = tonumber(text:match("Comprehension %((%d+)%)"))
  local level = tonumber(text:match("Requires Level (%d+)"))
  local weapon = WeaponFromScroll(name, text)                          -- "Imbue a staff with magic ..."
  local imbue = lower:find("imbue") ~= nil
  local useOn = text:match("[Uu]se on (.-) to create")                -- "Use on Witchblade to create ..."
  if cipher and (mage or garbled) then
    k = { kind = "cipher", need = need, level = level }                              -- content unknown until deciphered: always shown
  elseif mage then
    k = { kind = "ready", weapon = weapon, useOn = useOn, imbue = imbue, level = level }
  else
    k = { kind = false }
  end
  KIND[id] = k.kind and k or false
  return KIND[id]
end

local function Comprehension()
  if not (GetNumSkillLines and GetSkillLineInfo) then return nil end
  for i = 1, GetNumSkillLines() do
    local name, header, _, rank = GetSkillLineInfo(i)
    if name and not header and name:find("Comprehension") then return rank end
  end
  return nil
end

local function KnowsComprehend()
  local info = C_Spell and C_Spell.GetSpellInfo and C_Spell.GetSpellInfo(COMPREHEND)
  if info and info.spellID then
    return (IsPlayerSpell and IsPlayerSpell(info.spellID)) or (C_SpellBook and C_SpellBook.IsSpellKnown and C_SpellBook.IsSpellKnown(info.spellID)) or true
  end
  return false
end

---------------------------------------------------------------- equipped weapon
local WEAPON_CLASSES = {                       -- word in the scroll text -> weapon subclass ids
  staff = { 10 }, staves = { 10 }, dagger = { 15 }, sword = { 7, 8 }, mace = { 4, 5 }, axe = { 0, 1 },
  fist = { 13 }, polearm = { 6 }, wand = { 19 },
}
local equipped = { id = nil, name = nil, sub = nil }
local function ReadWeapon()
  local id = GetInventoryItemID and GetInventoryItemID("player", 16)
  equipped.id, equipped.name, equipped.sub = id, nil, nil
  if not id then return end
  local name = C_Item and C_Item.GetItemNameByID and C_Item.GetItemNameByID(id)
  if not name and GetItemInfo then name = GetItemInfo(id) end
  equipped.name = name and name:lower()
  local getInstant = (C_Item and C_Item.GetItemInfoInstant) or GetItemInfoInstant
  if getInstant then
    local _, _, _, _, _, classID, subID = getInstant(id)
    if classID == 2 then equipped.sub = subID end
  end
end

-- scrolls you can hide: your own right-click list, the bulky utility scrolls, and low-level ones
local KINDS = {                                -- optional scroll groups, each with its own switch (hidden by default)
  { key = "polymorph", label = "Hide polymorph scrolls",              has = "polymorph" },
  { key = "elemental", label = "Hide elemental scrolls (Rebuke Elemental)", has = "elemental" },
  { key = "confuse",   label = "Hide Confuse Beast scrolls",          has = "confuse" },
  { key = "cryoblast", label = "Hide low-level Cryoblast (not Greater)", has = "cryoblast", hasNot = "greater" },
  { key = "frog",      label = "Hide Frog Familiar scrolls",          has = "frog" },
}
local function KindHidden(key)
  local t = MageScrollsDB and MageScrollsDB.hideKinds
  if t and t[key] ~= nil then return t[key] end
  if MageScrollsDB and MageScrollsDB.hideUtility == false then return false end    -- old single switch
  return true
end
local function Wanted(id, name, k)
  if MageScrollsDB and MageScrollsDB.ignored and MageScrollsDB.ignored[id] then return false end
  local low = (name or ""):lower()
  for _, kd in ipairs(KINDS) do
    if low:find(kd.has, 1, true) and not (kd.hasNot and low:find(kd.hasNot, 1, true)) and KindHidden(kd.key) then return false end
  end
  local minLevel = Opt("minLevel")
  if minLevel > 0 and k and k.level and k.level < minLevel then return false end
  return true
end

-- does a ready scroll suit the weapon in the main hand right now?
local function Fits(k)
  if not Opt("weaponFilter") then return true end
  if k.imbue and not k.weapon then return false end          -- an imbue scroll whose weapon is unknown is never offered
  if k.weapon and WEAPON_CLASSES[k.weapon] then
    if not equipped.sub then return false end
    for _, sid in ipairs(WEAPON_CLASSES[k.weapon]) do if sid == equipped.sub then return true end end
    return false
  end
  if k.useOn then                                            -- made for one named weapon
    return equipped.name ~= nil and equipped.name == k.useOn:lower()
  end
  return true
end

---------------------------------------------------------------- scanning
local state = { ready = {}, cipher = {}, nReady = 0, nCipher = 0, hidden = 0, ignored = 0, skill = nil, knows = false, pending = false }

local function Scan()
  local ready, cipher, byId = {}, {}, {}
  local nReady, nCipher, unknown, hidden, ignored = 0, 0, false, 0, 0
  ReadWeapon()
  for bag = 0, (NUM_BAG_SLOTS or 4) do
    for slot = 1, NumSlots(bag) do
      local id, count, icon, link, name = SlotInfo(bag, slot)
      if id then
        name = name or (link and link:match("%[(.-)%]")) or (C_Item and C_Item.GetItemNameByID and C_Item.GetItemNameByID(id))
        if not name then unknown = true else
          local k = Classify(id, name, bag, slot)
          if k == nil then unknown = true
          elseif k and not Wanted(id, name, k) then
            ignored = ignored + count                  -- hidden by you / bulky utility / too low level
          elseif k and k.kind == "ready" and not Fits(k) then
            hidden = hidden + count                    -- made for a weapon you are not holding
          elseif k then
            local list = (k.kind == "ready") and ready or cipher
            local e = byId[k.kind .. id]
            if e then e.count = e.count + count
            else
              e = { id = id, name = name, icon = icon, link = link, count = count, bag = bag, slot = slot, need = k.need }
              byId[k.kind .. id] = e; list[#list + 1] = e
            end
            if k.kind == "ready" then nReady = nReady + count else nCipher = nCipher + count end
          end
        end
      end
    end
  end
  table.sort(ready, function(a, b) return a.name < b.name end)
  table.sort(cipher, function(a, b) return (a.need or 0) < (b.need or 0) or ((a.need or 0) == (b.need or 0) and a.name < b.name) end)
  state.ready, state.cipher, state.nReady, state.nCipher, state.hidden, state.ignored = ready, cipher, nReady, nCipher, hidden, ignored
  state.skill, state.knows = Comprehension(), KnowsComprehend()
  return unknown
end

---------------------------------------------------------------- UI
-- The button and the list are secure frames, so they work in a fight too:
--   * the button is a secure handler button: its click snippet shows or hides the list inside the game's own secure code,
--   * the list is a secure frame and every row is a secure item button (attributes, anchors and sizes change out of combat only),
--   * in combat this addon only changes texts and colours (the counts follow your bags); the rest is redone when the fight ends.
local ui = { rows = {}, secs = {}, shown = { ready = 0, cipher = 0 }, problems = {} }
local C = { pink = { 1, 0.18, 0.62 }, cyan = { 0.15, 0.9, 1 }, mint = { 0.2, 1, 0.75 }, orange = { 1, 0.7, 0.2 } }      -- (the bank helper's colours)
local function Style(b)                                       -- (the bank helper's buttons)
  local T = MageSuite and MageSuite.Theme
  if T and T.Enabled() then T.Button(b) end
end
local FONT, WHITE = STANDARD_TEXT_FONT, "Interface\\Buttons\\WHITE8X8"
local PAD, ROWH, GAP, ICON, HEAD, BTN = 10, 28, 2, 22, 38, 42
local MINW, MAXW = 300, 440
local PAL
local RED = { 1, 0.4, 0.4 }

-- the colours of the look in use (Miami when the suite's theme is on, a plain dark look otherwise)
local function Palette()
  local T = MageSuite and MageSuite.Theme
  if T and T.Enabled() then
    return { miami = true, bg = { 0.07, 0.01, 0.16, 0.97 }, edge = T.pink, line = T.cyan, row = { 0.14, 0.03, 0.28, 1 }, row2 = { 0.11, 0.02, 0.23, 1 },
             hover = { T.cyan[1], T.cyan[2], T.cyan[3], 0.22 }, ready = T.mint, cipher = T.orange, dim = { 0.62, 0.56, 0.8 },
             chip = { 0.04, 0, 0.1, 0.92 }, iconEdge = { 0.42, 0.24, 0.66 }, btnBg = { 0.12, 0.02, 0.25 }, open = T.cyan, title = T.cyan }
  end
  return { bg = { 0.04, 0.04, 0.07, 0.96 }, edge = { 0.3, 0.36, 0.46 }, line = { 0.41, 0.8, 0.94 }, row = { 0.1, 0.11, 0.16, 1 }, row2 = { 0.08, 0.09, 0.13, 1 },
           hover = { 0.41, 0.8, 0.94, 0.2 }, ready = { 0.25, 1, 0.25 }, cipher = { 1, 0.7, 0.2 }, dim = { 0.6, 0.66, 0.78 },
           chip = { 0, 0, 0, 0.75 }, iconEdge = { 0.3, 0.36, 0.46 }, btnBg = { 0.04, 0.04, 0.07 }, open = { 0.41, 0.8, 0.94 }, title = { 0.41, 0.8, 0.94 } }
end

local function Text(parent, size, justify)
  local fs = parent:CreateFontString(nil, "OVERLAY")
  fs:SetFont(FONT, size, "")
  fs:SetShadowOffset(1, -1); fs:SetShadowColor(0, 0, 0, 0.9)
  fs:SetJustifyH(justify or "LEFT"); fs:SetWordWrap(false)
  return fs
end

-- a small text on a dark plate; the plate is anchored to the text, so it follows the text's size by itself
local function Chip(parent, size, padX, padY)
  local c = { plate = parent:CreateTexture(nil, "ARTWORK", nil, 2) }
  c.fs = Text(parent, size, "RIGHT")
  padX, padY = padX or 4, padY or 2
  c.plate:SetPoint("TOPLEFT", c.fs, "TOPLEFT", -padX, padY); c.plate:SetPoint("BOTTOMRIGHT", c.fs, "BOTTOMRIGHT", padX, -padY)
  c.plate:SetColorTexture(0, 0, 0, 0.8); c.plate:SetAlpha(0)
  return c
end
local function SetChip(c, text, col)                       -- texts and colours only: this is fine in combat
  if text and text ~= "" then
    c.fs:SetText(text); c.fs:SetTextColor(col[1], col[2], col[3], 1)
    c.plate:SetColorTexture(PAL.chip[1] + col[1] * 0.16, PAL.chip[2] + col[2] * 0.16, PAL.chip[3] + col[3] * 0.16, PAL.chip[4])
    c.plate:SetAlpha(1)
  else
    c.fs:SetText(""); c.plate:SetAlpha(0)
  end
end

local function Wid(text, size)                              -- how wide a text is (measured with a text that is never shown)
  if not text or text == "" or not ui.meas then return 0 end
  ui.meas:SetFont(FONT, size, ""); ui.meas:SetText(text)
  local w = ui.meas:GetStringWidth()
  return type(w) == "number" and w or 0
end

local function ItemCount(id)
  local fn = (C_Item and C_Item.GetItemCount) or GetItemCount
  local n = fn and fn(id)
  return type(n) == "number" and n or 0
end

-- the chips of a row: the number you hold, and the extra one (ready: how many are over the restock size, undeciphered: the skill it needs)
local function RowTexts(kind, e, n)
  if kind == "ready" then
    local lim = Opt("restockTo")
    return "x" .. n, (n > lim) and ((n - lim) .. " over") or "", PAL.cipher
  end
  local low = e.need and state.skill and state.skill < e.need
  return "x" .. n, e.need and ("[" .. e.need .. "]") or "", low and RED or PAL.dim
end

local function SetBadges(nReady, nCipher)                   -- the numbers on the button
  local b = ui.btn
  ui.shown.ready, ui.shown.cipher = nReady, nCipher
  SetChip(b.cReady, nReady > 0 and tostring(nReady) or "", PAL.ready)
  SetChip(b.cCipher, nCipher > 0 and tostring(nCipher) or "", PAL.cipher)
end

local function SetHint(inCombat)
  if not ui.f then return end
  ui.f.hint:SetText(inCombat and "|cffaaaaaaIn combat: counts update, the rest after the fight.|r"
                              or "|cff8a8fa0Right-click a scroll to hide it.|r")
end

-- one row: the numbers and colours of what you hold now (n). Only texts and colours: it is used in combat too.
local function SetRowCount(r, n)
  r.count = n
  local t1, t2, c2 = RowTexts(r.kind, r, n)
  if n <= 0 then                                             -- used up in this fight
    SetChip(r.c1, "x0", PAL.dim); SetChip(r.c2, "used up", PAL.dim)
    r.name:SetTextColor(PAL.dim[1], PAL.dim[2], PAL.dim[3]); r.icon:SetDesaturated(true); r.bar:SetAlpha(0.25)
  elseif r.gone then                                         -- hidden with a right-click: gone from the list after the fight
    SetChip(r.c1, t1, PAL.dim); SetChip(r.c2, "hidden", PAL.dim)
    r.name:SetTextColor(PAL.dim[1], PAL.dim[2], PAL.dim[3]); r.icon:SetDesaturated(true); r.bar:SetAlpha(0.25)
  else
    SetChip(r.c1, t1, { 0.92, 0.94, 1 }); SetChip(r.c2, t2, c2)
    if r.kind == "ready" then r.name:SetTextColor(1, 1, 1); r.icon:SetDesaturated(false)
    else
      local low = r.need and state.skill and state.skill < r.need
      r.name:SetTextColor(low and 0.66 or 1, low and 0.66 or 0.86, low and 0.7 or 0.45); r.icon:SetDesaturated(low and true or false)
    end
    r.bar:SetAlpha(0.9)
  end
end

-- in combat: the rows keep their place, the numbers follow the bags
local function Live()
  if not (ui.f and ui.btn and applied) then return end
  local dReady, dCipher = 0, 0
  for _, r in ipairs(ui.rows) do
    if r.itemID and r:IsShown() then
      local n = ItemCount(r.itemID)
      SetRowCount(r, n)
      if r.kind == "ready" then dReady = dReady + (n - r.base) else dCipher = dCipher + (n - r.base) end
    end
  end
  SetBadges(math.max(0, state.nReady + dReady), math.max(0, state.nCipher + dCipher))
end

-- the list opens above the button, or below it when the button sits in the upper half of the screen (out of combat only)
local function AnchorMenu()
  local f, b = ui.f, ui.btn
  if not (f and b) or InCombatLockdown() then return end
  local _, cy = b:GetCenter()
  local s = (b.GetEffectiveScale and UIParent.GetEffectiveScale) and (b:GetEffectiveScale() / UIParent:GetEffectiveScale()) or 1
  local below = (cy and UIParent:GetHeight() and cy * s > UIParent:GetHeight() / 2) and true or false
  if ui.below == below and f:GetNumPoints() > 0 then return end
  ui.below = below
  f:ClearAllPoints()
  if below then f:SetPoint("TOPLEFT", b, "BOTTOMLEFT", 0, -6) else f:SetPoint("BOTTOMLEFT", b, "TOPLEFT", 0, 6) end
end

-- the button's size and place (out of combat only; a change asked for in a fight is done when it ends)
local function ApplyButton()
  local b = ui.btn
  if not b then return end
  if InCombatLockdown() then ui.dirty = true state.pending = true return end
  ui.dirty = false
  b:SetScale(Opt("scale"))
  b:ClearAllPoints()
  local p = MageScrollsDB and MageScrollsDB.pos
  if p then b:SetPoint(p[1], UIParent, p[2], p[3], p[4]) else b:SetPoint("CENTER", UIParent, "CENTER", 0, -230) end
  ui.below = nil
  AnchorMenu()
end

local function MakeRow(f, i)
  local r = CreateFrame("Button", "MageScrollsRow" .. i, f, "SecureActionButtonTemplate")
  r:SetHeight(ROWH)
  r:RegisterForClicks("AnyUp", "AnyDown")                      -- the game fires on key-down or key-up depending on its setting, never both
  r:SetAttribute("type", "macro")
  r:SetAttribute("type2", "macro"); r:SetAttribute("macrotext2", "")      -- right click does nothing in the game...
  r.bg = r:CreateTexture(nil, "BACKGROUND"); r.bg:SetAllPoints(); r.bg:SetColorTexture(PAL.row[1], PAL.row[2], PAL.row[3], 1)
  r.bar = r:CreateTexture(nil, "BORDER"); r.bar:SetPoint("TOPLEFT"); r.bar:SetPoint("BOTTOMLEFT"); r.bar:SetWidth(2)
  r.hl = r:CreateTexture(nil, "HIGHLIGHT"); r.hl:SetAllPoints(); r.hl:SetColorTexture(PAL.hover[1], PAL.hover[2], PAL.hover[3], PAL.hover[4])
  r.edge = r:CreateTexture(nil, "ARTWORK"); r.edge:SetSize(ICON + 2, ICON + 2); r.edge:SetPoint("LEFT", r, "LEFT", 7, 0)
  r.edge:SetColorTexture(PAL.iconEdge[1], PAL.iconEdge[2], PAL.iconEdge[3], 1)
  r.icon = r:CreateTexture(nil, "ARTWORK", nil, 1); r.icon:SetSize(ICON, ICON); r.icon:SetPoint("CENTER", r.edge, "CENTER", 0, 0)
  r.icon:SetTexCoord(0.07, 0.93, 0.07, 0.93)
  r.c1 = Chip(r, 11); r.c1.fs:SetPoint("RIGHT", r, "RIGHT", -10, 0)
  r.c2 = Chip(r, 10); r.c2.fs:SetPoint("RIGHT", r.c1.fs, "LEFT", -10, 0)
  r.name = Text(r, 12, "LEFT")                                  -- between the icon and the chips: it is cut short, it never runs into them
  r.name:SetPoint("LEFT", r.edge, "RIGHT", 7, 0); r.name:SetPoint("RIGHT", r.c2.fs, "LEFT", -8, 0)
  r:SetScript("OnEnter", function(self)
    if not self.link then return end
    GameTooltip:SetOwner(self, "ANCHOR_RIGHT"); GameTooltip:SetHyperlink(self.link)
    GameTooltip:AddLine(self.kind == "cipher" and "|cffffb333Click: decipher with Comprehend Scroll|r" or "|cff66ff99Click: use|r")
    GameTooltip:AddLine("|cff888888Right-click: hide this scroll|r"); GameTooltip:Show()
  end)
  r:SetScript("OnLeave", function() GameTooltip:Hide() end)
  r:HookScript("PostClick", function(self, button)
    if button == "RightButton" then                              -- ...it hides this scroll type from the list
      if self.itemID then
        MageScrollsDB.ignored = MageScrollsDB.ignored or {}
        MageScrollsDB.ignored[self.itemID] = true
        say("hidden: " .. (self.itemName or "scroll") .. ". Show hidden scrolls again in Addon Suite 3000 > Mage Scrolls.")
        if InCombatLockdown() then self.gone = true; SetRowCount(self, self.count or 0) end      -- the list itself changes after the fight
        if Later then Later(0.2) end
      end
    elseif Opt("closeAfterUse") and not InCombatLockdown() then f:Hide() end
  end)
  r:Hide()
  return r
end

local function MakeSection(f)
  local s = { label = Text(f, 10, "LEFT"), count = Chip(f, 10) }
  s.line = f:CreateTexture(nil, "BORDER")
  s.label:SetText(""); s.line:Hide()
  return s
end

-- the game's own way of linking the button to the list for its click snippet: the frame's method, or else the game's function for it
-- (a frame made from several templates at once may miss the method: the game sets it up in the OnLoad script of the secure template only)
local function LinkMenu(b, f)
  local ok, err = pcall(function() b:SetFrameRef("menu", f) end)
  if ok then return "method" end
  if type(SecureHandlerSetFrameRef) == "function" then
    local ok2, err2 = pcall(SecureHandlerSetFrameRef, b, "menu", f)
    if ok2 then return "function" end
    error(tostring(err) .. " / " .. tostring(err2), 0)
  end
  error(err, 0)
end

-- a filled panel with a 2 pixel border, drawn with plain textures. The secure frames are made from the game's secure template alone:
-- a second template (BackdropTemplate) can replace the first one's setup, and the secure frame then lacks its methods.
local function Panel(fr, bg, edge)
  fr.panelBg = fr:CreateTexture(nil, "BACKGROUND"); fr.panelBg:SetAllPoints(); fr.panelBg:SetColorTexture(bg[1], bg[2], bg[3], bg[4] or 1)
  fr.panelEdge = {}
  local function Strip(p1, p2, w, h)
    local t = fr:CreateTexture(nil, "BORDER")
    t:SetColorTexture(edge[1], edge[2], edge[3], 1)
    t:SetPoint(p1); t:SetPoint(p2)
    if w then t:SetWidth(w) end
    if h then t:SetHeight(h) end
    fr.panelEdge[#fr.panelEdge + 1] = t
  end
  Strip("TOPLEFT", "TOPRIGHT", nil, 2); Strip("BOTTOMLEFT", "BOTTOMRIGHT", nil, 2)
  Strip("TOPLEFT", "BOTTOMLEFT", 2, nil); Strip("TOPRIGHT", "BOTTOMRIGHT", 2, nil)
end

local function Build()
  PAL = Palette()
  local T = MageSuite and MageSuite.Theme
  if PAL.miami and T then C = { pink = T.pink, cyan = T.cyan, mint = T.mint, orange = T.orange } end
  ui.problems = {}

  -- The setup is made of steps. A step that talks to the game's secure code runs on its own: if the game refuses it, the other steps
  -- still happen and the problem is written down (shown once in chat, and by /scrolls debug). ui.f and ui.btn are set at the very end,
  -- so no other code ever meets a half-built list or button.
  local function Step(name, fn)
    local ok, err = pcall(fn)
    if not ok then ui.problems[#ui.problems + 1] = name .. ": " .. tostring(err) end
    return ok
  end
  local function Make(kind, name, secure)            -- a secure frame if the game allows it; else a plain one (it then works out of combat only)
    local ok, fr = pcall(CreateFrame, kind, name, UIParent, secure)
    if ok and fr then return fr, true end
    ui.problems[#ui.problems + 1] = name .. ": " .. tostring(fr)
    return CreateFrame(kind, name, UIParent), false
  end

  -- the list: a secure frame (so the game itself can show and hide it in combat), anchored to the button
  local f, fSecure = Make("Frame", "MageScrollsFrame", "SecureHandlerBaseTemplate")
  f:SetWidth(MINW); f:SetHeight(80); f:SetFrameStrata("HIGH"); f:SetClampedToScreen(true); f:EnableMouse(true)
  Panel(f, PAL.bg, PAL.edge)
  f:Hide()

  -- the button: a secure handler button; the snippet below is what opens and closes the list, in combat as well
  local b, bSecure = Make("Button", "MageScrollsButton", "SecureHandlerClickTemplate")
  b:SetSize(BTN, BTN); b:SetPoint("CENTER", UIParent, "CENTER", 0, -230)
  b:SetMovable(true); b:SetClampedToScreen(true); b:RegisterForDrag("LeftButton")
  b:RegisterForClicks("LeftButtonUp")
  Panel(b, PAL.btnBg, PAL.edge)
  b.icon = b:CreateTexture(nil, "ARTWORK"); b.icon:SetPoint("TOPLEFT", 3, -3); b.icon:SetPoint("BOTTOMRIGHT", -3, 3)
  b.icon:SetTexture("Interface\\Icons\\INV_Scroll_03"); b.icon:SetTexCoord(0.07, 0.93, 0.07, 0.93)
  b.hl = b:CreateTexture(nil, "HIGHLIGHT"); b.hl:SetAllPoints(); b.hl:SetColorTexture(1, 1, 1, 0.16)
  b.cReady = Chip(b, 12, 3, 1); b.cReady.fs:SetPoint("BOTTOMRIGHT", b, "BOTTOMRIGHT", -5, 5)
  b.cCipher = Chip(b, 11, 3, 1); b.cCipher.fs:SetPoint("TOPRIGHT", b, "TOPRIGHT", -5, -5)
  b.ring = {}                                                -- a thin frame round the button while the list is open
  local function Piece(a1, x1, y1, a2, x2, y2, w, h)
    local t = b:CreateTexture(nil, "OVERLAY", nil, 3)
    t:SetColorTexture(PAL.open[1], PAL.open[2], PAL.open[3], 1)
    t:SetPoint(a1, b, a1, x1, y1); t:SetPoint(a2, b, a2, x2, y2)
    if w then t:SetWidth(w) end
    if h then t:SetHeight(h) end
    t:SetAlpha(0)
    b.ring[#b.ring + 1] = t
  end
  Piece("TOPLEFT", -3, 3, "TOPRIGHT", 3, 3, nil, 2); Piece("BOTTOMLEFT", -3, -3, "BOTTOMRIGHT", 3, -3, nil, 2)
  Piece("TOPLEFT", -3, 1, "BOTTOMLEFT", -3, -1, 2, nil); Piece("TOPRIGHT", 3, 1, "BOTTOMRIGHT", 3, -1, 2, nil)

  b:SetScript("OnDragStart", function(self)
    if IsShiftKeyDown() and not InCombatLockdown() then ui.moving = true; self:StartMoving() end
  end)
  b:SetScript("OnDragStop", function(self)
    if not ui.moving then return end
    ui.moving = false
    self:StopMovingOrSizing()
    local p, _, rp, x, y = self:GetPoint(); MageScrollsDB.pos = { p, rp, x, y }
    AnchorMenu()
  end)
  b:SetScript("OnEnter", function(self)
    if f:IsShown() then return end
    GameTooltip:SetOwner(self, "ANCHOR_TOP")
    GameTooltip:SetText("Mage Scrolls", 1, 1, 1)
    if ui.shown.ready > 0 then GameTooltip:AddLine(ui.shown.ready .. " ready to use", PAL.ready[1], PAL.ready[2], PAL.ready[3]) end
    if ui.shown.cipher > 0 then GameTooltip:AddLine(ui.shown.cipher .. " to decipher", PAL.cipher[1], PAL.cipher[2], PAL.cipher[3]) end
    GameTooltip:AddLine("Click: open the list. Shift + drag: move.", 0.6, 0.6, 0.6)
    GameTooltip:Show()
  end)
  b:SetScript("OnLeave", function() GameTooltip:Hide() end)

  -- the click, part 1 (made first, so it is there whatever happens to part 2): out of combat the addon opens or closes the list
  -- itself, unless the game's own toggle (part 2) already did
  b:SetScript("PreClick", function() ui.wasOpen = f:IsShown() end)
  b:SetScript("PostClick", function()
    if not InCombatLockdown() and f:IsShown() == ui.wasOpen then f:SetShown(not ui.wasOpen) end
  end)
  -- part 2: the game's own secure code shows or hides the list (this is what works in combat)
  local snippet = Step("click (frame link)", function() ui.link = LinkMenu(b, f) end)
  if snippet then
    snippet = Step("click (snippet)", function()
      b:SetAttribute("_onclick", [[
        local m = self:GetFrameRef("menu")
        if m:IsShown() then m:Hide() else m:Show() end
      ]])
    end)
  end
  Step("list (open mark)", function()
    f:HookScript("OnShow", function() for _, t in ipairs(b.ring) do t:SetAlpha(1) end end)
    f:HookScript("OnHide", function() for _, t in ipairs(b.ring) do t:SetAlpha(0) end end)
  end)
  Step("list (Escape key)", function() CloseOnEscape(f) end)

  -- the list's own texts, the section heads and the rows
  local made = Step("list (texts and rows)", function()
    f.title = Text(f, 14, "LEFT"); f.title:SetPoint("TOPLEFT", f, "TOPLEFT", PAD + 2, -10); f.title:SetText("Mage Scrolls")
    f.title:SetTextColor(PAL.title[1], PAL.title[2], PAL.title[3])
    if PAL.miami and T then f.title:SetShadowColor(T.pink[1], T.pink[2], T.pink[3], 1); f.title:SetShadowOffset(2, -2) end
    f.sep = f:CreateTexture(nil, "BORDER"); f.sep:SetColorTexture(PAL.line[1], PAL.line[2], PAL.line[3], 0.55)
    f.sep:SetPoint("TOPLEFT", f, "TOPLEFT", PAD, -(HEAD - 8)); f.sep:SetPoint("TOPRIGHT", f, "TOPRIGHT", -PAD, -(HEAD - 8)); f.sep:SetHeight(1)
    if PAL.miami then                                          -- thin cyan line along the top edge, like the other Miami windows
      f.top = f:CreateTexture(nil, "BORDER"); f.top:SetColorTexture(PAL.line[1], PAL.line[2], PAL.line[3], 0.9)
      f.top:SetPoint("TOPLEFT", 2, -2); f.top:SetPoint("TOPRIGHT", -2, -2); f.top:SetHeight(1)
    end
    f.empty = Text(f, 11, "LEFT"); f.empty:SetWordWrap(true); f.empty:SetTextColor(1, 1, 1)
    f.note = Text(f, 10, "LEFT"); f.note:SetWordWrap(true)
    f.hint = Text(f, 10, "LEFT"); f.hint:SetWordWrap(true)
    ui.hid = Text(f, 10, "LEFT"); ui.hid:SetWordWrap(true); f.hid = ui.hid
    ui.meas = Text(f, 12, "LEFT"); ui.meas:SetAlpha(0); ui.meas:SetPoint("TOPLEFT", f, "TOPLEFT", 0, 0)
    ui.secs.ready, ui.secs.cipher = MakeSection(f), MakeSection(f)
    for i = 1, MAX_ROWS do ui.rows[i] = MakeRow(f, i) end
  end)
  if not made then                                           -- without its texts and rows the list can not work: nothing is published
    say("|cffff4040setup error:|r " .. table.concat(ui.problems, "  |  "))
    return
  end

  ui.f, ui.btn = f, b                                         -- done: from here on the rest of the addon uses them
  ui.secure = (fSecure and bSecure and snippet) and true or false
  SetHint(false)
  SetBadges(0, 0)
  ui.dirty = true
  Step("button position", ApplyButton)
  if #ui.problems > 0 then
    say("|cffff9933setup:|r " .. table.concat(ui.problems, "  |  ") .. (ui.secure and "" or "   (the button and the list work out of combat only)"))
  end
end

local function Refresh()
  local f, b = ui.f, ui.btn
  if not f then return end
  if InCombatLockdown() then state.pending = true return end            -- anchors, sizes and rows: out of combat only
  local any = state.nReady + state.nCipher > 0
  SetBadges(state.nReady, state.nCipher)
  b:SetShown(any or state.hidden > 0 or state.ignored > 0 or not Opt("hideWhenNone"))
  if not any then f:Hide() end

  -- what goes in the list: the ready scrolls first, then the ones to decipher (at most MAX_ROWS rows in all)
  local used, show = 0, { ready = {}, cipher = {} }
  for _, kind in ipairs({ "ready", "cipher" }) do
    for _, e in ipairs(state[kind]) do
      if used >= MAX_ROWS then break end
      used = used + 1; show[kind][#show[kind] + 1] = e
    end
  end

  -- the width: the longest row decides (its name and its chips), never less than MINW
  local inner = MINW - 2 * PAD
  for _, kind in ipairs({ "ready", "cipher" }) do
    for _, e in ipairs(show[kind]) do
      local t1, t2 = RowTexts(kind, e, e.count)
      inner = math.max(inner, 7 + ICON + 2 + 7 + Wid(e.name, 12) + 8 + Wid(t2, 10) + 10 + Wid(t1, 11) + 10 + 10)
    end
  end
  inner = math.min(inner, MAXW - 2 * PAD)
  f:SetWidth(inner + 2 * PAD)

  for _, r in ipairs(ui.rows) do r:Hide() end
  for _, s in pairs(ui.secs) do s.label:SetText(""); SetChip(s.count, "", PAL.dim); s.line:Hide() end
  f.note:SetText(""); f.empty:SetText(""); ui.hid:SetText(""); f.hint:SetText("")

  local y, slot = HEAD, 0
  local function Section(key, label, total, col, list, kind)
    if #list == 0 then return end
    local s = ui.secs[key]
    s.label:ClearAllPoints(); s.label:SetPoint("TOPLEFT", f, "TOPLEFT", PAD + 2, -y)
    s.label:SetText(label); s.label:SetTextColor(col[1], col[2], col[3])
    s.count.fs:ClearAllPoints(); s.count.fs:SetPoint("TOPRIGHT", f, "TOPRIGHT", -(PAD + 4), -(y - 1))
    SetChip(s.count, tostring(total), col)
    s.line:ClearAllPoints()
    s.line:SetPoint("TOPLEFT", f, "TOPLEFT", PAD, -(y + 15)); s.line:SetPoint("TOPRIGHT", f, "TOPRIGHT", -PAD, -(y + 15)); s.line:SetHeight(1)
    s.line:SetColorTexture(col[1], col[2], col[3], 0.4); s.line:Show()
    y = y + 20
    for _, e in ipairs(list) do
      slot = slot + 1
      local r = ui.rows[slot]
      local z = r.bg
      r:ClearAllPoints()
      r:SetPoint("TOPLEFT", f, "TOPLEFT", PAD, -y); r:SetPoint("TOPRIGHT", f, "TOPRIGHT", -PAD, -y); r:SetHeight(ROWH)
      y = y + ROWH + GAP
      r.kind, r.itemID, r.itemName, r.link, r.need, r.gone, r.base = kind, e.id, e.name, e.link, e.need, nil, e.count
      z:SetColorTexture(unpack(slot % 2 == 0 and PAL.row2 or PAL.row))
      r.bar:SetColorTexture(col[1], col[2], col[3], 1)
      r.icon:SetTexture(e.icon); r.name:SetText(e.name)
      if kind == "ready" then r:SetAttribute("macrotext", "/use item:" .. e.id)
      else r:SetAttribute("macrotext", ("/cast %s\n/use %d %d"):format(COMPREHEND, e.bag, e.slot)) end
      SetRowCount(r, e.count)
      r:Show()
    end
    y = y + 6
  end
  Section("ready", "READY TO USE", state.nReady, PAL.ready, show.ready, "ready")
  Section("cipher", "NEEDS DECIPHERING", state.nCipher, PAL.cipher, show.cipher, "cipher")

  local textW = inner - 4
  local function Para(fs, text, yy)
    fs:SetWidth(textW); fs:ClearAllPoints(); fs:SetPoint("TOPLEFT", f, "TOPLEFT", PAD + 2, -yy)
    fs:SetText(text)
    local h = fs:GetStringHeight()
    return yy + (type(h) == "number" and h or 12) + 4
  end
  if not any then
    y = Para(f.empty, (state.hidden + state.ignored) > 0 and "Nothing to show: the rest is hidden (see below)." or "No mage scrolls in your bags.", HEAD)
  elseif #state.cipher > 0 then
    local msg
    if not state.knows then msg = "|cffff8888You haven't learned Comprehend Scroll yet (mage trainer, level 6).|r"
    elseif state.skill then msg = "|cffaaaaaaYour Comprehension: " .. state.skill .. ". Red = skill too low.|r" end
    if msg then y = Para(f.note, msg, y - 2) end
  end
  if state.hidden + state.ignored > 0 then
    local parts = {}
    if state.hidden > 0 then parts[#parts + 1] = state.hidden .. " for another weapon" end
    if state.ignored > 0 then parts[#parts + 1] = state.ignored .. " hidden by you or by the filters" end
    y = Para(ui.hid, "|cff888888Not shown: " .. table.concat(parts, ", ") .. ".|r", y)
  end
  if any then                                              -- room for the longer of the two hints, so the list keeps its height in a fight
    local h = 0
    for _, mode in ipairs({ true, false }) do
      SetHint(mode); f.hint:SetWidth(textW)
      local hh = f.hint:GetStringHeight()
      h = math.max(h, type(hh) == "number" and hh or 12)
    end
    SetHint(false)
    f.hint:ClearAllPoints(); f.hint:SetPoint("TOPLEFT", f, "TOPLEFT", PAD + 2, -y)
    y = y + h + 4
  end
  f:SetHeight(y + PAD - 2)
  AnchorMenu()
end

---------------------------------------------------------------- bank helper
-- At the bank, offer to: top up scroll stacks (to N, default 5), bring matching scrolls into your bags,
-- and store scrolls that do not match the weapon you hold. Moves one stack at a time, waiting for each to finish.
local bankOpen, running = false, false
local B = { dlg = nil }

-- your carried bags: backpack + 4 bags only (the reagent bag, index 5 on newer clients, cannot hold scrolls)
local function BagList() return { 0, 1, 2, 3, 4 } end
local badBag = {}      -- bags the game refused ("That item doesn't go in that container") during this bank visit
local function BankBagList()
  local list, seen = {}, {}
  local function add(b) if b ~= nil and not seen[b] and NumSlots(b) > 0 then seen[b] = true; list[#list + 1] = b end end
  add(-1)
  local extra = {}
  if Enum and Enum.BagIndex then
    for name, idx in pairs(Enum.BagIndex) do
      if type(idx) == "number" and (name:find("^CharacterBankTab") or name:find("^BankBag")) then extra[#extra + 1] = idx end
    end
    table.sort(extra)
  end
  if #extra == 0 then
    local first = (Enum and Enum.BagIndex and Enum.BagIndex.ReagentBag) and 6 or ((NUM_BAG_SLOTS or 4) + 1)   -- 5 is your reagent bag on newer clients
    for b = first, first + (NUM_BANKBAGSLOTS or 7) - 1 do extra[#extra + 1] = b end
  end
  for _, b in ipairs(extra) do if b > 4 then add(b) end end
  return list
end

local function MaxStack(id)
  local get = (C_Item and C_Item.GetItemInfo) or GetItemInfo
  local _, _, _, _, _, _, _, st = get(id)
  return st or 20
end

local function ScanList(bags)
  local out, unknown = {}, false
  for _, bag in ipairs(bags) do
    for slot = 1, NumSlots(bag) do
      local id, count, icon, link, name = SlotInfo(bag, slot)
      if id then
        name = name or (link and link:match("%[(.-)%]")) or (C_Item and C_Item.GetItemNameByID and C_Item.GetItemNameByID(id))
        if not name then unknown = true else
          local k = Classify(id, name, bag, slot)
          if k == nil then unknown = true
          elseif k and k.kind == "ready" then
            out[#out + 1] = { bag = bag, slot = slot, id = id, count = count, name = name, icon = icon, fits = Fits(k) and Wanted(id, name, k) }
          end
        end
      end
    end
  end
  return out, unknown
end

-- can this bag hold the item? (special bags only take their own item family)
local function Accepts(bag, id)
  local _, family
  if C_Container and C_Container.GetContainerNumFreeSlots then _, family = C_Container.GetContainerNumFreeSlots(bag) end
  if not family or family == 0 then return true end
  local itemFamily = (C_Item and C_Item.GetItemFamily and C_Item.GetItemFamily(id)) or 0
  return bit and bit.band(itemFamily, family) ~= 0 or false
end

local function FreeSlot(bags, id)
  for _, bag in ipairs(bags) do
    local free
    if C_Container and C_Container.GetContainerNumFreeSlots then free = C_Container.GetContainerNumFreeSlots(bag) end
    if (free or 1) > 0 and not badBag[bag] and Accepts(bag, id) then
      for slot = 1, NumSlots(bag) do
        if not SlotInfo(bag, slot) then return bag, slot end
      end
    end
  end
end

-- what could be done right now: three lists of { id, name, need }
local function Compute()
  ReadWeapon()                                            -- always judge against the weapon held right now
  local bags, bank = BagList(), BankBagList()
  local inBags, u1 = ScanList(bags)
  local inBank, u2 = ScanList(bank)
  local target = math.max(1, Opt("restockTo"))
  local have, bankTotal = {}, {}
  for _, e in ipairs(inBags) do have[e.id] = (have[e.id] or 0) + e.count end
  local names = {}
  for _, e in ipairs(inBank) do
    if e.fits then bankTotal[e.id] = (bankTotal[e.id] or 0) + e.count; names[e.id] = e.name end
  end
  local plan = { restock = {}, bring = {}, store = {}, trim = {}, bags = bags, bank = bank, inBags = inBags, inBank = inBank,
                 unknown = u1 or u2, nRestock = 0, nBring = 0, nStore = 0, nTrim = 0 }
  local fitsId, trimName = {}, {}
  for _, e in ipairs(inBags) do if e.fits then fitsId[e.id] = true; trimName[e.id] = e.name end end
  for id in pairs(fitsId) do                                  -- more than the limit in your bags is wasted space
    local over = (have[id] or 0) - target
    if over > 0 then plan.trim[#plan.trim + 1] = { id = id, name = trimName[id], need = over }; plan.nTrim = plan.nTrim + over end
  end
  for id, n in pairs(bankTotal) do
    local h = have[id] or 0
    if h < target then
      local need = math.min(target - h, n)
      local list = h > 0 and plan.restock or plan.bring
      list[#list + 1] = { id = id, name = names[id], need = need }
      if h > 0 then plan.nRestock = plan.nRestock + need else plan.nBring = plan.nBring + need end
    end
  end
  local stored = {}
  for _, e in ipairs(inBags) do
    if not e.fits then
      stored[e.id] = stored[e.id] or { id = e.id, name = e.name, need = 0 }
      stored[e.id].need = stored[e.id].need + e.count
      plan.nStore = plan.nStore + e.count
    end
  end
  for _, v in pairs(stored) do plan.store[#plan.store + 1] = v end
  return plan
end

-- the next single stack move for one kind of job, or nil when nothing is left / no room
local function NextMove(plan, kind)
  local job = plan[kind][1]
  if not job then return nil end
  if kind == "trim" then
    local src                                                         -- take from the smallest stack first
    for _, e in ipairs(plan.inBags) do
      if e.id == job.id and e.fits and (not src or e.count < src.count) then src = e end
    end
    if not src then return nil end
    local max = MaxStack(job.id)
    local amt = math.min(job.need, src.count)
    for _, d in ipairs(plan.inBank) do
      if d.id == job.id and d.count < max and not badBag[d.bag] then
        return { sb = src.bag, ss = src.slot, amount = math.min(amt, max - d.count), db = d.bag, ds = d.slot, count = src.count }
      end
    end
    local db, ds = FreeSlot(plan.bank, job.id)
    if db then return { sb = src.bag, ss = src.slot, amount = math.min(amt, max), db = db, ds = ds, count = src.count } end
    return nil, "bank is full"
  end
  if kind == "store" then
    for _, e in ipairs(plan.inBags) do
      if e.id == job.id and not e.fits then
        local max = MaxStack(e.id)
        for _, d in ipairs(plan.inBank) do                              -- top up a partial stack in the bank first
          if d.id == e.id and d.count < max and not badBag[d.bag] then
            return { sb = e.bag, ss = e.slot, amount = math.min(e.count, max - d.count), db = d.bag, ds = d.slot, count = e.count }
          end
        end
        local db, ds = FreeSlot(plan.bank, e.id)
        if db then return { sb = e.bag, ss = e.slot, amount = math.min(e.count, max), db = db, ds = ds, count = e.count } end
        return nil, "bank is full"
      end
    end
    return nil
  end
  local src
  for _, e in ipairs(plan.inBank) do
    if e.id == job.id and e.fits and (not src or e.count < src.count) then src = e end
  end
  if not src then return nil end
  local max = MaxStack(job.id)
  for _, d in ipairs(plan.inBags) do
    if d.id == job.id and d.count < max and not badBag[d.bag] then
      return { sb = src.bag, ss = src.slot, amount = math.min(job.need, src.count, max - d.count), db = d.bag, ds = d.slot, count = src.count }
    end
  end
  local db, ds = FreeSlot(plan.bags, job.id)
  if db then return { sb = src.bag, ss = src.slot, amount = math.min(job.need, src.count, max), db = db, ds = ds, count = src.count } end
  return nil, "your bags are full"
end

local function DoMove(m)
  if ClearCursor then ClearCursor() end
  if m.amount < m.count then C_Container.SplitContainerItem(m.sb, m.ss, m.amount) else C_Container.PickupContainerItem(m.sb, m.ss) end
  C_Container.PickupContainerItem(m.db, m.ds)
  if CursorHasItem and CursorHasItem() then ClearCursor() end         -- never leave something on the cursor
end

local function Locked(bag, slot)
  local i = C_Container and C_Container.GetContainerItemInfo and C_Container.GetContainerItemInfo(bag, slot)
  return i and i.isLocked
end

local RefreshDialog
local function Run(kinds)
  if running or not bankOpen or InCombatLockdown() then return end
  running = true
  wipe(badBag)
  B.lastErr = nil
  local moved, steps, stuck, lastTotal, why = 0, 0, 0, nil, nil
  local last
  if B.dlg then B.dlg.SetBusy(true) end
  local ticker
  ticker = C_Timer.NewTicker(0.3, function()
    if not bankOpen or InCombatLockdown() then ticker:Cancel(); running = false; if RefreshDialog then RefreshDialog() end return end
    if last and (Locked(last.sb, last.ss) or Locked(last.db, last.ds)) then return end   -- previous move still in flight
    local plan = Compute()
    if plan.unknown then return end
    local total = 0
    local m
    for _, kind in ipairs(kinds) do
      total = total + plan["n" .. kind:sub(1, 1):upper() .. kind:sub(2)]
      if not m then
        local mm, reason = NextMove(plan, kind)
        if mm then m = mm elseif reason then why = reason end
      end
    end
    if lastTotal and total >= lastTotal then
      stuck = stuck + 1
      if last then badBag[last.db] = true end          -- the last move did nothing: do not aim at that bag again
    else stuck = 0 end
    lastTotal = total
    steps = steps + 1
    if not m or stuck >= 3 or steps > 80 then
      ticker:Cancel(); running = false
      say(moved > 0 and ("moved " .. moved .. " scroll(s)." .. (why and (" Stopped: " .. why .. ".") or "")) or ("nothing moved" .. (why and (": " .. why) or "") .. (B.lastErr and (" - game said: " .. tostring(B.lastErr)) or "")))
      B.lastErr = nil
      if RefreshDialog then RefreshDialog() end
      Later(0.3)
      return
    end
    DoMove(m); last = m; moved = moved + m.amount
    if stuck > 0 then moved = moved - m.amount end      -- a move that did nothing does not count
  end)
end

local function BuildDialog()
  local T = MageSuite and MageSuite.Theme
  local themed = T and T.Enabled()
  local f = CreateFrame("Frame", "MageScrollsBankFrame", UIParent, "BackdropTemplate")
  f:SetSize(340, 226); f:SetFrameStrata("HIGH"); f:SetClampedToScreen(true)
  f:SetBackdrop({ bgFile = "Interface\\Buttons\\WHITE8X8", edgeFile = "Interface\\Buttons\\WHITE8X8", edgeSize = 2 })
  f:SetBackdropColor(0.07, 0.01, 0.16, 0.97); f:SetBackdropBorderColor(C.pink[1], C.pink[2], C.pink[3], 1)
  f:SetMovable(true); f:EnableMouse(true); f:RegisterForDrag("LeftButton")
  f:SetScript("OnDragStart", f.StartMoving); f:SetScript("OnDragStop", f.StopMovingOrSizing)
  if BankFrame and BankFrame:IsShown() then f:SetPoint("TOPLEFT", BankFrame, "TOPRIGHT", 10, 0) else f:SetPoint("CENTER", UIParent, "CENTER", 260, 60) end
  f:Hide()
  f.title = f:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge"); f.title:SetPoint("TOPLEFT", 12, -10); f.title:SetText("Scrolls at the bank")
  if themed then
    T.Title(f.title)
    local top = f:CreateTexture(nil, "BORDER"); top:SetColorTexture(C.cyan[1], C.cyan[2], C.cyan[3], 0.9)
    top:SetPoint("TOPLEFT", 2, -2); top:SetPoint("TOPRIGHT", -2, -2); top:SetHeight(1)
  end
  local function Row(i, label, kinds)
    local y = -42 - (i - 1) * 34
    local t = f:CreateFontString(nil, "OVERLAY", "GameFontHighlight"); t:SetPoint("TOPLEFT", 12, y - 4); t:SetWidth(210); t:SetJustifyH("LEFT")
    local b = CreateFrame("Button", nil, f, "UIPanelButtonTemplate"); b:SetSize(90, 24); b:SetPoint("TOPRIGHT", -12, y)
    b:SetText(label); Style(b); if T then T.Fit(b, 90) end
    b:SetScript("OnClick", function() Run(kinds) end)
    return t, b
  end
  f.t1, f.b1 = Row(1, "Restock", { "restock" })
  f.t2, f.b2 = Row(2, "Bring", { "bring" })
  f.t3, f.b3 = Row(3, "Store", { "store" })
  f.t4, f.b4 = Row(4, "Store extra", { "trim" })
  f.all = CreateFrame("Button", nil, f, "UIPanelButtonTemplate"); f.all:SetHeight(24); f.all:SetPoint("BOTTOMLEFT", 12, 12)
  f.all:SetText("Do all"); Style(f.all); if T then T.Fit(f.all, 90) end
  f.all:SetScript("OnClick", function() Run({ "restock", "bring", "store", "trim" }) end)
  f.close = CreateFrame("Button", nil, f, "UIPanelButtonTemplate"); f.close:SetHeight(24); f.close:SetPoint("BOTTOMRIGHT", -12, 12)
  f.close:SetText("Not now"); Style(f.close); if T then T.Fit(f.close, 90) end
  f.close:SetScript("OnClick", function() f:Hide() end)
  f.msg = f:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall"); f.msg:SetPoint("BOTTOMLEFT", 12, 44); f.msg:SetWidth(316); f.msg:SetJustifyH("LEFT")
  f.SetBusy = function(busy)
    for _, b in ipairs({ f.b1, f.b2, f.b3, f.b4, f.all }) do b:SetEnabled(not busy) end
    f.msg:SetText(busy and "|cffffb333Moving scrolls...|r" or "")
  end
  if themed then T.Touch(f) end
  B.dlg = f
end

local function Describe(list, nNeed, ids)
  if #list == 0 then return "" end
  local names = {}
  for i = 1, math.min(#list, 2) do names[#names + 1] = list[i].name:gsub("^Scroll of ", ""):gsub("^Scroll: ", "") end
  return table.concat(names, ", ") .. (#list > 2 and (" +" .. (#list - 2)) or "")
end

RefreshDialog = function()
  if not B.dlg then return end
  local f = B.dlg
  if running then return end
  local plan = Compute()
  local target = Opt("restockTo")
  f.t1:SetText(plan.nRestock > 0 and ("Top up to " .. target .. ": |cff33ffbb" .. plan.nRestock .. "|r to move\n|cff999999" .. Describe(plan.restock) .. "|r") or "|cff777777Nothing to top up|r")
  f.t2:SetText(plan.nBring > 0 and ("Matching scrolls in the bank: |cff33ffbb" .. plan.nBring .. "|r\n|cff999999" .. Describe(plan.bring) .. "|r") or "|cff777777No matching scrolls to bring|r")
  f.t3:SetText(plan.nStore > 0 and ("Not needed (weapon/hidden): |cffffb333" .. plan.nStore .. "|r in bags\n|cff999999" .. Describe(plan.store) .. "|r") or "|cff777777No scrolls to store|r")
  f.t4:SetText(plan.nTrim > 0 and ("More than " .. target .. " in bags: |cffffb333" .. plan.nTrim .. "|r extra\n|cff999999" .. Describe(plan.trim) .. "|r") or ("|cff777777Never more than " .. target .. " of a scroll|r"))
  f.b1:SetEnabled(plan.nRestock > 0); f.b2:SetEnabled(plan.nBring > 0); f.b3:SetEnabled(plan.nStore > 0); f.b4:SetEnabled(plan.nTrim > 0)
  f.all:SetEnabled(plan.nRestock + plan.nBring + plan.nStore + plan.nTrim > 0)
  f.msg:SetText("")
  if plan.unknown then C_Timer.After(1.5, function() if bankOpen and not running then RefreshDialog() end end) end
  return plan.nRestock + plan.nBring + plan.nStore + plan.nTrim
end

local function BankOpened()
  bankOpen = true
  if not Opt("bankOffer") or InCombatLockdown() then return end
  if not B.dlg then local ok, err = pcall(BuildDialog); if not ok then say("|cffff4040bank dialog error:|r " .. tostring(err)) return end end
  if BankFrame and BankFrame:IsShown() then B.dlg:ClearAllPoints(); B.dlg:SetPoint("TOPLEFT", BankFrame, "TOPRIGHT", 10, 0) end
  C_Timer.After(0.8, function()
    if not bankOpen then return end
    RefreshDialog()
    B.dlg:Show()
  end)
end
-- fallback: whatever bank frame this client uses, show the helper when it appears
local BankClosed                               -- (defined just below: the hook that closes the helper needs to know it)
local hooked = {}                              -- (our own list: no marker is written into the game's bank frames)
local function HookBankFrames()
  for _, name in ipairs({ "BankFrame", "AccountBankPanel", "BankPanel" }) do
    local fr = _G[name]
    if fr and fr.HookScript and not hooked[fr] then
      hooked[fr] = true
      fr:HookScript("OnShow", function() if not bankOpen then BankOpened() end end)
      fr:HookScript("OnHide", function() C_Timer.After(0.2, function() if bankOpen and not (BankFrame and BankFrame:IsShown()) then BankClosed() end end) end)
    end
  end
end
BankClosed = function() bankOpen = false; if B.dlg then B.dlg:Hide() end end

---------------------------------------------------------------- update loop
local timerSet, buildLater
local function Update()
  if InCombatLockdown() then state.pending = true; Live(); return end      -- in a fight only the numbers move
  state.pending = false
  if ui.dirty then ApplyButton() end
  applied = Opt("enabled") and true or false
  if not applied then                              -- switched off: no button, no list, no bank helper, no looking at the bags
    if bankOpen then BankClosed() end
    if ui.btn then ui.btn:Hide() end
    if ui.f then ui.f:Hide() end
    return
  end
  local unknown = Scan()
  Refresh()
  if unknown then C_Timer.After(1.5, function() if not InCombatLockdown() then Update() end end) end   -- item data still loading
end
Later = function(d)
  if timerSet then return end
  timerSet = true
  C_Timer.After(d or 0.5, function() timerSet = false; Update() end)
end

local ev = CreateFrame("Frame")
for _, e in ipairs({ "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD", "BAG_UPDATE_DELAYED", "PLAYER_REGEN_ENABLED", "PLAYER_REGEN_DISABLED", "SKILL_LINES_CHANGED", "SPELLS_CHANGED", "PLAYER_EQUIPMENT_CHANGED",
                     "BANKFRAME_OPENED", "BANKFRAME_CLOSED", "PLAYER_INTERACTION_MANAGER_FRAME_SHOW", "PLAYER_INTERACTION_MANAGER_FRAME_HIDE", "UI_ERROR_MESSAGE" }) do
  pcall(ev.RegisterEvent, ev, e)
end
local function IsBanker(t)
  local E = Enum and Enum.PlayerInteractionType
  if not E or t == nil then return false end
  return t == E.Banker or (E.AccountBanker and t == E.AccountBanker) or (E.CharacterBanker and t == E.CharacterBanker) or (E.GuildBanker and false)
end
B.lastType = nil
ev:SetScript("OnEvent", function(_, event, arg1, arg2)
  if event ~= "PLAYER_LOGIN" and event ~= "PLAYER_REGEN_ENABLED" and not Opt("enabled") then return end      -- switched off: nothing to watch
  if event == "UI_ERROR_MESSAGE" then if running then B.lastErr = arg2 or arg1 end return end
  if event == "PLAYER_REGEN_DISABLED" then SetHint(true); return end                     -- (the list says what it does in a fight)
  if event == "BANKFRAME_OPENED" then BankOpened(); return
  elseif event == "BANKFRAME_CLOSED" then BankClosed(); return
  elseif event == "PLAYER_INTERACTION_MANAGER_FRAME_SHOW" then B.lastType = arg1; if IsBanker(arg1) then BankOpened() end return
  elseif event == "PLAYER_INTERACTION_MANAGER_FRAME_HIDE" then if IsBanker(arg1) then BankClosed() end return
  elseif event == "PLAYER_EQUIPMENT_CHANGED" and bankOpen and B.dlg and not running then
    C_Timer.After(0.5, function() if bankOpen and not running then local n = RefreshDialog(); if n and n > 0 then B.dlg:Show() end end end)
  end
  if event == "PLAYER_LOGIN" then
    MageScrollsDB = MageScrollsDB or {}
    if MageSuite then MageScrolls_RegisterSuite() end
    pcall(HookBankFrames); C_Timer.After(3, function() pcall(HookBankFrames) end)
    if InCombatLockdown() then buildLater = true                 -- logged in in the middle of a fight: the secure frames are made when it ends
    else
      local ok, err = pcall(Build)
      if not ok then say("|cffff4040setup error:|r " .. tostring(err)) end
    end
    Later(1.5)
  else
    if event == "PLAYER_REGEN_ENABLED" and buildLater then
      buildLater = false
      local ok, err = pcall(Build)
      if not ok then say("|cffff4040setup error:|r " .. tostring(err)) end
    end
    Later(0.5)
    if bankOpen and B.dlg and not running and event == "BAG_UPDATE_DELAYED" then C_Timer.After(0.6, function() if bankOpen and not running then RefreshDialog() end end) end
  end
end)

---------------------------------------------------------------- options + slash
-- the ON/OFF switch (the page button, /scrolls on|off): the button and the list hold secure buttons, so in combat the change waits
local function SetEnabled(on)
  on = on and true or false
  MageScrollsDB.enabled = on
  if InCombatLockdown() then say(on and "will switch on when combat ends." or "will switch off when combat ends.") end
  Update()
end

function MageScrolls_RegisterSuite()
  local KIND_OPTS = {}
  for i, kd in ipairs(KINDS) do
    KIND_OPTS[i] = { type = "toggle", label = kd.label, get = function() return KindHidden(kd.key) end,
      set = function(v) MageScrollsDB.hideKinds = MageScrollsDB.hideKinds or {}; MageScrollsDB.hideKinds[kd.key] = v; Update() end }
  end
  MageSuite.Register("MageScrolls", {
    title = "Mage Scrolls", shortTitle = "Mage Scrolls",
    switch = {
      label = "Scroll button and list",
      help = "Off: the scroll button and its list are hidden, the bank helper stays quiet and your bags are not looked at. Your settings are kept.",
      get = function() return Opt("enabled") and true or false, nil end, set = SetEnabled,
      note = function() if applied ~= nil and applied ~= (Opt("enabled") and true or false) then return "applies when combat ends" end end,
    },
    icon = "Interface\\Icons\\INV_Scroll_03", version = (function() local f = (C_AddOns and C_AddOns.GetAddOnMetadata) or _G.GetAddOnMetadata; return f and f("MageScrolls", "Version") or nil end)(),
    notes = "A scroll button lists every deciphered mage scroll in your bags (click to use) and every undeciphered one (click to decipher with Comprehend Scroll). Green number: ready to use. Orange number: to decipher.",
    commands = { "/scrolls  (or /msc)  - open the list (in a fight use the scroll button or its key binding)", "/scrolls on | off", "/scrolls scan  - rescan bags", "/scrolls debug  - show how each scroll was read", "Shift+drag the scroll button to move it" },
    options = {
      { type = "text", label = "Tip: right-click a scroll in the list to hide that scroll type. The button and the list work in a fight too." },
      { type = "header", label = "Button" },
      { type = "toggle", label = "Hide the button when there are no scrolls", get = function() return Opt("hideWhenNone") end,
        set = function(v) MageScrollsDB.hideWhenNone = v; Refresh() end },
      { type = "toggle", label = "Only show scrolls for the weapon I am holding", tip = "Imbue scrolls name a staff, dagger or sword. Scrolls made for one named weapon show only while you hold it. Undeciphered scrolls are always shown.",
        get = function() return Opt("weaponFilter") end, set = function(v) MageScrollsDB.weaponFilter = v; Update() end },
      { type = "header", label = "Hide scrolls you don't need" },
      { type = "text", label = "Hidden scrolls are offered for the bank and never brought back." },
      KIND_OPTS[1], KIND_OPTS[2], KIND_OPTS[3], KIND_OPTS[4], KIND_OPTS[5],
      { type = "stepper", label = "Hide scrolls requiring a level below (0 = off)", min = 0, max = 60, step = 1, fmt = "%d",
        get = function() return Opt("minLevel") end, set = function(v) MageScrollsDB.minLevel = v; Update() end },
      { type = "button", label = "Show my hidden scrolls again", func = function() MageScrollsDB.ignored = {}; Update() end,
        tip = "Clears the list of scrolls you hid with a right-click." },
      { type = "header", label = "Bank" },
      { type = "toggle", label = "Offer to move scrolls when I open the bank", get = function() return Opt("bankOffer") end,
        set = function(v) MageScrollsDB.bankOffer = v end },
      { type = "stepper", label = "Restock stack size at the bank", min = 1, max = 20, step = 1, fmt = "%d",
        get = function() return Opt("restockTo") end, set = function(v) MageScrollsDB.restockTo = v; if bankOpen then RefreshDialog() end end },
      { type = "toggle", label = "Close the list after clicking a scroll", tip = "In a fight the list stays open.", get = function() return Opt("closeAfterUse") end,
        set = function(v) MageScrollsDB.closeAfterUse = v end },
      { type = "stepper", label = "Button size", min = 50, max = 250, step = 10, fmt = "%d%%",
        get = function() return math.floor(Opt("scale") * 100 + 0.5) end,
        set = function(v) MageScrollsDB.scale = v / 100; ui.dirty = true; ApplyButton() end },
      { type = "button", label = "Reset position", func = function() MageScrollsDB.pos = nil; ui.dirty = true; ApplyButton() end },
      { type = "button", label = "Rescan bags", func = function() Update() end },
    },
  })
end

SLASH_MAGESCROLLS1 = "/scrolls"
SLASH_MAGESCROLLS2 = "/msc"
SlashCmdList.MAGESCROLLS = function(msg)
  msg = (msg or ""):lower()
  if msg == "on" or msg == "off" then SetEnabled(msg == "on"); say(msg == "on" and "on." or "off."); return end
  if not Opt("enabled") then say("switched off. /scrolls on switches it on again."); return end
  if msg == "debug" then
    local function Prot(fr)                                -- is the game treating this frame as protected (usable in a fight)?
      if not fr or not fr.IsProtected then return "?" end
      local p, explicit = fr:IsProtected()
      return p and (explicit and "protected" or "protected (implicit)") or "NOT protected"
    end
    say(("button: %s   list: %s   click snippet: %s   rows: %d   in a fight: %s"):format(Prot(ui.btn), Prot(ui.f),
        ui.btn and ui.btn.GetAttribute and ui.btn:GetAttribute("_onclick") and ("set (frame link by " .. tostring(ui.link) .. ")") or "missing", #ui.rows, InCombatLockdown() and "yes" or "no"))
    for _, problem in ipairs(ui.problems) do say("|cffff9933setup:|r " .. problem) end        -- (what the game refused when the button was made)
    if not ui.f then say("|cffff4040the button and the list were not built (see the setup message at login).|r") end
    ReadWeapon()
    say("bags: " .. table.concat(BagList(), ",") .. "   bank: " .. table.concat(BankBagList(), ","))
    say(("main hand: id=%s subclass=%s name=%s"):format(tostring(equipped.id), tostring(equipped.sub), tostring(equipped.name)))
    for bag = 0, (NUM_BAG_SLOTS or 4) do
      for slot = 1, NumSlots(bag) do
        local id, count, _, link, name = SlotInfo(bag, slot)
        name = name or (link and link:match("%[(.-)%]"))
        if id and name and (name:lower():find("^scroll") or name:lower():find("^spell notes")) then
          local k = KIND[id]
          say(("%s x%d  kind=%s weapon=%s useOn=%s fits=%s"):format(name, count, k and tostring(k.kind) or "?", k and tostring(k.weapon) or "-",
              k and tostring(k.useOn) or "-", k and k.kind == "ready" and tostring(Fits(k)) or "-"))
        end
      end
    end
    return
  end
  if msg == "trim" or msg == "debug2" then
    local plan = Compute()
    say(("limit %d, over: %d scroll(s) in %d kind(s); bank bags: %s"):format(Opt("restockTo"), plan.nTrim, #plan.trim, table.concat(plan.bank, ",")))
    for _, j in ipairs(plan.trim) do say(("  over: %s x%d"):format(j.name or j.id, j.need)) end
    for _, e in ipairs(plan.inBags) do say(("  bag %d slot %d: %s x%d fits=%s"):format(e.bag, e.slot, e.name or e.id, e.count, tostring(e.fits))) end
    return
  end
  if msg == "bank" then
    if not B.dlg then local ok, err = pcall(BuildDialog); if not ok then say("|cffff4040bank dialog error:|r " .. tostring(err)) return end end
    bankOpen = true; RefreshDialog(); B.dlg:Show(); say("bank helper opened (bank counted as open until you close it)") return
  end
  if msg == "scan" then Update(); say(("%d ready, %d to decipher"):format(state.nReady, state.nCipher)) return end
  if ui.btn and not ui.btn:IsShown() then say("no mage scrolls in your bags") return end
  if InCombatLockdown() then say("in a fight, open the list with the scroll button (or its key binding).") return end     -- (only the game's own code may show it now)
  if ui.f then ui.f:SetShown(not ui.f:IsShown()) end
end
