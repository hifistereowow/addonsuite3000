-- MageGems: one button that conjures the best mana gem your mana can pay for.
--  * The button follows your mana: it conjures the best gem you are missing that your mana pays for right now,
--    and when your mana pays for none of them it waits on the cheapest one (and says how much is missing).
--  * Shows how many gems are missing and whether your mana is enough, for the next gem and for all of them.
--  * Hides itself when every gem you can conjure is in your bags, and comes back when one is missing.
--  * Left click (or the keybind) casts. Shift+drag moves it.
-- Secure buttons can't be changed in combat, so everything that touches the button waits until combat ends.
-- The ON/OFF button on the addon's page (and /mg on|off): off = the button is hidden, its key does nothing and the bags are not scanned.
--
-- About the mana: in this game the player's current mana is a hidden ("secret") value for addons. It can be shown, but it can not be
-- compared, added or turned into text with arithmetic. So the addon never reads it as a number. It uses what the game does give out:
--   * the game's own answer "this spell needs more mana than you have" (C_Spell.IsSpellUsable): it decides which gem is conjured,
--   * the maximum mana and the mana cost of each spell (plain numbers): they give the marks on the mana bar and the thresholds,
--   * the game's own curve maths: the addon hands UnitPowerPercent a curve ("below this share of your mana: A, above it: B") and the
--     game answers with a hidden number that goes straight into a widget (a frame's alpha, a text). That is how "need 215 more mana"
--     and the green/grey states are drawn without the addon ever seeing the mana.

local _, class = UnitClass("player")
if class ~= "MAGE" then return end

local PREFIX = "|cff69ccf0MageGems|r: "
local function say(m) print(PREFIX .. tostring(m)) end
local function Opt(k, d) local v = MageGemsDB and MageGemsDB[k]; if v == nil then return d end return v end
local function Enabled() return Opt("enabled", true) and true or false end

local MANA = 0                                   -- Enum.PowerType.Mana

-- best gem first. IDs are a fallback: the spell is looked up by name first.
local GEMS = {
  { name = "Conjure Mana Emerald", spell = 27101, item = 22044, gem = "Mana Emerald" },
  { name = "Conjure Mana Ruby",    spell = 10054, item = 8008,  gem = "Mana Ruby" },
  { name = "Conjure Mana Citrine", spell = 10053, item = 8007,  gem = "Mana Citrine" },
  { name = "Conjure Mana Jade",    spell = 3552,  item = 5513,  gem = "Mana Jade" },
  { name = "Conjure Mana Agate",   spell = 759,   item = 5514,  gem = "Mana Agate" },
}

---------------------------------------------------------------- helpers
-- a hidden value must not even be compared with nil: ask first
local function IsSecret(v) return issecretvalue ~= nil and issecretvalue(v) and true or false end
local function Plain(v) if IsSecret(v) then return nil end return v end

local function SpellInfo(g)
  local info = C_Spell and C_Spell.GetSpellInfo and C_Spell.GetSpellInfo(g.name)
  local id = (info and info.spellID) or g.spell
  local known = (IsPlayerSpell and IsPlayerSpell(id))
             or (C_SpellBook and C_SpellBook.IsSpellKnown and C_SpellBook.IsSpellKnown(id))
             or (IsSpellKnown and IsSpellKnown(id)) or false
  return id, known and true or false
end

local function Count(g)
  local GetCount = (C_Item and C_Item.GetItemCount) or GetItemCount
  local n = GetCount(g.item)
  if IsSecret(n) then return 1 end                 -- a hidden count: say nothing rather than nag
  n = n or 0
  if n == 0 then
    n = GetCount(g.gem)
    if IsSecret(n) then return 1 end
    n = n or 0
  end
  return n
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
-- (the answer is hidden, or the spell is blocked for another reason, which says nothing about mana)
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
  if cost <= 0 or t <= 0 then pts = { 0, above }
  elseif t >= 1 then pts = { 0, below }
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

-- the game's answer to the curve becomes the frame's alpha
local function Drive(frame, curve)
  if not curve then return false end
  local ok, v = Ask(curve)
  return ok and pcall(frame.SetAlpha, frame, v) or false
end

-- the game's answer to the curve is put into the text (fmt holds one number spot)
local function Number(fs, fmt, curve)
  if not curve then return false end
  local ok, v = Ask(curve)
  if not ok then return false end
  if pcall(fs.SetFormattedText, fs, fmt, v) then return true end
  local made, text = pcall(string.format, fmt, v)               -- (a hidden number can also go through string.format)
  return made and pcall(fs.SetText, fs, text) or false
end

---------------------------------------------------------------- the button
local btn = CreateFrame("Button", "MageGemsButton", UIParent, "SecureActionButtonTemplate,BackdropTemplate")
btn:SetSize(46, 46)
btn:SetPoint("CENTER", UIParent, "CENTER", 0, -180)
btn:RegisterForClicks("AnyUp", "AnyDown")
btn:SetAttribute("type", "spell")
btn:SetMovable(true); btn:SetClampedToScreen(true); btn:RegisterForDrag("LeftButton")
btn:SetBackdrop({ edgeFile = "Interface\\Buttons\\WHITE8X8", edgeSize = 2 })
btn:SetBackdropBorderColor(0.41, 0.8, 0.94, 1)
btn:SetHighlightTexture("Interface\\Buttons\\ButtonHilight-Square", "ADD")
btn.icon = btn:CreateTexture(nil, "ARTWORK")
btn.icon:SetPoint("TOPLEFT", 2, -2); btn.icon:SetPoint("BOTTOMRIGHT", -2, 2)
btn.icon:SetTexCoord(0.07, 0.93, 0.07, 0.93)
btn.shade = btn:CreateTexture(nil, "OVERLAY")            -- darkens the icon while the mana is short (when the game only tells us through the curve)
btn.shade:SetPoint("TOPLEFT", 2, -2); btn.shade:SetPoint("BOTTOMRIGHT", -2, 2)
btn.shade:SetColorTexture(0, 0, 0, 1); btn.shade:SetAlpha(0)
btn.count = btn:CreateFontString(nil, "OVERLAY")
btn.count:SetFont(STANDARD_TEXT_FONT, 12, "OUTLINE"); btn.count:SetPoint("TOPRIGHT", -3, -3)
btn.need = btn:CreateFontString(nil, "OVERLAY")          -- missing mana, centred inside the icon
btn.need:SetFont(STANDARD_TEXT_FONT, 16, "OUTLINE"); btn.need:SetPoint("CENTER", 0, 0)
btn.need:SetShadowOffset(1, -1); btn.need:SetShadowColor(0, 0, 0, 1)
btn.line1 = btn:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
btn.line1:SetPoint("TOP", btn, "BOTTOM", 0, -3)
btn.line2 = btn:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
btn.line2:SetPoint("TOP", btn.line1, "BOTTOM", 0, -1)
btn.line3 = btn:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
btn.line3:SetPoint("TOP", btn.line2, "BOTTOM", 0, -1)
btn.line3ok = btn:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")   -- same spot as line 3: the game fades one in and the other out
btn.line3ok:SetPoint("TOP", btn.line2, "BOTTOM", 0, -1)
btn.meas = btn:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")      -- measures plain text; never shown
btn.meas:SetPoint("TOP", btn.line2, "BOTTOM", 0, -1); btn.meas:SetAlpha(0)
-- solid backdrop behind the three text lines (sized to the visible text)
btn.textbg = btn:CreateTexture(nil, "BACKGROUND")
btn.textbg:SetColorTexture(0, 0, 0, 1)
btn.textbg:SetPoint("TOP", btn.line1, "TOP", 0, 4)

-- A line's text is set with SetLine. A text that holds a hidden number can't be measured (its width is hidden too), so the width
-- comes from the same text with plain digits.
local function SetLine(fs, text, fmt, curve, digits)
  local shown = false
  if fmt and curve then shown = Number(fs, fmt, curve) end
  if shown then
    btn.meas:SetText((fmt:gsub("%%%.0f", digits or "0000")))
    fs.textW = btn.meas:GetStringWidth()
  else
    fs:SetText(text or "")
    fs.textW = (text and text ~= "") and fs:GetStringWidth() or 0
  end
  return shown
end

local function FitBg()
  local last, w = btn.line1, btn.line1:GetStringWidth()
  for _, l in ipairs({ btn.line2, btn.line3 }) do
    if (l.textW or 0) > 0 then last = l; w = math.max(w, l.textW) end
  end
  btn.textbg:ClearAllPoints()
  btn.textbg:SetPoint("TOP", btn.line1, "TOP", 0, 4)
  btn.textbg:SetPoint("BOTTOM", last, "BOTTOM", 0, -4)
  btn.textbg:SetWidth(math.max(w, 46) + 14)
end
btn.FitBg = FitBg

-- Miami colours (applied once, when MageSuite's theme is available and enabled)
local COL_OK, COL_BAD, COL_IDLE, COL_NEED = { 0.25, 1, 0.25 }, { 1, 0.25, 0.25 }, { 0.41, 0.8, 0.94 }, { 1, 0.25, 0.25 }
local styled
local function Style()
  if styled then return end
  local T = MageSuite and MageSuite.Theme
  if not (T and T.Enabled()) then return end
  styled = true
  COL_OK, COL_BAD, COL_IDLE, COL_NEED = T.mint, T.pink, T.cyan, T.pink
  btn.textbg:SetColorTexture(0.07, 0.01, 0.16, 1)
  local top = btn:CreateTexture(nil, "BORDER"); top:SetColorTexture(T.pink[1], T.pink[2], T.pink[3], 1)
  top:SetPoint("TOPLEFT", btn.textbg, "TOPLEFT"); top:SetPoint("TOPRIGHT", btn.textbg, "TOPRIGHT"); top:SetHeight(1)
  local bot = btn:CreateTexture(nil, "BORDER"); bot:SetColorTexture(T.cyan[1], T.cyan[2], T.cyan[3], 1)
  bot:SetPoint("BOTTOMLEFT", btn.textbg, "BOTTOMLEFT"); bot:SetPoint("BOTTOMRIGHT", btn.textbg, "BOTTOMRIGHT"); bot:SetHeight(1)
  btn.need:SetShadowColor(T.pink[1], T.pink[2], T.pink[3], 1)
end

-- gentle pulse while a gem is missing
btn.pulse = btn:CreateAnimationGroup(); btn.pulse:SetLooping("BOUNCE")
do
  local a = btn.pulse:CreateAnimation("Alpha")
  if a.SetFromAlpha then a:SetFromAlpha(1); a:SetToAlpha(0.65) elseif a.SetChange then a:SetChange(-0.35) end
  a:SetDuration(0.9); a:SetSmoothing("IN_OUT")
end

btn:SetScript("OnDragStart", function(self)
  if IsShiftKeyDown() and not InCombatLockdown() then self:StartMoving() end
end)
btn:SetScript("OnDragStop", function(self)
  self:StopMovingOrSizing()
  local p, _, rp, x, y = self:GetPoint()
  MageGemsDB.pos = { p, rp, x, y }
end)

---------------------------------------------------------------- state
-- missing: the gems you know and do not carry, best first. cast: the gem the button casts now (what its "spell" attribute holds).
-- mode: "pay" = the mana pays for cast, "short" = it pays for none of them (cast is the cheapest), "unknown" = the game does not say.
-- up: the next better gem than cast (it is missing and the mana does not pay for it yet).
local state = { missing = {}, total = 0, pending = false, cast = nil, mode = "unknown", up = nil }

local function Scan()
  local missing, total = {}, 0
  for _, g in ipairs(GEMS) do
    local id, known = SpellInfo(g)
    if known and Count(g) == 0 then
      local cost = ManaCost(id)
      missing[#missing + 1] = { g = g, id = id, cost = cost }
      total = total + cost
    end
  end
  return missing, total
end

local function Short(g) return (g.gem:gsub("^Mana ", "")) end

-- Which gem to conjure: the best missing gem that the mana pays for. None paid for: the cheapest one (it is ready first).
-- The game gives no answer: the best missing gem, like before.
local function Choose()
  local miss = state.missing
  local pay, payAt, unknown, cheap
  for i, m in ipairs(miss) do
    m.afford = Afford(m.id)
    if m.afford == true and not pay then pay, payAt = m, i end
    if m.afford == nil then unknown = true end
    if not cheap or (m.cost > 0 and (cheap.cost <= 0 or m.cost < cheap.cost)) then cheap = m end
  end
  if not Opt("pick", true) then return miss[1], miss[1].afford == true and "pay" or (miss[1].afford == false and "short" or "unknown"), nil end
  if pay then return pay, "pay", miss[payAt - 1] end
  if unknown then return miss[1], "unknown", nil end
  return cheap, "short", nil
end

local last = { n = -1, total = -1, cast = nil, mode = nil, up = nil, cost = -1, show = nil, eng = nil }

-- Mana bar above the icon. StatusBar and FontString accept hidden ("secret") values, so this works
-- even when the client will not let the addon read or calculate with the player's mana.
local bar = CreateFrame("StatusBar", nil, btn)
bar:SetPoint("BOTTOMLEFT", btn, "TOPLEFT", 0, 3); bar:SetPoint("BOTTOMRIGHT", btn, "TOPRIGHT", 0, 3)
bar:SetHeight(10)
bar:SetStatusBarTexture("Interface\\Buttons\\WHITE8X8")
bar:SetStatusBarColor(0.1, 0.4, 1)
btn:HookScript("OnShow", function() local T = MageSuite and MageSuite.Theme; if T and T.Enabled() then bar:SetStatusBarColor(T.cyan[1], T.cyan[2], T.cyan[3]) end end)
bar.bg = bar:CreateTexture(nil, "BACKGROUND"); bar.bg:SetAllPoints(); bar.bg:SetColorTexture(0, 0, 0, 0.7)
bar.text = bar:CreateFontString(nil, "OVERLAY")
bar.text:SetFont(STANDARD_TEXT_FONT, 9, "OUTLINE"); bar.text:SetPoint("CENTER", 0, 0)
bar.ticks = {}

-- a mark on the bar where each missing gem's cost lies (the gem that is cast: green). The fill passing a mark = the mana pays for that gem.
local tickKey
local function UpdateTicks()
  local max = MaxMana()
  local show = max and Opt("showMana", true) and #state.missing > 0
  local key = show and (max .. ":" .. #state.missing .. ":" .. (state.cast and state.cast.id or 0)) or "off"
  if show then for _, m in ipairs(state.missing) do key = key .. ":" .. m.cost end end
  if key == tickKey then return end
  tickKey = key
  local used = 0
  if show then
    local w = btn:GetWidth()
    for _, m in ipairs(state.missing) do
      if m.cost > 0 and m.cost < max then
        used = used + 1
        local t = bar.ticks[used]
        if not t then
          t = bar:CreateTexture(nil, "OVERLAY"); t:SetSize(2, 10)
          bar.ticks[used] = t
        end
        local c = (m == state.cast) and COL_OK or { 1, 1, 1 }
        t:SetColorTexture(c[1], c[2], c[3], (m == state.cast) and 1 or 0.7)
        t:ClearAllPoints(); t:SetPoint("LEFT", bar, "LEFT", math.floor(m.cost / max * w), 0)
        t:Show()
      end
    end
  end
  for i = used + 1, #bar.ticks do bar.ticks[i]:Hide() end
end

local function UpdateBar()
  if not Opt("showMana", true) then bar:Hide(); return end
  bar:Show()
  pcall(function()
    bar:SetMinMaxValues(0, UnitPowerMax("player", MANA))
    bar:SetValue(UnitPower("player", MANA))
  end)
  -- the percentage: the game's own curve scales its answer to 0..100, and the hidden number goes straight into the text
  if not Number(bar.text, "%.0f%%", CurveConstants and CurveConstants.ScaleTo100) then bar.text:SetText("") end
end
btn:HookScript("OnShow", UpdateBar)

---------------------------------------------------------------- the texts
local function UpdateText(force)
  local missing, total, cast = state.missing, state.total, state.cast
  local n = #missing
  if n == 0 or not cast then return end
  local show = Opt("showMana", true)
  local mode, up, eng = state.mode, state.up, EngineOK()
  -- nothing changed since the last update: no string work at all
  if not force and last.n == n and last.total == total and last.cast == cast and last.mode == mode and last.up == up
     and last.cost == cast.cost and last.show == show and last.eng == eng then return end
  last.n, last.total, last.cast, last.mode, last.up, last.cost, last.show, last.eng = n, total, cast, mode, up, cast.cost, show, eng

  btn.count:SetText(n)
  btn.line1:SetText(n == 1 and "1 gem missing" or (n .. " gems missing"))
  btn.line3:SetAlpha(1); btn.line3ok:SetAlpha(0); btn.line3ok:SetText("")
  btn.shade:SetAlpha(0); btn.need:SetAlpha(1)
  state.live = nil
  if show then
    local cost, name = cast.cost, Short(cast.g)
    local costText = cost > 0 and (" (" .. cost .. " mana)") or ""
    state.live = { }
    if mode == "pay" then
      btn.need:SetText("")
      SetLine(btn.line2, "|cff40ff40Ready|r  " .. name .. costText)
      if up and up.cost > 0 then                                   -- a better gem exists that the mana does not pay for yet
        state.live.up = true
        SetLine(btn.line3, "|cffffb333" .. Short(up.g) .. ": cost " .. up.cost .. "|r", "|cffffb333" .. Short(up.g) .. ": need %.0f more|r", ShortCurve(up.cost, MaxMana()), "0000")
      elseif n > 1 and total > cost then
        state.live.all = true
      else
        SetLine(btn.line3, "")
      end
      btn.icon:SetDesaturated(false)
      btn:SetBackdropBorderColor(COL_OK[1], COL_OK[2], COL_OK[3], 1)
    elseif mode == "short" then
      state.live.need = true                                         -- the missing mana, centred in the icon
      btn.need:SetTextColor(COL_NEED[1], COL_NEED[2], COL_NEED[3])
      SetLine(btn.line2, "|cffff4040Not enough mana|r  " .. name .. costText)
      if n > 1 and total > cost then state.live.all = true else SetLine(btn.line3, "") end
      btn.icon:SetDesaturated(true)
      btn:SetBackdropBorderColor(COL_BAD[1], COL_BAD[2], COL_BAD[3], 1)
    else                                                             -- the game does not say if the mana is enough
      if eng and ReadyCurve(cost, MaxMana(), 1, 0) then
        state.live.fade = true                                       -- the game fades the missing mana and a dark layer in and out
        btn.need:SetTextColor(1, 0.7, 0.2)
        SetLine(btn.line2, "|cffffb333" .. name .. ": " .. (cost > 0 and (cost .. " mana") or "cost unknown") .. "|r")
        if n > 1 and total > cost then state.live.all = true else SetLine(btn.line3, "") end
      else
        btn.need:SetTextColor(1, 0.7, 0.2)
        btn.need:SetText(cost > 0 and cost or "!")
        SetLine(btn.line2, "|cffffb333cost " .. cost .. " (current mana unreadable)|r")
        SetLine(btn.line3, "")
      end
      btn.icon:SetDesaturated(false)
      btn:SetBackdropBorderColor(COL_IDLE[1], COL_IDLE[2], COL_IDLE[3], 1)
    end
    if state.live.all then                                           -- (filled by UpdateLive: it holds the hidden number; its width is measured with plain digits)
      btn.line3:SetText("")
      btn.meas:SetText(("All %d: %d mana  need 0000 more"):format(n, total))
      btn.line3.textW = btn.meas:GetStringWidth()
    end
  else
    btn.need:SetText("")
    btn.line2:SetText(""); btn.line3:SetText("")
    btn.line2.textW, btn.line3.textW = 0, 0
    btn.icon:SetDesaturated(false); btn:SetBackdropBorderColor(COL_IDLE[1], COL_IDLE[2], COL_IDLE[3], 1)
  end
  btn.FitBg()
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
    Number(btn.need, "%.0f", ShortCurve(cast.cost, max))
    Drive(btn.need, ReadyCurve(cast.cost, max, 1, 0))
    Drive(btn.shade, ReadyCurve(cast.cost, max, 0.55, 0))
  end
  if live.up and state.up then
    Number(btn.line3, "|cffffb333" .. Short(state.up.g) .. ": need %.0f more|r", ShortCurve(state.up.cost, max))
  elseif live.all then
    -- "All 3: 2400 mana  ok" or "... need 1200 more": both lines stand on the same spot, the game fades the right one in
    local total = state.total
    local fmt = ("All %d: %d mana  |cffff4040need %%.0f more|r"):format(#state.missing, total)
    local okText = ("All %d: %d mana  |cff40ff40ok|r"):format(#state.missing, total)
    local need = ShortCurve(total, max)
    if need and Number(btn.line3, fmt, need) then
      btn.line3ok:SetText(okText)
      Drive(btn.line3, ReadyCurve(total, max, 1, 0)); Drive(btn.line3ok, ReadyCurve(total, max, 0, 1))
    else
      btn.line3:SetAlpha(1); btn.line3ok:SetText("")
      SetLine(btn.line3, ("All %d: %d mana"):format(#state.missing, total))
      btn.FitBg()
    end
  end
end

---------------------------------------------------------------- applying
local applied                                    -- the switch as the button shows it (the button can only change out of combat)

-- sets what the button casts (out of combat only: it is a secure button)
local function Place(m, mode, up)
  state.mode, state.up = mode, up
  if state.cast == m and btn:GetAttribute("spell") == m.g.name then return end
  state.cast = m
  btn:SetAttribute("type", "spell")
  btn:SetAttribute("spell", m.g.name)
  local tex = C_Spell and C_Spell.GetSpellTexture and C_Spell.GetSpellTexture(m.id)
  btn.icon:SetTexture(tex or "Interface\\Icons\\INV_Misc_Gem_Variety_02")
end

-- the mana may have moved: choose again (out of combat); in combat the button keeps its spell and only the colours follow
local function Repick()
  if #state.missing == 0 then return end
  if InCombatLockdown() then
    local c = state.cast
    if c then
      c.afford = Afford(c.id)
      state.mode = (c.afford == true and "pay") or (c.afford == false and "short") or "unknown"
    end
    return
  end
  Place(Choose())
end

local function Apply()
  Style()
  if InCombatLockdown() then state.pending = true return end
  state.pending = false
  applied = Enabled()
  if not applied then                              -- switched off: nothing on screen, the key has nothing to press
    state.missing, state.total, state.cast, state.live = {}, 0, nil, nil
    btn.pulse:Stop(); btn:SetAttribute("type", nil); btn:Hide()
    return
  end
  btn:SetAttribute("type", "spell")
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
  UpdateTicks(); UpdateBar(); UpdateText(true); UpdateLive()
end

-- every mana change: choose again, redraw what the game answers (at most four times a second)
local function Refresh()
  if not (Enabled() and btn:IsShown() and #state.missing > 0) then return end
  Repick(); UpdateTicks(); UpdateBar(); UpdateText(); UpdateLive()
end
local pokeAt, pokeQueued = -10, false
local function Poke()
  if pokeQueued then return end
  local wait = 0.25 - (GetTime() - pokeAt)
  if wait <= 0 then pokeAt = GetTime(); Refresh(); return end
  pokeQueued = true
  C_Timer.After(wait, function() pokeQueued = false; pokeAt = GetTime(); Refresh() end)
end

-- right before a click (out of combat): look at the mana once more, so the gem that is cast is the right one for this moment
btn:SetScript("PreClick", function()
  if InCombatLockdown() or not Enabled() or #state.missing == 0 then return end
  Repick()
end)

---------------------------------------------------------------- tooltip
btn:SetScript("OnEnter", function(self)
  GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
  GameTooltip:SetText("Mage Gems", 1, 0.82, 0)
  for _, m in ipairs(state.missing) do
    local a = Afford(m.id)
    local tag = (a == true and "  |cff40ff40enough mana|r") or (a == false and "  |cffff4040not enough mana|r") or ""
    GameTooltip:AddLine(("%s%s%s%s"):format(m.g.gem, m.cost > 0 and ("  (" .. m.cost .. " mana)") or "", tag, m == state.cast and "  <" or ""), 1, 1, 1)
  end
  GameTooltip:AddLine(" ")
  if state.cast then
    local how = Opt("pick", true) and "the best gem your mana pays for" or "the best gem you are missing"
    GameTooltip:AddLine("Click: conjure " .. state.cast.g.gem .. " (" .. how .. ")", 0.7, 0.7, 0.7)
  else
    GameTooltip:AddLine("Click: conjure the next missing gem", 0.7, 0.7, 0.7)
  end
  GameTooltip:AddLine("Shift+drag: move", 0.7, 0.7, 0.7)
  GameTooltip:Show()
end)
btn:SetScript("OnLeave", GameTooltip_Hide)
local saidOff = 0
btn:HookScript("PostClick", function()                      -- (a key press arrives as a click down and a click up)
  if not Enabled() and GetTime() - saidOff > 1 then saidOff = GetTime(); say("switched off. /mg on switches it on again.") end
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

ev:SetScript("OnEvent", function(_, event, unit, powerType)
  if event == "PLAYER_LOGIN" then
    local p = MageGemsDB.pos
    if p then btn:ClearAllPoints(); btn:SetPoint(p[1], UIParent, p[2], p[3], p[4]) end
    btn:SetScale(Opt("scale", 1))
    if MageSuite then MageGems_RegisterSuite() end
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
-- the ON/OFF switch (the page button, /mg on|off). The button is a secure one: in combat the change waits for the end of combat.
local function SetEnabled(on)
  on = on and true or false
  MageGemsDB.enabled = on
  if InCombatLockdown() then say(on and "will switch on when combat ends." or "will switch off when combat ends.") end
  Apply()
end

local function SetPick(on)
  MageGemsDB.pick = on and true or false
  if InCombatLockdown() then say("the choice follows your mana from the end of combat on.") return end
  Apply()
end

function MageGems_RegisterSuite()
  MageSuite.Register("MageGems", {
    title = "Mana Gems", shortTitle = "Mana Gems",
    switch = {
      label = "Mana gem button",
      help = "Off: the button is hidden, its key does nothing and your bags are not looked at. Your settings are kept.",
      get = Enabled, set = SetEnabled,
      note = function() if applied ~= nil and applied ~= Enabled() then return "applies when combat ends" end end,
    },
    icon = "Interface\\Icons\\INV_Misc_Gem_Variety_02", version = (function() local f = (C_AddOns and C_AddOns.GetAddOnMetadata) or _G.GetAddOnMetadata; return f and f("MageGems", "Version") or nil end)(),
    notes = "One button conjures the best mana gem you are missing that your mana can pay for right now, and waits on the cheapest one when it can pay for none. It shows how many gems are missing and how much mana is still short, and hides when every gem is in your bags.",
    commands = { "/mg  - status and help", "/mg on | off", "/mg pick on | off  - choose the gem by your mana", "/mg debug  - gem and mana diagnostics", "/mg scale 1.2", "/mg reset  - reset position", "Shift+drag the button to move it" },
    options = {
      { type = "header", label = "Button" },
      { type = "toggle", label = "Choose the gem by my mana", get = function() return Opt("pick", true) end, set = SetPick },
      { type = "text", label = "On: the button conjures the best gem your mana pays for right now (the gem can change as your mana changes). Off: always the best gem you are missing." },
      { type = "toggle", label = "Show mana needed", get = function() return Opt("showMana", true) end,
        set = function(v) MageGemsDB.showMana = v; tickKey = nil; Refresh(); UpdateText(true); UpdateLive() end },
      { type = "stepper", label = "Button size", min = 50, max = 250, step = 10, fmt = "%d%%",
        get = function() return math.floor(Opt("scale", 1) * 100 + 0.5) end,
        set = function(v) MageGemsDB.scale = v / 100; if not InCombatLockdown() then btn:SetScale(v / 100) end end },
      { type = "button", label = "Reset position", func = function()
          if InCombatLockdown() then return end
          MageGemsDB.pos = nil; btn:ClearAllPoints(); btn:SetPoint("CENTER", UIParent, "CENTER", 0, -180) end },
      { type = "button", label = "Check bags now", func = function() Apply() end },
      { type = "header", label = "Keys" },
      { type = "text", label = "Bind a key under Esc > Options > Keybindings > AddOns > Mage Gems, or just click the button. Shift+drag moves it." },
    },
  })
end

local function Yn(v) return v == true and "yes" or (v == false and "no" or "no answer") end

SLASH_MAGEGEMS1 = "/mg"
SlashCmdList["MAGEGEMS"] = function(msg)
  msg = (msg or ""):lower()
  local cmd, a = msg:match("^(%S*)%s*(%S*)")
  if cmd == "on" or cmd == "off" then
    SetEnabled(cmd == "on")
    say(cmd == "on" and "on." or "off.")
  elseif cmd == "pick" and (a == "on" or a == "off") then
    SetPick(a == "on")
    say("choose the gem by my mana: " .. a .. ".")
  elseif cmd == "scale" and tonumber(a) then
    MageGemsDB.scale = math.max(0.5, math.min(2.5, tonumber(a)))
    if not InCombatLockdown() then btn:SetScale(MageGemsDB.scale) end
    say("scale " .. MageGemsDB.scale)
  elseif cmd == "reset" then
    if InCombatLockdown() then say("not in combat.") return end
    MageGemsDB.pos = nil; btn:ClearAllPoints(); btn:SetPoint("CENTER", UIParent, "CENTER", 0, -180)
  elseif cmd == "debug" then
    local raw = UnitPower("player", MANA)
    say(("showMana=%s  pick=%s  mana is hidden=%s  max mana=%s  UnitPowerPercent=%s  curves=%s (argument order %s)"):format(tostring(Opt("showMana", true)), tostring(Opt("pick", true)),
        tostring(IsSecret(raw)), tostring(MaxMana()), tostring(UnitPowerPercent ~= nil), tostring(EngineOK()), tostring(engine.variant)))
    say(("button shown=%s  casts=%s  mode=%s  in combat=%s"):format(tostring(btn:IsShown()), state.cast and state.cast.g.name or "-", tostring(state.mode), tostring(InCombatLockdown() and true or false)))
    for _, g in ipairs(GEMS) do
      local id, known = SpellInfo(g)
      say(("%s: spell %s known=%s  in bags=%d  mana cost=%d  enough mana=%s"):format(g.gem, tostring(id), tostring(known), Count(g), ManaCost(id), Yn(Afford(id))))
    end
  else
    Apply()
    if not Enabled() then say("switched off. /mg on switches it on again.") return end
    local miss = {}
    for _, m in ipairs(state.missing) do miss[#miss + 1] = m.g.gem end
    say(#miss == 0 and "all gems you can conjure are in your bags." or ("missing: " .. table.concat(miss, ", ")))
    if state.cast then say("the button conjures: " .. state.cast.g.gem .. (Opt("pick", true) and " (the best one your mana pays for)." or ".")) end
    say("/mg scale 1.2  |  /mg reset  |  /mg on | off  |  /mg pick on | off  |  Shift+drag the button to move it")
  end
end

MageGemsDB = MageGemsDB or {}
btn:Hide()
