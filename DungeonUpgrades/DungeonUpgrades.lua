-- DungeonUpgrades 2.0
-- Loot tables come from DungeonUpgradesData.lua (extracted from the Dungeon Master addon), because
-- WoW Forever's Encounter Journal is empty. Every item is scored against what you currently wear
-- (stat weights below / /du weight). /du opens the window: "Items" and "Dungeons" tabs.
--
-- Drop chance is an ESTIMATE: dropsPerBoss / (number of items on that boss' table).
-- Nothing here touches combat or protected functions.

local PREFIX = "|cff69ccf0DungeonUpgrades|r: "
local function say(m) print(PREFIX .. tostring(m)) end

local GetItemInfo = (C_Item and C_Item.GetItemInfo) or GetItemInfo
local GetItemStats = (C_Item and C_Item.GetItemStats) or GetItemStats
local IsUsable = (C_Item and C_Item.IsUsableItem) or IsUsableItem

local DEFAULTS = {
  dropsPerBoss = 2,     -- how many loot items you assume a boss drops
  minUpgradePct = 3,    -- ignore upgrades smaller than this % of the equipped piece
  levelBuffer = 0,      -- also show items that need up to N levels above you
  alpha = 1.0,          -- window background opacity (0.2 - 1.0)
  topPerSlot = 5,       -- items shown per slot before you expand it
  trashChance = 0.15,   -- assumed chance per full run for a given trash drop
  rareFactor = 0.5,     -- rare-spawn bosses: chance multiplier (they may not be up)
  includeRaids = false,
  armor = "auto",       -- auto (best type you wear now) | cloth | leather | mail | plate | all
  weapons = "caster",   -- caster (dagger, 1h sword, staff, wand) | all
  weights = {           -- caster (mage) defaults; edit with /du weight KEY VALUE
    ITEM_MOD_INTELLECT_SHORT = 1.0,
    ITEM_MOD_SPELL_POWER_SHORT = 1.0,
    ITEM_MOD_CRIT_RATING_SHORT = 0.7,
    ITEM_MOD_HASTE_RATING_SHORT = 0.7,
    ITEM_MOD_MASTERY_RATING_SHORT = 0.6,
    ITEM_MOD_VERSATILITY = 0.6,
    ITEM_MOD_HIT_RATING_SHORT = 0.7,
    ITEM_MOD_SPIRIT_SHORT = 0.2,
    ITEM_MOD_STAMINA_SHORT = 0.3,
    ITEM_MOD_MANA_REGENERATION_SHORT = 0.2,
  },
}

local ui  -- forward
local cfg   -- cfg = DB.cfg
local CanUse
local mmButton, suiteMode

local function Merge(dst, src)
  for k, v in pairs(src) do
    if type(v) == "table" then dst[k] = dst[k] or {}; Merge(dst[k], v)
    elseif dst[k] == nil then dst[k] = v end
  end
end

---------------------------------------------------------------- slots
local SLOTS = {
  INVTYPE_HEAD={1}, INVTYPE_NECK={2}, INVTYPE_SHOULDER={3}, INVTYPE_CHEST={5}, INVTYPE_ROBE={5},
  INVTYPE_WAIST={6}, INVTYPE_LEGS={7}, INVTYPE_FEET={8}, INVTYPE_WRIST={9}, INVTYPE_HAND={10},
  INVTYPE_FINGER={11,12}, INVTYPE_TRINKET={13,14}, INVTYPE_CLOAK={15},
  INVTYPE_WEAPON={16}, INVTYPE_2HWEAPON={16}, INVTYPE_WEAPONMAINHAND={16},
  INVTYPE_SHIELD={17}, INVTYPE_WEAPONOFFHAND={17}, INVTYPE_HOLDABLE={17},
  INVTYPE_RANGED={18}, INVTYPE_RANGEDRIGHT={18}, INVTYPE_THROWN={18},
}
local SLOTNAME = {
  [1]="Head",[2]="Neck",[3]="Shoulder",[5]="Chest",[6]="Waist",[7]="Legs",[8]="Feet",[9]="Wrist",
  [10]="Hands",[11]="Ring",[12]="Ring",[13]="Trinket",[14]="Trinket",[15]="Back",[16]="Main hand",
  [17]="Off hand",[18]="Ranged",
}

---------------------------------------------------------------- scoring
local WVER = 1          -- bumped whenever the stat weights change (invalidates cached scores)
local ICACHE = {}        -- itemID -> static item data, filled once the client knows the item
local EQ                 -- equipped pieces for this calculation: slot -> { id, score, link }
local armorNow, armorSet, plvlNow

local function StatScore(link)
  local stats = GetItemStats(link)
  if not stats then return nil end
  local s, w = 0, cfg.weights
  for k, v in pairs(stats) do
    local x = w[k]
    if x then s = s + x * v end
  end
  return s
end

-- armor/weapon proficiency. IsUsableItem() is useless here (false for everything), so we decide ourselves.
local ARMOR_LOCS = { INVTYPE_HEAD=1, INVTYPE_SHOULDER=1, INVTYPE_CHEST=1, INVTYPE_ROBE=1, INVTYPE_WAIST=1,
                     INVTYPE_LEGS=1, INVTYPE_FEET=1, INVTYPE_WRIST=1, INVTYPE_HAND=1 }
local ARMOR_RANK = { cloth = 1, leather = 2, mail = 3, plate = 4 }
local CASTER_WEAPONS = { [7] = true, [15] = true, [10] = true, [19] = true }  -- 1h sword, dagger, staff, wand

local function ArmorType()
  local a = cfg.armor or "auto"
  if a == "all" then return nil end                       -- nil = no restriction
  if ARMOR_RANK[a] then return ARMOR_RANK[a] end
  local _, file = UnitClass("player")
  local lvl = UnitLevel("player")
  local T = { MAGE = 1, PRIEST = 1, WARLOCK = 1, ROGUE = 2, DRUID = 2, MONK = 2, DEMONHUNTER = 2,
              EVOKER = 3, DEATHKNIGHT = 4 }
  if T[file] then return T[file] end
  if file == "WARRIOR" or file == "PALADIN" then return lvl >= 40 and 4 or 3 end
  if file == "HUNTER" or file == "SHAMAN" then return lvl >= 40 and 3 or 2 end
  return 1
end
local MaxArmor = ArmorType

CanUse = function(equipLoc, classID, subID)
  if ARMOR_LOCS[equipLoc] then
    if classID == 4 and subID and subID >= 1 and subID <= 4 then
      local want
      if armorSet then want = armorNow else want = ArmorType() end
      return want == nil or subID == want              -- exact type only: a mage sees cloth, nothing else
    end
    return true
  end
  if equipLoc == "INVTYPE_SHIELD" then return cfg.armor == "all" end
  if classID == 2 then                                 -- weapons
    return cfg.weapons == "all" or CASTER_WEAPONS[subID] == true
  end
  return true
end

local function ItemData(itemID)
  local c = ICACHE[itemID]
  if c then return c end
  local name, link, _, ilvl, req, _, _, _, loc, _, _, cid, sid = GetItemInfo(itemID)
  if not name then return nil end
  if C_Item and C_Item.GetItemInfoInstant then          -- authoritative armor/weapon class
    local _, _, _, loc2, _, cid2, sid2 = C_Item.GetItemInfoInstant(itemID)
    if cid2 then cid, sid = cid2, sid2 end
    if loc2 and loc2 ~= "" then loc = loc2 end
  end
  c = { link = link, ilvl = ilvl, req = req, loc = loc, cid = cid, sid = sid, sver = 0 }
  ICACHE[itemID] = c
  return c
end

local function ItemScore(c)
  if c.sver ~= WVER then
    local sc = StatScore(c.link)
    if sc == nil then return nil end
    c.score, c.sver = sc, WVER
  end
  return c.score
end

local function BuildEQ()
  EQ = {}
  for slot = 1, 18 do
    local l = GetInventoryItemLink("player", slot)
    if l then EQ[slot] = { id = tonumber(l:match("item:(%d+)")), score = StatScore(l) or 0, link = l } end
  end
end

-- returns an evaluation table, or nil + reason (not an upgrade / not usable), or "pending"
local function Evaluate(itemID)
  local c = ItemData(itemID)
  if not c then return "pending" end
  local slots = SLOTS[c.loc]
  if not slots then return nil, "notEquipSlot" end
  if c.req and c.req > plvlNow + cfg.levelBuffer then return nil, "levelTooHigh" end
  if not CanUse(c.loc, c.cid, c.sid) then return nil, "unusable" end
  local newScore = ItemScore(c)
  if newScore == nil then return "pending" end
  if newScore <= 0 then return nil, "scoreZero" end

  -- compare against the worst of the candidate slots (rings / trinkets)
  local curScore, curSlot, curLink = math.huge, slots[1], nil
  for i = 1, #slots do
    local slot = slots[i]
    local e = EQ[slot]
    if e and e.id == itemID then return nil, "alreadyWorn" end
    local sc = e and e.score or 0
    if sc < curScore then curScore, curSlot, curLink = sc, slot, e and e.link end
  end
  if curScore == math.huge then curScore = 0 end
  local gain = newScore - curScore
  if gain <= 0 then return nil, "notBetter" end
  local pct = curScore > 0 and (gain / curScore * 100) or 100
  if curScore > 0 and pct < cfg.minUpgradePct then return nil, "tooSmall" end
  return { gain = gain, pct = pct, slotName = SLOTNAME[curSlot] or c.loc, equipLoc = c.loc, link = c.link, ilvl = c.ilvl,
           empty = (curLink == nil) }
end

local GROUP_ORDER = { "Head", "Neck", "Shoulders", "Back", "Chest", "Wrists", "Hands", "Waist", "Legs", "Feet",
                      "Rings", "Trinkets", "Weapons", "Off hand / shield", "Wands / ranged" }
local GROUP_OF = {
  INVTYPE_HEAD="Head", INVTYPE_NECK="Neck", INVTYPE_SHOULDER="Shoulders", INVTYPE_CLOAK="Back",
  INVTYPE_CHEST="Chest", INVTYPE_ROBE="Chest", INVTYPE_WRIST="Wrists", INVTYPE_HAND="Hands",
  INVTYPE_WAIST="Waist", INVTYPE_LEGS="Legs", INVTYPE_FEET="Feet", INVTYPE_FINGER="Rings",
  INVTYPE_TRINKET="Trinkets", INVTYPE_WEAPON="Weapons", INVTYPE_2HWEAPON="Weapons",
  INVTYPE_WEAPONMAINHAND="Weapons", INVTYPE_SHIELD="Off hand / shield", INVTYPE_HOLDABLE="Off hand / shield",
  INVTYPE_WEAPONOFFHAND="Off hand / shield", INVTYPE_RANGED="Wands / ranged", INVTYPE_RANGEDRIGHT="Wands / ranged",
  INVTYPE_THROWN="Wands / ranged",
}

---------------------------------------------------------------- results
local results = { items = {}, dungeons = {}, pending = 0 }
local needsCompute, displayDirty = true, true

local function DoCompute()
  local DATA = DungeonUpgrades_Data
  if not DATA then results.err = "data file not loaded" return end
  plvlNow = UnitLevel("player")
  armorNow, armorSet = ArmorType(), true
  BuildEQ()
  local bestById = {}
  local function add(d, dd, itemID, source, p, rare)
    local ev, why = Evaluate(itemID)
    if ev == "pending" then
      results.pending = results.pending + 1
    elseif ev then
      local row = { itemID = itemID, group = GROUP_OF[ev.equipLoc] or "Other", link = ev.link, gain = ev.gain, pct = ev.pct,
                    slot = ev.slotName, ilvl = ev.ilvl, inst = d.name, boss = source, p = p, runs = math.ceil(1 / p),
                    value = ev.gain * p, empty = ev.empty, rare = rare, min = d.min }
      local cur = bestById[itemID]
      if not cur or row.p > cur.p then bestById[itemID] = row end
      if not dd.best or row.gain > dd.best.gain then dd.best = row end
      dd.value = dd.value + row.value
      dd.n = dd.n + 1
    elseif why then
      results.why[why] = (results.why[why] or 0) + 1
    end
  end
  for _, d in ipairs(DATA) do
    if (not d.raid or cfg.includeRaids) and (d.min or 0) <= plvlNow + math.max(cfg.levelBuffer, 0) + 10 then
      local dd = { inst = d.name, value = 0, n = 0, bosses = #d.b, min = d.min, max = d.max }
      for _, b in ipairs(d.b) do
        local pool = math.max(#(b.l or {}), 1)
        local p = math.min(1, cfg.dropsPerBoss / pool)
        if b.r then p = p * cfg.rareFactor end
        for _, id in ipairs(b.l or {}) do add(d, dd, id, b.n, p, b.r) end
      end
      for _, id in ipairs(d.t or {}) do add(d, dd, id, "Trash", math.min(1, cfg.trashChance), false) end
      if dd.n > 0 then
        dd.perBoss = dd.value / math.max(dd.bosses, 1)
        results.dungeons[#results.dungeons + 1] = dd
      end
    end
  end
  for _, row in pairs(bestById) do results.items[#results.items + 1] = row end
end

local function Compute()
  results = { items = {}, dungeons = {}, pending = 0, why = {} }
  needsCompute, displayDirty = false, true
  local ok, err = pcall(DoCompute)
  if not ok then results.err = tostring(err) end
end

---------------------------------------------------------------- item loader
-- Asks the server for item data in small batches (a single burst of ~1500 requests gets ignored).
local loader = { running = false, total = 0, missing = 0, passes = 0 }
local function Cached(id)
  if C_Item and C_Item.IsItemDataCachedByID then return C_Item.IsItemDataCachedByID(id) end
  return GetItemInfo(id) ~= nil
end

local function StartLoader()
  local D = DungeonUpgrades_Data
  if loader.running or not D then return end
  -- only dungeons you can plausibly use, closest to your level first
  local plvl = UnitLevel("player")
  local order = {}
  for _, d in ipairs(D) do
    if (not d.raid or cfg.includeRaids) and (d.min or 0) <= plvl + math.max(cfg.levelBuffer, 0) + 10 then
      order[#order + 1] = d
    end
  end
  table.sort(order, function(a, b) return math.abs((a.min or 0) - plvl) < math.abs((b.min or 0) - plvl) end)
  local ids, seen = {}, {}
  local function add(id) if not seen[id] then seen[id] = true; ids[#ids + 1] = id end end
  for _, d in ipairs(order) do
    for _, b in ipairs(d.b) do for _, id in ipairs(b.l or {}) do add(id) end end
    for _, id in ipairs(d.t or {}) do add(id) end
  end
  loader.total, loader.running, loader.passes = #ids, true, 0
  local pos, lastMissing = 1, math.huge
  local BATCH = 40
  local ticker
  ticker = C_Timer.NewTicker(0.25, function()
    local sent = 0
    while pos <= #ids and sent < BATCH do
      local id = ids[pos]; pos = pos + 1
      if not Cached(id) then
        sent = sent + 1
        if C_Item and C_Item.RequestLoadItemDataByID then C_Item.RequestLoadItemDataByID(id) end
      end
    end
    if pos > #ids then
      -- pass finished: count what is still missing, go again while progress is being made
      local missing = 0
      for _, id in ipairs(ids) do if not Cached(id) then missing = missing + 1 end end
      loader.missing = missing
      loader.passes = loader.passes + 1
      if missing == 0 or loader.passes >= 8 or (loader.passes > 2 and missing >= lastMissing) then
        ticker:Cancel(); loader.running = false
      else
        lastMissing = missing; pos = 1
      end
    end
  end)
end

---------------------------------------------------------------- UI
local ROWS, ROW_H = 19, 22
local W_WIN = 860
local COLS = { icon = 6, name = 30, c2 = 290, c3 = 340, src = 410, chance = 720 }
local tab, sortMode, offset = "items", 1, 0
local expanded = {}
local SORTS_ITEMS = { "Value (gain x chance)", "Biggest upgrade", "Easiest to get" }
local SORTS_DUNS = { "Value per run", "Best single item", "Value per boss" }

local function ItemSorter()
  if sortMode == 1 then return function(a, b) return a.value > b.value end
  elseif sortMode == 2 then return function(a, b) return a.gain > b.gain end
  else return function(a, b) if a.p ~= b.p then return a.p > b.p end return a.gain > b.gain end end
end

local displayList
local function BuildDisplay()
  if not displayDirty and displayList then return displayList end
  local list = {}
  if tab == "items" then
    local byGroup = {}
    for _, row in ipairs(results.items) do
      byGroup[row.group] = byGroup[row.group] or {}
      tinsert(byGroup[row.group], row)
    end
    local order = {}
    for _, g in ipairs(GROUP_ORDER) do order[#order + 1] = g end
    if byGroup.Other then order[#order + 1] = "Other" end
    local sorter = ItemSorter()
    for _, g in ipairs(order) do
      local items = byGroup[g]
      if items then
        table.sort(items, sorter)
        local limit = expanded[g] and #items or math.min(#items, cfg.topPerSlot)
        list[#list + 1] = { kind = "head", group = g, total = #items, shown = limit }
        for i = 1, limit do list[#list + 1] = { kind = "item", row = items[i] } end
      end
    end
  else
    local copy = {}
    for i, d in ipairs(results.dungeons) do copy[i] = d end
    if sortMode == 3 then table.sort(copy, function(a, b) return a.perBoss > b.perBoss end)
    elseif sortMode == 2 then table.sort(copy, function(a, b) return a.best.gain > b.best.gain end)
    else table.sort(copy, function(a, b) return a.value > b.value end) end
    for _, d in ipairs(copy) do list[#list + 1] = { kind = "dun", d = d } end
  end
  displayList, displayDirty = list, false
  return list
end

-- Column positions of the First Class window (its list is 808 px wide, see FC.DU in MageSuite/ThemeFC.lua)
local COLS_FC = { icon = 6, name = 30, c2 = 290, c3 = 340, src = 412, chance = 704 }

-- useFC: build the window in the First Class style of Addon Suite 3000 (drive scene, glass table). Any error in there is
-- caught by BuildUI below, which builds the classic window instead.
local function BuildWindow(useFC)
  local f = CreateFrame("Frame", "DungeonUpgradesFrame", UIParent, "BackdropTemplate")
  f:SetSize(W_WIN, 24 + 74 + ROWS * ROW_H + 30)
  f:SetPoint("CENTER")
  f:SetBackdrop({ edgeFile = "Interface\\DialogFrame\\UI-DialogBox-Border", edgeSize = 32,
                  insets = { left = 8, right = 8, top = 8, bottom = 8 } })
  -- solid background layer (the stock dialog texture is semi-transparent even at full alpha)
  f.bg = f:CreateTexture(nil, "BACKGROUND")
  f.bg:SetPoint("TOPLEFT", 8, -8); f.bg:SetPoint("BOTTOMRIGHT", -8, 8)
  f.bg:SetColorTexture(0.06, 0.06, 0.08, 1)
  f:SetMovable(true); f:EnableMouse(true); f:RegisterForDrag("LeftButton")
  f:SetScript("OnDragStart", f.StartMoving); f:SetScript("OnDragStop", f.StopMovingOrSizing)
  f:SetFrameStrata("HIGH"); f:SetClampedToScreen(true)
  f:Hide()
  local known = false
  for _, n in ipairs(UISpecialFrames) do if n == "DungeonUpgradesFrame" then known = true end end
  if not known then tinsert(UISpecialFrames, "DungeonUpgradesFrame") end

  local FC, FM, fcui = MageSuite and MageSuite.FirstClass, nil, nil
  if useFC then
    local res, err = FC.BuildDU(f)
    if not res then error(err or "unknown error", 0) end
    fcui, FM = res, FC.DU
    ROWS, ROW_H, W_WIN, COLS = FM.rows.count, FM.rows.h, FM.W, COLS_FC
  end
  local TH = not fcui and MageSuite and MageSuite.Theme and MageSuite.Theme.Enabled() and MageSuite.Theme
  if TH then TH.Skin(f) end
  -- everything that is read or clicked goes into P. In the First Class look that is a frame above the artwork.
  local P = f
  if fcui then
    P = CreateFrame("Frame", nil, f); P:SetAllPoints(f); P:SetFrameLevel(fcui.level)
  end
  -- colours inside the texts
  local CHEAD, CGOLD, CGREEN, CGRAY, CGRAY2 = "|cffffd100", "|cffffd100", "|cff40ff40", "|cff999999", "|cffaaaaaa"
  if fcui then CHEAD, CGOLD, CGREEN, CGRAY, CGRAY2 = "|cff6fe6f0", "|cffffc46b", "|cff5ee08a", "|cffb9a6d8", "|cffb9a6d8" end

  f.ApplyAlpha = function()
    local a = math.max(0.2, math.min(1, cfg.alpha or 1))
    if fcui then fcui.SetAlpha(a) return end
    if TH then TH.SetAlpha(f, a) return end
    f.bg:SetAlpha(a)
    f:SetBackdropBorderColor(1, 1, 1, math.max(a, 0.35))
  end
  f.ApplyAlpha()

  if fcui then
    FC.Close(f, fcui.level + 2)                    -- the title is part of the picture
  else
    local title = f:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
    title:SetPoint("TOP", 0, -16); title:SetText("Dungeon Upgrades")
    if TH then TH.Title(title) end
    if TH then TH.CloseButton(f) else CreateFrame("Button", nil, f, "UIPanelCloseButton"):SetPoint("TOPRIGHT", -6, -6) end
  end
  local function FitBtn(b, minW)
    if fcui then FC.Fit(b, minW)
    elseif MageSuite and MageSuite.Theme then MageSuite.Theme.Fit(b, minW)
    else b:SetWidth(math.max(minW or 0, math.ceil(b:GetTextWidth()) + 22)) end
  end

  local function Btn(text, w, x, y, fn)
    local b = CreateFrame("Button", nil, P, "UIPanelButtonTemplate")
    b:SetHeight(fcui and 26 or 22); b:SetPoint("TOPLEFT", x, y); b:SetText(text); b:SetScript("OnClick", fn)
    if fcui then FC.Button(b, "secondary") elseif TH then TH.Button(b) end
    FitBtn(b, w)
    return b
  end
  local bx, by = 20, -40
  if fcui then bx, by = FM.panel.x + 14, -FM.tools end
  local itemsBtn = Btn("By slot", 70, bx, by, function() tab = "items"; offset = 0; displayDirty = true; f.Refresh() end)
  local dunBtn = Btn("Dungeons", 70, bx + 95, by, function() tab = "dungeons"; offset = 0; displayDirty = true; f.Refresh() end)
  local sortBtn = Btn("Sort", 120, bx + 190, by, function() sortMode = sortMode % 3 + 1; offset = 0; displayDirty = true; f.Refresh() end)
  dunBtn:ClearAllPoints(); dunBtn:SetPoint("LEFT", itemsBtn, "RIGHT", 6, 0)
  sortBtn:ClearAllPoints(); sortBtn:SetPoint("LEFT", dunBtn, "RIGHT", 6, 0)
  local expBtn = Btn("Expand all", 90, fcui and 450 or 445, by, function()
    local any = false
    for _, g in ipairs(GROUP_ORDER) do if expanded[g] then any = true end end
    for _, g in ipairs(GROUP_ORDER) do expanded[g] = not any end
    displayDirty = true
    f.Refresh()
  end)

  -- window opacity: [-] 80% [+]
  local opVal
  local function SetOpacity(v)
    cfg.alpha = math.max(0.2, math.min(1, math.floor(v * 100 + 0.5) / 100))
    f.ApplyAlpha(); opVal:SetText(("%d%%"):format(cfg.alpha * 100 + 0.5))
  end
  if fcui then
    local st = FC.NewStepper(P, 62, 154)
    st:SetPoint("TOPRIGHT", P, "TOPLEFT", FM.panel.x + FM.panel.w - 14, by - 1)
    st.lbl:SetText("Opacity"); FC.Font(st.lbl, 12); st.lbl:SetTextColor(FC.muted[1], FC.muted[2], FC.muted[3])
    st.minus:SetScript("OnClick", function() SetOpacity((cfg.alpha or 1) - 0.1) end)
    st.plus:SetScript("OnClick", function() SetOpacity((cfg.alpha or 1) + 0.1) end)
    opVal = st.val
  else
    local opLbl = f:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
    opLbl:SetPoint("TOPLEFT", 575, -45); opLbl:SetText("Opacity")
    opVal = f:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    Btn("-", 24, 635, -40, function() SetOpacity((cfg.alpha or 1) - 0.1) end)
    opVal:SetPoint("TOPLEFT", 664, -45); opVal:SetWidth(40)
    Btn("+", 24, 705, -40, function() SetOpacity((cfg.alpha or 1) + 0.1) end)
  end
  f.opVal = opVal

  f.status = P:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  if fcui then
    f.status:SetPoint("TOPLEFT", P, "TOPLEFT", FM.panel.x + 14, -FM.status)
    f.status:SetWidth(FM.rows.w - 4)
    FC.Font(f.status, 11); f.status:SetTextColor(FC.muted[1], FC.muted[2], FC.muted[3])
  else
    f.status:SetPoint("TOPLEFT", 24, -68)
    f.status:SetWidth(W_WIN - 50)
  end
  f.status:SetJustifyH("LEFT")

  -- column headers
  local heads = {}
  local function Head(key, x, w)
    local h = P:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
    if fcui then
      h:SetPoint("TOPLEFT", P, "TOPLEFT", FM.rows.x + x, -FM.heads)
      FC.Font(h, 10); h:SetTextColor(FC.cyan[1], FC.cyan[2], FC.cyan[3])
    else
      h:SetPoint("TOPLEFT", 22 + x, -86)
    end
    h:SetWidth(w); h:SetJustifyH("LEFT")
    heads[key] = h
  end
  Head("name", COLS.name, 250); Head("c2", COLS.c2, 45); Head("c3", COLS.c3, 65)
  Head("src", COLS.src, fcui and (COLS.chance - COLS.src - 6) or 300); Head("chance", COLS.chance, 110)
  if not fcui then
    local line = f:CreateTexture(nil, "ARTWORK")
    line:SetColorTexture(1, 0.82, 0, 0.4); line:SetHeight(1)
    line:SetPoint("TOPLEFT", 22, -100); line:SetPoint("TOPRIGHT", -24, -100)
  end

  local rowX, rowY, rowW = 22, 102, W_WIN - 46
  if fcui then rowX, rowY, rowW = FM.rows.x, FM.rows.y, FM.rows.w end
  f.rows = {}
  for i = 1, ROWS do
    local r = CreateFrame("Button", nil, P)
    r:SetSize(rowW, ROW_H); r:SetPoint("TOPLEFT", rowX, -rowY - (i - 1) * ROW_H)
    r.bg = r:CreateTexture(nil, "BACKGROUND"); r.bg:SetAllPoints()
    if fcui then FC.Grad(r.bg, "HORIZONTAL", FC.pink, 0.32, FC.pink, 0.03)      -- group heads: a pink fade
    else r.bg:SetColorTexture(1, 0.82, 0, 0.12) end
    r.bg:Hide()
    if fcui then                                                                  -- every second line a little lighter
      r.zebra = r:CreateTexture(nil, "BACKGROUND", nil, -7); r.zebra:SetAllPoints(); r.zebra:SetColorTexture(1, 1, 1, 0.04)
      r.zebra:Hide()
      r.iconRing = r:CreateTexture(nil, "ARTWORK", nil, -1); r.iconRing:SetColorTexture(1, 1, 1, 0.22); r.iconRing:Hide()
    end
    r.icon = r:CreateTexture(nil, "ARTWORK"); r.icon:SetSize(ROW_H - 4, ROW_H - 4); r.icon:SetPoint("LEFT", COLS.icon, 0)
    if fcui then
      r.iconRing:SetPoint("TOPLEFT", r.icon, "TOPLEFT", -1, 1); r.iconRing:SetPoint("BOTTOMRIGHT", r.icon, "BOTTOMRIGHT", 1, -1)
    end
    local function FS(x, w, justify)
      local t = r:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
      t:SetPoint("LEFT", x, 0); t:SetWidth(w); t:SetJustifyH(justify or "LEFT"); t:SetWordWrap(false)
      if fcui then FC.Font(t, 12); t:SetTextColor(FC.txt[1], FC.txt[2], FC.txt[3]) end
      return t
    end
    r.name = FS(COLS.name, 255)
    r.c2 = FS(COLS.c2, 45)
    r.c3 = FS(COLS.c3, 65)
    r.src = FS(COLS.src, fcui and (COLS.chance - COLS.src - 6) or 300)
    r.chance = FS(COLS.chance, 110)
    local hl = r:CreateTexture(nil, "HIGHLIGHT"); hl:SetAllPoints()
    if fcui then hl:SetColorTexture(FC.cyan[1], FC.cyan[2], FC.cyan[3], 0.12) else hl:SetColorTexture(1, 1, 1, 0.08) end
    r:SetScript("OnEnter", function(self)
      if self.link then GameTooltip:SetOwner(self, "ANCHOR_RIGHT"); GameTooltip:SetHyperlink(self.link); GameTooltip:Show() end
    end)
    r:SetScript("OnLeave", function() GameTooltip:Hide() end)
    r:SetScript("OnClick", function(self)
      if self.group then expanded[self.group] = not expanded[self.group]; displayDirty = true; f.Refresh()
      elseif self.link and IsModifiedClick("CHATLINK") then ChatEdit_InsertLink(self.link) end
    end)
    f.rows[i] = r
  end

  f:EnableMouseWheel(true)
  f:SetScript("OnMouseWheel", function(_, delta)
    local total = #BuildDisplay()
    offset = math.max(0, math.min(math.max(total - ROWS, 0), offset - delta * 3))
    f.Refresh()
  end)

  local function Set(r, name, c2, c3, src, chance)
    r.name:SetText(name or ""); r.c2:SetText(c2 or ""); r.c3:SetText(c3 or ""); r.src:SetText(src or ""); r.chance:SetText(chance or "")
  end
  local function Kind(b, k) if b.fcKind ~= k then b.fcKind = k; FC.Button(b, k) end end       -- (First Class buttons)
  local function Cap(t) return fcui and string.upper(t) or t end                                  -- column titles: capitals in the First Class look
  local function Icon(r, tex)
    r.icon:SetTexture(tex); r.icon:Show()
    if r.iconRing then r.iconRing:Show() end
  end

  f.Refresh = function()
    if not f:IsShown() then return end
    if TH then TH.Touch(f) end
    if fcui then
      Kind(itemsBtn, tab == "items" and "primary" or "secondary"); Kind(dunBtn, tab == "dungeons" and "primary" or "secondary")
    else
      itemsBtn:SetEnabled(tab ~= "items"); dunBtn:SetEnabled(tab ~= "dungeons")
    end
    f.opVal:SetText(("%d%%"):format((cfg.alpha or 1) * 100 + 0.5))
    expBtn:SetShown(tab == "items")
    local list = BuildDisplay()
    sortBtn:SetText("Sort: " .. (tab == "items" and SORTS_ITEMS or SORTS_DUNS)[sortMode]); FitBtn(sortBtn, 120)
    if tab == "items" then
      heads.name:SetText(Cap("Item")); heads.c2:SetText(Cap("iLvl")); heads.c3:SetText(Cap("Upgrade")); heads.src:SetText(Cap("Dropped by")); heads.chance:SetText(Cap("Chance / runs"))
    else
      heads.name:SetText(Cap("Dungeon")); heads.c2:SetText(Cap("Level")); heads.c3:SetText(Cap("Upgrades")); heads.src:SetText(Cap("Best item")); heads.chance:SetText(Cap("Value per run"))
    end
    f.status:SetText(("%d %s  |  you: level %d  |  click a slot to show all, shift-click an item to link it, wheel scrolls%s%s"):format(
      tab == "items" and #results.items or #results.dungeons, tab == "items" and "upgrades" or "dungeons", UnitLevel("player"),
      results.pending > 0 and ("  |  " .. results.pending .. " items still loading") or "",
      results.err and ("  |  ERROR: " .. results.err) or ""))
    offset = math.max(0, math.min(offset, math.max(#list - ROWS, 0)))
    if fcui then fcui.SetScroll(offset, #list, ROWS) end
    for i = 1, ROWS do
      local r, e = f.rows[i], list[i + offset]
      r.link, r.group = nil, nil
      r.bg:Hide(); r.icon:Hide()
      if r.iconRing then r.iconRing:Hide() end
      if r.zebra then r.zebra:SetShown(e ~= nil and e.kind ~= "head" and (i + offset) % 2 == 0) end
      if not e then r:Hide()
      else
        r:Show()
        if e.kind == "head" then
          r.group = e.group
          r.bg:Show()
          local more = e.total > e.shown and ("   " .. CGRAY .. "+" .. (e.total - e.shown) .. " more (click)|r")
                       or (expanded[e.group] and e.total > cfg.topPerSlot and "   " .. CGRAY .. "(click to collapse)|r" or "")
          Set(r, CHEAD .. e.group .. "|r  " .. CGRAY2 .. "(" .. e.total .. ")|r" .. (more or ""))
        elseif e.kind == "item" then
          local d = e.row
          r.link = d.link
          local tex = C_Item and C_Item.GetItemIconByID and C_Item.GetItemIconByID(d.itemID)
          if tex then Icon(r, tex) end
          Set(r, d.link or "?", tostring(d.ilvl or ""),
              (CGREEN .. "+%.0f%%|r%s"):format(d.pct, d.empty and (" " .. CGRAY2 .. "(new)|r") or ""),
              (CGOLD .. "%s|r - %s%s"):format(d.inst, d.boss, d.rare and " |cffff8040(rare)|r" or ""),
              ("%d%%  (~%d runs)"):format(math.floor(d.p * 100 + 0.5), d.runs))
        else
          local d = e.d
          r.link = d.best.link
          local tex = C_Item and C_Item.GetItemIconByID and C_Item.GetItemIconByID(d.best.itemID)
          if tex then Icon(r, tex) end
          Set(r, CGOLD .. d.inst .. "|r", ("%d-%d"):format(d.min or 0, d.max or 0),
              ("%d / %d"):format(d.n, d.bosses),
              (d.best.link or "?") .. (" " .. CGREEN .. "+%.0f%%|r"):format(d.best.pct),
              ("%.0f"):format(d.value))
        end
      end
    end
  end
  f:SetScript("OnShow", function() StartLoader(); if needsCompute then Compute() end; f.Refresh() end)
  return f
end

local function BuildUI()
  local FC = MageSuite and MageSuite.FirstClass
  if FC and FC.Active and FC.Active() and FC.BuildDU then
    local ok, res = pcall(BuildWindow, true)
    if ok and res then return res end
    say("the First Class look could not be built (" .. tostring(res) .. "). Using the Miami look.")
    ROWS, ROW_H, W_WIN = 19, 22, 860                                -- back to the classic sizes
    COLS = { icon = 6, name = 30, c2 = 290, c3 = 340, src = 410, chance = 720 }
    if DungeonUpgradesFrame then DungeonUpgradesFrame:Hide() end   -- (the half built window stays hidden behind)
  end
  return BuildWindow(false)
end

---------------------------------------------------------------- minimap button
local function atan2(y, x)
  if x > 0 then return math.atan(y / x)
  elseif x < 0 then return math.atan(y / x) + (y >= 0 and math.pi or -math.pi)
  else return y > 0 and math.pi / 2 or (y < 0 and -math.pi / 2 or 0) end
end

local function BuildMinimapButton()
  local b = CreateFrame("Button", "DungeonUpgradesMinimapButton", Minimap)
  b:SetSize(31, 31); b:SetFrameStrata("MEDIUM"); b:SetFrameLevel(8)
  b:RegisterForClicks("LeftButtonUp", "RightButtonUp"); b:RegisterForDrag("LeftButton")
  b:SetHighlightTexture("Interface\\Minimap\\UI-Minimap-ZoomButton-Highlight")
  local icon = b:CreateTexture(nil, "ARTWORK")
  icon:SetTexture("Interface\\Icons\\INV_Misc_Spyglass_03"); icon:SetSize(20, 20); icon:SetPoint("CENTER", 0, 1)
  local border = b:CreateTexture(nil, "OVERLAY")
  border:SetTexture("Interface\\Minimap\\MiniMap-TrackingBorder"); border:SetSize(53, 53); border:SetPoint("TOPLEFT")

  local function Place()
    local angle = DungeonUpgradesDB.minimap.angle or 3.6
    local r = (Minimap:GetWidth() / 2) + 4
    b:ClearAllPoints()
    b:SetPoint("CENTER", Minimap, "CENTER", math.cos(angle) * r, math.sin(angle) * r)
  end
  b:SetScript("OnDragStart", function(self)
    self:SetScript("OnUpdate", function()
      local mx, my = Minimap:GetCenter()
      local cx, cy = GetCursorPosition()
      local sc = Minimap:GetEffectiveScale()
      DungeonUpgradesDB.minimap.angle = atan2(cy / sc - my, cx / sc - mx)
      Place()
    end)
  end)
  b:SetScript("OnDragStop", function(self) self:SetScript("OnUpdate", nil) end)
  b:SetScript("OnClick", function()
    if ui then if ui:IsShown() then ui:Hide() else ui:Show() end end
  end)
  b:SetScript("OnEnter", function(self)
    GameTooltip:SetOwner(self, "ANCHOR_LEFT")
    GameTooltip:SetText("Dungeon Upgrades", 1, 0.82, 0)
    GameTooltip:AddLine("Click: open / close", 1, 1, 1)
    GameTooltip:AddLine("Drag: move this button", 0.7, 0.7, 0.7)
    GameTooltip:Show()
  end)
  b:SetScript("OnLeave", GameTooltip_Hide)
  Place()
  b:SetShown(not DungeonUpgradesDB.minimap.hide)
  return b
end

---------------------------------------------------------------- Addon Suite 3000 integration
local function RegisterWithSuite()
  if not MageSuite then return false end
  local function changed() Compute(); if ui then ui.Refresh() end end
  local function pctStepper(label, key, mn, mx, step, tip)
    return { type = "stepper", label = label, min = mn, max = mx, step = step, tip = tip, fmt = "%d%%",
             get = function() return math.floor(cfg[key] * 100 + 0.5) end,
             set = function(v) cfg[key] = v / 100; changed() end }
  end
  MageSuite.Register("DungeonUpgrades", {
    title = "Dungeon Upgrades", shortTitle = "Dungeon Upgrades",
    icon = "Interface\\Icons\\INV_Misc_Spyglass_03", version = (function() local f = (C_AddOns and C_AddOns.GetAddOnMetadata) or _G.GetAddOnMetadata; return f and f("DungeonUpgrades", "Version") or nil end)(),
    notes = "Scores every dungeon drop against the gear you wear, groups the upgrades by slot and ranks the dungeons by how much you can expect per run.",
    open = function() if ui then ui:Show() end end,
    commands = { "/du  - open the window", "/du debug  - diagnostics", "/du weights  - list stat weights" },
    options = {
      { type = "header", label = "What you can wear" },
      { type = "choice", label = "Armor type", values = { "auto", "cloth", "leather", "mail", "plate", "all" },
        tip = "auto = the type your class wears (mage: cloth)", get = function() return cfg.armor end,
        set = function(v) cfg.armor = v; changed() end },
      { type = "choice", label = "Weapons", values = { "caster", "all" },
        tip = "caster = dagger, 1h sword, staff, wand", get = function() return cfg.weapons end,
        set = function(v) cfg.weapons = v; changed() end },
      { type = "toggle", label = "Include raids", get = function() return cfg.includeRaids end,
        set = function(v) cfg.includeRaids = v; changed(); StartLoader() end },
      { type = "stepper", label = "Show items N levels above me", min = 0, max = 10, step = 1,
        get = function() return cfg.levelBuffer end, set = function(v) cfg.levelBuffer = v; changed(); StartLoader() end },
      { type = "stepper", label = "Ignore upgrades smaller than", min = 0, max = 25, step = 1, fmt = "%d%%",
        get = function() return cfg.minUpgradePct end, set = function(v) cfg.minUpgradePct = v; changed() end },
      { type = "header", label = "Drop chance estimate" },
      { type = "stepper", label = "Assumed drops per boss", min = 1, max = 5, step = 1,
        get = function() return cfg.dropsPerBoss end, set = function(v) cfg.dropsPerBoss = v; changed() end },
      pctStepper("Chance for a trash drop per run", "trashChance", 5, 60, 5),
      pctStepper("Chance multiplier for rare bosses", "rareFactor", 25, 100, 25),
      { type = "header", label = "Display" },
      { type = "stepper", label = "Window opacity", min = 20, max = 100, step = 10, fmt = "%d%%",
        tip = "Background transparency of the Dungeon Upgrades window",
        get = function() return math.floor((cfg.alpha or 1) * 100 + 0.5) end,
        set = function(v) cfg.alpha = v / 100; if ui then ui.ApplyAlpha(); ui.Refresh() end end },
      { type = "stepper", label = "Items shown per slot", min = 3, max = 20, step = 1,
        get = function() return cfg.topPerSlot end, set = function(v) cfg.topPerSlot = v; changed() end },
      { type = "header", label = "Stat weights" },
      { type = "text", label = "Change one with /du weight ITEM_MOD_xxx 1.0 (for example ITEM_MOD_SPELL_POWER_SHORT)." },
      { type = "button", label = "Print weights to chat", func = function()
          for k, v in pairs(cfg.weights) do say(k .. " = " .. v) end end },
    },
  })
  return true
end

---------------------------------------------------------------- events
local ev = CreateFrame("Frame")
ev:RegisterEvent("PLAYER_LOGIN")
ev:RegisterEvent("GET_ITEM_INFO_RECEIVED")
ev:RegisterEvent("PLAYER_EQUIPMENT_CHANGED")
ev:RegisterEvent("PLAYER_LEVEL_UP")
local dirty = false
local function Later()
  needsCompute = true                      -- hidden window: just remember, no work now
  if dirty or not (ui and ui:IsShown()) then return end
  dirty = true
  C_Timer.After(0.8, function()
    dirty = false
    if ui and ui:IsShown() then Compute(); ui.Refresh() end
  end)
end
ev:SetScript("OnEvent", function(_, e)
  if e == "PLAYER_LOGIN" then
    DungeonUpgradesDB = DungeonUpgradesDB or {}
    DungeonUpgradesDB.cfg = DungeonUpgradesDB.cfg or {}
    Merge(DungeonUpgradesDB.cfg, DEFAULTS)
    cfg = DungeonUpgradesDB.cfg
    DungeonUpgradesDB.minimap = DungeonUpgradesDB.minimap or { angle = 3.6 }
    ui = BuildUI()
    suiteMode = RegisterWithSuite()
    if not suiteMode then mmButton = BuildMinimapButton() end
    C_Timer.After(3, StartLoader)
  else
    Later()
  end
end)

---------------------------------------------------------------- slash
SLASH_DUNGEONUPGRADES1 = "/du"
SlashCmdList["DUNGEONUPGRADES"] = function(msg)
  local cmd, a, b = (msg or ""):match("^(%S*)%s*(%S*)%s*(%S*)")
  cmd = cmd:lower()
  if cmd == "minimap" and suiteMode then
    say("the Addon Suite 3000 minimap button replaces this one: /suite minimap")
  elseif cmd == "minimap" then
    local m = DungeonUpgradesDB.minimap
    m.hide = not m.hide
    if mmButton then mmButton:SetShown(not m.hide) end
    say("minimap button " .. (m.hide and "hidden" or "shown"))
  elseif cmd == "debug" then
    local D = DungeonUpgrades_Data
    say("data: " .. (D and (#D .. " dungeons") or "NOT LOADED"))
    say("GetItemInfo=" .. tostring(GetItemInfo ~= nil) .. "  GetItemStats=" .. tostring(GetItemStats ~= nil)
        .. "  C_Item.GetItemStats=" .. tostring(C_Item and C_Item.GetItemStats ~= nil))
    local id = D and D[1] and D[1].b[1] and D[1].b[1].l[1]
    if id then
      local name, link, _, ilvl, req, _, _, _, loc = GetItemInfo(id)
      say(("test item %s: name=%s ilvl=%s req=%s loc=%s"):format(id, tostring(name), tostring(ilvl), tostring(req), tostring(loc)))
      if link then
        local ok, st = pcall(GetItemStats, link)
        local n = 0
        if ok and type(st) == "table" then for k, v in pairs(st) do n = n + 1; say("  stat " .. k .. " = " .. tostring(v)) end end
        say("stats call ok=" .. tostring(ok) .. " entries=" .. n)
      end
    end
    Compute()
    say(("items=%d dungeons=%d pending=%d err=%s"):format(#results.items, #results.dungeons, results.pending, tostring(results.err)))
    for k, v in pairs(results.why or {}) do say("  rejected " .. k .. ": " .. v) end
    local sl = {}
    for slot = 1, 18 do
      local l = GetInventoryItemLink("player", slot)
      if l then sl[#sl + 1] = slot .. "=" .. string.format("%.1f", StatScore(l) or -1) end
    end
    say("your slot scores: " .. table.concat(sl, " "))
    local cname, cfile = UnitClass("player")
    say(("class: %s (%s)  armor type allowed (1=cloth..4=plate, nil=all): %s  weapons: %s"):format(tostring(cname), tostring(cfile), tostring(ArmorType()), tostring(cfg.weapons)))
    local counts = {}
    for _, row in ipairs(results.items) do
      local _, _, _, _, _, cid, sid = C_Item.GetItemInfoInstant(row.itemID)
      local k = (cid == 4 and ("armor sub " .. tostring(sid))) or (cid == 2 and "weapon") or tostring(cid)
      counts[k] = (counts[k] or 0) + 1
    end
    for k, v in pairs(counts) do say("  shown: " .. k .. " x" .. v) end
  elseif cmd == "weights" then
    for k, v in pairs(cfg.weights) do say(k .. " = " .. v) end
  elseif cmd == "weight" and a ~= "" and tonumber(b) then
    cfg.weights[a:upper()] = tonumber(b); WVER = WVER + 1; say(a:upper() .. " = " .. b); Compute(); ui.Refresh()
  elseif cmd == "set" and a ~= "" then
    local key = ({ drops = "dropsPerBoss", pct = "minUpgradePct", buffer = "levelBuffer", trash = "trashChance",
                   rare = "rareFactor", raids = "includeRaids", armor = "armor", weapons = "weapons", top = "topPerSlot", opacity = "alpha" })[a:lower()]
    if not key then say("keys: drops, pct, buffer, trash, rare, raids, armor, weapons, top, opacity (0.2-1.0)") return end
    if key == "includeRaids" then cfg[key] = (b == "on" or b == "1" or b == "true")
    elseif key == "armor" or key == "weapons" then cfg[key] = (b ~= "" and b:lower()) or cfg[key]
    else cfg[key] = tonumber(b) or cfg[key] end
    if key == "alpha" then cfg.alpha = math.max(0.2, math.min(1, cfg.alpha)); if ui then ui.ApplyAlpha() end end
    say(key .. " = " .. tostring(cfg[key]))
    Compute(); ui.Refresh()
  elseif cmd == "help" then
    say("/du  - open window       /du minimap  - show/hide the minimap button")
    say("/du weights | /du weight ITEM_MOD_xxx 1.0  - stat weights")
    say("/du set drops 2 | pct 3 | buffer 0 | trash 0.15 | rare 0.5 | raids on|off")
    say("/du set armor auto|cloth|leather|mail|plate|all    /du set weapons caster|all    /du set opacity 0.7")
  else
    if ui:IsShown() then ui:Hide() else ui:Show() end
  end
end
