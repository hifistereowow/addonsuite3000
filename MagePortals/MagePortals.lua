-- Mage Portals: watches the chat for people who want a portal, lists them, and whispers your price with one click.
--
--   * The chat is read (General, Trade, Services, Looking For Group, Say, Yell and whispers to you). A line that asks for a portal
--     becomes a row in the list: who, which city, where they asked, what they offer. Lines of other mages that offer portals are
--     not requests; their prices are collected so you can see what the others ask.
--   * Left-click a row and the player gets your price as a whisper (and a group invite: on WoW Forever only the group of the mage
--     can use his portal). Right-click for more: invite, remove, dismiss, ignore.
--   * The trade window tells you whether they paid, a cast of the portal marks the row as done.
--   * Nothing is written into the game's own tables or frames and nothing is hooked: the addon reads chat events and sends
--     whispers the way the chat window does when you press Enter.
--
-- This file: settings, requests, whispers, payments, statistics and the slash commands. MagePortalsUI.lua: windows.

local D, P = MagePortals_Data, MagePortals_Parse
if not (D and P) then return end

BINDING_HEADER_MAGEPORTALS = "Mage Portals"
BINDING_NAME_MAGEPORTALS_TOGGLE = "Open / close the portal request list"
BINDING_NAME_MAGEPORTALS_QUEUE = "Show / hide the small request queue"
BINDING_NAME_MAGEPORTALS_NEXT = "Whisper the price to the next request"

MagePortals = MagePortals or {}
local M = MagePortals

local PREFIX = "|cff6fe6f0Mage Portals|r: "
local function say(m) print(PREFIX .. tostring(m)) end
M.say = say
local function IsSecret(v) return issecretvalue ~= nil and issecretvalue(v) end
local function Now() return GetTime and GetTime() or 0 end

---------------------------------------------------------------- money
-- 5g, 2g 50s, 50s, free
local function Money(c)
  c = math.floor((tonumber(c) or 0) + 0.5)
  if c <= 0 then return "free" end
  local g, s, k = math.floor(c / 10000), math.floor(c / 100) % 100, c % 100
  local t = {}
  if g > 0 then t[#t + 1] = g .. "g" end
  if s > 0 then t[#t + 1] = s .. "s" end
  if k > 0 then t[#t + 1] = k .. "c" end
  return table.concat(t, " ")
end

-- what a player types as a price: "5", "2.5", "5g", "50s", "2g 50s", "free"; nil when it is none of these
local function ParsePrice(text)
  text = tostring(text or ""):lower():gsub("^%s+", ""):gsub("%s+$", "")
  if text == "free" or text == "0" or text == "" then return text ~= "" and 0 or nil end
  local n = text:match("^(%d+[%.,]?%d*)$")
  if n then
    local c = math.floor(tonumber((n:gsub(",", "."))) * 10000 + 0.5)
    if c <= D.maxPrice then return c end
    return nil
  end
  local p = P.Prices(text)
  if p[1] then return p[1].copper end
  return nil
end
M.Money, M.ParsePrice = Money, ParsePrice

---------------------------------------------------------------- saved data
-- Everything is account wide and nothing in it names a character or a realm: settings, prices, the messages, the totals, and the
-- names of players you chose to ignore yourself.
local DEFAULTS = {
  watch = true,
  ch = { general = true, trade = true, services = true, lfg = true, other = false, say = true, yell = true, whisper = true },
  expire = 4,                         -- minutes a request stays in the list
  price = 50000,                      -- copper: 5g
  prices = {},                        -- [city key] = copper, for cities with their own price
  discount = 0,                       -- percent off for friends and guild members
  msg = "Hi {name}, a portal to {dest} is {price}. Accept my group invite and trade me the gold, then I will open it.",
  ask = "Hi {name}, which city do you want to go to? A portal is {price}.",
  invite = "quote",                   -- "quote": invite when the price is sent, "pay": invite after they paid, "never"
  kick = false, kickAfter = 45,       -- remove the customers who were invited from the group after their portal
  onlyKnown = true, hideFree = false, unknown = true, skipHere = true, hereOnly = false,
  sound = true, soundHidden = false, paySound = true, chatLine = false, flash = false,
  queueShow = true, queueRows = 6, alpha = 1, tradeHint = true, runeWarn = 3,
}
local db, cfg
local function CopyDefault(v)
  if type(v) ~= "table" then return v end
  local c = {}
  for a, b in pairs(v) do c[a] = CopyDefault(b) end
  return c
end

local classFile, isMage = "UNKNOWN", false
local myKey                                        -- the lower case short name of this character; used to skip your own chat lines, never saved
local session = { portals = 0, customers = 0, gold = 0, runes = 0, quotes = 0 }
local runeWarned = false

local function Today() return (date and date("%Y-%m-%d")) or "today" end

local function InitDB()
  MagePortalsDB = MagePortalsDB or {}
  db = MagePortalsDB
  db.cfg = db.cfg or {}
  for k, v in pairs(DEFAULTS) do if db.cfg[k] == nil then db.cfg[k] = CopyDefault(v) end end
  for k, v in pairs(DEFAULTS.ch) do if db.cfg.ch[k] == nil then db.cfg.ch[k] = v end end
  cfg = db.cfg
  db.ignore = db.ignore or {}
  db.stats = db.stats or {}
  db.stats.all = db.stats.all or {}
  db.stats.days = db.stats.days or {}
  -- keep the last 60 days
  local n = 0
  for _ in pairs(db.stats.days) do n = n + 1 end
  if n > 60 then
    local keys = {}
    for k in pairs(db.stats.days) do keys[#keys + 1] = k end
    table.sort(keys)
    for i = 1, n - 60 do db.stats.days[keys[i]] = nil end
  end
  local name, token = UnitClass("player")
  classFile = token or "UNKNOWN"
  isMage = classFile == "MAGE"
  local un = UnitName and UnitName("player")
  if type(un) == "string" and not IsSecret(un) then myKey = un:lower() end
end

local function Bump(what, n)
  n = n or 1
  session[what] = (session[what] or 0) + n
  local a = db.stats.all; a[what] = (a[what] or 0) + n
  local day = db.stats.days[Today()]
  if not day then day = {}; db.stats.days[Today()] = day end
  day[what] = (day[what] or 0) + n
end
function M.Stats()
  local day = db and db.stats.days[Today()] or {}
  return session, day, db and db.stats.all or {}
end

---------------------------------------------------------------- the game around us
local function Locked()
  if C_ChatInfo and C_ChatInfo.InChatMessagingLockdown then
    local ok, r = pcall(C_ChatInfo.InChatMessagingLockdown)
    if ok and r then return true end
  end
  return false
end

local function ShortName(name)
  if type(name) ~= "string" then return "" end
  if Ambiguate then
    local ok, r = pcall(Ambiguate, name, "short")
    if ok and type(r) == "string" and not IsSecret(r) then return r end
  end
  return (name:gsub("%-.*$", ""))
end

local function MyFaction()
  local f = UnitFactionGroup and UnitFactionGroup("player")
  if type(f) == "string" and (f == "Alliance" or f == "Horde") then return f end
  return nil
end

-- the capital the mage stands in (English client names), as a key, or nil
local function MyCity()
  local z = GetRealZoneText and GetRealZoneText() or nil
  if (type(z) ~= "string" or z == "") and GetZoneText then z = GetZoneText() end
  if type(z) ~= "string" then return nil end
  for _, d in ipairs(D.dest) do if d.city == z then return d.key end end
  return nil
end
M.MyCity = MyCity

-- which portals the mage has learned. When none is found (a different spell id on this client, or a mage below level 40) the
-- addon does not filter: it never hides requests because of a lookup that may be wrong.
local known, anyKnown = {}, false
local function SpellKnown(id)
  local fs = {}
  if IsPlayerSpell then fs[#fs + 1] = IsPlayerSpell end
  if C_SpellBook and C_SpellBook.IsSpellKnown then fs[#fs + 1] = C_SpellBook.IsSpellKnown end
  if IsSpellKnown then fs[#fs + 1] = IsSpellKnown end
  for _, f in ipairs(fs) do
    local ok, r = pcall(f, id)
    if ok and r then return true end
  end
  return false
end
local function ScanSpells()
  anyKnown = false
  for _, d in ipairs(D.dest) do
    local k = false
    for _, id in ipairs(d.spells) do if SpellKnown(id) then k = true end end
    known[d.key] = k
    if k then anyKnown = true end
  end
end
function M.CanCast(key)
  if not anyKnown then return true end
  return known[key] == true
end
function M.SpellsFound() return anyKnown end
function M.Known(key) return known[key] == true end

local function FreeRunes()
  if not D.freeSpell then return false end
  return SpellKnown(D.freeSpell)
end
function M.Runes()
  local n = 0
  if C_Item and C_Item.GetItemCount then n = C_Item.GetItemCount(D.rune) or 0
  elseif GetItemCount then n = GetItemCount(D.rune) or 0 end
  return n, FreeRunes()
end

local function GameIgnored(name, guid)
  if C_FriendList then
    if guid and not IsSecret(guid) and C_FriendList.IsIgnoredByGuid then
      local ok, r = pcall(C_FriendList.IsIgnoredByGuid, guid)
      if ok and r then return true end
    end
    if C_FriendList.IsIgnored then
      local ok, r = pcall(C_FriendList.IsIgnored, name)
      if ok and r then return true end
    end
  end
  return false
end

local function IsFriendOrGuild(guid)
  if not guid or IsSecret(guid) then return false end
  if C_FriendList and C_FriendList.IsFriend then
    local ok, r = pcall(C_FriendList.IsFriend, guid)
    if ok and r then return true end
  end
  if IsGuildMember then
    local ok, r = pcall(IsGuildMember, guid)
    if ok and r then return true end
  end
  return false
end

local function ClassOf(guid)
  if not guid or IsSecret(guid) or not GetPlayerInfoByGUID then return nil end
  local ok, _, class = pcall(GetPlayerInfoByGUID, guid)
  if ok and type(class) == "string" then return class end
  return nil
end

---------------------------------------------------------------- the requests
local reqs, byKey = {}, {}
local nextId = 1
local listeners = {}
function M.Listen(fn) listeners[#listeners + 1] = fn end
local function Changed() for _, fn in ipairs(listeners) do fn() end end
M.Changed = Changed
M.IsVisible = function() return false end            -- the windows say whether one of them is on screen

local function Remove(r)
  for i, x in ipairs(reqs) do if x == r then table.remove(reqs, i); break end end
  if byKey[r.key] == r then byKey[r.key] = nil end
end

local function Prune()
  if not cfg then return end
  local now = Now()
  local life = (cfg.expire or 4) * 60
  for i = #reqs, 1, -1 do
    local r = reqs[i]
    local limit = life
    if r.state == "quoted" or r.state == "paid" then limit = math.max(life * 2, 480) end
    local dead
    if r.state == "done" then dead = now - (r.castAt or r.t) > 90
    else dead = now - r.t > limit end
    if dead or r.dismissed then
      table.remove(reqs, i)
      if byKey[r.key] == r then byKey[r.key] = nil end
    end
  end
end

local RANK = { paid = 0, new = 2, quoted = 3, done = 4 }
local function Rank(r)
  if r.state == "paid" then return 0 end
  if r.replied and r.state ~= "done" then return 1 end
  return RANK[r.state] or 2
end
local function Here(r) return r.isLocal or (r.from and r.from == MyCity()) or false end

function M.Sorted()
  Prune()
  local out = {}
  for _, r in ipairs(reqs) do out[#out + 1] = r end
  table.sort(out, function(a, b)
    local ra, rb = Rank(a), Rank(b)
    if ra ~= rb then return ra < rb end
    local ha, hb = Here(a), Here(b)
    if ha ~= hb then return ha end
    if a.t0 ~= b.t0 then return a.t0 < b.t0 end
    return a.id < b.id
  end)
  return out
end
function M.Here(r) return Here(r) end

-- how many are waiting for a price, and how many in all
function M.Counts()
  Prune()
  local waiting, open = 0, 0
  for _, r in ipairs(reqs) do
    if r.state ~= "done" then open = open + 1 end
    if r.state == "new" or r.state == "paid" then waiting = waiting + 1 end
  end
  return waiting, open
end

local function FindReq(name, guid)
  if guid and not IsSecret(guid) then
    for _, r in ipairs(reqs) do if r.guid and r.guid == guid then return r end end
  end
  if type(name) ~= "string" or IsSecret(name) then return nil end
  return byKey[ShortName(name):lower()]
end

---------------------------------------------------------------- alerts
local lastSound = 0
local function PlayKind(kind)
  if not PlaySound then return end
  local id
  local K = SOUNDKIT or {}
  if kind == "paid" then id = K.READY_CHECK or 8960 else id = K.TELL_MESSAGE or 3081 end
  pcall(PlaySound, id)
end
local function Alert(r, why)
  if not cfg then return end
  local vis = M.IsVisible()
  if cfg.chatLine then
    local d = r.dest and D.byKey[r.dest] and D.byKey[r.dest].name or "a portal"
    say(("%s %s: %s (%s)"):format(r.short, why == "again" and "asks again for" or "asks for", d, r.where or "chat"))
  end
  local now = Now()
  if cfg.sound and (vis or cfg.soundHidden) and now - lastSound > 8 then lastSound = now; PlayKind("request") end
  if cfg.flash and FlashClientIcon then pcall(FlashClientIcon) end
end

---------------------------------------------------------------- the market: what other mages ask
local adverts = {}                        -- [city key][sender key] = { price, t }
local function NoteAdvert(senderKey, res)
  local faction = MyFaction()
  for _, a in ipairs(res.ads) do
    local d = D.byKey[a.key]
    if d and (not faction or d.faction == faction) then
      adverts[a.key] = adverts[a.key] or {}
      adverts[a.key][senderKey] = { price = a.price, t = Now() }
    end
  end
end
-- the middle price of the mages who offered this city in the last half hour
function M.Market(key)
  local list, now = {}, Now()
  for sk, a in pairs(adverts[key] or {}) do
    if now - a.t > 1800 then adverts[key][sk] = nil else list[#list + 1] = a.price end
  end
  if #list == 0 then return nil, 0 end
  table.sort(list)
  local mid = (#list % 2 == 1) and list[(#list + 1) / 2] or math.floor((list[#list / 2] + list[#list / 2 + 1]) / 2)
  return mid, #list
end

---------------------------------------------------------------- prices and messages
function M.BasePrice(key)
  local p = key and cfg.prices[key]
  if type(p) == "number" then return p end
  return cfg.price
end
function M.PriceFor(key, r)
  local p = M.BasePrice(key)
  if r and r.friend and (cfg.discount or 0) > 0 then p = math.floor(p * (100 - cfg.discount) / 100 + 0.5) end
  return p
end
function M.SetPrice(key, copper)
  copper = math.max(0, math.min(D.maxPrice, math.floor(tonumber(copper) or 0)))
  if key then cfg.prices[key] = copper else cfg.price = copper end
  Changed()
  return copper
end
function M.ClearPrice(key) cfg.prices[key] = nil; Changed() end

local function Fill(template, r)
  local price = r.dest and M.PriceFor(r.dest, r) or M.PriceFor(nil, r)
  local d = r.dest and D.byKey[r.dest]
  local city = MyCity()
  local map = {
    name = r.short, dest = d and d.name or "?", price = Money(price),
    city = city and D.byKey[city].name or "here", from = r.from and D.byKey[r.from] and D.byKey[r.from].name or "",
  }
  map.where = map.city
  local out = tostring(template or ""):gsub("{(%a+)}", function(k) return map[k:lower()] end)
  return out
end
M.Fill = Fill

---------------------------------------------------------------- adding requests
local function Shorten(text)
  text = text:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", ""):gsub("|H.-|h(.-)|h", "%1"):gsub("%s+", " ")
  if #text > 140 then text = text:sub(1, 137) .. "..." end
  return text
end

local function ChannelKind(name, base)
  local s = ((type(base) == "string" and base ~= "" and base) or (type(name) == "string" and name) or ""):lower()
  for _, k in ipairs(D.channelKinds) do
    for _, m in ipairs(k.match) do if s:find(m, 1, true) then return k.id end end
  end
  return "other"
end

local function ChooseDest(res)
  if #res.dests == 0 then return nil end
  local faction = MyFaction()
  for _, k in ipairs(res.dests) do
    local d = D.byKey[k]
    if d and (not faction or d.faction == faction) then return k end
  end
  return false                                       -- they asked for a city of the other side
end

-- a = { text, sender, guid, where (label), kindId, isLocal, whisper, mock }; returns the row, or nil and the reason
local function Consider(a)
  if not (cfg and cfg.watch and isMage) then return nil, "not watching" end
  local text, sender = a.text, a.sender
  if type(text) ~= "string" or type(sender) ~= "string" or sender == "" then return nil, "no text" end
  local short = ShortName(sender)
  local key = short:lower()
  if key == "" then return nil, "no name" end
  if key == myKey and not a.mock then return nil, "that is you" end
  if a.mock then key = "~" .. key end                              -- a sample row can never be mixed up with a real player
  local res = P.Parse(text, { whisper = a.whisper })
  if res.kind == "advert" then NoteAdvert(key, res); return nil, "advert" end
  if res.kind ~= "request" then return nil, "no request" end
  if db.ignore[key] then return nil, "ignored by you" end
  if not a.mock and GameIgnored(sender, a.guid) then return nil, "on your ignore list" end
  local dest = ChooseDest(res)
  if dest == false then return nil, "a city of the other side" end
  if dest and cfg.skipHere and dest == MyCity() then return nil, "you are standing in that city" end
  if dest and cfg.onlyKnown and not M.CanCast(dest) then return nil, "you have not learned that portal" end
  if not dest and not cfg.unknown then return nil, "no city named" end
  if res.free and cfg.hideFree then return nil, "asks for a free portal" end
  if cfg.hereOnly and res.from and res.from ~= MyCity() then return nil, "asked from another city" end

  local now = Now()
  local r = byKey[key]
  if r and r.state == "done" and now - (r.castAt or r.t) > 20 then Remove(r); r = nil end      -- served, and asking again: a new request
  local alert
  if r then
    local first = r.count
    r.t = now; r.count = r.count + 1; r.text = Shorten(text)
    if dest and dest ~= r.dest and r.state ~= "paid" and r.state ~= "done" then
      r.dest = dest
      if r.state == "quoted" then r.state = "new"; r.quotedAt = nil; r.price = nil; r.replied = nil end
    end
    if res.from then r.from = res.from end
    if res.offer then r.offer = res.offer end
    if res.free then r.free = true end
    if res.tip then r.tip = true end
    if a.guid and not IsSecret(a.guid) then r.guid = a.guid end
    if r.state ~= "done" and now - (r.alertAt or 0) > 45 then alert = "again" end
  else
    r = { id = nextId, name = sender, short = short, key = key, guid = (a.guid and not IsSecret(a.guid)) and a.guid or nil,
          dest = dest, dests = res.dests, from = res.from, where = a.where, kindId = a.kindId, isLocal = a.isLocal and true or false,
          text = Shorten(text), offer = res.offer, free = res.free, tip = res.tip, t0 = now, t = now, count = 1, state = "new",
          paid = 0, mock = a.mock }
    nextId = nextId + 1
    r.class = ClassOf(r.guid)
    r.friend = IsFriendOrGuild(r.guid)
    reqs[#reqs + 1] = r
    byKey[key] = r
    alert = "new"
  end
  if a.where and (r.where ~= a.where) then r.where = a.where; r.kindId = a.kindId; r.isLocal = r.isLocal or (a.isLocal and true or false) end
  if alert then r.alertAt = now; Alert(r, alert) end
  Changed()
  return r
end
M.Consider = Consider

---------------------------------------------------------------- group
local function GroupHas(short)
  short = short:lower()
  local n = GetNumGroupMembers and GetNumGroupMembers() or 0
  for i = 1, math.max(0, n - 1) do
    local un = UnitName and UnitName("party" .. i)
    if type(un) == "string" and not IsSecret(un) and un:lower() == short then return true end
  end
  return false
end
local function RefreshGroup()
  for _, r in ipairs(reqs) do
    local was = r.inGroup
    r.inGroup = GroupHas(r.short)
    if r.inGroup and not was then r.joinedAt = Now() end
  end
  Changed()
end
function M.GroupState()
  local n = GetNumGroupMembers and GetNumGroupMembers() or 0
  local inGroup = IsInGroup and IsInGroup() or n > 1
  local leader = (not inGroup) or (UnitIsGroupLeader and UnitIsGroupLeader("player")) or false
  local raid = IsInRaid and IsInRaid() or false
  return { size = math.max(1, n), inGroup = inGroup, leader = leader and true or false, full = (not raid) and n >= 5, raid = raid }
end

local lastInvite
function M.Invite(r)
  if not r or r.mock then return false, "sample request" end
  local g = M.GroupState()
  if g.inGroup and not g.leader then r.note = "you are not the leader"; Changed(); return false, "you are not the group leader" end
  if g.full then r.note = "your group is full"; Changed(); return false, "your group is full" end
  if r.inGroup then return false, "already in your group" end
  local f = (C_PartyInfo and C_PartyInfo.InviteUnit) or InviteUnit
  if not f then return false, "no invite function" end
  local ok = pcall(f, r.name)
  if not ok then r.note = "invite failed"; Changed(); return false, "the invite failed" end
  r.invited, r.inviteAt, r.invite, r.note = true, Now(), "sent", nil
  lastInvite = { key = r.key, t = Now() }
  Changed()
  return true
end
function M.Uninvite(r)
  if not r or r.mock then return false end
  local g = M.GroupState()
  if not g.inGroup or not g.leader then return false end
  local f = (C_PartyInfo and C_PartyInfo.UninviteUnit) or UninviteUnit
  if not f then return false end
  local ok = pcall(f, r.name)
  return ok
end

---------------------------------------------------------------- the whisper with the price
local function Send(msg, name)
  if #msg > 255 then msg = msg:sub(1, 255) end
  local ok, err = pcall(SendChatMessage, msg, "WHISPER", nil, name)
  return ok, err
end

-- force: send again although the price was sent a moment ago
function M.Quote(r, force)
  if not r then return false end
  if r.state == "done" and not force then return false, "that one is done" end
  if r.state == "paid" and not force then return false, "paid: cast the portal" end
  local now = Now()
  if r.quotedAt and now - r.quotedAt < 30 and not force then
    return false, ("the price went to %s %d seconds ago (Shift-click sends it again)"):format(r.short, math.floor(now - r.quotedAt))
  end
  if not r.mock and Locked() then return false, "chat is locked right now (instance or boss fight): try again afterwards" end
  local msg = Fill(r.dest and cfg.msg or cfg.ask, r)
  local price = M.PriceFor(r.dest, r)
  if r.mock then
    say(("(sample) whisper to %s: %s"):format(r.short, msg))
  else
    local ok, err = Send(msg, r.name)
    if not ok then return false, "the whisper failed: " .. tostring(err) end
  end
  r.quotedAt, r.price, r.replied, r.replyText = now, price, nil, nil
  if r.state == "new" then r.state = "quoted" end
  r.t = now
  Bump("quotes")
  if cfg.invite == "quote" and r.dest then
    local ok, why = M.Invite(r)
    if not ok and why and why ~= "already in your group" and why ~= "sample request" then say(("%s: not invited (%s)."):format(r.short, why)) end
  end
  Changed()
  return true
end

-- the first request that still waits for a price: the key binding and /mport next use it
function M.Next()
  for _, r in ipairs(M.Sorted()) do
    if r.state == "new" and not r.gone then return r end
  end
  return nil
end

function M.Dismiss(r)
  if not r then return end
  r.dismissed = true
  Prune()
  Changed()
end
function M.IgnorePlayer(r)
  if not r then return end
  db.ignore[r.key] = true
  r.dismissed = true
  Prune()
  say(r.short .. " is on your list of ignored players (/mport unignore NAME takes them off).")
  Changed()
end
function M.Ignored() return db.ignore end

function M.Whisper(r)
  if not r then return end
  local text = "/w " .. r.name .. " "
  local f = (ChatFrameUtil and ChatFrameUtil.OpenChat) or ChatFrame_OpenChat
  if f then pcall(f, text) end
end

---------------------------------------------------------------- what the row says
function M.StateText(r)
  if r.gone then return "left", "dim" end
  if r.state == "done" then return "done", "dim" end
  if r.state == "paid" then return "PAID: cast it", "good" end
  if r.replied then return "replied!", "pink" end
  if r.state == "quoted" then
    local t = "price sent " .. Money(r.price or 0)
    if r.short_pay then t = "short by " .. Money(r.short_pay) end
    if r.invite == "declined" then t = t .. " (declined)" elseif r.inGroup then t = t .. " (in group)" end
    return t, "gold"
  end
  if r.note then return r.note, "bad" end
  return "new", "head"
end

function M.Age(r) return math.max(0, Now() - (r.t0 or Now())) end

---------------------------------------------------------------- payment: the trade window
local trade
local function TradePartner()
  local name, guid
  local ok, n, g = pcall(function() return UnitName("NPC"), UnitGUID and UnitGUID("NPC") end)
  if ok and type(n) == "string" and not IsSecret(n) and n ~= "" then name = n end
  if ok and type(g) == "string" and not IsSecret(g) then guid = g end
  if not name and TradeFrameRecipientNameText and TradeFrameRecipientNameText.GetText then
    local ok2, t = pcall(TradeFrameRecipientNameText.GetText, TradeFrameRecipientNameText)
    if ok2 and type(t) == "string" and not IsSecret(t) and t ~= "" then name = t end
  end
  return name, guid
end
local function TargetMoney()
  local ok, m = pcall(GetTargetTradeMoney)
  if ok and type(m) == "number" and not IsSecret(m) then return m end
  return 0
end
function M.Trade() return trade end

local function Late(delay, fn) if C_Timer and C_Timer.After then C_Timer.After(delay, fn) end end

local function Credit(name, guid, copper)
  if copper <= 0 then return end
  local now = Now()
  local r = FindReq(name, guid)
  if not r then
    -- somebody in your group who is not on the list (the request ran out meanwhile): still your income
    if name and GroupHas(ShortName(name)) then Bump("gold", copper); if cfg.paySound then PlayKind("paid") end; Changed() end
    return
  end
  local was = r.paid or 0
  r.paid = was + copper; r.paidAt = now; r.t = now
  Bump("gold", copper)
  if not r.counted then r.counted = true; Bump("customers") end
  local need = r.price or M.PriceFor(r.dest, r)
  if r.state ~= "done" then
    if r.paid >= need then r.state = "paid"; r.short_pay = nil
      if cfg.paySound then PlayKind("paid") end
    else r.short_pay = need - r.paid end
  end
  if r.state == "paid" and cfg.invite == "pay" and not r.inGroup then M.Invite(r) end
  Changed()
end

---------------------------------------------------------------- the cast
local spellDest = {}
for _, d in ipairs(D.dest) do for _, id in ipairs(d.spells) do spellDest[id] = d.key end end
local function DestOfSpell(id)
  if type(id) ~= "number" or IsSecret(id) then return nil end
  if spellDest[id] then return spellDest[id] end
  local name
  if C_Spell and C_Spell.GetSpellName then local ok, r = pcall(C_Spell.GetSpellName, id); if ok then name = r end
  elseif GetSpellInfo then local ok, r = pcall(GetSpellInfo, id); if ok then name = r end end
  if type(name) == "string" and not IsSecret(name) then
    for _, d in ipairs(D.dest) do if d.spell == name then return d.key end end
  end
  return nil
end

local function OnCast(spellID)
  local key = DestOfSpell(spellID)
  if not key then return end
  Prune()
  local now = Now()
  Bump("portals")
  Bump("city_" .. key)
  if not FreeRunes() then Bump("runes") end
  local served = {}
  for _, r in ipairs(reqs) do
    if r.dest == key and r.state ~= "done" and (r.state == "paid" or r.inGroup) then
      r.state, r.castAt, r.t = "done", now, now
      if not r.counted then r.counted = true; Bump("customers") end
      served[#served + 1] = r
    end
  end
  if cfg.kick and #served > 0 then
    Late(cfg.kickAfter or 45, function()
      for _, r in ipairs(served) do
        if r.invited and r.inGroup then M.Uninvite(r) end
      end
    end)
  end
  Changed()
end
M.OnCast = OnCast

---------------------------------------------------------------- system messages: what became of an invite
local function Pat(g)
  if type(g) ~= "string" then return nil end
  g = g:gsub("([%^%$%(%)%%%.%[%]%*%+%-%?])", "%%%1"):gsub("%%%%s", "(.+)")
  return "^" .. g .. "$"
end
local SYS = {}
local function AddSys(global, fn)
  local p = Pat(_G[global])
  if p then SYS[#SYS + 1] = { p, fn } end
end
local function ByName(n) return type(n) == "string" and byKey[ShortName(n):lower()] or nil end
local function SetupSystem()
  SYS = {}
  AddSys("ERR_ALREADY_IN_GROUP_S", function(n) local r = ByName(n); if r then r.invite, r.note = "busy", "in another group"; Changed() end end)
  AddSys("ERR_DECLINE_GROUP_S", function(n) local r = ByName(n); if r then r.invite = "declined"; Changed() end end)
  AddSys("ERR_CHAT_PLAYER_NOT_FOUND_S", function(n) local r = ByName(n); if r then r.gone, r.note = true, "left"; Changed() end end)
  AddSys("ERR_JOINED_GROUP_S", function(n) local r = ByName(n); if r then r.inGroup, r.joinedAt, r.invite = true, Now(), "joined"; Changed() end end)
  AddSys("ERR_LEFT_GROUP_S", function(n) local r = ByName(n); if r then r.inGroup = false; Changed() end end)
end
local function OnSystem(msg)
  if type(msg) ~= "string" or IsSecret(msg) then return end
  for _, s in ipairs(SYS) do
    local a = msg:match(s[1])
    if a then s[2](a); return end
  end
  if lastInvite and Now() - lastInvite.t < 5 then
    local r = byKey[lastInvite.key]
    if r then
      if ERR_GROUP_FULL and msg == ERR_GROUP_FULL then r.note = "your group is full"; Changed()
      elseif ERR_NOT_LEADER and msg == ERR_NOT_LEADER then r.note = "you are not the leader"; Changed() end
    end
  end
end

---------------------------------------------------------------- chat
local function ChannelWanted(kindId)
  if kindId == "general" or kindId == "trade" or kindId == "services" or kindId == "lfg" or kindId == "other" then return cfg.ch[kindId] end
  return cfg.ch[kindId]
end

local function OnChat(e, text, sender, channelName, guid, baseName)
  if not cfg or not cfg.watch then return end
  if IsSecret(text) or IsSecret(sender) then return end            -- the game hides chat during encounters and in instances
  if type(text) ~= "string" or type(sender) ~= "string" then return end
  local kindId, where, isLocal
  if e == "CHAT_MSG_CHANNEL" then
    kindId = ChannelKind(channelName, baseName)
    if not ChannelWanted(kindId) then return end
    where = ({ general = "General", trade = "Trade", services = "Services", lfg = "LFG" })[kindId]
    if not where then
      where = type(baseName) == "string" and baseName ~= "" and baseName:gsub(" %- .*$", "") or "Channel"
    end
    isLocal = kindId == "general"
  elseif e == "CHAT_MSG_SAY" then
    if not cfg.ch.say then return end
    kindId, where, isLocal = "say", "Say", true
  elseif e == "CHAT_MSG_YELL" then
    if not cfg.ch.yell then return end
    kindId, where, isLocal = "yell", "Yell", true
  elseif e == "CHAT_MSG_WHISPER" then
    -- a reply to a price you sent?
    local r = FindReq(sender, guid)
    if r and r.state ~= "done" then
      r.replied, r.replyAt, r.replyText, r.t = true, Now(), Shorten(text), Now()
      if cfg.sound and (M.IsVisible() or cfg.soundHidden) then PlayKind("request") end
      Changed()
    end
    if not cfg.ch.whisper then return end
    kindId, where = "whisper", "Whisper"
    local rr = Consider({ text = text, sender = sender, guid = guid, where = where, kindId = kindId, whisper = true })
    if rr and r then rr.replied = true end
    return
  else return end
  Consider({ text = text, sender = sender, guid = guid, where = where, kindId = kindId, isLocal = isLocal })
end

---------------------------------------------------------------- events
local ev = CreateFrame("Frame")
local function Reg(e) pcall(ev.RegisterEvent, ev, e) end
local function Unreg(e) pcall(ev.UnregisterEvent, ev, e) end
local CHAT_EVENTS = { "CHAT_MSG_CHANNEL", "CHAT_MSG_SAY", "CHAT_MSG_YELL", "CHAT_MSG_WHISPER" }
local function RefreshEvents()
  for _, e in ipairs(CHAT_EVENTS) do
    if cfg and cfg.watch and isMage then Reg(e) else Unreg(e) end
  end
end
M.RefreshEvents = RefreshEvents

function M.SetWatch(on)
  cfg.watch = on and true or false
  RefreshEvents()
  Changed()
end

local function CheckRunes()
  if not cfg then return end
  local n, free = M.Runes()
  if free or (cfg.runeWarn or 0) <= 0 then runeWarned = false; return end
  if n < cfg.runeWarn then
    if not runeWarned then
      runeWarned = true
      say(("only %d Rune%s of Portals left. A vendor sells them (Mage Reagents can buy them for you)."):format(n, n == 1 and "" or "s"))
    end
  else runeWarned = false end
end

local refreshQueued = false
local function RefreshLater()
  if refreshQueued then return end
  refreshQueued = true
  Late(0.3, function() refreshQueued = false; Changed() end)
end

local ready = false
ev:SetScript("OnEvent", function(_, e, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11, a12)
  if e == "PLAYER_LOGIN" then
    InitDB()
    SetupSystem()
    ScanSpells()
    ready = true
    if isMage then
      for _, x in ipairs({ "CHAT_MSG_SYSTEM", "GROUP_ROSTER_UPDATE", "TRADE_SHOW", "TRADE_CLOSED", "TRADE_ACCEPT_UPDATE", "TRADE_MONEY_CHANGED",
                           "UI_INFO_MESSAGE", "BAG_UPDATE_DELAYED", "SPELLS_CHANGED", "PLAYER_LEVEL_UP", "ZONE_CHANGED_NEW_AREA" }) do Reg(x) end
      pcall(ev.RegisterUnitEvent, ev, "UNIT_SPELLCAST_SUCCEEDED", "player")
      RefreshEvents()
    end
    if M.OnReady then M.OnReady() end
    CheckRunes()
    return
  end
  if not ready or not isMage then return end
  if e == "CHAT_MSG_CHANNEL" then OnChat(e, a1, a2, a4, a12, a9)
  elseif e == "CHAT_MSG_SAY" or e == "CHAT_MSG_YELL" or e == "CHAT_MSG_WHISPER" then OnChat(e, a1, a2, nil, a12)
  elseif e == "CHAT_MSG_SYSTEM" then OnSystem(a1)
  elseif e == "GROUP_ROSTER_UPDATE" then RefreshGroup()
  elseif e == "TRADE_SHOW" then
    local name, guid = TradePartner()
    trade = { name = name, guid = guid, money = 0, t = Now() }
    if M.OnTrade then M.OnTrade() end
  elseif e == "TRADE_MONEY_CHANGED" or e == "TRADE_ACCEPT_UPDATE" then
    if not trade then
      local name, guid = TradePartner()
      trade = { name = name, guid = guid, money = 0, t = Now() }
    end
    trade.money = TargetMoney()
    if M.OnTrade then M.OnTrade() end
  elseif e == "UI_INFO_MESSAGE" then
    local msg = (type(a2) == "string" and a2) or nil
    if msg and not IsSecret(msg) and ERR_TRADE_COMPLETE and msg == ERR_TRADE_COMPLETE and trade then
      Credit(trade.name, trade.guid, trade.money or 0)
      trade.money = 0
    end
  elseif e == "TRADE_CLOSED" then
    -- (the payment is credited when the game says the trade is complete, which may come just before or after this)
    local t = trade
    Late(1, function() if trade == t then trade = nil; if M.OnTrade then M.OnTrade() end end end)
  elseif e == "UNIT_SPELLCAST_SUCCEEDED" then
    if a1 == "player" then OnCast(a3) end
  elseif e == "BAG_UPDATE_DELAYED" then
    CheckRunes(); RefreshLater()
  elseif e == "SPELLS_CHANGED" or e == "PLAYER_LEVEL_UP" then
    ScanSpells(); RefreshLater()
  elseif e == "ZONE_CHANGED_NEW_AREA" then
    RefreshLater()
  end
end)
ev:RegisterEvent("PLAYER_LOGIN")

function M.Ready() return ready and isMage end
function M.IsMage() return isMage end
function M.Cfg() return cfg end
function M.DB() return db end

---------------------------------------------------------------- sample requests (for a look at the window, and to try the buttons)
function M.Mock()
  local f = MyFaction()
  local a = (f == "Horde") and { "OG", "UC", "TB" } or { "SW", "IF", "DA" }
  local lines = {
    { "Aldric", "WTB port to " .. D.byKey[a[1]].name .. " pls, will tip 5g", "Trade", "trade" },
    { "Brynn", "LF mage port " .. a[2] .. "?", "General", "general" },
    { "Corvin", "any mage port to " .. D.byKey[a[3]].name .. "? 3g", "Services", "services" },
  }
  local out = {}
  for _, l in ipairs(lines) do
    local r = Consider({ text = l[2], sender = l[1], where = l[3], kindId = l[4], isLocal = l[4] == "general", mock = true, guid = nil })
    out[#out + 1] = r
  end
  return out
end

---------------------------------------------------------------- slash
local function FindByText(text)
  text = tostring(text or ""):lower():gsub("^%s+", ""):gsub("%s+$", "")
  if text == "" then return nil end
  local list = M.Sorted()
  local n = tonumber(text)
  if n and list[n] then return list[n] end
  for _, r in ipairs(list) do if r.key == text then return r end end
  local hit
  for _, r in ipairs(list) do if r.key:find(text, 1, true) == 1 then if hit then return nil end hit = r end end
  return hit
end

local function DestFromWord(word)
  word = tostring(word or ""):lower()
  for _, d in ipairs(D.dest) do
    if d.key:lower() == word or d.name:lower():gsub(" ", "") == word:gsub(" ", "") then return d.key end
    for _, n in ipairs(d.short) do if n == word then return d.key end end
  end
  return nil
end

local function ListInChat()
  local list = M.Sorted()
  if #list == 0 then say("nobody is asking for a portal right now."); return end
  for i, r in ipairs(list) do
    local d = r.dest and D.byKey[r.dest]
    local st = M.StateText(r)
    say(("%d. %s - %s - %s%s - %s"):format(i, r.short, d and d.name or "city not named", r.where or "chat",
      r.offer and (", offers " .. Money(r.offer)) or "", st))
  end
end

SLASH_MAGEPORTALS1 = "/mport"
SLASH_MAGEPORTALS2 = "/mageportals"
SlashCmdList["MAGEPORTALS"] = function(msg)
  if not ready then say("not ready yet: try again after the game has loaded."); return end
  local cmd, rest = (msg or ""):match("^(%S*)%s*(.-)%s*$")
  cmd = (cmd or ""):lower()
  if not isMage and cmd ~= "help" then say("Mage Portals is for mages: this character is not one, so nothing is watched."); return end
  if cmd == "" then
    if M.ToggleWindow then M.ToggleWindow() end
  elseif cmd == "queue" or cmd == "q" then
    if M.ToggleQueue then M.ToggleQueue() end
  elseif cmd == "on" or cmd == "off" or cmd == "watch" then
    local on
    if cmd == "watch" then on = not cfg.watch else on = (cmd == "on") end
    M.SetWatch(on)
    say("watching the chat is " .. (cfg.watch and "on." or "off."))
  elseif cmd == "list" then
    ListInChat()
  elseif cmd == "next" then
    local r = M.Next()
    if not r then say("no request is waiting for a price."); return end
    local ok, why = M.Quote(r)
    say(ok and ("price sent to " .. r.short .. ".") or tostring(why))
  elseif cmd == "quote" or cmd == "send" then
    local r = FindByText(rest)
    if not r then say("use /mport quote NUMBER or NAME (the number is the one /mport list shows)."); return end
    local ok, why = M.Quote(r, true)
    say(ok and ("price sent to " .. r.short .. ".") or tostring(why))
  elseif cmd == "price" then
    local a, b = rest:match("^(%S+)%s+(.+)$")
    local key = a and DestFromWord(a)
    if key then
      local c = ParsePrice(b)
      if not c then say("could not read the price: try 5, 2.5, 5g or 50s."); return end
      M.SetPrice(key, c); say(("%s now costs %s."):format(D.byKey[key].name, Money(c)))
    elseif rest == "" then
      say("default price " .. Money(cfg.price))
      for _, d in ipairs(D.dest) do
        if not MyFaction() or d.faction == MyFaction() then say(("  %s: %s%s"):format(d.name, Money(M.BasePrice(d.key)), cfg.prices[d.key] and "" or " (default)")) end
      end
    else
      local c = ParsePrice(rest)
      if not c then say("could not read the price: try /mport price 5, /mport price 2.5 or /mport price sw 4."); return end
      M.SetPrice(nil, c); say("the default price is now " .. Money(c) .. ".")
    end
  elseif cmd == "msg" or cmd == "ask" then
    local field = (cmd == "msg") and "msg" or "ask"
    if rest == "" then
      say((field == "msg" and "message with the city: " or "message without a city: ") .. cfg[field])
      say("words you can use: {name} {dest} {price} {city} {from}. /mport " .. cmd .. " reset  brings the original back.")
    elseif rest == "reset" then
      cfg[field] = DEFAULTS[field]; say("the message is back to the original: " .. cfg[field])
    else
      cfg[field] = rest:sub(1, 240); say("saved. A test: " .. Fill(cfg[field], { short = "Name", dest = "SW" }))
    end
    Changed()
  elseif cmd == "invite" then
    local v = rest:lower()
    if v == "quote" or v == "pay" or v == "never" then cfg.invite = v; say("invite: " .. v .. ".") Changed()
    else say("use /mport invite quote (when the price is sent), pay (after they paid) or never. Now: " .. cfg.invite .. ".") end
  elseif cmd == "test" then
    if rest == "" then say("use /mport test <a chat line>: it says what the addon would make of it."); return end
    local res = P.Parse(rest)
    say("\"" .. rest .. "\" -> " .. P.Describe(res))
    if #res.why > 0 then say("  " .. table.concat(res.why, ", ")) end
    if res.kind == "request" then
      local dest = ChooseDest(res)
      if dest == false then say("  skipped: a city of the other side")
      elseif dest and cfg.skipHere and dest == MyCity() then say("  skipped: you are standing in that city")
      elseif dest and cfg.onlyKnown and not M.CanCast(dest) then say("  skipped: you have not learned that portal")
      elseif res.free and cfg.hideFree then say("  skipped: free portals are hidden")
      else say("  it would appear in the list.") end
    end
  elseif cmd == "mock" then
    M.Mock(); say("three sample requests added. Clicking one shows the whisper in chat instead of sending it.")
  elseif cmd == "clear" then
    reqs, byKey = {}, {}
    Changed(); say("the list is empty.")
  elseif cmd == "ignore" then
    if rest == "" then say("use /mport ignore NAME."); return end
    local k = ShortName(rest):lower()
    db.ignore[k] = true
    local r = byKey[k]; if r then r.dismissed = true; Prune() end
    say(rest .. " is ignored. /mport unignore " .. rest .. " takes it back."); Changed()
  elseif cmd == "unignore" then
    local k = ShortName(rest):lower()
    if db.ignore[k] then db.ignore[k] = nil; say(rest .. " is no longer ignored.") else say("that name is not on the list.") end
  elseif cmd == "ignorelist" then
    local n = 0
    for k in pairs(db.ignore) do n = n + 1; say(k) end
    if n == 0 then say("nobody is ignored by this addon (the game's own ignore list always counts).") end
  elseif cmd == "stats" then
    local s, d, a = M.Stats()
    local function line(t, x) return ("%s: %d portals, %d customers, %s received, %d runes"):format(t, x.portals or 0, x.customers or 0, Money(x.gold or 0), x.runes or 0) end
    say(line("this session", s)); say(line("today", d)); say(line("all time", a))
  elseif cmd == "debug" then
    local n, free = M.Runes()
    local g = M.GroupState()
    say(("class %s, faction %s, city %s, watching %s, requests %d"):format(classFile, tostring(MyFaction()), tostring(MyCity()), tostring(cfg.watch), #reqs))
    say(("portal spells found: %s (%s); runes %d%s; group %d%s%s"):format(tostring(anyKnown), (function() local t = {} for _, d in ipairs(D.dest) do if known[d.key] then t[#t + 1] = d.key end end return #t > 0 and table.concat(t, ",") or "none" end)(),
      n, free and " (free: Reagent Economy)" or "", g.size, g.leader and ", leader" or "", g.full and ", full" or ""))
    say(("API: C_ChatInfo.InChatMessagingLockdown=%s C_PartyInfo.InviteUnit=%s C_FriendList.IsIgnoredByGuid=%s IsPlayerSpell=%s GetTargetTradeMoney=%s"):format(
      tostring(C_ChatInfo and C_ChatInfo.InChatMessagingLockdown ~= nil), tostring(C_PartyInfo and C_PartyInfo.InviteUnit ~= nil),
      tostring(C_FriendList and C_FriendList.IsIgnoredByGuid ~= nil), tostring(IsPlayerSpell ~= nil), tostring(GetTargetTradeMoney ~= nil)))
    for _, d in ipairs(D.dest) do
      local med, cnt = M.Market(d.key)
      if med then say(("  market %s: %s from %d mage%s"):format(d.name, Money(med), cnt, cnt == 1 and "" or "s")) end
    end
  elseif cmd == "reset" then
    if rest == "stats" then M.ResetStats(); say("the totals are reset.")
    else say("/mport reset stats  clears the totals. (Prices and messages stay.)") end
  else
    say("/mport  - the list       /mport queue  - the small queue       /mport on | off  - watch the chat")
    say("/mport price [CITY] 5g  - your price       /mport msg TEXT  - the whisper ({name} {dest} {price} {city})       /mport invite quote | pay | never")
    say("/mport list | next | quote NAME       /mport ignore NAME | unignore NAME | ignorelist       /mport stats       /mport clear")
    say("/mport test <chat line>  - what the addon makes of a line       /mport mock  - three sample requests       /mport debug")
  end
end

function M.ResetStats()
  db.stats = { all = {}, days = {} }
  for k in pairs(session) do session[k] = 0 end
  Changed()
end

-- test access (the simulation checks the logic through these)
M.Parse = function(t, o) return P.Parse(t, o) end
M.Prune = Prune
M.Requests = function() return reqs end
M.ByKey = function() return byKey end
M.Adverts = function() return adverts end
M.ChannelKind = ChannelKind
M.FindReq = FindReq
M.ShortName = ShortName
M.Credit = Credit
M.ScanSpells = ScanSpells
M.GroupHas = GroupHas
M.RefreshGroup = RefreshGroup
M.CheckRunes = CheckRunes
M.ClassFile = function() return classFile end
M.Default = function(k) return CopyDefault(DEFAULTS[k]) end
M.ListInChat = ListInChat
M.DestFromWord = DestFromWord
