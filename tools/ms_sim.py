"""A game for Mage Scrolls: bags with scrolls, the secure frames of the game (protected frames, combat lockdown, secure click snippets).

    from ms_sim import build, view
    sim = build()                       # logged in, the button and the list built, five scrolls in the bags
    sim.run("SCLICK(MageScrollsButton)")      # a click with the mouse: the secure snippet opens the list
    view(sim)                           # what the list shows

  * BAGS / ITEMDEF: what is in the bags (PUT / USE_ONE / SETCOUNT change it, then FIRE('BAG_UPDATE_DELAYED') and TICK()).
  * secure_sim: protected calls in combat are refused and written to VIOLATIONS; clicks run the snippet; RAN holds what secure buttons ran.

Used by tests_scrolls.py, tests_switch.py and ms_preview.py.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wowsim import *
import sw_sim, secure_sim

WORLD = r'''
BAGS, ITEMDEF = {}, {}
SKILL_RANK = 12
KNOWS = true
WEAPON_ID, WEAPON_SUB = nil, nil
NUM_BAG_SLOTS = 4
function ITEM(id, name, lines, icon) ITEMDEF[id] = { id = id, name = name, lines = lines or { "Classes: Mage" }, icon = icon or (134000 + id) } end
function PUT(bag, slot, id, count) BAGS[bag] = BAGS[bag] or {}; BAGS[bag][slot] = { id = id, count = count } end
function HAVE(id) local n = 0; for _, b in pairs(BAGS) do for _, it in pairs(b) do if it.id == id then n = n + it.count end end end return n end
function SETCOUNT(id, n)                            -- the stack of this item holds n now (the stack goes when n is 0)
  for _, b in pairs(BAGS) do for slot, it in pairs(b) do if it.id == id then if n <= 0 then b[slot] = nil else it.count = n end return end end end
end
function USE_ONE(id) SETCOUNT(id, HAVE(id) - 1) end
function CLEARBAGS() BAGS = {} end

C_Container = {
  GetContainerNumSlots = function(bag) return bag <= 4 and 16 or 0 end,
  GetContainerItemInfo = function(bag, slot)
    local it = BAGS[bag] and BAGS[bag][slot]
    if not it then return nil end
    local d = ITEMDEF[it.id]
    return { itemID = it.id, stackCount = it.count, iconFileID = d.icon, itemName = d.name,
             hyperlink = "|cffffffff|Hitem:" .. it.id .. "|h[" .. d.name .. "]|h|r" }
  end,
}
C_TooltipInfo = { GetBagItem = function(bag, slot)
  local it = BAGS[bag] and BAGS[bag][slot]
  if not it then return nil end
  local d = ITEMDEF[it.id]
  local lines = { { leftText = d.name } }
  for _, l in ipairs(d.lines) do lines[#lines + 1] = { leftText = l } end
  return { lines = lines }
end }
C_Item = { GetItemCount = function(id) return HAVE(id) end, GetItemNameByID = function(id) return ITEMDEF[id] and ITEMDEF[id].name end,
           GetItemInfoInstant = function(id) return id, nil, nil, nil, nil, 2, WEAPON_SUB end }
function GetInventoryItemID() return WEAPON_ID end
function GetNumSkillLines() return 1 end
function GetSkillLineInfo(i) return "Scroll Comprehension", false, nil, SKILL_RANK end
C_Spell = { GetSpellInfo = function(n) if KNOWS then return { spellID = 99999 } end end }
function IsPlayerSpell() return true end
GameTooltip.SetHyperlink = function() end
GameTooltip.SetOwner = function() end
MageScrollsDB = nil

ITEM(5001, "Scroll of Cat Familiar")
ITEM(5002, "Scroll of Greater Cryoblast")
ITEM(5003, "Scroll of Liminal Passage")
ITEM(5101, "Scroll: KEEP CLEF FOCI", { "Classes: Mage", "Comprehension (25)", "Use: decipher this scroll" })
ITEM(5102, "Scroll: WYND RAVE", { "Classes: Mage", "Comprehension (10)", "Use: decipher this scroll" })
ITEM(5201, "Scroll of Imbue Frost", { "Classes: Mage", "Imbue a staff with frost magic." })
ITEM(5202, "Scroll of Imbue Chillknife", { "Classes: Mage", "Imbue a dagger with chill." })
ITEM(5301, "Scroll of Polymorph: Wonderfully Long Named Creature of the Deep", { "Classes: Mage" })
ITEM(5401, "Scroll of Strength", { "Classes: Warrior" })
function DEFAULTBAGS()
  CLEARBAGS()
  PUT(0, 1, 5001, 5); PUT(0, 2, 5002, 6); PUT(0, 3, 5003, 5); PUT(0, 5, 5101, 2); PUT(0, 6, 5102, 1)
end

function R(o) local l, t, r, b = RECT(o); if l then return { l, t, r, b } end end
function SCVIEW()
  local out = { rows = {}, secs = {} }
  out.btn = MageScrollsButton:IsShown() and true or false
  out.list = MageScrollsFrame:IsShown() and true or false
  out.ready = MageScrollsButton.cReady.fs._text; out.cipher = MageScrollsButton.cCipher.fs._text
  for i = 1, 14 do
    local r = _G["MageScrollsRow" .. i]
    if r:IsShown() then
      out.rows[#out.rows + 1] = { name = r.name._text, c1 = r.c1.fs._text, c2 = r.c2.fs._text, macro = r._attr.macrotext, id = r.itemID, kind = r.kind,
                                  a1 = r.c1.plate._alpha or 1, a2 = r.c2.plate._alpha or 1 }
    end
  end
  for k, s in pairs(MageScrollsFrame_secs or {}) do end
  out.hint = MageScrollsFrame.hint._text; out.note = MageScrollsFrame.note._text; out.empty = MageScrollsFrame.empty._text
  return out
end
'''


def build(style='miami', saved='nil', default_bags=True, login=True, extra=''):
    sim = sw_sim.build(style)
    if style == 'plain':
        sim.run("MageSuiteDB.theme = false")
    sim.run(WORLD)
    secure_sim.install(sim)
    if default_bags:
        sim.run("DEFAULTBAGS()")
    sim.run("MageScrollsDB = %s" % saved)
    if extra:
        sim.run(extra)
    sim.load(os.environ.get('MS_LUA') or (ROOT + '/MageScrolls/MageScrolls.lua'))
    if login:
        sim.run("FIRE('PLAYER_LOGIN'); TICK()")
    return sim


def view(sim):
    return tolua(sim.run("return SCVIEW()"))
