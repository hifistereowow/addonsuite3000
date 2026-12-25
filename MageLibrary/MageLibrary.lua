-- Mage Library: keeps track of the library books of WoW Forever and points you to the ones you are still missing.
--
--   * A bookcase window (5 shelves x 8 spines, like the one in the Stormwind and Undercity libraries): a coloured spine for every book
--     you handed in, a spine with a ribbon for a book in your bags, an empty slot for a missing one. Click a book to get a pointer.
--   * Progress towards the four rewards (10, 20, 25, 35 books), the next book to fetch, and a list of the missing books.
--   * How a book is recognised: by its item ID, or by its name, in your bags and bank (so it is known the moment you pick it up), and
--     the handed-in books by the name of their hand-in quest (they carry the book's name). Whatever is not found that way can be marked by hand.
--   * Nothing is written into the game's own tables or frames, and nothing is hooked: the pointer is a map pin through the map API
--     (or TomTom, if you have it).
--
-- Every class can hand books in (mages also learn Study from the first one), so this works on every character.

local D = MageLibrary_Data
if not D then return end

BINDING_HEADER_MAGELIBRARY = "Mage Library"
BINDING_NAME_MAGELIBRARY_TOGGLE = "Open / close the bookcase"

local PREFIX = "|cff6fe6f0Mage Library|r: "
local function say(m) print(PREFIX .. tostring(m)) end
local MEDIA = "Interface\\AddOns\\MageLibrary\\Media\\"
local FONT = STANDARD_TEXT_FONT or "Fonts\\FRIZQT__.TTF"
local books = D.books
local NB = #books
local MIN_QUEST_ID = 20000          -- the hand-in quests are newer than the original game's: older quest IDs are not looked at (/mlib rescan looks at all)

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

---------------------------------------------------------------- names and index
-- titles are compared without capitals, quotes, dashes and other marks: "Ka-Boom!" = "kaboom"
local function Norm(s)
  s = tostring(s or ""):lower()
  s = s:gsub("\226\128[\152\153\156\157]", "")        -- curly quotes
  s = s:gsub("\226\128[\147\148]", " ")               -- en and em dash
  s = s:gsub("%-", " ")                                -- "Ka-Boom!" = "Ka Boom"
  s = s:gsub("%p", "")
  s = s:gsub("%s+", " ")
  s = s:gsub("^ ", ""):gsub(" $", "")
  return s
end

local byNorm, byItem, byKey = {}, {}, {}
for i, b in ipairs(books) do
  b.i = i
  b.norms = { Norm(b.n) }
  b.key = (b.norms[1]:gsub(" ", "_"))
  byKey[b.key] = b
  byNorm[b.norms[1]] = b
  for _, a in ipairs(b.aka or {}) do local n = Norm(a); b.norms[#b.norms + 1] = n; byNorm[n] = b end
  if b.item then byItem[b.item] = b end
end

-- the book that a title belongs to: exact, or one is the start of the other, or a long book title sits inside the text
local function MatchName(name)
  local n = Norm(name)
  if n == "" then return nil end
  local b = byNorm[n]
  if b then return b end
  if #n >= 12 then
    for _, bk in ipairs(books) do
      for _, c in ipairs(bk.norms) do
        if #c >= 12 and (c:sub(1, #n) == n or n:find(c, 1, true)) then return bk end
      end
    end
  end
  return nil
end

---------------------------------------------------------------- saved data
local DEFAULTS = { enabled = true, pointer = "auto", announce = true, alpha = 1, filter = "missing", sort = "zone" }
local db, cfg, st
local inBags = {}                     -- key -> number of copies in your bags (and bank while it is open), not saved
local initialScan = false            -- set once the first bag scan is done (what you already carry is not announced)

local function CharKey() return (UnitName("player") or "?") .. "-" .. ((GetRealmName and GetRealmName()) or "?") end

local function InitDB()
  MageLibraryDB = MageLibraryDB or {}
  db = MageLibraryDB
  db.cfg = db.cfg or {}
  for k, v in pairs(DEFAULTS) do if db.cfg[k] == nil then db.cfg[k] = v end end
  cfg = db.cfg
  db.items = db.items or {}           -- item IDs learned from your bags (same for every character)
  db.chars = db.chars or {}
  local key = CharKey()
  db.chars[key] = db.chars[key] or {}
  st = db.chars[key]
  -- auto = handed in (found through the hand-in quest), mark / unmark = what you set by hand, found = was in your bags once,
  -- qid = the hand-in quest of a book (learned), checked = quests already looked at
  for _, f in ipairs({ "auto", "mark", "unmark", "found", "qid", "checked" }) do st[f] = st[f] or {} end
  for k, id in pairs(db.items) do if byKey[k] and type(id) == "number" then byItem[id] = byKey[k] end end
end

local function IsHanded(b)
  local k = b.key
  if st.unmark[k] then return false end
  return (st.mark[k] or st.auto[k]) and true or false
end
local function InBags(b) return (inBags[b.key] or 0) > 0 end
-- a book you own but have not handed in: in your bags now, or seen in them before (then most likely in your bank: it can be picked up only once)
local function Holds(b) return InBags(b) or (st.found[b.key] and true or false) end

---------------------------------------------------------------- quests
local function QuestDone(id)
  local f = C_QuestLog and C_QuestLog.IsQuestFlaggedCompleted
  if not f or not id then return false end
  local ok, r = pcall(f, id)
  return ok and r == true
end
local function QuestTitle(id)
  local f = C_QuestLog and C_QuestLog.GetTitleForQuestID
  if not f then return nil end
  local ok, t = pcall(f, id)
  if ok and type(t) == "string" and t ~= "" and not IsSecret(t) then return t end
  return nil
end
local function RequestQuest(id)
  if C_QuestLog and C_QuestLog.RequestLoadQuestByID then pcall(C_QuestLog.RequestLoadQuestByID, id) end
end
local function CompletedIDs()
  if C_QuestLog and C_QuestLog.GetAllCompletedQuestIDs then
    local ok, t = pcall(C_QuestLog.GetAllCompletedQuestIDs)
    if ok and type(t) == "table" then return t end
  end
  if GetQuestsCompleted then
    local ok, t = pcall(GetQuestsCompleted)
    local out = {}
    if ok and type(t) == "table" then for id, v in pairs(t) do if v then out[#out + 1] = id end end end
    return out
  end
  return {}
end

-- How many books the reward quests prove: with "Friend of the Library" done you have handed in at least 10.
local function ImpliedCount()
  local n = 0
  for _, m in ipairs(D.milestones) do if QuestDone(m.quest) and m.n > n then n = m.n end end
  return n
end

local Refresh                         -- (the window, below)
local refreshQueued = false
local function Later()                -- redraw once after a burst of events
  if refreshQueued then return end
  refreshQueued = true
  C_Timer.After(0.25, function() refreshQueued = false; if Refresh then Refresh() end end)
end

local scan = { queue = {}, pending = {}, running = false, found = 0, total = 0 }

-- a quest id with its title: is it a hand-in quest?
local function Resolve(id, title)
  st.checked[id] = true
  local b = MatchName(title)
  if b then
    st.qid[b.key] = id
    if not st.auto[b.key] then st.auto[b.key] = true; scan.found = scan.found + 1 end
    return b
  end
end

local function Pump()
  if cfg and cfg.enabled == false then scan.queue, scan.pending, scan.running = {}, {}, false return end     -- switched off while it was looking
  local n = 0
  local now = GetTime()
  while #scan.queue > 0 and n < 10 do
    local id = table.remove(scan.queue)
    local t = QuestTitle(id)
    if t then Resolve(id, t)
    else RequestQuest(id); scan.pending[id] = now end
    n = n + 1
  end
  for id, t0 in pairs(scan.pending) do                 -- no answer after 8 s: give up on it for now
    if now - t0 > 8 then scan.pending[id] = nil; st.checked[id] = true end
  end
  if #scan.queue > 0 or next(scan.pending) then
    C_Timer.After(0.25, Pump)
  else
    scan.running = false
    Later()
  end
end

-- Look at the quests you have completed: the ones whose title is a book title are the hand-ins.
-- deep = also the old quest numbers (the original game's quests, many more to look at).
local function ScanQuests(deep)
  for k, id in pairs(st.qid) do if byKey[k] and QuestDone(id) and not st.auto[k] then st.auto[k] = true end end
  scan.queue, scan.total = {}, 0
  local known = {}
  for _, id in pairs(st.qid) do known[id] = true end
  local floor = deep and 1 or MIN_QUEST_ID
  for _, id in ipairs(CompletedIDs()) do
    if type(id) == "number" and id >= floor and not st.checked[id] and not known[id] and not scan.pending[id] then scan.queue[#scan.queue + 1] = id end
  end
  table.sort(scan.queue)                                -- newest first (the queue is read from its end)
  scan.total = #scan.queue
  if scan.total > 0 and not scan.running then scan.running = true; C_Timer.After(0.1, Pump) end
  Later()
  return scan.total
end

---------------------------------------------------------------- bags
local function Librarian()
  local f = UnitFactionGroup and UnitFactionGroup("player")
  return D.librarians[f] or D.librarians.Alliance, (f == "Horde") and "Horde" or "Alliance"
end

local function BookFromItem(info)
  if not info then return nil end
  local id = info.itemID
  if id and not IsSecret(id) and byItem[id] then return byItem[id] end
  local link = info.hyperlink
  local name = info.itemName
  if (not name) and type(link) == "string" and not IsSecret(link) then name = link:match("|h%[(.-)%]|h") end
  if type(name) ~= "string" or IsSecret(name) then return nil end
  local b = MatchName(name)
  if b and id and not IsSecret(id) and type(id) == "number" then      -- learn the item ID: the next time it is found by ID
    byItem[id] = b
    if db and db.items[b.key] ~= id then db.items[b.key] = id end
  end
  return b
end

local function ScanBags()
  if not (C_Container and C_Container.GetContainerNumSlots and C_Container.GetContainerItemInfo) then return end
  local have = {}
  for bag = -1, 17 do
    local ok, n = pcall(C_Container.GetContainerNumSlots, bag)
    if ok and type(n) == "number" and n > 0 then
      for slot = 1, n do
        local ok2, info = pcall(C_Container.GetContainerItemInfo, bag, slot)
        if ok2 and info then
          local b = BookFromItem(info)
          if b then have[b.key] = (have[b.key] or 0) + (tonumber(info.stackCount) or 1) end
        end
      end
    end
  end
  -- (books in the bank are only seen while the bank is open: otherwise they count as picked up before, not in your bags)
  local newOnes = {}
  for k in pairs(have) do
    if not st.found[k] then st.found[k] = true; newOnes[#newOnes + 1] = byKey[k] end
  end
  inBags = have
  if initialScan and cfg and cfg.announce then
    for _, b in ipairs(newOnes) do
      if not IsHanded(b) then
        local l = Librarian()
        say(("found %s. Hand it in to %s (/mlib librarian shows where)."):format(b.n, l.name))
      end
    end
  end
  initialScan = true
  Later()
end

---------------------------------------------------------------- counts, ranking, pointer
-- handed = books found as handed in, waiting = in your bags, earlier = picked up before but not in your bags now, implied = what the reward quests prove, total = what is shown
local function Counts()
  local handed, waiting, earlier, auto, mark = 0, 0, 0, 0, 0
  for _, b in ipairs(books) do
    local h = IsHanded(b)
    if h then handed = handed + 1
    elseif InBags(b) then waiting = waiting + 1
    elseif st.found[b.key] then earlier = earlier + 1 end
    if st.auto[b.key] and not st.unmark[b.key] then auto = auto + 1 end
    if st.mark[b.key] then mark = mark + 1 end
  end
  local implied = ImpliedCount()
  return { handed = handed, waiting = waiting, earlier = earlier, implied = implied, total = math.max(handed, implied), auto = auto, mark = mark }
end

local function MapName(m)
  local z = D.zones[m]
  local ok, info = pcall(function() return C_Map and C_Map.GetMapInfo and C_Map.GetMapInfo(m) end)
  if ok and info and type(info.name) == "string" and info.name ~= "" and not IsSecret(info.name) then return info.name end
  return z and z[1] or ("map " .. tostring(m))
end

local function WorldPos(m, x, y)
  if not (C_Map and C_Map.GetWorldPosFromMapPos and CreateVector2D) then return nil end
  local ok, cont, pos = pcall(C_Map.GetWorldPosFromMapPos, m, CreateVector2D(x / 100, y / 100))
  if ok and cont and pos then
    local ok2, px, py = pcall(pos.GetXY, pos)
    if ok2 and px and py then return cont, px, py end
  end
  return nil
end

local function PlayerWorld()
  if not (C_Map and C_Map.GetBestMapForUnit and C_Map.GetPlayerMapPosition) then return nil end
  local ok, m = pcall(C_Map.GetBestMapForUnit, "player")
  if not ok or not m then return nil end
  local ok2, p = pcall(C_Map.GetPlayerMapPosition, m, "player")
  if not ok2 or not p then return nil end
  local ok3, x, y = pcall(p.GetXY, p)
  if not ok3 or not x or not y or IsSecret(x) or IsSecret(y) then return nil end
  return WorldPos(m, x * 100, y * 100)
end

local cost = {}                       -- key -> how bad a book is to fetch (smaller = better), only used for books you are missing
local dist = {}                       -- key -> yards, when you are on the same continent
-- order of preference: close on your continent, then another continent, then a book far above your level, then enemy territory (guards)
local FAR, TOO_HIGH, ENEMY = 1e5, 2e5, 4e5
local function Rank()
  cost, dist = {}, {}
  local pc, pwx, pwy = PlayerWorld()
  local lvl = (UnitLevel and UnitLevel("player")) or 60
  local fac = UnitFactionGroup and UnitFactionGroup("player")
  local mine = (fac == "Horde") and "H" or "A"
  for _, b in ipairs(books) do
    local c = FAR + b.i
    local bc, bx, by = WorldPos(b.m, b.x, b.y)
    if pc and bc and bc == pc then
      local dx, dy = bx - pwx, by - pwy
      dist[b.key] = math.sqrt(dx * dx + dy * dy)
      c = dist[b.key]
    end
    if lvl < b.q - 10 then c = c + TOO_HIGH end
    if b.area and b.area ~= mine then c = c + ENEMY end
    cost[b.key] = c
  end
end

local function NextBook()
  Rank()
  local best
  for _, b in ipairs(books) do
    if not IsHanded(b) and not Holds(b) then
      if not best or cost[b.key] < cost[best.key] then best = b end
    end
  end
  return best
end

local lastTomTom
local function Point(m, x, y, title)
  local pointer = cfg and cfg.pointer or "auto"
  local done = false
  if pointer ~= "map" and TomTom and TomTom.AddWaypoint then
    local ok, uid = pcall(function() return TomTom:AddWaypoint(m, x / 100, y / 100, { title = title, persistent = false, minimap = true, world = true }) end)
    if ok then
      done = true
      if lastTomTom and TomTom.RemoveWaypoint then pcall(TomTom.RemoveWaypoint, TomTom, lastTomTom) end
      lastTomTom = uid
    end
  end
  if not done and pointer ~= "tomtom" and C_Map and C_Map.SetUserWaypoint and UiMapPoint then
    local ok = pcall(function()
      if C_Map.CanSetUserWaypointOnMap and C_Map.CanSetUserWaypointOnMap(m) == false then error("no pin on this map") end
      C_Map.SetUserWaypoint(UiMapPoint.CreateFromCoordinates(m, x / 100, y / 100))
      if C_SuperTrack and C_SuperTrack.SetSuperTrackedUserWaypoint then C_SuperTrack.SetSuperTrackedUserWaypoint(true) end
    end)
    done = ok
  end
  return done
end

local function WayText(m, x, y) return ("/way %s %.1f %.1f"):format(MapName(m), x, y) end

local selected                        -- key of the book the pointer was set for last
local function GoTo(b, alt)
  local m, x, y, w = b.m, b.x, b.y, b.w
  if alt and b.alt then m, x, y, w = b.alt.m, b.alt.x, b.alt.y, b.alt.w end
  selected = b.key
  if Point(m, x, y, b.n) then
    say(("pointing you to %s: %s %.1f, %.1f."):format(b.n, MapName(m), x, y))
  else
    say(("no pointer could be set. %s (%s). Type %s"):format(b.n, MapName(m), WayText(m, x, y)))
  end
  if b.inside then say("it lies in or under a dungeon: " .. (b.w or "") .. (b.note and (" " .. b.note) or "")) end
  Later()
end

local function GoToLibrarian()
  local l, f = Librarian()
  if Point(l.m, l.x, l.y, l.name) then
    say(("pointing you to %s in %s (%s)."):format(l.name, l.w, MapName(l.m)))
  else
    say(("%s is in %s. Type %s"):format(l.name, l.w, WayText(l.m, l.x, l.y)))
  end
end

local function ToggleMark(b)
  local k = b.key
  if IsHanded(b) then
    st.mark[k] = nil
    if st.auto[k] then st.unmark[k] = true end            -- found as handed in, but you say it is not
  else
    st.unmark[k] = nil
    st.mark[k] = true
  end
  Later()
end

---------------------------------------------------------------- tooltips
local function StateText(b)
  if IsHanded(b) then return "Handed in", { 0.37, 0.88, 0.54 } end
  if InBags(b) then return "In your bags: hand it in", { 1, 0.77, 0.42 } end
  if st.found[b.key] then return "Picked up before, not in your bags now (in your bank?). Handed it in? Shift-click to mark it", { 1, 0.77, 0.42 } end
  return "Not found yet", { 0.72, 0.65, 0.85 }
end

local function BookLines(b)
  local lines = {}
  local s, c = StateText(b)
  lines[#lines + 1] = { b.n, c[1], c[2], c[3] }
  lines[#lines + 1] = { ("%s %.1f, %.1f%s"):format(MapName(b.m), b.x, b.y, b.inside and " (inside)" or ""), 0.44, 0.9, 0.94 }
  if b.w then lines[#lines + 1] = { b.w, 1, 1, 1 } end
  if b.note then lines[#lines + 1] = { b.note, 1, 0.77, 0.42 } end
  if b.alt then lines[#lines + 1] = { ("Also: %s (%s %.1f, %.1f). Right-click points there."):format(b.alt.w, MapName(b.alt.m), b.alt.x, b.alt.y), 0.78, 0.78, 0.9 } end
  local info = {}
  if b.c then info[#info + 1] = b.c end
  info[#info + 1] = "quest level " .. b.q
  lines[#lines + 1] = { table.concat(info, ", "), 0.72, 0.65, 0.85 }
  local fac = UnitFactionGroup and UnitFactionGroup("player")
  local mine = (fac == "Horde") and "H" or "A"
  if b.area and b.area ~= mine then
    lines[#lines + 1] = { (b.area == "H" and "Horde" or "Alliance") .. " territory: expect guards.", 1, 0.45, 0.5 }
  end
  lines[#lines + 1] = { s, c[1], c[2], c[3] }
  if dist[b.key] then lines[#lines + 1] = { ("About %d yards from you."):format(dist[b.key] + 0.5), 0.72, 0.65, 0.85 } end
  if InBags(b) then lines[#lines + 1] = { "Keep it in your bags until you hand it in.", 0.72, 0.65, 0.85 } end
  lines[#lines + 1] = { "Click: point me there   Shift-click: mark as handed in / not   Right-click: write the /way line", 0.6, 0.6, 0.7 }
  return lines
end

local function ShowTip(owner, lines, anchor)
  GameTooltip:SetOwner(owner, anchor or "ANCHOR_RIGHT")
  local t = lines[1]
  GameTooltip:SetText(t[1], t[2], t[3], t[4])
  for i = 2, #lines do local l = lines[i]; GameTooltip:AddLine(l[1], l[2], l[3], l[4], true) end
  GameTooltip:Show()
end

local function HandleBookClick(b, button)
  if IsShiftKeyDown and IsShiftKeyDown() then
    ToggleMark(b)
    say(("%s is now marked as %s."):format(b.n, IsHanded(b) and "handed in" or "not handed in"))
    return
  end
  if button == "RightButton" then
    local m, x, y = b.m, b.x, b.y
    if b.alt then m, x, y = b.alt.m, b.alt.x, b.alt.y end
    say(b.n .. ": " .. WayText(m, x, y))
    if b.alt then GoTo(b, true) end
    return
  end
  GoTo(b)
end

---------------------------------------------------------------- the window
local CASE = { w = 336, h = 378, frame = 14, rowH = 70, room = 60, slotW = 38, uw = 504 / 512, vh = 567 / 1024 }
local DESIGN_H = { 58, 52, 62, 46 }            -- height of the four spine pictures, as drawn in ml_books.tga
local PALETTE = { { 0.25, 0.45, 0.95 }, { 0.20, 0.70, 0.35 }, { 0.15, 0.70, 0.72 }, { 0.72, 0.16, 0.20 },
                  { 0.72, 0.72, 0.22 }, { 0.55, 0.30, 0.85 }, { 0.90, 0.50, 0.15 }, { 0.85, 0.25, 0.60 } }
local GHOST = { 0.30, 0.34, 0.50 }
local ui

local function Paint(t, c, a) t:SetColorTexture(c[1], c[2], c[3], a or c[4] or 1) end

local function BuildWindow(useFC)
  local FC, FM, fcui = MageSuite and MageSuite.FirstClass, nil, nil
  local f = CreateFrame("Frame", "MageLibraryFrame", UIParent, "BackdropTemplate")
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
    local res, err = FC.BuildML(f)
    if not res then error(err or "unknown error", 0) end
    fcui, FM = res, FC.ML
    W, H = FM.W, FM.H
  end
  local TH = not fcui and MageSuite and MageSuite.Theme and MageSuite.Theme.Enabled and MageSuite.Theme.Enabled() and MageSuite.Theme or nil
  if TH then TH.Skin(f) end

  -- everything that is read or clicked goes into P (in the First Class look a frame above the artwork)
  local P = f
  if fcui then P = CreateFrame("Frame", nil, f); P:SetAllPoints(f); P:SetFrameLevel(fcui.level) end
  local ORG = fcui and { x = FM.panel.x, y = FM.panel.y } or { x = 16, y = 50 }       -- top left of the table
  local PW, PH = 828, 448

  -- colours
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
    title:SetPoint("TOP", 0, -16); title:SetText("Mage Library")
    if TH then TH.Title(title) end
    if TH then TH.CloseButton(f) else CreateFrame("Button", nil, f, "UIPanelCloseButton"):SetPoint("TOPRIGHT", -6, -6) end
    -- the table the content sits on (the First Class look has the glass table in its picture)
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
  local CG, CGOLD, CMUTED, CBAD, CHEAD = Hex(PAL.good), Hex(PAL.gold), Hex(PAL.muted), Hex(PAL.bad), Hex(PAL.head)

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
  -- a flat toggle chip: selected = tinted
  local function Chip(text, w, x, y, fn)
    local b = CreateFrame("Button", nil, P)
    b:SetSize(w, 20); At(b, x, y)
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
  local function Box(parent, w, h, alpha)
    local bx = CreateFrame("Frame", nil, parent)
    bx:SetSize(w, h)
    bx.bg = bx:CreateTexture(nil, "BACKGROUND"); bx.bg:SetAllPoints(bx); bx.bg:SetColorTexture(0, 0, 0, alpha or 0.32)
    bx.e = {}
    for i, a in ipairs({ { "TOPLEFT", w, 1 }, { "BOTTOMLEFT", w, 1 }, { "TOPLEFT", 1, h }, { "TOPRIGHT", 1, h } }) do
      local t = bx:CreateTexture(nil, "BORDER"); t:SetSize(a[2], a[3]); t:SetPoint(a[1], bx, a[1], 0, 0); bx.e[i] = t
    end
    function bx.Border(c, a) for _, t in ipairs(bx.e) do t:SetColorTexture(c[1], c[2], c[3], a or 1) end end
    bx.Border(PAL.dim, 0.5)
    return bx
  end

  ---------------------------------------------------------- left: the bookcase
  local cap = FS(P, 13, PAL.head, "LEFT", 220); At(cap, 32, 10); cap:SetText("Your bookcase")
  local capHint = FS(P, 10, PAL.muted, "RIGHT", 150); At(capHint, 218, 13); capHint:SetText("hover a book, click for a pointer")

  local caseF = CreateFrame("Frame", nil, P)
  caseF:SetSize(CASE.w, CASE.h); At(caseF, 32, 36); caseF:SetFrameLevel(P:GetFrameLevel() + 1)
  local ct = caseF:CreateTexture(nil, "BACKGROUND")
  ct:SetAllPoints(caseF); ct:SetTexture(MEDIA .. "ml_case.tga"); ct:SetTexCoord(0, CASE.uw, 0, CASE.vh)

  local function Cell(tex, design, row)             -- one picture out of ml_books.tga (256 x 512: 4 spines, 4 details, then the ribbon)
    local u0 = (design or 0) * 0.25
    tex:SetTexture(MEDIA .. "ml_books.tga")
    tex:SetTexCoord(u0, u0 + 0.25, row * 0.25, row * 0.25 + 0.25)
  end

  local slots = {}
  for i, b in ipairs(books) do
    local n = i - 1
    local r, c = math.floor(n / 8), n % 8
    local design = (r * 3 + c * 5 + n) % 4 + 1
    local col = PALETTE[(n * 3 + r) % #PALETTE + 1]
    local cx = CASE.frame + c * CASE.slotW + CASE.slotW / 2
    local ybot = CASE.frame + r * CASE.rowH + CASE.room
    local s = CreateFrame("Button", nil, caseF)
    s:SetSize(CASE.slotW - 2, CASE.room); s:SetFrameLevel(caseF:GetFrameLevel() + 2)
    s:SetPoint("TOPLEFT", caseF, "TOPLEFT", cx - (CASE.slotW - 2) / 2, -(ybot - CASE.room))
    s:RegisterForClicks("LeftButtonUp", "RightButtonUp")
    s.halo = s:CreateTexture(nil, "BACKGROUND", nil, 1)
    s.halo:SetTexture(MEDIA .. "ml_halo.tga"); s.halo:SetSize(64, 128); s.halo:SetPoint("BOTTOM", s, "BOTTOM", 0, -32); s.halo:Hide()
    s.body = s:CreateTexture(nil, "ARTWORK", nil, 1); s.body:SetSize(32, 64); s.body:SetPoint("BOTTOM", s, "BOTTOM", 0, 0); Cell(s.body, design - 1, 0)
    s.det = s:CreateTexture(nil, "ARTWORK", nil, 2); s.det:SetSize(32, 64); s.det:SetPoint("BOTTOM", s, "BOTTOM", 0, 0); Cell(s.det, design - 1, 1)
    s.rib = s:CreateTexture(nil, "ARTWORK", nil, 3); s.rib:SetSize(32, 64)
    s.rib:SetPoint("TOP", s, "BOTTOM", 0, DESIGN_H[design] + 2); Cell(s.rib, 0, 2)
    s.hov = s:CreateTexture(nil, "ARTWORK", nil, 4); s.hov:SetSize(32, 64); s.hov:SetPoint("BOTTOM", s, "BOTTOM", 0, 0)
    s.hov:SetTexture(MEDIA .. "ml_books.tga"); s.hov:SetBlendMode("ADD"); s.hov:SetAlpha(0.28); s.hov:Hide(); Cell(s.hov, design - 1, 0)
    local ag = s.halo.CreateAnimationGroup and s.halo:CreateAnimationGroup()
    if ag then
      local a = ag:CreateAnimation("Alpha")
      a:SetFromAlpha(1); a:SetToAlpha(0.35); a:SetDuration(0.9); ag:SetLooping("BOUNCE")
      s.pulse = ag
    end
    s.book, s.col, s.design = b, col, design
    s:SetScript("OnEnter", function(self) self.hov:Show(); ShowTip(self, BookLines(b)) end)
    s:SetScript("OnLeave", function(self) self.hov:Hide(); GameTooltip:Hide() end)
    s:SetScript("OnClick", function(_, button) HandleBookClick(b, button); end)
    slots[i] = s
  end

  -- legend under the bookcase
  local function LegendIcon(x, kind)
    local fr = CreateFrame("Frame", nil, P); fr:SetSize(16, 24); At(fr, x, 422)
    local body = fr:CreateTexture(nil, "ARTWORK", nil, 1); body:SetSize(16, 32); body:SetPoint("BOTTOM", fr, "BOTTOM", 0, -2); Cell(body, 0, 0)
    if kind == "ghost" or kind == "next" then body:SetVertexColor(GHOST[1], GHOST[2], GHOST[3], 0.45)
    else body:SetVertexColor(PALETTE[1][1] * 0.82, PALETTE[1][2] * 0.82, PALETTE[1][3] * 0.82, 1) end
    if kind == "bags" then
      local rb = fr:CreateTexture(nil, "ARTWORK", nil, 2); rb:SetSize(16, 32); rb:SetPoint("TOP", body, "BOTTOM", 0, 30); Cell(rb, 0, 2)
    end
    if kind == "next" then
      local h = fr:CreateTexture(nil, "BACKGROUND"); h:SetTexture(MEDIA .. "ml_halo.tga"); h:SetSize(32, 64); h:SetPoint("CENTER", body, "CENTER", 0, 0)
      h:SetVertexColor(PAL.head[1], PAL.head[2], PAL.head[3], 1)
    end
  end
  local function LegendText(x, text, w)
    local t = FS(P, 10, PAL.muted, "LEFT", w); At(t, x, 429); t:SetText(text)
  end
  LegendIcon(32, "hand");   LegendText(52, "handed in", 62)
  LegendIcon(118, "bags");  LegendText(138, "in your bags", 70)
  LegendIcon(212, "ghost"); LegendText(232, "missing", 48)
  LegendIcon(286, "next");  LegendText(306, "last pointed to", 70)

  -- divider
  do
    local dv = P:CreateTexture(nil, "ARTWORK"); dv:SetSize(1, 410); At(dv, 402, 14)
    if fcui then FC.Grad(dv, "VERTICAL", PAL.pink, 0, PAL.head, 0.35) else Paint(dv, PAL.line, 0.35) end
  end

  ---------------------------------------------------------- right: progress, rewards, next book
  local RX, RW = 420, 392
  local big = FS(P, 28, PAL.gold, "LEFT", 130, "OUTLINE"); At(big, RX, 4)
  local sub1 = FS(P, 13, PAL.txt, "LEFT", 262); At(sub1, RX + 134, 8)
  local sub2 = FS(P, 11, PAL.muted, "LEFT", 262); At(sub2, RX + 134, 24); sub2:SetWordWrap(true); sub2:SetHeight(27)
  sub2:SetJustifyV("TOP")

  local track = P:CreateTexture(nil, "ARTWORK"); track:SetSize(RW, 12); At(track, RX, 52); Paint(track, { 0, 0, 0 }, 0.5)
  local fill = P:CreateTexture(nil, "ARTWORK", nil, 1); fill:SetSize(RW - 2, 10); At(fill, RX + 1, 53)
  if fcui then FC.Grad(fill, "HORIZONTAL", PAL.pink, 1, PAL.head, 1) else Paint(fill, PAL.gold, 1) end
  local wait = P:CreateTexture(nil, "ARTWORK", nil, 2); wait:SetSize(1, 10); Paint(wait, PAL.gold, 0.55)
  do
    local lbl = FS(P, 9, PAL.muted, "CENTER", 30); At(lbl, RX + RW - 15, 68); lbl:SetText(tostring(NB))
    for _, m in ipairs(D.milestones) do
      local x = RX + RW * m.n / NB
      local tk = P:CreateTexture(nil, "ARTWORK", nil, 3); tk:SetSize(1, 16); At(tk, x, 50); Paint(tk, PAL.txt, 0.55)
      local l = FS(P, 9, PAL.muted, "CENTER", 30); At(l, x - 15, 68); l:SetText(tostring(m.n))
    end
  end
  local function SetBar(handed, waiting)
    local w = math.max(0.0001, math.min(1, handed / NB)) * (RW - 2)
    fill:SetWidth(math.max(1, w)); fill:SetShown(handed > 0)
    local ww = math.min(NB - handed, waiting) / NB * (RW - 2)
    wait:ClearAllPoints(); wait:SetPoint("TOPLEFT", P, "TOPLEFT", ORG.x + RX + 1 + w, -(ORG.y + 53))
    wait:SetWidth(math.max(1, ww)); wait:SetShown(waiting > 0)
  end

  -- the four reward cards
  local cards = {}
  local CW, CGAP = 93, 6.67
  for i, m in ipairs(D.milestones) do
    local card = Box(P, CW, 58)
    At(card, RX + (i - 1) * (CW + CGAP), 86)
    card:SetFrameLevel(P:GetFrameLevel() + 1)
    card.num = FS(card, 20, PAL.txt, "LEFT", 40, "OUTLINE"); card.num:SetPoint("TOPLEFT", 7, -5); card.num:SetText(tostring(m.n))
    card.stat = FS(card, 10, PAL.muted, "RIGHT", 52); card.stat:SetPoint("TOPRIGHT", -6, -9)
    card.icons = {}
    for j, rw in ipairs(m.rewards) do
      local ic = CreateFrame("Button", nil, card); ic:SetSize(22, 22); ic:SetPoint("BOTTOMLEFT", 7 + (j - 1) * 26, 6)
      ic.tex = ic:CreateTexture(nil, "ARTWORK"); ic.tex:SetAllPoints(ic)
      local icon = rw[2] and C_Item and C_Item.GetItemIconByID and C_Item.GetItemIconByID(rw[2]) or nil
      ic.tex:SetTexture(icon or 134400)
      ic.tex:SetTexCoord(0.07, 0.93, 0.07, 0.93)
      ic.edge = ic:CreateTexture(nil, "BORDER"); ic.edge:SetPoint("TOPLEFT", -1, 1); ic.edge:SetPoint("BOTTOMRIGHT", 1, -1); Paint(ic.edge, { 0, 0, 0 }, 0.8)
      ic:SetScript("OnEnter", function(self)
        GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
        local shown = false
        local cached = rw[2] and C_Item and C_Item.IsItemDataCachedByID and C_Item.IsItemDataCachedByID(rw[2])
        if rw[2] and not cached and C_Item and C_Item.RequestLoadItemDataByID then pcall(C_Item.RequestLoadItemDataByID, rw[2]) end
        if cached and GameTooltip.SetHyperlink then shown = pcall(GameTooltip.SetHyperlink, GameTooltip, "item:" .. rw[2]) end
        if not shown then GameTooltip:SetText(rw[1], 1, 1, 1) end
        GameTooltip:AddLine(("Reward for %d books: choose one."):format(m.n), 0.72, 0.65, 0.85, true)
        GameTooltip:Show()
      end)
      ic:SetScript("OnLeave", function() GameTooltip:Hide() end)
      card.icons[j] = ic
    end
    card:EnableMouse(true)
    card:SetScript("OnEnter", function(self)
      local lines = { { m.name .. ", " .. m.n .. " books", 1, 0.82, 0 } }
      local total = ui and ui.total or 0
      if QuestDone(m.quest) then lines[#lines + 1] = { "Reward taken.", 0.37, 0.88, 0.54 }
      elseif total >= m.n then lines[#lines + 1] = { "Ready: talk to the librarian and choose your reward.", 1, 0.77, 0.42 }
      else lines[#lines + 1] = { ("%d more books to hand in."):format(m.n - total), 0.72, 0.65, 0.85 } end
      lines[#lines + 1] = { "Choose one of:", 1, 1, 1 }
      for _, rw in ipairs(m.rewards) do lines[#lines + 1] = { "  " .. rw[1], 0.9, 0.9, 1 } end
      if m.lvl > 1 then lines[#lines + 1] = { ("Needs level %d."):format(m.lvl), 0.72, 0.65, 0.85 } end
      ShowTip(self, lines)
    end)
    card:SetScript("OnLeave", function() GameTooltip:Hide() end)
    cards[i] = card
  end

  -- the next book
  local nextBox = Box(P, RW, 66, 0.38); At(nextBox, RX, 152); nextBox:SetFrameLevel(P:GetFrameLevel() + 1)
  local nLabel = FS(nextBox, 9, PAL.head, "LEFT", 200); nLabel:SetPoint("TOPLEFT", 9, -7); nLabel:SetText("NEXT BOOK")
  local nName = FS(nextBox, 14, PAL.txt, "LEFT", 262); nName:SetPoint("TOPLEFT", 9, -20)
  local nWhere = FS(nextBox, 11, PAL.muted, "LEFT", 262); nWhere:SetPoint("TOPLEFT", 9, -39)
  local nTags = FS(nextBox, 10, PAL.dim, "LEFT", 262); nTags:SetPoint("TOPLEFT", 9, -52)
  nextBox:EnableMouse(true)
  nextBox:SetScript("OnEnter", function(self) if ui and ui.nextBook then ShowTip(self, BookLines(ui.nextBook), "ANCHOR_LEFT") end end)
  nextBox:SetScript("OnLeave", function() GameTooltip:Hide() end)
  local goBtn = Btn("Point me there", 110, RX + RW - 118, 158, function() if ui and ui.nextBook then GoTo(ui.nextBook) end end, true)
  local libBtn = Btn("Librarian", 110, RX + RW - 118, 186, function() GoToLibrarian() end)
  goBtn:SetFrameLevel(nextBox:GetFrameLevel() + 3); libBtn:SetFrameLevel(nextBox:GetFrameLevel() + 3)

  ---------------------------------------------------------- right: filters and the list
  local filters = { { "missing", "Missing", 62 }, { "bags", "In bags", 58 }, { "handed", "Handed in", 70 }, { "all", "All", 40 } }
  local chips = {}
  local sorts = { zone = "Sort: zone", near = "Sort: nearest", level = "Sort: level" }
  local order = {}                       -- the rows of the list: books
  local offset = 0
  local function ChipLayout()
    local x = RX
    for _, fl in ipairs(filters) do
      local c = Chip(fl[2], fl[3], x, 224, function() cfg.filter = fl[1]; offset = 0; Refresh() end)
      chips[fl[1]] = c; x = x + fl[3] + 4
    end
  end
  ChipLayout()
  local sortChip = Chip("", 100, RX + RW - 100, 224, function()
    cfg.sort = (cfg.sort == "zone" and "near") or (cfg.sort == "near" and "level") or "zone"
    offset = 0; Refresh()
  end)
  sortChip.fs:SetPoint("CENTER", 0, 0)

  local ROWS, ROW_H = 9, 20
  local listY = 246
  local rows = {}
  for i = 1, ROWS do
    local r = CreateFrame("Button", nil, P)
    r:SetSize(388, ROW_H); At(r, RX, listY + (i - 1) * ROW_H); r:SetFrameLevel(P:GetFrameLevel() + 1)
    r:RegisterForClicks("LeftButtonUp", "RightButtonUp")
    r.stripe = r:CreateTexture(nil, "BACKGROUND"); r.stripe:SetAllPoints(r); r.stripe:SetColorTexture(1, 1, 1, i % 2 == 0 and 0.035 or 0)
    r.sel = r:CreateTexture(nil, "BACKGROUND", nil, 1); r.sel:SetAllPoints(r); Paint(r.sel, PAL.head, 0.16); r.sel:Hide()
    r.hl = r:CreateTexture(nil, "HIGHLIGHT"); r.hl:SetAllPoints(r); Paint(r.hl, PAL.txt, 0.08)
    r.bar = r:CreateTexture(nil, "ARTWORK"); r.bar:SetSize(3, ROW_H - 4); r.bar:SetPoint("LEFT", 1, 0)
    r.name = FS(r, 11, PAL.txt, "LEFT", 226); r.name:SetPoint("LEFT", 9, 0)
    r.zone = FS(r, 10, PAL.muted, "LEFT", 108); r.zone:SetPoint("LEFT", 240, 0)
    r.lvl = FS(r, 10, PAL.dim, "RIGHT", 36); r.lvl:SetPoint("RIGHT", -5, 0)
    r:SetScript("OnEnter", function(self) if self.book then ShowTip(self, BookLines(self.book), "ANCHOR_LEFT") end end)
    r:SetScript("OnLeave", function() GameTooltip:Hide() end)
    r:SetScript("OnClick", function(self, button) if self.book then HandleBookClick(self.book, button) end end)
    rows[i] = r
  end
  local empty = FS(P, 12, PAL.muted, "CENTER", RW); At(empty, RX, listY + 60)
  local foot = FS(P, 10, PAL.dim, "LEFT", RW); At(foot, RX, 430)

  -- a scroll indicator at the right end of the list (the First Class window draws its own)
  local sbar
  if not fcui then
    sbar = CreateFrame("Frame", nil, P); sbar:SetSize(3, ROWS * ROW_H); At(sbar, RX + 392, listY)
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
  local function Visible(b)
    local fl = cfg.filter
    local h, own = IsHanded(b), Holds(b)
    if fl == "all" then return true end
    if fl == "handed" then return h end
    if fl == "bags" then return own and not h end
    return (not h) and (not own)
  end

  local function ZoneLabel(b)
    local z = MapName(b.m)
    if b.inside then z = z .. " (in)" end
    return z
  end

  Refresh = function()
    if not ui then return end
    local C = Counts()
    local handed, waiting, total = C.handed, C.waiting, C.total
    ui.total = total
    big:SetText(("%d |cff%s/ %d|r"):format(total, fcui and "b9a6d8" or "999999", NB))
    sub1:SetText(total == 1 and "book handed in" or "books handed in")
    local l = Librarian()
    local lines = {}
    if waiting > 0 and C.earlier > 0 then
      lines[#lines + 1] = ("%s%d in your bags, %d picked up earlier|r (bank?)."):format(CGOLD, waiting, C.earlier)
    elseif waiting > 0 then
      lines[#lines + 1] = ("%s%d in your bags:|r hand %s in to %s."):format(CGOLD, waiting, waiting == 1 and "it" or "them", l.name)
    elseif C.earlier > 0 then
      lines[#lines + 1] = ("%s%d picked up earlier|r, not handed in (bank?)."):format(CGOLD, C.earlier)
    end
    if total > handed then
      lines[#lines + 1] = ("%s%d not identified:|r shift-click books to mark them."):format(CMUTED, total - handed)
    end
    if #lines == 0 then
      lines[1] = total >= NB and (CG .. "Every book is handed in.|r") or (CMUTED .. (NB - total) .. " to go. Click a missing book on the shelf, or use the button below.|r")
    end
    sub2:SetText(table.concat(lines, "\n"))
    SetBar(total, waiting + C.earlier)
    -- reward cards
    for i, m in ipairs(D.milestones) do
      local card = cards[i]
      local claimed = QuestDone(m.quest)
      if claimed then
        card.Border(PAL.good, 0.9); card.stat:SetText("TAKEN"); card.stat:SetTextColor(PAL.good[1], PAL.good[2], PAL.good[3])
        card.num:SetTextColor(PAL.good[1], PAL.good[2], PAL.good[3])
      elseif total >= m.n then
        card.Border(PAL.gold, 1); card.stat:SetText("READY"); card.stat:SetTextColor(PAL.gold[1], PAL.gold[2], PAL.gold[3])
        card.num:SetTextColor(PAL.gold[1], PAL.gold[2], PAL.gold[3])
      else
        card.Border(PAL.dim, 0.5); card.stat:SetText((m.n - total) .. " to go"); card.stat:SetTextColor(PAL.muted[1], PAL.muted[2], PAL.muted[3])
        card.num:SetTextColor(PAL.txt[1], PAL.txt[2], PAL.txt[3])
      end
      for _, ic in ipairs(card.icons) do ic.tex:SetDesaturated(not claimed and total < m.n) end
    end
    -- the shelves
    for i, s in ipairs(slots) do
      local b = s.book
      local h, bg = IsHanded(b), InBags(b)
      local c = s.col
      local held = (not h) and (bg or st.found[b.key]) and true or false
      if h or held then
        s.body:SetVertexColor(c[1] * 0.82, c[2] * 0.82, c[3] * 0.82, 1); s.body:SetAlpha((h or bg) and 1 or 0.6)
        s.det:Show(); s.det:SetAlpha((h or bg) and 1 or 0.6)
      else
        s.body:SetVertexColor(GHOST[1], GHOST[2], GHOST[3], 1); s.body:SetAlpha(0.42)
        s.det:Hide()
      end
      s.rib:SetShown(held)
      local on = selected == b.key
      s.halo:SetShown(on)
      if s.halo.SetVertexColor then s.halo:SetVertexColor(PAL.head[1], PAL.head[2], PAL.head[3], 1) end
      if s.pulse then if on then s.pulse:Play() else s.pulse:Stop() end end
    end
    -- the next book
    ui.nextBook = NextBook()
    local nb = ui.nextBook
    if nb then
      nName:SetText(nb.n)
      nWhere:SetText(("%s  %.1f, %.1f%s"):format(ZoneLabel(nb), nb.x, nb.y, dist[nb.key] and ("  -  %d yd"):format(dist[nb.key] + 0.5) or ""))
      local tags = { "quest level " .. nb.q }
      local fac = UnitFactionGroup and UnitFactionGroup("player")
      if nb.area and nb.area ~= ((fac == "Horde") and "H" or "A") then tags[#tags + 1] = "enemy territory" end
      if nb.note then tags[#tags + 1] = nb.note end
      local tg = table.concat(tags, "  -  ")
      if #tg > 50 then tg = tg:sub(1, 47) .. "..." end
      nTags:SetText(tg)
      goBtn:Show()
    else
      nName:SetText(total >= NB and "You have them all" or "Hand in what is in your bags")
      nWhere:SetText(total >= NB and "Every library book is handed in." or ("The librarian is " .. l.w .. "."))
      nTags:SetText("")
      goBtn:Hide()
    end
    -- chips
    for _, fl in ipairs(filters) do chips[fl[1]].SetOn(cfg.filter == fl[1]) end
    sortChip.fs:SetText(sorts[cfg.sort] or sorts.zone)
    sortChip.SetOn(false)
    -- the list
    order = {}
    for _, b in ipairs(books) do if Visible(b) then order[#order + 1] = b end end
    if cfg.sort == "near" then table.sort(order, function(a, b) if cost[a.key] ~= cost[b.key] then return cost[a.key] < cost[b.key] end return a.i < b.i end)
    elseif cfg.sort == "level" then table.sort(order, function(a, b) if a.q ~= b.q then return a.q < b.q end return a.i < b.i end) end
    local maxOff = math.max(0, #order - ROWS)
    if offset > maxOff then offset = maxOff end
    for i = 1, ROWS do
      local r, b = rows[i], order[offset + i]
      r.book = b
      if b then
        local h, bg = IsHanded(b), Holds(b)
        r:Show()
        r.name:SetText(b.n)
        local col = h and PAL.good or (bg and PAL.gold or PAL.txt)
        r.name:SetTextColor(col[1], col[2], col[3])
        r.bar:SetColorTexture(h and PAL.good[1] or (bg and PAL.gold[1] or 0.4), h and PAL.good[2] or (bg and PAL.gold[2] or 0.4), h and PAL.good[3] or (bg and PAL.gold[3] or 0.5), (h or bg) and 0.9 or 0.35)
        r.zone:SetText(ZoneLabel(b))
        local fac = UnitFactionGroup and UnitFactionGroup("player")
        local foe = b.area and b.area ~= ((fac == "Horde") and "H" or "A")
        r.zone:SetTextColor((foe and PAL.bad or PAL.muted)[1], (foe and PAL.bad or PAL.muted)[2], (foe and PAL.bad or PAL.muted)[3])
        r.lvl:SetText("Lv " .. b.q)
        r.sel:SetShown(selected == b.key)
      else
        r:Hide()
      end
    end
    SetScroll(offset, #order, ROWS)
    if #order == 0 then
      empty:SetText(cfg.filter == "missing" and "Nothing missing here: every book is found." or "Nothing in this list.")
      empty:Show()
    else empty:Hide() end
    foot:SetText(("%d identified by quest, %d marked by you, %d in your bags.  /mlib help"):format(C.auto, C.mark, waiting + C.earlier))
  end

  f:EnableMouseWheel(true)
  f:SetScript("OnMouseWheel", function(_, delta)
    offset = math.max(0, offset - delta * 3)
    Refresh()
  end)
  f:SetScript("OnShow", function() Refresh() end)

  ui = f
  f.fcui, f.slots, f.rows, f.cards, f.chips = fcui, slots, rows, cards, chips
  f.nextButton, f.librarianButton = goBtn, libBtn
  f.Offset = function(v) if v then offset = v end return offset end
  f.Order = function() return order end
  return f
end

local function BuildUI()
  local FC = MageSuite and MageSuite.FirstClass
  if FC and FC.Active and FC.Active() and FC.BuildML then
    local ok, res = pcall(BuildWindow, true)
    if ok and res then return res end
    say("the First Class look could not be built (" .. tostring(res) .. "). Using the Miami look.")
    if MageLibraryFrame then MageLibraryFrame:Hide() end
  end
  return BuildWindow(false)
end

local function Toggle()
  if not st then return end
  if cfg.enabled == false then say("switched off. /mlib on switches it on again.") return end
  if not ui then
    local ok, res = pcall(BuildUI)
    if not ok then say("the window could not be built: " .. tostring(res)); return end
    ui = res
  end
  if ui:IsShown() then ui:Hide() else ui:Show() end
end
function MageLibrary_Toggle() Toggle() end

---------------------------------------------------------------- Addon Suite 3000 integration
-- the ON/OFF switch (the page button, /mlib on|off): off = the bookcase stays closed, quests and bags are not looked at, nothing is announced
local function SetEnabled(on)
  if not cfg then return end
  on = on and true or false
  cfg.enabled = on
  if not on then
    scan.queue, scan.pending, scan.running = {}, {}, false
    if ui and ui:IsShown() then ui:Hide() end
  elseif st then
    initialScan = false                 -- what came into your bags while it was off is not announced
    ScanBags(); ScanQuests(false)
  end
end

local function RegisterWithSuite()
  if not MageSuite or not MageSuite.Register then return false end
  MageSuite.Register("MageLibrary", {
    title = "Mage Library", shortTitle = "Mage Library",
    switch = {
      label = "Bookcase tracking",
      help = "Off: your quests and bags are not looked at, nothing is announced and the bookcase stays closed. What it already knows is kept.",
      get = function() return not cfg or cfg.enabled ~= false end, set = SetEnabled,
    },
    icon = "Interface\\Icons\\INV_Misc_Book_09",
    version = (function() local f = (C_AddOns and C_AddOns.GetAddOnMetadata) or _G.GetAddOnMetadata; return f and f("MageLibrary", "Version") or nil end)(),
    notes = "A bookcase for the 40 library books of WoW Forever. See which books you handed in, which wait in your bags and which are missing, how far you are from the next reward, and get a map pointer to the next book or to the librarian. Works on every class.",
    open = function() Toggle() end,
    commands = { "/mlib  - open the bookcase", "/mlib on | off", "/mlib next  - point me to the nearest missing book", "/mlib librarian  - point me to the librarian",
                 "/mlib list  - the missing books in chat", "/mlib mark NAME  or  /mlib unmark NAME  - set a book by hand",
                 "/mlib rescan  - look at all your quests again", "/mlib debug  - what was found, and how" },
    options = {
      { type = "header", label = "Pointer" },
      { type = "choice", label = "Pointer type", values = { "auto", "map", "tomtom" },
        tip = "auto = TomTom if you have it, otherwise a pin on the world map. map = always the map pin. tomtom = TomTom only.",
        get = function() return cfg.pointer end, set = function(v) cfg.pointer = v end },
      { type = "header", label = "Messages" },
      { type = "toggle", label = "Tell me in chat when I pick up a library book", get = function() return cfg.announce end,
        set = function(v) cfg.announce = v and true or false end },
      { type = "header", label = "Display" },
      { type = "stepper", label = "Window opacity", min = 20, max = 100, step = 10, fmt = "%d%%",
        get = function() return math.floor((cfg.alpha or 1) * 100 + 0.5) end,
        set = function(v) cfg.alpha = v / 100; if ui and ui.ApplyAlpha then ui.ApplyAlpha() end end },
      { type = "header", label = "Finding your books" },
      { type = "button", label = "Look at my quests and bags again", func = function()
          ScanBags(); local n = ScanQuests(false); say(n > 0 and (n .. " quests to look at...") or "nothing new to look at.") end },
      { type = "text", label = "Books are found by name in your bags, and the hand-ins by the name of their quest. A book that is not found can be marked: shift-click it in the bookcase." },
    },
  })
  return true
end

---------------------------------------------------------------- events
local ev = CreateFrame("Frame")
for _, e in ipairs({ "PLAYER_LOGIN", "BAG_UPDATE_DELAYED", "BANKFRAME_OPENED", "QUEST_TURNED_IN", "QUEST_DATA_LOAD_RESULT", "PLAYER_LEVEL_UP" }) do
  ev:RegisterEvent(e)
end
local bagQueued = false
local function BagsLater()
  if bagQueued then return end
  bagQueued = true
  C_Timer.After(0.4, function() bagQueued = false; if st and cfg.enabled ~= false then ScanBags() end end)
end
ev:SetScript("OnEvent", function(_, e, a, b)
  if e == "PLAYER_LOGIN" then
    InitDB()
    RegisterWithSuite()
    C_Timer.After(3, function() if cfg.enabled ~= false then ScanBags(); ScanQuests(false) end end)
    return
  end
  if not st or cfg.enabled == false then return end
  if e == "BAG_UPDATE_DELAYED" or e == "BANKFRAME_OPENED" then BagsLater()
  elseif e == "QUEST_TURNED_IN" then
    local id = a
    if type(id) == "number" then
      local t = QuestTitle(id)
      if t then
        local bk = Resolve(id, t)
        if bk and cfg.announce then say(("%s is handed in."):format(bk.n)) end
      else
        RequestQuest(id); scan.pending[id] = GetTime()
        if not scan.running then scan.running = true; C_Timer.After(0.5, Pump) end
      end
      BagsLater(); Later()
    end
  elseif e == "QUEST_DATA_LOAD_RESULT" then
    local id = a
    if scan.pending[id] then
      scan.pending[id] = nil
      local t = b and QuestTitle(id)
      if t then Resolve(id, t) else st.checked[id] = true end
      Later()
    end
  elseif e == "PLAYER_LEVEL_UP" then Later() end
end)

---------------------------------------------------------------- slash
local function FindBook(text)
  local n = Norm(text)
  if n == "" then return nil end
  local b = byNorm[n]
  if b then return b end
  local hit, count = nil, 0
  for _, bk in ipairs(books) do
    for _, c in ipairs(bk.norms) do
      if c:find(n, 1, true) then hit = bk; count = count + 1; break end
    end
  end
  if count == 1 then return hit end
  return nil, count
end

SLASH_MAGELIBRARY1 = "/mlib"
SLASH_MAGELIBRARY2 = "/magelibrary"
SlashCmdList["MAGELIBRARY"] = function(msg)
  if not st then say("not ready yet: try again after the game has loaded."); return end
  local cmd, rest = (msg or ""):match("^(%S*)%s*(.-)%s*$")
  cmd = (cmd or ""):lower()
  if cmd == "on" or cmd == "off" then
    SetEnabled(cmd == "on"); say(cmd == "on" and "on." or "off.")
  elseif cfg.enabled == false then
    say("switched off. /mlib on switches it on again.")
  elseif cmd == "" then
    Toggle()
  elseif cmd == "next" then
    local b = NextBook()
    if b then GoTo(b) else say("no missing book left" .. (Counts().total < NB and ": hand in what is in your bags." or ".")) end
  elseif cmd == "librarian" or cmd == "lib" then
    GoToLibrarian()
  elseif cmd == "list" then
    local n = 0
    Rank()
    local miss = {}
    for _, b in ipairs(books) do if not IsHanded(b) then miss[#miss + 1] = b end end
    table.sort(miss, function(a, b) return cost[a.key] < cost[b.key] end)
    for _, b in ipairs(miss) do
      n = n + 1
      say(("%s%s, %s %.1f %.1f, level %d%s"):format(b.n, InBags(b) and " (in your bags)" or "", MapName(b.m), b.x, b.y, b.q, b.inside and ", inside" or ""))
    end
    say(n == 0 and "nothing missing." or (n .. " books not handed in."))
  elseif cmd == "mark" or cmd == "unmark" then
    local b, count = FindBook(rest)
    if not b then say(count and count > 1 and (count .. " books match: be more specific.") or "no book with that name. /mlib list shows them.") return end
    local want = cmd == "mark"
    if IsHanded(b) ~= want then ToggleMark(b) end
    say(("%s is now %s."):format(b.n, want and "marked as handed in" or "marked as not handed in"))
  elseif cmd == "rescan" then
    st.checked = {}
    ScanBags()
    local n = ScanQuests(true)
    say(("looking at %d completed quests (this takes a moment)..."):format(n))
  elseif cmd == "reset" then
    if rest == "confirm" then
      st.mark, st.unmark, st.auto, st.qid, st.checked, st.found = {}, {}, {}, {}, {}, {}
      say("everything this character knows about the books is cleared. Looking at your quests and bags again...")
      ScanBags(); ScanQuests(false); Later()
    else say("this clears what Mage Library knows about this character's books. Type /mlib reset confirm to do it.") end
  elseif cmd == "debug" then
    local C = Counts()
    say(("handed in %d (shown %d), in bags %d, reward quests prove %d"):format(C.handed, C.total, C.waiting, C.implied))
    local q = 0; for _ in pairs(st.qid) do q = q + 1 end
    local ck = 0; for _ in pairs(st.checked) do ck = ck + 1 end
    local items = 0; for _ in pairs(byItem) do items = items + 1 end
    say(("hand-in quests known %d, quests looked at %d, item IDs known %d, completed quests listed %d"):format(q, ck, items, #CompletedIDs()))
    say(("API: GetAllCompletedQuestIDs=%s GetTitleForQuestID=%s GetContainerItemInfo=%s SetUserWaypoint=%s TomTom=%s"):format(
      tostring(C_QuestLog and C_QuestLog.GetAllCompletedQuestIDs ~= nil), tostring(C_QuestLog and C_QuestLog.GetTitleForQuestID ~= nil),
      tostring(C_Container and C_Container.GetContainerItemInfo ~= nil), tostring(C_Map and C_Map.SetUserWaypoint ~= nil), tostring(TomTom ~= nil)))
  else
    say("/mlib  - open the bookcase       /mlib next  - point me to the nearest missing book")
    say("/mlib librarian  - point me to the librarian       /mlib list  - the missing books in chat")
    say("/mlib mark NAME | unmark NAME  - set a book by hand (part of the name is enough)")
    say("/mlib rescan  - look at all your quests again       /mlib debug  - what was found, and how")
    say("/mlib on | off  - switch it on or off (now " .. (cfg.enabled == false and "off" or "on") .. ")")
  end
end

-- (test access: the simulation checks the numbers through these)
MageLibrary = { Toggle = Toggle, Counts = function() return Counts() end, NextBook = function() return NextBook() end,
                Norm = Norm, MatchName = MatchName, ScanBags = function() return ScanBags() end, ScanQuests = function(d) return ScanQuests(d) end,
                IsHanded = function(b) return IsHanded(b) end, State = function() return st end, DB = function() return db end,
                Books = books, Resolve = function(id, t) return Resolve(id, t) end, GoTo = function(b) return GoTo(b) end,
                Point = function(...) return Point(...) end }
