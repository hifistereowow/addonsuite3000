-- PaladinSeals (swing timer): a bar that fills until your next main-hand swing.
--
-- The game gives an addon no combat log, but it sends PLAYER_SWING each time you swing. The event carries the length of that swing and which
-- hand swung. A swing of the main hand starts the bar, which fills for the length of the swing and goes away a moment after the next swing was
-- due (you stopped attacking, the target is out of reach, you are casting ...). While you keep swinging the next event starts it again.
--
-- In a fight the game may hide numbers from addons, among them the length of a swing. So the length comes from the first of these that can be
-- read: the event itself, the game's attack speed (haste included), the last length that could be read, and last the speed printed on the
-- weapon in your hand. Out of combat the attack speed is read again (on login, after a fight, when the weapon changes) so that the first swing
-- of the next fight already has a length. The bar is a plain frame, never part of anything the game protects: it works in combat.

local _, class = UnitClass("player")
if class ~= "PALADIN" then return end
local P = PaladinSeals
if not (P and P.S and P.MakeHandle and P.SavePos and P.hud) then return end     -- (the HUD file is loaded first)

local Num, Str, Tbl, Call = P.Num, P.Str, P.Tbl, P.Call
local Opt, Say, InCombat = P.Opt, P.Say, P.InCombat
local S = P.S
local GetTime = GetTime
local abs, floor, max, min = math.abs, math.floor, math.max, math.min

local FONT = STANDARD_TEXT_FONT or "Fonts\\FRIZQT__.TTF"
local LINGER = 0.6                       -- seconds the full bar stays after the next swing was due
local SLOT = 16                          -- the main-hand slot
local MAIN_HAND = (Enum and Enum.PlayerSwingType and Enum.PlayerSwingType.MainHand) or 0
local FILL = { 1.00, 0.80, 0.28 }        -- the gold of the seal ring
local SOON = { 1.00, 0.55, 0.18 }        -- orange for the last moments (the seconds stay easy to read on it)
local DEMO_LEN = 2.6

local W = { seen = 0, used = 0, skipped = 0, odd = 0 }
local Swing = {}
P.Swing = Swing

local function Enabled() return P.Enabled() and Opt("swing") ~= false end
local function Sane(v) return v >= 0.3 and v <= 10 end              -- (v is a plain number)
local function Skip(why) W.skipped = W.skipped + 1; W.lastSkip = why end

---------------------------------------------------------------- how long a swing takes
local function Remember(v, src) W.len, W.lenSrc = v, src end

-- the main hand's swing time from the game, haste included. In a fight it is hidden: then nothing is read.
local function ReadSpeed()
  local ok, main = pcall(UnitAttackSpeed, "player")
  local v = ok and Num(main) or nil
  if v and Sane(v) then
    W.game = v
    Remember(v, "game")
    return v
  end
end

local function Haste()
  local h = Num(Call(_G.GetMeleeHaste))
  if h and h > 0 and h < 400 then return 1 + h / 100 end
  return 1
end

-- "Speed 3.60" (the word is the game's own) in one line of a tooltip
local function SpeedIn(text)
  text = Str(text)
  if not text then return end
  local _, e = text:find(Str(_G.WEAPON_SPEED) or "Speed", 1, true)
  if not e then return end
  local n = text:match("(%d+[%.,]%d+)", e + 1) or text:match("(%d+)", e + 1)
  n = n and tonumber((n:gsub(",", ".")))
  if n and Sane(n) then return n end
end

-- the speed of the weapon in the main hand, as printed on it (haste is not in it)
local function WeaponSpeed()
  if not Num(Call(_G.GetInventoryItemID, "player", SLOT)) then return end              -- nothing in the hand
  local data = C_TooltipInfo and Tbl(Call(C_TooltipInfo.GetInventoryItem, "player", SLOT))
  local lines = data and Tbl(data.lines)
  if not lines then return end
  for _, line in ipairs(lines) do
    local t = Tbl(line)
    local v = t and (SpeedIn(t.rightText) or SpeedIn(t.leftText))
    if v then return v end
  end
end

-- read the speed, and when the game does not tell it (a fight) use the weapon's own. force: the weapon has changed, what is known is old.
local function ReadEquipment(force)
  if ReadSpeed() then return end
  if force then W.game = nil end                                      -- (the speed read before belongs to the old weapon)
  if W.len and not force then return end
  local w = WeaponSpeed()
  if w then Remember(w / Haste(), "weapon") end
end

-- how long the swing that has just begun takes (and where that came from)
local function SwingTime(payload)
  local d = Num(payload)
  if d and not Sane(d) then d = nil end
  local live = ReadSpeed()
  local ref = live or W.game
  if d and ref and abs(d - ref) > 0.45 * ref then d = nil; W.odd = W.odd + 1 end     -- (that was not the length of a swing)
  if d then Remember(d, "event"); return d, "event" end
  if live then return live, "game" end
  if W.len then return W.len, "last" end
  local w = WeaponSpeed()
  if w then
    w = w / Haste()
    Remember(w, "weapon")
    return w, "weapon"
  end
end

---------------------------------------------------------------- the bar
local bar = CreateFrame("Frame", "PaladinSealsSwing", UIParent)
bar:SetSize(170, 14)
bar:SetFrameStrata("MEDIUM")
bar:SetMovable(true); bar:SetClampedToScreen(true)
bar:Hide()
bar.back = bar:CreateTexture(nil, "BACKGROUND")
bar.back:SetAllPoints(); bar.back:SetColorTexture(0.03, 0.02, 0.07, 0.72)
local function Edge(a, b, flat)
  local t = bar:CreateTexture(nil, "BORDER")
  t:SetColorTexture(0, 0, 0, 0.9)
  t:SetPoint(a, bar, a, 0, 0); t:SetPoint(b, bar, b, 0, 0)
  if flat then t:SetHeight(1) else t:SetWidth(1) end
end
Edge("TOPLEFT", "TOPRIGHT", true); Edge("BOTTOMLEFT", "BOTTOMRIGHT", true)
Edge("TOPLEFT", "BOTTOMLEFT", false); Edge("TOPRIGHT", "BOTTOMRIGHT", false)
bar.fill = bar:CreateTexture(nil, "ARTWORK")
bar.fill:SetPoint("TOPLEFT", bar, "TOPLEFT", 1, -1); bar.fill:SetPoint("BOTTOMLEFT", bar, "BOTTOMLEFT", 1, 1)
bar.fill:SetWidth(1); bar.fill:SetColorTexture(FILL[1], FILL[2], FILL[3], 0.95)
bar.spark = bar:CreateTexture(nil, "OVERLAY")                        -- a thin light line on the front edge of the fill
bar.spark:SetPoint("TOP", bar.fill, "TOPRIGHT", 0, 0); bar.spark:SetPoint("BOTTOM", bar.fill, "BOTTOMRIGHT", 0, 0)
bar.spark:SetWidth(2); bar.spark:SetColorTexture(1, 1, 1, 0.85)
bar.text = bar:CreateFontString(nil, "OVERLAY")
bar.text:SetFont(FONT, 11, "OUTLINE"); bar.text:SetPoint("CENTER", bar, "CENTER", 0, 0); bar.text:SetTextColor(1, 1, 1); bar.text:SetText("")
Swing.bar = bar

local handle = P.MakeHandle(UIParent, "Swing timer: drag to move")
Swing.handle = handle
handle:SetFrameStrata("HIGH")
handle:SetPoint("TOPLEFT", bar, "TOPLEFT", -2, 2); handle:SetPoint("BOTTOMRIGHT", bar, "BOTTOMRIGHT", 2, -2)
handle.text:ClearAllPoints(); handle.text:SetPoint("LEFT", handle, "RIGHT", 8, 0)       -- (beside the bar: above it is the seal ring)

local function Dim(key, default, lo, hi)
  return max(lo, min(hi, floor((tonumber(Opt(key)) or default) + 0.5)))
end
function Swing.Width() return Dim("swingW", 170, 100, 400) end
function Swing.Height() return Dim("swingH", 14, 6, 30) end

-- the swing to draw: the made-up one while the preview runs, otherwise the last real one
local function Current(now)
  if S.test then
    local ph = (now - (S.test.t0 or now)) % (DEMO_LEN + 0.5)
    return now - ph, DEMO_LEN, true
  end
  return W.start, W.dur, false
end

function Swing.Paint(now)
  now = now or GetTime()
  local start, len, demo = Current(now)
  if not start then bar:Hide(); return end
  local el = now - start
  if not demo and el > len + LINGER then W.start = nil; bar:Hide(); return end
  local frac = el / len
  if frac < 0 then frac = 0 elseif frac > 1 then frac = 1 end
  local w = (bar.innerW or 168) * frac
  if w < 1 then
    bar.fill:Hide(); bar.spark:Hide()
  else
    bar.fill:SetWidth(w); bar.fill:Show(); bar.spark:Show()
  end
  local left = len - el
  if left < 0 then left = 0 end
  local soon = left <= 0.4
  if bar.soon ~= soon then
    bar.soon = soon
    local c = soon and SOON or FILL
    bar.fill:SetColorTexture(c[1], c[2], c[3], 0.95)
  end
  local tenths = (Opt("swingText") ~= false) and floor(left * 10 + 0.5) or -1       -- (the text is set when the tenth changes)
  if bar.tenths ~= tenths then
    bar.tenths = tenths
    bar.text:SetText(tenths >= 0 and ("%d.%d"):format(floor(tenths / 10), tenths % 10) or "")
  end
end

local acc = 0
bar:SetScript("OnUpdate", function(_, dt)
  acc = acc + dt
  if acc < 0.03 then return end
  acc = 0
  Swing.Paint(GetTime())
end)

-- show or hide the bar (the made-up swing counts while the preview runs)
function Swing.Refresh(now)
  now = now or GetTime()
  if W.start and now > W.start + W.dur + LINGER then W.start = nil end
  local show = false
  if Enabled() then
    if S.test then show = true
    elseif W.start then show = (not Opt("combatOnly")) or InCombat() end
  end
  if show then
    if not bar:IsShown() then bar:Show() end
    Swing.Paint(now)
  elseif bar:IsShown() then
    bar:Hide()
  end
end

---------------------------------------------------------------- the swings
-- PLAYER_SWING: the length of the swing, which hand swung
function Swing.OnSwing(duration, kind)
  local now = GetTime()
  W.seen, W.lastAt = W.seen + 1, now
  local hand = Num(kind)
  W.hand, W.handHidden = hand, (hand == nil)                         -- (a paladin has a main hand only: a hidden hand is taken for it)
  if hand ~= nil and hand ~= MAIN_HAND then Skip("hand " .. tostring(hand)); return end
  local len, src = SwingTime(duration)
  if not len then Skip("no swing time known"); return end
  W.start, W.dur, W.src = now, len, src
  W.used = W.used + 1
  Swing.Refresh(now)
end

local ev = CreateFrame("Frame")
local EVENTS = { "PLAYER_SWING", "PLAYER_ENTERING_WORLD", "PLAYER_REGEN_ENABLED", "PLAYER_EQUIPMENT_CHANGED" }
local function Register()
  local want = (P.db ~= nil) and Enabled()
  if want == (W.registered or false) then return end
  W.registered = want
  if want then
    for _, e in ipairs(EVENTS) do
      local ok = pcall(ev.RegisterEvent, ev, e)                       -- (an event this client does not know is an error)
      if e == "PLAYER_SWING" then W.eventOk = ok and true or false end
    end
    pcall(ev.RegisterUnitEvent, ev, "UNIT_ATTACK_SPEED", "player")
    pcall(ev.RegisterUnitEvent, ev, "UNIT_INVENTORY_CHANGED", "player")
  else
    ev:UnregisterAllEvents()
    W.start = nil
  end
end

ev:SetScript("OnEvent", function(_, event, a1, a2)
  if not P.db then return end
  if event == "PLAYER_SWING" then
    Swing.OnSwing(a1, a2)
  elseif event == "PLAYER_EQUIPMENT_CHANGED" then
    if a1 == nil or a1 == SLOT then C_Timer.After(0.5, function() ReadEquipment(true) end) end
  elseif event == "UNIT_INVENTORY_CHANGED" then
    C_Timer.After(0.5, function() ReadEquipment(true) end)
  elseif event == "PLAYER_ENTERING_WORLD" then
    ReadEquipment(false)
  else                                                                -- the fight is over, or the speed changed
    ReadSpeed()
  end
end)

---------------------------------------------------------------- where it is, and the handle while the frames are unlocked
function Swing.Layout()
  local sc = P.Scale()
  local h = Swing.Height()
  bar:SetScale(sc)
  bar:SetSize(Swing.Width(), h)
  bar.innerW = Swing.Width() - 2
  if bar.fontSize ~= h then bar.fontSize = h; bar.text:SetFont(FONT, max(9, floor(h * 0.8)), "OUTLINE") end
  local pos = PaladinSealsDB and PaladinSealsDB.swingPos
  bar:ClearAllPoints()
  if pos then
    bar:SetPoint("CENTER", UIParent, "CENTER", (pos.x or 0) / sc, (pos.y or 0) / sc)
  else
    bar:SetPoint("TOP", P.hud, "BOTTOM", 0, -12)                      -- (under the seal ring: it follows the gauges until it is moved)
  end
  local movable = S.unlocked and Enabled()
  handle:SetShown(movable and true or false); handle:EnableMouse(movable and true or false)
  Register()
end

function Swing.SetUnlocked(on)
  on = on and true or false
  handle:SetShown(on and Enabled() and true or false); handle:EnableMouse(on and Enabled() and true or false)
end

handle:SetScript("OnDragStart", function() bar:StartMoving() end)
handle:SetScript("OnDragStop", function()
  bar:StopMovingOrSizing()
  P.SavePos(bar, "swingPos")
  Swing.Layout()
end)

function Swing.ResetPosition()
  if PaladinSealsDB then PaladinSealsDB.swingPos = nil end
  Swing.Layout()
end

function Swing.Init()
  W.start = nil
  Swing.Layout()
  ReadEquipment(false)
end

---------------------------------------------------------------- commands and the report
function Swing.Command(a)
  if a == "on" or a == "off" then
    PaladinSealsDB.swing = (a == "on")
    P.Apply()
    Say("swing timer " .. a .. ".")
  elseif W.registered and W.eventOk == false then
    Say("this client does not know the swing event (PLAYER_SWING): the swing timer cannot work here.")
  else
    Say(("swing timer %s. Swings seen %d, used %d. /pseal swing on | off | test, and /pseal debug for the details."):format(
      Enabled() and "on" or "off", W.seen, W.used))
  end
end

function Swing.Report()
  local function F(v) if v == nil then return "-" end return ("%.2f"):format(v) end
  local ev1 = W.eventOk
  Say(("swing timer: %s, the game's swing event %s, seen %d, used %d, skipped %d%s"):format(Enabled() and "on" or "OFF",
    (ev1 == nil) and "not asked" or (ev1 and "known" or "UNKNOWN to this client"), W.seen, W.used, W.skipped,
    W.lastSkip and (" (last: " .. W.lastSkip .. ")") or ""))
  Say(("swing time: %s s from %s, remembered %s s from %s, game speed %s, weapon %s, odd event lengths %d, last hand %s"):format(
    F(W.dur), W.src or "-", F(W.len), W.lenSrc or "-", F(W.game), F(WeaponSpeed()), W.odd,
    W.handHidden and "hidden (taken for main hand)" or (W.hand == nil and "-" or tostring(W.hand))))
  Say(("swing bar: %s, last swing %s"):format(bar:IsShown() and "shown" or "hidden", W.lastAt and (("%.1f s ago"):format(GetTime() - W.lastAt)) or "never"))
end

function Swing.State() return W end
