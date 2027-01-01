"""A small game for Tradecraft: the game's question boxes (StaticPopup1..4 with a Yes and a No button, stacked at the top of the screen
every time a new one opens, laid out after they are shown), the Professions window with its Enchant button, the trade window with
its enchant slot, the mouse and a clock that is wound by hand.

    sim = build()            # the suite plus the addon, logged in
    sim.run("RUN(1)")        # a second passes: timers that are due run
Shared by tests_tradecraft.py."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wowsim import *

BUNDLE = json.load(open(ROOT + '/versions.json'))['bundle']

WORLD = r'''
NOW = 1000
function GetTime() return NOW end
TIMERS, TSEQ = {}, 0
C_Timer.After = function(d, fn) TSEQ = TSEQ + 1; TIMERS[#TIMERS + 1] = { at = NOW + (d or 0), fn = fn, id = TSEQ } end
local function RunDue()
  while true do
    table.sort(TIMERS, function(a, b) if a.at ~= b.at then return a.at < b.at end return a.id < b.id end)
    local t = TIMERS[1]
    if not (t and t.at <= NOW) then return end
    table.remove(TIMERS, 1); t.fn()
  end
end
function RUN(seconds)
  NOW = NOW + seconds
  RunDue()
end

-- events go to the frames of the addon (not the suite)
function FIRE(e, ...)
  for i = LIB_N0 + 1, #ALL do local f = ALL[i]; if f._scripts and f._scripts.OnEvent then f:Fire("OnEvent", e, ...) end end
end

CHAT = {}
print = function(...) local t = {}; for i = 1, select("#", ...) do t[#t + 1] = tostring((select(i, ...))) end; CHAT[#CHAT + 1] = table.concat(t, " ") end

-- measuring, as the game does it (up is up: the stub counts down from the top)
do
  local F = getmetatable(UIParent)
  function F:GetLeft() local l = RECT(self); return l end
  function F:GetRight() local l, t, r = RECT(self); return r end
  function F:GetTop() local l, t, r, b = RECT(self); if l then return UIParent:GetHeight() - t end end
  function F:GetBottom() local l, t, r, b = RECT(self); if l then return UIParent:GetHeight() - b end end
end
function CXY(f) local x, y = f:GetCenter(); return x, y end
function R(f) return f:GetLeft(), f:GetBottom(), f:GetRight(), f:GetTop() end

-- the mouse (in pixels from the lower left corner; the screen has a scale of 1)
CURSOR = { x = 0, y = 0 }
function GetCursorPosition() return CURSOR.x, CURSOR.y end
function MOUSE(x, y) CURSOR.x, CURSOR.y = x, y end
function MOUSE_ON(f) local x, y = f:GetCenter(); CURSOR.x, CURSOR.y = x, y end

-- the game's question boxes (the stack, the order and the layout after Show are as in the game's own code)
StaticPopupDialogs.REPLACE_ENCHANT = { text = 'Do you want to replace "%s" with "%s"?', button1 = "Yes", button2 = "No", exclusive = 1, showAlert = 1, hideOnEscape = 1 }
StaticPopupDialogs.TRADE_REPLACE_ENCHANT = { text = 'Do you want to replace "%s" with "%s"?', button1 = "Yes", button2 = "No", exclusive = 1, showAlert = 1, hideOnEscape = 1 }
StaticPopupDialogs.REPLACE_TRADESKILL_ENCHANT = { text = 'Do you want to replace "%s" with "%s"?', button1 = "Yes", button2 = "No", exclusive = 1, showAlert = 1, hideOnEscape = 1 }
StaticPopupDialogs.TRADE_POTENTIAL_BIND_ENCHANT = { text = "This will bind the item.", button1 = "Okay", button2 = "Cancel" }
StaticPopupDialogs.QUIT = { text = "Are you sure you want to quit?", button1 = "Quit", button2 = "Cancel" }
StaticPopupDialogs.DELETE_ITEM = { text = "Destroy %s?", button1 = "Yes", button2 = "No" }
DIALOGS_BEFORE = nil                                        -- (a test keeps a copy of the list to see that nothing is written into it)

BTNW = 120                                                  -- the width the game gives the buttons when it lays the box out
local shown = {}
for i = 1, 4 do
  local d = CreateFrame("Frame", "StaticPopup" .. i, UIParent)
  d:SetSize(320, 110); d:SetFrameStrata("DIALOG"); d:Hide(); d.idx = i
  local bc = CreateFrame("Frame", nil, d)
  bc:SetSize(250, 21); bc:SetPoint("BOTTOM", d, "BOTTOM", 0, 16)
  d.ButtonContainer = bc
  local b1 = CreateFrame("Button", "StaticPopup" .. i .. "Button1", bc); b1:SetSize(120, 21); b1:SetPoint("TOPLEFT", bc, "TOPLEFT", 0, 0)
  local b2 = CreateFrame("Button", "StaticPopup" .. i .. "Button2", bc); b2:SetSize(120, 21); b2:SetPoint("TOPLEFT", b1, "TOPRIGHT", 10, 0)
  bc.Button1, bc.Button2 = b1, b2
end

function StaticPopup_Resize(d)                              -- (the game sizes the buttons and the box after it has shown it)
  local w = BTNW
  local bc = d.ButtonContainer
  if bc then bc.Button1:SetWidth(w); bc.Button2:SetWidth(w); bc:SetWidth(2 * w + 10) end
  d:SetWidth(math.max(320, 2 * w + 50))
end
function StaticPopup_SetUpPosition(dialog)
  for _, d in ipairs(shown) do if d == dialog then return end end      -- (already in the list: nothing is done)
  table.insert(shown, dialog)
  table.sort(shown, function(a, b) return a.idx < b.idx end)
  local prev
  for _, d in ipairs(shown) do
    d:ClearAllPoints()
    if prev then d:SetPoint("TOP", prev, "BOTTOM", 0, 0) else d:SetPoint("TOP", UIParent, "TOP", 0, -135) end
    prev = d
  end
end
function StaticPopup_FindVisible(which)
  for _, d in ipairs(shown) do if d.which == which then return d end end
end
function StaticPopup_Show(which, a1, a2)
  local info = StaticPopupDialogs[which]
  if not info then return nil end
  local dialog = StaticPopup_FindVisible(which)
  if not dialog then
    for i = 1, 4 do local d = _G["StaticPopup" .. i]; if not d:IsShown() then dialog = d; break end end
  end
  if not dialog then return nil end
  dialog.which = which
  dialog.text = string.format(info.text, a1 or "", a2 or "")
  StaticPopup_SetUpPosition(dialog)
  dialog:Show()
  StaticPopup_Resize(dialog)                                -- (after Show, as in the game)
  return dialog
end
function StaticPopup_Hide(which)
  for i = #shown, 1, -1 do if shown[i].which == which then shown[i]:Hide(); table.remove(shown, i) end end
end
function ANSWER(d)                                          -- a click on Yes or No: the box closes
  d:Hide()
  for i = #shown, 1, -1 do if shown[i] == d then table.remove(shown, i) end end
end

-- the Professions window (it is made when a test opens it: the game loads it on demand)
function OPEN_PROFESSIONS(dx, dy)
  local pf = _G.ProfessionsFrame
  if not pf then
    pf = CreateFrame("Frame", "ProfessionsFrame", UIParent)
    pf:SetSize(673, 594)
    local page = CreateFrame("Frame", nil, pf)
    page:SetAllPoints(pf)
    local b = CreateFrame("Button", nil, page)
    b:SetSize(80, 22); b:SetPoint("BOTTOMRIGHT", page, "BOTTOMRIGHT", -9, 7); b:SetText("Enchant")
    page.CreateButton = b
    pf.CraftingPage = page
  end
  pf:ClearAllPoints(); pf:SetPoint("CENTER", UIParent, "CENTER", dx or 0, dy or 0)
  pf:Show()
  return pf.CraftingPage.CreateButton
end
function CLOSE_PROFESSIONS() if _G.ProfessionsFrame then _G.ProfessionsFrame:Hide() end end

-- the trade window with the enchant slot of the person you trade with
function OPEN_TRADE(x, y)
  local tf = _G.TradeFrame
  if not tf then
    tf = CreateFrame("Frame", "TradeFrame", UIParent)
    tf:SetSize(400, 480)
    local slot = CreateFrame("Frame", "TradeRecipientItem7", tf)
    slot:SetSize(40, 40); slot:SetPoint("TOPLEFT", tf, "TOPLEFT", 30, -330)
  end
  tf:ClearAllPoints(); tf:SetPoint("TOPLEFT", UIParent, "TOPLEFT", x or 100, -(y or 150))
  tf:Show()
  return tf
end
function CLOSE_TRADE() if _G.TradeFrame then _G.TradeFrame:Hide() end end

function KEYS(t)                                            -- the names in a table, sorted, as one text
  local k = {}
  for key in pairs(t) do k[#k + 1] = tostring(key) end
  table.sort(k)
  return table.concat(k, ",")
end
'''


def build(style='firstclass', db='', saved='', login=True, extra='', ui=True):
    """the suite, the game's boxes and windows and Tradecraft. saved = the text of TradecraftDB (a table in Lua) from an earlier session."""
    sim = Sim(bundle=BUNDLE)
    sim.run("MageSuiteDB = { style = '%s'%s }" % (style, db))
    for f in ['Theme', 'ThemeFCData', 'ThemeFC', 'ChangelogData', 'MageSuite']:
        sim.load(ROOT + '/MageSuite/%s.lua' % f)
    sim.run("LIB_N0 = #ALL")
    sim.run(WORLD)
    if extra:
        sim.run(extra)
    sim.run("TradecraftDB = %s" % (saved or "nil"))
    sim.run("DIALOGS_BEFORE = KEYS(StaticPopupDialogs); GLOBALS_BEFORE = {}; for k in pairs(_G) do GLOBALS_BEFORE[k] = true end")
    sim.load(ROOT + '/Tradecraft/Tradecraft.lua')
    if ui:
        sim.load(ROOT + '/Tradecraft/TradecraftUI.lua')
    if login:
        sim.run("FIRE('PLAYER_LOGIN'); FIRE('PLAYER_ENTERING_WORLD'); RUN(1)")
    return sim


def chat(sim):
    return list(sim.run("return CHAT").values())
