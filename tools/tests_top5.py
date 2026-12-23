"""Tests for the Top 5 tab of Dungeon Upgrades (dungeons -> bosses -> items), its on/off switch and the part labels of Dire Maul,
Stratholme and Maraudon. Run: python3 tools/tests_top5.py   (prints PASS / FAIL lines and ALL OK at the end)."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from du_preview import *

LUAHELP = r"""
function BTEXT(f)
  if f._fs then return f._fs._text end
  for _, r in ipairs(f._regions) do if r._type == 'FontString' then return r._text end end
end
function ROWS_DUMP()
  local out = {}
  for _, r in ipairs(DungeonUpgradesFrame.rows) do
    if r:IsShown() then
      out[#out + 1] = table.concat({ r.name._text or '', r.c2._text or '', r.c3._text or '', r.src._text or '', r.chance._text or '',
                                     r.chev:IsShown() and '>' or '' }, '\31')
    end
  end
  return table.concat(out, '\30')
end
function CLICKROW(i, button) local r = DungeonUpgradesFrame.rows[i]; r._scripts.OnClick(r, button or 'LeftButton') end
function T5STATE() local _, t = DungeonUpgradesFrame.Debug(); return t.level .. '|' .. (t.dun or '') .. '|' .. (t.boss or '') end
function CHECKBTN() for _, f in ipairs(ALL) do if f._type == 'CheckButton' and f.lbl and f.lbl._text == 'Top 5 tab' then return f end end end
function BTN(text) for _, f in ipairs(ALL) do if f._type == 'Button' and BTEXT(f) == text then return f end end end
function BTNPREFIX(p) for _, f in ipairs(ALL) do if f._type == 'Button' and (BTEXT(f) or ''):sub(1, #p) == p then return f end end end
function HEADER(text)
  for _, f in ipairs(REG) do
    if f._type == 'FontString' and f._text and f._text:upper() == text and f:IsVisible() then return true end
  end
  return false
end
function TOP3(inst)
  local res = DungeonUpgradesFrame.Debug()
  for _, dd in ipairs(res.dungeons) do
    if dd.inst == inst then
      local out = {}
      for _, b in ipairs(dd.bossList) do if not b.trash and #out < 3 then out[#out + 1] = b.name end end
      return table.concat(out, '|')
    end
  end
  return ''
end
function COUNTS(inst, boss)
  local res = DungeonUpgradesFrame.Debug()
  for _, dd in ipairs(res.dungeons) do
    if dd.inst == inst then
      if not boss then return #dd.bossList end
      for _, b in ipairs(dd.bossList) do if b.name == boss then return #b.items end end
    end
  end
  return -1
end
function BESTSIDE(inst)
  local res = DungeonUpgradesFrame.Debug()
  for _, dd in ipairs(res.dungeons) do
    if dd.inst == inst then return dd.sides and #dd.sides > 1 and dd.sides[1].side.short or '' end
  end
  return 'none'
end
-- every number the tab shows has to add up (all dungeons, not only the five on screen)
function CONSISTENCY()
  local res = DungeonUpgradesFrame.Debug()
  local errs = {}
  for _, dd in ipairs(res.dungeons) do
    local sum, n, seenTrash, prev = 0, 0, false, math.huge
    for _, be in ipairs(dd.bossList) do
      sum = sum + be.value; n = n + #be.items
      if be.trash then seenTrash = true
      else
        if seenTrash then errs[#errs + 1] = dd.inst .. ': a boss after the trash line' end
        if be.value > prev + 1e-9 then errs[#errs + 1] = dd.inst .. ': bosses not in value order at ' .. be.name end
        prev = be.value
      end
      local iv, isum = math.huge, 0
      for _, row in ipairs(be.items) do
        if row.value > iv + 1e-9 then errs[#errs + 1] = dd.inst .. ' / ' .. be.name .. ': items not in value order' end
        if row.boss ~= be.name or row.inst ~= dd.inst then errs[#errs + 1] = dd.inst .. ' / ' .. be.name .. ': item row points elsewhere' end
        iv, isum = row.value, isum + row.value
      end
      if math.abs(isum - be.value) > 1e-6 then errs[#errs + 1] = dd.inst .. ' / ' .. be.name .. ': boss value is not the sum of its items' end
      if be.n ~= #be.items then errs[#errs + 1] = dd.inst .. ' / ' .. be.name .. ': item count wrong' end
    end
    if math.abs(sum - dd.value) > 1e-6 then errs[#errs + 1] = dd.inst .. ': dungeon value ' .. dd.value .. ' is not the sum of its bosses ' .. sum end
    if n ~= dd.n then errs[#errs + 1] = dd.inst .. ': upgrade count ' .. dd.n .. ' differs from the items of its bosses ' .. n end
  end
  return table.concat(errs, '\n')
end
function BOSSNAMES(inst)
  local out = {}
  for _, d in ipairs(DungeonUpgrades_Data) do
    if d.name == inst then for _, b in ipairs(d.b) do out[#out + 1] = b.n end end
  end
  return table.concat(out, '\30')
end
-- the real loot data cut down to the four instances below, every boss with the same three upgrades, so every boss shows up
function SYNTH()
  local keep = { ['Dire Maul'] = true, ['Stratholme'] = true, ['Maraudon'] = true, ['Blackrock Depths'] = true }
  local out = {}
  for _, d in ipairs(DungeonUpgrades_Data) do
    if keep[d.name] then
      local nd = { name = d.name, min = d.min, max = d.max, raid = d.raid, b = {}, t = { 11312 } }
      for _, b in ipairs(d.b) do nd.b[#nd.b + 1] = { n = b.n, l = { 11624, 11816, 12557 }, r = b.r } end
      out[#out + 1] = nd
    end
  end
  REAL_DATA = DungeonUpgrades_Data
  DungeonUpgrades_Data = out
end
function HUBOPT(label)
  local def = MageSuite.registry['DungeonUpgrades']
  local o = def.options
  if type(o) == 'function' then o = o() end
  for _, x in ipairs(o) do if x.label == label then return x end end
end
"""


def check(name, cond, extra=''):
    print(('PASS ' if cond else 'FAIL ') + name + (' ' + str(extra) if extra else ''))
    return bool(cond)


def plain(s):
    s = re.sub(r'\|H[^|]*\|h(.*?)\|h', r'\1', s or '')
    s = re.sub(r'\|c[0-9a-fA-F]{8}', '', s)
    return s.replace('|r', '')


def norm(s):
    return re.sub(r'\s+', ' ', plain(s)).strip()


def prep(sim):
    sim.run(LUAHELP)


def get_rows(sim):
    raw = sim.run("return ROWS_DUMP()")
    out = []
    for line in (raw.split('\x1e') if raw else []):
        f = line.split('\x1f')
        out.append(dict(name=norm(f[0]), c2=norm(f[1]), c3=norm(f[2]), src=norm(f[3]), val=norm(f[4]), chev=(f[5] == '>')))
    return out


def click_text(sim, text):
    return sim.run("local f = BTN(%r); if f and f:IsVisible() then f:Click(); return 1 end return 0" % text)


def t5state(sim):
    lvl, dun, boss = sim.run("return T5STATE()").split('|')
    return int(lvl), dun, boss


def status(sim):
    return norm(sim.run("return DungeonUpgradesFrame.status._text"))


def click_row(sim, i, button='LeftButton'):
    sim.run("CLICKROW(%d, %r)" % (i, button))


def dun_name(n):                                   # "2. Stratholme best: Live" -> "Stratholme"
    return re.sub(r'\s+best: .*$', '', re.sub(r'^\d+\. ', '', n))


def val(s):
    m = re.match(r'(\d+)', s)
    return int(m.group(1)) if m else None


def du_event(sim, name='PLAYER_EQUIPMENT_CHANGED'):
    sim.run("for i = DU_N0 + 1, #ALL do local f = ALL[i]; if f._scripts and f._scripts.OnEvent then f:Fire('OnEvent', %r) end end" % name)


def visible(sim, text):
    return sim.run("return HEADER(%r)" % text.upper()) is True


def btn_shown(sim, text):
    return sim.run("local f = BTN(%r); return f ~= nil and f:IsShown()" % text) is True


def wheel(sim, d):
    sim.run("DungeonUpgradesFrame:Fire('OnMouseWheel', %d)" % d)


def snap(sim, path):
    items, ties = sim.dump()
    save(sim.render(window(sim), items=items), path)
    return items, ties


# what the instances really look like in the game (independent of the table in the addon): side -> (in-game name or None, bosses)
FACTS = {
    'Dire Maul': [
        ('East', 'Warpwood Quarter', ['Pusillin', 'Zevrim Thornhoof', 'Hydrospawn', 'Lethtendris', 'Alzzin the Wildshaper', 'Isalien']),
        ('West', 'Capital Gardens', ['Tendris Warpwood', 'Illyanna Ravenoak', 'Magister Kalendris', "Tsu'zee", "Immol'thar", "Lord Hel'nurath",
                                      'Prince Tortheldrin']),
        ('North', 'Gordok Commons', ["Guard Mol'dar", 'Stomper Kreeg', 'Guard Fengus', "Guard Slip'kik", 'Captain Kromcrush',
                                      "Cho'Rush the Observer", 'King Gordok']),
    ],
    'Stratholme': [
        ('Live', 'Main Gate side', ['Skul', 'Hearthsinger Forresten', 'The Unforgiven', 'Timmy the Cruel', 'Malor the Zealous',
                                    'Crimson Hammersmith', 'Cannon Master Willey', 'Archivist Galford', 'Balnazzar', 'Jarien and Sothos',
                                    'Postmaster Malown', 'Ezra Grimm']),
        ('Undead', 'Service Entrance side', ["Nerub'enkan", 'Stonespine', 'Baroness Anastari', 'Black Guard Swordsmith', 'Maleki the Pallid',
                                             'Magistrate Barthilas', 'Ramstein the Gorger', 'Baron Rivendare']),
    ],
    'Maraudon': [
        ('Purple', 'Wicked Grotto', ['Tinkerer Gizlock', 'Lord Vyletongue']),
        ('Orange', 'Foulspore Cavern', ['Noxxion', 'Razorlash']),
        ('Poison Falls', None, ['Celebras the Cursed', 'Meshlok the Harvester']),
        ('Inner', 'Earth Song Falls', ['Landslide', 'Rotgrip', 'Princess Theradras']),
    ],
}
TAG_OF = {inst: {boss: tag for tag, _, bosses in parts for boss in bosses} for inst, parts in FACTS.items()}


def flow(sim, label, full=True):
    """The same walk through the three levels in every window style. Returns True when all checks passed."""
    ok = True
    prep(sim); show(sim)
    ok &= check('%s: Top 5 button is there by default' % label, btn_shown(sim, 'Top 5'))
    ok &= check('%s: switch for the tab is there and on' % label, sim.run("local c = CHECKBTN(); return c ~= nil and c:IsShown() and c:GetChecked() == true") is True)
    # the Dungeons tab in the same sort order, to compare with
    click_text(sim, 'Dungeons')
    dun_rows = [dun_name(r['name']) for r in get_rows(sim)]
    click_text(sim, 'Top 5')
    ok &= check('%s: Top 5 opens at level 1' % label, t5state(sim) == (1, '', ''), t5state(sim))
    rows = get_rows(sim)
    duns = [r for r in rows if r['chev']]
    n = min(5, len(dun_rows))
    ok &= check('%s: level 1 lists %d dungeons' % (label, n), len(duns) == n and n > 0, len(duns))
    ok &= check('%s: numbered 1..%d' % (label, n), [int(re.match(r'(\d+)\.', r['name']).group(1)) for r in duns] == list(range(1, n + 1)))
    ok &= check('%s: same dungeons, same order as the Dungeons tab' % label, [dun_name(r['name']) for r in duns] == dun_rows[:n],
                ([dun_name(r['name']) for r in duns], dun_rows[:n]))
    vals = [val(r['val']) for r in duns]
    ok &= check('%s: values fall from top to bottom' % label, vals == sorted(vals, reverse=True), vals)
    ok &= check('%s: each dungeon is followed by its best bosses' % label,
                all(rows[rows.index(r) + 1]['name'].startswith('Best bosses:') and not rows[rows.index(r) + 1]['chev'] for r in duns))
    good = True
    for r in duns:
        top3 = sim.run("return TOP3(%r)" % dun_name(r['name'])).split('|')
        line = rows[rows.index(r) + 1]['name']
        pos = [line.find(b) for b in top3]
        good &= all(p >= 0 for p in pos) and pos == sorted(pos)
    ok &= check('%s: the best bosses on the second line are the real top three, in order' % label, good)
    ok &= check('%s: info text under the short list' % label, sim.run("local t; for _, f in ipairs(REG) do if f._text and f._text:find('How the list is ranked', 1, true) and f:IsVisible() then t = true end end return t == true") is True)
    ok &= check('%s: status line names the sort' % label, status(sim).startswith('Top %d dungeons by value per run' % n), status(sim))
    ok &= check('%s: the numbers add up (all dungeons)' % label, sim.run("return CONSISTENCY()") == '', sim.run("return CONSISTENCY()"))
    ok &= check('%s: columns of level 1' % label, visible(sim, 'DUNGEON') and visible(sim, 'VALUE PER RUN'))
    ok &= check('%s: Sort button is shown, Back is not' % label, btn_shown(sim, 'Back') is False and sim.run("local f = BTNPREFIX('Sort'); return f ~= nil and f:IsShown()") is True)
    snap(sim, '/tmp/top5_%s_l1.png' % label)

    # level 2: the bosses of the first dungeon
    inst = dun_name(duns[0]['name'])
    click_row(sim, rows.index(duns[0]) + 1)
    ok &= check('%s: click on a dungeon opens level 2' % label, t5state(sim) == (2, inst, ''), t5state(sim))
    ok &= check('%s: status shows where you are' % label, status(sim).startswith('Top 5 > ' + inst), status(sim))
    ok &= check('%s: columns of level 2' % label, visible(sim, 'BOSS') and visible(sim, 'CHANCE'))
    ok &= check('%s: Back button replaces Sort' % label, btn_shown(sim, '< Back') and sim.run("local f = BTNPREFIX('Sort'); return f ~= nil and f:IsShown()") is False)
    rows2 = get_rows(sim)
    ranked = [r for r in rows2 if re.match(r'\d+\. ', r['name'])]
    ok &= check('%s: bosses are numbered 1..n' % label, [int(re.match(r'(\d+)\.', r['name']).group(1)) for r in ranked] == list(range(1, len(ranked) + 1)))
    v2 = [val(r['val']) for r in ranked]
    ok &= check('%s: bosses in value order' % label, v2 == sorted(v2, reverse=True), v2)
    ok &= check('%s: every boss row can be clicked' % label, all(r['chev'] for r in rows2))
    trash = [r for r in rows2 if r['name'].startswith('+')]
    if trash:
        ok &= check('%s: trash is listed after the bosses without a number' % label, rows2[-1] is trash[0] or sim.run("return COUNTS(%r)" % inst) > len(rows2), trash)
    snap(sim, '/tmp/top5_%s_l2.png' % label)

    # level 3: the items of the first boss
    boss = re.sub(r'^\d+\. ', '', ranked[0]['name'])
    click_row(sim, rows2.index(ranked[0]) + 1)
    lvl, d3, b3 = t5state(sim)
    ok &= check('%s: click on a boss opens level 3' % label, lvl == 3 and d3 == inst and boss.startswith(b3), (lvl, d3, b3, boss))
    rows3 = get_rows(sim)
    want = sim.run("return COUNTS(%r, %r)" % (inst, b3))
    ok &= check('%s: level 3 lists all %d items of the boss' % (label, want), len(rows3) == want, len(rows3))
    ok &= check('%s: items numbered 1..n' % label, [int(re.match(r'(\d+)\.', r['name']).group(1)) for r in rows3] == list(range(1, len(rows3) + 1)))
    ok &= check('%s: same chance for every item of one boss' % label, len({r['val'] for r in rows3}) == 1, {r['val'] for r in rows3})
    ok &= check('%s: columns of level 3' % label, visible(sim, 'ITEM') and visible(sim, 'SLOT'))
    ok &= check('%s: status names dungeon and boss' % label, ' > '.join(['Top 5', inst]) in status(sim) and b3 in status(sim), status(sim))
    snap(sim, '/tmp/top5_%s_l3.png' % label)

    # back
    click_text(sim, '< Back')
    ok &= check('%s: Back goes to level 2' % label, t5state(sim) == (2, inst, ''), t5state(sim))
    click_text(sim, '< Back')
    ok &= check('%s: Back goes to level 1' % label, t5state(sim) == (1, '', ''), t5state(sim))
    ok &= check('%s: Back button gone at level 1' % label, btn_shown(sim, '< Back') is False)
    # right click goes back, too
    click_row(sim, rows.index(duns[0]) + 1); click_row(sim, 1)
    click_row(sim, 1, 'RightButton')
    ok &= check('%s: right click goes back from level 3' % label, t5state(sim) == (2, inst, ''), t5state(sim))
    click_row(sim, 1, 'RightButton')
    ok &= check('%s: right click goes back from level 2' % label, t5state(sim) == (1, '', ''), t5state(sim))
    click_row(sim, 1, 'RightButton')
    ok &= check('%s: right click on level 1 does nothing' % label, t5state(sim) == (1, '', ''))
    # the Top 5 tab button always starts over
    click_row(sim, 1); click_row(sim, 1)
    click_text(sim, 'Top 5')
    ok &= check('%s: the Top 5 button starts over at level 1' % label, t5state(sim) == (1, '', ''), t5state(sim))
    # other tabs and back
    click_text(sim, 'By slot'); click_text(sim, 'Top 5')
    ok &= check('%s: By slot and back to Top 5 is level 1' % label, t5state(sim) == (1, '', ''))
    ok &= check('%s: no missing widget methods' % label, not sim.missing(), sim.missing())
    _, ties = snap(sim, '/tmp/top5_%s_l1.png' % label)
    ok &= check('%s: no equal-level overlaps' % label, not ties, ties[:3])
    return ok


ok = True

# ---------------------------------------------------------------- 1. the walk in all window styles
fc = build(); ok &= flow(fc, 'firstclass')
for style, db, name in (('miami', '', 'miami'), ('firstclass', ', theme = false', 'plain')):
    ok &= flow(build(style=style, db=db), name)
ok &= flow(build(drop="MageSuite.FCData.du_title = nil"), 'fallback')

# ---------------------------------------------------------------- 2. sorting follows the Dungeons tab in every sort mode
s = build(); prep(s); show(s)
same = []
for i in range(3):
    click_text(s, 'Dungeons'); a = [dun_name(r['name']) for r in get_rows(s)][:5]
    click_text(s, 'Top 5'); b = [dun_name(r['name']) for r in get_rows(s) if r['chev']]
    same.append(a == b)
    s.run("BTNPREFIX('Sort'):Click()")
ok &= check('sort modes: Top 5 and Dungeons tab agree in all three', same == [True, True, True], same)
ok &= check('sort modes: status line names the sort', status(s).startswith('Top 5 dungeons by value per run'), status(s))
ok &= check('sort modes: the tab keeps its level while sorting', t5state(s) == (1, '', ''))

# ---------------------------------------------------------------- 3. scroll position, recalculation, vanishing dungeon
s = build(); prep(s); show(s)
click_text(s, 'Top 5')
rows = get_rows(s)
dm = [r for r in rows if r['chev'] and dun_name(r['name']) == 'Dire Maul']
ok &= check('Dire Maul is in the Top 5 of the sample data', len(dm) == 1)
click_row(s, rows.index(dm[0]) + 1)
first = get_rows(s)[0]['name']
wheel(s, -1); wheel(s, -1)
scrolled = get_rows(s)[0]['name']
ok &= check('level 2 of a long dungeon scrolls', scrolled != first, (first, scrolled))
click_row(s, 3)
ok &= check('boss opened from the scrolled list', t5state(s)[0] == 3)
click_text(s, '< Back')
ok &= check('Back returns to the same scroll position', get_rows(s)[0]['name'] == scrolled, (get_rows(s)[0]['name'], scrolled))
click_row(s, 2)                                                   # (a boss of the scrolled list)
st = t5state(s)
s.run("OLDRES = DungeonUpgradesFrame.Debug()")
du_event(s)
ok &= check('equipment change recalculates', s.run("return not rawequal(OLDRES, (DungeonUpgradesFrame.Debug()))") is True)
ok &= check('open boss page survives the recalculation', t5state(s) == st and st[0] == 3, (st, t5state(s)))
ok &= check('numbers still add up after recalculation', s.run("return CONSISTENCY()") == '')
s.run("""local keep = {}; for i, d in ipairs(DungeonUpgrades_Data) do if d.name == %r then keep.i, keep.d = i, d end end
         REMOVED = keep; table.remove(DungeonUpgrades_Data, keep.i)""" % st[1])
du_event(s)
ok &= check('vanishing dungeon: falls back to level 1', t5state(s) == (1, '', ''), t5state(s))
ok &= check('vanishing dungeon: window shows the list again', status(s).startswith('Top 5 dungeons'), status(s))
ok &= check('vanishing dungeon: no error text', 'ERROR' not in status(s), status(s))

# ---------------------------------------------------------------- 4. the on/off switch
s = build(); prep(s); show(s)
click_text(s, 'Top 5'); click_row(s, 1)
ok &= check('switch: on level 2 before switching off', t5state(s)[0] == 2)
s.run("CHECKBTN():Click()")
ok &= check('switch: saved setting is off', s.run("return DungeonUpgradesDB.cfg.top5") is False)
ok &= check('switch: Top 5 button is gone', btn_shown(s, 'Top 5') is False)
ok &= check('switch: window moves to By slot', visible(s, 'DROPPED BY'))
ok &= check('switch: switch itself shows off', s.run("return CHECKBTN():GetChecked()") is False)
ok &= check('switch: other buttons still there', btn_shown(s, 'By slot') and btn_shown(s, 'Dungeons'))
click_text(s, 'Dungeons')
ok &= check('switch: Dungeons tab still works', visible(s, 'LEVEL'))
s.run("CHECKBTN():Click()")
ok &= check('switch: back on, saved', s.run("return DungeonUpgradesDB.cfg.top5") is True and btn_shown(s, 'Top 5'))
click_text(s, 'Top 5')
ok &= check('switch: Top 5 works again', t5state(s) == (1, '', '') and visible(s, 'VALUE PER RUN'))
# Addon Suite 3000 options
ok &= check('options: entry "Top 5 tab" is in the Dungeon Upgrades options', s.run("return HUBOPT('Top 5 tab') ~= nil and HUBOPT('Top 5 tab').type == 'toggle'") is True)
ok &= check('options: shows on', s.run("return HUBOPT('Top 5 tab').get()") is True)
s.run("HUBOPT('Top 5 tab').set(false)")
ok &= check('options: off hides the tab and the window follows', s.run("return DungeonUpgradesDB.cfg.top5") is False and btn_shown(s, 'Top 5') is False and visible(s, 'DROPPED BY'))
ok &= check('options: shows off', s.run("return HUBOPT('Top 5 tab').get()") is False)
ok &= check('options: window switch follows the option', s.run("return CHECKBTN():GetChecked()") is False)
s.run("HUBOPT('Top 5 tab').set(true)")
ok &= check('options: on brings the tab back', btn_shown(s, 'Top 5') and s.run("return CHECKBTN():GetChecked()") is True)
# slash command
s.run("SlashCmdList['DUNGEONUPGRADES']('set top5 off')")
ok &= check('/du set top5 off', s.run("return DungeonUpgradesDB.cfg.top5") is False and btn_shown(s, 'Top 5') is False)
s.run("SlashCmdList['DUNGEONUPGRADES']('set top5 on')")
ok &= check('/du set top5 on', s.run("return DungeonUpgradesDB.cfg.top5") is True and btn_shown(s, 'Top 5'))
# saved as off before the game started
s = build(ddb='cfg = { top5 = false }'); prep(s); show(s)
ok &= check('saved off: window starts without the Top 5 button', btn_shown(s, 'Top 5') is False and s.run("return CHECKBTN():GetChecked()") is False)
ok &= check('saved off: window shows By slot', visible(s, 'DROPPED BY'))
s = build(ddb='cfg = { alpha = 1 }'); prep(s); show(s)
ok &= check('older saved settings (no top5 key): tab is on', btn_shown(s, 'Top 5') and s.run("return DungeonUpgradesDB.cfg.top5") is True)

# ---------------------------------------------------------------- 5. the parts of Dire Maul, Stratholme and Maraudon
real = build(); prep(real)
for inst, parts in FACTS.items():
    names = real.run("return BOSSNAMES(%r)" % inst).split('\x1e')
    known = [b for _, _, bosses in parts for b in bosses]
    ok &= check('sides: %s - every boss of the data has a part, no unknown names' % inst, sorted(names) == sorted(known),
                (sorted(set(names) - set(known)), sorted(set(known) - set(names))))

s = build(); prep(s); s.run("SYNTH()"); show(s)
click_text(s, 'Top 5')
rows = get_rows(s)
for inst, parts in FACTS.items():
    r = [x for x in rows if x['chev'] and dun_name(x['name']) == inst]
    ok &= check('sides: %s is in the Top 5 of the test data' % inst, len(r) == 1)
    hint = re.search(r'best: (.+)$', r[0]['name'])
    best = s.run("return BESTSIDE(%r)" % inst)
    ok &= check('sides: %s level 1 names the best part (%s)' % (inst, best), hint is not None and hint.group(1) == best and best != '', (r[0]['name'], best))
brd = [x for x in rows if x['chev'] and dun_name(x['name']) == 'Blackrock Depths']
ok &= check('sides: Blackrock Depths has no part hint', len(brd) == 1 and 'best:' not in brd[0]['name'], brd)

for inst, parts in FACTS.items():
    click_text(s, 'Top 5')
    rows = get_rows(s)
    i = [k for k, x in enumerate(rows) if x['chev'] and dun_name(x['name']) == inst][0] + 1
    click_row(s, i)
    allrows = []
    for _ in range(40):                                           # read the whole list, page by page
        for r in get_rows(s):
            if r['name'] not in [a['name'] for a in allrows]:
                allrows.append(r)
        before = get_rows(s)[0]['name']
        wheel(s, -1)
        if get_rows(s)[0]['name'] == before:
            break
    bosses = [r for r in allrows if re.match(r'\d+\. ', r['name'])]
    expected = sum(len(b) for _, _, b in parts)
    ok &= check('sides: %s lists all %d bosses' % (inst, expected), len(bosses) == expected, len(bosses))
    wrong = []
    for r in bosses:
        text = re.sub(r'^\d+\. ', '', r['name'])
        found = [(b, tag) for b, tag in TAG_OF[inst].items() if text.startswith(b + ' ')]
        if len(found) != 1 or not re.fullmatch(r'(\(rare\) )?' + re.escape(found[0][1]), text[len(found[0][0]) + 1:]):
            wrong.append(text)
    ok &= check('sides: %s - every boss row carries the right part' % inst, not wrong, wrong[:4])
    sides = [(tag, full) for tag, full, _ in parts]
    st = status(s)
    want = [tag + (' (%s)' % full if full else '') for tag, full in sides]
    ok &= check('sides: %s level 2 line spells out the parts' % inst, all(w in st for w in want) and 'value per part' in st, st)
    if inst == 'Maraudon':
        ok &= check('sides: Maraudon Poison Falls has no empty brackets', 'Poison Falls (' not in st and '()' not in st, st)
    trash = [r for r in allrows if r['name'].startswith('+')]
    ok &= check('sides: %s trash row is last and has no part' % inst, len(trash) == 1 and allrows[-1] is trash[0] and not re.search(r'(East|West|North|Live|Undead)$', trash[0]['name']), trash)
    snap(s, '/tmp/top5_sides_%s.png' % inst.replace(' ', '_'))
    # level 3 line of one boss of every part
    for tag, full, bosses in parts:
        for _ in range(60):                                       # (to the top of the list first)
            wheel(s, 1)
        scroll_to = None
        for k in range(60):
            for j, r in enumerate(get_rows(s)):
                if re.sub(r'^\d+\. ', '', r['name']).startswith(bosses[0] + ' '):
                    scroll_to = j + 1
            if scroll_to:
                break
            wheel(s, -1)
        if scroll_to:
            click_row(s, scroll_to)
            st3 = status(s)
            ok &= check('sides: %s / %s level 3 line says %s' % (inst, bosses[0], tag), ('(%s%s)' % (tag, ', ' + full if full else '')) in st3, st3)
            click_text(s, '< Back')
        else:
            ok &= check('sides: %s / %s found in the list' % (inst, bosses[0]), False)
    click_text(s, '< Back')

# the By slot list names the part in "Dropped by" (real data, sample items)
s = build(); prep(s); show(s)
srcs = []
for _ in range(400):
    for r in get_rows(s):
        if r['src'] and r['src'] not in srcs:
            srcs.append(r['src'])
    before = get_rows(s)[0]['name']
    wheel(s, -1)
    if get_rows(s)[0]['name'] == before:
        break
lua_facts = '{' + ','.join('[%r]={%s}' % (i, ','.join('[%r]=%r' % (b, tag) for b, tag in TAG_OF[i].items())) for i in FACTS) + '}'
res = s.run('''local F = %s
  local n, bad, other = 0, {}, 0
  local res = DungeonUpgradesFrame.Debug()
  for _, row in ipairs(res.items) do
    if F[row.inst] then
      n = n + 1
      if row.side ~= F[row.inst][row.boss] then bad[#bad + 1] = row.inst .. ' / ' .. row.boss .. ' = ' .. tostring(row.side) end
    else
      other = other + 1
      if row.side ~= nil then bad[#bad + 1] = row.inst .. ' / ' .. row.boss .. ' has a part: ' .. tostring(row.side) end
    end
  end
  return n .. '|' .. other .. '|' .. table.concat(bad, '; ')''' % lua_facts)
n_sided, n_other, bad_data = res.split('|', 2)
ok &= check('by slot: every item row of the data knows its part (%s sided rows, %s others)' % (n_sided, n_other), int(n_sided) > 20 and int(n_other) > 100 and not bad_data, bad_data[:200])
sided = [x for x in srcs if x.split(' - ')[0].rsplit(' ', 1)[0] in FACTS]
ok &= check('by slot: rows of a sided dungeon on screen', len(sided) >= 1, len(sided))
bad = []
for x in sided:
    head, boss = x.split(' - ', 1)
    inst, tag = None, None
    for i in FACTS:
        if head.startswith(i + ' '):
            inst, tag = i, head[len(i) + 1:]
    if inst is None or TAG_OF[inst].get(boss) != tag:
        bad.append(x)
ok &= check('by slot: "Dropped by" names the right part ("Dire Maul East - Alzzin ...")', not bad, bad[:4])
plainrows = [x for x in srcs if x.split(' - ')[0] == 'Blackrock Depths' or x.startswith('Blackrock Depths - ')]
ok &= check('by slot: other dungeons stay as they were', all(re.fullmatch(r'Blackrock Depths - .+', x) for x in plainrows) and len(plainrows) > 0, plainrows[:3])

# ---------------------------------------------------------------- 5b. nothing to show yet (items still loading, nothing beats what you wear)
s = build(); prep(s)
s.run("REAL = DungeonUpgrades_Data; DungeonUpgrades_Data = {}")
show(s)
click_text(s, 'Top 5')
rows = get_rows(s)
ok &= check('empty: one friendly line instead of a list', len(rows) == 1 and rows[0]['name'].startswith('No upgrades found yet') and not rows[0]['chev'], rows)
ok &= check('empty: status line stays tidy', status(s).startswith('Top 5 dungeons by value per run'), status(s))
click_row(s, 1); click_row(s, 1, 'RightButton')
ok &= check('empty: clicks do nothing', t5state(s) == (1, '', ''))
click_text(s, 'Dungeons'); click_text(s, 'Top 5')
ok &= check('empty: tab buttons still work', t5state(s) == (1, '', '') and len(get_rows(s)) == 1)
s.run("DungeonUpgrades_Data = REAL"); du_event(s)
ok &= check('empty: the list fills in when the data is there', len([r for r in get_rows(s) if r['chev']]) == 5)
ok &= check('empty: no missing widget methods', not s.missing(), s.missing())

# ---------------------------------------------------------------- 6. Dungeon Upgrades alone (no Addon Suite 3000)
alone = Sim(bundle=BUNDLE)
alone.run(STUBS)
alone.run("DungeonUpgradesDB = {}")
alone.load(ROOT + '/DungeonUpgrades/DungeonUpgradesData.lua')
n0 = int(alone.run("return #ALL"))
alone.load(ROOT + '/DungeonUpgrades/DungeonUpgrades.lua')
alone.run("""for i = %d + 1, #ALL do local f = ALL[i]; if f._scripts and f._scripts.OnEvent then f:Fire('OnEvent', 'PLAYER_LOGIN') end end""" % n0)
ok &= flow(alone, 'standalone')

print('ALL OK' if ok else 'SOME FAILED')
sys.exit(0 if ok else 1)
