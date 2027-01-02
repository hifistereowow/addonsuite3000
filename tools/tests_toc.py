"""The AddOn list lines in the .toc files: where the game's list shows Addon Suite 3000, the addons below it and their icons.

  A. every .toc: UTF-8, plain line ends, the interface number, a title, no author line, the files it names exist
  B. the main addon (Addon Suite 3000): the category "User Interface" and the game's words for it in ten languages, no group
  C. every other addon and the bundle info .toc: only the group line pointing at the main addon, no category, no required dependency
  D. icons: one per .toc, one of the game's own, the same one the addon has in the suite window
  E. release.py writes these lines itself: stamping again changes nothing, the other lines stay, a wrong line stops the build
  F. the packaging config ships the main addon next to the others

    python tools/tests_toc.py
"""
import os, re, sys, json, shutil, tempfile, importlib.util

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
passed = failed = 0


def check(name, cond, extra=''):
    global passed, failed
    if cond:
        passed += 1
    else:
        failed += 1
    print(('PASS ' if cond else 'FAIL ') + name + (' ' + str(extra) if extra and not cond else ''))
    return cond


def read(p):
    with open(p, 'rb') as f:
        return f.read()


def fields(text):
    """[(key, value)] of the '## Key: value' lines, in file order"""
    out = []
    for l in text.split('\n'):
        m = re.match(r'##\s*([^:]+?)\s*:\s*(.*?)\s*$', l)
        if m:
            out.append((m.group(1), m.group(2)))
    return out


def is_cat(k):
    return k == 'Category' or k.startswith('Category-')


def tocs(root):
    out = {}
    for d in sorted(os.listdir(root)):
        p = os.path.join(root, d, d + '.toc')
        if os.path.isfile(p):
            out[d] = p
    out['AddonSuite3000'] = os.path.join(root, 'AddonSuite3000.toc')
    return out


T = tocs(ROOT)
V = json.load(open(ROOT + '/versions.json'))
MAIN = 'MageSuite'
addons = [a for a in T if a != 'AddonSuite3000']
others = [a for a in T if a != MAIN]                          # every addon below the main one, the bundle info .toc included
text = {a: read(p).decode('utf-8') for a, p in T.items()}
F = {a: fields(text[a]) for a in T}

# ---------------------------------------------------------------- A. the files
check('A: every addon folder of the suite is in versions.json and the other way round', sorted(addons) == sorted(V['addons']), (sorted(addons), sorted(V['addons'])))
check('A: 18 addons and the bundle info .toc', len(addons) == 18 and 'AddonSuite3000' in T and len(T) == 19, len(T))
bad = [a for a, p in T.items() if read(p).startswith(b'\xef\xbb\xbf') or b'\r' in read(p) or not read(p).endswith(b'\n')]
check('A: UTF-8 without a BOM, plain line ends, a last line end', not bad, bad)
bad = [a for a in T if ('Interface', '16001') not in F[a]]
check('A: every .toc has the interface number 16001', not bad, bad)
bad = [a for a in T if not dict(F[a]).get('Title')]
check('A: every .toc has a title', not bad, bad)
titles = [dict(F[a]).get('Title') for a in T]
check('A: no two addons have the same title', len(set(titles)) == len(titles), titles)
bad = [a for a in T if any(k.lower() in ('author', 'x-website', 'x-curse-project-id') for k, _ in F[a])]
check('A: no author line, website or project id', not bad, bad)
bad = [a for a in T if re.search(r'(@|C:\\|https?://|proton)', text[a], re.I)]
check('A: no address, link or path in any .toc', not bad, bad)
missing = []
for a in addons:
    for l in text[a].split('\n'):
        if l.strip() and not l.startswith('#') and not os.path.exists(os.path.join(ROOT, a, l.strip().replace('\\', '/'))):
            missing.append((a, l.strip()))
check('A: every file a .toc names exists', not missing, missing)
check('A: the main addon is Addon Suite 3000', dict(F[MAIN]).get('Title') == 'Addon Suite 3000', dict(F[MAIN]).get('Title'))

# ---------------------------------------------------------------- B. the main addon: the category
WORDS = [('Category', 'User Interface'), ('Category-deDE', 'Benutzerinterface'), ('Category-esES', 'Interfaz de usuario'),
         ('Category-esMX', 'Interfaz de usuario'), ('Category-frFR', 'Interface utilisateur'), ('Category-itIT', 'Interfaccia utente'),
         ('Category-koKR', '사용자 인터페이스'), ('Category-ptBR', 'Interface do usuário'), ('Category-ruRU', 'Интерфейс пользователя'),
         ('Category-zhCN', '用户界面'), ('Category-zhTW', '使用者介面')]
cats = [(k, v) for k, v in F[MAIN] if is_cat(k)]
check('B: the main addon has the category User Interface first, then the game\'s words for it in ten languages', cats == WORDS, cats)
check('B: the plain category comes before every translated one (later lines overwrite earlier ones)', cats[:1] == [('Category', 'User Interface')])
check('B: ten translations, each once, none empty', len(cats) == 11 and len({k for k, _ in cats}) == 11 and all(v for _, v in cats))
check('B: the main addon is in no group', not any(k == 'Group' for k, _ in F[MAIN]))
lines = text[MAIN].split('\n')
last_version = max(i for i, l in enumerate(lines) if l.startswith('## Version:') or l.startswith('## X-Bundle-Version:'))
first_cat = min(i for i, l in enumerate(lines) if l.startswith('## Category'))
check('B: the list lines come right after the version lines', first_cat == last_version + 1, (first_cat, last_version))
check('B: Version and X-Bundle-Version are there once each, with the versions of versions.json',
      [v for k, v in F[MAIN] if k == 'Version'] == [V['addons'][MAIN]] and [v for k, v in F[MAIN] if k == 'X-Bundle-Version'] == [V['bundle']])
check('B: no other addon has a category (the game takes a category or a group on one addon, not both)',
      not any(is_cat(k) for a in others for k, _ in F[a]))

# ---------------------------------------------------------------- C. everybody else: the group
bad = [(a, [v for k, v in F[a] if k == 'Group']) for a in others if [v for k, v in F[a] if k == 'Group'] != [MAIN]]
check('C: every other addon and the bundle info .toc has exactly one group line naming Addon Suite 3000 (MageSuite)', not bad, bad)
check('C: the group names a folder that exists, with a .toc of the same name, spelled the same way', MAIN in os.listdir(ROOT) and os.path.isfile(ROOT + '/MageSuite/MageSuite.toc'))
check('C: groups are not nested: the group\'s main addon is itself in no group', not any(k == 'Group' for k, _ in F[MAIN]))
check('C: the 17 addons and the bundle info .toc are all in the group', len(others) == 18 and all(('Group', MAIN) in F[a] for a in others))
bad = [a for a in addons if a != MAIN and 'MageSuite' not in [x.strip() for x in dict(F[a]).get('OptionalDeps', '').split(',')]]
check('C: each addon still names the suite as an optional dependency (so the suite loads first when it is there)', not bad, bad)
bad = [(a, k) for a in T for k, v in F[a] if re.match(r'(dep|required)', k, re.I) and not k.lower().startswith('optional')]
check('C: nobody has a required dependency: every addon still works without the suite (the group is only for the list)', not bad, bad)
bad = [a for a in T if any(k == 'LoadOnDemand' for k, _ in F[a]) and a != 'AddonSuite3000']
check('C: only the bundle info .toc is load-on-demand', not bad, bad)

# ---------------------------------------------------------------- D. icons
ICON = re.compile(r'^Interface\\Icons\\[A-Za-z0-9_]+$')
bad = [(a, [v for k, v in F[a] if k == 'IconTexture']) for a in T if len([1 for k, v in F[a] if k == 'IconTexture']) != 1]
check('D: every .toc has exactly one icon', not bad, bad)
bad = [(a, dict(F[a]).get('IconTexture')) for a in T if not ICON.match(dict(F[a]).get('IconTexture', ''))]
check('D: every icon is one of the game\'s own (Interface\\Icons\\Name, single backslashes, no new file shipped)', not bad, bad)


def lua_icons(a):
    out = set()
    d = os.path.join(ROOT, a)
    for dp, _, fs in os.walk(d):
        for f in fs:
            if f.endswith('.lua'):
                out |= set(re.findall(r'icon = "Interface\\\\Icons\\\\([A-Za-z0-9_]+)"', read(os.path.join(dp, f)).decode('utf-8', 'ignore')))
    return out


bad = []
for a in addons:
    name = dict(F[a]).get('IconTexture', '').split('\\')[-1]
    if name not in lua_icons(a):
        bad.append((a, name, sorted(lua_icons(a))))
check('D: each addon has in the list the icon it has in the suite window', not bad, bad)
check('D: the bundle info entry has the suite\'s icon', dict(F['AddonSuite3000']).get('IconTexture') == dict(F[MAIN]).get('IconTexture'))
mm = re.search(r'icon:SetTexture\("Interface\\\\Icons\\\\([A-Za-z0-9_]+)"\)', read(ROOT + '/MageSuite/MageSuite.lua').decode('utf-8', 'ignore'))
check('D: the main addon has the icon of the minimap button', bool(mm) and dict(F[MAIN])['IconTexture'].endswith('\\' + mm.group(1)), mm and mm.group(1))
icons = [dict(F[a])['IconTexture'] for a in addons if a != MAIN]
check('D: the seventeen addons below the suite have seventeen different icons', len(set(icons)) == 17, icons)

# ---------------------------------------------------------------- E. release.py
spec = importlib.util.spec_from_file_location('release_mod', ROOT + '/release.py')
rel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rel)


def tree():
    tmp = tempfile.mkdtemp(prefix='tocs_')
    for a, p in T.items():
        dst = os.path.join(tmp, os.path.relpath(p, ROOT))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy(p, dst)
    shutil.copy(ROOT + '/versions.json', tmp + '/versions.json')
    rel.ROOT, rel.VF = tmp, tmp + '/versions.json'
    return tmp


def same(tmp):
    return [a for a, p in T.items() if read(os.path.join(tmp, os.path.relpath(p, ROOT))) != read(p)]


def stops(tmp, mutate):
    """True when release.py's check refuses the tree after mutate(path_of) changed one .toc"""
    mutate(lambda a: os.path.join(tmp, os.path.relpath(T[a], ROOT)))
    try:
        rel.check_listing(rel.load())
    except SystemExit as e:
        return True
    return False


def edit(path, fn):
    t = open(path, encoding='utf-8', newline='').read()
    open(path, 'w', encoding='utf-8', newline='').write(fn(t))


tmp = tree()
rel.stamp(rel.load())
check('E: stamping the real .toc files changes nothing', same(tmp) == [], same(tmp))
rel.stamp(rel.load())
check('E: and stamping again changes nothing either', same(tmp) == [], same(tmp))
try:
    rel.check_listing(rel.load()); ok = True
except SystemExit as e:
    ok = False
check('E: the build check accepts the real files', ok)

# a .toc from before these lines existed gets them in the right place and keeps everything else
tmp = tree()
for a in ('MageGems', 'MageSuite', 'AddonSuite3000'):
    p = os.path.join(tmp, os.path.relpath(T[a], ROOT))
    old = re.sub(r'^## (?:Category(?:-[A-Za-z]+)?|Group|IconTexture):.*\n', '', open(p, encoding='utf-8').read(), flags=re.M)
    open(p, 'w', encoding='utf-8', newline='').write(old)
rel.stamp(rel.load())
check('E: an old .toc without the lines gets exactly the lines again (and nothing else changes)', same(tmp) == [], same(tmp))
tmp = tree()
p = os.path.join(tmp, os.path.relpath(T['MageGems'], ROOT))
edit(p, lambda t: t.replace('## Group: MageSuite\n', '## Group: Wrong\n## Category: Combat\n## IconTexture: Interface\\Icons\\Wrong\n'))
rel.stamp(rel.load())
check('E: hand-made list lines are replaced by the right ones', same(tmp) == [], same(tmp))

# wrong lines stop the build
cases = {
    'a missing group line': lambda f: edit(f('MageGems'), lambda t: t.replace('## Group: MageSuite\n', '')),
    'a group that names another case': lambda f: edit(f('MageWand'), lambda t: t.replace('## Group: MageSuite', '## Group: Magesuite')),
    'a category on an addon below the suite': lambda f: edit(f('MageTrade'), lambda t: t.replace('## Group: MageSuite\n', '## Group: MageSuite\n## Category: User Interface\n')),
    'a group on the main addon': lambda f: edit(f('MageSuite'), lambda t: t.replace('## Category: User Interface\n', '## Group: MageSuite\n## Category: User Interface\n')),
    'a missing translation': lambda f: edit(f('MageSuite'), lambda t: re.sub(r'## Category-koKR:.*\n', '', t)),
    'the translations before the plain category': lambda f: edit(f('MageSuite'), lambda t: t.replace('## Category: User Interface\n## Category-deDE: Benutzerinterface\n', '## Category-deDE: Benutzerinterface\n## Category: User Interface\n')),
    'a wrong icon': lambda f: edit(f('MageCamera'), lambda t: t.replace('INV_Misc_Eye_01', 'INV_Misc_Eye_02')),
    'a missing icon': lambda f: edit(f('MagePortals'), lambda t: re.sub(r'## IconTexture:.*\n', '', t)),
    'a missing group line in the bundle info .toc': lambda f: edit(f('AddonSuite3000'), lambda t: t.replace('## Group: MageSuite\n', '')),
}
for name, fn in cases.items():
    check('E: the build stops on ' + name, stops(tree(), fn))

# the list lines of every addon are only these
tmp = tree()
bad = []
for a in T:
    mine = [l for l in text[a].split('\n') if re.match(r'## (?:Category(?:-[A-Za-z]+)?|Group|IconTexture):', l)]
    if mine != rel.listing(a):
        bad.append(a)
check('E: the lines in each .toc are exactly the ones release.py writes for it', not bad, bad)
try:
    rel.listing('NoSuchAddon'); ok = False
except SystemExit:
    ok = True
check('E: an addon without a list icon in release.py stops the build', ok)

# ---------------------------------------------------------------- F. packaging
pk = read(ROOT + '/.pkgmeta').decode('utf-8')
moved = set(re.findall(r'^\s+AddonSuite3000/(\w+):\s*\1\s*$', pk, re.M))
check('F: the CurseForge packaging config moves every addon folder (the main addon too) to the top level', moved == set(addons), (sorted(moved), sorted(addons)))
check('F: the root .toc is still the bundle info one', dict(F['AddonSuite3000']).get('Title') == 'Addon Suite 3000 (bundle info)' and dict(F['AddonSuite3000']).get('LoadOnDemand') == '1')

print('\n%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
