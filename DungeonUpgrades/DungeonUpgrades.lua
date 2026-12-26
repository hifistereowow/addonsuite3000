-- DungeonUpgrades 2.0
-- Loot tables come from DungeonUpgradesData.lua (extracted from the Dungeon Master addon), because
-- WoW Forever's Encounter Journal is empty. Every item is scored against what you currently wear
-- (stat weights below / /du weight). /du opens the window: "By slot", "Dungeons" and "Top 5" tabs.
-- Top 5 = your five best dungeons; click one for its bosses in priority order, click a boss for its items.
--
-- Drop chance is an ESTIMATE: dropsPerBoss / (number of items on that boss' table).
-- Nothing here touches combat or protected functions.

local PREFIX = "|cff69ccf0DungeonUpgrades|r: "
local function say(m) print(PREFIX .. tostring(m)) end

-- Escape closes the window through its own key handler. Nothing is written into the game's own tables (UISpecialFrames is
-- shared with the stock UI, and a write from an addon marks it as tainted).
local function CloseOnEscape(f)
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

local GetItemInfo = (C_Item and C_Item.GetItemInfo) or GetItemInfo
local GetItemStats = (C_Item and C_Item.GetItemStats) or GetItemStats
local IsUsable = (C_Item and C_Item.IsUsableItem) or IsUsableItem

local DEFAULTS = {
  enabled = true,       -- the ON/OFF switch on the addon's page (/du on|off): off = no window, no background loading
  dropsPerBoss = 2,     -- how many loot items you assume a boss drops
  minUpgradePct = 3,    -- ignore upgrades smaller than this % of the equipped piece
  levelBuffer = 0,      -- also show items that need up to N levels above you
  alpha = 1.0,          -- window background opacity (0.2 - 1.0)
  topPerSlot = 5,       -- items shown per slot before you expand it
  trashChance = 0.15,   -- assumed chance per full run for a given trash drop
  rareFactor = 0.5,     -- rare-spawn bosses: chance multiplier (they may not be up)
  includeRaids = false,
  top5 = true,          -- show the "Top 5" tab (dungeons -> bosses -> items)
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

---------------------------------------------------------------- sides of the big instances
-- Dire Maul, Stratholme and Maraudon are really several dungeons in one. The loot data lists their bosses all together, so every
-- boss is tagged here with the part it is in. short = shown in the lists, full = the in-game name of that part.
local SIDES = {
  ["Dire Maul"] = {
    { short = "East",  full = "Warpwood Quarter", "Pusillin", "Zevrim Thornhoof", "Hydrospawn", "Lethtendris", "Alzzin the Wildshaper", "Isalien" },
    { short = "West",  full = "Capital Gardens",  "Tendris Warpwood", "Illyanna Ravenoak", "Magister Kalendris", "Tsu'zee", "Immol'thar",
                                                  "Lord Hel'nurath", "Prince Tortheldrin" },
    { short = "North", full = "Gordok Commons",   "Guard Mol'dar", "Stomper Kreeg", "Guard Fengus", "Guard Slip'kik", "Captain Kromcrush",
                                                  "Cho'Rush the Observer", "King Gordok" },
  },
  ["Stratholme"] = {
    { short = "Live",   full = "Main Gate side",        "Skul", "Hearthsinger Forresten", "The Unforgiven", "Timmy the Cruel", "Malor the Zealous",
                        "Crimson Hammersmith", "Cannon Master Willey", "Archivist Galford", "Balnazzar", "Jarien and Sothos",
                        "Postmaster Malown", "Ezra Grimm" },
    { short = "Undead", full = "Service Entrance side", "Nerub'enkan", "Stonespine", "Baroness Anastari", "Black Guard Swordsmith",
                        "Maleki the Pallid", "Magistrate Barthilas", "Ramstein the Gorger", "Baron Rivendare" },
  },
  ["Maraudon"] = {
    { short = "Purple",       full = "Wicked Grotto",    "Tinkerer Gizlock", "Lord Vyletongue" },
    { short = "Orange",       full = "Foulspore Cavern", "Noxxion", "Razorlash" },
    { short = "Poison Falls",                            "Celebras the Cursed", "Meshlok the Harvester" },
    { short = "Inner",        full = "Earth Song Falls", "Landslide", "Rotgrip", "Princess Theradras" },
  },
}
local SIDE_OF = {}                 -- SIDE_OF[instance][boss] = the side record above
for inst, list in pairs(SIDES) do
  local m = {}
  for _, s in ipairs(list) do for _, boss in ipairs(s) do m[boss] = s end end
  SIDE_OF[inst] = m
end

---------------------------------------------------------------- results
local results = { items = {}, dungeons = {}, pending = 0 }
local needsCompute, displayDirty = true, true

local function ByValue(a, b)      -- priority order: biggest expected gain first, then biggest single upgrade, then something stable
  if a.value ~= b.value then return a.value > b.value end
  if a.gain ~= nil and b.gain ~= nil and a.gain ~= b.gain then return a.gain > b.gain end
  return (a.itemID or 0) < (b.itemID or 0)
end

local function DoCompute()
  local DATA = DungeonUpgrades_Data
  if not DATA then results.err = "data file not loaded" return end
  plvlNow = UnitLevel("player")
  armorNow, armorSet = ArmorType(), true
  BuildEQ()
  local bestById = {}
  -- be = the boss (or the trash) the item drops from: { name, side, p, value, n, best, items }
  local function add(d, dd, be, itemID, rare)
    local ev, why = Evaluate(itemID)
    if ev == "pending" then
      results.pending = results.pending + 1
    elseif ev then
      local p = be.p
      local row = { itemID = itemID, group = GROUP_OF[ev.equipLoc] or "Other", link = ev.link, gain = ev.gain, pct = ev.pct,
                    slot = ev.slotName, ilvl = ev.ilvl, inst = d.name, boss = be.name, side = be.side and be.side.short, p = p,
                    runs = math.ceil(1 / p), value = ev.gain * p, empty = ev.empty, rare = rare, min = d.min }
      local cur = bestById[itemID]
      if not cur or row.p > cur.p then bestById[itemID] = row end
      if not dd.best or row.gain > dd.best.gain then dd.best = row end
      dd.value = dd.value + row.value
      dd.n = dd.n + 1
      be.items[#be.items + 1] = row
      be.value = be.value + row.value
      if not be.best or row.gain > be.best.gain then be.best = row end
    elseif why then
      results.why[why] = (results.why[why] or 0) + 1
    end
  end
  for _, d in ipairs(DATA) do
    if (not d.raid or cfg.includeRaids) and (d.min or 0) <= plvlNow + math.max(cfg.levelBuffer, 0) + 10 then
      local dd = { inst = d.name, value = 0, n = 0, bosses = #d.b, min = d.min, max = d.max, bossList = {} }
      local sideOf = SIDE_OF[d.name]
      local function finish(be)                     -- keep the boss for the Top 5 tab if it has upgrades; its items in priority order
        if #be.items == 0 then return end
        be.n = #be.items
        table.sort(be.items, ByValue)
        dd.bossList[#dd.bossList + 1] = be
      end
      for _, b in ipairs(d.b) do
        local pool = math.max(#(b.l or {}), 1)
        local p = math.min(1, cfg.dropsPerBoss / pool)
        if b.r then p = p * cfg.rareFactor end
        local be = { name = b.n, side = sideOf and sideOf[b.n], rare = b.r, p = p, value = 0, items = {} }
        for _, id in ipairs(b.l or {}) do add(d, dd, be, id, b.r) end
        finish(be)
      end
      if d.t and #d.t > 0 then
        local be = { name = "Trash", trash = true, p = math.min(1, cfg.trashChance), value = 0, items = {} }
        for _, id in ipairs(d.t) do add(d, dd, be, id, false) end
        finish(be)
      end
      if dd.n > 0 then
        dd.perBoss = dd.value / math.max(dd.bosses, 1)
        table.sort(dd.bossList, function(a, b)
          if (a.trash or false) ~= (b.trash or false) then return b.trash == true end    -- the trash is not a boss: it goes last
          if a.value ~= b.value then return a.value > b.value end
          return a.name < b.name
        end)
        if sideOf then                              -- which part of the instance gives the most (Dire Maul: East / West / North)
          dd.sides = {}
          for _, s in ipairs(SIDES[d.name]) do
            local v, n = 0, 0
            for _, be in ipairs(dd.bossList) do if be.side == s then v = v + be.value; n = n + 1 end end
            if n > 0 then dd.sides[#dd.sides + 1] = { side = s, value = v, n = n } end
          end
          table.sort(dd.sides, function(a, b) return a.value > b.value end)
        end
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
  if loader.running or not D or (cfg and cfg.enabled == false) then return end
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
    if cfg.enabled == false then ticker:Cancel(); loader.running = false return end         -- switched off while it was loading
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
local tab, sortMode, offset = "items", 1, 0        -- tab: "items" (By slot) | "dungeons" | "top5"
local expanded = {}
local SORTS_ITEMS = { "Value (gain x chance)", "Biggest upgrade", "Easiest to get" }
local SORTS_DUNS = { "Value per run", "Best single item", "Value per boss" }
-- Top 5 tab: level 1 = the best dungeons, 2 = the bosses of one dungeon, 3 = the items of one boss. dun / boss hold NAMES (not tables), so the
-- open page survives a recalculation. off[level] = scroll position to return to.
local t5 = { level = 1, dun = nil, boss = nil, off = {} }

local function ItemSorter()
  if sortMode == 1 then return function(a, b) return a.value > b.value end
  elseif sortMode == 2 then return function(a, b) return a.gain > b.gain end
  else return function(a, b) if a.p ~= b.p then return a.p > b.p end return a.gain > b.gain end end
end

-- the dungeons in the order of the chosen sort (same order on the Dungeons tab and in the Top 5)
local function SortedDungeons()
  local copy = {}
  for i, d in ipairs(results.dungeons) do copy[i] = d end
  local key = (sortMode == 3 and function(d) return d.perBoss end) or (sortMode == 2 and function(d) return d.best.gain end)
              or function(d) return d.value end
  table.sort(copy, function(a, b)
    local x, y = key(a), key(b)
    if x ~= y then return x > y end
    return a.inst < b.inst
  end)
  return copy
end

-- the open dungeon / boss of the Top 5 tab. Falls back to a higher level when it is not there any more (new equipment, other filters).
local function T5Resolve()
  local dd, be
  if t5.dun then
    for _, d in ipairs(results.dungeons) do if d.inst == t5.dun then dd = d break end end
  end
  if not dd then t5.level, t5.dun, t5.boss = 1, nil, nil return nil, nil end
  if t5.boss then
    for _, b in ipairs(dd.bossList) do if b.name == t5.boss then be = b break end end
  end
  if t5.level == 3 and not be then t5.level, t5.boss = 2, nil end
  return dd, be
end

local displayList
local function BuildDisplay()
  if not displayDirty and displayList then return displayList end
  local list = {}
  if tab == "top5" then
    local dd, be = T5Resolve()
    if t5.level == 1 then
      local copy = SortedDungeons()
      local shown, top = math.min(5, #copy), 0
      for i = 1, shown do top = math.max(top, copy[i].value) end
      for i = 1, shown do                                         -- every dungeon takes two lines: its numbers, then its best bosses
        local ent = { kind = "dun", d = copy[i], rank = i, drill = true, shade = i % 2 == 0, frac = top > 0 and copy[i].value / top or 0 }
        list[#list + 1] = ent
        list[#list + 1] = { kind = "duninfo", d = copy[i], drill = true, target = ent, shade = i % 2 == 0 }
      end
      if shown == 0 then list[1] = { kind = "msg", text = "No upgrades found yet. Items are still loading, or nothing in the dungeons beats what you wear." } end
    elseif t5.level == 2 then
      local top = 0
      for _, b in ipairs(dd.bossList) do if not b.trash then top = math.max(top, b.value) end end
      local rank = 0
      for _, b in ipairs(dd.bossList) do
        if not b.trash then rank = rank + 1 end                -- (the trash line at the end gets no number)
        list[#list + 1] = { kind = "boss", b = b, d = dd, rank = not b.trash and rank or nil, drill = true,
                            frac = top > 0 and math.min(1, b.value / top) or 0 }
      end
    else
      local top = be.items[1] and be.items[1].value or 0
      for i, row in ipairs(be.items) do
        list[#list + 1] = { kind = "item", row = row, rank = i, top = true, frac = top > 0 and row.value / top or 0 }
      end
    end
  elseif tab == "items" then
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
    for _, d in ipairs(SortedDungeons()) do list[#list + 1] = { kind = "dun", d = d } end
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
  CloseOnEscape(f)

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
  local PLATE = { 0.02, 0, 0.06, 0.88 }                      -- the dark base under the item lines of the First Class look

  f.ApplyAlpha = function()
    local a = math.max(0.2, math.min(1, cfg.alpha or 1))
    if fcui then
      fcui.SetAlpha(a)
      for _, r in ipairs(f.rows or {}) do if r.plate then r.plate:SetAlpha(a) end end      -- the dark base under the lines fades with the window
      return
    end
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
  -- Top 5: a click on its tab always shows the first page (the five dungeons)
  local top5Btn = Btn("Top 5", 60, bx + 190, by, function()
    tab = "top5"; t5.level, t5.dun, t5.boss, t5.off = 1, nil, nil, {}
    offset = 0; displayDirty = true; f.Refresh()
  end)
  local sortBtn = Btn("Sort", 120, bx + 260, by, function() sortMode = sortMode % 3 + 1; offset = 0; displayDirty = true; f.Refresh() end)
  local backBtn = Btn("< Back", 70, bx + 260, by, function() f.T5Back() end)
  local expBtn = Btn("Expand all", 90, bx + 400, by, function()
    local any = false
    for _, g in ipairs(GROUP_ORDER) do if expanded[g] then any = true end end
    for _, g in ipairs(GROUP_ORDER) do expanded[g] = not any end
    displayDirty = true
    f.Refresh()
  end)
  -- the buttons follow each other: By slot, Dungeons, [Top 5], then Sort (or Back inside the Top 5) and Expand all
  local function LayoutTools()
    dunBtn:ClearAllPoints(); dunBtn:SetPoint("LEFT", itemsBtn, "RIGHT", 6, 0)
    top5Btn:ClearAllPoints(); top5Btn:SetPoint("LEFT", dunBtn, "RIGHT", 6, 0)
    local last = cfg.top5 ~= false and top5Btn or dunBtn
    sortBtn:ClearAllPoints(); sortBtn:SetPoint("LEFT", last, "RIGHT", 6, 0)
    backBtn:ClearAllPoints(); backBtn:SetPoint("LEFT", last, "RIGHT", 6, 0)
    expBtn:ClearAllPoints(); expBtn:SetPoint("LEFT", sortBtn, "RIGHT", 6, 0)
  end
  LayoutTools()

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
    f.status:SetWidth(FM.rows.w - 4 - 110)                    -- (the Top 5 switch sits at the right end of this line)
    FC.Font(f.status, 11); f.status:SetTextColor(FC.muted[1], FC.muted[2], FC.muted[3])
  else
    f.status:SetPoint("TOPLEFT", 24, -68)
    f.status:SetWidth(W_WIN - 50 - 110)
  end
  f.status:SetJustifyH("LEFT"); f.status:SetWordWrap(false)

  -- on/off switch for the Top 5 tab. The same setting is in the Addon Suite 3000 options (Dungeon Upgrades > Display).
  local t5Check = CreateFrame("CheckButton", nil, P, "UICheckButtonTemplate")
  t5Check.lbl = P:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  t5Check.lbl:SetText("Top 5 tab")
  if fcui then
    FC.Toggle(t5Check)
    FC.Font(t5Check.lbl, 11); t5Check.lbl:SetTextColor(FC.muted[1], FC.muted[2], FC.muted[3])
    t5Check.lbl:ClearAllPoints(); t5Check.lbl:SetPoint("TOPRIGHT", P, "TOPLEFT", FM.panel.x + FM.panel.w - 14, -FM.status)
  else
    t5Check:SetSize(22, 22)
    t5Check.lbl:SetPoint("TOPRIGHT", P, "TOPLEFT", W_WIN - 26, -70)
  end
  t5Check:ClearAllPoints(); t5Check:SetPoint("RIGHT", t5Check.lbl, "LEFT", fcui and -10 or -4, 0)
  t5Check:SetScript("OnEnter", function(self)
    GameTooltip:SetOwner(self, "ANCHOR_TOP")
    GameTooltip:SetText("Top 5 tab", 1, 0.82, 0)
    GameTooltip:AddLine("Your five best dungeons. Click one for its bosses in priority order, click a boss for its items.", 1, 1, 1, true)
    GameTooltip:AddLine("Also in the Addon Suite 3000 options.", 0.7, 0.7, 0.7, true)
    GameTooltip:Show()
  end)
  t5Check:SetScript("OnLeave", function() GameTooltip:Hide() end)
  local function SyncTop5()                                  -- tab button, switch and button positions follow cfg.top5
    local on = cfg.top5 ~= false
    top5Btn:SetShown(on)
    t5Check:SetChecked(on)
    if t5Check.fcRefresh then t5Check.fcRefresh() end
    LayoutTools()
  end
  f.ApplyTop5 = function()
    SyncTop5()
    if cfg.top5 == false and tab == "top5" then tab = "items"; offset = 0 end
    displayDirty = true
    f.Refresh()
  end
  t5Check:SetScript("OnClick", function(self) cfg.top5 = self:GetChecked() and true or false; f.ApplyTop5() end)
  SyncTop5()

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
    if fcui then
      -- a dark base under every line that is not a group head: the blue and purple item names are hard to read on the violet glass
      -- (which turns pink toward the bottom of the list), and on this base they have the same contrast on every line
      r.plate = r:CreateTexture(nil, "BACKGROUND", nil, -8); r.plate:SetAllPoints()
      r.plate:SetColorTexture(PLATE[1], PLATE[2], PLATE[3], PLATE[4]); r.plate:Hide()
      r.zebra = r:CreateTexture(nil, "BACKGROUND", nil, -7); r.zebra:SetAllPoints(); r.zebra:SetColorTexture(1, 1, 1, 0.04)      -- every second line a little lighter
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
    -- Top 5 tab: a bar behind the line shows how much it is worth compared to the best line, and an arrow marks the lines you can open
    r.bar = r:CreateTexture(nil, "BACKGROUND", nil, -5)
    r.bar:SetPoint("TOPLEFT", 0, 0); r.bar:SetPoint("BOTTOMLEFT", 0, 0); r.bar:SetWidth(1)
    if fcui then FC.Grad(r.bar, "HORIZONTAL", FC.cyan, 0.13, FC.pink, 0.10) else r.bar:SetColorTexture(1, 0.82, 0, 0.16) end      -- (weak, so the names on it stay readable)
    r.bar:Hide()
    r.chev = r:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
    r.chev:SetPoint("RIGHT", -6, 0); r.chev:SetText(">")
    if fcui then FC.Font(r.chev, 13); r.chev:SetTextColor(FC.cyan[1], FC.cyan[2], FC.cyan[3]) else r.chev:SetTextColor(1, 0.82, 0) end
    r.chev:Hide()
    local hl = r:CreateTexture(nil, "HIGHLIGHT"); hl:SetAllPoints()
    if fcui then hl:SetColorTexture(FC.cyan[1], FC.cyan[2], FC.cyan[3], 0.12) else hl:SetColorTexture(1, 1, 1, 0.08) end
    r:SetScript("OnEnter", function(self)
      if self.link then GameTooltip:SetOwner(self, "ANCHOR_RIGHT"); GameTooltip:SetHyperlink(self.link); GameTooltip:Show() end
    end)
    r:SetScript("OnLeave", function() GameTooltip:Hide() end)
    r:RegisterForClicks("LeftButtonUp", "RightButtonUp")
    r:SetScript("OnClick", function(self, button)
      if button == "RightButton" then                                  -- right-click: one step back in the Top 5
        if tab == "top5" and t5.level > 1 then f.T5Back() end
        return
      end
      if self.group then expanded[self.group] = not expanded[self.group]; displayDirty = true; f.Refresh()
      elseif self.link and IsModifiedClick("CHATLINK") then ChatEdit_InsertLink(self.link)
      elseif self.drill then f.T5Open(self.drill) end
    end)
    f.rows[i] = r
  end
  f.ApplyAlpha()                                              -- (the plates of the rows follow the opacity from the start)

  -- a few lines of explanation under a short Top 5 list (the free space would stay empty otherwise)
  f.t5info = P:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  f.t5info:SetWidth(rowW - 28); f.t5info:SetJustifyH("LEFT"); f.t5info:SetJustifyV("TOP")
  if fcui then FC.Font(f.t5info, 11); f.t5info:SetTextColor(FC.muted[1], FC.muted[2], FC.muted[3]) else f.t5info:SetTextColor(0.7, 0.7, 0.7) end
  f.t5info:Hide()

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

  -- Top 5 tab: one step in (a dungeon opens its bosses, a boss opens its items) and one step back
  f.T5Open = function(e)
    t5.off[t5.level] = offset                                -- (so Back returns to the same scroll position)
    if e.kind == "dun" then t5.level, t5.dun, t5.boss = 2, e.d.inst, nil
    elseif e.kind == "boss" then t5.level, t5.boss = 3, e.b.name
    else return end
    offset = 0; displayDirty = true
    f.Refresh()
  end
  f.T5Back = function()
    if t5.level == 3 then t5.level, t5.boss = 2, nil
    elseif t5.level == 2 then t5.level, t5.dun, t5.boss = 1, nil, nil
    else return end
    offset = t5.off[t5.level] or 0; displayDirty = true
    f.Refresh()
  end
  f.Debug = function() return results, t5 end                -- read-only view of the numbers (used by the tests)

  -- the line above the columns on the Top 5 tab: where you are, what a click does, and for Dire Maul and co. which part is worth most
  local function Top5Status()
    if t5.level == 1 then
      local n = math.min(5, #results.dungeons)
      return ("Top %d dungeons by %s  |  you: level %d  |  click a dungeon to see its bosses, wheel scrolls"):format(
        n > 0 and n or 5, SORTS_DUNS[sortMode]:lower(), UnitLevel("player"))
    end
    local dd, be = T5Resolve()
    if not dd then return "" end
    if t5.level == 2 then
      local parts = {}                                       -- Dire Maul and co.: spell out what East / West / North mean
      for _, s in ipairs(dd.sides or {}) do
        parts[#parts + 1] = ("%s%s %.0f"):format(s.side.short, s.side.full and (" (" .. s.side.full .. ")") or "", s.value)
      end
      if #parts > 1 then
        return ("Top 5 > %s  |  value per part: %s"):format(dd.inst, table.concat(parts, ", "))
      end
      return ("Top 5 > %s  |  click a boss for its items, right-click goes back"):format(dd.inst)
    end
    local where = ""
    if be.side then where = " (" .. be.side.short .. (be.side.full and (", " .. be.side.full) or "") .. ")" end
    return ("Top 5 > %s > %s%s  |  items in priority order, shift-click links an item, right-click goes back"):format(
      dd.inst, be.trash and "Trash drops" or be.name, where)
  end
  local function Rank(e) return e.rank and (CGRAY2 .. e.rank .. ".|r ") or "" end

  local function Top5Info()
    if t5.level == 1 then
      return "How the list is ranked\n" ..
             "Value per run = for every item that beats what you wear: its upgrade x its drop chance, added up over one full run.\n" ..
             "The chances are estimates (drops per boss / items in the boss' loot table). You can change them in the Addon Suite 3000 options or with /du set.\n" ..
             "The bar behind a line compares it with the best line of the list. Dire Maul, Stratholme and Maraudon are several dungeons in one:\n" ..
             "\"best: ...\" names the part that gives the most."
    elseif t5.level == 2 then
      return "Chance = the odds that one particular item drops from the boss in a run. Value = upgrade x chance, added up for all its items.\n" ..
             "Bosses are sorted by value. Trash drops come last: they can drop in any pack, so there is no boss to aim for."
    end
    return "Chance and runs are estimates for one item of this boss. Shift-click an item to link it in chat."
  end

  f.Refresh = function()
    if not f:IsShown() then return end
    if TH then TH.Touch(f) end
    if tab == "top5" and cfg.top5 == false then tab = "items"; displayDirty = true end
    local list = BuildDisplay()                              -- (this also settles which Top 5 page is open)
    local inT5 = tab == "top5"
    local deep = inT5 and t5.level > 1
    if fcui then
      Kind(itemsBtn, tab == "items" and "primary" or "secondary"); Kind(dunBtn, tab == "dungeons" and "primary" or "secondary")
      Kind(top5Btn, inT5 and "primary" or "secondary")
    else
      itemsBtn:SetEnabled(tab ~= "items"); dunBtn:SetEnabled(tab ~= "dungeons"); top5Btn:SetEnabled(not inT5 or deep)
    end
    f.opVal:SetText(("%d%%"):format((cfg.alpha or 1) * 100 + 0.5))
    expBtn:SetShown(tab == "items")
    sortBtn:SetShown(not deep); backBtn:SetShown(deep)
    sortBtn:SetText("Sort: " .. (tab == "items" and SORTS_ITEMS or SORTS_DUNS)[sortMode]); FitBtn(sortBtn, 120)
    if tab == "items" or (inT5 and t5.level == 3) then
      heads.name:SetText(Cap("Item")); heads.c2:SetText(Cap("iLvl")); heads.c3:SetText(Cap("Upgrade"))
      heads.src:SetText(Cap(inT5 and "Slot" or "Dropped by")); heads.chance:SetText(Cap("Chance / runs"))
    elseif inT5 and t5.level == 2 then
      heads.name:SetText(Cap("Boss")); heads.c2:SetText(Cap("Items")); heads.c3:SetText(Cap("Chance")); heads.src:SetText(Cap("Best item")); heads.chance:SetText(Cap("Value per run"))
    else
      heads.name:SetText(Cap("Dungeon")); heads.c2:SetText(Cap("Level")); heads.c3:SetText(Cap("Upgrades")); heads.src:SetText(Cap("Best item")); heads.chance:SetText(Cap("Value per run"))
    end
    local tail = (results.pending > 0 and ("  |  " .. results.pending .. " items still loading") or "") ..
                 (results.err and ("  |  ERROR: " .. results.err) or "")
    if inT5 then
      f.status:SetText(Top5Status() .. tail)
    else
      f.status:SetText(("%d %s  |  you: level %d  |  click a slot to show all, shift-click an item to link it, wheel scrolls%s"):format(
        tab == "items" and #results.items or #results.dungeons, tab == "items" and "upgrades" or "dungeons", UnitLevel("player"), tail))
    end
    offset = math.max(0, math.min(offset, math.max(#list - ROWS, 0)))
    if fcui then fcui.SetScroll(offset, #list, ROWS) end
    if inT5 and #list <= ROWS - 4 then
      f.t5info:ClearAllPoints()
      f.t5info:SetPoint("TOPLEFT", P, "TOPLEFT", rowX + 8, -(rowY + math.max(#list, 1) * ROW_H + 16))
      f.t5info:SetText(Top5Info()); f.t5info:Show()
    else
      f.t5info:Hide()
    end
    for i = 1, ROWS do
      local r, e = f.rows[i], list[i + offset]
      r.link, r.group, r.drill = nil, nil, nil
      r.bg:Hide(); r.icon:Hide(); r.bar:Hide(); r.chev:Hide()
      r.name:SetWidth(COLS.c2 - COLS.name - 5)                  -- (only the second line of a Top 5 dungeon is wider)
      if r.iconRing then r.iconRing:Hide() end
      if r.plate then r.plate:SetShown(e ~= nil and e.kind ~= "head") end
      if r.zebra then
        local shade = e ~= nil and e.kind ~= "head" and (e.shade ~= nil and e.shade or (i + offset) % 2 == 0)
        r.zebra:SetShown(shade and true or false)
      end
      if not e then r:Hide()
      else
        r:Show()
        if e.kind == "head" then
          r.group = e.group
          r.bg:Show()
          local more = e.total > e.shown and ("   " .. CGRAY .. "+" .. (e.total - e.shown) .. " more (click)|r")
                       or (expanded[e.group] and e.total > cfg.topPerSlot and "   " .. CGRAY .. "(click to collapse)|r" or "")
          Set(r, CHEAD .. e.group .. "|r  " .. CGRAY2 .. "(" .. e.total .. ")|r" .. (more or ""))
        elseif e.kind == "msg" then
          Set(r, CGRAY2 .. e.text .. "|r")
          r.name:SetWidth(rowW - 40)
        elseif e.kind == "duninfo" then                          -- second line of a Top 5 dungeon: where to look first
          local parts = {}
          for _, b in ipairs(e.d.bossList) do
            if not b.trash and #parts < 3 then
              parts[#parts + 1] = ("%s%s%s|r %s%.0f|r"):format(CGRAY2, b.name, b.side and (" (" .. b.side.short .. ")") or "", CGREEN, b.value)
            end
          end
          Set(r, CGRAY .. "       Best bosses:|r  " ..
                 (#parts > 0 and table.concat(parts, CGRAY .. "   -   |r") or (CGRAY2 .. "none, the upgrades are trash drops|r")))
          r.name:SetWidth(rowW - 40)
        elseif e.kind == "item" then
          local d = e.row
          r.link = d.link
          local tex = C_Item and C_Item.GetItemIconByID and C_Item.GetItemIconByID(d.itemID)
          if tex then Icon(r, tex) end
          local new = d.empty and (" " .. CGRAY2 .. "(new)|r") or ""
          local rare = d.rare and " |cffff8040(rare)|r" or ""
          if e.top then                                           -- Top 5, items of one boss: the slot it goes into instead of the source
            Set(r, Rank(e) .. (d.link or "?"), tostring(d.ilvl or ""), (CGREEN .. "+%.0f%%|r%s"):format(d.pct, new),
                CGOLD .. tostring(d.slot or "") .. "|r", ("%d%%  (~%d runs)"):format(math.floor(d.p * 100 + 0.5), d.runs))
          else
            Set(r, d.link or "?", tostring(d.ilvl or ""), (CGREEN .. "+%.0f%%|r%s"):format(d.pct, new),
                (CGOLD .. "%s|r - %s%s"):format(d.inst .. (d.side and (" " .. d.side) or ""), d.boss, rare),   -- (Dire Maul East - Alzzin ...)
                ("%d%%  (~%d runs)"):format(math.floor(d.p * 100 + 0.5), d.runs))
          end
        elseif e.kind == "boss" then
          local b = e.b
          r.link = b.best.link
          local tex = C_Item and C_Item.GetItemIconByID and C_Item.GetItemIconByID(b.best.itemID)
          if tex then Icon(r, tex) end
          Set(r, b.trash and (CGRAY2 .. "+  Trash drops|r  " .. CGRAY .. "any pack|r")
                 or (Rank(e) .. CGOLD .. b.name .. "|r" .. (b.rare and " |cffff8040(rare)|r" or "") ..
                     (b.side and ("  " .. CGRAY .. b.side.short .. "|r") or "")),
              tostring(#b.items), ("%d%%"):format(math.floor(b.p * 100 + 0.5)),
              (b.best.link or "?") .. (" " .. CGREEN .. "+%.0f%%|r"):format(b.best.pct), ("%.0f"):format(b.value))
        else
          local d = e.d
          r.link = d.best.link
          local tex = C_Item and C_Item.GetItemIconByID and C_Item.GetItemIconByID(d.best.itemID)
          if tex then Icon(r, tex) end
          local hint = (e.rank and d.sides and #d.sides > 1) and ("  " .. CGRAY .. "best: " .. d.sides[1].side.short .. "|r") or ""
          Set(r, Rank(e) .. CGOLD .. d.inst .. "|r" .. hint, ("%d-%d"):format(d.min or 0, d.max or 0),
              ("%d / %d"):format(d.n, d.bosses),
              (d.best.link or "?") .. (" " .. CGREEN .. "+%.0f%%|r"):format(d.best.pct),
              ("%.0f"):format(d.value))
        end
        if e.frac then r.bar:SetWidth(math.max(2, math.floor(rowW * 0.96 * e.frac))); r.bar:Show() end
        if e.drill then r.drill = e.target or e; if e.kind ~= "duninfo" then r.chev:Show() end end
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

-- every way to open the window goes through here: a switched-off addon stays closed
local function OpenWindow(toggle)
  if cfg and cfg.enabled == false then say("switched off. /du on switches it on again.") return end
  if not ui then return end
  if toggle and ui:IsShown() then ui:Hide() else ui:Show() end
end

-- the ON/OFF switch (the page button, /du on|off)
local function SetEnabled(on)
  on = on and true or false
  cfg.enabled = on
  if not on then
    if ui and ui:IsShown() then ui:Hide() end
  else
    needsCompute = true
    C_Timer.After(0.5, StartLoader)
  end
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
  b:SetScript("OnClick", function() OpenWindow(true) end)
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
    notes = "Scores every dungeon drop against the gear you wear, groups the upgrades by slot and ranks the dungeons by how much you can expect per run. The Top 5 tab shows your five best dungeons, then their bosses, then the items.",
    switch = {
      label = "Dungeon scoring",
      help = "Off: the window stays closed and nothing is loaded or calculated in the background. Your settings are kept.",
      get = function() return cfg.enabled ~= false end, set = SetEnabled,
    },
    open = function() OpenWindow(false) end,
    commands = { "/du  - open the window", "/du on | off", "/du debug  - diagnostics", "/du weights  - list stat weights" },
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
      { type = "toggle", label = "Top 5 tab",
        tip = "Adds a Top 5 tab to the window: your five best dungeons. Click a dungeon for its bosses in priority order, click a boss for its items.",
        get = function() return cfg.top5 ~= false end,
        set = function(v) cfg.top5 = v and true or false; if ui and ui.ApplyTop5 then ui.ApplyTop5() end end },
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
  if e ~= "PLAYER_LOGIN" and cfg and cfg.enabled == false then return end              -- switched off: nothing to watch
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
  if cmd == "on" or cmd == "off" then
    SetEnabled(cmd == "on"); say(cmd == "on" and "on." or "off.")
  elseif cfg.enabled == false then
    say("switched off. /du on switches it on again.")
  elseif cmd == "minimap" and suiteMode then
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
                   rare = "rareFactor", raids = "includeRaids", armor = "armor", weapons = "weapons", top = "topPerSlot", opacity = "alpha",
                   top5 = "top5" })[a:lower()]
    if not key then say("keys: drops, pct, buffer, trash, rare, raids, armor, weapons, top, opacity (0.2-1.0), top5 (on/off)") return end
    if key == "includeRaids" or key == "top5" then cfg[key] = (b == "on" or b == "1" or b == "true")
    elseif key == "armor" or key == "weapons" then cfg[key] = (b ~= "" and b:lower()) or cfg[key]
    else cfg[key] = tonumber(b) or cfg[key] end
    if key == "alpha" then cfg.alpha = math.max(0.2, math.min(1, cfg.alpha)); if ui then ui.ApplyAlpha() end end
    if key == "top5" and ui and ui.ApplyTop5 then ui.ApplyTop5() end
    say(key .. " = " .. tostring(cfg[key]))
    Compute(); ui.Refresh()
  elseif cmd == "help" then
    say("/du  - open window       /du minimap  - show/hide the minimap button       /du on | off  - switch it")
    say("/du weights | /du weight ITEM_MOD_xxx 1.0  - stat weights")
    say("/du set drops 2 | pct 3 | buffer 0 | trash 0.15 | rare 0.5 | raids on|off")
    say("/du set armor auto|cloth|leather|mail|plate|all    /du set weapons caster|all    /du set opacity 0.7")
    say("/du set top5 on  or  /du set top5 off  - show or hide the Top 5 tab")
  else
    OpenWindow(true)
  end
end
