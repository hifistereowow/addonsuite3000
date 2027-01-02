"""A game for Paladin Macros: a paladin with a spellbook, the game's macro slots and limits, and the game's macro rules.

  * the spellbook: every spell the addon knows (and the Forever ones it finds by name) with the ranks, whether it takes the global cooldown and
    what it can be cast on. LEARN("Holy Strike") / LEARN("Judgement", 2) / FORGET(name) change what the paladin knows and send SPELLS_CHANGED.
    C_Spell.GetSpellInfo answers for a number always and for a name only for a spell you know (LOCALE = true: the names are French-looking and
    the English ones are not found; US_SPELLING = true: Judgement is called Judgment), IsPlayerSpell / C_SpellBook.IsSpellKnown / IsSpellKnown
    answer for the ranks (LOWER_RANKS_KNOWN: the lower ranks stay known).
  * the macros: CreateMacro / EditMacro / GetMacroIndexByName / GetMacroInfo / GetMacroBody / GetNumMacros / PickupMacro with the game's rules:
    18 macros per character, 255 characters, 16 for the name, nothing can be made or changed in combat (IN_COMBAT), UPDATE_MACROS is sent on
    every change. EDITS counts what the addon wrote, COMBAT_EDITS what it tried in combat. USERMACRO(name, body, perChar) is a macro of the
    player, USEREDIT(name, body) an edit by the player, DELETEMACRO(name) a delete by the player.
  * the macro rules for the parts these macros use: [conditions] with @unit, harm, help, dead, nodead, exists, mod:key, nomod:key, combat,
    nocombat; options split by ";", several bracket groups; /cast, /startattack, /targetenemy, /stopcasting, /cancelaura. RUNBODY(text)
    (or PRESS(name) for a macro of the game) answers what the game was asked for: one entry per line that acted ("spell@unit", with
    "!why" when the game refuses). One spell that takes the global cooldown per press (JUDGEMENT_GCD = true: Judgement takes it too).
    An unknown command or an unknown condition is an error (the game would not know it either): the text is written to BADLINES.
    Units: SETUNIT("target" | "mouseover" | "focus", ENEMY() | FRIEND() | nil), MOD("shift", "ctrl"), COOLDOWN("Judgement", true),
    AURA("Divine Shield", true), CASTING = true.

    from pm_sim import build
    sim = build(known=['Judgement', 'Holy Strike'])     # a paladin, logged in, who knows two spells
Used by tests_paladinmacros.py.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wowsim import *
import sw_sim

WORLD = r'''
---------------------------------------------------------------- the spellbook
-- en name -> { ids = the ranks, gcd = takes the global cooldown, need = what it can be cast on: harm | help | any | self | none }
-- (Forever's own spells have made-up ids: the addon finds them by name)
GAME = {
  ["Judgement"]               = { ids = { 20271 }, gcd = false, need = "harm" },
  ["Holy Strike"]             = { ids = { 9000001 }, gcd = true, need = "harm" },
  ["Swift Judgement"]         = { ids = { 9000002 }, gcd = false, need = "harm" },
  ["Hammer of Wrath"]         = { ids = { 24275, 24274, 24239, 27180 }, gcd = true, need = "harm" },
  ["Hammer of the Righteous"] = { ids = { 9000003 }, gcd = true, need = "harm" },
  ["Consecration"]            = { ids = { 26573, 20116, 20922, 20923, 20924, 27173 }, gcd = true, need = "none" },
  ["Exorcism"]                = { ids = { 879, 5614, 5615, 10312, 10313, 10314, 27138 }, gcd = true, need = "harm" },
  ["Holy Shield"]             = { ids = { 20925, 20927, 20928, 27179 }, gcd = true, need = "none" },
  ["Templar's Bulwark"]       = { ids = { 9000004 }, gcd = true, need = "none" },
  ["Righteous Fury"]          = { ids = { 25780 }, gcd = true, need = "none" },
  ["Seal of Righteousness"]   = { ids = { 20154, 21084, 20287, 20288, 20289, 20290, 20291, 20292, 20293, 27155 }, gcd = true, need = "none" },
  ["Seal of Command"]         = { ids = { 20375, 20915, 20918, 20919, 20920, 27170 }, gcd = true, need = "none" },
  ["Seal of the Crusader"]    = { ids = { 21082, 20162, 20305, 20306, 20307, 20308, 27158 }, gcd = true, need = "none" },
  ["Seal of Light"]           = { ids = { 20165, 20347, 20348, 20349, 27160 }, gcd = true, need = "none" },
  ["Seal of Wisdom"]          = { ids = { 20166, 20356, 20357, 27166 }, gcd = true, need = "none" },
  ["Seal of Justice"]         = { ids = { 20164, 31895 }, gcd = true, need = "none" },
  ["Seal of Fury"]            = { ids = { 1311649, 1311656 }, gcd = true, need = "none" },
  ["Divine Shield"]           = { ids = { 642, 1020 }, gcd = true, need = "none" },
  ["Divine Protection"]       = { ids = { 498, 5573 }, gcd = true, need = "none" },
  ["Blessing of Protection"]  = { ids = { 1022, 5599, 10278 }, gcd = true, need = "help" },
  ["Blessing of Freedom"]     = { ids = { 1044 }, gcd = true, need = "help" },
  ["Blessing of Sacrifice"]   = { ids = { 6940, 20729, 27147, 27148 }, gcd = true, need = "help" },
  ["Lay on Hands"]            = { ids = { 633, 2800, 10310, 27154 }, gcd = true, need = "help" },
  ["Cleanse"]                 = { ids = { 4987 }, gcd = true, need = "help" },
  ["Purify"]                  = { ids = { 1152 }, gcd = true, need = "help" },
  ["Flash of Light"]          = { ids = { 19750, 19939, 19940, 19941, 19942, 19943, 27137 }, gcd = true, need = "help" },
  ["Holy Light"]              = { ids = { 635, 639, 647, 1026, 1042, 3472, 10328, 10329, 25292, 27135, 27136 }, gcd = true, need = "help" },
  ["Holy Shock"]              = { ids = { 20473, 20929, 20930, 27174, 33072 }, gcd = true, need = "any" },
  ["Light's Vigil"]           = { ids = { 9000005 }, gcd = true, need = "help" },
  ["Divine Favor"]            = { ids = { 20216 }, gcd = false, need = "none" },
  ["Blessing of Kings"]       = { ids = { 20217 }, gcd = true, need = "help" },
  ["Blessing of Might"]       = { ids = { 19740, 19834, 19835, 19836, 19837, 19838, 25291, 27140 }, gcd = true, need = "help" },
  ["Blessing of Wisdom"]      = { ids = { 19742, 19850, 19852, 19853, 19854, 25290, 27142 }, gcd = true, need = "help" },
  ["Hammer of Justice"]       = { ids = { 853, 5588, 5589, 10308 }, gcd = true, need = "harm" },
  ["Repentance"]              = { ids = { 20066 }, gcd = true, need = "harm" },
  ["Turn Undead"]             = { ids = { 2878, 5627, 10326 }, gcd = true, need = "harm" },
}
JUDGEMENT_GCD = false            -- true: Judgement takes the global cooldown (then only one of Judgement / the next spell happens in a press)
LOCALE = false                   -- true: the names are French-looking ("Jugement" ...) and the English names are not found
US_SPELLING = false              -- true: Judgement is called "Judgment" (and Swift Judgement "Swift Judgment")
LOWER_RANKS_KNOWN = true
NAME_PAD = ""                    -- added to the name of every spell that has ids (makes the names long, for the macros that do not fit)
FAIL_CREATE, FAIL_EDIT, FAIL_PICKUP = nil, nil, nil      -- a text: the game refuses with this error
KNOWN = {}                       -- en name -> highest rank known (1 ..)
local BYID = {}
for en, d in pairs(GAME) do d.en = en; for i, id in ipairs(d.ids) do BYID[id] = { d = d, rank = i } end end

local function shown(d)             -- the name the game uses for the spell
  local n = d.en
  if US_SPELLING then n = n:gsub("Judgement", "Judgment") end
  if NAME_PAD ~= "" and d.ids[1] < 9000000 then n = n .. NAME_PAD end
  if LOCALE then return "Fr " .. n end
  return n
end
function SPELLNAME(en) return shown(GAME[en]) end
local function byName(name)
  for en, d in pairs(GAME) do if shown(d) == name then return d end end
end
local function knownId(id)
  local e = BYID[id]
  if not e or not KNOWN[e.d.en] then return false end
  if id == e.d.ids[KNOWN[e.d.en]] then return true end
  return LOWER_RANKS_KNOWN and e.rank < KNOWN[e.d.en]
end
function IsPlayerSpell(id) return knownId(id) end
C_SpellBook = { IsSpellKnown = function(id) return knownId(id) end }
function IsSpellKnown(id) return knownId(id) end
C_Spell = {}
function C_Spell.GetSpellInfo(x)
  if type(x) == "number" then
    local e = BYID[x]
    if not e then return nil end
    return { name = shown(e.d), spellID = x, iconID = 136000 + x % 1000 }
  end
  local d = byName(x)
  if d and KNOWN[d.en] then return { name = shown(d), spellID = d.ids[KNOWN[d.en]], iconID = 136000 } end
  return nil
end
function C_Spell.GetSpellName(id) local e = BYID[id]; return e and shown(e.d) or nil end
function LEARN(en, rank)
  local d = GAME[en]; if not d then error("no such spell in the simulation: " .. tostring(en)) end
  KNOWN[en] = rank or #d.ids
  FIRE("SPELLS_CHANGED")
end
function FORGET(en) KNOWN[en] = nil; FIRE("SPELLS_CHANGED") end
function LEARNALL() for en, d in pairs(GAME) do KNOWN[en] = #d.ids end; FIRE("SPELLS_CHANGED") end
function KNOWNNAMES() local t = {}; for en in pairs(KNOWN) do t[#t + 1] = en end; table.sort(t); return t end

---------------------------------------------------------------- the macros
MAX_CHARACTER_MACROS, MAX_ACCOUNT_MACROS = 18, 120
MACROS = {}
EDITS, COMBAT_EDITS, CREATES, MACRO_EVENTS = 0, 0, 0, true
CURSOR = nil
local function counts() local a, c = 0, 0; for _, m in ipairs(MACROS) do if m.perChar then c = c + 1 else a = a + 1 end end return a, c end
function GetMacroIndexByName(n) for i, m in ipairs(MACROS) do if m.name == n then return i end end return 0 end
function GetNumMacros() return counts() end
function GetMacroInfo(i) local m = MACROS[i]; if m then return m.name, m.icon or "INV_Misc_QuestionMark", m.body end end
function GetMacroBody(i) local m = MACROS[i]; return m and m.body end
function CreateMacro(n, icon, body, perChar)
  if FAIL_CREATE then error(FAIL_CREATE) end
  if IN_COMBAT then COMBAT_EDITS = COMBAT_EDITS + 1; error("CreateMacro: not in combat") end
  if type(n) ~= "string" or #n == 0 or #n > 16 then error("macro name too long or empty") end
  if type(body) ~= "string" or #body > 255 then error("macro too long") end
  if type(icon) ~= "string" and type(icon) ~= "number" then error("bad icon") end
  local a, c = counts()
  if perChar and c >= MAX_CHARACTER_MACROS then error("no free macro slot") end
  if not perChar and a >= MAX_ACCOUNT_MACROS then error("no free macro slot") end
  MACROS[#MACROS + 1] = { name = n, body = body, perChar = perChar and true or false, icon = icon }
  EDITS = EDITS + 1; CREATES = CREATES + 1
  if MACRO_EVENTS then FIRE("UPDATE_MACROS") end
  return #MACROS
end
function EditMacro(i, n, icon, body)
  if FAIL_EDIT then error(FAIL_EDIT) end
  if IN_COMBAT then COMBAT_EDITS = COMBAT_EDITS + 1; error("EditMacro: not in combat") end
  local m = MACROS[i]
  if not m then error("no such macro") end
  if body ~= nil then
    if type(body) ~= "string" or #body > 255 then error("macro too long") end
    m.body = body
  end
  if n ~= nil then
    if type(n) ~= "string" or #n == 0 or #n > 16 then error("macro name too long or empty") end
    m.name = n
  end
  if icon ~= nil then m.icon = icon end
  EDITS = EDITS + 1
  if MACRO_EVENTS then FIRE("UPDATE_MACROS") end
end
function PickupMacro(i) if FAIL_PICKUP then error(FAIL_PICKUP) end if not MACROS[i] then error("no such macro") end CURSOR = { kind = "macro", index = i, name = MACROS[i].name } end
function USERMACRO(n, body, perChar) MACROS[#MACROS + 1] = { name = n, body = body, perChar = perChar ~= false, icon = "INV_Misc_QuestionMark" }; if MACRO_EVENTS then FIRE("UPDATE_MACROS") end end
function USEREDIT(n, body) local i = GetMacroIndexByName(n); MACROS[i].body = body; if MACRO_EVENTS then FIRE("UPDATE_MACROS") end end
function DELETEMACRO(n) local i = GetMacroIndexByName(n); if i > 0 then table.remove(MACROS, i); if MACRO_EVENTS then FIRE("UPDATE_MACROS") end end end
function MACROTEXT(n) local i = GetMacroIndexByName(n); return i > 0 and MACROS[i].body or nil end
function MACRONAMES() local t = {}; for _, m in ipairs(MACROS) do t[#t + 1] = m.name end return t end

---------------------------------------------------------------- units and keys
UNITS = { player = { friendly = true, name = "me" } }
function ENEMY(n) return { hostile = true, name = n or "enemy" } end
function FRIEND(n) return { friendly = true, name = n or "friend" } end
function DEAD(u) u.dead = true; return u end
function RESET()                                                    -- a quiet world: nothing on cooldown, no auras, no units but yourself, no keys held
  COOLDOWNS, AURAS, CASTING, NEAREST, JUDGEMENT_GCD = {}, {}, false, nil, false
  UNITS = { player = { friendly = true, name = "me" } }
  MODS = { shift = false, ctrl = false, alt = false }
  BADLINES = {}
end
function SETUNIT(token, rec) UNITS[token] = rec end
MODS = { shift = false, ctrl = false, alt = false }
function MOD(...) MODS = { shift = false, ctrl = false, alt = false }; for _, m in ipairs({ ... }) do MODS[m] = true end end
COOLDOWNS, AURAS, CASTING, NEAREST = {}, {}, false, nil
function COOLDOWN(en, on) COOLDOWNS[en] = on and true or nil end
function AURA(name, on) AURAS[name] = on and true or nil end
BADLINES = {}

---------------------------------------------------------------- the macro rules
local function trim(s) return (s:gsub("^%s+", ""):gsub("%s+$", "")) end
local KNOWN_CONDITIONS = { harm = 1, help = 1, dead = 1, nodead = 1, noharm = 1, nohelp = 1, exists = 1, noexists = 1, combat = 1, nocombat = 1 }

-- does one bracket group hold? answers true/false, the unit token it names ("target" unless it says @unit) and whether it said @unit
local function group(text)
  local unit, explicit = "target", false
  local conds = {}
  for c in (text .. ","):gmatch("([^,]*),") do c = trim(c); if c ~= "" then conds[#conds + 1] = c end end
  for _, c in ipairs(conds) do
    local at = c:match("^@(%w+)$")
    if at then
      if at ~= "player" and at ~= "target" and at ~= "mouseover" and at ~= "focus" then error("unknown unit " .. at) end
      unit, explicit = at, true
    end
  end
  local u = UNITS[unit]
  local ok = true
  for _, c in ipairs(conds) do
    local mod = c:match("^mod:(%a+)$")
    local nomod = c:match("^nomod:(%a+)$")
    if c:match("^@") then
    elseif mod then
      if MODS[mod] == nil then error("unknown modifier " .. mod) end
      if not MODS[mod] then ok = false end
    elseif nomod then
      if MODS[nomod] == nil then error("unknown modifier " .. nomod) end
      if MODS[nomod] then ok = false end
    elseif KNOWN_CONDITIONS[c] then
      if c == "harm" then if not (u and u.hostile) then ok = false end
      elseif c == "help" then if not (u and u.friendly) then ok = false end
      elseif c == "noharm" then if u and u.hostile then ok = false end
      elseif c == "nohelp" then if u and u.friendly then ok = false end
      elseif c == "dead" then if not (u and u.dead) then ok = false end
      elseif c == "nodead" then if u and u.dead then ok = false end
      elseif c == "exists" then if not u then ok = false end
      elseif c == "noexists" then if u then ok = false end
      elseif c == "combat" then if not IN_COMBAT then ok = false end
      elseif c == "nocombat" then if IN_COMBAT then ok = false end end
    else error("unknown condition '" .. c .. "'") end
  end
  return ok, unit, explicit
end

-- "[a][b] text; [c] other; last" -> the text of the first option that holds, the unit it names, and whether it named one with @unit
local function choose(rest)
  rest = trim(rest)
  for opt in (rest .. ";"):gmatch("([^;]*);") do
    opt = trim(opt)
    local groups, pos = {}, 1
    while true do
      local s, e, inner = opt:find("^%[([^%]]*)%]%s*", pos)
      if not s then break end
      groups[#groups + 1] = inner; pos = e + 1
    end
    local text = trim(opt:sub(pos))
    if #groups == 0 then return text, "target", false end
    for _, g in ipairs(groups) do
      local ok, unit, explicit = group(g)
      if ok then return text, unit, explicit end
    end
  end
  return nil
end
-- a command that has only conditions ("/stopcasting [nomod:ctrl]"): do they hold?
local function holds(rest) return trim(rest) == "" or choose(trim(rest) .. " x") ~= nil end

local function validate(en, unitToken, explicit)
  local d = GAME[en]
  local u = UNITS[unitToken]
  if not KNOWN[en] then return false, "not learned" end
  if COOLDOWNS[en] then return false, "on cooldown" end
  local need = d.need
  if need == "harm" then if not (u and u.hostile and not u.dead) then return false, "needs an enemy" end
  elseif need == "help" then
    if not (u and u.friendly and not u.dead) then
      if not explicit and unitToken == "target" then return true, "self" end          -- (the game casts a helpful spell on you when the target does not fit)
      return false, "needs a friend"
    end
  elseif need == "any" then if not (u and not u.dead) then return false, "needs a target" end end
  return true
end

function RUNBODY(text)
  local acts = {}
  local gcd = false
  local function add(a) acts[#acts + 1] = a end
  for line in (text .. "\n"):gmatch("(.-)\n") do
    line = trim(line)
    if line ~= "" and line:sub(1, 1) ~= "#" then
      local cmd, rest = line:match("^/(%a+)%s*(.*)$")
      if not cmd then BADLINES[#BADLINES + 1] = line; error("a line of a macro must be a slash command or a # line: " .. line) end
      local good, err = pcall(function()
        if cmd == "cast" then
          local spell, unit, explicit = choose(rest)
          if spell and spell ~= "" then
            spell = trim((spell:gsub("%(Rank %d+%)", "")))
            local en
            for k, d in pairs(GAME) do if shown(d) == spell then en = k end end
            if not en then add({ kind = "cast", spell = spell, unit = unit, ok = false, why = "unknown spell" })
            else
              local ok, why = validate(en, unit, explicit)
              local target = unit
              if ok and why == "self" then target = "player" end
              local takesGcd = GAME[en].gcd or (en == "Judgement" and JUDGEMENT_GCD)
              if ok and takesGcd and gcd then ok, why = false, "global cooldown" end
              if ok and takesGcd then gcd = true end
              add({ kind = "cast", spell = spell, en = en, unit = target, ok = ok, why = (not ok) and why or nil })
            end
          end
        elseif cmd == "startattack" then
          if holds(rest) then
            local u = UNITS.target
            if u and u.hostile and not u.dead then add({ kind = "startattack", unit = "target" }) end
          end
        elseif cmd == "targetenemy" then
          if holds(rest) and NEAREST then UNITS.target = NEAREST; add({ kind = "targetenemy", unit = "target" }) end
        elseif cmd == "stopcasting" then
          if holds(rest) then CASTING = false; add({ kind = "stopcasting" }) end
        elseif cmd == "cancelaura" then
          local conds = rest:match("^(%b[])") or ""
          local name = trim((rest:gsub("^%b[]%s*", "")))
          if holds(conds) then
            local had = AURAS[name] and true or false
            AURAS[name] = nil
            add({ kind = "cancelaura", name = name, had = had })
          end
        else
          error("unknown command /" .. cmd)
        end
      end)
      if not good then BADLINES[#BADLINES + 1] = line .. "  <- " .. tostring(err); error(err, 0) end
    end
  end
  return acts
end
-- the macro of the game with this name, pressed
function PRESS(name)
  local i = GetMacroIndexByName(name)
  if i == 0 then return nil end
  return RUNBODY(MACROS[i].body)
end
-- "Judgement@target,Holy Strike@target!global cooldown"
function SPELLED(acts)
  local out = {}
  for _, a in ipairs(acts or {}) do
    if a.kind == "cast" then out[#out + 1] = a.spell .. "@" .. a.unit .. (a.ok and "" or ("!" .. tostring(a.why)))
    elseif a.kind == "cancelaura" then out[#out + 1] = "cancel " .. a.name .. (a.had and "" or "?")
    else out[#out + 1] = a.kind end
  end
  return table.concat(out, ",")
end
function PRESSED(name, ...) if select("#", ...) > 0 then MOD(...) end local a = PRESS(name); if a == nil then return "<missing>" end return SPELLED(a) end
function BODYPRESSED(body, ...) if select("#", ...) > 0 then MOD(...) end return SPELLED(RUNBODY(body)) end
function SLASH(msg) SlashCmdList.PALADINMACROS(msg) end
'''


def build(style='miami', saved='nil', klass='PALADIN', known=(), login=True, load=True, db='', world_extra=''):
    sim = sw_sim.build(style, db)
    sim.run("CLASSFILE = '%s'; CLASSNAME = '%s'" % (klass, klass.capitalize()))
    sim.run(WORLD)
    if world_extra:
        sim.run(world_extra)
    sim.run("PaladinMacrosDB = %s" % saved)
    sim.run("PM_N0 = #ALL")
    sim.run("NILREADS = {}; setmetatable(_G, { __index = function(t, k) NILREADS[k] = (NILREADS[k] or 0) + 1 end })")      # which unknown globals does the addon read?
    for k in known:
        sim.run("KNOWN[%r] = #GAME[%r].ids" % (k, k))
    if load:
        sim.load(ROOT + '/PaladinMacros/PaladinMacros.lua')
        if login:
            sim.run("FIRE('PLAYER_LOGIN'); TICK()")
    return sim


def val(sim, expr):
    return tolua(sim.run("return " + expr))
