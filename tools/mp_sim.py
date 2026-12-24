"""Build Mage Portals in the widget simulation with made-up chat, trades, group and spells (shared by mp_preview.py and tests_portals.py)."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wowsim import *

BUNDLE = json.load(open(ROOT + '/versions.json'))['bundle']     # (the version the simulation pretends to run)

STUBS = r'''
-- timers wait until a test lets them run (TICK), like the game's own; every round is a quarter of a second
TIMERS = {}
C_Timer.After = function(_, fn) TIMERS[#TIMERS + 1] = fn end
NOW = 1000
function GetTime() return NOW end
function TICK(n)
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
function ADVANCE(s) NOW = NOW + s end

-- events: send one to every frame that listens (only the addon's frames: the ones made after the suite was loaded)
function FIRE(e, ...)
  for i = LIB_N0 + 1, #ALL do local f = ALL[i]; if f._scripts and f._scripts.OnEvent then f:Fire("OnEvent", e, ...) end end
end

CLASSNAME, CLASSFILE = "Mage", "MAGE"
function UnitClass() return CLASSNAME, CLASSFILE end
RAID_CLASS_COLORS = { MAGE = { r = 0.25, g = 0.78, b = 0.92 }, PALADIN = { r = 0.96, g = 0.55, b = 0.73 }, ROGUE = { r = 1, g = 0.96, b = 0.41 },
                      DRUID = { r = 1, g = 0.49, b = 0.04 }, PRIEST = { r = 1, g = 1, b = 1 }, HUNTER = { r = 0.67, g = 0.83, b = 0.45 },
                      WARRIOR = { r = 0.78, g = 0.61, b = 0.43 }, WARLOCK = { r = 0.53, g = 0.53, b = 0.93 }, SHAMAN = { r = 0, g = 0.44, b = 0.87 } }
date = os.date
date_ = nil
function UnitName(u) if u == "NPC" then return TRADE_PARTNER end if u and u:match("^party%d") then return PARTY[tonumber(u:match("%d"))] end return 'Testchar' end
function GetRealmName() return 'Testrealm' end
function Ambiguate(n) return (n:gsub("%-.*$", "")) end
ZONE = "Orgrimmar"
function GetRealZoneText() return ZONE end
function GetZoneText() return ZONE end
FACTION = "Alliance"

-- the group: PARTY = names of the other members; LEADER = whether the player leads
PARTY, LEADER, INVITED, UNINVITED, WHISPERS = {}, true, {}, {}, {}
function GetNumGroupMembers() return #PARTY + 1 end
function IsInGroup() return #PARTY > 0 end
function IsInRaid() return false end
function UnitIsGroupLeader() return LEADER end
C_PartyInfo = { InviteUnit = function(n) INVITED[#INVITED + 1] = n end, UninviteUnit = function(n) UNINVITED[#UNINVITED + 1] = n end }
function SendChatMessage(msg, kind, lang, to) WHISPERS[#WHISPERS + 1] = { msg = msg, kind = kind, to = to } end

-- locked chat, ignore list, friends, spells
LOCKED = false
C_ChatInfo = { InChatMessagingLockdown = function() return LOCKED end }
IGNORED, FRIENDS = {}, {}
C_FriendList = { IsIgnoredByGuid = function(g) return IGNORED[g] == true end, IsIgnored = function(n) return IGNORED[n] == true end, IsFriend = function(g) return FRIENDS[g] == true end }
KNOWN = { [10059] = true, [11416] = true, [11419] = true, [11417] = true, [11418] = true, [11420] = true }
function IsPlayerSpell(id) return KNOWN[id] == true end
function GetPlayerInfoByGUID(g) local c = GUIDCLASS and GUIDCLASS[g]; if c then return c, c, "Human", "Human", 2, "x", "" end end
GUIDCLASS = {}

-- runes
ITEMCOUNT = { [17032] = 12 }
C_Item = { GetItemCount = function(id) return ITEMCOUNT[id] or 0 end }

-- sounds and the taskbar
SOUNDS = {}
SOUNDKIT = { TELL_MESSAGE = 3081, READY_CHECK = 8960 }
function PlaySound(id) SOUNDS[#SOUNDS + 1] = id end
FLASHES = 0
function FlashClientIcon() FLASHES = FLASHES + 1 end

-- trade
TRADE_MONEY = 0
function GetTargetTradeMoney() return TRADE_MONEY end
ERR_TRADE_COMPLETE, ERR_TRADE_CANCELLED = "Trade complete.", "Trade cancelled."
ERR_ALREADY_IN_GROUP_S = "%s is already in a group."
ERR_DECLINE_GROUP_S = "%s declines your group invitation."
ERR_CHAT_PLAYER_NOT_FOUND_S = "No player named '%s' is currently playing."
ERR_JOINED_GROUP_S = "%s joins the party."
ERR_LEFT_GROUP_S = "%s leaves the party."
ERR_GROUP_FULL, ERR_NOT_LEADER = "Your party is full.", "You are not the party leader."
function GetCursorPosition() return 400, 300 end
function IsControlKeyDown() return CTRL == true end
CTRL = false

-- spells by name for the fallback
C_Spell = { GetSpellName = function(id) return SPELLNAMES and SPELLNAMES[id] or nil end }
TIP = { lines = {} }
function GameTooltip:SetOwner(o) TIP.owner = o; TIP.lines = {}; TIP.shown = true end
function GameTooltip:SetText(t) TIP.lines[#TIP.lines + 1] = t end
function GameTooltip:AddLine(t) TIP.lines[#TIP.lines + 1] = t end
function GameTooltip:Show() TIP.shown = true end
function GameTooltip:Hide() TIP.shown = false end
CHAT = {}
print = function(...) local t = {}; for i = 1, select("#", ...) do t[#t + 1] = tostring((select(i, ...))) end; CHAT[#CHAT + 1] = table.concat(t, " ") end

-- chat lines, the way the game sends them (channel: text, sender, language, channel name, ..., channel index, base name, ..., line id, guid)
LINE = 0
function SAYC(text, sender, chan, guid)         -- chan: "Trade - City", "General - Stormwind City", ...
  LINE = LINE + 1
  FIRE("CHAT_MSG_CHANNEL", text, sender, "", "2. " .. chan, "", "", 0, 2, chan, 0, LINE, guid)
end
function SAYX(ev, text, sender, guid) LINE = LINE + 1; FIRE(ev, text, sender, "", "", "", "", 0, 0, "", 0, LINE, guid) end
'''


def build(style='firstclass', db='', cls=('Mage', 'MAGE')):
    """the suite plus Mage Portals' world, not yet logged in"""
    sim = Sim(bundle=BUNDLE)
    sim.run("MageSuiteDB = { style = '%s'%s }" % (style, db))
    for f in ['Theme', 'ThemeFCData', 'ThemeFC', 'ChangelogData', 'MageSuite']:
        sim.load(ROOT + '/MageSuite/%s.lua' % f)
    sim.run("LIB_N0 = #ALL")
    sim.run(STUBS)
    sim.run("CLASSNAME, CLASSFILE = %r, %r" % cls)
    sim.run("NILREADS = {}; setmetatable(_G, { __index = function(t, k) NILREADS[k] = (NILREADS[k] or 0) + 1 end })")      # which unknown globals does the addon read?
    return sim


FILES = ['MagePortalsData', 'MagePortalsParse', 'MagePortals', 'MagePortalsUI']


def load_addon(sim, saved='', files=FILES):
    sim.run("MagePortalsDB = %s" % (saved or "nil"))
    for f in files:
        p = ROOT + '/MagePortals/%s.lua' % f
        if os.path.exists(p):
            sim.load(p)
    sim.run("FIRE('PLAYER_LOGIN')")
    sim.run("SHOWHIDE_EVENTS = true")                 # (from here on, showing a window runs its OnShow, like the game)


def window(sim, name='MagePortalsFrame'):
    l, t, r, b = sim.run("local l,t,r,b = RECT(%s); return {l,t,r,b}" % name).values()
    return (l, t, r, b)


def make(style='firstclass', db='', cls=('Mage', 'MAGE'), saved='', files=FILES):
    sim = build(style, db, cls)
    load_addon(sim, saved, files)
    sim.run("TICK()")
    return sim


def chat(sim):
    return list(sim.run("return CHAT").values())
