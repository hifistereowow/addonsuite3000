"""Small worlds for the ON/OFF switch tests: a game with timers you run by hand, combat you turn on and off, events you send, and the chat
you can read (shared by tests_switch.py). Each addon gets just enough of the game to load, log in and show what its switch does."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wowsim import *

BUNDLE = json.load(open(ROOT + '/versions.json'))['bundle']

BASE = r'''
TIMERS = {}
C_Timer.After = function(_, fn) TIMERS[#TIMERS + 1] = fn end
C_Timer.NewTicker = function(_, fn) local t = { fn = fn, cancelled = false }; function t:Cancel() self.cancelled = true end; TICKERS = TICKERS or {}; TICKERS[#TICKERS + 1] = t; return t end
NOW = 1000
function GetTime() return NOW end
function TICK(n)                                  -- run the timers that are waiting, round after round (a round is a quarter of a second)
  local rounds = 0
  for i = 1, (n or 200) do
    local t = TIMERS; TIMERS = {}
    if #t == 0 then return rounds end
    rounds = rounds + 1
    NOW = NOW + 0.25
    for _, fn in ipairs(t) do fn() end
  end
  return rounds
end
function TICKERS_RUN() for _, t in ipairs(TICKERS or {}) do if not t.cancelled then t.fn() end end end
function LIVE_TICKERS() local n = 0; for _, t in ipairs(TICKERS or {}) do if not t.cancelled then n = n + 1 end end return n end
function FIRE(e, ...)                             -- send an event to every frame made after the suite was loaded
  for i = LIB_N0 + 1, #ALL do local f = ALL[i]; if f._scripts and f._scripts.OnEvent then f:Fire("OnEvent", e, ...) end end
end
function COMBAT(on) IN_COMBAT = on; if not on then FIRE("PLAYER_REGEN_ENABLED") else FIRE("PLAYER_REGEN_DISABLED") end end
CHAT = {}
print = function(...) local t = {}; for i = 1, select("#", ...) do t[#t + 1] = tostring((select(i, ...))) end; CHAT[#CHAT + 1] = table.concat(t, " ") end
function CHAT_HAS(s) for _, l in ipairs(CHAT) do if l:find(s, 1, true) then return true end end return false end
function CHAT_CLEAR() CHAT = {} end
function CLICK(frame, button) if frame._scripts and frame._scripts.PreClick then frame._scripts.PreClick(frame, button or "LeftButton") end
  if frame._scripts and frame._scripts.OnClick then frame._scripts.OnClick(frame, button or "LeftButton") end
  if frame._hooks and frame._hooks.PostClick then for _, fn in ipairs(frame._hooks.PostClick) do fn(frame, button or "LeftButton") end end end
-- frames that remember which events they listen to; animation groups that remember if they play
do
  local FM = getmetatable(UIParent).__index
  function FM:RegisterEvent(e) self._ev = self._ev or {}; self._ev[e] = true end
  function FM:RegisterUnitEvent(e) self._ev = self._ev or {}; self._ev[e] = true end
  function FM:UnregisterEvent(e) if self._ev then self._ev[e] = nil end end
  function FM:UnregisterAllEvents() self._ev = nil end
  function FM:IsEventRegistered(e) return (self._ev and self._ev[e]) and true or false end
  function FM:CreateAnimationGroup()
    local g = { _playing = false }
    function g:SetLooping() end
    function g:CreateAnimation() local a = {}; setmetatable(a, { __index = function() return function() end end }); return a end
    function g:Play() self._playing = true end
    function g:Stop() self._playing = false end
    function g:IsPlaying() return self._playing end
    return g
  end
end
function LISTENS(e) for i = LIB_N0 + 1, #ALL do local f = ALL[i]; if f._ev and f._ev[e] then return true end end return false end
CLASSNAME, CLASSFILE = "Mage", "MAGE"
function UnitClass() return CLASSNAME, CLASSFILE end
function UnitName() return "Testchar" end
function GetRealmName() return "Testrealm" end
'''


def build(style='miami', db=''):
    sim = Sim(bundle=BUNDLE)
    sim.run("MageSuiteDB = { style = '%s'%s }" % (style, db))
    for f in ['Theme', 'ThemeFCData', 'ThemeFC', 'ChangelogData', 'MageSuite']:
        sim.load(ROOT + '/MageSuite/%s.lua' % f)
    sim.run("LIB_N0 = #ALL")
    sim.run(BASE)
    return sim
