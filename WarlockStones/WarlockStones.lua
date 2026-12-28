-- WarlockStones: one button that creates the Healthstone and the Soulstone you are missing. It works like Mana Gems does for mages.
--  * The button creates the first missing stone that your mana pays for right now (Healthstone, then Soulstone), and when your mana
--    pays for none of them it waits on the cheapest one (and says how much is missing).
--  * Every stone takes a Soul Shard: the plate in the icon's corner shows how many you carry, and the button says NO SHARD when you
--    have none.
--  * A card next to the icon shows how many stones are missing, the stone the button creates (READY / NO MANA / NO SHARD), the next
--    stone or both together (what is still needed, or OK), and a mana bar with a mark at the cost of every stone (and one in gold for
--    both).
--  * A stone of any rank in your bags counts (switchable: "A lower rank counts too"): the addon asks for a new one when it is used up, not at
--    every level-up. The button creates the highest rank you know (the game does that when a spell is cast by its name).
--  * Hides itself when every stone you watch is in your bags, and comes back when one is missing (conjured stones disappear 15 minutes
--    after you log out, so it is there again at the next login).
--  * Left click (or the keybind) casts. Shift+drag moves it.
-- Secure buttons can't be changed in combat, so everything that touches the button (or the size of the card) waits until combat ends.
-- The ON/OFF button on the addon's page (and /wst on|off): off = the button is hidden, its key does nothing and the bags are not scanned.
--
-- About the mana: in this game the player's current mana is a hidden ("secret") value for addons. It can be shown, but it can not be
-- compared, added or turned into text with arithmetic. So the addon never reads it as a number. It uses what the game does give out:
--   * the game's own answer "this spell needs more mana than you have" (C_Spell.IsSpellUsable): it decides which stone is created,
--   * the maximum mana and the mana cost of each spell (plain numbers): they give the marks on the mana bar and the thresholds,
--   * the game's own curve maths: the addon hands UnitPowerPercent a curve ("below this share of your mana: A, above it: B") and the
--     game answers with a hidden number that goes straight into a widget (the alpha of a frame, a text). That is how "NEED 215"
--     and the green/grey states are drawn without the addon ever seeing the mana. If the game does not apply such an answer to a frame,
--     the card is drawn without it (plain labels and the marks on the bar).

-- (key binding texts are defined for every class: the key binding screen lists them for everybody)
BINDING_HEADER_WARLOCKSTONES = "Warlock Stones"
_G["BINDING_NAME_CLICK WarlockStonesButton:LeftButton"] = "Create the missing stone (Healthstone / Soulstone)"

local _, class = UnitClass("player")
if class ~= "WARLOCK" then return end                         -- warlocks only: not listed in Addon Suite 3000 for other classes

local PREFIX = "|cff9482c9WarlockStones|r: "
local function say(m) print(PREFIX .. tostring(m)) end
local function Opt(k, d) local v = WarlockStonesDB and WarlockStonesDB[k]; if v == nil then return d end return v end
local function Enabled() return Opt("enabled", true) and true or false end

local MANA = 0                                   -- Enum.PowerType.Mana

-- The stones, in the order the button takes them. A stone is made by one spell with several ranks; the game casts the highest rank you
-- know when the spell is cast by its name. Ranks: best first. spell = the id of the rank's spell. item = the name of the stone it makes, ids =
-- the items with that name (the talent "Improved Healthstone" makes the same stone as another item). IDs are a fallback: the spell is
-- looked up by its rank first, and a stone is looked for by its id, then by its name.
local STONES = {
  { key = "health", name = "Create Healthstone", label = "Healthstone", opt = "watchHealth", icon = "Interface\\Icons\\INV_Stone_04",
    ranks = {
      { spell = 11730, item = "Major Healthstone",   ids = { 9421, 19012, 19013 } },
      { spell = 11729, item = "Greater Healthstone", ids = { 5510, 19010, 19011 } },
      { spell = 5699,  item = "Healthstone",         ids = { 5509, 19008, 19009 } },
      { spell = 6202,  item = "Lesser Healthstone",  ids = { 5511, 19006, 19007 } },
      { spell = 6201,  item = "Minor Healthstone",   ids = { 5512, 19004, 19005 } },
    } },
  { key = "soul", name = "Create Soulstone", label = "Soulstone", opt = "watchSoul", icon = "Interface\\Icons\\INV_Misc_Orb_04",
    ranks = {
      { spell = 20757, item = "Major Soulstone",     ids = { 16896 } },
      { spell = 20756, item = "Greater Soulstone",   ids = { 16895 } },
      { spell = 20755, item = "Soulstone",           ids = { 16893 } },
      { spell = 20752, item = "Lesser Soulstone",    ids = { 16892 } },
      { spell = 693,   item = "Minor Soulstone",     ids = { 5232 } },
    } },
}
local SHARD = 6265                               -- the Soul Shard (every stone takes one)
local SHARD_ICON = "Interface\\Icons\\INV_Misc_Gem_Amethyst_02"

---------------------------------------------------------------- helpers
-- a hidden value must not even be compared with nil: ask first
local function IsSecret(v) return issecretvalue ~= nil and issecretvalue(v) and true or false end
local function Plain(v) if IsSecret(v) then return nil end return v end

local function Known(id)
  return ((IsPlayerSpell and IsPlayerSpell(id))
       or (C_SpellBook and C_SpellBook.IsSpellKnown and C_SpellBook.IsSpellKnown(id))
       or (IsSpellKnown and IsSpellKnown(id))) and true or false
end

-- the highest rank of a stone's spell that you know: its spell id, the rank (nil when only the name told which one), and whether you know it at all
local function SpellInfo(s)
  for _, r in ipairs(s.ranks) do
    if Known(r.spell) then return r.spell, r, true end
  end
  local info = C_Spell and C_Spell.GetSpellInfo and C_Spell.GetSpellInfo(s.name)             -- (a game that numbers the ranks differently)
  local id = type(info) == "table" and Plain(info.spellID) or nil
  if type(id) == "number" and Known(id) then return id, nil, true end
  return s.ranks[1].spell, s.ranks[1], false
end

-- the name the button casts: the game's own name for the spell (in your language), else the English one. The game picks the highest rank.
local function CastName(id, s)
  local info = C_Spell and C_Spell.GetSpellInfo and C_Spell.GetSpellInfo(id)
  local n = type(info) == "table" and Plain(info.name) or nil
  if type(n) == "string" and n ~= "" then return n end
  return s.name
end

local function GetCount(x)
  local f = (C_Item and C_Item.GetItemCount) or GetItemCount
  return f(x)
end

-- how many stones of this kind are in the bags: by item id first, then by name. With "A lower rank counts too" (the default) a stone of any
-- rank counts; without it only the stone of the rank you can create now (and its improved versions) does. A hidden count counts as one
-- (say nothing rather than nag).
local function Count(s, rank)
  local ranks = s.ranks
  if rank and not Opt("lower", true) then ranks = { rank } end
  local total = 0
  for _, r in ipairs(ranks) do
    for _, id in ipairs(r.ids) do
      local n = GetCount(id)
      if IsSecret(n) then return 1 end
      total = total + (tonumber(n) or 0)
    end
  end
  if total > 0 then return total end
  for _, r in ipairs(ranks) do
    local n = GetCount(r.item)
    if IsSecret(n) then return 1 end
    total = total + (tonumber(n) or 0)
  end
  return total
end

-- the Soul Shards in the bags (a plain number), or nil when the game does not tell
local function ShardCount()
  local ok, n = pcall(GetCount, SHARD)
  if not ok or IsSecret(n) then return nil end
  return tonumber(n) or 0
end

-- the mana a spell costs (a plain number, 0 when the game does not say)
local function ManaCost(id)
  if not (C_Spell and C_Spell.GetSpellPowerCost) then return 0 end
  local ok, costs = pcall(C_Spell.GetSpellPowerCost, id)
  if ok and type(costs) == "table" and not IsSecret(costs) then
    for _, c in ipairs(costs) do
      if type(c) == "table" and not IsSecret(c.type) and c.type == MANA then
        local v = c.cost or c.minCost
        if type(v) == "number" and not IsSecret(v) then return v end
        return 0
      end
    end
  end
  return 0
end

-- the most mana the player can have (a plain number), or nil
local function MaxMana()
  local ok, m = pcall(UnitPowerMax, "player", MANA)
  if ok and not IsSecret(m) and type(m) == "number" and m > 0 then return m end
end

-- the game's own answer to "can the mana pay for this spell now?": true / false, or nil when it gives no answer
-- (the answer is hidden, or the spell is blocked for another reason: a missing Soul Shard says nothing about mana)
local function Afford(id)
  if not (C_Spell and C_Spell.IsSpellUsable) then return nil end
  local ok, usable, short = pcall(C_Spell.IsSpellUsable, id)
  if not ok or IsSecret(usable) or IsSecret(short) then return nil end
  if short then return false end
  if usable then return true end
  return nil
end

---------------------------------------------------------------- the game's own mana maths
-- Curves are handed to UnitPowerPercent; the game evaluates them at the player's mana share (0 = empty, 1 = full) and answers with a
-- hidden number. It is only ever put into a widget: SetAlpha, SetFormattedText. Never compared, never added.
local engine = { variant = nil, curves = {}, n = 0 }

local function EngineOK()
  return UnitPowerPercent ~= nil and C_CurveUtil ~= nil and C_CurveUtil.CreateCurve ~= nil and Enum ~= nil and Enum.LuaCurveType ~= nil
end

-- asks the game; two argument orders have been seen, the one that works is remembered
local function Ask(curve)
  if not (curve and UnitPowerPercent) then return false end
  local first = engine.variant or 1
  for i = 1, 2 do
    local v = (i == 1) and first or (3 - first)
    local ok, r
    if v == 1 then ok, r = pcall(UnitPowerPercent, "player", MANA, false, curve)
    else ok, r = pcall(UnitPowerPercent, "player", MANA, curve) end
    if ok and (IsSecret(r) or type(r) == "number") then engine.variant = v; return true, r end
  end
  engine.variant = nil
  return false
end

-- pts = { x1, y1, x2, y2, ... } (x = share of the mana, y = the answer); step = jumps at each x, linear = a straight line between them
local function MakeCurve(key, pts, linear)
  local c = engine.curves[key]
  if c then return c end
  if not EngineOK() then return nil end
  local ok, made = pcall(function()
    local cv = C_CurveUtil.CreateCurve()
    local kind = linear and Enum.LuaCurveType.Linear or Enum.LuaCurveType.Step
    if kind ~= nil then cv:SetType(kind) elseif not linear then error("no step curves here") end       -- (a new curve is linear anyway)
    for i = 1, #pts, 2 do cv:AddPoint(pts[i], pts[i + 1]) end
    return cv
  end)
  if not ok then return nil end
  if engine.n >= 60 then engine.curves, engine.n = {}, 0 end            -- (the key holds the max mana: a level-up makes new ones)
  engine.curves[key] = made; engine.n = engine.n + 1
  return made
end

-- answer `below` while the mana is under `cost`, `above` once it reaches it (half a point of margin: the mana is a whole number)
local function ReadyCurve(cost, max, below, above)
  if not (max and cost) then return nil end
  local t = (cost - 0.5) / max
  local pts
  if cost <= 0 or t <= 0 then pts = { 0, above, 1, above }                  -- (every curve has two points at least: a curve with one is not known to work)
  elseif t >= 1 then pts = { 0, below, 1, below }
  else pts = { 0, below, t, above } end
  return MakeCurve(("r%d:%d:%s:%s"):format(cost, max, below, above), pts, false)
end

-- answer "how much mana is still missing for `cost`" (cost - mana, 0 once it is there)
local function ShortCurve(cost, max)
  if not (max and cost and cost > 0) then return nil end
  local t = cost / max
  local pts = (t >= 1) and { 0, cost, 1, cost - max } or { 0, cost, t, 0, 1, 0 }
  return MakeCurve(("n%d:%d"):format(cost, max), pts, true)
end

-- the game's answer to the curve becomes the alpha of a frame (the game fades frames). Before the hidden answer is set, the frame gets a
-- plain marker alpha: if the marker is still there afterwards, the game ignored the hidden answer. That is remembered (engine.gateBroken):
-- the card then does without the game's fades.
local MARK = 0.4375
local function Drive(frame, curve)
  if not curve or engine.gateBroken then return false end
  local ok, v = Ask(curve)
  if not ok then return false end
  pcall(frame.SetAlpha, frame, MARK)
  if not pcall(frame.SetAlpha, frame, v) then engine.gateBroken = true; return false end
  local readable, a = pcall(frame.GetAlpha, frame)
  if readable and not IsSecret(a) and a == MARK then engine.gateBroken = true; return false end
  return true
end
local function Usable() return EngineOK() and not engine.gateBroken end

-- the game's answer to the curve is put into the text (fmt holds one number spot)
local function Number(fs, fmt, curve)
  if not curve then return false end
  local ok, v = Ask(curve)
  if not ok then return false end
  if pcall(fs.SetFormattedText, fs, fmt, v) then return true end
  local made, text = pcall(string.format, fmt, v)               -- (a hidden number can also go through string.format)
  return made and pcall(fs.SetText, fs, text) or false
end

---------------------------------------------------------------- the button and the card around it
-- The button is the stone icon (46 x 46) and the only part that takes clicks. Around it and to its right a card is drawn:
--     [icon]  title row    2 stones missing                        100%
--             the stone    Major Healthstone  1120 mana            READY
--             next / both  All 2  2190 mana  OK                    NEED 215   (only the one that fits the mana shows)
--     [ mana bar with a mark at the cost of every missing stone                                       ]
-- Every text has a spot of its own: a label is anchored on the left, a chip on the right, and the card is made wide enough for the
-- longest label plus the chips of its row, so two texts can never lie on top of each other (not even if the game showed both chips).
-- Whatever the game fades in and out (the chips, the dark layer on the icon, the missing mana in the icon) sits in a frame of its own:
-- the game fades frames. The Soul Shards you carry are a small plate in the icon's bottom left corner (the missing count sits top right).
local ICON, TEXT_X, GAP, ROWH = 46, 60, 12, 14
local FONT = STANDARD_TEXT_FONT

local btn = CreateFrame("Button", "WarlockStonesButton", UIParent, "SecureActionButtonTemplate,BackdropTemplate")
btn:SetSize(ICON, ICON)
btn:SetPoint("CENTER", UIParent, "CENTER", 0, -300)          -- (Warlock Drain starts at -180: the two do not lie on each other at the first login)
btn:RegisterForClicks("AnyUp", "AnyDown")
btn:SetAttribute("type", "spell")
btn:SetMovable(true); btn:SetClampedToScreen(true); btn:RegisterForDrag("LeftButton")
btn:SetBackdrop({ edgeFile = "Interface\\Buttons\\WHITE8X8", edgeSize = 2 })
btn:SetBackdropBorderColor(0.58, 0.51, 0.79, 1)
btn:SetHighlightTexture("Interface\\Buttons\\ButtonHilight-Square", "ADD")
btn.icon = btn:CreateTexture(nil, "ARTWORK")
btn.icon:SetPoint("TOPLEFT", 2, -2); btn.icon:SetPoint("BOTTOMRIGHT", -2, 2)
btn.icon:SetTexCoord(0.07, 0.93, 0.07, 0.93)

-- the card: a backdrop and four thin lines (drawn behind the icon; the card reaches 6 beyond it on the left and on top)
local card = {}
card.bg = btn:CreateTexture(nil, "BACKGROUND", nil, -8)
card.bg:SetColorTexture(0.04, 0.04, 0.07, 0.94)
for _, k in ipairs({ "top", "bottom", "left", "right" }) do
  local t = btn:CreateTexture(nil, "BACKGROUND", nil, -7)
  t:SetColorTexture(0.3, 0.36, 0.46, 1)
  card[k] = t
end

-- frames for what changes with the mana. Levels are above the button's own, each one apart.
local function Layer(level)
  local f = CreateFrame("Frame", nil, btn)
  f:SetAllPoints(btn)
  f:SetFrameLevel(btn:GetFrameLevel() + level)
  return f
end
local ring   = Layer(2)         -- the pulsing ring round the icon while a stone is missing
local gShade = Layer(3)         -- the dark layer on the icon (the game fades it)
local gIcon  = Layer(4)         -- the missing mana, in the icon
local gNeed  = Layer(5)         -- the chip "NEED 215"
local gOk    = Layer(6)         -- the chip "OK"
local top    = Layer(8)         -- the count and the Soul Shards
gShade:SetAlpha(0); gIcon:SetAlpha(1); gNeed:SetAlpha(0); gOk:SetAlpha(0)
btn.gates = { ring = ring, shade = gShade, icon = gIcon, need = gNeed, ok = gOk }
btn.card = card

-- the ring: four thin pieces 1 away from the icon, tinted like the icon's border
ring.pieces = {}
local function Piece(a1, x1, y1, a2, x2, y2, w, h)
  local t = ring:CreateTexture(nil, "OVERLAY")
  t:SetColorTexture(1, 1, 1, 1)
  t:SetPoint(a1, btn, a1, x1, y1); t:SetPoint(a2, btn, a2, x2, y2)
  if w then t:SetWidth(w) end
  if h then t:SetHeight(h) end
  ring.pieces[#ring.pieces + 1] = t
end
Piece("TOPLEFT", -3, 3, "TOPRIGHT", 3, 3, nil, 2)
Piece("BOTTOMLEFT", -3, -3, "BOTTOMRIGHT", 3, -3, nil, 2)
Piece("TOPLEFT", -3, 1, "BOTTOMLEFT", -3, -1, 2, nil)
Piece("TOPRIGHT", 3, 1, "BOTTOMRIGHT", 3, -1, 2, nil)
local function RingColor(c)
  for _, t in ipairs(ring.pieces) do t:SetColorTexture(c[1], c[2], c[3], 1) end
end

-- the dark layer and the missing mana inside the icon (a little above the middle: the Soul Shard plate sits below it)
btn.shade = gShade:CreateTexture(nil, "OVERLAY")
btn.shade:SetAllPoints(btn.icon); btn.shade:SetColorTexture(0, 0, 0, 1); btn.shade:SetAlpha(0.55)
btn.need = gIcon:CreateFontString(nil, "OVERLAY")
btn.need:SetFont(FONT, 16, "OUTLINE"); btn.need:SetPoint("CENTER", btn, "CENTER", 0, 3)
btn.need:SetShadowOffset(1, -1); btn.need:SetShadowColor(0, 0, 0, 1)

-- the count of missing stones, on a small dark plate in the icon's top right corner
top.plate = top:CreateTexture(nil, "ARTWORK")
top.plate:SetColorTexture(0, 0, 0, 0.7)
top.plate:SetPoint("TOPRIGHT", btn, "TOPRIGHT", -2, -2); top.plate:SetSize(16, 15)
btn.count = top:CreateFontString(nil, "OVERLAY")
btn.count:SetFont(FONT, 12, "OUTLINE"); btn.count:SetPoint("CENTER", top.plate, "CENTER", 0, 0)

-- the Soul Shards you carry, on a small dark plate in the icon's bottom left corner: the shard's icon and the number
top.splate = top:CreateTexture(nil, "ARTWORK")
top.splate:SetColorTexture(0, 0, 0, 0.7)
top.splate:SetPoint("BOTTOMLEFT", btn, "BOTTOMLEFT", 2, 2); top.splate:SetSize(30, 14)
btn.shardIcon = top:CreateTexture(nil, "OVERLAY")
btn.shardIcon:SetPoint("LEFT", top.splate, "LEFT", 2, 0); btn.shardIcon:SetSize(11, 11)
btn.shardIcon:SetTexCoord(0.07, 0.93, 0.07, 0.93)
btn.shardIcon:SetTexture((C_Item and C_Item.GetItemIconByID and Plain(C_Item.GetItemIconByID(SHARD))) or SHARD_ICON)
btn.shards = top:CreateFontString(nil, "OVERLAY")
btn.shards:SetFont(FONT, 11, "OUTLINE"); btn.shards:SetPoint("RIGHT", top.splate, "RIGHT", -2, 0); btn.shards:SetJustifyH("RIGHT")
top.splate:SetAlpha(0); btn.shardIcon:SetAlpha(0)
btn.plates = { count = top.plate, shard = top.splate }

-- the texts of the card
local function Text(parent, size, justify)
  local fs = parent:CreateFontString(nil, "OVERLAY")
  fs:SetFont(FONT, size, "")
  fs:SetShadowOffset(1, -1); fs:SetShadowColor(0, 0, 0, 0.9)
  fs:SetJustifyH(justify); fs:SetWordWrap(false)
  return fs
end
card.title = Text(btn, 12, "LEFT")        -- "2 stones missing"
card.pct   = Text(btn, 10, "RIGHT")       -- the mana in per cent (the game scales it)
card.l2    = Text(btn, 11, "LEFT")        -- the stone the button creates and its cost
card.c2    = Text(btn, 10, "RIGHT")       -- READY / NO MANA / NO SHARD
card.l3    = Text(btn, 11, "LEFT")        -- the next stone, or both stones together
card.need  = Text(gNeed, 10, "RIGHT")     -- NEED 215 (the number is the game's: hidden from the addon)
card.ok    = Text(gOk, 10, "LEFT")        -- OK (right behind the label of the row)
card.title:SetTextColor(1, 1, 1); card.pct:SetTextColor(0.75, 0.68, 0.95)
card.meas = Text(btn, 11, "LEFT")         -- measures plain text; never shown
card.meas:SetAlpha(0); card.meas:SetPoint("TOPLEFT", btn, "TOPLEFT", 0, 0)

local function Wid(text, size)
  card.meas:SetFont(FONT, size or 11, "")
  card.meas:SetText(text or "")
  local w = card.meas:GetStringWidth()
  return type(w) == "number" and w or 0
end

-- gentle pulse of the ring while a stone is missing
btn.pulse = ring:CreateAnimationGroup(); btn.pulse:SetLooping("BOUNCE")
do
  local a = btn.pulse:CreateAnimation("Alpha")
  if a.SetFromAlpha then a:SetFromAlpha(1); a:SetToAlpha(0.2) elseif a.SetChange then a:SetChange(-0.8) end
  a:SetDuration(0.9); a:SetSmoothing("IN_OUT")
end

btn:SetScript("OnDragStart", function(self)
  if IsShiftKeyDown() and not InCombatLockdown() then self:StartMoving() end
end)
btn:SetScript("OnDragStop", function(self)
  self:StopMovingOrSizing()
  local p, _, rp, x, y = self:GetPoint()
  WarlockStonesDB.pos = { p, rp, x, y }
end)

-- colours (Miami colours are applied once, when MageSuite's theme is available and enabled)
local COL_OK, COL_BAD, COL_IDLE, COL_NEED, COL_WARN = { 0.25, 1, 0.25 }, { 1, 0.25, 0.25 }, { 0.58, 0.51, 0.79 }, { 1, 0.25, 0.25 }, { 1, 0.7, 0.2 }
local COL_SHARD = { 0.78, 0.62, 1 }
local GREY, AMBER, WHITE = "|cffaab4c8", "|cffffb333", "|cffffffff"
local styled
local function Style()
  if styled then return end
  local T = MageSuite and MageSuite.Theme
  if not (T and T.Enabled()) then return end
  styled = true
  COL_OK, COL_BAD, COL_IDLE, COL_NEED = T.mint, T.pink, T.cyan, T.pink
  card.bg:SetColorTexture(0.07, 0.01, 0.16, 0.95)
  card.top:SetColorTexture(T.pink[1], T.pink[2], T.pink[3], 1)
  card.bottom:SetColorTexture(T.cyan[1], T.cyan[2], T.cyan[3], 1)
  card.left:SetColorTexture(0.36, 0.2, 0.56, 1); card.right:SetColorTexture(0.36, 0.2, 0.56, 1)
  card.pct:SetTextColor(T.cyan[1], T.cyan[2], T.cyan[3])
  btn.need:SetShadowColor(T.pink[1], T.pink[2], T.pink[3], 1)
end
---------------------------------------------------------------- state
-- missing: the stones you watch, know and do not carry, in the order of STONES. cast: the stone the button creates now (what its "spell" attribute holds).
-- mode: "pay" = the mana pays for cast, "short" = it pays for none of them (cast is the cheapest), "noshard" = you carry no Soul Shard,
-- "unknown" = the game does not say.
-- up: the stone before cast that is missing and that the mana does not pay for yet.
-- shards: the Soul Shards in the bags (nil: the game does not say).
local state = { missing = {}, total = 0, pending = false, cast = nil, mode = "unknown", up = nil, shards = nil }

local function Watched(s) return Opt(s.opt, true) and true or false end

local function Scan()
  local missing, total = {}, 0
  for _, s in ipairs(STONES) do
    if Watched(s) then
      local id, rank, known = SpellInfo(s)
      if known and Count(s, rank) == 0 then
        local cost = ManaCost(id)
        missing[#missing + 1] = { g = s, id = id, rank = rank, cost = cost, cast = CastName(id, s) }
        total = total + cost
      end
    end
  end
  return missing, total
end

-- what a stone is called on the card: the name of the stone the spell makes (Major Healthstone), else the kind (Healthstone)
local function Short(m) return (m.rank and m.rank.item) or m.g.label end

-- Which stone to create: the first missing stone that the mana pays for. None paid for: the cheapest one (it is ready first).
-- The game gives no answer: the first missing stone. No Soul Shard (and the game does not say the spell is usable): nothing can be made.
local function Choose()
  local miss = state.missing
  local pay, payAt, unknown, cheap
  for i, m in ipairs(miss) do
    m.afford = Afford(m.id)
    if m.afford == true and not pay then pay, payAt = m, i end
    if m.afford == nil then unknown = true end
    if not cheap or (m.cost > 0 and (cheap.cost <= 0 or m.cost < cheap.cost)) then cheap = m end
  end
  if state.shards == 0 and not pay then return miss[1], "noshard", nil end                -- (no Soul Shard: the mana is not the problem)
  if not Opt("pick", true) then return miss[1], miss[1].afford == true and "pay" or (miss[1].afford == false and "short" or "unknown"), nil end
  if pay then return pay, "pay", miss[payAt - 1] end
  if unknown then return miss[1], "unknown", nil end
  return cheap, "short", nil
end

local last = { n = -1, total = -1, cast = nil, mode = nil, up = nil, cost = -1, show = nil, eng = nil, max = nil, shards = -1 }

-- Mana bar under the icon and the card's texts. StatusBar and FontString accept hidden ("secret") values, so this works
-- even when the client will not let the addon read or calculate with the player's mana.
local bar = CreateFrame("StatusBar", nil, btn)
bar:SetPoint("TOPLEFT", btn, "BOTTOMLEFT", 0, -5)
bar:SetSize(ICON, 8)
bar:SetStatusBarTexture("Interface\\Buttons\\WHITE8X8")
bar:SetStatusBarColor(0.1, 0.4, 1)
bar.bg = bar:CreateTexture(nil, "BACKGROUND"); bar.bg:SetAllPoints(); bar.bg:SetColorTexture(0, 0, 0, 0.7)
bar.ticks, bar.shadows = {}, {}
bar.allTick = bar:CreateTexture(nil, "OVERLAY", nil, 2); bar.allTick:SetSize(2, 8); bar.allTick:SetColorTexture(1, 0.82, 0.2, 1); bar.allTick:Hide()

---------------------------------------------------------------- the size of the card and the places of its texts
-- Done out of combat only (the card hangs on the secure button). The widths come from every text a row can show with the stones as
-- they are now, not from what is shown at the moment, so a change of the mana in a fight never needs a new layout.
local layout = { key = nil, barW = ICON, dirty = false }
local function Title(n) return n == 1 and "1 stone missing" or (n .. " stones missing") end
local function CostText(cost) return cost > 0 and (cost .. " mana") or "cost unknown" end
local function LabelStone(m) return WHITE .. Short(m) .. "|r  " .. GREY .. CostText(m.cost) .. "|r" end
local function LabelUp(m) return AMBER .. "Next|r  " .. WHITE .. Short(m) .. "|r  " .. GREY .. CostText(m.cost) .. "|r" end
local function LabelAll(n, total) return WHITE .. "All " .. n .. "|r  " .. GREY .. total .. " mana|r" end

local function Layout()
  local miss = state.missing
  local n = #miss
  if n == 0 then return end
  local show = Opt("showMana", true)
  -- the size depends on the stones that are missing (and the total), not on the stone that is created now: it stays the same while the mana moves
  local parts = { n, state.total, show and 1 or 0 }
  for _, m in ipairs(miss) do parts[#parts + 1] = m.id .. "=" .. m.cost end
  local key = table.concat(parts, ":")
  if key == layout.key and not layout.dirty then return end
  if InCombatLockdown() then layout.dirty = true return end
  layout.key, layout.dirty = key, false

  local innerW, barW, cardB
  local w1 = Wid(Title(n), 12)
  if show then
    local needW = math.max(Wid("NEED 00000", 10), Wid("OVER MAX", 10))
    local chip2 = math.max(Wid("READY", 10), Wid("NO MANA", 10), Wid("MANA ?", 10), Wid("NO SHARD", 10))
    local r2, r3 = 0, 0
    for _, m in ipairs(miss) do
      r2 = math.max(r2, Wid(LabelStone(m), 11) + GAP + chip2)
      if m.cost > 0 then r3 = math.max(r3, Wid(LabelUp(m), 11) + GAP + needW) end
    end
    if n > 1 then r3 = math.max(r3, Wid(LabelAll(n, state.total), 11) + 8 + Wid("OK", 10) + 8 + needW) end
    innerW = math.max(w1 + GAP + Wid("100%", 10), r2, r3, 112)
    barW, cardB = TEXT_X + innerW + 2, -(ICON + 5 + 8 + 6)
  else
    innerW, barW, cardB = w1, ICON, -(ICON + 6)
  end
  layout.barW, layout.innerW = barW, innerW
  local right = TEXT_X + innerW

  card.bg:ClearAllPoints()
  card.bg:SetPoint("TOPLEFT", btn, "TOPLEFT", -6, 6)
  card.bg:SetPoint("BOTTOMRIGHT", btn, "TOPLEFT", right + 8, cardB)
  local function Edge(t, a1, a2, w, h)
    t:ClearAllPoints(); t:SetPoint(a1, card.bg, a1); t:SetPoint(a2, card.bg, a2)
    if w then t:SetWidth(w) end
    if h then t:SetHeight(h) end
  end
  Edge(card.top, "TOPLEFT", "TOPRIGHT", nil, 1); Edge(card.bottom, "BOTTOMLEFT", "BOTTOMRIGHT", nil, 1)
  Edge(card.left, "TOPLEFT", "BOTTOMLEFT", 1, nil); Edge(card.right, "TOPRIGHT", "BOTTOMRIGHT", 1, nil)

  local function At(fs, point, x, y) fs:ClearAllPoints(); fs:SetPoint(point, btn, "TOPLEFT", x, -y) end
  if show then
    At(card.title, "TOPLEFT", TEXT_X, 0);  At(card.pct, "TOPRIGHT", right, 2)
    At(card.l2, "TOPLEFT", TEXT_X, 16);    At(card.c2, "TOPRIGHT", right, 17)
    At(card.l3, "TOPLEFT", TEXT_X, 32);    At(card.need, "TOPRIGHT", right, 33)
    card.ok:ClearAllPoints(); card.ok:SetPoint("TOPLEFT", card.l3, "TOPRIGHT", 8, -1)
  else
    At(card.title, "TOPLEFT", TEXT_X, (ICON - ROWH) / 2)
  end
  bar:ClearAllPoints(); bar:SetPoint("TOPLEFT", btn, "BOTTOMLEFT", 0, -5); bar:SetSize(barW, 8)
  if btn.SetClampRectInsets then btn:SetClampRectInsets(-6, right + 8 - ICON, 6, cardB + ICON) end
end

-- a mark on the bar where each missing stone's cost lies (the stone that is created: green), and one in gold where both together lie.
-- The fill passing a mark = the mana pays for that. Marks are plain geometry: they need nothing from the game but the maximum mana.
local tickKey
local function UpdateTicks()
  local max = MaxMana()
  local miss, cast = state.missing, state.cast
  local show = max and Opt("showMana", true) and #miss > 0
  local w = layout.barW
  local allAt = show and cast and #miss > 1 and state.total > cast.cost and state.total < max and state.total or nil
  local key = show and (max .. ":" .. w .. ":" .. #miss .. ":" .. (cast and cast.id or 0) .. ":" .. (allAt or 0)) or "off"
  if show then for _, m in ipairs(miss) do key = key .. ":" .. m.cost end end
  if key == tickKey then return end
  if InCombatLockdown() then return end                 -- (tickKey keeps the old state: the marks are placed again when combat ends)
  tickKey = key
  local used = 0
  if show then
    for _, m in ipairs(miss) do
      if m.cost > 0 and m.cost < max then
        used = used + 1
        local t, sh = bar.ticks[used], bar.shadows[used]
        if not t then
          sh = bar:CreateTexture(nil, "OVERLAY", nil, 0); sh:SetSize(4, 8); sh:SetColorTexture(0, 0, 0, 0.55)
          t = bar:CreateTexture(nil, "OVERLAY", nil, 1); t:SetSize(2, 8)
          bar.ticks[used], bar.shadows[used] = t, sh
        end
        local c = (m == cast) and COL_OK or { 1, 1, 1 }
        t:SetColorTexture(c[1], c[2], c[3], (m == cast) and 1 or 0.75)
        local x = math.min(math.floor(m.cost / max * w), w - 2)
        t:ClearAllPoints(); t:SetPoint("LEFT", bar, "LEFT", x, 0); t:Show()
        sh:ClearAllPoints(); sh:SetPoint("LEFT", bar, "LEFT", x - 1, 0); sh:Show()
      end
    end
  end
  for i = used + 1, #bar.ticks do bar.ticks[i]:Hide(); bar.shadows[i]:Hide() end
  if allAt then
    bar.allTick:ClearAllPoints(); bar.allTick:SetPoint("LEFT", bar, "LEFT", math.min(math.floor(allAt / max * w), w - 2), 0); bar.allTick:Show()
  else
    bar.allTick:Hide()
  end
end

local barStyled
local function UpdateBar()
  if styled and not barStyled then                                                       -- (the Miami colour, once)
    barStyled = true
    local T = MageSuite.Theme
    bar:SetStatusBarColor(T.cyan[1], T.cyan[2], T.cyan[3])
  end
  local want = Opt("showMana", true) and true or false
  if bar:IsShown() ~= want and not InCombatLockdown() then bar:SetShown(want) end       -- (a frame on the secure button: not in combat)
  if not want then card.pct:SetText(""); return end
  pcall(function()
    bar:SetMinMaxValues(0, UnitPowerMax("player", MANA))
    bar:SetValue(UnitPower("player", MANA))
  end)
  -- the percentage: the game's own curve scales its answer to 0..100, and the hidden number goes straight into the text
  if not Number(card.pct, "%.0f%%", CurveConstants and CurveConstants.ScaleTo100) then card.pct:SetText("") end
end
btn:HookScript("OnShow", UpdateBar)

-- the Soul Shards on the plate: violet while there is one for every missing stone, amber when there are fewer, red with none.
-- Only texts and transparency change here, so it can follow the bags in a fight too.
local function UpdateShards()
  local s, n = state.shards, #state.missing
  if s == nil or n == 0 then
    btn.shards:SetText(""); top.splate:SetAlpha(0); btn.shardIcon:SetAlpha(0)
    return
  end
  local c = (s == 0 and COL_BAD) or (s < n and COL_WARN) or COL_SHARD
  btn.shards:SetText(s > 99 and 99 or s)
  btn.shards:SetTextColor(c[1], c[2], c[3])
  top.splate:SetAlpha(1); btn.shardIcon:SetAlpha(1)
end
---------------------------------------------------------------- the texts
local function Chip(fs, text, col)
  fs:SetText(text or "")
  if col then fs:SetTextColor(col[1], col[2], col[3]) end
end

-- the "both stones" row: the label is plain; the chips are the game's (the number and which chip shows come from UpdateLive)
local function AllRow(n, total, max, eng)
  card.l3:SetText(LabelAll(n, total))
  if max and total > max then                                      -- more than the whole mana pool: no chip can ever say "OK"
    Chip(card.need, "OVER MAX", COL_WARN); gNeed:SetAlpha(1)
  elseif eng then
    card.need:SetTextColor(COL_NEED[1], COL_NEED[2], COL_NEED[3]); card.ok:SetTextColor(COL_OK[1], COL_OK[2], COL_OK[3])
    state.live.all = true
  end
end

local function UpdateText(force)
  local missing, total, cast = state.missing, state.total, state.cast
  local n = #missing
  if n == 0 or not cast then return end
  local show = Opt("showMana", true)
  local mode, up, eng, max, shards = state.mode, state.up, Usable(), MaxMana(), state.shards
  -- nothing changed since the last update: no string work at all
  if not force and last.n == n and last.total == total and last.cast == cast and last.mode == mode and last.up == up
     and last.cost == cast.cost and last.show == show and last.eng == eng and last.max == max and last.shards == shards then return end
  last.n, last.total, last.cast, last.mode, last.up, last.cost, last.show, last.eng, last.max, last.shards = n, total, cast, mode, up, cast.cost, show, eng, max, shards

  btn.count:SetText(n)
  card.title:SetText(Title(n))
  card.l2:SetText(""); card.c2:SetText(""); card.l3:SetText(""); card.need:SetText(""); card.ok:SetText(""); btn.need:SetText("")
  gShade:SetAlpha(0); gIcon:SetAlpha(1); gNeed:SetAlpha(0); gOk:SetAlpha(0)
  state.live = nil
  local border, desat = COL_IDLE, false
  if show then
    local cost = cast.cost
    state.live = {}
    card.l2:SetText(LabelStone(cast))
    if mode == "pay" then
      border = COL_OK
      Chip(card.c2, "READY", COL_OK)
      if up and up.cost > 0 then                                   -- an earlier stone exists that the mana does not pay for yet
        card.l3:SetText(LabelUp(up))
        if max and up.cost > max then
          Chip(card.need, "OVER MAX", COL_WARN); gNeed:SetAlpha(1)
        elseif eng then
          card.need:SetTextColor(COL_WARN[1], COL_WARN[2], COL_WARN[3]); gNeed:SetAlpha(1); state.live.up = true
        end
      elseif n > 1 and total > cost then
        AllRow(n, total, max, eng)
      end
    elseif mode == "short" then
      border, desat = COL_BAD, true
      Chip(card.c2, "NO MANA", COL_BAD)
      state.live.need = true                                       -- the missing mana, centred in the icon
      btn.need:SetTextColor(COL_NEED[1], COL_NEED[2], COL_NEED[3])
      if n > 1 and total > cost then AllRow(n, total, max, eng) end
    elseif mode == "noshard" then                                  -- the mana is not the problem: no number in the icon, no chips of the game
      border, desat = COL_BAD, true
      Chip(card.c2, "NO SHARD", COL_BAD)
      if n > 1 and total > cost then card.l3:SetText(LabelAll(n, total)) end
    else                                                           -- the game does not say if the mana is enough
      btn.need:SetTextColor(COL_WARN[1], COL_WARN[2], COL_WARN[3])
      if eng and max and ReadyCurve(cost, max, 1, 0) then
        state.live.fade = true                                     -- the game fades the missing mana and a dark layer in and out
        gIcon:SetAlpha(0)
      else
        btn.need:SetText(cost > 0 and cost or "!")
        Chip(card.c2, "MANA ?", COL_WARN)
      end
      if n > 1 and total > cost then AllRow(n, total, max, eng) end
    end
  end
  btn:SetBackdropBorderColor(border[1], border[2], border[3], 1)
  btn.icon:SetDesaturated(desat)
  RingColor(border)
  UpdateShards()
  Layout()
end

-- the parts that hold the game's hidden answer: pushed again on every mana change
local function UpdateLive()
  local live, cast = state.live, state.cast
  if not (live and cast) then return end
  local max = MaxMana()
  if not max then return end
  if live.need then
    if not Number(btn.need, "%.0f", ShortCurve(cast.cost, max)) then btn.need:SetText(cast.cost > 0 and cast.cost or "!") end
  elseif live.fade then
    local shown = Number(btn.need, "%.0f", ShortCurve(cast.cost, max))
    local a = Drive(gIcon, ReadyCurve(cast.cost, max, 1, 0))
    local b = Drive(gShade, ReadyCurve(cast.cost, max, 1, 0))
    if not (shown and a and b) then                                -- no fade from the game: the plain cost, no dark layer
      btn.need:SetText(cast.cost > 0 and cast.cost or "!"); gIcon:SetAlpha(1); gShade:SetAlpha(0)
    end
  end
  if live.up and state.up then
    local up = state.up
    if Number(card.need, "NEED %.0f", ShortCurve(up.cost, max)) then
      if not Drive(gNeed, ReadyCurve(up.cost, max, 1, 0)) then gNeed:SetAlpha(1) end      -- (it is short, as the game said a moment ago)
    else
      card.need:SetText(""); gNeed:SetAlpha(0)
    end
  elseif live.all then
    local total = state.total
    if Number(card.need, "NEED %.0f", ShortCurve(total, max)) then
      card.ok:SetText("OK")
      -- exactly one of the two chips shows: the game fades the red one out and the green one in once the mana reaches the total
      local a = Drive(gNeed, ReadyCurve(total, max, 1, 0))
      local b = Drive(gOk, ReadyCurve(total, max, 0, 1))
      if not (a and b) then gNeed:SetAlpha(0); gOk:SetAlpha(0) end            -- no fade from the game: neither chip (the gold mark says it)
    else
      card.need:SetText(""); card.ok:SetText(""); gNeed:SetAlpha(0); gOk:SetAlpha(0)
    end
  end
  if last.eng and not Usable() then UpdateText() end               -- the game ignored a fade: draw the card without the game's help
end

---------------------------------------------------------------- applying
local applied                                    -- the switch as the button shows it (the button can only change out of combat)
local Poke                                       -- (below: looks at the mana and the Soul Shards again, at most four times a second)

-- sets what the button casts (out of combat only: it is a secure button)
local function Place(m, mode, up)
  state.mode, state.up = mode, up
  if state.cast == m and btn:GetAttribute("spell") == m.cast then return end
  state.cast = m
  btn:SetAttribute("type", "spell")
  btn:SetAttribute("spell", m.cast)
  local tex = C_Spell and C_Spell.GetSpellTexture and C_Spell.GetSpellTexture(m.id)
  btn.icon:SetTexture(tex or m.g.icon)
end

-- the mana (or the Soul Shards) may have moved: choose again (out of combat); in combat the button keeps its spell and only the colours follow
local function Repick()
  if #state.missing == 0 then return end
  state.shards = ShardCount()
  if InCombatLockdown() then
    local c = state.cast
    if c then
      c.afford = Afford(c.id)
      state.mode = (state.shards == 0 and c.afford ~= true and "noshard") or (c.afford == true and "pay") or (c.afford == false and "short") or "unknown"
    end
    return
  end
  Place(Choose())
end

local function Apply()
  Style()
  if InCombatLockdown() then                       -- (the button waits for the end of combat; what it shows can follow the Soul Shards now)
    state.pending = true
    if btn:IsShown() then Poke() end
    return
  end
  state.pending = false
  applied = Enabled()
  if not applied then                              -- switched off: nothing on screen, the key has nothing to press
    state.missing, state.total, state.cast, state.live = {}, 0, nil, nil
    btn.pulse:Stop(); btn:SetAttribute("type", nil); btn:Hide()
    return
  end
  btn:SetAttribute("type", "spell")
  engine.gateBroken = nil                          -- (look again whether the game fades frames: it may have been a passing state)
  state.shards = ShardCount()
  state.missing, state.total = Scan()
  state.cast = nil
  if #state.missing == 0 then
    btn.pulse:Stop()
    btn:Hide()
    return
  end
  Place(Choose())
  btn:Show()
  if not btn.pulse:IsPlaying() then btn.pulse:Play() end
  UpdateText(true); UpdateTicks(); UpdateBar(); UpdateLive()
end

-- every mana change: choose again, redraw what the game answers (at most four times a second)
local function Refresh()
  if not (Enabled() and btn:IsShown() and #state.missing > 0) then return end
  Repick(); UpdateText(); UpdateTicks(); UpdateBar(); UpdateLive()
end
local pokeAt, pokeQueued = -10, false
Poke = function()
  if pokeQueued then return end
  local wait = 0.25 - (GetTime() - pokeAt)
  if wait <= 0 then pokeAt = GetTime(); Refresh(); return end
  pokeQueued = true
  C_Timer.After(wait, function() pokeQueued = false; pokeAt = GetTime(); Refresh() end)
end

-- right before a click (out of combat): look at the mana once more, so the stone that is created is the right one for this moment
btn:SetScript("PreClick", function()
  if InCombatLockdown() or not Enabled() or #state.missing == 0 then return end
  Repick()
end)

---------------------------------------------------------------- tooltip
btn:SetScript("OnEnter", function(self)
  GameTooltip:SetOwner(self, "ANCHOR_TOP")
  GameTooltip:SetText("Warlock Stones", 0.58, 0.51, 0.79)
  for _, m in ipairs(state.missing) do
    local a = Afford(m.id)
    local tag = (a == true and "  |cff40ff40enough mana|r") or (a == false and "  |cffff4040not enough mana|r") or ""
    GameTooltip:AddLine(("%s%s%s%s"):format(Short(m), m.cost > 0 and ("  (" .. m.cost .. " mana)") or "", tag, m == state.cast and "  <" or ""), 1, 1, 1)
  end
  local sh = state.shards
  if sh ~= nil then
    GameTooltip:AddLine(("Soul Shards: %d  (each stone takes one)"):format(sh), sh == 0 and 1 or 0.78, sh == 0 and 0.25 or 0.62, sh == 0 and 0.25 or 1)
  end
  GameTooltip:AddLine(" ")
  if state.cast then
    local how = Opt("pick", true) and "the first stone your mana pays for" or "the first stone you are missing"
    GameTooltip:AddLine("Click: create " .. Short(state.cast) .. " (" .. how .. ")", 0.7, 0.7, 0.7)
  else
    GameTooltip:AddLine("Click: create the next missing stone", 0.7, 0.7, 0.7)
  end
  GameTooltip:AddLine("Shift+drag: move", 0.7, 0.7, 0.7)
  GameTooltip:Show()
end)
btn:SetScript("OnLeave", GameTooltip_Hide)
local saidOff = 0
btn:HookScript("PostClick", function()                      -- (a key press arrives as a click down and a click up)
  if not Enabled() and GetTime() - saidOff > 1 then saidOff = GetTime(); say("switched off. /wst on switches it on again.") end
end)

---------------------------------------------------------------- events
local ev = CreateFrame("Frame")
for _, e in ipairs({ "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD", "BAG_UPDATE_DELAYED", "SPELLS_CHANGED", "PLAYER_LEVEL_UP",
                     "PLAYER_REGEN_ENABLED" }) do ev:RegisterEvent(e) end
pcall(ev.RegisterEvent, ev, "SPELL_UPDATE_USABLE")          -- the game says when a spell becomes affordable or not (the older name too)
pcall(ev.RegisterEvent, ev, "ACTIONBAR_UPDATE_USABLE")
ev:RegisterUnitEvent("UNIT_SPELLCAST_SUCCEEDED", "player")
ev:RegisterUnitEvent("UNIT_POWER_UPDATE", "player")
ev:RegisterUnitEvent("UNIT_MAXPOWER", "player")

local queued = false
local function Later(delay)
  if queued or not Enabled() then return end
  queued = true
  C_Timer.After(delay or 0.3, function() queued = false; Apply() end)
end

local RegisterWithSuite
ev:SetScript("OnEvent", function(_, event, unit, powerType)
  if event == "PLAYER_LOGIN" then
    local p = WarlockStonesDB.pos
    if p then btn:ClearAllPoints(); btn:SetPoint(p[1], UIParent, p[2], p[3], p[4]) end
    btn:SetScale(Opt("scale", 1))
    if MageSuite then RegisterWithSuite() end
    if Enabled() then Later(1.5) else Apply() end
  elseif not Enabled() then
    if event == "PLAYER_REGEN_ENABLED" and applied ~= false then Apply() end         -- a switch pressed in combat takes effect now
  elseif event == "UNIT_POWER_UPDATE" or event == "UNIT_MAXPOWER" then
    if powerType == "MANA" and btn:IsShown() then Poke() end
  elseif event == "SPELL_UPDATE_USABLE" or event == "ACTIONBAR_UPDATE_USABLE" then
    if btn:IsShown() then Poke() end
  elseif event == "UNIT_SPELLCAST_SUCCEEDED" then
    if unit == "player" then Later(0.6) end
  elseif event == "PLAYER_REGEN_ENABLED" then
    Apply()
  else
    Later(0.3)
  end
end)

---------------------------------------------------------------- Addon Suite 3000 + slash
-- the ON/OFF switch (the page button, /wst on|off). The button is a secure one: in combat the change waits for the end of combat.
local function SetEnabled(on)
  on = on and true or false
  WarlockStonesDB.enabled = on
  if InCombatLockdown() then say(on and "will switch on when combat ends." or "will switch off when combat ends.") end
  Apply()
end

local function SetPick(on)
  WarlockStonesDB.pick = on and true or false
  if InCombatLockdown() then say("the choice follows your mana from the end of combat on.") return end
  Apply()
end

local function SetLower(on)
  WarlockStonesDB.lower = on and true or false
  if InCombatLockdown() then say("the button follows this when combat ends.") end
  Apply()
end

-- which stones are watched (a stone that is not watched is never asked for)
local function SetWatch(s, on)
  WarlockStonesDB[s.opt] = on and true or false
  if InCombatLockdown() then say("the button follows this when combat ends.") end
  Apply()
end

local function Version()
  local f = (C_AddOns and C_AddOns.GetAddOnMetadata) or _G.GetAddOnMetadata
  return f and f("WarlockStones", "Version") or nil
end

local function ResetPosition()
  if InCombatLockdown() then return end
  WarlockStonesDB.pos = nil; btn:ClearAllPoints(); btn:SetPoint("CENTER", UIParent, "CENTER", 0, -300)
end

RegisterWithSuite = function()
  if not (MageSuite and MageSuite.Register) then return end
  MageSuite.Register("WarlockStones", {
    title = "Warlock Stones", shortTitle = "Warlock Stones",
    switch = {
      label = "Stone button",
      help = "Off: the button is hidden, its key does nothing and your bags are not looked at. Your settings are kept.",
      get = Enabled, set = SetEnabled,
      note = function() if applied ~= nil and applied ~= Enabled() then return "applies when combat ends" end end,
    },
    icon = "Interface\\Icons\\INV_Stone_04", version = Version(),
    notes = "One button creates the Healthstone or the Soulstone you are missing: the first one your mana can pay for right now, and it waits on the cheapest one when it can pay for none. A card next to it shows how many stones are missing, the stone it creates, the next stone and what both cost together (with the mana still short), and a mana bar with a mark at the cost of every stone. The plate in the icon's corner counts your Soul Shards (every stone takes one). It hides when both stones are in your bags.",
    commands = { "/wst  - status and help", "/wst on | off", "/wst pick on | off  - choose the stone by your mana", "/wst health on | off  - watch the Healthstone", "/wst soul on | off  - watch the Soulstone", "/wst lower on | off  - a stone of a lower rank counts too",
                 "/wst debug  - stone, mana and Soul Shard diagnostics", "/wst scale 1.2", "/wst reset  - reset position", "Shift+drag the button to move it" },
    options = {
      { type = "header", label = "Stones" },
      { type = "toggle", label = "Watch the Healthstone", get = function() return Opt("watchHealth", true) end, set = function(v) SetWatch(STONES[1], v) end,
        tip = "On: the button comes back when you have no Healthstone. A Healthstone of any rank counts." },
      { type = "toggle", label = "Watch the Soulstone", get = function() return Opt("watchSoul", true) end, set = function(v) SetWatch(STONES[2], v) end,
        tip = "On: the button comes back when you have no Soulstone. Off: for when you only want Healthstones. A Soulstone of any rank counts." },
      { type = "toggle", label = "A lower rank counts too", get = function() return Opt("lower", true) end, set = SetLower,
        tip = "On: a stone of any rank in your bags counts, so a new rank at a level-up does not make the button ask again. Off: it asks for the stone of the highest rank you know." },
      { type = "header", label = "Button" },
      { type = "toggle", label = "Choose the stone by my mana", get = function() return Opt("pick", true) end, set = SetPick },
      { type = "text", label = "On: the button creates the first missing stone your mana pays for right now (the stone can change as your mana changes). Off: always the first missing stone, the Healthstone before the Soulstone." },
      { type = "toggle", label = "Show mana needed", get = function() return Opt("showMana", true) end,
        set = function(v) WarlockStonesDB.showMana = v; tickKey = nil; Refresh(); UpdateText(true); UpdateTicks(); UpdateBar(); UpdateLive() end },
      { type = "stepper", label = "Button size", min = 50, max = 250, step = 10, fmt = "%d%%",
        get = function() return math.floor(Opt("scale", 1) * 100 + 0.5) end,
        set = function(v) WarlockStonesDB.scale = v / 100; if not InCombatLockdown() then btn:SetScale(v / 100) end end },
      { type = "button", label = "Reset position", func = ResetPosition },
      { type = "button", label = "Check bags now", func = function() Apply() end },
      { type = "header", label = "Keys" },
      { type = "text", label = "Bind a key under Esc > Options > Keybindings > AddOns > Warlock Stones, or just click the button. Shift+drag moves it." },
      { type = "text", label = "Every stone takes a Soul Shard and some mana. The number in the icon's bottom left corner is how many Soul Shards you carry: red with none (the button says NO SHARD)." },
    },
  })
end

local function Yn(v) return v == true and "yes" or (v == false and "no" or "no answer") end

SLASH_WARLOCKSTONES1 = "/wst"
SLASH_WARLOCKSTONES2 = "/stones"
SlashCmdList["WARLOCKSTONES"] = function(msg)
  msg = (msg or ""):lower()
  local cmd, a = msg:match("^(%S*)%s*(%S*)")
  if cmd == "on" or cmd == "off" then
    SetEnabled(cmd == "on")
    say(cmd == "on" and "on." or "off.")
  elseif cmd == "pick" and (a == "on" or a == "off") then
    SetPick(a == "on")
    say("choose the stone by my mana: " .. a .. ".")
  elseif (cmd == "health" or cmd == "soul") and (a == "on" or a == "off") then
    SetWatch(cmd == "health" and STONES[1] or STONES[2], a == "on")
    say("watch the " .. (cmd == "health" and "Healthstone" or "Soulstone") .. ": " .. a .. ".")
  elseif cmd == "lower" and (a == "on" or a == "off") then
    SetLower(a == "on")
    say("a stone of a lower rank counts too: " .. a .. ".")
  elseif cmd == "scale" and tonumber(a) then
    WarlockStonesDB.scale = math.max(0.5, math.min(2.5, tonumber(a)))
    if not InCombatLockdown() then btn:SetScale(WarlockStonesDB.scale) end
    say("scale " .. WarlockStonesDB.scale)
  elseif cmd == "reset" then
    if InCombatLockdown() then say("not in combat.") return end
    ResetPosition()
  elseif cmd == "debug" then
    local raw = UnitPower("player", MANA)
    say(("showMana=%s  pick=%s  mana is hidden=%s  max mana=%s  UnitPowerPercent=%s  curves=%s (argument order %s)"):format(tostring(Opt("showMana", true)), tostring(Opt("pick", true)),
        tostring(IsSecret(raw)), tostring(MaxMana()), tostring(UnitPowerPercent ~= nil), tostring(EngineOK()), tostring(engine.variant)) .. (engine.gateBroken and "  fades=ignored by the game" or "  fades=ok"))
    local sh = ShardCount()
    say(("button shown=%s  casts=%s  mode=%s  in combat=%s  Soul Shards=%s"):format(tostring(btn:IsShown()), state.cast and state.cast.cast or "-", tostring(state.mode), tostring(InCombatLockdown() and true or false), sh == nil and "hidden by the game" or tostring(sh)))
    for _, s in ipairs(STONES) do
      local id, rank, known = SpellInfo(s)
      say(("%s: spell %s known=%s  best rank=%s  in bags=%d  mana cost=%d  enough mana=%s  watched=%s"):format(s.label, tostring(id), tostring(known), rank and rank.item or "-", Count(s, rank), ManaCost(id), Yn(Afford(id)), tostring(Watched(s))))
    end
  else
    Apply()
    if not Enabled() then say("switched off. /wst on switches it on again.") return end
    local miss = {}
    for _, m in ipairs(state.missing) do miss[#miss + 1] = Short(m) end
    say(#miss == 0 and "all the stones you watch are in your bags." or ("missing: " .. table.concat(miss, ", ")))
    if state.cast then say("the button creates: " .. Short(state.cast) .. (Opt("pick", true) and " (the first one your mana pays for)." or ".")) end
    if state.shards ~= nil then say("Soul Shards: " .. state.shards .. (state.shards == 0 and " (each stone takes one)" or "")) end
    say("/wst scale 1.2  |  /wst reset  |  /wst on | off  |  /wst pick on | off  |  /wst health on | off  |  /wst soul on | off  |  /wst lower on | off  |  Shift+drag the button to move it")
  end
end

WarlockStonesDB = WarlockStonesDB or {}
btn:Hide()
