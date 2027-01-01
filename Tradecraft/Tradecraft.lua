-- Tradecraft: the question "Do you want to replace this enchant?" shows up where you are working.
--
-- Enchanting an item that already has an enchant makes the game ask   Do you want to replace "A" with "B"?   with a Yes and a No
-- button, in the middle at the top of the screen. That is far away from the Enchant button you have just clicked. This addon moves
-- that one box:
--   * Professions window: directly under the Enchant button, with the Yes button straight below the button.
--   * Enchanting an item in a trade: directly under the trade window, with the Yes button below the enchant slot.
--   * Any other time (an enchant cast at an item in your bags, a macro): just below the mouse.
-- Each place can be switched off on the page in Addon Suite 3000; "where the game puts it" leaves the box alone.
--
-- The box is only moved, never answered: Yes and No stay your click. Two of the game's functions are followed with hooksecurefunc
-- (StaticPopup_Show, to find the box once it is built, and StaticPopup_SetUpPosition, which puts every open box back at the top
-- whenever another one opens). Nothing is written into the game's own tables or into the fields of the box.
-- This file: finding the box and the spot, and the placing. TradecraftUI.lua: the page in the suite, /tcraft and the preview box.

Tradecraft = Tradecraft or {}
local M = Tradecraft

local PREFIX = "|cffffd100Tradecraft|r: "
local function say(m) print(PREFIX .. tostring(m)) end
M.say = say

local function IsSecret(v) return issecretvalue ~= nil and issecretvalue(v) end
local function Num(v) if type(v) == "number" and not IsSecret(v) then return v end end
-- a call that may fail (a frame that is not what it was): nil instead of an error
local function Try(f, ...)
  if type(f) ~= "function" then return nil end
  local ok, a, b, c, d = pcall(f, ...)
  if ok then return a, b, c, d end
end

---------------------------------------------------------------- saved data (settings only, no names)
local DEFAULTS = {
  enabled = true,
  profession = true,        -- Professions window: under the Enchant button
  trade = true,             -- enchanting an item in a trade: under the trade window
  elsewhere = "mouse",      -- every other time: "mouse" (below the mouse) or "game" (where the game puts it)
  alignYes = true,          -- the Yes button straight below the spot (off: the middle of the box)
  gap = 6,                  -- pixels between the button (or window) and the box
}
M.DEFAULTS = DEFAULTS
local db

local function Merge(dst, src)
  for k, v in pairs(src) do
    if type(v) == "table" then
      if type(dst[k]) ~= "table" then dst[k] = {} end
      Merge(dst[k], v)
    elseif dst[k] == nil then
      dst[k] = v
    end
  end
end

function M.DB() return db end
function M.Enabled() return db ~= nil and db.enabled ~= false end
function M.SetEnabled(on) if db then db.enabled = on and true or false end end

-- everything back to this addon's defaults (on / off stays)
function M.ResetSettings()
  if not db then return end
  local on = db.enabled
  for k in pairs(db) do db[k] = nil end
  Merge(db, DEFAULTS)
  db.enabled = on
end

---------------------------------------------------------------- which questions are ours
-- The game's names for the question: REPLACE_TRADESKILL_ENCHANT (the Professions window), TRADE_REPLACE_ENCHANT (an item in a trade)
-- and REPLACE_ENCHANT (an enchant cast at an item). Anything that says "replace" and "enchant" is taken, so a new name still works.
local function KindOf(which)
  if type(which) ~= "string" or IsSecret(which) then return nil end
  local w = which:upper()
  if not (w:find("ENCHANT", 1, true) and w:find("REPLACE", 1, true)) then return nil end
  if w:find("TRADESKILL", 1, true) then return "profession" end
  if w:find("TRADE", 1, true) then return "trade" end
  return "cast"
end
M.KindOf = KindOf

---------------------------------------------------------------- measuring (every call may fail: the game's frames are not ours)
local function Scale(f)
  local s = Num(Try(f.GetEffectiveScale, f))
  return (s and s > 0) and s or 1
end

local function Rect(f)                                  -- left, bottom, right, top in the frame's own units
  if type(f) ~= "table" then return nil end
  local l, r = Num(Try(f.GetLeft, f)), Num(Try(f.GetRight, f))
  local t, b = Num(Try(f.GetTop, f)), Num(Try(f.GetBottom, f))
  if l and r and t and b then return l, b, r, t end
end

local function PxCenter(f)                              -- the middle of the frame, left to right, in screen pixels
  if type(f) ~= "table" then return nil end
  local x = Num(Try(f.GetCenter, f))
  if x then return x * Scale(f) end
end

local function Cursor()                                 -- the mouse in screen pixels from the lower left corner
  local x, y = Try(GetCursorPosition)
  x, y = Num(x), Num(y)
  if x and y then return x, y end
end

local function Usable(f) return type(f) == "table" and Try(f.IsVisible, f) == true end

local function Over(f)                                  -- is the mouse over the frame?
  local l, b, r, t = Rect(f)
  local mx, my = Cursor()
  if not (l and mx) then return false end
  local s = Scale(f)
  mx, my = mx / s, my / s
  return mx >= l and mx <= r and my >= b and my <= t
end

local function Dig(root, ...)                           -- root.a.b.c without errors
  local v = root
  for i = 1, select("#", ...) do
    if type(v) ~= "table" then return nil end
    v = v[(select(i, ...))]
  end
  return v
end

-- the game's buttons of a box: the Yes button is the first one
local function ButtonOf(dialog, i)
  local b = Dig(dialog, "ButtonContainer", "Button" .. i)
  if not b then
    local n = Try(dialog.GetName, dialog)
    b = n and _G[n .. "Button" .. i]
  end
  if not b then b = dialog["Button" .. i] or dialog["button" .. i] end
  return type(b) == "table" and b or nil
end

-- how far the middle of the Yes button is to the right of the middle of the box (in the box's units; about -65)
local function YesShift(dialog)
  local yes = ButtonOf(dialog, 1)
  if not yes or Try(yes.IsShown, yes) == false then return 0 end
  local bx, dx = Num(Try(yes.GetCenter, yes)), Num(Try(dialog.GetCenter, dialog))
  if bx and dx then return bx - dx end
  return 0
end

local MARGIN = 4
-- how far (in the box's units) the box has to move to lie inside the screen: dx to the right, dy up
local function Overflow(dialog)
  local l, b, r, t = Rect(dialog)
  local sw, sh = Num(Try(UIParent.GetWidth, UIParent)), Num(Try(UIParent.GetHeight, UIParent))
  if not (l and sw and sh) then return 0, 0 end
  local k = Scale(dialog) / Scale(UIParent)             -- the box's units -> the screen's units
  l, b, r, t = l * k, b * k, r * k, t * k
  local dx, dy = 0, 0
  if l < MARGIN then dx = MARGIN - l elseif r > sw - MARGIN then dx = (sw - MARGIN) - r end
  if b < MARGIN then dy = MARGIN - b elseif t > sh - MARGIN then dy = (sh - MARGIN) - t end
  return dx / k, dy / k
end

---------------------------------------------------------------- where the Enchant button is
local BUTTON_PATHS = {
  { "ProfessionsFrame", "CraftingPage", "CreateButton" },     -- the Professions window of this game (it loads when you first open it)
  { "TradeSkillFrame", "DetailsFrame", "CreateButton" },      -- the older tradeskill window
  { "TradeSkillCreateButton" }, { "CraftCreateButton" },      -- the classic windows
}

local function FindByText(root, text, depth)                  -- a visible button under root that says this
  if type(root) ~= "table" or depth > 6 then return nil end
  local kids = { pcall(root.GetChildren, root) }
  if not kids[1] then return nil end
  for i = 2, #kids do
    local k = kids[i]
    if type(k) == "table" then
      local t = Try(k.GetText, k)
      if t == text and Try(k.GetObjectType, k) == "Button" and Usable(k) then return k end
      local f = FindByText(k, text, depth + 1)
      if f then return f end
    end
  end
end

-- the Enchant (create) button of the open Professions window: the button and how it was found
function M.EnchantButton()
  for _, p in ipairs(BUTTON_PATHS) do
    local b = Dig(_G, unpack(p))
    if Usable(b) then return b, table.concat(p, ".") end
  end
  local text = _G.CREATE_PROFESSION_ENCHANT                  -- not where it was: a button of that window that says "Enchant"
  local win = _G.ProfessionsFrame
  if type(text) == "string" and Usable(win) then
    local b = FindByText(win, text, 0)
    if b then return b, "a button that says " .. text end
  end
  return nil
end

---------------------------------------------------------------- deciding where the box goes
-- plan.mode: "button" (under the Enchant button), "trade" (under the trade window), "mouse" (below the mouse), "game" (not moved)
local CURSOR_DROP = 22                                  -- the box starts this far under the mouse, so that the mouse is not on it

local function Decide(kind)
  local plan = { kind = kind }
  local function elsewhere(why)
    plan.note = why
    if db.elsewhere == "game" then plan.mode = "game"; return plan end
    local mx, my = Cursor()
    if mx then plan.mode, plan.mx, plan.my = "mouse", mx, my
    else plan.mode = "game"; plan.note = why .. " (and no mouse position)" end
    return plan
  end

  if kind == "trade" then
    if not db.trade then return elsewhere("trade window: switched off") end
    local tf = _G.TradeFrame
    if not Usable(tf) then return elsewhere("no trade window open") end
    local slot = _G.TradeRecipientItem7                  -- the enchant slot of the person you trade with
    plan.mode, plan.anchor, plan.align = "trade", tf, Usable(slot) and slot or tf
    return plan
  end

  -- "profession": asked by the Professions window itself. "cast": an enchant cast at an item; the button is the place only
  -- when the mouse is in that window (otherwise you are somewhere else and the box comes to the mouse)
  if not db.profession then return elsewhere("Professions window: switched off") end
  local b, via = M.EnchantButton()
  if not b then return elsewhere("no Enchant button found") end
  if kind == "cast" then
    local win = _G.ProfessionsFrame
    if not Usable(win) then win = Try(b.GetParent, b) end
    if not Over(win) then return elsewhere("the mouse is not over the Professions window") end
  end
  plan.mode, plan.anchor, plan.align, plan.via = "button", b, b, via
  return plan
end

---------------------------------------------------------------- placing
local function SetSpot(dialog, spot)
  local ok = pcall(function()
    dialog:ClearAllPoints()
    dialog:SetPoint(spot[1], spot[2], spot[3], spot[4], spot[5])
  end)
  return ok
end

-- put the box where the plan says, from what the box measures now (the Yes button moves when the game resizes the box)
local function Layout(dialog, plan)
  local shift = M.DB().alignYes and YesShift(dialog) or 0
  local gap = M.DB().gap or 6
  local ds = Scale(dialog)
  local spot
  if plan.mode == "mouse" then
    spot = { "TOP", UIParent, "BOTTOMLEFT", plan.mx / ds - shift, plan.my / ds - CURSOR_DROP - gap }
  else
    local ax, nx = PxCenter(plan.align), PxCenter(plan.anchor)
    local off = (ax and nx) and (ax - nx - shift * ds) / ds or -shift
    spot = { "TOP", plan.anchor, "BOTTOM", off, -gap }
  end
  if not SetSpot(dialog, spot) then return nil end
  local dx, dy = Overflow(dialog)
  if plan.mode ~= "mouse" and dy > 0.5 then                  -- no room below the button or window: above it
    local above = { "BOTTOM", plan.anchor, "TOP", spot[4], gap }
    if SetSpot(dialog, above) then
      local dx2, dy2 = Overflow(dialog)
      if dy2 < -0.5 then SetSpot(dialog, spot) else spot, dx, dy = above, dx2, dy2 end    -- (too tall for both: stay below and be pushed in)
    end
  end
  if math.abs(dx) > 0.5 or math.abs(dy) > 0.5 then           -- keep the whole box on the screen
    spot[4], spot[5] = spot[4] + dx, spot[5] + dy
    SetSpot(dialog, spot)
  end
  return spot, shift
end

local placed = setmetatable({}, { __mode = "k" })           -- box -> the plan made for the question that is open (not written into the box)
local last                                                   -- what was done last, for /tcraft debug
M.lastError = nil

local function PlaceInner(dialog, kind, keep)
  kind = kind or KindOf(dialog.which)
  if not kind then return false end
  local plan = keep and placed[dialog] or nil
  if not plan then
    plan = Decide(kind)
    plan.which = dialog.which
    placed[dialog] = plan
  end
  local spot, shift
  if plan.mode ~= "game" then spot, shift = Layout(dialog, plan) end
  last = { which = dialog.which, kind = kind, mode = spot and plan.mode or "game", note = plan.note, via = plan.via, shift = shift, spot = spot }
  return spot ~= nil
end

-- place a box. kind: given by the preview box, otherwise from the game's name of the question. keep: the same plan as before
-- (the box was put back at the top by the game, or the game has laid it out again)
function M.Place(dialog, kind, keep)
  if not (db and db.enabled) or type(dialog) ~= "table" then return false end
  local ok, res = pcall(PlaceInner, dialog, kind, keep)
  if not ok then M.lastError = tostring(res); return false end
  return res
end

function M.Last() return last end

---------------------------------------------------------------- following the game
local function Shown()                                      -- the boxes of the game that are open
  local out = {}
  for i = 1, 8 do
    local d = _G["StaticPopup" .. i]
    if type(d) == "table" and Try(d.IsShown, d) == true then out[#out + 1] = d end
  end
  return out
end

local recent = {}                                            -- the names of the last boxes the game showed (for /tcraft debug: the name of the question, if ours missed it)
function M.Recent() return recent end

local function OnShow(which)                                -- after StaticPopup_Show: the box is built, shown and laid out
  if type(which) == "string" and not IsSecret(which) then
    recent[#recent + 1] = which
    if #recent > 6 then table.remove(recent, 1) end
  end
  if not (db and db.enabled) or not KindOf(which) then return end
  local dialog = Try(_G.StaticPopup_FindVisible, which)
  if type(dialog) ~= "table" or dialog.which ~= which then
    dialog = nil
    for _, d in ipairs(Shown()) do if d.which == which then dialog = d end end
  end
  if not dialog then return end
  M.Place(dialog)
  if C_Timer and C_Timer.After then                          -- once more a moment later, in case the game lays the box out again
    C_Timer.After(0, function() if Try(dialog.IsShown, dialog) == true then M.Place(dialog, nil, true) end end)
  end
end

local function OnSetUp()                                    -- after StaticPopup_SetUpPosition: every open box was put back at the top
  if not (db and db.enabled) then return end
  for _, d in ipairs(Shown()) do
    if placed[d] and KindOf(d.which) and placed[d].which == d.which then M.Place(d, nil, true) end
  end
end

local hooked = {}
local function Guard(fn)
  return function(...)
    local ok, err = pcall(fn, ...)
    if not ok then M.lastError = tostring(err) end
  end
end
local function InstallHooks()
  if not hooked.show and type(_G.StaticPopup_Show) == "function" then
    hooksecurefunc("StaticPopup_Show", Guard(OnShow)); hooked.show = true
  end
  if not hooked.setup and type(_G.StaticPopup_SetUpPosition) == "function" then
    hooksecurefunc("StaticPopup_SetUpPosition", Guard(OnSetUp)); hooked.setup = true
  end
end
function M.Hooked() return hooked.show == true, hooked.setup == true end
InstallHooks()

---------------------------------------------------------------- events
local ev = CreateFrame("Frame")
ev:RegisterEvent("PLAYER_LOGIN")
ev:SetScript("OnEvent", function(_, e)
  if e ~= "PLAYER_LOGIN" then return end
  TradecraftDB = TradecraftDB or {}
  db = TradecraftDB
  Merge(db, DEFAULTS)
  InstallHooks()                                            -- (again, in case the game's popups were not there when this file ran)
  if M.RegisterWithSuite then pcall(M.RegisterWithSuite) end
end)
