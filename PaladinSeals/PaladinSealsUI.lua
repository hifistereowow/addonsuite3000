-- PaladinSeals (HUD): the seal ring, the Holy Shield / Vengeance gauge, the Hammer of Wrath icon, the reminders, the settings page.
--
-- One cluster of round gauges (a ring that runs down with the time left, the spell's icon inside, the seconds and the stacks on top):
--
--                 ( Hammer of Wrath )
--        ( Seal )   ( Holy Shield  or  Vengeance )
--
-- and, apart from it, a row of buttons for buffs that are missing. The reminders are real buttons (a click casts the spell), and the
-- game does not let an addon change a button in a fight: so they are hidden by the game's own state driver while you fight, and which
-- ones show is decided outside combat. Everything else on the screen is plain frames that may change at any time.
--
-- Where the game hides the numbers of a buff in combat the gauges are driven by the game itself (see PaladinSeals.lua): the ring and the
-- seconds come from its duration object, the "few seconds left" glow and the Hammer of Wrath icon from curves, and nothing is read.

local _, class = UnitClass("player")
if class ~= "PALADIN" then return end
local P = PaladinSeals
if not P then return end

local Num, Str, Readable, IsSecret, Call = P.Num, P.Str, P.Readable, P.IsSecret, P.Call
local Opt, Say, InCombat = P.Opt, P.Say, P.InCombat
local GetTime = GetTime
local floor, ceil, sin = math.floor, math.ceil, math.sin

local MEDIA = "Interface\\AddOns\\PaladinSeals\\Media\\"
local RING = MEDIA .. "ring"
local QUESTION = "Interface\\Icons\\INV_Misc_QuestionMark"
local GREY = { 0.62, 0.62, 0.70 }
local FONT = STANDARD_TEXT_FONT or "Fonts\\FRIZQT__.TTF"

local SEAL_SIZE, SPEC_SIZE, HAMMER_SIZE = 76, 58, 52
local REM_SIZE, REM_GAP = 36, 5
local HAMMER_COLOR = { 1, 0.62, 0.12 }

local S = { unlocked = false, test = nil, hammer = nil, remSig = "", layoutPending = false, remPending = false, lastPoll = 0 }
P.S = S

---------------------------------------------------------------- what is followed
-- (live: how often the buff that is up is asked for again by its instance id; proc: Vengeance is not cast, so in a fight the game's hidden
-- buffs are searched for it)
local TRACKS = {
  seal = P.NewTrack({ cands = P.SEALS, pattern = "^Seal of ", duration = 30, live = 1 }),
  shield = P.NewTrack({ cands = P.SHIELD, stacks = true, duration = 10, live = 0.1 }),
  veng = P.NewTrack({ cands = P.VENGEANCE, stacks = true, duration = 30, live = 0.1, proc = true,
                      known = function() return P.Spec() == "ret" and P.VengeanceKnown() end }),
}
P.tracks = TRACKS

local function Enabled() return Opt("enabled") ~= false end
P.Enabled = Enabled

local function RegisterAll()
  for _, T in pairs(TRACKS) do T.Register() end
  S.idleIcon = nil
end

local function SyncAll()
  for _, T in pairs(TRACKS) do P.Try("sync", T.Sync) end            -- (one gauge failing does not stop the others)
end

-- the picture for a gauge that has nothing to show: the icon of the first seal the player knows
local function IdleSealIcon()
  if S.idleIcon then return S.idleIcon end
  for _, c in ipairs(P.SEALS) do
    if P.KnownAny(c.ids, c.en) then S.idleIcon = c.icon or c.fallback; return S.idleIcon end
  end
  local c = P.SEALS[1]
  return c.icon or c.fallback
end

local function YesNo(fn, ...)
  if not fn then return nil end
  local ok, r = pcall(fn, ...)
  if not ok or IsSecret(r) then return nil end
  if r then return true end
  return false
end

local function Try(obj, method, ...)
  local f = obj and obj[method]
  if f then pcall(f, obj, ...) end
end

---------------------------------------------------------------- a gauge: ring, icon, seconds, stacks
local Gauge = {}
Gauge.__index = Gauge

local function NewGauge(parent, size)
  local g = setmetatable({ size = size }, Gauge)
  local f = CreateFrame("Frame", nil, parent)
  f:SetSize(size, size)
  g.f = f
  g.track = f:CreateTexture(nil, "BACKGROUND")
  g.track:SetAllPoints(); g.track:SetTexture(RING); g.track:SetVertexColor(0.03, 0.02, 0.07, 0.72)
  g.icon = f:CreateTexture(nil, "ARTWORK")
  g.icon:SetPoint("CENTER", 0, 0); g.icon:SetSize(size * 0.60, size * 0.60); g.icon:SetTexCoord(0.08, 0.92, 0.08, 0.92)
  g.full = f:CreateTexture(nil, "BORDER")                      -- the whole ring, for a buff with no time on it
  g.full:SetAllPoints(); g.full:SetTexture(RING); g.full:Hide()
  local cd = CreateFrame("Cooldown", nil, f, "CooldownFrameTemplate")
  cd:SetAllPoints()
  cd.noCooldownCount = true                                    -- (other addons: no numbers of your own on this one)
  Try(cd, "SetSwipeTexture", RING)
  Try(cd, "SetSwipeColor", 1, 1, 1, 0.95)
  Try(cd, "SetDrawEdge", false)
  Try(cd, "SetDrawBling", false)
  Try(cd, "SetDrawSwipe", true)
  Try(cd, "SetHideCountdownNumbers", true)
  Try(cd, "SetReverse", false)                                 -- the colour is what is LEFT: the ring runs down
  g.cd = cd
  g.warnF = CreateFrame("Frame", nil, f)                       -- its alpha is on or off (maybe by the game), the glow inside pulses
  g.warnF:SetAllPoints(); g.warnF:SetFrameLevel(cd:GetFrameLevel() + 1); g.warnF:SetAlpha(0)
  g.warn = g.warnF:CreateTexture(nil, "OVERLAY")
  g.warn:SetAllPoints(); g.warn:SetTexture(RING); g.warn:SetVertexColor(1, 0.18, 0.12, 1); g.warn:SetBlendMode("ADD")
  local over = CreateFrame("Frame", nil, f)
  over:SetAllPoints(); over:SetFrameLevel(cd:GetFrameLevel() + 3)
  g.over = over
  g.num = over:CreateFontString(nil, "OVERLAY")
  g.num:SetFont(FONT, floor(size * 0.30), "OUTLINE"); g.num:SetPoint("CENTER", f, "CENTER", 0, 0); g.num:SetText("")
  g.stack = over:CreateFontString(nil, "OVERLAY")
  g.stack:SetFont(FONT, floor(size * 0.27), "OUTLINE"); g.stack:SetPoint("BOTTOMRIGHT", f, "BOTTOMRIGHT", -3, 6)
  g.stack:SetTextColor(1, 0.92, 0.55); g.stack:SetText("")
  g.label = over:CreateFontString(nil, "OVERLAY")
  g.label:SetFont(FONT, 11, "OUTLINE"); g.label:SetPoint("TOP", f, "BOTTOM", 0, 1); g.label:SetTextColor(1, 0.35, 0.28); g.label:SetText("")
  return g
end

function Gauge:SetIcon(tex)
  tex = tex or QUESTION
  if self.iconTex ~= tex then self.iconTex = tex; self.icon:SetTexture(tex) end
end

function Gauge:SetColor(c)
  c = c or GREY
  if self.color ~= c then
    self.color = c
    Try(self.cd, "SetSwipeColor", c[1], c[2], c[3], 0.95)
    self.full:SetVertexColor(c[1], c[2], c[3], 0.9)
  end
end

function Gauge:SetIdle(idle)
  if self.idle ~= idle then
    self.idle = idle
    self.icon:SetDesaturated(idle and true or false)
    self.icon:SetAlpha(idle and 0.42 or 1)
  end
end

-- the ring: from the numbers when there are any, from the game's duration object when there is only that
function Gauge:Ring(v)
  local mode, key
  if v and v.src == "native" and v.obj then mode, key = "obj", "o" .. tostring(v.obj)
  elseif v and v.expires and v.duration then mode, key = "time", ("t%.2f/%.2f"):format(v.expires, v.duration)
  elseif v and v.permanent then mode, key = "perm", "perm"
  else mode, key = "none", "none" end
  if key == self.ringKey then return end
  self.ringKey = key
  if mode == "obj" then
    self.full:Hide()
    if not pcall(self.cd.SetCooldownFromDurationObject, self.cd, v.obj) then self.cd:Clear() end
  elseif mode == "time" then
    self.full:Hide()
    self.cd:SetCooldown(v.expires - v.duration, v.duration)
  elseif mode == "perm" then
    self.cd:Clear(); self.full:Show()
  else
    self.cd:Clear(); self.full:Hide()
  end
end

-- seconds on top of the icon
function Gauge:Seconds(v, now, low)
  local fs = self.num
  if v and v.src == "native" and v.obj then
    if not pcall(function() fs:SetFormattedText("%.0f", v.obj:GetRemainingDuration()) end) then fs:SetText("") end
    fs:SetTextColor(1, 1, 1)
  elseif v and v.expires then
    local left = v.expires - now
    if left < 0 then left = 0 end
    local text
    if left >= 60 then text = ("%dm"):format(ceil(left / 60))
    elseif left >= 3 then text = ("%d"):format(ceil(left))
    else text = ("%.1f"):format(left) end
    fs:SetText(text)
    if low > 0 and left <= low then fs:SetTextColor(1, 0.35, 0.3) else fs:SetTextColor(1, 1, 1) end
  else
    fs:SetText("")
  end
end

function Gauge:Stacks(v)
  local fs = self.stack
  if v and v.stack and v.stack >= 1 then fs:SetText(tostring(v.stack))
  elseif v and v.stackText ~= nil then
    if not pcall(fs.SetText, fs, v.stackText) then fs:SetText("") end
  else fs:SetText("") end
end

-- the red glow: on (plain), or handed to the game when only it knows how much time is left
function Gauge:Glow(on, hiddenValue, now)
  if hiddenValue ~= nil then
    if not P.SetAlphaFrom(self.warnF, hiddenValue) then self.warnF:SetAlpha(0) end
  else
    self.warnF:SetAlpha(on and 1 or 0)
  end
  self.warn:SetAlpha(0.5 + 0.4 * sin(now * 7))
end

-- v: the state of a buff (or nil: nothing up). o: { idleIcon, color, low, warn (plain "nothing" warning), label }
function Gauge:Paint(v, now, o)
  local low = o.low or 0
  if v then
    self:SetIcon(v.icon or o.idleIcon)
    self:SetColor(v.cand and v.cand.color or o.color)
    self:SetIdle(false)
    self:Ring(v)
    self:Seconds(v, now, low)
    self:Stacks(v)
    self.label:SetText("")
    local on, hidden = false, nil
    if low > 0 then
      if v.src == "native" and v.obj then hidden = P.TimeBelow(v.obj, low)
      elseif v.expires and (v.expires - now) <= low then on = true end
    end
    self:Glow(on, hidden, now)
  else
    self:SetIcon(o.idleIcon)
    self:SetColor(o.color)
    self:SetIdle(true)
    self:Ring(nil)
    self:Seconds(nil, now, low)
    self:Stacks(nil)
    self.label:SetText(o.label or "")
    self:Glow(o.warn and true or false, nil, now)
  end
end

---------------------------------------------------------------- the cluster
local hud = CreateFrame("Frame", "PaladinSealsHUD", UIParent)
hud:SetSize(SEAL_SIZE, SEAL_SIZE)
hud:SetMovable(true); hud:SetClampedToScreen(true)
hud:SetFrameStrata("MEDIUM")
hud:Hide()
P.hud = hud

local gSeal = NewGauge(hud, SEAL_SIZE)
gSeal.f:SetPoint("CENTER", hud, "CENTER", 0, 0)
local gSpec = NewGauge(hud, SPEC_SIZE)
-- a buff that was only guessed (see PaladinSeals.lua, T.Gate) is drawn here, over the dim gauge, and the game decides whether it shows
local guessHolder = CreateFrame("Frame", nil, hud)
guessHolder:SetSize(1, 1); guessHolder:SetPoint("CENTER", hud, "CENTER", 0, 0)
guessHolder:SetFrameLevel(hud:GetFrameLevel() + 8)
local gGuess = NewGauge(guessHolder, SPEC_SIZE)
gGuess.f:Hide()
local gHammer = NewGauge(hud, HAMMER_SIZE)
gHammer.f:SetPoint("BOTTOM", hud, "TOP", 0, 6)
gHammer.icon:SetTexture(P.HammerIcon()); gHammer.iconTex = P.HammerIcon()
gHammer.full:SetVertexColor(1, 0.62, 0.12, 0.95)
P.gauges = { seal = gSeal, spec = gSpec, hammer = gHammer, guess = gGuess }

-- the handles that show while the frames are unlocked
local function MakeHandle(parent, text)
  local h = CreateFrame("Button", nil, parent)
  h:Hide()
  h.bg = h:CreateTexture(nil, "BACKGROUND"); h.bg:SetAllPoints(); h.bg:SetColorTexture(0.96, 0.55, 0.73, 0.16)
  local e = 2
  for _, edge in ipairs({ { "TOPLEFT", "TOPRIGHT", 0, e }, { "BOTTOMLEFT", "BOTTOMRIGHT", 0, -e } }) do
    local t = h:CreateTexture(nil, "BORDER"); t:SetColorTexture(0.96, 0.55, 0.73, 0.9)
    t:SetPoint(edge[1], h, edge[1], 0, 0); t:SetPoint(edge[2], h, edge[2], 0, 0); t:SetHeight(e)
  end
  h.text = h:CreateFontString(nil, "OVERLAY"); h.text:SetFont(FONT, 10, "OUTLINE"); h.text:SetPoint("BOTTOM", h, "TOP", 0, 2)
  h.text:SetText(text); h.text:SetTextColor(0.96, 0.55, 0.73)
  h:RegisterForDrag("LeftButton")
  return h
end
P.MakeHandle = MakeHandle
local hudHandle = MakeHandle(hud, "Paladin Seals: drag to move")
hudHandle:SetPoint("TOPLEFT", hud, "CENTER", -112, 100)
hudHandle:SetPoint("BOTTOMRIGHT", hud, "CENTER", 112, -52)

-- the reminder row (a protected frame: it holds buttons that cast)
local rem = CreateFrame("Frame", "PaladinSealsReminders", UIParent)
rem:SetSize(REM_SIZE, REM_SIZE)
rem:SetMovable(true); rem:SetClampedToScreen(true)
if RegisterStateDriver then pcall(RegisterStateDriver, rem, "visibility", "[combat] hide; show") end
local remHandle = MakeHandle(UIParent, "Reminders: drag to move")
remHandle:SetSize(4 * REM_SIZE + 3 * REM_GAP + 8, REM_SIZE + 8)
remHandle:SetPoint("CENTER", rem, "CENTER", 0, 0)
remHandle.text:ClearAllPoints(); remHandle.text:SetPoint("TOP", remHandle, "BOTTOM", 0, -2)      -- (below: above it is the swing bar)

local remButtons = {}
local MAX_REMINDERS = 4
local function MakeReminder(i)
  local b = CreateFrame("Button", "PaladinSealsReminder" .. i, rem, "SecureActionButtonTemplate")
  b:SetSize(REM_SIZE, REM_SIZE)
  b:RegisterForClicks("AnyUp", "AnyDown")
  b:SetAttribute("type", "spell")
  b:SetAttribute("unit", "player")
  b.edge = b:CreateTexture(nil, "BACKGROUND"); b.edge:SetPoint("TOPLEFT", -2, 2); b.edge:SetPoint("BOTTOMRIGHT", 2, -2)
  b.edge:SetColorTexture(0.96, 0.55, 0.73, 0.9)
  b.icon = b:CreateTexture(nil, "ARTWORK"); b.icon:SetAllPoints(); b.icon:SetTexCoord(0.08, 0.92, 0.08, 0.92)
  b:SetScript("OnEnter", function(self)
    if not GameTooltip then return end
    GameTooltip:SetOwner(self, "ANCHOR_TOP")
    GameTooltip:SetText(self.title or "Missing buff")
    GameTooltip:AddLine("Missing. Click to cast it.", 1, 1, 1)
    GameTooltip:Show()
  end)
  b:SetScript("OnLeave", function() if GameTooltip then GameTooltip:Hide() end end)
  b:Hide()
  return b
end
for i = 1, MAX_REMINDERS do remButtons[i] = MakeReminder(i) end

---------------------------------------------------------------- where things are
local function Scale() return math.max(0.5, math.min(2.5, tonumber(Opt("scale")) or 1)) end
P.Scale = Scale

local function LayoutHud()
  local sc = Scale()
  hud:SetScale(sc)
  local pos = PaladinSealsDB and PaladinSealsDB.pos
  hud:ClearAllPoints()
  hud:SetPoint("CENTER", UIParent, "CENTER", ((pos and pos.x) or 0) / sc, ((pos and pos.y) or -130) / sc)
  for _, g in ipairs({ gSpec, gGuess }) do
    g.f:ClearAllPoints()
    if Opt("side") == "left" then g.f:SetPoint("RIGHT", hud, "LEFT", -6, -4) else g.f:SetPoint("LEFT", hud, "RIGHT", 6, -4) end
  end
end

local function LayoutRem()
  if InCombatLockdown() then S.layoutPending = true; return end
  local sc = Scale()
  rem:SetScale(sc)
  local pos = PaladinSealsDB and PaladinSealsDB.remPos
  rem:ClearAllPoints()
  rem:SetPoint("CENTER", UIParent, "CENTER", ((pos and pos.x) or 0) / sc, ((pos and pos.y) or -215) / sc)
end

-- where a frame is, as an offset from the middle of the screen in screen units (so that the size can change without moving it)
local function SavePos(frame, key)
  local cx, cy = frame:GetCenter()
  local ux, uy = UIParent:GetCenter()
  if not (cx and ux) then return end
  local es = frame:GetEffectiveScale() / UIParent:GetEffectiveScale()
  if PaladinSealsDB then PaladinSealsDB[key] = { x = floor(cx * es - ux + 0.5), y = floor(cy * es - uy + 0.5) } end
end
P.SavePos = SavePos

hudHandle:SetScript("OnDragStart", function() hud:StartMoving() end)
hudHandle:SetScript("OnDragStop", function() hud:StopMovingOrSizing(); SavePos(hud, "pos"); LayoutHud() end)
remHandle:SetScript("OnDragStart", function() if not InCombatLockdown() then rem:StartMoving() end end)
remHandle:SetScript("OnDragStop", function()
  rem:StopMovingOrSizing()
  if InCombatLockdown() then return end
  SavePos(rem, "remPos"); LayoutRem()
end)

---------------------------------------------------------------- the preview (also shown while the frames are unlocked)
local Fake = { seal = {}, spec = {} }
local function FakeViews(now)
  local t = S.test
  local ph = (now - t.t0) % 30
  local sc = P.SEALS[1]
  local f = Fake.seal
  f.key, f.cand, f.icon, f.src, f.duration, f.expires = sc.key, sc, sc.icon or sc.fallback, "cast", 30, now - ph + 30
  f.permanent, f.obj, f.stack, f.stackText = nil, nil, nil, nil
  local spec = P.Spec()
  local g = Fake.spec
  if spec == "prot" then
    local c = P.SHIELD[1]
    g.key, g.cand, g.icon, g.src, g.duration, g.expires = c.key, c, c.icon or c.fallback, "cast", 10, now - (ph % 10) + 10
    g.stack = 4 - floor((ph % 10) / 2.5)
  else
    local c = P.VENGEANCE[1]
    g.key, g.cand, g.icon, g.src, g.duration, g.expires = c.key, c, c.icon or c.fallback, "cast", 30, now - ph + 30
    g.stack = 1 + floor(ph / 6)
  end
  return Fake.seal, Fake.spec
end

---------------------------------------------------------------- Hammer of Wrath
local function HammerUpdate()
  local g = gHammer
  S.hammer = nil
  if S.test then
    S.hammer = "show"
    g.f:SetAlpha(1)
    return
  end
  if not (Enabled() and Opt("hammer") and P.HammerKnown()) then return end
  if YesNo(UnitExists, "target") ~= true or YesNo(UnitCanAttack, "player", "target") ~= true or YesNo(UnitIsDead, "target") == true then return end
  local pct = P.HealthPercent("target")
  if pct then
    S.hammer = (pct <= P.HAMMER.execute) and "show" or nil
    g.f:SetAlpha(1)
    return
  end
  local v = P.HealthBelow("target", P.HAMMER.execute)       -- the game decides: 1 below the limit, 0 above it
  if v ~= nil and P.SetAlphaFrom(g.f, v) then S.hammer = "curve" end
end

---------------------------------------------------------------- the picture
local function Render(now)
  now = now or GetTime()
  if S.test and not S.test.forever and now > S.test.untilT then S.test = nil; HammerUpdate() end
  if P.Swing then P.Swing.Refresh(now) end                      -- (the swing bar has rules of its own)
  local fake, fakeSpec
  if S.test then fake, fakeSpec = FakeViews(now) end
  local show = Enabled() and (S.unlocked or S.test ~= nil or not Opt("combatOnly") or InCombat())
  if hud:IsShown() ~= show then hud:SetShown(show) end
  if not show then return end
  local spec = P.Spec()
  local low = tonumber(Opt("lowWarn")) or 0
  local idleIcon = IdleSealIcon()

  -- the seal
  do
    local T = TRACKS.seal
    local v = fake or (T.s.key and T.s or nil)
    local known = fake ~= nil or P.SealKnown()
    local noSeal = fake == nil and Opt("noSeal") and known and v == nil and T.none == true and InCombat()
    if Opt("seal") and known and (v or noSeal or fake or not Opt("hideIdle")) then
      gSeal.f:Show()
      gSeal:Paint(v, now, { idleIcon = idleIcon, color = GREY, low = low, warn = noSeal, label = noSeal and "NO SEAL" or nil })
    else
      gSeal.f:Hide()
    end
  end

  -- Holy Shield or Vengeance
  do
    local T, known, wanted, cands
    if spec == "prot" then T, known, wanted, cands = TRACKS.shield, P.ShieldKnown(), Opt("shield"), P.SHIELD
    else T, known, wanted, cands = TRACKS.veng, P.VengeanceKnown(), Opt("vengeance"), P.VENGEANCE end
    local v = fakeSpec or (T.s.key and T.s or nil)
    local c = cands[1]
    local guessed = (not fakeSpec) and v ~= nil and v.how == "guess"
    if wanted and (known or fakeSpec) and (v or not Opt("hideIdle") or fakeSpec) then
      local o = { idleIcon = c.icon or c.fallback, color = c.color, low = low }
      if guessed and Opt("hideIdle") then gSpec.f:Hide() else gSpec.f:Show() end
      if guessed then gSpec:Paint(nil, now, o) else gSpec:Paint(v, now, o) end     -- (a guess is drawn by the gauge over this one)
      if guessed then
        -- the buff is a guess: the game checks whether its whole time is what the buff has, and that answer (hidden) is the alpha
        gGuess.f:Show()
        gGuess:Paint(v, now, o)
        if not P.SetAlphaFrom(gGuess.f, T.Gate()) then gGuess.f:SetAlpha(0) end
      else
        gGuess.f:Hide()
      end
    else
      gSpec.f:Hide(); gGuess.f:Hide()
    end
  end

  -- Hammer of Wrath
  if S.hammer then
    gHammer.f:Show()
    gHammer:SetIdle(false)
    gHammer:SetColor(HAMMER_COLOR)
    gHammer.full:Show(); gHammer.full:SetAlpha(0.6 + 0.4 * sin(now * 5))
    gHammer.num:SetText(""); gHammer.stack:SetText("")
  else
    gHammer.f:Hide()
  end
end
P.Render = Render

---------------------------------------------------------------- the reminders
local BLESSINGS = {
  might     = { en = "Blessing of Might",     greater = "Greater Blessing of Might",     ids = { 19740, 19834, 19835, 19836, 19837, 19838, 25291 }, gids = { 25782, 25916 } },
  kings     = { en = "Blessing of Kings",     greater = "Greater Blessing of Kings",     ids = { 20217 },                                           gids = { 25898 } },
  wisdom    = { en = "Blessing of Wisdom",    greater = "Greater Blessing of Wisdom",    ids = { 19742, 19850, 19852, 19853, 19854, 25290 },        gids = { 25894, 25918 } },
  salvation = { en = "Blessing of Salvation", greater = "Greater Blessing of Salvation", ids = { 1038 },                                            gids = { 25895 } },
  light     = { en = "Blessing of Light",     greater = "Greater Blessing of Light",     ids = { 19977, 19978, 19979 },                             gids = { 25890 } },
  sanctuary = { en = "Blessing of Sanctuary", greater = "Greater Blessing of Sanctuary", ids = { 20911, 20912, 20913 },                             gids = { 25899 } },
}
local AURAS = {
  devotion      = { en = "Devotion Aura",      ids = { 465, 10290, 643, 10291, 1032, 10292, 10293 } },
  retribution   = { en = "Retribution Aura",   ids = { 7294, 10298, 10299, 10300, 10301 } },
  concentration = { en = "Concentration Aura", ids = { 19746 } },
  sanctity      = { en = "Sanctity Aura",      ids = { 20218 } },
}
local FURY = { en = "Righteous Fury", ids = { 25780 } }
P.BLESSINGS, P.AURAS, P.FURY = BLESSINGS, AURAS, FURY

-- the names a buff can have on the player (a Greater Blessing, or one cast by another paladin, counts too)
local function NameSet(def)
  local set = { [def.en] = true }
  if def.greater then set[def.greater] = true end
  for _, id in ipairs(def.ids) do local n = P.SpellName(id); if n then set[n] = true end end
  for _, id in ipairs(def.gids or {}) do local n = P.SpellName(id); if n then set[n] = true end end
  return set
end

local function ReminderEntry(def, key)
  local id = P.BestKnown(def.ids) or def.ids[1]
  return { key = key, name = P.SpellName(id) or def.en, icon = P.SpellIcon(id) or QUESTION }
end

-- the buffs the player should have and does not. Returns the list, or nil when that can not be told right now.
local function NeededReminders()
  local list = {}
  if not (Enabled() and Opt("reminders")) then return list end
  local spec = P.Spec()
  local want = {}
  local pick = Opt("blessing")
  if pick == "auto" then pick = (spec == "prot") and "kings" or "might" end
  if pick ~= "off" and BLESSINGS[pick] then want[#want + 1] = { BLESSINGS[pick], "bless" } end
  local aura = Opt("aura")
  if aura == "auto" then
    if spec == "ret" and P.KnownAny(AURAS.sanctity.ids, AURAS.sanctity.en) then aura = "sanctity"
    elseif P.KnownAny(AURAS.retribution.ids, AURAS.retribution.en) then aura = "retribution"
    else aura = "devotion" end
  end
  if aura ~= "off" and AURAS[aura] then want[#want + 1] = { AURAS[aura], "aura" } end
  if spec == "prot" and Opt("fury") then want[#want + 1] = { FURY, "fury" } end
  for _, w in ipairs(want) do
    local def, key = w[1], w[2]
    if P.KnownAny(def.ids, def.en) then
      local has = P.HasBuff(NameSet(def))
      if has == nil then return nil end
      if has == false then list[#list + 1] = ReminderEntry(def, key) end
    end
  end
  return list
end

-- show the buttons for the missing buffs (outside combat only: the game does not let an addon change a button in a fight)
local function RemApply(force)
  if InCombatLockdown() then S.remPending = true; return end
  S.remPending = false
  local list = NeededReminders()
  if not list then return end
  local keys = {}
  for _, r in ipairs(list) do keys[#keys + 1] = r.key .. ":" .. r.name end
  local sig = table.concat(keys, ",")
  if sig == S.remSig and not force then return end
  S.remSig = sig
  for i, b in ipairs(remButtons) do
    local r = list[i]
    if r then
      b:SetAttribute("spell", r.name)
      b.title = r.name
      b.icon:SetTexture(r.icon)
      b:ClearAllPoints()
      b:SetPoint("LEFT", rem, "LEFT", (i - 1) * (REM_SIZE + REM_GAP), 0)
      b:Show()
    else
      b:Hide()
    end
  end
  local n = math.max(1, math.min(#list, MAX_REMINDERS))
  rem:SetSize(n * REM_SIZE + (n - 1) * REM_GAP, REM_SIZE)
end

---------------------------------------------------------------- everything at once
local function Apply()
  LayoutHud()
  LayoutRem()
  if P.Swing then P.Swing.Layout() end
  RemApply(true)
  HammerUpdate()
  Render()
end
P.Apply = Apply

local function SetEnabled(on)
  PaladinSealsDB.enabled = on and true or false
  Apply()
end

local function SetUnlocked(on)
  on = on and true or false
  if on and InCombatLockdown() then Say("not in combat."); return end
  S.unlocked = on
  if on then S.test = { t0 = GetTime(), forever = true }
  elseif S.test and S.test.forever then S.test = nil end
  hudHandle:SetShown(on); hudHandle:EnableMouse(on)
  remHandle:SetShown(on); remHandle:EnableMouse(on)
  if P.Swing then P.Swing.SetUnlocked(on) end
  HammerUpdate(); Render()
end

local function StartTest()
  if S.unlocked then Say("the preview is already running while the frames are unlocked."); return end
  S.test = { t0 = GetTime(), untilT = GetTime() + 14 }
  HammerUpdate(); Render()
  Say("preview for a few seconds (your own buffs are not changed).")
end

local function ResetPositions()
  if PaladinSealsDB then PaladinSealsDB.pos, PaladinSealsDB.remPos = nil, nil end
  LayoutHud(); LayoutRem()
  if P.Swing then P.Swing.ResetPosition() end
end

---------------------------------------------------------------- events and the clock
local dirty = false
local function Dirty()
  if dirty then return end
  dirty = true
  C_Timer.After(0.05, function()
    dirty = false
    SyncAll()
    if not InCombat() then P.Try("reminders", RemApply) end
    P.Try("draw", Render)
  end)
end

local ev = CreateFrame("Frame")
for _, e in ipairs({ "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD", "SPELLS_CHANGED", "PLAYER_REGEN_ENABLED", "PLAYER_REGEN_DISABLED", "PLAYER_DEAD",
                     "PLAYER_TARGET_CHANGED", "PLAYER_LEVEL_UP", "ACTIVE_TALENT_GROUP_CHANGED", "PLAYER_TALENT_UPDATE", "TRAIT_CONFIG_UPDATED" }) do
  pcall(ev.RegisterEvent, ev, e)
end
pcall(ev.RegisterUnitEvent, ev, "UNIT_AURA", "player")
pcall(ev.RegisterUnitEvent, ev, "UNIT_SPELLCAST_SUCCEEDED", "player")
pcall(ev.RegisterUnitEvent, ev, "UNIT_HEALTH", "target")

local ticker
local function OnTick()
  local now = GetTime()
  for _, T in pairs(TRACKS) do P.Try("clock", T.Tick, now) end
  if now - S.lastPoll >= (InCombat() and 1 or 3) then S.lastPoll = now; SyncAll() end
  if S.hammerAt == nil or now - S.hammerAt >= 0.2 then S.hammerAt = now; P.Try("hammer", HammerUpdate) end
  P.Try("draw", Render, now)
end

local Init
ev:SetScript("OnEvent", function(_, event, a1, a2, a3)
  if event == "PLAYER_LOGIN" then
    Init()
  elseif not P.db then
    return                                                     -- (not logged in yet)
  elseif event == "UNIT_AURA" then
    if a1 ~= "player" then return end
    local changed = false
    for _, T in pairs(TRACKS) do
      local before = T.rev
      P.Try("aura event", T.Feed, a2)
      if T.rev ~= before then changed = true end
    end
    if changed then P.Try("draw", Render) end                  -- (a buff that changed is drawn at once, the rest waits for the next look)
    Dirty()
  elseif event == "UNIT_SPELLCAST_SUCCEEDED" then
    if a1 ~= "player" then return end
    local hit = false
    for _, T in pairs(TRACKS) do if P.Try("cast", T.OnCast, a3) then hit = true end end
    if hit then P.Try("draw", Render) end
  elseif event == "UNIT_HEALTH" then
    if a1 == "target" or a1 == nil then HammerUpdate() end
  elseif event == "PLAYER_TARGET_CHANGED" then
    HammerUpdate(); Render()
  elseif event == "PLAYER_DEAD" then
    for _, T in pairs(TRACKS) do P.Try("death", T.Died) end
    P.Try("draw", Render)
  elseif event == "PLAYER_REGEN_DISABLED" then
    local now = GetTime()
    for _, T in pairs(TRACKS) do P.Try("fight start", T.Mark, now) end      -- (what is on now is not a new buff of the fight)
    P.Try("draw", Render)
  elseif event == "PLAYER_REGEN_ENABLED" then
    SyncAll()
    if S.layoutPending then S.layoutPending = false; LayoutRem() end
    RemApply(S.remPending)
    HammerUpdate(); Render()
  elseif event == "PLAYER_ENTERING_WORLD" then
    for _, T in pairs(TRACKS) do T.Reset() end
    RegisterAll(); SyncAll(); RemApply(true); HammerUpdate(); Render()
  else                                                         -- spells or talents changed
    RegisterAll()
    S.idleIcon = nil
    gHammer.iconTex = nil; gHammer:SetIcon(P.HammerIcon())
    SyncAll(); RemApply(true); HammerUpdate(); Render()
  end
end)

---------------------------------------------------------------- Addon Suite 3000 integration
local function Version()
  local f = (C_AddOns and C_AddOns.GetAddOnMetadata) or _G.GetAddOnMetadata
  return f and f("PaladinSeals", "Version") or nil
end

local SPEC_LIST = { "Automatic", "Retribution", "Protection" }
local function SpecGet()
  local v = Opt("spec")
  if v == "ret" then return "Retribution" elseif v == "prot" then return "Protection" end
  return "Automatic: " .. (P.Spec() == "prot" and "Protection" or "Retribution")
end
local function SpecSet(v)
  PaladinSealsDB.spec = (v == "Retribution" and "ret") or (v == "Protection" and "prot") or "auto"
  Apply()
end

local function ChoiceOf(list, keys, key)
  return {
    values = list,
    get = function()
      local k = Opt(key)
      for i, kk in ipairs(keys) do if kk == k then return list[i] end end
      return list[1]
    end,
    set = function(v)
      for i, name in ipairs(list) do if name == v then PaladinSealsDB[key] = keys[i] end end
      Apply()
    end,
  }
end
local BLESS = ChoiceOf({ "Automatic", "Might", "Kings", "Wisdom", "Salvation", "Light", "Sanctuary", "Off" },
                       { "auto", "might", "kings", "wisdom", "salvation", "light", "sanctuary", "off" }, "blessing")
local AURA = ChoiceOf({ "Automatic", "Devotion", "Retribution", "Concentration", "Sanctity", "Off" },
                      { "auto", "devotion", "retribution", "concentration", "sanctity", "off" }, "aura")
local SIDE = ChoiceOf({ "Right", "Left" }, { "right", "left" }, "side")

local function Flag(key) return function() return Opt(key) and true or false end, function(v) PaladinSealsDB[key] = v and true or false; Apply() end end

local function RegisterWithSuite()
  if not (MageSuite and MageSuite.Register) then return end
  local sealGet, sealSet = Flag("seal")
  local noGet, noSet = Flag("noSeal")
  local hsGet, hsSet = Flag("shield")
  local vGet, vSet = Flag("vengeance")
  local hmGet, hmSet = Flag("hammer")
  local coGet, coSet = Flag("combatOnly")
  local hiGet, hiSet = Flag("hideIdle")
  local rmGet, rmSet = Flag("reminders")
  local fuGet, fuSet = Flag("fury")
  local swGet, swSet = Flag("swing")
  local stGet, stSet = Flag("swingText")
  MageSuite.Register("PaladinSeals", {
    title = "Paladin Seals", shortTitle = "Paladin Seals",
    switch = {
      label = "Paladin Seals",
      help = "Off: the gauges and reminders are hidden. Your settings are kept.",
      get = Enabled, set = SetEnabled,
      note = function() if S.layoutPending or S.remPending then return "changes when combat ends" end end,
    },
    icon = "Interface\\Icons\\Ability_ThunderBolt", version = Version(),
    notes = "A ring that runs down with the time left on your Seal, a gauge for Holy Shield (Protection) or Vengeance (Retribution) with its charges or stacks, an icon when Hammer of Wrath can be cast, a swing timer for your auto-attack, and reminders (outside combat) for a missing blessing, aura or Righteous Fury. Pick Retribution or Protection, or let it choose by what you have learned. In a fight the game hides the numbers of your buffs from addons; the gauges are then drawn by the game itself.",
    commands = { "/pseal  - status and help", "/pseal on | off", "/pseal spec auto | ret | prot", "/pseal swing on | off  - the swing timer", "/pseal test  - show a preview",
                 "/pseal unlock | lock  - move the frames", "/pseal reset  - put the frames back", "/pseal debug  - what the game tells the addon", "/pseal log  - what the addon saw (Vengeance in a fight, and any error)" },
    options = {
      { type = "header", label = "Specialization" },
      { type = "choice", label = "Show the tools for", values = SPEC_LIST, get = SpecGet, set = SpecSet,
        tip = "Protection shows Holy Shield and reminds you of Righteous Fury. Retribution shows Vengeance. Automatic uses Protection when you know Holy Shield." },
      { type = "header", label = "Gauges" },
      { type = "toggle", label = "Seal timer", get = sealGet, set = sealSet, tip = "The ring runs down with the time left on your Seal." },
      { type = "toggle", label = "Warn when I have no seal in a fight", get = noGet, set = noSet, tip = "A red pulse and NO SEAL, only when the game has told the addon that no seal is up." },
      { type = "toggle", label = "Holy Shield and its charges (Protection)", get = hsGet, set = hsSet },
      { type = "toggle", label = "Vengeance and its stacks (Retribution)", get = vGet, set = vSet,
        tip = "Appears once you know the talent, or the first time the buff is on." },
      { type = "toggle", label = "Hammer of Wrath icon when the target is low", get = hmGet, set = hmSet, tip = "Lights up when your target has 20% health or less." },
      { type = "stepper", label = "Red glow when this many seconds are left", min = 0, max = 15, step = 1, fmt = "%d",
        show = function(v) if v == 0 then return "off" end end,
        get = function() return tonumber(Opt("lowWarn")) or 0 end, set = function(v) PaladinSealsDB.lowWarn = v; Render() end },
      { type = "toggle", label = "Only show in combat", get = coGet, set = coSet, tip = "For the gauges and the swing bar." },
      { type = "toggle", label = "Hide gauges that have nothing to show", get = hiGet, set = hiSet },
      { type = "header", label = "Swing timer" },
      { type = "toggle", label = "Swing timer (auto-attack)", get = swGet, set = swSet,
        tip = "A bar that fills until your next melee swing. It shows while you swing and goes away shortly after you stop. The game tells the addon about each swing, not about haste that appears in a fight or a parry that brings the next swing sooner: the bar corrects itself with the next swing." },
      { type = "toggle", label = "Seconds on the bar", get = stGet, set = stSet },
      { type = "stepper", label = "Bar width", min = 100, max = 400, step = 10, fmt = "%d",
        get = function() return P.Swing and P.Swing.Width() or 170 end, set = function(v) PaladinSealsDB.swingW = v; Apply() end },
      { type = "stepper", label = "Bar thickness", min = 6, max = 30, step = 2, fmt = "%d",
        get = function() return P.Swing and P.Swing.Height() or 14 end, set = function(v) PaladinSealsDB.swingH = v; Apply() end },
      { type = "header", label = "Reminders (outside combat)" },
      { type = "toggle", label = "Show icons for buffs that are missing", get = rmGet, set = rmSet,
        tip = "Click an icon to cast the spell. They hide while you fight. A buff from another paladin (or a Greater Blessing) counts." },
      { type = "choice", label = "Blessing", values = BLESS.values, get = BLESS.get, set = BLESS.set,
        tip = "Automatic: Kings for Protection, Might for Retribution." },
      { type = "choice", label = "Aura", values = AURA.values, get = AURA.get, set = AURA.set,
        tip = "Automatic: Sanctity Aura for Retribution when you know it, otherwise Retribution Aura (Devotion Aura before you learn that)." },
      { type = "toggle", label = "Righteous Fury (Protection)", get = fuGet, set = fuSet },
      { type = "header", label = "Layout" },
      { type = "stepper", label = "Size", min = 50, max = 250, step = 10, fmt = "%d%%",
        get = function() return floor(Scale() * 100 + 0.5) end, set = function(v) PaladinSealsDB.scale = v / 100; Apply() end },
      { type = "choice", label = "Holy Shield / Vengeance gauge on the", values = SIDE.values, get = SIDE.get, set = SIDE.set },
      { type = "toggle", label = "Unlock to move (drag the frames, then lock again)", get = function() return S.unlocked end, set = SetUnlocked },
      { type = "button", label = "Preview", func = StartTest, tip = "Shows the gauges and the swing bar with made-up values for a few seconds." },
      { type = "button", label = "Reset position", func = ResetPositions },
      { type = "text", label = "In a fight the game hides the numbers of your buffs from addons. The ring and the seconds are then drawn by the game itself, the stacks only if the game shows them, and if a buff cannot be followed at all the gauge uses the time of your cast. Vengeance is not cast, so in a fight the addon looks for it among the new buffs you get; if you also put Vengeance into the game's Cooldown Manager (Tracked Buffs) it is followed exactly. The reminders are real buttons, so the game hides them while you fight and they update when it ends." },
    },
  })
end

---------------------------------------------------------------- start
Init = function()
  P.InitDB()
  P.Log("session start")
  S.unlocked = false
  RegisterAll()
  LayoutHud(); LayoutRem()
  if P.Swing then P.Swing.Init() end
  RegisterWithSuite()
  if ticker and ticker.Cancel then ticker:Cancel() end
  ticker = C_Timer.NewTicker(0.1, OnTick)
  SyncAll(); RemApply(true); HammerUpdate(); Render()
end

---------------------------------------------------------------- slash commands and the report
local function Fmt(v)
  if v == nil then return "-" end
  if IsSecret(v) then return "hidden" end
  if type(v) == "number" then return ("%.1f"):format(v) end
  return tostring(v)
end
local function Yn(v) return v and "yes" or "no" end

local function Report()
  local rst = P.Restricted()
  Say(("version %s, spec %s (setting %s), %s"):format(Fmt(Version()), P.Spec(), tostring(Opt("spec")), Enabled() and "on" or "OFF"))
  Say(("in combat %s, auras hidden %s, gate %s"):format(Yn(InCombat()), Yn(rst), P.engine.gateBroken and "BROKEN (the game ignored a hidden alpha)" or "ok"))
  local api = {}
  for _, k in ipairs({ "GetAuraDataByIndex", "GetUnitAuras", "GetAuraDataBySpellName", "GetPlayerAuraBySpellID", "GetAuraDuration", "GetAuraApplicationDisplayCount",
                       "IsAuraFilteredOutByInstanceID", "GetAuraDataByAuraInstanceID", "GetUnitAuraInstanceIDs" }) do
    api[#api + 1] = k .. "=" .. ((C_UnitAuras and C_UnitAuras[k]) and "y" or "n")
  end
  Say("aura api: " .. table.concat(api, " "))
  Say(("curves %s, UnitHealthPercent %s"):format(P.EngineOK() and "y" or "n", UnitHealthPercent and "y" or "n"))
  Say(("known: seal %s, Holy Shield %s, Vengeance %s, Hammer of Wrath %s"):format(Yn(P.SealKnown()), Yn(P.ShieldKnown()), Yn(P.VengeanceKnown()), Yn(P.HammerKnown())))
  Say(("what the game hides about a buff's aura: Vengeance %s, Seal of Righteousness %s, Holy Shield %s"):format(
    P.Secrecy(P.VENGEANCE[1].ids[1]), P.Secrecy(P.SEALS[1].ids[1]), P.Secrecy(P.SHIELD[1].ids[1])))
  for _, k in ipairs({ "seal", "shield", "veng" }) do
    local i = TRACKS[k].Info()
    Say(("%s: %s, timing %s%s, none %s, instance %s (%s, looked at %s s ago, the game's answer for it: %s), stack %s%s"):format(k, i.key or "nothing", i.src or "-",
      i.left and (" (%.1fs of %s)"):format(i.left, Fmt(i.duration)) or (i.hasObj and " (the game's timer)" or (i.permanent and " (permanent)" or "")),
      tostring(i.none), Fmt(i.instance), i.how or "-", Fmt(i.age), i.ask or "-", Fmt(i.stack), i.hiddenStack and " (game text)" or ""))
  end
  do
    local i = TRACKS.veng.Info()
    local iid, found = P.CDMInstance(P.VENGEANCE[1].ids)
    Say(("Vengeance in a fight: new buffs of ours that are hidden %s (%s updates); the game's Cooldown Manager icon for it is %s%s"):format(
      Fmt(i.fresh), Fmt(i.updates), found and "there" or "not there (add Vengeance to Tracked Buffs and it is followed exactly)",
      found and (iid and ", its instance can be read" or ", its instance is hidden") or ""))
  end
  Say(("hammer: %s"):format(S.hammer or "off"))
  Say(("errors caught and skipped: %d%s"):format(P.failures or 0, (P.failures or 0) > 0 and " (the first of each kind is in /pseal log)" or ""))
  if P.Swing then P.Swing.Report() end
  local names = {}
  for _, r in ipairs(NeededReminders() or {}) do names[#names + 1] = r.name end
  Say("missing buffs: " .. (#names > 0 and table.concat(names, ", ") or "none (or not readable now)"))
end

local function Status()
  Say(("%s. Tools for %s. Use /pseal help for the commands."):format(Enabled() and "On" or "Off", P.Spec() == "prot" and "Protection" or "Retribution"))
end

SLASH_PALADINSEALS1 = "/pseal"
SLASH_PALADINSEALS2 = "/paladinseals"
SlashCmdList["PALADINSEALS"] = function(msg)
  if not P.db then return end
  msg = (msg or ""):lower()
  local cmd, a = msg:match("^(%S*)%s*(%S*)")
  if cmd == "on" or cmd == "off" then
    SetEnabled(cmd == "on"); Say(cmd == "on" and "on." or "off.")
  elseif cmd == "spec" then
    local k = (a == "prot" or a == "protection") and "prot" or ((a == "ret" or a == "retribution") and "ret") or ((a == "auto" or a == "automatic") and "auto")
    if k then PaladinSealsDB.spec = k; Apply(); Say("tools for " .. (P.Spec() == "prot" and "Protection" or "Retribution") .. (k == "auto" and " (automatic)" or "") .. ".")
    else Say("/pseal spec auto | ret | prot") end
  elseif cmd == "swing" then
    if a == "test" then StartTest() elseif P.Swing then P.Swing.Command(a) end
  elseif cmd == "test" then
    StartTest()
  elseif cmd == "unlock" then
    SetUnlocked(true); if S.unlocked then Say("drag the frames, then /pseal lock.") end
  elseif cmd == "lock" then
    SetUnlocked(false); Say("locked.")
  elseif cmd == "reset" then
    ResetPositions(); Say("frames put back.")
  elseif cmd == "debug" then
    Report()
  elseif cmd == "log" then
    local log = P.db and P.db.log
    if a == "clear" then
      P.db.log = {}; Say("log cleared.")
    elseif type(log) ~= "table" or #log == 0 then
      Say("nothing in the log yet (it records what the game lets the addon read about Vengeance in a fight, and any error).")
    else
      Say(("the last %d lines of the log (seconds since login, fight or calm, what happened):"):format(math.min(#log, 25)))
      for i = math.max(1, #log - 24), #log do Say(log[i]) end
    end
  elseif cmd == "help" or cmd == "?" then
    Say("/pseal on | off, /pseal spec auto | ret | prot, /pseal swing on | off | test, /pseal test, /pseal unlock | lock, /pseal reset, /pseal debug, /pseal log")
  else
    Status()
  end
end
