-- Paladin Reagents: buys the Symbols of a paladin for you.
--
--   * A list of what a paladin uses (Symbol of Kings for the Greater Blessings, Symbol of Divinity for Divine Intervention). Tick the
--     reagents you want and say how many you want to carry at most ("keep up to").
--   * When you open a vendor that sells a ticked reagent, the missing ones are bought: never more than the number you chose, never
--     more than your gold, your bag space and your own limits allow.
--   * Hold Shift while you open a vendor to skip buying. /preag buy buys at the open vendor on request.
--   * Any other item a vendor sells can be added by dropping it on the box in the window (arrows, food, ...).
--   * Nothing is written into the game's own tables or frames and nothing is hooked: the vendor is only asked what it sells, and
--     BuyMerchantItem is called the way the vendor window itself calls it.
--
-- Paladins only: PaladinReagentsData.lua stops on every other class, so nothing here is loaded and nothing is listed in Addon Suite 3000.

local D = PaladinReagents_Data
if not D then return end

local PREFIX = "|cfff58cbaPaladin Reagents|r: "
local function say(m) print(PREFIX .. tostring(m)) end
local FONT = STANDARD_TEXT_FONT or "Fonts\\FRIZQT__.TTF"
local MAXKEEP = 1000                    -- the largest number that can be asked for
local CALL_GAP = 0.2                    -- seconds between two purchases

local function IsSecret(v) return issecretvalue ~= nil and issecretvalue(v) end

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

local function Money(c)
  c = math.floor(tonumber(c) or 0)
  local g, s, k = math.floor(c / 10000), math.floor(c / 100) % 100, c % 100
  local t = {}
  if g > 0 then t[#t + 1] = g .. "g" end
  if s > 0 then t[#t + 1] = s .. "s" end
  if k > 0 or #t == 0 then t[#t + 1] = k .. "c" end
  return table.concat(t, " ")
end

---------------------------------------------------------------- saved data
-- Settings belong to the class, not to a character: every paladin on the account shares one list. (No character or realm names are saved.)
local DEFAULTS = { auto = true, announce = true, shiftSkips = true, alpha = 1, freeSlots = 0, spend = 0, reserve = 0 }
local db, cfg, cs
local classFile, className = "UNKNOWN", "your class"
local ui                                   -- the window, once it has been built
local merchantOpen, visit = false, 0
local busy, queue = false, nil
local lastReport = nil                      -- what the last purchase did, for the window

-- Until Addon Suite 3000 had this addon, Mage Reagents kept a list for the paladin too. On the very first start (no data of its own yet)
-- the ticks, maximums and added items of that list are copied over, so nobody has to set them up again. The other addon's file is only
-- read and never changed; only numbers and true/false values are taken.
local function CopyIds(t, kind)
  local out = {}
  if type(t) ~= "table" then return out end
  for k, v in pairs(t) do
    if type(k) == "number" and ((kind == "flag" and v == true) or (kind == "number" and type(v) == "number" and v >= 0 and v <= 100000)) then out[k] = v end
  end
  return out
end

local function TakeOverFromMageReagents()
  local old = rawget(_G, "MageReagentsDB")
  if type(old) ~= "table" or type(old.class) ~= "table" or type(old.class.PALADIN) ~= "table" then return end
  local c = old.class.PALADIN
  db.class = { PALADIN = { on = CopyIds(c.on, "flag"), max = CopyIds(c.max, "number"), custom = CopyIds(c.custom, "flag") } }
  if type(old.cfg) == "table" then
    db.cfg = {}
    for k, v in pairs(DEFAULTS) do
      if type(old.cfg[k]) == type(v) then db.cfg[k] = old.cfg[k] end
    end
  end
end

local function InitDB()
  local isNew = type(PaladinReagentsDB) ~= "table" or type(PaladinReagentsDB.class) ~= "table"
  PaladinReagentsDB = type(PaladinReagentsDB) == "table" and PaladinReagentsDB or {}
  db = PaladinReagentsDB
  if isNew then TakeOverFromMageReagents() end
  db.cfg = db.cfg or {}
  for k, v in pairs(DEFAULTS) do if db.cfg[k] == nil then db.cfg[k] = v end end
  cfg = db.cfg
  db.class = db.class or {}
  local name, token = UnitClass("player")
  classFile = token or "UNKNOWN"
  className = name or classFile
  db.class[classFile] = db.class[classFile] or {}
  cs = db.class[classFile]
  cs.on = cs.on or {}                       -- [itemID] = true: buy this one
  cs.max = cs.max or {}                     -- [itemID] = how many to keep in the bags
  cs.custom = cs.custom or {}               -- [itemID] = true: an item the player added
end

---------------------------------------------------------------- the list of this class
local listCache
local function List()
  if listCache then return listCache end
  local out = {}
  for _, r in ipairs(D.classes[classFile] or {}) do out[#out + 1] = r end
  local extra = {}
  for id in pairs(cs.custom) do if type(id) == "number" then extra[#extra + 1] = id end end
  table.sort(extra)
  for _, id in ipairs(extra) do out[#out + 1] = { id = id, custom = true } end
  listCache = out
  return out
end

local function Entry(id)
  for _, r in ipairs(List()) do if r.id == id then return r end end
  return nil
end

local function ItemName(r)
  local n
  if C_Item and C_Item.GetItemNameByID then n = C_Item.GetItemNameByID(r.id) end
  if (not n) and C_Item and C_Item.GetItemInfo then n = (C_Item.GetItemInfo(r.id)) end
  if type(n) == "string" and not IsSecret(n) and n ~= "" then return n end
  return r.n or ("item " .. r.id)
end

local function ItemIcon(id)
  local t = C_Item and C_Item.GetItemIconByID and C_Item.GetItemIconByID(id)
  if not t and C_Item and C_Item.GetItemInfoInstant then t = select(5, C_Item.GetItemInfoInstant(id)) end
  return t or 134400
end

-- how many of an item fit on one stack: the game knows, the list is the fallback
local function StackOf(id, fallback)
  local s = C_Item and C_Item.GetItemMaxStackSizeByID and C_Item.GetItemMaxStackSizeByID(id)
  if type(s) ~= "number" or s < 1 then
    local info = C_Item and C_Item.GetItemInfo and select(8, C_Item.GetItemInfo(id))
    s = info
  end
  if type(s) ~= "number" or s < 1 then s = fallback or 20 end
  return s
end

local function MaxOf(r)
  local v = cs.max[r.id]
  if type(v) == "number" then return v end
  return r.keep or r.stack or StackOf(r.id, 20)
end

local function SetMax(id, v)
  v = math.floor(tonumber(v) or 0)
  if v < 0 then v = 0 elseif v > MAXKEEP then v = MAXKEEP end
  cs.max[id] = v
  return v
end

---------------------------------------------------------------- bags and money
local function Count(id)
  if C_Item and C_Item.GetItemCount then return C_Item.GetItemCount(id) or 0 end
  if GetItemCount then return GetItemCount(id) or 0 end
  return 0
end

local function LastBag()
  return (Constants and Constants.InventoryConstants and Constants.InventoryConstants.NumBagSlots) or NUM_BAG_SLOTS or 4
end

-- free slots, counted per kind of bag: free[0] = the ordinary bags, free[k] = bags of a special kind (quivers, ammo pouches ...).
-- nil when the game does not say.
local function FreeSlots()
  if not (C_Container and C_Container.GetContainerNumFreeSlots) then return nil end
  local free = { [0] = 0 }
  for bag = 0, LastBag() do
    local f, kind = C_Container.GetContainerNumFreeSlots(bag)
    if type(f) == "number" then
      if type(kind) ~= "number" then kind = 0 end
      free[kind] = (free[kind] or 0) + f
    end
  end
  return free
end

-- which kind of bag an item must go into (0 = any bag; arrows and bullets go into quivers and ammo pouches)
local function FamilyOf(id)
  local f = (C_Item and C_Item.GetItemFamily) or GetItemFamily
  if not f then return 0 end
  local ok, v = pcall(f, id)
  if ok and type(v) == "number" and not IsSecret(v) then return v end
  return 0
end

local function SharesBit(a, b)
  while a > 0 and b > 0 do
    if a % 2 == 1 and b % 2 == 1 then return true end
    a, b = math.floor(a / 2), math.floor(b / 2)
  end
  return false
end

-- slots an item of this kind can use: the ordinary bags plus the special bags made for it
local function RoomFor(free, fam)
  local n = free[0] or 0
  if fam ~= 0 then for k, v in pairs(free) do if k ~= 0 and SharesBit(k, fam) then n = n + v end end end
  return n
end

-- uses n slots for an item of this kind: its special bags first, then the ordinary ones
local function TakeRoom(free, fam, n)
  if fam ~= 0 then
    for k, v in pairs(free) do
      if n > 0 and k ~= 0 and SharesBit(k, fam) then local t = math.min(v, n); free[k] = v - t; n = n - t end
    end
  end
  free[0] = math.max(0, (free[0] or 0) - n)
end

-- room left on stacks that are started but not full
local function PartialRoom(id, stack)
  if not (C_Container and C_Container.GetContainerNumSlots and C_Container.GetContainerItemInfo) then return 0 end
  local room = 0
  for bag = 0, LastBag() do
    for slot = 1, (C_Container.GetContainerNumSlots(bag) or 0) do
      local info = C_Container.GetContainerItemInfo(bag, slot)
      if info and info.itemID == id and type(info.stackCount) == "number" and info.stackCount < stack then room = room + (stack - info.stackCount) end
    end
  end
  return room
end

local function Gold() return (GetMoney and GetMoney()) or 0 end

---------------------------------------------------------------- the vendor
local function MerchantCount() return (GetMerchantNumItems and GetMerchantNumItems()) or 0 end

local function MerchantItemID(i)
  local id = GetMerchantItemID and GetMerchantItemID(i)
  if type(id) == "number" and not IsSecret(id) and id > 0 then return id end
  local link = GetMerchantItemLink and GetMerchantItemLink(i)
  if type(link) == "string" and not IsSecret(link) then
    local n = link:match("item:(%d+)")
    if n then return tonumber(n) end
  end
  return nil
end

-- what the vendor says about slot i: the price of ONE purchase, how many items one purchase gives (a "pack"), the stock, the currency
local function MerchantInfo(i)
  if C_MerchantFrame and C_MerchantFrame.GetItemInfo then
    local t = C_MerchantFrame.GetItemInfo(i)
    if type(t) ~= "table" then return nil end
    return { name = t.name, price = t.price or 0, pack = t.stackCount or 1, avail = t.numAvailable,
             buyable = t.isPurchasable, extended = t.hasExtendedCost and true or false }
  end
  if GetMerchantItemInfo then                        -- (older clients answer with a list of values)
    local name, _, price, qty, avail, a6, a7, a8 = GetMerchantItemInfo(i)
    if not name then return nil end
    local ext = a8
    if ext == nil then ext = a7 end
    return { name = name, price = price or 0, pack = qty or 1, avail = avail, extended = ext and true or false }
  end
  return nil
end

local function MerchantMaxStack(i, fallback)
  local v = GetMerchantItemMaxStack and GetMerchantItemMaxStack(i)
  if type(v) == "number" and v >= 1 then return v end
  return fallback or 1
end

local function FindIndex(id)
  for i = 1, MerchantCount() do if MerchantItemID(i) == id then return i end end
  return nil
end

---------------------------------------------------------------- the plan: what would be bought here, right now
-- Every ticked reagent that this vendor sells gets one step: how many you carry, how many you want, how many purchases that is
-- and what limited it. Nothing is bought here. (The window uses the plan to show "+20" next to a reagent.)
local function Plan()
  local plan = { steps = {}, cost = 0, wanted = 0, sold = 0 }
  local want = {}
  for _, r in ipairs(List()) do if cs.on[r.id] then want[r.id] = r; plan.wanted = plan.wanted + 1 end end
  if not merchantOpen or plan.wanted == 0 then return plan end
  local cash = math.max(0, Gold() - (cfg.reserve or 0) * 10000)
  local cap = (cfg.spend or 0) > 0 and (cfg.spend * 10000) or nil
  local free = FreeSlots()
  if free then free[0] = math.max(0, (free[0] or 0) - (cfg.freeSlots or 0)) end
  local seen = {}
  for i = 1, MerchantCount() do
    local id = MerchantItemID(i)
    local r = id and want[id]
    if r and not seen[id] then
      seen[id] = true
      plan.sold = plan.sold + 1
      local info = MerchantInfo(i)
      local st = { index = i, id = id, r = r, max = MaxOf(r), have = Count(id), units = 0, pack = 1, price = 0 }
      plan.steps[#plan.steps + 1] = st
      if not info then
        st.skip = "nodata"
      elseif info.extended or info.buyable == false then
        st.skip = "currency"
      else
        st.pack = math.max(1, math.floor(info.pack or 1))
        st.price = info.price or 0
        local units = math.floor((st.max - st.have) / st.pack)       -- whole purchases only: the maximum is never passed
        if st.have >= st.max then
          st.skip = "enough"
        elseif units < 1 then
          st.skip = "pack"
        else
          st.wish = units
          if type(info.avail) == "number" and info.avail > 0 and info.avail < units then units = info.avail; st.short = "stock" end
          if st.price > 0 then
            local afford = math.floor(cash / st.price)
            if afford < units then units = afford; st.short = "gold" end
            if cap then
              local c = math.floor(math.max(0, cap - plan.cost) / st.price)
              if c < units then units = c; st.short = "spend" end
            end
          end
          if free and units > 0 then
            local stack = StackOf(id, r.stack)
            local fam = FamilyOf(id)
            local part = PartialRoom(id, stack)
            local items = units * st.pack
            local need = items > part and math.ceil((items - part) / stack) or 0
            local avail = RoomFor(free, fam)
            if need > avail then
              units = math.floor((part + avail * stack) / st.pack)
              need = math.max(0, math.ceil((units * st.pack - part) / stack))
              st.short = "room"
            end
            TakeRoom(free, fam, need)
          end
          if units < 0 then units = 0 end
          st.units = units
          cash = cash - units * st.price
          plan.cost = plan.cost + units * st.price
        end
      end
    end
  end
  return plan
end

---------------------------------------------------------------- buying
local SHORT = { gold = "not enough gold", room = "your bags are full", spend = "the spending limit is reached", stock = "the vendor has no more" }

-- the purchases of one step. A vendor that sells in packs (20 of an item, 5 of another) is asked for one pack per call, without
-- a quantity: that is the same on every client. Single items are bought in chunks of the most the vendor allows per call.
local function CallsOf(st)
  local calls = {}
  if st.pack > 1 then
    for _ = 1, st.units do calls[#calls + 1] = { index = st.index, id = st.id, items = st.pack, cost = st.price } end
  else
    local chunk = MerchantMaxStack(st.index, StackOf(st.id, st.r.stack))
    local left = st.units
    while left > 0 do
      local q = math.min(left, chunk)
      calls[#calls + 1] = { index = st.index, id = st.id, q = q, items = q, cost = q * st.price }
      left = left - q
    end
  end
  return calls
end

local Pump, Finish
local AddItem, RemoveItem                       -- (defined with the commands below; the window uses them)

local function Report()
  local q = queue
  local parts, bad, spent = {}, {}, math.max(0, q.money0 - Gold())
  for _, st in ipairs(q.plan.steps) do
    local planned = st.units * st.pack
    if planned > 0 then
      local got = math.max(0, Count(st.id) - q.before[st.id])
      local name = ItemName(st.r)
      if got > 0 then parts[#parts + 1] = got .. " " .. name end
      if got < planned then bad[#bad + 1] = ("%s (%d of %d)"):format(name, got, planned) end
    end
    if st.short and st.wish then
      local want = st.wish * st.pack
      if want > st.units * st.pack and SHORT[st.short] then
        bad[#bad + 1] = ("%s: %s"):format(ItemName(st.r), SHORT[st.short])
      end
    end
  end
  local text
  if #parts > 0 then text = "bought " .. table.concat(parts, ", ") .. " for " .. Money(spent) .. "." end
  local problem
  if q.abort then problem = "stopped because " .. q.abort .. (#bad > 0 and ": " or ".") .. table.concat(bad, ", ")
  elseif #bad > 0 then problem = "not everything was bought: " .. table.concat(bad, ", ") end
  if text and cfg.announce then say(text) end
  if problem then say(problem) end
  lastReport = { time = GetTime and GetTime() or 0, text = text, problem = problem, spent = spent, bought = #parts }
  busy = false
  queue = nil
  if ui and ui.Refresh then ui.Refresh() end
end

Finish = function()
  local q = queue
  if not q then return end
  q.finishing = true
  local tries = 0
  -- everything that was asked for is in the bags
  local function Arrived()
    for _, st in ipairs(q.plan.steps) do
      local planned = st.units * st.pack
      if planned > 0 and Count(st.id) - q.before[st.id] < planned then return false end
    end
    return true
  end
  local function Check()
    if queue ~= q then return end
    tries = tries + 1
    -- wait until the bags show what was bought (a stopped run needs less waiting; after about two seconds the report is made anyway)
    if Arrived() or (q.abort and tries >= 2) or tries >= 8 then Report() else C_Timer.After(0.25, Check) end
  end
  C_Timer.After(0.35, Check)
end

Pump = function()
  local q = queue
  if not q or q.finishing then return end
  local call = table.remove(q.calls, 1)
  if not call then Finish(); return end
  if q.abort then q.calls = {}; Finish(); return end
  if not merchantOpen then q.abort = "the vendor window was closed"; q.calls = {}; Finish(); return end
  -- the vendor's list may have moved since the plan was made: find the item again
  if MerchantItemID(call.index) ~= call.id then
    call.index = FindIndex(call.id)
    if not call.index then C_Timer.After(0, Pump); return end
  end
  if Gold() < call.cost then q.abort = "you ran out of gold"; q.calls = {}; Finish(); return end
  if call.q then BuyMerchantItem(call.index, call.q) else BuyMerchantItem(call.index) end
  C_Timer.After(CALL_GAP, Pump)
end

local function NothingText(plan)
  if plan.wanted == 0 then return "nothing is ticked yet: open the list (/preag) and tick the reagents you want." end
  if plan.sold == 0 then return "this vendor does not sell the reagents you ticked." end
  local why = {}
  for _, st in ipairs(plan.steps) do
    if st.skip == "enough" then why[#why + 1] = ItemName(st.r) .. ": you carry enough"
    elseif st.skip == "pack" then why[#why + 1] = ItemName(st.r) .. ": one purchase would go past your maximum"
    elseif st.skip == "currency" then why[#why + 1] = ItemName(st.r) .. ": cannot be bought with gold here"
    elseif st.skip == "nodata" then why[#why + 1] = ItemName(st.r) .. ": the vendor has not sent its prices yet, try again in a moment"
    elseif st.short and SHORT[st.short] then why[#why + 1] = ItemName(st.r) .. ": " .. SHORT[st.short] end
  end
  return "nothing to buy here (" .. (#why > 0 and table.concat(why, "; ") or "nothing missing") .. ")."
end

-- source: "auto" (the vendor was just opened) or "manual" (the button or /preag buy)
local function Run(source)
  if not cs then return false end
  if busy then if source ~= "auto" then say("still buying: wait a moment.") end return false end
  if not merchantOpen then if source ~= "auto" then say("open a vendor first.") end return false end
  local plan = Plan()
  local calls, before = {}, {}
  for _, st in ipairs(plan.steps) do
    before[st.id] = st.have
    if st.units > 0 then for _, c in ipairs(CallsOf(st)) do calls[#calls + 1] = c end end
  end
  if #calls == 0 then
    if source ~= "auto" then say(NothingText(plan))
    else
      local bad = {}
      for _, st in ipairs(plan.steps) do
        if st.short and SHORT[st.short] then bad[#bad + 1] = ("%s: %s"):format(ItemName(st.r), SHORT[st.short]) end
      end
      if #bad > 0 then say("not everything was bought: " .. table.concat(bad, ", ")) end
    end
    if ui and ui.Refresh then ui.Refresh() end
    return false
  end
  busy = true
  queue = { calls = calls, plan = plan, before = before, money0 = Gold(), source = source }
  Pump()
  if ui and ui.Refresh then ui.Refresh() end
  return true
end

---------------------------------------------------------------- the window
local function Paint(t, c, a) t:SetColorTexture(c[1], c[2], c[3], a or c[4] or 1) end
local ROWS, ROW_H = 11, 26
local LX, LY, RW = 10, 88, 792                 -- where the list sits on the panel, and how wide a row is
local PW, PH = 828, 448

-- the item that the mouse carries (from the bags, or from a vendor window): its ID, or nil
local function CursorItem()
  if not GetCursorInfo then return nil end
  local kind, a = GetCursorInfo()
  if kind == "item" and type(a) == "number" then return a end
  if kind == "merchant" and type(a) == "number" then return MerchantItemID(a) end
  return nil
end

local function ShowTip(owner, lines, anchor, itemID)
  GameTooltip:SetOwner(owner, anchor or "ANCHOR_RIGHT")
  local first = 1
  if itemID and C_Item and C_Item.IsItemDataCachedByID and C_Item.IsItemDataCachedByID(itemID) and GameTooltip.SetHyperlink then
    if pcall(GameTooltip.SetHyperlink, GameTooltip, "item:" .. itemID) then first = 0 end
  elseif itemID and C_Item and C_Item.RequestLoadItemDataByID then
    pcall(C_Item.RequestLoadItemDataByID, itemID)
  end
  for i, l in ipairs(lines) do
    if i == 1 and first == 1 then GameTooltip:SetText(l[1], l[2], l[3], l[4])
    else GameTooltip:AddLine(l[1], l[2], l[3], l[4], true) end
  end
  GameTooltip:Show()
end

local function BuildWindow(useFC)
  local FC, FM, fcui = MageSuite and MageSuite.FirstClass, nil, nil
  local f = CreateFrame("Frame", "PaladinReagentsFrame", UIParent, "BackdropTemplate")
  local W, H = 860, 514
  f:SetSize(W, H)
  f:SetPoint("CENTER")
  f:SetBackdrop({ edgeFile = "Interface\\DialogFrame\\UI-DialogBox-Border", edgeSize = 32,
                  insets = { left = 8, right = 8, top = 8, bottom = 8 } })
  f.bg = f:CreateTexture(nil, "BACKGROUND")
  f.bg:SetPoint("TOPLEFT", 8, -8); f.bg:SetPoint("BOTTOMRIGHT", -8, 8)
  f.bg:SetColorTexture(0.06, 0.06, 0.08, 1)
  f:SetMovable(true); f:EnableMouse(true); f:RegisterForDrag("LeftButton")
  f:SetScript("OnDragStart", f.StartMoving); f:SetScript("OnDragStop", f.StopMovingOrSizing)
  f:SetFrameStrata("HIGH"); f:SetClampedToScreen(true)
  f:Hide()
  CloseOnEscape(f)

  if useFC then
    local res, err = FC.BuildPR(f)
    if not res then error(err or "unknown error", 0) end
    fcui, FM = res, FC.PR
    W, H = FM.W, FM.H
  end
  local TH = not fcui and MageSuite and MageSuite.Theme and MageSuite.Theme.Enabled and MageSuite.Theme.Enabled() and MageSuite.Theme or nil
  if TH then TH.Skin(f) end

  -- everything that is read or clicked goes into P (in the First Class look a frame above the artwork)
  local P = f
  if fcui then P = CreateFrame("Frame", nil, f); P:SetAllPoints(f); P:SetFrameLevel(fcui.level) end
  local ORG = fcui and { x = FM.panel.x, y = FM.panel.y } or { x = 16, y = 50 }       -- top left of the table

  local PAL
  if fcui then
    PAL = { txt = FC.txt, muted = FC.muted, head = FC.cyan, gold = FC.gold, pink = FC.pink, dim = FC.dim,
            good = { 0.37, 0.88, 0.54 }, bad = { 1, 0.45, 0.50 }, line = FC.cyan }
  elseif TH then
    PAL = { txt = { 1, 1, 1 }, muted = { 0.78, 0.74, 0.9 }, head = TH.cyan, gold = TH.orange, pink = TH.pink, dim = { 0.6, 0.56, 0.72 },
            good = { 0.35, 1, 0.55 }, bad = { 1, 0.4, 0.5 }, line = TH.pink }
  else
    PAL = { txt = { 1, 1, 1 }, muted = { 0.72, 0.72, 0.72 }, head = { 1, 0.82, 0 }, gold = { 1, 0.82, 0 }, pink = { 0.9, 0.5, 0.2 }, dim = { 0.55, 0.55, 0.55 },
            good = { 0.35, 1, 0.35 }, bad = { 1, 0.4, 0.4 }, line = { 0.5, 0.5, 0.5 } }
  end

  f.ApplyAlpha = function()
    local a = math.max(0.2, math.min(1, cfg.alpha or 1))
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
    title:SetPoint("TOP", 0, -16); title:SetText("Paladin Reagents")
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
  local function FS(parent, size, col, just, w, flags)
    local fs = parent:CreateFontString(nil, "OVERLAY", "GameFontNormal")
    fs:SetFont(FONT, size, flags or "")
    fs:SetTextColor(col[1], col[2], col[3], col[4] or 1)
    fs:SetJustifyH(just or "LEFT")
    if w then fs:SetWidth(w); fs:SetWordWrap(false) end
    return fs
  end
  local function Hex(c) return ("|cff%02x%02x%02x"):format(math.floor(c[1] * 255 + 0.5), math.floor(c[2] * 255 + 0.5), math.floor(c[3] * 255 + 0.5)) end
  local CG, CGOLD, CMUTED, CBAD = Hex(PAL.good), Hex(PAL.gold), Hex(PAL.muted), Hex(PAL.bad)

  ---------------------------------------------------------- buttons
  local function FitBtn(b, minW)
    if fcui then FC.Fit(b, minW)
    elseif TH then TH.Fit(b, minW)
    else b:SetWidth(math.max(minW or 0, math.ceil(b:GetTextWidth()) + 22)) end
  end
  local function Btn(text, w, x, y, fn, primary)
    local b = CreateFrame("Button", nil, P, "UIPanelButtonTemplate")
    b:SetHeight(fcui and 24 or 22); At(b, x, y); b:SetText(text); b:SetScript("OnClick", fn)
    if fcui then FC.Button(b, primary and "primary" or "secondary") elseif TH then TH.Button(b) end
    FitBtn(b, w)
    return b
  end
  local function Chip(parent, text, w, h, fn)
    local b = CreateFrame("Button", nil, parent)
    b:SetSize(w, h)
    b.bg = b:CreateTexture(nil, "BACKGROUND"); b.bg:SetAllPoints(b)
    b.hl = b:CreateTexture(nil, "HIGHLIGHT"); b.hl:SetAllPoints(b); Paint(b.hl, PAL.head, 0.14)
    b.fs = FS(b, 11, PAL.txt, "CENTER"); b.fs:SetPoint("CENTER", 0, 0); b.fs:SetText(text); b:SetFontString(b.fs)
    function b.SetOn(on)
      b.on = on
      if on then Paint(b.bg, PAL.head, 0.28); b.fs:SetTextColor(PAL.txt[1], PAL.txt[2], PAL.txt[3])
      else Paint(b.bg, { 0, 0, 0 }, 0.35); b.fs:SetTextColor(PAL.muted[1], PAL.muted[2], PAL.muted[3]) end
    end
    b:SetScript("OnClick", fn)
    b.SetOn(false)
    return b
  end
  local function Edges(parent, w, h, col, a)
    local e = {}
    for i, d in ipairs({ { "TOPLEFT", w, 1 }, { "BOTTOMLEFT", w, 1 }, { "TOPLEFT", 1, h }, { "TOPRIGHT", 1, h } }) do
      local t = parent:CreateTexture(nil, "BORDER"); t:SetSize(d[2], d[3]); t:SetPoint(d[1], parent, d[1], 0, 0)
      t:SetColorTexture(col[1], col[2], col[3], a or 1); e[i] = t
    end
    return e
  end
  -- a small box for typing a number
  local function NumBox(parent, w, onDone)
    local eb = CreateFrame("EditBox", nil, parent)
    eb:SetSize(w, 20)
    eb:SetAutoFocus(false); eb:SetNumeric(true); eb:SetMaxLetters(4)
    eb:SetFont(FONT, 12, ""); eb:SetJustifyH("CENTER"); eb:SetTextColor(PAL.txt[1], PAL.txt[2], PAL.txt[3], 1)
    eb:SetTextInsets(2, 2, 0, 0)
    eb.bg = eb:CreateTexture(nil, "BACKGROUND"); eb.bg:SetAllPoints(eb); Paint(eb.bg, { 0, 0, 0 }, 0.5)
    eb.edge = Edges(eb, w, 20, PAL.dim, 0.6)
    eb:SetScript("OnEnterPressed", function(self) self:ClearFocus() end)
    eb:SetScript("OnEscapePressed", function(self) self.cancel = true; self:ClearFocus() end)
    eb:SetScript("OnEditFocusGained", function(self) if self.HighlightText then self:HighlightText() end end)
    eb:SetScript("OnEditFocusLost", function(self)
      local cancel = self.cancel; self.cancel = nil
      if not cancel then onDone(self) else onDone(self, true) end
    end)
    return eb
  end

  ---------------------------------------------------------- top: heading, switch, tools
  local heading = FS(P, 14, PAL.head, "LEFT", 420, "OUTLINE"); At(heading, 12, 9)
  local autoChip = Chip(P, "", 150, 22, function() cfg.auto = not cfg.auto; if ui then ui.Refresh() end end)
  At(autoChip, PW - 12 - 150, 8)
  autoChip:SetScript("OnEnter", function(self)
    ShowTip(self, { { "Buy when a vendor opens", 1, 1, 1 },
      { "On: the ticked reagents are topped up as soon as you open a vendor that sells them. Hold Shift while opening the vendor to skip it once.", 0.8, 0.8, 0.9 } }, "ANCHOR_LEFT")
  end)
  autoChip:SetScript("OnLeave", function() GameTooltip:Hide() end)

  -- each control hangs on the one before it, so none can touch or overlap whatever the width of the game's font
  local buyBtn = Btn("Buy now", 88, 12, 36, function() Run("manual") end, true)
  local function After(obj, prev, gap)
    obj:ClearAllPoints(); obj:SetPoint("LEFT", prev, "RIGHT", gap, 0)
    return obj
  end
  local allOn = Btn("Tick all", 64, 0, 0, function()
    for _, r in ipairs(List()) do cs.on[r.id] = true end
    ui.Refresh()
  end)
  After(allOn, buyBtn, 8)
  local allOff = Btn("Untick all", 74, 0, 0, function()
    for _, r in ipairs(List()) do cs.on[r.id] = nil end
    ui.Refresh()
  end)
  After(allOff, allOn, 8)
  local setLbl = FS(P, 11, PAL.muted, "LEFT"); setLbl:SetText("Every maximum:")
  After(setLbl, allOff, 22)
  local setBox = NumBox(P, 46, function() end)
  After(setBox, setLbl, 6); setBox:SetText("20")
  local setBtn = Btn("Set", 40, 0, 0, function()
    local v = tonumber(setBox:GetText())
    if not v then return end
    for _, r in ipairs(List()) do SetMax(r.id, v) end
    ui.Refresh()
  end)
  After(setBtn, setBox, 6)
  setBtn:SetScript("OnEnter", function(self) ShowTip(self, { { "Set every maximum", 1, 1, 1 }, { "Puts this number into the 'keep up to' box of every reagent in the list (ticked or not).", 0.8, 0.8, 0.9 } }, "ANCHOR_BOTTOM") end)
  setBtn:SetScript("OnLeave", function() GameTooltip:Hide() end)

  -- drop box: an item from the bags or from a vendor window is added to the list
  local drop = CreateFrame("Button", nil, P)
  drop:SetSize(196, 24); At(drop, PW - 12 - 196, 35)
  drop.bg = drop:CreateTexture(nil, "BACKGROUND"); drop.bg:SetAllPoints(drop); Paint(drop.bg, PAL.head, 0.08)
  drop.edge = Edges(drop, 196, 24, PAL.head, 0.55)
  drop.hl = drop:CreateTexture(nil, "HIGHLIGHT"); drop.hl:SetAllPoints(drop); Paint(drop.hl, PAL.head, 0.14)
  drop.fs = FS(drop, 10, PAL.muted, "CENTER", 188); drop.fs:SetPoint("CENTER", 0, 0); drop.fs:SetText("+ drop an item here to add it")
  local function TakeCursor()
    local id = CursorItem()
    if not id then say("pick up an item from your bags or from a vendor window, then drop it on the box.") return end
    if ClearCursor then ClearCursor() end
    if AddItem(id) then say(("added %s: tick it and set how many to keep."):format(ItemName({ id = id }))) else say("that item is already in the list.") end
    ui.Refresh()
  end
  drop:SetScript("OnReceiveDrag", TakeCursor)
  drop:SetScript("OnClick", TakeCursor)
  drop:SetScript("OnEnter", function(self)
    ShowTip(self, { { "Add any item a vendor sells", 1, 1, 1 },
      { "Pick it up from your bags (or from the vendor window) and drop it here. It joins the list and is bought like the others. /preag add ITEMLINK does the same.", 0.8, 0.8, 0.9 } }, "ANCHOR_LEFT")
  end)
  drop:SetScript("OnLeave", function() GameTooltip:Hide() end)

  ---------------------------------------------------------- the list
  local COL = { tick = 6, icon = 30, name = 56, nameW = 196, use = 258, useW = 232, have = 494, haveW = 56, add = 556, addW = 46,
                minus = 612, edit = 636, plus = 692, del = 756 }
  do
    local function Head(text, x, w, just) local t = FS(P, 10, PAL.dim, just or "LEFT", w); At(t, LX + x, 68); t:SetText(text) end
    Head("BUY", COL.tick - 2, 30); Head("REAGENT", COL.name, 150); Head("USED FOR", COL.use, 150)
    Head("IN BAGS", COL.have, COL.haveW, "RIGHT"); Head("KEEP UP TO", COL.minus, 100, "CENTER")
    if not fcui then local hl = P:CreateTexture(nil, "ARTWORK"); hl:SetSize(RW, 1); At(hl, LX, 83); Paint(hl, PAL.line, 0.28) end
  end

  local list, offset = {}, 0
  local rows = {}
  local function SetEdit(e, v, tick)
    SetMax(e.id, v)
    if tick then cs.on[e.id] = (cs.max[e.id] > 0) and true or nil end
  end
  for i = 1, ROWS do
    local r = CreateFrame("Button", nil, P)
    r:SetSize(RW, ROW_H); At(r, LX, LY + (i - 1) * ROW_H); r:SetFrameLevel(P:GetFrameLevel() + 1)
    r:RegisterForClicks("LeftButtonUp", "RightButtonUp")
    r.stripe = r:CreateTexture(nil, "BACKGROUND"); r.stripe:SetAllPoints(r); r.stripe:SetColorTexture(1, 1, 1, i % 2 == 0 and 0.035 or 0)
    r.hl = r:CreateTexture(nil, "HIGHLIGHT"); r.hl:SetAllPoints(r); Paint(r.hl, PAL.txt, 0.07)
    -- tick box
    r.box = r:CreateTexture(nil, "ARTWORK"); r.box:SetSize(16, 16); r.box:SetPoint("LEFT", COL.tick, 0); Paint(r.box, { 0, 0, 0 }, 0.5)
    r.boxEdge = {}
    for k, d in ipairs({ { "TOPLEFT", 16, 1 }, { "BOTTOMLEFT", 16, 1 }, { "TOPLEFT", 1, 16 }, { "TOPRIGHT", 1, 16 } }) do
      local t = r:CreateTexture(nil, "ARTWORK", nil, 1); t:SetSize(d[2], d[3]); t:SetPoint(d[1], r.box, d[1], 0, 0); Paint(t, PAL.dim, 0.7); r.boxEdge[k] = t
    end
    r.check = r:CreateTexture(nil, "ARTWORK", nil, 2); r.check:SetSize(10, 10); r.check:SetPoint("CENTER", r.box, "CENTER", 0, 0); Paint(r.check, PAL.good, 1)
    r.icon = r:CreateTexture(nil, "ARTWORK"); r.icon:SetSize(20, 20); r.icon:SetPoint("LEFT", COL.icon, 0); r.icon:SetTexCoord(0.07, 0.93, 0.07, 0.93)
    r.name = FS(r, 12, PAL.txt, "LEFT", COL.nameW); r.name:SetPoint("LEFT", COL.name, 0)
    r.use = FS(r, 10, PAL.muted, "LEFT", COL.useW); r.use:SetPoint("LEFT", COL.use, 0)
    r.have = FS(r, 12, PAL.txt, "RIGHT", COL.haveW); r.have:SetPoint("LEFT", COL.have, 0)
    r.add = FS(r, 11, PAL.good, "LEFT", COL.addW); r.add:SetPoint("LEFT", COL.add, 0)
    r.minus = Chip(r, "-", 22, 20, function() if r.entry then SetEdit(r.entry, MaxOf(r.entry) - (IsShiftKeyDown() and 10 or 1), true); ui.Refresh() end end)
    r.minus:SetPoint("LEFT", COL.minus, 0)
    r.edit = NumBox(r, 50, function(self, cancel)
      if r.entry and not cancel then
        local v = tonumber(self:GetText())
        if v and v ~= MaxOf(r.entry) then SetEdit(r.entry, v, true) end
      end
      ui.Refresh()
    end)
    r.edit:SetPoint("LEFT", COL.edit, 0)
    r.plus = Chip(r, "+", 22, 20, function() if r.entry then SetEdit(r.entry, MaxOf(r.entry) + (IsShiftKeyDown() and 10 or 1), true); ui.Refresh() end end)
    r.plus:SetPoint("LEFT", COL.plus, 0)
    r.minus.SetOn(false); r.plus.SetOn(false)
    r.del = Chip(r, "x", 18, 18, function() if r.entry and RemoveItem(r.entry.id) then ui.Refresh() end end)
    r.del:SetPoint("LEFT", COL.del, 0)
    for _, b in ipairs({ r.minus, r.plus, r.del }) do
      b:SetScript("OnEnter", function(self)
        if self == r.del then ShowTip(self, { { "Remove this item from the list", 1, 1, 1 } }, "ANCHOR_LEFT")
        else ShowTip(self, { { self == r.minus and "One less" or "One more", 1, 1, 1 }, { "Shift-click: ten at a time. You can also type the number.", 0.8, 0.8, 0.9 } }, "ANCHOR_TOP") end
      end)
      b:SetScript("OnLeave", function() GameTooltip:Hide() end)
    end
    r:SetScript("OnEnter", function(self)
      local e = self.entry
      if not e then return end
      local lines = { { ItemName(e), 1, 1, 1 } }
      if e.use then lines[#lines + 1] = { "Used for: " .. e.use, 0.8, 0.8, 0.9 } end
      lines[#lines + 1] = { ("You carry %d. Keep up to %d."):format(Count(e.id), MaxOf(e)), 0.8, 0.8, 0.9 }
      lines[#lines + 1] = { "Click to tick or untick." .. (e.custom and " Right-click removes this item." or ""), 0.6, 0.9, 1 }
      ShowTip(self, lines, "ANCHOR_RIGHT", e.id)
    end)
    r:SetScript("OnLeave", function() GameTooltip:Hide() end)
    r:SetScript("OnClick", function(self, button)
      local e = self.entry
      if not e then return end
      if button == "RightButton" then
        if e.custom and RemoveItem(e.id) then ui.Refresh() end
        return
      end
      cs.on[e.id] = (not cs.on[e.id]) and true or nil
      ui.Refresh()
    end)
    rows[i] = r
  end
  local empty = FS(P, 12, PAL.muted, "CENTER", 560); At(empty, LX + 116, LY + 80); empty:SetWordWrap(true); empty:SetHeight(80)
  empty:Hide()
  local foot1 = FS(P, 11, PAL.txt, "LEFT", PW - 24); At(foot1, 12, 382)
  local foot2 = FS(P, 11, PAL.muted, "LEFT", PW - 24); At(foot2, 12, 402)
  local foot3 = FS(P, 10, PAL.dim, "LEFT", PW - 24); At(foot3, 12, 424)
  foot3:SetText("Reagents that only drop cannot be bought, so they are not listed.   /preag help")

  -- a scroll indicator at the right end of the list (the First Class window draws its own)
  local sbar
  if not fcui then
    sbar = CreateFrame("Frame", nil, P); sbar:SetSize(3, ROWS * ROW_H); At(sbar, LX + RW + 4, LY)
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

  ---------------------------------------------------------- refresh
  local function ClassColor()
    local c = RAID_CLASS_COLORS and RAID_CLASS_COLORS[classFile]
    if c then return { c.r, c.g, c.b } end
    return PAL.head
  end

  local function Refresh()
    if not ui or not cs then return end
    list = List()
    local plan = merchantOpen and Plan() or nil
    local byId = {}
    if plan then for _, st in ipairs(plan.steps) do byId[st.id] = st end end
    heading:SetText(("Reagents for %s%s|r"):format(Hex(ClassColor()), className))
    autoChip.fs:SetText(cfg.auto and "Buy when a vendor opens: ON" or "Buy when a vendor opens: OFF")
    autoChip.SetOn(cfg.auto and true or false)
    local canBuy = merchantOpen and not busy
    buyBtn:SetEnabled(canBuy); buyBtn:SetAlpha(canBuy and 1 or 0.45)
    local maxOff = math.max(0, #list - ROWS)
    if offset > maxOff then offset = maxOff end
    for i = 1, ROWS do
      local r, e = rows[i], list[offset + i]
      r.entry = e
      if e then
        local on = cs.on[e.id] and true or false
        local have, mx = Count(e.id), MaxOf(e)
        r:Show()
        r.check:SetShown(on)
        r.icon:SetTexture(ItemIcon(e.id)); r.icon:SetDesaturated(not on)
        r.name:SetText(ItemName(e))
        local nc = on and PAL.txt or PAL.muted
        r.name:SetTextColor(nc[1], nc[2], nc[3])
        r.use:SetText(e.use or (e.custom and "added by you" or ""))
        r.have:SetText(tostring(have))
        local hc = (not on) and PAL.dim or (have >= mx and PAL.good or PAL.gold)
        r.have:SetTextColor(hc[1], hc[2], hc[3])
        local st = byId[e.id]
        local add = st and st.units * st.pack or 0
        r.add:SetText(add > 0 and ("+" .. add) or "")
        if not (r.edit.HasFocus and r.edit:HasFocus()) then r.edit:SetText(tostring(mx)) end
        r.edit:SetAlpha(on and 1 or 0.6)
        r.del:SetShown(e.custom and true or false)
      else
        r:Hide()
      end
    end
    SetScroll(offset, #list, ROWS)
    if #list == 0 then
      empty:SetText(className .. " has no reagents that a vendor sells.\nYou can still add any item a vendor sells: drop it on the box at the top right, from your bags or from the vendor window.")
      empty:Show()
    else empty:Hide() end
    -- what is going on
    if busy then
      foot1:SetText(CGOLD .. "Buying...|r")
    elseif merchantOpen then
      if plan.wanted == 0 then foot1:SetText(CMUTED .. "A vendor is open. Nothing is ticked yet: click a row to tick it.|r")
      elseif plan.sold == 0 then foot1:SetText(CMUTED .. "A vendor is open. It does not sell the reagents you ticked.|r")
      else
        local parts = {}
        for _, st in ipairs(plan.steps) do
          if st.units > 0 then parts[#parts + 1] = ("%d %s"):format(st.units * st.pack, ItemName(st.r)) end
        end
        if #parts > 0 then foot1:SetText(CG .. "This vendor:|r " .. table.concat(parts, ", ") .. " for " .. Money(plan.cost) .. (cfg.auto and "" or "  (press Buy now)"))
        else foot1:SetText(CMUTED .. "This vendor: nothing to buy. " .. NothingText(plan):gsub("^nothing to buy here %(", "("):gsub("^this vendor does not sell the reagents you ticked%.", "") .. "|r") end
      end
    else
      foot1:SetText(CMUTED .. (cfg.auto and "No vendor is open. Open one and the ticked reagents are topped up." or "No vendor is open. Automatic buying is off: open a vendor and press Buy now.") .. "|r")
    end
    if lastReport and (lastReport.text or lastReport.problem) then
      local t = lastReport.text and (CG .. "Last visit:|r " .. lastReport.text) or ""
      if lastReport.problem then t = t .. (t ~= "" and "  " or "") .. CBAD .. lastReport.problem .. "|r" end
      foot2:SetText(t)
    else
      foot2:SetText(CMUTED .. "Click a row to tick it. The number is the most you want to carry: buying stops there.|r")
    end
  end

  f:EnableMouseWheel(true)
  f:SetScript("OnMouseWheel", function(_, delta)
    offset = math.max(0, offset - delta * 3)
    Refresh()
  end)
  f:SetScript("OnShow", function() Refresh() end)

  ui = f
  f.fcui, f.rows = fcui, rows
  f.Refresh = Refresh
  f.buyButton, f.autoChip, f.dropBox, f.setBox, f.setButton = buyBtn, autoChip, drop, setBox, setBtn
  f.tickAll, f.untickAll = allOn, allOff
  f.Offset = function(v) if v then offset = v end return offset end
  f.Foot = function() return foot1:GetText(), foot2:GetText() end
  f.TakeCursor = TakeCursor
  return f
end

local function BuildUI()
  local FC = MageSuite and MageSuite.FirstClass
  if FC and FC.Active and FC.Active() and FC.BuildPR then
    local ok, res = pcall(BuildWindow, true)
    if ok and res then return res end
    say("the First Class look could not be built (" .. tostring(res) .. "). Using the Miami look.")
    if PaladinReagentsFrame then PaladinReagentsFrame:Hide() end
  end
  return BuildWindow(false)
end

local function Toggle()
  if not cs then return end
  if not ui then
    local ok, res = pcall(BuildUI)
    if not ok then say("the window could not be built: " .. tostring(res)); return end
    ui = res
  end
  if ui:IsShown() then ui:Hide() else ui:Show() end
end
function PaladinReagents_Toggle() Toggle() end

---------------------------------------------------------------- Addon Suite 3000 integration
local function RegisterWithSuite()
  if not MageSuite or not MageSuite.Register then return false end
  MageSuite.Register("PaladinReagents", {
    title = "Paladin Reagents", shortTitle = "Paladin Reagents",
    icon = "Interface\\Icons\\INV_Misc_SymbolofKings_01",
    version = (function() local f = (C_AddOns and C_AddOns.GetAddOnMetadata) or _G.GetAddOnMetadata; return f and f("PaladinReagents", "Version") or nil end)(),
    notes = "Buys your Symbols for you: Symbol of Kings (Greater Blessings) and Symbol of Divinity (Divine Intervention). Tick the ones you want, say how many you want to carry at most, and they are topped up whenever you open a vendor that sells them. For paladins.",
    open = function() Toggle() end,
    switch = {
      label = "Automatic buying at vendors",
      help = "Off: nothing is bought by itself. The list and the Buy now button still work. Your settings are kept.",
      get = function() return cfg and cfg.auto and true or false end,
      set = function(v) cfg.auto = v and true or false; if ui and ui.Refresh then ui.Refresh() end end,
    },
    commands = { "/preag  - open the reagent list", "/preag buy  - buy at the open vendor now", "/preag on | off  - buy automatically when a vendor opens",
                 "/preag list  - the list in chat", "/preag set NAME NUMBER  - keep up to NUMBER (0 = off)", "/preag all NUMBER  - the same maximum for every reagent",
                 "/preag add ITEMLINK  or  /preag remove NAME  - your own items", "/preag reset confirm  - start over for this class", "/preag debug  - what the vendor and the game say" },
    options = {
      { type = "header", label = "Buying" },
      { type = "toggle", label = "Holding Shift while I open a vendor skips buying", get = function() return cfg.shiftSkips end,
        set = function(v) cfg.shiftSkips = v and true or false end },
      { type = "toggle", label = "Tell me in chat what was bought", get = function() return cfg.announce end,
        set = function(v) cfg.announce = v and true or false end },
      { type = "header", label = "Limits" },
      { type = "stepper", label = "Keep this many bag slots free", min = 0, max = 10, step = 1, fmt = "%d",
        tip = "Reagents are only bought while at least this many empty slots are left in your ordinary bags.",
        get = function() return cfg.freeSlots or 0 end, set = function(v) cfg.freeSlots = v end },
      { type = "stepper", label = "Spend at most this much per visit (0 = no limit)", min = 0, max = 1000, step = 5, fmt = "%dg",
        get = function() return cfg.spend or 0 end, set = function(v) cfg.spend = v end },
      { type = "stepper", label = "Always keep this much gold", min = 0, max = 1000, step = 10, fmt = "%dg",
        get = function() return cfg.reserve or 0 end, set = function(v) cfg.reserve = v end },
      { type = "header", label = "Display" },
      { type = "stepper", label = "Window opacity", min = 20, max = 100, step = 10, fmt = "%d%%",
        get = function() return math.floor((cfg.alpha or 1) * 100 + 0.5) end,
        set = function(v) cfg.alpha = v / 100; if ui and ui.ApplyAlpha then ui.ApplyAlpha() end end },
      { type = "text", label = "Nothing is bought until you tick a reagent. The number next to it is the most you want to carry: a vendor visit only fills the gap up to it. Items that a vendor sells in packs are bought in whole packs without passing your maximum." },
    },
  })
  return true
end

---------------------------------------------------------------- events
local ev = CreateFrame("Frame")
for _, e in ipairs({ "PLAYER_LOGIN", "MERCHANT_SHOW", "MERCHANT_CLOSED", "BAG_UPDATE_DELAYED", "UI_ERROR_MESSAGE", "GET_ITEM_INFO_RECEIVED" }) do
  ev:RegisterEvent(e)
end
local refreshQueued = false
local function RefreshLater()
  if refreshQueued then return end
  refreshQueued = true
  C_Timer.After(0.3, function() refreshQueued = false; if ui and ui:IsShown() and ui.Refresh then ui.Refresh() end end)
end

ev:SetScript("OnEvent", function(_, e, a, b)
  if e == "PLAYER_LOGIN" then
    InitDB()
    RegisterWithSuite()
    return
  end
  if not cs then return end
  if e == "MERCHANT_SHOW" then
    merchantOpen = true
    visit = visit + 1
    local mine = visit
    if cfg.auto and not (cfg.shiftSkips and IsShiftKeyDown and IsShiftKeyDown()) then
      C_Timer.After(0.5, function() if merchantOpen and visit == mine then Run("auto") end end)
    end
    RefreshLater()
  elseif e == "MERCHANT_CLOSED" then
    merchantOpen = false
    if busy and queue and not queue.finishing then queue.abort = queue.abort or "the vendor window was closed" end
    RefreshLater()
  elseif e == "BAG_UPDATE_DELAYED" then
    RefreshLater()
  elseif e == "UI_ERROR_MESSAGE" then
    if busy and queue and not queue.finishing then
      local msg = (type(b) == "string" and b) or (type(a) == "string" and a) or nil
      if msg and not IsSecret(msg) then
        if msg == ERR_INV_FULL then queue.abort = "your bags are full"
        elseif msg == ERR_NOT_ENOUGH_MONEY then queue.abort = "you ran out of gold"
        elseif msg == ERR_ITEM_MAX_COUNT then queue.abort = "the game does not let you carry more of an item" end
      end
    end
  elseif e == "GET_ITEM_INFO_RECEIVED" then
    RefreshLater()
  end
end)

---------------------------------------------------------------- slash
local function ParseItem(text)
  text = tostring(text or "")
  local id = text:match("item:(%d+)") or text:match("^%s*(%d+)%s*$")
  return id and tonumber(id) or nil
end

local function FindEntry(text)
  local id = ParseItem(text)
  if id then return Entry(id) end
  local n = (text or ""):lower():gsub("^%s+", ""):gsub("%s+$", "")
  if n == "" then return nil end
  local hit, count = nil, 0
  for _, r in ipairs(List()) do
    local name = ItemName(r):lower()
    if name == n then return r end
    if name:find(n, 1, true) then hit = r; count = count + 1 end
  end
  if count == 1 then return hit end
  return nil, count
end

AddItem = function(id)
  if cs.custom[id] or Entry(id) then return false end
  cs.custom[id] = true
  listCache = nil
  if C_Item and C_Item.RequestLoadItemDataByID then pcall(C_Item.RequestLoadItemDataByID, id) end
  return true
end

RemoveItem = function(id)
  local r = Entry(id)
  if not (r and r.custom) then return false end
  cs.custom[id] = nil; cs.on[id] = nil; cs.max[id] = nil
  listCache = nil
  return true
end

SLASH_PALADINREAGENTS1 = "/preag"
SLASH_PALADINREAGENTS2 = "/paladinreagents"
SlashCmdList["PALADINREAGENTS"] = function(msg)
  if not cs then say("not ready yet: try again after the game has loaded."); return end
  local cmd, rest = (msg or ""):match("^(%S*)%s*(.-)%s*$")
  cmd = (cmd or ""):lower()
  if cmd == "" then
    PaladinReagents_Toggle()
  elseif cmd == "buy" then
    Run("manual")
  elseif cmd == "on" or cmd == "off" then
    cfg.auto = (cmd == "on")
    say("buying when a vendor opens is " .. (cfg.auto and "on." or "off. /preag buy still buys at the open vendor."))
    if ui and ui.Refresh then ui.Refresh() end
  elseif cmd == "list" then
    local l = List()
    if #l == 0 then say("the list for " .. className .. " is empty: add an item with /preag add (item link or ID).") end
    for _, r in ipairs(l) do
      say(("%s %s - keep up to %d, in your bags %d"):format(cs.on[r.id] and "[x]" or "[ ]", ItemName(r), MaxOf(r), Count(r.id)))
    end
  elseif cmd == "set" then
    local name, num = rest:match("^(.-)%s+(%d+)$")
    if not name then say("use /preag set NAME NUMBER, for example /preag set kings 100."); return end
    local r, count = FindEntry(name)
    if not r then say(count and count > 1 and (count .. " reagents match: be more specific.") or "no reagent with that name. /preag list shows them."); return end
    local v = SetMax(r.id, num)
    cs.on[r.id] = (v > 0) and true or nil
    say(("%s: keep up to %d%s."):format(ItemName(r), v, v > 0 and "" or " (switched off)"))
    if ui and ui.Refresh then ui.Refresh() end
  elseif cmd == "all" then
    local v = tonumber(rest)
    if not v then say("use /preag all NUMBER: the maximum for every reagent in the list."); return end
    for _, r in ipairs(List()) do SetMax(r.id, v) end
    say(("every maximum is now %d."):format(math.max(0, math.min(MAXKEEP, math.floor(v)))))
    if ui and ui.Refresh then ui.Refresh() end
  elseif cmd == "add" then
    local id = ParseItem(rest)
    if not id then say("use /preag add ITEMLINK or /preag add ITEMID (shift-click an item to put its link here)."); return end
    if AddItem(id) then say(("added %s."):format(ItemName({ id = id }))) else say("that item is already in the list.") end
    if ui and ui.Refresh then ui.Refresh() end
  elseif cmd == "remove" then
    local r = FindEntry(rest)
    if r and RemoveItem(r.id) then say(ItemName(r) .. " is removed from the list.") else say("only items you added yourself can be removed.") end
    if ui and ui.Refresh then ui.Refresh() end
  elseif cmd == "reset" then
    if rest == "confirm" then
      cs.on, cs.max, cs.custom = {}, {}, {}
      listCache = nil
      say("the list of " .. className .. " is back to its start: nothing ticked, no added items.")
      if ui and ui.Refresh then ui.Refresh() end
    else say("this clears every tick, maximum and added item of " .. className .. ". Type /preag reset confirm to do it.") end
  elseif cmd == "debug" then
    local n = 0
    for _ in pairs(cs.on) do n = n + 1 end
    say(("class %s, %d in the list, %d ticked, vendor %s, buying %s"):format(classFile, #List(), n, merchantOpen and "open" or "closed", busy and "yes" or "no"))
    say(("API: C_MerchantFrame.GetItemInfo=%s GetMerchantItemInfo=%s GetMerchantItemMaxStack=%s GetMerchantItemID=%s C_Item.GetItemCount=%s C_Container.GetContainerNumFreeSlots=%s"):format(
      tostring(C_MerchantFrame and C_MerchantFrame.GetItemInfo ~= nil), tostring(GetMerchantItemInfo ~= nil), tostring(GetMerchantItemMaxStack ~= nil),
      tostring(GetMerchantItemID ~= nil), tostring(C_Item and C_Item.GetItemCount ~= nil), tostring(C_Container and C_Container.GetContainerNumFreeSlots ~= nil)))
    if merchantOpen then
      local plan = Plan()
      say(("this vendor sells %d of your ticked reagents; the plan costs %s"):format(plan.sold, Money(plan.cost)))
      for _, st in ipairs(plan.steps) do
        say(("  slot %d %s: carry %d, keep up to %d, packs of %d at %s, buy %d%s%s"):format(st.index, ItemName(st.r), st.have, st.max, st.pack, Money(st.price),
          st.units, st.skip and (" (" .. st.skip .. ")") or "", st.short and (" [" .. st.short .. "]") or ""))
      end
    end
  else
    say("/preag  - open the reagent list       /preag buy  - buy at the open vendor")
    say("/preag on | off  - buy automatically when a vendor opens (hold Shift to skip once)")
    say("/preag list  - the list in chat       /preag set NAME NUMBER  - keep up to NUMBER (0 = off)       /preag all NUMBER")
    say("/preag add ITEMLINK | ITEMID  - add an item a vendor sells       /preag remove NAME       /preag reset")
  end
end

-- (test access: the simulation checks the numbers through these)
PaladinReagents = { Toggle = function() PaladinReagents_Toggle() end, Plan = function() return Plan() end, Run = function(s) return Run(s) end,
                 List = function() return List() end, State = function() return cs end, Config = function() return cfg end, DB = function() return db end,
                 Count = Count, MaxOf = MaxOf, SetMax = SetMax, AddItem = AddItem, RemoveItem = RemoveItem, ParseItem = ParseItem,
                 Busy = function() return busy end, Last = function() return lastReport end, Money = Money, ClassFile = function() return classFile end,
                 FreeSlots = FreeSlots, PartialRoom = PartialRoom, CallsOf = CallsOf, MerchantInfo = MerchantInfo, MerchantItemID = MerchantItemID }
