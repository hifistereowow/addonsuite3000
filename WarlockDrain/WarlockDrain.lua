-- WarlockDrain: one button for Drain Life, Drain Soul and Health Funnel.
--  * The unit under the mouse counts first, then your target (the page has a switch for the mouse).
--  * That unit is your own demon: Health Funnel.
--  * That unit is an enemy: Drain Soul when its health is below the percentage you set (10 at first), otherwise Drain Life.
--  * Shift (or the "Drain Soul" key) always drains the soul, Ctrl (or the "Drain Life" key) always drains the life.
--  * A SOUL badge on the button lights up while the unit is below your percentage.
--
-- What the game allows, and what this addon does about it:
--   * A button that casts spells is a "secure" button. Its macro can only be changed outside of combat, and the game hides the
--     health of units from addons ("secret" values) while you fight.
--   * What KIND of unit it is (your demon, an enemy, nothing) is decided by the game itself, every time you press the key,
--     also in combat: the macro holds one block per kind (macro conditions: harm, help, nodead).
--   * Drain Life or Drain Soul is chosen by health whenever the game lets the addon read the health and the button may be
--     changed: out of combat, each time your target, the unit under the mouse or its health changes. When the health is hidden
--     the button uses Drain Life, and in a fight it keeps what it was when the fight began.
--   * For that case there is the SOUL badge and the other drain on one press: Shift+click, Ctrl+click or the two extra keys.
--     The badge is drawn with the game's own curve maths, the same way Mana Gems draws mana: the addon hands UnitHealthPercent
--     a curve ("below this share: 1, above: 0") and the hidden answer goes straight into the alpha of a frame. The addon never
--     sees the health, and it never decides anything in combat from it.
-- The ON/OFF button on the page (and /wd on|off): off = the button is hidden and the keys do nothing.

-- (key binding texts are defined for every class: the key binding screen lists them for everybody)
BINDING_HEADER_WARLOCKDRAIN = "Warlock Drain"
_G["BINDING_NAME_CLICK WarlockDrainButton:LeftButton"] = "Smart drain (Drain Life / Drain Soul / Health Funnel)"
_G["BINDING_NAME_CLICK WarlockDrainSoulButton:LeftButton"] = "Drain Soul only (at an enemy)"
_G["BINDING_NAME_CLICK WarlockDrainLifeButton:LeftButton"] = "Drain Life only (at an enemy)"

local _, class = UnitClass("player")
if class ~= "WARLOCK" then return end                         -- warlocks only: not listed in Addon Suite 3000 for other classes

local PREFIX = "|cffa56cd9WarlockDrain|r: "
local function say(m) print(PREFIX .. tostring(m)) end

WarlockDrainDB = WarlockDrainDB or {}
local function Opt(k, d) local v = WarlockDrainDB[k]; if v == nil then return d end return v end
local function Enabled() return Opt("enabled", true) and true or false end

local DEFAULT_THRESHOLD, MAX_THRESHOLD = 10, 50
local function Threshold()                                     -- the health (in percent) below which an enemy gets Drain Soul
  local v = tonumber(Opt("threshold", DEFAULT_THRESHOLD)) or DEFAULT_THRESHOLD
  v = math.floor(v + 0.5)
  if v < 0 then v = 0 elseif v > 100 then v = 100 end
  return v
end

-- the three spells. IDs: every rank (a client may list only one of them); the name that goes into the macro comes from the game.
local SPELLS = {
  life   = { ids = { 689, 699, 709, 7651, 11699, 11700 },          name = "Drain Life",    icon = "Interface\\Icons\\Spell_Shadow_LifeDrain02" },
  soul   = { ids = { 1120, 8288, 8289, 11675 },                    name = "Drain Soul",    icon = "Interface\\Icons\\Spell_Shadow_Haunting" },
  funnel = { ids = { 755, 3698, 3699, 3700, 11693, 11694, 11695 }, name = "Health Funnel", icon = "Interface\\Icons\\Spell_Shadow_LifeDrain" },
}
local ICON_IDLE = "Interface\\Icons\\Spell_Shadow_LifeDrain02"

local S = {                                                    -- what the addon knows right now
  cache = {},            -- spell lookups
  catM = nil, catT = nil,                 -- what is under the mouse / targeted: "enemy", "pet", "friend" or nil (live)
  modeM = nil, modeT = nil,               -- "life" / "soul" for an enemy under the mouse / targeted (as decided at the last update)
  bakedM = nil, bakedT = nil,             -- the same, as it stands in the button now (in combat the button keeps what it had)
  filter = false,                         -- "noparty,noraid" is checked to leave your demon alone (see UpdateFilter)
  pending = false,                        -- a change that waits for the end of combat
  unlocked = false,                       -- the button can be dragged (and does not cast)
  macro = {},                             -- the macro texts in the buttons (for /wd debug)
}

---------------------------------------------------------------- helpers
-- a hidden value must not even be compared with nil: ask first
local function IsSecret(v) return issecretvalue ~= nil and issecretvalue(v) and true or false end

-- a yes/no answer from the game: true / false, or nil when it is hidden or the call fails
local function YesNo(fn, ...)
  if not fn then return nil end
  local ok, r = pcall(fn, ...)
  if not ok or IsSecret(r) then return nil end
  if r then return true end
  return false
end

-- what the unit is: "pet" (your own demon), "enemy" (can be attacked), "friend" (anything else you can help) or nil
local function Classify(unit)
  if YesNo(UnitExists, unit) ~= true then return nil end
  if YesNo(UnitIsDead, unit) == true then return nil end
  if YesNo(UnitIsUnit, unit, "pet") == true then return "pet" end
  if YesNo(UnitCanAttack, "player", unit) == true then return "enemy" end
  if YesNo(UnitCanAssist, "player", unit) == true then return "friend" end
  return nil
end

-- the health of the unit in percent (0 to 100) as a plain number, or nil when the game hides it
local function HealthPercent(unit)
  local ok, hp, max = pcall(function() return UnitHealth(unit), UnitHealthMax(unit) end)
  if ok and not IsSecret(hp) and not IsSecret(max) and type(hp) == "number" and type(max) == "number" and max > 0 then
    return hp / max * 100
  end
  if UnitHealthPercent and CurveConstants and CurveConstants.ScaleTo100 then
    local ok2, p = pcall(UnitHealthPercent, unit, false, CurveConstants.ScaleTo100)
    if ok2 and not IsSecret(p) and type(p) == "number" then return p end
  end
  return nil
end

---------------------------------------------------------------- the spells
local function KnownId(id)
  if IsPlayerSpell and IsPlayerSpell(id) then return true end
  if C_SpellBook and C_SpellBook.IsSpellKnown and C_SpellBook.IsSpellKnown(id) then return true end
  if IsSpellKnown and IsSpellKnown(id) then return true end
  return false
end

-- { known, name (the game's own spelling, for the macro), icon }
local function Spell(key)
  local c = S.cache[key]
  if c then return c end
  local d = SPELLS[key]
  local info = C_Spell and C_Spell.GetSpellInfo and C_Spell.GetSpellInfo(d.ids[1])
  local name = type(info) == "table" and type(info.name) == "string" and info.name or nil
  name = name or d.name
  local known = false
  for _, id in ipairs(d.ids) do if KnownId(id) then known = true; break end end
  if not known and C_Spell and C_Spell.GetSpellInfo then               -- (the game may list another id for the rank you know)
    local byName = C_Spell.GetSpellInfo(name)
    if type(byName) == "table" and byName.spellID and KnownId(byName.spellID) then known = true end
  end
  local icon = (C_Spell and C_Spell.GetSpellTexture and C_Spell.GetSpellTexture(d.ids[1])) or (type(info) == "table" and info.iconID) or d.icon
  c = { known = known, name = name, icon = icon }
  S.cache[key] = c
  return c
end
local function Known(key) return Spell(key).known end
local function ClearSpells() for k in pairs(S.cache) do S.cache[k] = nil end end

-- the drain for an enemy: Drain Soul under the threshold, Drain Life above it (the one you know, if you know one)
local function DefaultMode()
  if Known("life") then return "life" end
  if Known("soul") then return "soul" end
end
local function ModeFor(unit)
  local life, soul = Known("life"), Known("soul")
  if not (life or soul) then return nil end
  if not soul then return "life" end
  if not life then return "soul" end
  local pct = HealthPercent(unit)
  if pct and pct < Threshold() then return "soul" end
  return "life"
end

---------------------------------------------------------------- the macros
-- One block per unit: an enemy gets the drain, a friendly unit gets Health Funnel (the game only takes your own demon; any other
-- friendly unit is refused by the game and nothing happens). /stopmacro keeps one block from running into the next.
-- nochanneling:<spell> = do not restart the drain that is already running (and a running Drain Life does not stop Drain Soul).
local function Guard(spell) return Opt("guard", true) and (",nochanneling:" .. spell) or "" end

local function Add(lines, ...) for i = 1, select("#", ...) do lines[#lines + 1] = (select(i, ...)) end end

local function DrainBlock(lines, unit, spell)
  Add(lines, ("/cast [@%s,harm,nodead%s] %s"):format(unit, Guard(spell), spell),
             ("/stopmacro [@%s,harm,nodead]"):format(unit))
end
local function FunnelBlock(lines, unit, spell)
  local f = S.filter and ",noparty,noraid" or ""               -- (a member of your group is not your demon: leave it to the next block)
  Add(lines, ("/cast [@%s,help,nodead%s%s] %s"):format(unit, f, Guard(spell), spell),
             ("/stopmacro [@%s,help,nodead%s]"):format(unit, f))
end

-- the smart key: modeM / modeT = the drain for an enemy under the mouse / targeted
local function AutoMacro()
  local lines = {}
  local funnel = Known("funnel") and YesNo(UnitExists, "pet") == true and Spell("funnel").name        -- (no demon: nothing to funnel, and no block that could stop the drain)
  local function Unit(unit, mode)
    if mode and Known(mode) then DrainBlock(lines, unit, Spell(mode).name) end
    if funnel then FunnelBlock(lines, unit, funnel) end
  end
  if Opt("hover", true) then Unit("mouseover", S.modeM) end
  Unit("target", S.modeT)
  if #lines == 0 then return nil end
  return table.concat(lines, "\n")
end

-- a key that always uses one drain
local function OnlyMacro(mode)
  if not Known(mode) then return nil end
  local lines, spell = {}, Spell(mode).name
  if Opt("hover", true) then DrainBlock(lines, "mouseover", spell) end
  DrainBlock(lines, "target", spell)
  return table.concat(lines, "\n")
end

-- right click on the button: Health Funnel on your demon, whatever is targeted
local function FunnelMacro()
  if not Known("funnel") then return nil end
  local spell = Spell("funnel").name
  return ("/cast [@pet,exists,nodead%s] %s"):format(Guard(spell), spell)
end

---------------------------------------------------------------- the buttons (secure: changes wait for the end of combat)
local function MakeButton(name, template)
  local b = CreateFrame("Button", name, UIParent, template or "SecureActionButtonTemplate")
  b:RegisterForClicks("AnyUp", "AnyDown")                       -- (the game picks the one that matches "cast on key press")
  return b
end
local btn = MakeButton("WarlockDrainButton", "SecureActionButtonTemplate,BackdropTemplate")
local soulBtn = MakeButton("WarlockDrainSoulButton")
local lifeBtn = MakeButton("WarlockDrainLifeButton")

local function SetAttr(frame, key, value)
  if frame:GetAttribute(key) ~= value then frame:SetAttribute(key, value) end
end

local ICON = 46
btn:SetSize(ICON, ICON)
btn:SetPoint("CENTER", UIParent, "CENTER", 0, -180)
btn:SetMovable(true); btn:SetClampedToScreen(true); btn:RegisterForDrag("LeftButton")
btn:SetBackdrop({ edgeFile = "Interface\\Buttons\\WHITE8X8", edgeSize = 2 })
btn:SetBackdropBorderColor(0.65, 0.42, 0.85, 1)
btn:SetHighlightTexture("Interface\\Buttons\\ButtonHilight-Square", "ADD")
btn.icon = btn:CreateTexture(nil, "ARTWORK")
btn.icon:SetPoint("TOPLEFT", 2, -2); btn.icon:SetPoint("BOTTOMRIGHT", -2, 2)
btn.icon:SetTexCoord(0.07, 0.93, 0.07, 0.93)
btn.icon:SetTexture(ICON_IDLE)

-- two lines of text under the icon, each in its own spot: what the key casts now, and the threshold
btn.label = btn:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
btn.label:SetPoint("TOP", btn, "BOTTOM", 0, -3); btn.label:SetWidth(150); btn.label:SetJustifyH("CENTER"); btn.label:SetWordWrap(false)
btn.sub = btn:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
btn.sub:SetPoint("TOP", btn.label, "BOTTOM", 0, -1); btn.sub:SetWidth(150); btn.sub:SetJustifyH("CENTER"); btn.sub:SetWordWrap(false)

-- the SOUL badge: its frame is faded by the game (the alpha answer of the curve), so it holds nothing else
local badge = CreateFrame("Frame", nil, btn)
badge:SetSize(36, 14)
badge:SetPoint("TOPRIGHT", btn, "TOPRIGHT", 7, 7)
badge:SetFrameLevel(btn:GetFrameLevel() + 5)
badge.bg = badge:CreateTexture(nil, "BACKGROUND")
badge.bg:SetAllPoints(badge); badge.bg:SetColorTexture(0.45, 0.1, 0.65, 0.96)
badge.text = badge:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
badge.text:SetPoint("CENTER", 0, 0); badge.text:SetText("SOUL")
badge:SetAlpha(0)
btn.badge = badge

btn:SetScript("OnDragStart", function(self)
  if S.unlocked and not InCombatLockdown() then self:StartMoving() end
end)
btn:SetScript("OnDragStop", function(self)
  self:StopMovingOrSizing()
  local p, _, rp, x, y = self:GetPoint()
  WarlockDrainDB.pos = { p, rp, x, y }
end)

do  -- Miami look (shared theme from MageSuite, if present: it loads later, so apply on first show)
  local done
  btn:HookScript("OnShow", function()
    local T = not done and MageSuite and MageSuite.Theme
    if not (T and T.Enabled()) then return end
    done = true
    btn:SetBackdropBorderColor(T.pink[1], T.pink[2], T.pink[3], 1)
    btn.sub:SetTextColor(T.cyan[1], T.cyan[2], T.cyan[3])
    badge.bg:SetColorTexture(T.pink[1] * 0.8, T.pink[2] * 0.4, T.pink[3] * 0.8, 0.96)
  end)
end

---------------------------------------------------------------- the game's own health maths (for the SOUL badge)
-- Curves are handed to UnitHealthPercent; the game evaluates them at the unit's health share (0 = dead, 1 = full) and answers with
-- a hidden number. It is only ever put into a widget (the alpha of the badge): never compared, never added.
local engine = { curves = {}, n = 0 }

local function EngineOK()
  return UnitHealthPercent ~= nil and C_CurveUtil ~= nil and C_CurveUtil.CreateCurve ~= nil and Enum ~= nil and Enum.LuaCurveType ~= nil
end

-- pts = { x1, y1, x2, y2, ... }: a step curve (the answer jumps at each x)
local function MakeCurve(key, pts)
  local c = engine.curves[key]
  if c then return c end
  if not EngineOK() then return nil end
  local ok, made = pcall(function()
    local cv = C_CurveUtil.CreateCurve()
    if Enum.LuaCurveType.Step == nil then error("no step curves here") end
    cv:SetType(Enum.LuaCurveType.Step)
    for i = 1, #pts, 2 do cv:AddPoint(pts[i], pts[i + 1]) end
    return cv
  end)
  if not ok then return nil end
  if engine.n >= 60 then engine.curves, engine.n = {}, 0 end
  engine.curves[key] = made; engine.n = engine.n + 1
  return made
end

-- 1 while the health is below `percent`, 0 from there on
local function SoulCurve(percent)
  local t = percent / 100
  local pts
  if t <= 0 then pts = { 0, 0, 1, 0 }
  elseif t >= 1 then pts = { 0, 1, 1, 1 }
  else pts = { 0, 1, t, 0 } end                                -- (every curve has two points at least)
  return MakeCurve("soul" .. percent, pts)
end

-- the game's answer to the curve becomes the alpha of the frame. A plain marker alpha is set first: if it is still there afterwards,
-- the game ignored the hidden answer; that is remembered (engine.gateBroken) and the badge then does without it.
local MARK = 0.4375
local function Drive(frame, unit, curve)
  if not curve or engine.gateBroken or not UnitHealthPercent then return false end
  local ok, v = pcall(UnitHealthPercent, unit, false, curve)
  if not ok or not (IsSecret(v) or type(v) == "number") then return false end
  pcall(frame.SetAlpha, frame, MARK)
  if not pcall(frame.SetAlpha, frame, v) then engine.gateBroken = true; return false end
  local readable, a = pcall(frame.GetAlpha, frame)
  if readable and not IsSecret(a) and a == MARK then engine.gateBroken = true; return false end
  return true
end

---------------------------------------------------------------- what the button shows
-- the unit the key acts on: the mouse first (if on), then the target
local function Acting()
  local cm, ct = S.catM, S.catT
  if Opt("hover", true) and (cm == "enemy" or cm == "pet") then return "mouseover", cm end
  if ct == "enemy" or ct == "pet" then return "target", ct end
end

local function UpdateFace()
  local on = Enabled()
  local unit, cat = Acting()
  local key
  if on and not S.unlocked then
    if cat == "enemy" then key = (unit == "mouseover") and S.bakedM or S.bakedT
    elseif cat == "pet" and Known("funnel") then key = "funnel" end
  end
  local text, tex, dim
  if S.unlocked then text, tex, dim = "drag me, then /wd lock", ICON_IDLE, false
  elseif not on then text, tex, dim = "switched off", ICON_IDLE, true
  elseif key then text, tex, dim = Spell(key).name, Spell(key).icon, false
  elseif not (Known("life") or Known("soul") or Known("funnel")) then text, tex, dim = "spells not learned yet", ICON_IDLE, true
  elseif cat == "enemy" then text, tex, dim = "no drain learned yet", ICON_IDLE, true
  else text, tex, dim = "no target", (DefaultMode() and Spell(DefaultMode()).icon) or ICON_IDLE, true end
  btn.icon:SetTexture(tex or ICON_IDLE)
  if btn.icon.SetDesaturated then btn.icon:SetDesaturated(dim) end
  btn.label:SetText(text)
  local th = Threshold()
  btn.sub:SetText((Known("soul") and Known("life") and th > 0) and ("Soul below " .. th .. "%") or "")
  S.face = { key = key, text = text }
end

-- the unit the SOUL badge follows: an enemy under the mouse (if on), else the enemy target
local function HintUnit()
  if Opt("hover", true) and S.catM == "enemy" then return "mouseover" end
  if S.catT == "enemy" then return "target" end
end

local function UpdateHint()
  local unit, th = HintUnit(), Threshold()
  if not (Enabled() and not S.unlocked and unit and th > 0 and Known("soul") and Known("life")) then badge:SetAlpha(0); return end
  local pct = HealthPercent(unit)
  if pct then badge:SetAlpha(pct < th and 1 or 0); return end             -- (the game lets us read it: plain)
  local curve = SoulCurve(th)
  if curve and Drive(badge, unit, curve) then return end
  badge:SetAlpha(0)
end

---------------------------------------------------------------- the update
-- Your demon is not a member of your group. If the game's "noparty,noraid" keeps it out of the block it should be in, the filter is
-- not used (checked with your demon out, every time the macro is made again: a group can change it).
local function UpdateFilter()
  if InCombatLockdown() or YesNo(UnitExists, "pet") ~= true then return end
  if not SecureCmdOptionParse then S.filter = false; return end
  local ok, r = pcall(SecureCmdOptionParse, "[@pet,exists,noparty,noraid] yes; no")
  S.filter = (ok and not IsSecret(r) and r == "yes") and true or false
end

-- what the buttons should hold now
local function Wanted()
  local on = Enabled()
  local live = on and not S.unlocked
  return {
    auto = live and AutoMacro() or nil, soul = live and OnlyMacro("soul") or nil, life = live and OnlyMacro("life") or nil, funnel = live and FunnelMacro() or nil,
    show = (on and (Opt("show", true) or S.unlocked)) and true or false, scale = Opt("scale", 1),
  }
end

-- the writes that make the buttons hold it: { frame, attribute, value }
local function Plan(w)
  return {
    { btn, "type", w.auto and "macro" or nil },        { btn, "macrotext", w.auto },
    { btn, "shift-type1", w.soul and "macro" or nil }, { btn, "shift-macrotext1", w.soul },
    { btn, "ctrl-type1", w.life and "macro" or nil },  { btn, "ctrl-macrotext1", w.life },
    { btn, "type2", w.funnel and "macro" or nil },     { btn, "macrotext2", w.funnel },
    { soulBtn, "type", w.soul and "macro" or nil },    { soulBtn, "macrotext", w.soul },
    { lifeBtn, "type", w.life and "macro" or nil },    { lifeBtn, "macrotext", w.life },
  }
end

-- writes what is wanted into the buttons. In combat nothing is written (the game does not allow it): S.pending says if something waits.
local function Apply()
  local w = Wanted()
  local plan = Plan(w)
  local differs = (btn:IsShown() and true or false) ~= w.show or math.abs(btn:GetScale() - w.scale) > 0.001
  for _, e in ipairs(plan) do if e[1]:GetAttribute(e[2]) ~= e[3] then differs = true; break end end
  if InCombatLockdown() then S.pending = differs; return false end
  S.pending = false
  S.bakedM, S.bakedT = S.modeM, S.modeT
  S.macro = w
  for _, e in ipairs(plan) do SetAttr(e[1], e[2], e[3]) end
  if (btn:IsShown() and true or false) ~= w.show then if w.show then btn:Show() else btn:Hide() end end
  if math.abs(btn:GetScale() - w.scale) > 0.001 then btn:SetScale(w.scale) end
  return true
end

local function Refresh()
  S.catM, S.catT = Classify("mouseover"), Classify("target")
  UpdateFilter()
  local default = DefaultMode()
  S.modeM = (S.catM == "enemy") and ModeFor("mouseover") or default
  S.modeT = (S.catT == "enemy") and ModeFor("target") or default
  Apply()
  UpdateFace()
  UpdateHint()
end

-- a click on a button that does nothing says why (once a second at most)
local lastSaid = 0
local function Nothing(self)
  if GetTime() - lastSaid < 1 then return end
  lastSaid = GetTime()
  if not Enabled() then say("switched off. /wd on switches it on again.")
  elseif S.unlocked then say("the button is unlocked: it only moves. /wd lock when it sits right.")
  elseif not (Known("life") or Known("soul") or Known("funnel")) then say("you have not learned Drain Life, Drain Soul or Health Funnel yet.")
  elseif self == soulBtn then say("you have not learned Drain Soul yet.")
  elseif self == lifeBtn then say("you have not learned Drain Life yet.") end
end
for _, b in ipairs({ btn, soulBtn, lifeBtn }) do
  b:HookScript("PostClick", function(self)
    local t = self:GetAttribute("type")
    if t == nil then Nothing(self) end
  end)
end

local function SetEnabled(on)
  on = on and true or false
  WarlockDrainDB.enabled = on
  if InCombatLockdown() then say(on and "the button switches on when combat ends." or "the button switches off when combat ends.") end
  Refresh()
end

btn:SetScript("OnEnter", function(self)
  GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
  GameTooltip:SetText("Warlock Drain")
  GameTooltip:AddLine("Your demon: Health Funnel. An enemy: Drain Soul below " .. Threshold() .. "% health, else Drain Life.", 1, 1, 1, true)
  GameTooltip:AddLine("Shift+click: Drain Soul.  Ctrl+click: Drain Life.  Right click: Health Funnel on your demon.", 0.7, 0.8, 0.9, true)
  GameTooltip:Show()
end)
btn:SetScript("OnLeave", GameTooltip_Hide)

---------------------------------------------------------------- events
local ev = CreateFrame("Frame")
for _, e in ipairs({ "PLAYER_LOGIN", "PLAYER_TARGET_CHANGED", "UPDATE_MOUSEOVER_UNIT", "PLAYER_REGEN_ENABLED", "PLAYER_REGEN_DISABLED",
                     "SPELLS_CHANGED", "PLAYER_ENTERING_WORLD", "PLAYER_LEVEL_UP", "GROUP_ROSTER_UPDATE" }) do ev:RegisterEvent(e) end
ev:RegisterUnitEvent("UNIT_HEALTH", "target", "mouseover")
ev:RegisterUnitEvent("UNIT_MAXHEALTH", "target", "mouseover")
ev:RegisterUnitEvent("UNIT_PET", "player")

local RegisterWithSuite, FixOldMacros
ev:SetScript("OnEvent", function(_, event)
  if event == "PLAYER_LOGIN" then
    local p = WarlockDrainDB.pos
    if p and not InCombatLockdown() then btn:ClearAllPoints(); btn:SetPoint(p[1], UIParent, p[2], p[3], p[4]) end
    ClearSpells()
    RegisterWithSuite()
    Refresh()
  elseif event == "SPELLS_CHANGED" or event == "PLAYER_LEVEL_UP" then
    ClearSpells(); Refresh()
  elseif event == "PLAYER_ENTERING_WORLD" or event == "PLAYER_REGEN_ENABLED" then
    Refresh()
    FixOldMacros()                                             -- (macros cannot be changed in a fight: it waits for the end of it)
  elseif (event == "UNIT_HEALTH" or event == "UNIT_MAXHEALTH") and InCombatLockdown() then
    UpdateHint()                                               -- (in a fight the button is not changed: only the badge keeps up)
  else
    Refresh()
  end
end)

-- the badge keeps up with the health between the events (the curve is asked again a few times a second)
local tick, elapsed = CreateFrame("Frame"), 0
tick:SetScript("OnUpdate", function(_, dt)
  elapsed = elapsed + dt
  if elapsed < 0.4 then return end
  elapsed = 0
  if HintUnit() then UpdateHint() end
end)

---------------------------------------------------------------- Addon Suite 3000 integration
local function Version()
  local f = (C_AddOns and C_AddOns.GetAddOnMetadata) or _G.GetAddOnMetadata
  return f and f("WarlockDrain", "Version") or nil
end

local function SetThreshold(v)
  v = math.max(0, math.min(MAX_THRESHOLD, math.floor((tonumber(v) or DEFAULT_THRESHOLD) + 0.5)))
  WarlockDrainDB.threshold = v
  Refresh()
  return v
end

local function SetOpt(key, v)
  WarlockDrainDB[key] = v and true or false
  Refresh()
end

local function ResetPosition()
  if InCombatLockdown() then say("not in combat.") return end
  WarlockDrainDB.pos = nil
  btn:ClearAllPoints(); btn:SetPoint("CENTER", UIParent, "CENTER", 0, -180)
end

local function SetUnlocked(v)
  if InCombatLockdown() then say("not in combat.") return end
  S.unlocked = v and true or false
  btn:EnableMouse(true)
  Refresh()
end

local function MakeMacro(macroName, body)
  if InCombatLockdown() then say("can't create macros in combat.") return false end
  local idx = GetMacroIndexByName(macroName)
  if idx and idx > 0 then
    EditMacro(idx, macroName, nil, body)
  else
    local _, numChar = GetNumMacros()
    if numChar >= 18 then say("character macro slots are full.") return false end
    CreateMacro(macroName, "INV_MISC_QUESTIONMARK", body, true)
  end
  return true
end

-- The click line of the macros. A bare "/click Name" is a button RELEASE for the game, and the game's secure buttons act on the half of
-- the click that matches "cast on key press" (the CVar ActionButtonUseKeyDown, locked on in WoW Forever): a button that acts on the
-- press ignores the release, and the macro does nothing at all. "LeftButton 1" is a press, "LeftButton 0" a release.
local function ClickLine(buttonName)
  local down = true
  if GetCVarBool then
    local v = GetCVarBool("ActionButtonUseKeyDown")
    if v ~= nil then down = v and true or false end
  end
  return "/click " .. buttonName .. " LeftButton " .. (down and "1" or "0")
end

local OURMACROS = {                                            -- macro name, the button it clicks, the spell its icon shows
  { "SmartDrain", "WarlockDrainButton",     "life" },
  { "DrainSoul",  "WarlockDrainSoulButton", "soul" },
  { "DrainLife",  "WarlockDrainLifeButton", "life" },
}

local function MakeMacros()
  local ok = true
  for _, m in ipairs(OURMACROS) do
    if not MakeMacro(m[1], "#showtooltip " .. Spell(m[3]).name .. "\n" .. ClickLine(m[2])) then ok = false end
  end
  if ok then say("macros 'SmartDrain', 'DrainSoul' and 'DrainLife' are ready - drag them from /macro onto your action bar.") end
end

local function MacroBody(idx)
  if GetMacroBody then return GetMacroBody(idx) end
  if GetMacroInfo then local _, _, body = GetMacroInfo(idx); return body end
end

-- the state of one of our macros: nil (not made), "ok", "old" (its click line has no 'LeftButton 1/0': the game ignores it) or "other"
local function MacroState(m)
  local idx = GetMacroIndexByName and GetMacroIndexByName(m[1])
  if not idx or idx < 1 then return nil end
  local body = MacroBody(idx)
  if type(body) ~= "string" then return "other" end
  local sawOurs
  for line in (body .. "\n"):gmatch("(.-)\n") do
    local name, rest = line:match("^%s*/click%s+(%S+)%s*(.-)%s*$")
    if name and name:lower() == m[2]:lower() then
      if rest == "" then return "old" end
      sawOurs = true
    end
  end
  return sawOurs and "ok" or "other"
end

-- Macros made by version 1.0.0 say "/click WarlockDrainButton" and nothing more, and do nothing in the game. This makes that one line
-- right in the macros of this addon (by name, and only a line that is exactly the bare click) and leaves everything else in them alone.
FixOldMacros = function()
  if not (GetMacroIndexByName and EditMacro) then return end
  if InCombatLockdown() then S.macroFix = true return end
  S.macroFix = false
  for _, m in ipairs(OURMACROS) do
    if MacroState(m) == "old" then
      local idx = GetMacroIndexByName(m[1])
      local out = {}
      for line in (MacroBody(idx) .. "\n"):gmatch("(.-)\n") do
        local name, rest = line:match("^%s*/click%s+(%S+)%s*(.-)%s*$")
        if name and name:lower() == m[2]:lower() and rest == "" then line = ClickLine(m[2]) end
        out[#out + 1] = line
      end
      EditMacro(idx, m[1], nil, table.concat(out, "\n"))
      say(("your macro '%s' had a click the game ignores: its /click line now says LeftButton %s."):format(m[1], ClickLine(m[2]):sub(-1)))
    end
  end
end

RegisterWithSuite = function()
  if not (MageSuite and MageSuite.Register) then return end
  MageSuite.Register("WarlockDrain", {
    title = "Warlock Drain", shortTitle = "Warlock Drain",
    switch = {
      label = "Drain button and keys",
      help = "Off: the button is hidden and the three keys (and macros) do nothing. Your settings and key bindings are kept.",
      get = Enabled, set = SetEnabled,
      note = function() if S.pending then return "changes when combat ends" end end,
    },
    icon = "Interface\\Icons\\Spell_Shadow_LifeDrain02", version = Version(),
    notes = "One key for Drain Life, Drain Soul and Health Funnel. Your own demon (targeted or under the mouse): Health Funnel. An enemy: Drain Soul when its health is below the percentage you set, otherwise Drain Life. A SOUL badge lights up when the unit is below that percentage, and Shift / Ctrl (or two extra keys) pick the other drain in one press.",
    commands = { "/wd  - status and help", "/wd on | off", "/wd threshold 10  - Drain Soul below this health (0 = never)", "/wd mouse on | off  - the unit under the mouse first",
                 "/wd guard on | off  - do not restart a running drain", "/wd unlock | lock  - move the button", "/wd macro  - create the three macros", "/wd debug  - what the game tells the addon" },
    options = {
      { type = "header", label = "Drain Soul" },
      { type = "stepper", label = "Drain Soul when the enemy is below", min = 0, max = MAX_THRESHOLD, step = 1, fmt = "%d%%",
        show = function(v) if v == 0 then return "never" end end,
        get = Threshold, set = SetThreshold, tip = "Enemies below this health get Drain Soul, healthier ones Drain Life. 0 = never choose Drain Soul by health." },
      { type = "text", label = "In a fight the game hides the health from addons, and a key can only be changed outside of combat. So the choice is made by health while you are not in combat (when the game shows the health), and Drain Life is used when it is hidden. The SOUL badge still lights up by itself; then press Shift+click, or the Drain Soul key." },
      { type = "header", label = "Targets" },
      { type = "toggle", label = "The unit under the mouse first, then my target", get = function() return Opt("hover", true) end, set = function(v) SetOpt("hover", v) end,
        tip = "On: point at your demon or an enemy and press the key. Off: only your target counts." },
      { type = "toggle", label = "Do not restart a drain that is running", get = function() return Opt("guard", true) end, set = function(v) SetOpt("guard", v) end,
        tip = "On: pressing the key again while the drain runs does nothing. Off: it restarts the drain (use it to move a drain to another enemy)." },
      { type = "header", label = "Button" },
      { type = "toggle", label = "Show the button on screen", get = function() return Opt("show", true) end, set = function(v) SetOpt("show", v) end },
      { type = "stepper", label = "Button size", min = 50, max = 250, step = 10, fmt = "%d%%",
        get = function() return math.floor(Opt("scale", 1) * 100 + 0.5) end,
        set = function(v) WarlockDrainDB.scale = v / 100; Refresh() end },
      { type = "toggle", label = "Unlock the button to move it (drag it, then untick)", get = function() return S.unlocked end, set = SetUnlocked },
      { type = "button", label = "Reset position", func = ResetPosition },
      { type = "header", label = "Keys" },
      { type = "text", label = "Bind keys under Esc > Options > Keybindings > AddOns > Warlock Drain, or create the three action bar macros below. Shift+click on the button (or on a key bound to Shift) casts Drain Soul, Ctrl+click Drain Life, right click Health Funnel on your demon." },
      { type = "button", label = "Create macros", width = 170, func = MakeMacros },
    },
  })
end

---------------------------------------------------------------- slash
local function YnOpt(v) return v and "on" or "off" end
local function Health(unit)
  if not unit then return "-" end
  local p = HealthPercent(unit)
  return p and ("%d%%"):format(math.floor(p + 0.5)) or "hidden by the game"
end

SLASH_WARLOCKDRAIN1 = "/wd"
SLASH_WARLOCKDRAIN2 = "/warlockdrain"
SlashCmdList["WARLOCKDRAIN"] = function(msg)
  msg = (msg or ""):lower()
  local cmd, a = msg:match("^(%S*)%s*(%S*)")
  if cmd == "on" or cmd == "off" then
    SetEnabled(cmd == "on"); say(cmd == "on" and "on." or "off.")
  elseif cmd == "threshold" and tonumber(a) then
    local v = SetThreshold(a)
    say(v == 0 and "Drain Soul is never chosen by health." or ("Drain Soul below " .. v .. "% health."))
  elseif cmd == "mouse" and (a == "on" or a == "off") then
    SetOpt("hover", a == "on"); say("the unit under the mouse first: " .. a .. ".")
  elseif cmd == "guard" and (a == "on" or a == "off") then
    SetOpt("guard", a == "on"); say("do not restart a running drain: " .. a .. ".")
  elseif cmd == "show" and (a == "on" or a == "off") then
    SetOpt("show", a == "on"); say("button on screen: " .. a .. ".")
  elseif cmd == "unlock" then
    SetUnlocked(true); say("drag the button, then '/wd lock'.")
  elseif cmd == "lock" then
    SetUnlocked(false)
  elseif cmd == "reset" then
    ResetPosition()
  elseif cmd == "macro" then
    MakeMacros()
  elseif cmd == "debug" then
    Refresh()
    say(("spells: Drain Life %s, Drain Soul %s, Health Funnel %s"):format(Known("life") and "known" or "not learned", Known("soul") and "known" or "not learned", Known("funnel") and "known" or "not learned"))
    say(("under the mouse: %s (health %s)   target: %s (health %s)"):format(S.catM or "nothing", Health(S.catM and "mouseover"), S.catT or "nothing", Health(S.catT and "target")))
    say(("threshold %d%%   in the button now: mouse %s, target %s   in combat: %s   waiting for combat to end: %s"):format(Threshold(), S.bakedM or "-", S.bakedT or "-",
        InCombatLockdown() and "yes" or "no", S.pending and "yes" or "no"))
    say(("SOUL badge: health curves %s%s   group filter noparty,noraid: %s"):format(EngineOK() and "available" or "not available",
        engine.gateBroken and " (the game ignored the answer)" or "", S.filter and "used" or "not used"))
    say(("cast on key press (ActionButtonUseKeyDown): %s"):format(tostring(GetCVar and GetCVar("ActionButtonUseKeyDown"))))
    for _, m in ipairs(OURMACROS) do
      local st = MacroState(m)
      say(("action bar macro %s: %s"):format(m[1], st == nil and "not made (/wd macro makes it)" or st == "ok" and "ok (" .. ClickLine(m[2]) .. ")"
          or st == "old" and "its /click line has no LeftButton 1, the game ignores it (/wd macro repairs it)" or "changed by you, not checked"))
    end
    for _, k in ipairs({ "auto", "soul", "life", "funnel" }) do
      local t = S.macro and S.macro[k]
      say(k .. " key: " .. (t and ("\n" .. t) or "nothing to cast"))
    end
  else
    Refresh()
    say("/wd on | off  - the button and the keys (now " .. (Enabled() and "on" or "off") .. ")")
    say("/wd threshold 10  - Drain Soul below this health in percent, 0 = never (now " .. Threshold() .. "%)")
    say("/wd mouse on | off  - the unit under the mouse first (now " .. YnOpt(Opt("hover", true)) .. ")   /wd guard on | off  - do not restart a running drain (now " .. YnOpt(Opt("guard", true)) .. ")")
    say("/wd unlock | lock  - move the button   /wd reset  - reset its position   /wd show on | off")
    say("/wd macro  - create the macros SmartDrain, DrainSoul, DrainLife   /wd debug  - what the game tells the addon")
    say("Shift+click: Drain Soul. Ctrl+click: Drain Life. Right click: Health Funnel on your demon. Keys: Esc > Options > Keybindings > AddOns.")
  end
end
