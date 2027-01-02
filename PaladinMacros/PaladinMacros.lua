-- PaladinMacros: macros for the main attack skills of a paladin, and a few helper macros that are easy to miss.
--
-- The addon does not play the game for you. It writes plain macros (the game keeps them, they work without the addon) that put two or
-- three things on one key, and puts the spell names of YOUR game into them. Each macro is a "recipe" (see RECIPES below): the spells it
-- needs, and a function that writes its lines for the spells you know. A macro is only made when you know its spells.
--
--   * Tick the macros you want on the page of the suite (or /pmac), press "Make the ticked macros", then drag them from /macro onto your
--     action bar (the page can also pick one up for you: /pmac pick NAME).
--   * A character has room for 18 macros of its own, and a macro holds 255 characters at most. The addon counts the free slots and
--     tells you, and it writes a shorter form of a macro (a dead friend is not skipped, no self cast, no unit under the mouse) when the long
--     one does not fit.
--   * It never touches a macro that you made or changed. The macros it writes are remembered (the text, in the saved variables of this
--     character); a macro with the same text is "ours" and is written again when something changes (you learn a spell, you change an
--     option) while you are not in combat. Changed by you: left alone. A macro cannot be made or changed in combat: that waits.
--   * Nothing is ever deleted.
--
-- What the macros rely on in WoW Forever (from the game's own class notes and from guides; not tested in the live game):
--   * Judgement does not use up your seal. A seal lasts about 30 seconds and is put up again when it is gone.
--   * Holy Strike (an attack with the weapon, Holy damage), Seal of Fury (its Judgement is the taunt, within 10 yards) and Swift Judgement.
--   * A macro that names a spell without a rank casts the highest rank you know.
--   * Judgement and the swap of a seal can follow each other on one press (Judgement is not held up by the global cooldown in the
--     guides). If your game does not do that, the second half of such a macro simply waits for the next press.
--   * Mouseover macros act on the unit under the mouse only. WoW Forever lets you switch them off in its settings; then use the
--     option "the unit under the mouse first" on the page (or /pmac hover off).
--
-- Settings are saved for each character (PaladinMacrosDB): the ticks, five options and the text of the macros the addon wrote. No name.

local _, class = UnitClass("player")
if class ~= "PALADIN" then return end                         -- paladins only: not listed in Addon Suite 3000 for other classes

local PREFIX = "|cfff58cbaPaladin Macros|r: "
local function say(m) print(PREFIX .. tostring(m)) end

local MACRO_MAX = 255                                          -- the game's limit for the text of one macro
local ICON = "INV_MISC_QUESTIONMARK"                           -- (the #showtooltip line puts the icon of the spell on the bar)

PaladinMacros = PaladinMacros or {}
local M = PaladinMacros

---------------------------------------------------------------- settings
local DEFAULTS = { enabled = true, attack = true, hover = true, focus = true, stop = true, nearest = false }
M.DEFAULTS = DEFAULTS
local OPTIONS = { "attack", "hover", "focus", "stop", "nearest" }

local function DB()
  if type(PaladinMacrosDB) ~= "table" then PaladinMacrosDB = {} end
  return PaladinMacrosDB
end
local function Opt(k)
  local v = DB()[k]
  if v == nil then return DEFAULTS[k] end
  return v and true or false
end
local function Enabled() return Opt("enabled") end
M.Opt = Opt

---------------------------------------------------------------- helpers
local function IsSecret(v) return issecretvalue ~= nil and issecretvalue(v) and true or false end
local function Str(v) if v ~= nil and not IsSecret(v) and type(v) == "string" and v ~= "" then return v end end
local function Call(f, ...)
  if type(f) ~= "function" then return end
  local ok, a = pcall(f, ...)
  if ok then return a end
end
local function InCombat() return (InCombatLockdown and InCombatLockdown()) and true or false end

local function Norm(s)                                         -- the text of a macro, compared without the endings the game may change
  local t = tostring(s or "")
  t = t:gsub("\r", ""); t = t:gsub("[ \t]+\n", "\n"); t = t:gsub("%s+$", "")
  return t
end

local function MacroBody(idx)
  if GetMacroBody then return Call(GetMacroBody, idx) end
  if GetMacroInfo then local ok, _, _, body = pcall(GetMacroInfo, idx); if ok then return body end end
end

---------------------------------------------------------------- the spells
-- names: the English spell names (the first is the one shown); ids: every rank of Classic (a client may list only one of them).
-- The name that goes into a macro is the one your game uses: asked by the English name (the game answers for a spell you know),
-- or by the id of the rank you know (any language). Spells that are new in WoW Forever have no ids: they are found by name.
local SEAL_R = { 20154, 21084, 20287, 20288, 20289, 20290, 20291, 20292, 20293, 27155 }
local SPELLS = {
  judgement    = { names = { "Judgement", "Judgment" },             ids = { 20271 } },
  holystrike   = { names = { "Holy Strike" },                       ids = {} },
  swift        = { names = { "Swift Judgement", "Swift Judgment" }, ids = {} },
  wrath        = { names = { "Hammer of Wrath" },                   ids = { 24275, 24274, 24239, 27180 } },
  hotr         = { names = { "Hammer of the Righteous" },           ids = {} },
  consecration = { names = { "Consecration" },                      ids = { 26573, 20116, 20922, 20923, 20924, 27173 } },
  exorcism     = { names = { "Exorcism" },                          ids = { 879, 5614, 5615, 10312, 10313, 10314, 27138 } },
  holyshield   = { names = { "Holy Shield" },                       ids = { 20925, 20927, 20928, 27179 } },
  bulwark      = { names = { "Templar's Bulwark" },                 ids = {} },
  rfury        = { names = { "Righteous Fury" },                    ids = { 25780 } },
  s_righteous  = { names = { "Seal of Righteousness" },             ids = SEAL_R },
  s_command    = { names = { "Seal of Command" },                   ids = { 20375, 20915, 20918, 20919, 20920, 27170 } },
  s_crusader   = { names = { "Seal of the Crusader" },              ids = { 21082, 20162, 20305, 20306, 20307, 20308, 27158 } },
  s_light      = { names = { "Seal of Light" },                     ids = { 20165, 20347, 20348, 20349, 27160 } },
  s_wisdom     = { names = { "Seal of Wisdom" },                    ids = { 20166, 20356, 20357, 27166 } },
  s_justice    = { names = { "Seal of Justice" },                   ids = { 20164, 31895 } },
  s_fury       = { names = { "Seal of Fury" },                      ids = { 1311649, 1311656 } },
  dshield      = { names = { "Divine Shield" },                     ids = { 642, 1020 } },
  dprot        = { names = { "Divine Protection" },                 ids = { 498, 5573 } },
  bop          = { names = { "Blessing of Protection" },            ids = { 1022, 5599, 10278 } },
  freedom      = { names = { "Blessing of Freedom" },               ids = { 1044 } },
  sacrifice    = { names = { "Blessing of Sacrifice" },             ids = { 6940, 20729, 27147, 27148 } },
  loh          = { names = { "Lay on Hands" },                      ids = { 633, 2800, 10310, 27154 } },
  cleanse      = { names = { "Cleanse" },                           ids = { 4987 } },
  purify       = { names = { "Purify" },                            ids = { 1152 } },
  flash        = { names = { "Flash of Light" },                    ids = { 19750, 19939, 19940, 19941, 19942, 19943, 27137 } },
  holylight    = { names = { "Holy Light" },                        ids = { 635, 639, 647, 1026, 1042, 3472, 10328, 10329, 25292, 27135, 27136 } },
  holyshock    = { names = { "Holy Shock" },                        ids = { 20473, 20929, 20930, 27174, 33072 } },
  vigil        = { names = { "Light's Vigil" },                     ids = {} },
  favor        = { names = { "Divine Favor" },                      ids = { 20216 } },
  b_kings      = { names = { "Blessing of Kings" },                 ids = { 20217 } },
  b_might      = { names = { "Blessing of Might" },                 ids = { 19740, 19834, 19835, 19836, 19837, 19838, 25291, 27140 } },
  b_wisdom     = { names = { "Blessing of Wisdom" },                ids = { 19742, 19850, 19852, 19853, 19854, 25290, 27142 } },
  hoj          = { names = { "Hammer of Justice" },                 ids = { 853, 5588, 5589, 10308 } },
  repentance   = { names = { "Repentance" },                        ids = { 20066 } },
  turn         = { names = { "Turn Undead" },                       ids = { 2878, 5627, 10326 } },
}
M.SPELLS = SPELLS

local function KnownId(id)
  if IsPlayerSpell then local r = Call(IsPlayerSpell, id); if r and not IsSecret(r) then return true end end
  if C_SpellBook and C_SpellBook.IsSpellKnown then local r = Call(C_SpellBook.IsSpellKnown, id); if r and not IsSecret(r) then return true end end
  if IsSpellKnown then local r = Call(IsSpellKnown, id); if r and not IsSecret(r) then return true end end
  return false
end

local function NameOfId(id)
  local n = Str(Call(C_Spell and C_Spell.GetSpellName, id))
  if n then return n end
  local info = Call(C_Spell and C_Spell.GetSpellInfo, id)
  if type(info) == "table" then n = Str(info.name); if n then return n end end
  return Str(Call(_G.GetSpellInfo, id))
end

local S = { cache = {}, state = {}, pending = false, queued = false, errors = {} }

-- the name your game uses for the spell when you know it, or nil
local function Resolve(def)
  for _, en in ipairs(def.names) do
    local info = Call(C_Spell and C_Spell.GetSpellInfo, en)
    if type(info) == "table" and Str(info.name) and type(info.spellID) == "number" and not IsSecret(info.spellID) and KnownId(info.spellID) then
      return info.name
    end
  end
  for i = #def.ids, 1, -1 do
    if KnownId(def.ids[i]) then return NameOfId(def.ids[i]) or def.names[1] end
  end
  return nil
end

local function Name(key)
  local c = S.cache[key]
  if c == nil then
    local def = SPELLS[key]
    c = def and Resolve(def) or false
    S.cache[key] = c
  end
  return c or nil
end
M.Name = Name

---------------------------------------------------------------- the pieces of a macro
-- the conditions in front of a spell. "[@mouseover,harm,nodead][harm,nodead]": the enemy under the mouse if there is one, else your
-- target if it is a living enemy ("[]" would take the target whatever it is).
local function Mouse(c, kind)
  local k = (kind == "help" and not c.nodead) and kind or (kind .. ",nodead")     -- (a friend who is dead is skipped, unless the macro is too long for that)
  return c.mouse and ("[@mouseover," .. k .. "][" .. k .. "]") or ("[" .. k .. "]")
end
local function FriendSelf(c) return Mouse(c, "help") .. (c.self and "[@player]" or "") end
local function Focus(c) return c.focus and "[@focus,harm,nodead][harm,nodead]" or "[harm,nodead]" end
-- the same groups with one more condition in every one: With("mod:ctrl", "[@a,b][b]") -> "[mod:ctrl,@a,b][mod:ctrl,b]"
local function With(cond, groups) return (groups:gsub("%[", "[" .. cond .. ",")) end
local function Swing(c) return c.attack and "/startattack [harm,nodead]" or nil end
local function Near(c) return c.nearest and "/targetenemy [noharm][dead]" or nil end
local function First(c, keys)                                      -- the name of the first spell of the list that you know
  for _, k in ipairs(keys) do
    local n = c.n(k)
    if n then return n end
  end
end
local function Lines(...)
  local t = {}
  for i = 1, select("#", ...) do
    local l = select(i, ...)
    if l then t[#t + 1] = l end
  end
  return t
end

-- "[mod:shift] B; [mod:ctrl] C; A" from the spells you know: the list holds { modifier or false, key } in the order of the tip; the first
-- one that you know is the plain press (so a macro never has a plain press that does nothing). groups: the targets (see above) or nil.
local function Ladder(c, list, groups)
  local have = {}
  for _, e in ipairs(list) do
    local n = c.n(e[2])
    if n then have[#have + 1] = { mod = e[1], name = n } end
  end
  if #have == 0 then return nil end
  have[1].mod = false
  local parts, plain = {}, nil
  for _, e in ipairs(have) do
    if e.mod then parts[#parts + 1] = (groups and (With("mod:" .. e.mod, groups) .. " ") or ("[mod:" .. e.mod .. "] ")) .. e.name
    else plain = e end
  end
  parts[#parts + 1] = (groups and (groups .. " ") or "") .. plain.name
  return table.concat(parts, "; "), plain.name
end

---------------------------------------------------------------- the recipes
-- macro: the name in /macro (16 characters at most). group: the block on the page. default: ticked at first. label: what it does, in a few words.
-- need: spells you must know. any: at least one of these. build(c): the lines of the macro (c: see Context), or nil.
-- tip: what a press does, for the tooltip of the tick box.
local RECIPES = {
  ---------------------------------------------------------------- attack
  { macro = "PalJudgeStrike", group = "attack", default = true, label = "Judgement, then Holy Strike", need = { "judgement" },
    tip = "Your two main attacks on one key: Judgement first (it does not use up your seal in WoW Forever), then Holy Strike once you have learned it. Starts your auto attack. A seal lasts about 30 seconds: put it up again when it is gone.",
    build = function(c)
      local j, hs = c.n("judgement"), c.n("holystrike")
      return Lines("#showtooltip " .. (hs or j), Near(c), Swing(c), "/cast [harm,nodead] " .. j, hs and ("/cast [harm,nodead] " .. hs))
    end },
  { macro = "PalHStrike", group = "attack", label = "Holy Strike on its own", need = { "holystrike" },
    tip = "Holy Strike with your auto attack, on a key of its own. For a tank, whose Judgement is the taunt (Seal of Fury) and belongs on another key. With the spell Hammer of the Righteous learned, Ctrl casts that one instead: it shares the cooldown and hits up to three enemies near you.",
    build = function(c)
      local hs, hr = c.n("holystrike"), c.n("hotr")
      local head = hr and ("#showtooltip [mod:ctrl] " .. hr .. "; " .. hs) or ("#showtooltip " .. hs)
      local cast = hr and ("/cast [mod:ctrl,harm,nodead] " .. hr .. "; [harm,nodead] " .. hs) or ("/cast [harm,nodead] " .. hs)
      return Lines(head, Near(c), Swing(c), cast)
    end },
  { macro = "PalExecute", group = "attack", default = true, label = "Judgement, then Hammer of Wrath", need = { "judgement", "wrath" },
    tip = "Judgement, then Hammer of Wrath on the same press. Hammer of Wrath only works on an enemy below 20% health: until then the key is just Judgement, and the icon on your bar (Hammer of Wrath) lights up when the enemy is in reach of it.",
    build = function(c)
      return Lines("#showtooltip " .. c.n("wrath"), Swing(c), "/cast [harm,nodead] " .. c.n("judgement"), "/cast [harm,nodead] " .. c.n("wrath"))
    end },
  { macro = "PalConsecrate", group = "attack", label = "Consecration, start swinging", need = { "consecration" },
    tip = "Consecration under you, and your auto attack starts on your target. Handy as the first button of a pull.",
    build = function(c) return Lines("#showtooltip " .. c.n("consecration"), Swing(c), "/cast " .. c.n("consecration")) end },
  { macro = "PalExorcism", group = "attack", label = "Judgement, then Exorcism", need = { "exorcism" },
    tip = "Judgement (if you have learned it), then Exorcism. Exorcism only works on undead and demons: on anything else only the Judgement happens.",
    build = function(c)
      local j = c.n("judgement")
      return Lines("#showtooltip " .. c.n("exorcism"), Swing(c), j and ("/cast [harm,nodead] " .. j), "/cast [harm,nodead] " .. c.n("exorcism"))
    end },
  { macro = "PalShieldJudge", group = "attack", label = "Holy Shield, Judgement (tank)", need = { "holyshield" },
    tip = "Holy Shield, and Judgement at your target in the same press. With Seal of Fury up that Judgement is the taunt. Holy Shield needs a shield in your off hand.",
    build = function(c)
      local j = c.n("judgement")
      return Lines("#showtooltip " .. c.n("holyshield"), j and ("/cast [harm,nodead] " .. j), "/cast " .. c.n("holyshield"))
    end },
  { macro = "PalTwist", group = "attack", label = "Seal twist: Command, Righteousness", need = { "judgement", "s_command", "s_righteous" },
    tip = "A seal swap for Retribution. A press judges, then puts up Seal of Command; with Ctrl it puts up Seal of Righteousness instead. Press one, then the other, to swap seals between swings (a guide says the talent Unsealed Wrath rewards that).",
    build = function(c)
      local cmd, rig = c.n("s_command"), c.n("s_righteous")
      return Lines("#showtooltip [mod:ctrl] " .. rig .. "; " .. cmd, Swing(c), "/cast [harm,nodead] " .. c.n("judgement"), "/cast [mod:ctrl] " .. rig .. "; " .. cmd)
    end },
  { macro = "PalJudgeSeal", group = "attack", label = "Judgement (Shift: seal again)", need = { "judgement" }, any = { "s_command", "s_righteous", "s_fury" },
    tip = "One key for the level-up routine. A press judges your target and starts your auto attack. With Shift it puts your seal up again (Seal of Command if you have it, else Righteousness, else Fury). Judgement keeps the seal, so that is needed about every 30 seconds.",
    build = function(c)
      local seal = First(c, { "s_command", "s_righteous", "s_fury" })
      local j = c.n("judgement")
      return Lines("#showtooltip [mod:shift] " .. seal .. "; " .. j, Swing(c), "/cast [mod:shift] " .. seal .. "; [harm,nodead] " .. j)
    end },

  ---------------------------------------------------------------- seals
  { macro = "PalSealDmg", group = "seals", default = true, label = "Command (Shift: Righteousness)", any = { "s_command", "s_righteous" },
    tip = "A key for your damage seal: Seal of Command (Seal of Righteousness until you have it). With Shift: Seal of Righteousness.",
    build = function(c)
      local chain = Ladder(c, { { false, "s_command" }, { "shift", "s_righteous" } })
      return Lines("#showtooltip", "/cast " .. chain)
    end },
  { macro = "PalCrusader", group = "seals", label = "Crusader, judge, Righteousness", need = { "s_crusader", "s_righteous", "judgement" },
    tip = "A press puts up Seal of the Crusader. With Ctrl it judges your target (a guide says the Crusader judgement makes it take more Holy damage) and then puts up Seal of Righteousness. Judgement keeps your seal in WoW Forever, so the swap is free.",
    build = function(c)
      local cru, rig, j = c.n("s_crusader"), c.n("s_righteous"), c.n("judgement")
      return Lines("#showtooltip [mod:ctrl] " .. j .. "; " .. cru, "/cast [mod:ctrl,harm,nodead] " .. j, "/cast [mod:ctrl] " .. rig .. "; " .. cru)
    end },
  { macro = "PalSealTank", group = "seals", label = "Fury seal (Shift: Righteousness)", need = { "s_fury" },
    tip = "A key for the tank seal: Seal of Fury, whose Judgement is the taunt. With Shift: Seal of Righteousness.",
    build = function(c)
      local chain = Ladder(c, { { false, "s_fury" }, { "shift", "s_righteous" } })
      return Lines("#showtooltip", "/cast " .. chain)
    end },
  { macro = "PalSealUtil", group = "seals", label = "Wisdom, Light and Justice seals", any = { "s_wisdom", "s_light", "s_justice" },
    tip = "A key for the seals that are not for damage: Wisdom (mana back), with Shift Light (heals you), with Ctrl Justice (an enemy that runs away cannot run). What you have not learned is left out.",
    build = function(c)
      local chain = Ladder(c, { { false, "s_wisdom" }, { "shift", "s_light" }, { "ctrl", "s_justice" } })
      return Lines("#showtooltip", "/cast " .. chain)
    end },

  ---------------------------------------------------------------- tanking
  { macro = "PalTaunt", group = "tank", label = "Judgement taunt at the mouse", need = { "judgement" },
    tip = "Judgement at the enemy under your mouse, else at your target. With Seal of Fury up your Judgement is the taunt (within 10 yards). Holding Ctrl adds Swift Judgement (a Protection spell with its own cooldown) at the same enemy, for when Judgement is on cooldown.",
    build = function(c)
      local sj = c.n("swift")
      return Lines("#showtooltip " .. c.n("judgement"), sj and ("/cast " .. With("mod:ctrl", Mouse(c, "harm")) .. " " .. sj),
                   "/cast " .. Mouse(c, "harm") .. " " .. c.n("judgement"))
    end },
  { macro = "PalRFury", group = "tank", label = "Righteous Fury on (Ctrl: off)", need = { "rfury" },
    tip = "Righteous Fury on. With Ctrl it comes off again (when you want less threat, for example as a healer in a group with a tank).",
    build = function(c)
      local r = c.n("rfury")
      return Lines("#showtooltip " .. r, "/cancelaura [mod:ctrl] " .. r, "/cast [nomod:ctrl] " .. r)
    end },

  ---------------------------------------------------------------- defence
  { macro = "PalBubble", group = "defence", default = true, label = "Divine Shield (Ctrl: cancel)", any = { "dshield", "dprot" },
    tip = "Your bubble on one key, even in the middle of a cast (the option below says so). Ctrl cancels the bubble again (Divine Shield, Divine Protection or Blessing of Protection) once you are safe. Until you have Divine Shield it uses Divine Protection. Forbearance: you cannot bubble again for a while.",
    build = function(c)
      local ds, dp, bop = c.n("dshield"), c.n("dprot"), c.n("bop")
      local main = ds or dp
      return Lines("#showtooltip " .. main, ds and ("/cancelaura [mod:ctrl] " .. ds), dp and ("/cancelaura [mod:ctrl] " .. dp),
                   (bop and not c.lean) and ("/cancelaura [mod:ctrl] " .. bop), c.stop and "/stopcasting [nomod:ctrl]", "/cast [nomod:ctrl] " .. main)
    end },
  { macro = "PalBulwark", group = "defence", label = "Templar's Bulwark", need = { "bulwark" },
    tip = "Templar's Bulwark (a Protection spell) on one key, even in the middle of a cast. You cannot cast it while Forbearance is on you.",
    build = function(c) return Lines("#showtooltip " .. c.n("bulwark"), c.stop and "/stopcasting", "/cast " .. c.n("bulwark")) end },
  { macro = "PalLayHands", group = "defence", label = "Lay on Hands (Shift: you)", need = { "loh" },
    tip = "Lay on Hands on the friend under your mouse, else your friendly target. With Shift: on yourself. With no friend and no Shift nothing happens at all (your cast is not cut short either), so one press by mistake does not waste it. Cuts your cast short first when it has someone to go to (the option below).",
    build = function(c)
      local l = c.n("loh")
      local friend = Mouse(c, "help")
      return Lines("#showtooltip " .. l, c.stop and ("/stopcasting [mod:shift]" .. friend), "/cast [mod:shift,@player] " .. l .. "; " .. friend .. " " .. l)
    end },
  { macro = "PalBoP", group = "defence", label = "Blessing of Protection at the mouse", need = { "bop" },
    tip = "Blessing of Protection on the friend under your mouse, else your friendly target (it cannot be cast on yourself). Frees a friend from a stun or a hold, and makes a party member take no physical damage for a few seconds.",
    build = function(c) local b = c.n("bop"); return Lines("#showtooltip " .. b, "/cast " .. Mouse(c, "help") .. " " .. b) end },
  { macro = "PalFreedom", group = "defence", label = "Blessing of Freedom (Shift: you)", need = { "freedom" },
    tip = "Blessing of Freedom on the friend under your mouse, else your friendly target, else yourself. With Shift: on yourself. Frees from roots and slows.",
    build = function(c)
      local f = c.n("freedom")
      return Lines("#showtooltip " .. f, "/cast [mod:shift,@player] " .. f .. "; " .. FriendSelf(c) .. " " .. f)
    end },
  { macro = "PalSacrifice", group = "defence", label = "Blessing of Sacrifice at the mouse", need = { "sacrifice" },
    tip = "Blessing of Sacrifice on the friend under your mouse, else your friendly target: put it on the one who takes the hits.",
    build = function(c) local b = c.n("sacrifice"); return Lines("#showtooltip " .. b, "/cast " .. Mouse(c, "help") .. " " .. b) end },

  ---------------------------------------------------------------- healing and support
  { macro = "PalCleanse", group = "heal", label = "Cleanse or Purify at the mouse", any = { "cleanse", "purify" },
    tip = "Cleanse (Purify until you have learned Cleanse) on the friend under your mouse, else your friendly target, else yourself. With Shift: on yourself.",
    build = function(c)
      local n = First(c, { "cleanse", "purify" })
      return Lines("#showtooltip " .. n, "/cast [mod:shift,@player] " .. n .. "; " .. FriendSelf(c) .. " " .. n)
    end },
  { macro = "PalHeal", group = "heal", label = "Flash of Light (Ctrl: Holy Light)", any = { "flash", "holylight" },
    tip = "Flash of Light on the friend under your mouse, else your friendly target, else yourself. With Ctrl: Holy Light. With an enemy targeted the heal still goes to a friend, and your enemy target stays selected.",
    build = function(c)
      local chain = Ladder(c, { { false, "flash" }, { "ctrl", "holylight" } }, FriendSelf(c))
      return Lines("#showtooltip", "/cast " .. chain)
    end },
  { macro = "PalHolyShock", group = "heal", label = "Holy Shock: friend or enemy", need = { "holyshock" },
    tip = "Holy Shock at the friend under your mouse, else your friendly target, else your enemy target. With Alt: on yourself.",
    build = function(c)
      local h = c.n("holyshock")
      return Lines("#showtooltip " .. h, "/cast [mod:alt,@player]" .. Mouse(c, "help") .. "[harm,nodead] " .. h)
    end },
  { macro = "PalVigil", group = "heal", label = "Light's Vigil at the mouse", need = { "vigil" },
    tip = "Light's Vigil (a Holy spell) on the friend under your mouse, else your friendly target. The next heal on that player has no cooldown and heals the players near them; only one Vigil per paladin.",
    build = function(c) local v = c.n("vigil"); return Lines("#showtooltip " .. v, "/cast " .. Mouse(c, "help") .. " " .. v) end },
  { macro = "PalFavorHeal", group = "heal", label = "Divine Favor, then Holy Light", need = { "favor", "holylight" },
    tip = "Divine Favor (the next heal is a sure critical hit), then Holy Light on the friend under your mouse, else your friendly target, else yourself. If Divine Favor is not ready the heal is still cast.",
    build = function(c)
      local h = c.n("holylight")
      return Lines("#showtooltip " .. h, "/cast " .. c.n("favor"), "/cast " .. FriendSelf(c) .. " " .. h)
    end },
  { macro = "PalBlessing", group = "heal", label = "Kings (Shift: Might, Ctrl: Wisdom)", any = { "b_kings", "b_might", "b_wisdom" },
    tip = "A blessing on the friend under your mouse, else your friendly target, else yourself: Kings, with Shift Might, with Ctrl Wisdom. What you have not learned is left out (the first one you know is then the plain press). A blessing lasts one hour.",
    build = function(c)
      local chain = Ladder(c, { { false, "b_kings" }, { "shift", "b_might" }, { "ctrl", "b_wisdom" } }, FriendSelf(c))
      return Lines("#showtooltip", "/cast " .. chain)
    end },

  ---------------------------------------------------------------- stuns and crowd control
  { macro = "PalHoJ", group = "control", label = "Hammer of Justice on your focus", need = { "hoj" },
    tip = "Hammer of Justice on your focus if you have set one (/focus on the healer or caster before the pull), else your target. A paladin has no interrupt: this stun is the answer to a big heal or cast. Cuts your own cast short first when there is an enemy to stun (the option below). A guide says Judgement with Seal of Command does double damage to a stunned enemy.",
    build = function(c)
      local h = c.n("hoj")
      return Lines("#showtooltip " .. h, c.stop and ("/stopcasting " .. Focus(c)), "/cast " .. Focus(c) .. " " .. h)
    end },
  { macro = "PalRepent", group = "control", label = "Repentance on your focus", need = { "repentance" },
    tip = "Repentance (a Retribution talent) on your focus if you have set one, else your target. Only works on humanoids, and any damage breaks it.",
    build = function(c) local r = c.n("repentance"); return Lines("#showtooltip " .. r, "/cast " .. Focus(c) .. " " .. r) end },
  { macro = "PalTurnUndead", group = "control", label = "Turn Undead on your focus", need = { "turn" },
    tip = "Turn Undead on your focus if you have set one, else your target. Any damage breaks it.",
    build = function(c) local t = c.n("turn"); return Lines("#showtooltip " .. t, "/cast " .. Focus(c) .. " " .. t) end },
}
M.RECIPES = RECIPES

local GROUPS = {
  { key = "attack",  title = "Attack" },
  { key = "seals",   title = "Seals" },
  { key = "tank",    title = "Tanking" },
  { key = "defence", title = "Defence" },
  { key = "heal",    title = "Healing and support" },
  { key = "control", title = "Stuns and crowd control" },
}
M.GROUPS = GROUPS

local BY_NAME, BY_NAME_LOWER = {}, {}
for _, r in ipairs(RECIPES) do BY_NAME[r.macro] = r; BY_NAME_LOWER[r.macro:lower()] = r end

---------------------------------------------------------------- ticks
local function Wanted(r)
  local w = DB().want
  if type(w) == "table" and w[r.macro] ~= nil then return w[r.macro] and true or false end
  return r.default and true or false
end
local function SetWanted(r, v)
  local d = DB()
  if type(d.want) ~= "table" then d.want = {} end
  d.want[r.macro] = v and true or false
end
M.Wanted = Wanted

---------------------------------------------------------------- what a macro says now
-- levels, when a macro is too long: 0 = everything; 1 = a friend who is dead is not skipped ("help" instead of "help,nodead") and the
-- small extras are left out; 2 = also no "yourself" at the end (the game casts a heal on you anyway when nothing else fits);
-- 3 = also no unit under the mouse and no focus. The first level that fits in 255 characters is used.
local function Context(level)
  local c = {
    level = level, lean = level >= 1,
    attack = Opt("attack"), stop = Opt("stop"), nearest = Opt("nearest"),
    nodead = level == 0, self = level <= 1, mouse = Opt("hover") and level <= 2, focus = Opt("focus") and level <= 2,
    n = Name,
  }
  return c
end

-- the English names of the spells you still have to learn for a recipe (empty = it can be made)
local function Missing(r)
  local out = {}
  for _, k in ipairs(r.need or {}) do
    if not Name(k) then out[#out + 1] = SPELLS[k].names[1] end
  end
  if r.any then
    local got = false
    for _, k in ipairs(r.any) do if Name(k) then got = true end end
    if not got then
      local t = {}
      for _, k in ipairs(r.any) do t[#t + 1] = SPELLS[k].names[1] end
      out[#out + 1] = table.concat(t, " or ")
    end
  end
  return out
end

-- body, level (0 = the long form, 1 to 3 = a shorter form), missing, reason
local function BodyOf(r)
  local miss = Missing(r)
  if #miss > 0 then return nil, nil, miss end
  for level = 0, 3 do
    local ok, lines = pcall(r.build, Context(level))
    if ok and type(lines) == "table" and #lines > 0 then
      local body = table.concat(lines, "\n")
      if #body <= MACRO_MAX then return body, level end
    end
  end
  return nil, nil, nil, "too long for a macro"
end
M.BodyOf = function(name) local r = BY_NAME[name]; if r then return BodyOf(r) end end

---------------------------------------------------------------- the macros in the game
-- S.state[name] = { st = "ours" | "other", body, idx } for every macro of ours that exists. ours = the text the addon wrote (it is kept
-- up to date), other = anything else (made or changed by you: left alone).
local function Scan()
  S.state = {}
  if not (GetMacroIndexByName and MacroBody) then return end
  local rec = DB().macros
  if type(rec) ~= "table" then rec = {} end
  for _, r in ipairs(RECIPES) do
    local idx = Call(GetMacroIndexByName, r.macro)
    if type(idx) == "number" and idx > 0 then
      local body = MacroBody(idx)
      local st = "other"
      if type(body) == "string" and type(rec[r.macro]) == "string" and Norm(body) == Norm(rec[r.macro]) then st = "ours" end
      S.state[r.macro] = { st = st, body = type(body) == "string" and body or "", idx = idx }
    end
  end
end
M.Scan = Scan

local function Record(name, body)
  local d = DB()
  if type(d.macros) ~= "table" then d.macros = {} end
  local was = d.macros[name]
  d.macros[name] = body
  return was
end

-- what a recipe is right now: "unlearned", "ready" (can be made), "made" (ours, as it should be), "old" (ours, but says something else
-- than it should now), "yours" (a macro of that name that you made or changed)
local function Status(r)
  local body, _, miss = BodyOf(r)
  local e = S.state[r.macro]
  if e then
    if e.st == "other" then return (body and Norm(body) == Norm(e.body)) and "made" or "yours" end
    if not body then return "made" end
    return Norm(body) == Norm(e.body) and "made" or "old"
  end
  if not body then return "unlearned", miss end
  return "ready"
end

local function List(t) return table.concat(t, ", ") end

-- writes the macros of the list (a list of recipes). force: a macro of yours with the same name is written again too.
-- Answers a table with the names in made, again, same, yours, full, failed, unknown, short.
local function MakeList(list, force)
  local res = { made = {}, again = {}, same = {}, yours = {}, full = {}, failed = {}, unknown = {}, short = {}, refused = nil }
  if not Enabled() then say("switched off (type /pmac on).") res.refused = "off" return res end
  if InCombat() then say("can't create macros in combat.") res.refused = "combat" return res end
  if not (CreateMacro and EditMacro and GetMacroIndexByName and GetNumMacros) then
    say("this game has no macro functions the addon can use.") res.refused = "nogame" return res
  end
  Scan()
  local firstError
  local _, numChar = GetNumMacros()
  numChar = tonumber(numChar) or 0
  for _, r in ipairs(list) do
    local body, level, miss, why = BodyOf(r)
    if not body then
      res.unknown[#res.unknown + 1] = why and (r.macro .. " (" .. why .. ")") or (r.macro .. " (" .. List(miss) .. ")")
    else
      local e = S.state[r.macro]
      if level > 0 then res.short[#res.short + 1] = r.macro end
      if e and Norm(e.body) == Norm(body) then
        Record(r.macro, body)                                     -- (the same text as we would write: it is ours, whoever made it)
        res.same[#res.same + 1] = r.macro
      elseif e and e.st == "other" and not force then
        res.yours[#res.yours + 1] = r.macro
      elseif e then
        local was = Record(r.macro, body)                         -- (first: the game says UPDATE_MACROS while it edits)
        local ok, err = pcall(EditMacro, e.idx, r.macro, nil, body)
        if ok then res.again[#res.again + 1] = r.macro
        else DB().macros[r.macro] = was; res.failed[#res.failed + 1] = r.macro; firstError = firstError or err end
      else
        if numChar >= (MAX_CHARACTER_MACROS or 18) then
          res.full[#res.full + 1] = r.macro
        else
          local was = Record(r.macro, body)
          local ok, err = pcall(CreateMacro, r.macro, ICON, body, true)
          if ok then res.made[#res.made + 1] = r.macro; numChar = numChar + 1
          else DB().macros[r.macro] = was; res.failed[#res.failed + 1] = r.macro; firstError = firstError or err end
        end
      end
      Scan()
    end
  end
  local parts = {}
  if #res.made > 0 then parts[#parts + 1] = "made " .. List(res.made) end
  if #res.again > 0 then parts[#parts + 1] = "written again: " .. List(res.again) end
  if #res.same > 0 then parts[#parts + 1] = "already right: " .. List(res.same) end
  if #res.yours > 0 then parts[#parts + 1] = "changed by you, left alone: " .. List(res.yours) .. " (delete it in /macro, or type /pmac make NAME force)" end
  if #res.full > 0 then parts[#parts + 1] = "no free character macro slot for " .. List(res.full) .. " (18 per character: delete one in /macro)" end
  if #res.failed > 0 then parts[#parts + 1] = "the game refused " .. List(res.failed) .. (firstError and (" (" .. tostring(firstError) .. ")") or "") end
  if #parts > 0 then say(table.concat(parts, "; ") .. ".") end
  if #res.short > 0 then say("shortened to fit in " .. MACRO_MAX .. " characters (a friend who is dead is not skipped, or no unit under the mouse): " .. List(res.short) .. ".") end
  if #res.unknown > 0 then
    if #res.unknown <= 4 then say("not learned yet: " .. List(res.unknown) .. ".")
    else say(("%d macros need spells you have not learned yet (/pmac list shows which)."):format(#res.unknown)) end
  end
  if #list == 0 then say("nothing is ticked. Tick the macros you want on the page of the suite (/pmac), or type /pmac make all.") end
  if #res.made + #res.again > 0 then
    say("drag them from /macro onto your action bar, or use the button that picks one up on the page (/pmac pick NAME).")
  end
  return res
end
M.MakeList = MakeList

local function WantedList()
  local t = {}
  for _, r in ipairs(RECIPES) do if Wanted(r) then t[#t + 1] = r end end
  return t
end
local function MakeWanted() return MakeList(WantedList(), false) end

-- writes our macros again where they differ from what they should say (out of combat; S.pending says that one waits)
local function Sync()
  S.queued = false
  if not Enabled() then S.pending = false return end
  if not (EditMacro and GetMacroIndexByName and MacroBody) then S.pending = false return end
  Scan()
  local todo = {}
  for _, r in ipairs(RECIPES) do
    local e = S.state[r.macro]
    if e and e.st == "ours" then
      local want = BodyOf(r)
      if want and Norm(want) ~= Norm(e.body) then todo[#todo + 1] = { r = r, e = e, want = want } end
    end
  end
  if #todo == 0 then S.pending = false return end
  if InCombat() then S.pending = true return end
  S.pending = false
  for _, t in ipairs(todo) do
    local was = Record(t.r.macro, t.want)                         -- (first: the game says UPDATE_MACROS while it edits)
    if pcall(EditMacro, t.e.idx, t.r.macro, nil, t.want) then t.e.body = t.want
    else DB().macros[t.r.macro] = was end
  end
  Scan()
end
M.Sync = Sync

local function QueueSync()
  if S.queued then return end
  S.queued = true
  if C_Timer and C_Timer.After and pcall(C_Timer.After, 0.5, Sync) then return end
  Sync()                                                           -- (no timer in this game: at once)
end

---------------------------------------------------------------- settings that change the macros
local function SetOpt(k, v)
  DB()[k] = v and true or false
  if k ~= "enabled" then QueueSync() end
end

local function WatchEvents() end                                   -- (set below)
local function SetEnabled(on)
  on = on and true or false
  DB().enabled = on
  WatchEvents(on)
  if on then QueueSync() else S.pending = false end
end

---------------------------------------------------------------- pick a macro up
local function Pick(word)
  local r = M.Find(word)
  if not r then say(("there is no macro called '%s'. /pmac list shows them."):format(tostring(word))) return false end
  if InCombat() then say("can't pick up a macro in combat.") return false end
  Scan()
  local e = S.state[r.macro]
  if not e then say(("%s is not made yet. Tick it and press 'Make the ticked macros' (or /pmac make %s)."):format(r.macro, r.macro)) return false end
  if not PickupMacro then say("this game has no way to pick up a macro: drag it from /macro.") return false end
  if not pcall(PickupMacro, e.idx) then say("the game would not pick it up: drag it from /macro.") return false end
  say(("%s is on your mouse: click an action bar slot to put it there."):format(r.macro))
  return true
end

---------------------------------------------------------------- finding a recipe by what the player types
-- the name of a macro, or the start of it (with or without "Pal"), ignoring case; nil when nothing or several fit
function M.Find(word)
  word = tostring(word or ""):lower()
  if word == "" then return nil end
  local found, n = nil, 0
  for _, r in ipairs(RECIPES) do
    local m = r.macro:lower()
    if m == word or m == "pal" .. word then return r end
    if m:sub(1, #word) == word or m:sub(1, #word + 3) == "pal" .. word then found = r; n = n + 1 end
  end
  if n == 1 then return found end
  return nil, n > 1
end

local function GroupOf(word)
  word = tostring(word or ""):lower()
  if word == "" then return nil end
  for _, g in ipairs(GROUPS) do
    if g.key == word then return g.key end
  end
  if word == "defense" then return "defence" end
  if word == "heal" or word == "healing" or word == "support" then return "heal" end
  if word == "tanking" then return "tank" end
  if word == "stuns" or word == "cc" then return "control" end
  return nil
end

local function OfGroup(key)
  local t = {}
  for _, r in ipairs(RECIPES) do if r.group == key then t[#t + 1] = r end end
  return t
end

---------------------------------------------------------------- the page in Addon Suite 3000
local function Version()
  local f = (C_AddOns and C_AddOns.GetAddOnMetadata) or _G.GetAddOnMetadata
  return f and f("PaladinMacros", "Version") or nil
end

local C_OK, C_OFF, C_YOURS = "|cff5fe08a", "|cff8a8a99", "|cffffb333"

local function Suffix(r)
  local st = Status(r)
  if st == "made" or st == "old" then return "  " .. C_OK .. "(made)|r"              -- (old: it is written again when the fight is over)
  elseif st == "yours" then return "  " .. C_YOURS .. "(yours)|r"
  elseif st == "unlearned" then
    return "  " .. C_OFF .. "(not learned)|r"                      -- (the tip says which spell: the line must stay short)
  end
  return ""
end

local function TipOf(r)
  local body, level, miss, why = BodyOf(r)
  local t = r.tip
  if body then
    t = t .. "\n\nThe macro says:\n|cffb8c4ff" .. body .. "|r"
    if level > 0 then t = t .. "\n(a shorter form, because the long one does not fit in 255 characters)" end
  elseif miss and #miss > 0 then
    t = t .. "\n\nNot made yet: you have not learned " .. List(miss) .. "."
  elseif why then
    t = t .. "\n\nNot made: " .. why .. "."
  end
  return t
end

local pickName                                                     -- the macro named in the "pick up" row of the page

local function Counts()
  local ticked, ready = 0, 0
  for _, r in ipairs(RECIPES) do
    if Wanted(r) then
      ticked = ticked + 1
      local body = BodyOf(r)
      if body then ready = ready + 1 end
    end
  end
  local numChar = 0
  if GetNumMacros then local ok, _, b = pcall(GetNumMacros); if ok then numChar = tonumber(b) or 0 end end
  return ticked, ready, math.max(0, (MAX_CHARACTER_MACROS or 18) - numChar)
end

local function BuildOptions()
  local ok, res = pcall(function()
    Scan()
    local opts = {}
    local function add(o) opts[#opts + 1] = o end
    local ticked, ready, free = Counts()
    add({ type = "header", label = "Make your macros" })
    add({ type = "text", label = "Tick the macros you want, press the button, then drag them from /macro onto your action bar. A macro is only made for spells you have learned. The addon keeps the macros it made up to date when you learn more, and never changes a macro that you made or changed yourself. In a fight nothing can be written: it happens when the fight is over." })
    add({ type = "text", label = ("%d ticked; %d of those can be made with the spells you know. You have %d free character macro slots (18 in all)."):format(ticked, ready, free) })
    add({ type = "button", label = "Make the ticked macros", primary = true, width = 200, func = function() MakeWanted() end,
          tip = "Makes each ticked macro that you can make, or writes it again if it is one of ours." })
    add({ type = "button", label = "Tick every macro", width = 170, func = function() for _, r in ipairs(RECIPES) do SetWanted(r, true) end end })
    add({ type = "button", label = "Untick every macro", width = 170, func = function() for _, r in ipairs(RECIPES) do SetWanted(r, false) end end })
    for _, g in ipairs(GROUPS) do
      add({ type = "header", label = g.title })
      for _, r in ipairs(OfGroup(g.key)) do
        add({ type = "toggle", label = r.macro .. "  " .. r.label .. Suffix(r), tip = TipOf(r),
              get = function() return Wanted(r) end, set = function(v) SetWanted(r, v) end })
      end
    end
    add({ type = "header", label = "How the macros are written" })
    add({ type = "text", label = "These change the text of the macros (the ones the addon made are written again when the fight is over)." })
    add({ type = "toggle", label = "Start my auto attack in the attack macros", get = function() return Opt("attack") end, set = function(v) SetOpt("attack", v) end,
          tip = "Adds /startattack, so your swing starts (and starts again on a new target) even when the spell is not ready." })
    add({ type = "toggle", label = "The unit under the mouse first (heals, blessings, taunt)", get = function() return Opt("hover") end, set = function(v) SetOpt("hover", v) end,
          tip = "On: point at a friend (or an enemy for the taunt) and press the key; with nothing under the mouse your target is used. Off: only your target counts. WoW Forever lets you switch mouseover macros off in its settings: then switch this off too." })
    add({ type = "toggle", label = "My focus first (stuns and crowd control)", get = function() return Opt("focus") end, set = function(v) SetOpt("focus", v) end,
          tip = "On: Hammer of Justice, Repentance and Turn Undead go to your focus (/focus on an enemy), else to your target. Off: only your target." })
    add({ type = "toggle", label = "Cut my cast short first (bubble, Lay on Hands, stun)", get = function() return Opt("stop") end, set = function(v) SetOpt("stop", v) end,
          tip = "On: these emergency macros stop the spell you are casting, so they work in the middle of a heal. The catch: a press that cannot do anything (on cooldown, Forbearance) still stops your cast." })
    add({ type = "toggle", label = "No enemy targeted: pick the nearest one", get = function() return Opt("nearest") end, set = function(v) SetOpt("nearest", v) end,
          tip = "Adds /targetenemy: with no enemy targeted the key picks the nearest one. Careful: it can pull an enemy you did not mean to." })

    add({ type = "header", label = "Put a macro on your action bar" })
    local made = {}
    for _, r in ipairs(RECIPES) do if S.state[r.macro] then made[#made + 1] = r.macro end end
    if #made == 0 then
      add({ type = "text", label = "No macro is made yet. Make some above, then pick them up here." })
    else
      if not pickName or not S.state[pickName] then pickName = made[1] end
      add({ type = "choice", label = "Macro", values = made, get = function() return pickName end, set = function(v) pickName = v end,
            tip = "Choose a macro, press the button, then click a slot of your action bar." })
      add({ type = "button", label = "Pick it up", width = 130, func = function() Pick(pickName) end,
            tip = "Puts the macro on your mouse. Click an empty slot of your action bar (move this window aside first)." })
    end
    return opts
  end)
  if ok then return res end
  return { { type = "text", label = "The list of macros could not be built: " .. tostring(res) } }
end

local function RegisterWithSuite()
  if not (MageSuite and MageSuite.Register) then return end
  MageSuite.Register("PaladinMacros", {
    title = "Paladin Macros", shortTitle = "Paladin Macros",
    switch = {
      label = "Keep my macros up to date",
      help = "Off: the addon makes no macro and changes none. The macros it made stay in /macro and keep working. Your ticks and settings are kept.",
      get = Enabled, set = SetEnabled,
      note = function() if S.pending then return "changes when combat ends" end end,
    },
    icon = "Interface\\Icons\\INV_Misc_Note_01", version = Version(),
    notes = "Macros for the main attack skills of a paladin, and a few helpers that are easy to miss: Judgement and Holy Strike on one key, Judgement and Hammer of Wrath, a bubble that Ctrl takes off again, Blessing of Protection and Lay on Hands on the unit under the mouse, a taunt for Seal of Fury, stuns on your focus, and more. Tick the ones you want, press one button and drag them onto your action bar. Only for spells you have learned.",
    commands = { "/pmac  - open this page", "/pmac make  - make the ticked macros   /pmac make all   /pmac make bubble   /pmac make attack",
                 "/pmac list  - every macro and what it needs", "/pmac pick NAME  - pick a macro up for your action bar",
                 "/pmac on | off", "/pmac attack | hover | focus | stop | nearest  on | off", "/pmac debug  - what the game tells the addon" },
    options = BuildOptions,
  })
end

---------------------------------------------------------------- slash
local function YnOpt(v) return v and "on" or "off" end

local function ListAll()
  Scan()
  for _, g in ipairs(GROUPS) do
    say("|cffffd100" .. g.title .. "|r")
    for _, r in ipairs(OfGroup(g.key)) do
      local st, miss = Status(r)
      local text
      if st == "unlearned" then text = "needs " .. List(miss or {})
      elseif st == "ready" then text = "can be made"
      elseif st == "made" then text = "made"
      elseif st == "old" then text = "made, is written again when the fight is over"
      else text = "a macro of yours has this name" end
      say(("  %s%s - %s: %s"):format(r.macro, Wanted(r) and " [ticked]" or "", r.label, text))
    end
  end
end

local function Debug()
  Scan()
  local known, missing = {}, {}
  for k, d in pairs(SPELLS) do
    local n = Name(k)
    if n then known[#known + 1] = d.names[1] .. (n ~= d.names[1] and (" = " .. n) or "") else missing[#missing + 1] = d.names[1] end
  end
  table.sort(known); table.sort(missing)
  say(("spells you know (%d): %s"):format(#known, List(known)))
  say(("spells it looks for and you do not know (%d): %s"):format(#missing, List(missing)))
  local numChar = 0
  if GetNumMacros then local ok, _, b = pcall(GetNumMacros); if ok then numChar = tonumber(b) or 0 end end
  say(("character macros: %d of %d   in combat: %s   waiting for the end of combat: %s   switched %s"):format(numChar, MAX_CHARACTER_MACROS or 18,
      InCombat() and "yes" or "no", S.pending and "yes" or "no", Enabled() and "on" or "off"))
  say(("options: attack %s, hover %s, focus %s, stop %s, nearest %s"):format(YnOpt(Opt("attack")), YnOpt(Opt("hover")), YnOpt(Opt("focus")), YnOpt(Opt("stop")), YnOpt(Opt("nearest"))))
  for _, r in ipairs(RECIPES) do
    local body, level, miss, why = BodyOf(r)
    local st = Status(r)
    if body then
      say(("%s: %s, %d of %d characters%s\n%s"):format(r.macro, st, #body, MACRO_MAX, level > 0 and (", shortened (step " .. level .. ")") or "", body))
    else
      say(("%s: %s (%s)"):format(r.macro, st, why or ("needs " .. List(miss or {}))))
    end
  end
end

local HELP = {
  "/pmac  - open the page in Addon Suite 3000 (tick the macros you want there)",
  "/pmac make  - make the ticked macros.  /pmac make all  - every macro you can make.  /pmac make attack  - a block (attack, seals, tank, defence, heal, control).",
  "/pmac make bubble  - one macro (its name, or the start of it).  Add the word force (/pmac make all force) to write over a macro of yours with that name.",
  "/pmac list  - every macro and what it needs.   /pmac pick bubble  - picks a macro up: click an action bar slot",
  "/pmac attack | hover | focus | stop | nearest  on | off  - how the macros are written",
  "/pmac on | off  - the addon (off: nothing is written, your macros stay)   /pmac debug  - what the game tells the addon",
}

SLASH_PALADINMACROS1 = "/pmac"
SLASH_PALADINMACROS2 = "/paladinmacros"
SlashCmdList["PALADINMACROS"] = function(msg)
  msg = (msg or ""):lower()
  local words = {}
  for w in msg:gmatch("%S+") do words[#words + 1] = w end
  local cmd, a, b = words[1] or "", words[2] or "", words[3] or ""
  local isOpt = false
  for _, k in ipairs(OPTIONS) do if k == cmd then isOpt = true end end
  if cmd == "" or cmd == "open" then
    if MageSuite and MageSuite.Open then MageSuite.Open("PaladinMacros") else for _, l in ipairs(HELP) do say(l) end end
  elseif cmd == "help" or cmd == "?" then
    for _, l in ipairs(HELP) do say(l) end
  elseif cmd == "on" or cmd == "off" then
    SetEnabled(cmd == "on"); say(cmd == "on" and "on." or "off: nothing is written. The macros that were made stay in /macro.")
  elseif isOpt and (a == "on" or a == "off") then
    SetOpt(cmd, a == "on"); say(cmd .. ": " .. a .. ".")
  elseif isOpt then
    say(("%s is %s. Type /pmac %s on or /pmac %s off."):format(cmd, YnOpt(Opt(cmd)), cmd, cmd))
  elseif cmd == "make" then
    local force = (a == "force" or b == "force")
    if a == "" or a == "force" then
      MakeList(WantedList(), force)
    elseif a == "all" then
      MakeList(RECIPES, force)
    elseif BY_NAME_LOWER[a] then
      MakeList({ BY_NAME_LOWER[a] }, force)
    elseif GroupOf(a) then
      MakeList(OfGroup(GroupOf(a)), force)
    else
      local r, many = M.Find(a)
      if r then MakeList({ r }, force)
      elseif many then say(("'%s' fits more than one macro. Type more of the name (/pmac list)."):format(a))
      else say(("there is no macro or block called '%s'. /pmac list shows them."):format(a)) end
    end
  elseif cmd == "list" then
    ListAll()
  elseif cmd == "pick" then
    Pick(a)
  elseif cmd == "debug" then
    Debug()
  else
    say(("I do not know '%s'."):format(cmd))
    for _, l in ipairs(HELP) do say(l) end
  end
end

---------------------------------------------------------------- events
local ev = CreateFrame("Frame")
ev:RegisterEvent("PLAYER_LOGIN")
-- watched only while the addon is on. Some of these names may not exist in a game version: that is not an error.
local WATCHED = { "SPELLS_CHANGED", "PLAYER_LEVEL_UP", "PLAYER_ENTERING_WORLD", "PLAYER_REGEN_ENABLED", "UPDATE_MACROS",
                  "LEARNED_SPELL_IN_TAB", "PLAYER_TALENT_UPDATE", "TRAIT_CONFIG_UPDATED" }
WatchEvents = function(on)
  for _, e in ipairs(WATCHED) do
    if on then pcall(ev.RegisterEvent, ev, e) else pcall(ev.UnregisterEvent, ev, e) end
  end
end

local function InitDB()
  local d = DB()
  for _, k in ipairs(OPTIONS) do if d[k] ~= nil and type(d[k]) ~= "boolean" then d[k] = nil end end
  if d.enabled ~= nil and type(d.enabled) ~= "boolean" then d.enabled = nil end
  if type(d.want) ~= "table" then d.want = nil
  else for k, v in pairs(d.want) do if not BY_NAME[k] or type(v) ~= "boolean" then d.want[k] = nil end end end
  if type(d.macros) ~= "table" then d.macros = nil
  else for k, v in pairs(d.macros) do if not BY_NAME[k] or type(v) ~= "string" then d.macros[k] = nil end end end
end

local function OnEvent(event)
  if event == "PLAYER_LOGIN" then
    InitDB()
    local ok, err = pcall(RegisterWithSuite)                      -- (without its page the addon still works: /pmac)
    if not ok then say("the page could not be added to Addon Suite 3000 (" .. tostring(err) .. "). /pmac still works.") end
    WatchEvents(Enabled())
    Scan()
    QueueSync()
  elseif event == "UPDATE_MACROS" then
    Scan()                                                        -- (a macro that you changed is left alone from now on)
  elseif event == "PLAYER_REGEN_ENABLED" then
    Scan()
    if S.pending then QueueSync() end
  else                                                            -- a spell was learned or forgotten: the names are asked again
    S.cache = {}
    Scan()
    QueueSync()
  end
end
ev:SetScript("OnEvent", function(_, event)
  local ok, err = pcall(OnEvent, event)
  if not ok and not S.errors[event] then
    S.errors[event] = true
    say(("a problem while handling %s (shown once): %s"):format(tostring(event), tostring(err)))
  end
end)
