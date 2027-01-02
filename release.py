#!/usr/bin/env python3
"""Addon Suite 3000 release helper. versions.json is the single source of truth.

  python3 release.py status                 show the bundle and addon versions
  python3 release.py set <Addon> <ver>      change one addon version
  python3 release.py bundle <ver> [date]    change the bundle version
  python3 release.py build                  stamp the .toc files (versions and the AddOn list lines), check the changelog, build both zips
"""
import json, re, sys, os, zipfile, datetime, glob

ROOT = os.path.dirname(os.path.abspath(__file__))
VF = os.path.join(ROOT, "versions.json")
BUNDLE_ZIP = "AddonSuite3000-Bundle-v{v}.zip"   # the bundle version is part of the file name and also inside the .toc files
REPO_ZIP = "AddonSuite3000-Repo-v{v}.zip"
REPO_FILES = [".gitignore", ".gitattributes", ".pkgmeta", "README.md", "CHANGELOG.md", "versions.json", "release.py", "AddonSuite3000.toc"]
# development material that lives in the repo only (the CurseForge package ignores it, see .pkgmeta)
REPO_DEV = ["art/*.py", "art/*.md", "art/export/*", "assets/*.png", "tools/*.py", "tools/*.lua", "tools/*.md"]

def repo_dev():
    out = []
    for pat in REPO_DEV:
        out += sorted(glob.glob(os.path.join(ROOT, pat)))
    return [os.path.relpath(p, ROOT).replace(os.sep, "/") for p in out]

# ---- where the game's AddOn list shows the suite ---------------------------------------------------------------
# "## Category:" files an addon under a header of the list. "## Group: <folder of the main addon>" lists it indented below
# that main addon, in the main addon's category (the game takes either a category or a group on one addon, not both, and
# groups cannot sit inside groups). So the main addon has the category and every other addon only the group line. The
# category is written the way other addons write it, in every language the game has, so the suite lands under their header.
MAIN = "MageSuite"                              # listed as "Addon Suite 3000"; every other addon is listed below it
CATEGORY = [("", "User Interface"), ("deDE", "Benutzerinterface"), ("esES", "Interfaz de usuario"), ("esMX", "Interfaz de usuario"),
            ("frFR", "Interface utilisateur"), ("itIT", "Interfaccia utente"), ("koKR", "사용자 인터페이스"), ("ptBR", "Interface do usuário"),
            ("ruRU", "Интерфейс пользователя"), ("zhCN", "用户界面"), ("zhTW", "使用者介面")]
ICONS = {                                       # the icon next to the name in the list: the one the addon already has in the suite window
    "AddonSuite3000": "INV_Misc_Gear_01", "MageSuite": "INV_Misc_Gear_01", "MageScrolls": "INV_Scroll_03", "MageGems": "INV_Misc_Gem_Variety_02",
    "MageIntel": "Spell_Holy_MagicalSentry", "MageWand": "INV_Wand_07", "MageSheepFocus": "Spell_Nature_Polymorph",
    "MageTrade": "INV_Misc_Food_73CinnamonRoll", "MageLibrary": "INV_Misc_Book_09", "MageReagents": "INV_Misc_Dust_02",
    "MagePortals": "Spell_Arcane_PortalStormWind", "DungeonUpgrades": "INV_Misc_Spyglass_03", "MageCamera": "INV_Misc_Eye_01",
    "WarlockDrain": "Spell_Shadow_LifeDrain02", "WarlockStones": "INV_Stone_04", "PaladinSeals": "Ability_ThunderBolt",
    "PaladinReagents": "INV_Misc_SymbolofKings_01", "PaladinMacros": "INV_Misc_Note_01", "Tradecraft": "Trade_Engraving"}
LISTING = re.compile(r"^## (?:Category(?:-[A-Za-z]+)?|Group|IconTexture):.*\n?", re.M)

def toc_path(a):
    return os.path.join(ROOT, a + ".toc") if a == "AddonSuite3000" else os.path.join(ROOT, a, a + ".toc")

def listing(a):
    """the .toc lines that decide where the AddOn list shows addon a, and with which icon"""
    if a not in ICONS: sys.exit("release.py: no list icon for %s (add it to ICONS)" % a)
    if a == MAIN: out = ["## Category%s: %s" % ("-" + loc if loc else "", name) for loc, name in CATEGORY]   # (the plain one first: later lines overwrite earlier ones)
    else: out = ["## Group: " + MAIN]
    out.append("## IconTexture: Interface\\Icons\\" + ICONS[a])
    return out

def put_listing(t, a):
    """t with its AddOn list lines (re)written right after the version lines"""
    lines = LISTING.sub("", t).split("\n")
    last = max(i for i, l in enumerate(lines) if re.match(r"## (Version|X-Bundle-Version):", l))
    lines[last + 1:last + 1] = listing(a)
    return "\n".join(lines)

def check_listing(v):
    if MAIN not in v["addons"]: sys.exit("the main addon %s is not in versions.json" % MAIN)
    for a in ["AddonSuite3000"] + list(v["addons"]):
        have = [l.rstrip("\r\n") for l in open(toc_path(a), encoding="utf-8") if LISTING.match(l)]
        if have != listing(a): sys.exit("%s.toc: the AddOn list lines are not the ones release.py writes" % a)
    if any(l.startswith("## Group:") for l in open(toc_path(MAIN), encoding="utf-8")): sys.exit("%s is the main addon and cannot be in a group" % MAIN)

def load(): return json.load(open(VF))
def save(v): json.dump(v, open(VF, "w"), indent=2); open(VF, "a").write("\n")

def stamp(v):
    # the repo root needs its own .toc: the CurseForge packager looks for <package-as>/<package-as>.toc
    p = os.path.join(ROOT, "AddonSuite3000.toc")
    t = open(p, encoding="utf-8").read()
    t = re.sub(r"^## Version:.*$", "## Version: " + v["bundle"], t, flags=re.M)
    open(p, "w", encoding="utf-8", newline="\n").write(put_listing(t, "AddonSuite3000"))
    for a, ver in v["addons"].items():
        p = os.path.join(ROOT, a, a + ".toc")
        t = open(p, encoding="utf-8").read()
        t = re.sub(r"^## Version:.*$", "## Version: " + ver, t, flags=re.M)
        if a == "MageSuite":
            if "## X-Bundle-Version:" in t: t = re.sub(r"^## X-Bundle-Version:.*$", "## X-Bundle-Version: " + v["bundle"], t, flags=re.M)
            else: t = t.replace("## Version: " + ver, "## Version: %s\n## X-Bundle-Version: %s" % (ver, v["bundle"]))
        open(p, "w", encoding="utf-8", newline="\n").write(put_listing(t, a))

def check(v):
    ch = open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read()
    if not re.search(r"^## v" + re.escape(v["bundle"]) + r"\b", ch, re.M):
        sys.exit("CHANGELOG.md has no heading '## v%s'. Add the changelog entry first." % v["bundle"])
    for a, ver in v["addons"].items():
        t = open(os.path.join(ROOT, a, a + ".toc"), encoding="utf-8").read()
        m = re.search(r"^## Version:\s*(\S+)", t, re.M)
        if not m or m.group(1) != ver: sys.exit("%s.toc version mismatch" % a)
    check_listing(v)
    # the old Author line must never come back, and no private data in any shipped file
    bad = re.compile(r"(## Author:|proton\.me|C:\\Users|@users\.noreply|api[_-]?key|password\s*=|token\s*=\s*['\"])", re.I)
    for a in v["addons"]:
        for dp, _, fs in os.walk(os.path.join(ROOT, a)):
            for f in fs:
                txt = open(os.path.join(dp, f), encoding="utf-8", errors="ignore").read()
                if bad.search(txt): sys.exit("possible private data in %s/%s" % (os.path.relpath(dp, ROOT), f))
    for rel in repo_dev():                       # the development files that go into the repo get the same check
        if rel.lower().endswith((".py", ".lua", ".md", ".json")):
            txt = open(os.path.join(ROOT, rel), encoding="utf-8", errors="ignore").read()
            if bad.search(txt): sys.exit("possible private data in " + rel)

def genlog():
    """MageSuite/ChangelogData.lua: the newest releases from CHANGELOG.md, shown by the Changelog button in the suite window."""
    txt = open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read()
    rel = []
    for blk in re.split(r"^## ", txt, flags=re.M)[1:]:
        head, _, body = blk.partition("\n")
        m = re.match(r"v([\d.]+)(?:\s*-\s*(\S+))?", head.strip())
        if not m: continue
        items = [l[2:].strip() for l in body.splitlines() if l.startswith("- ")]
        rel.append((m.group(1), m.group(2), items))
    q = lambda s: '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'
    out = ["-- generated by release.py from CHANGELOG.md. Do not edit by hand.", "MageSuite = MageSuite or {}", "MageSuite.changelog = {"]
    for ver, date, items in rel[:6]:
        out.append("  { v = %s, date = %s, items = {" % (q(ver), q(date) if date else "nil"))
        out += ["    " + q(i) + "," for i in items]
        out.append("  } },")
    out.append("}")
    open(os.path.join(ROOT, "MageSuite", "ChangelogData.lua"), "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")

def build(v):
    when = datetime.datetime(2026, 1, 1, 12, 0, 0)
    def add(z, path, arc):
        zi = zipfile.ZipInfo(arc, date_time=when.timetuple()[:6]); zi.compress_type = zipfile.ZIP_DEFLATED
        zi.external_attr = 0o644 << 16
        z.writestr(zi, open(path, "rb").read())
    folders = list(v["addons"])
    def files_of(a):
        for dp, _, fs in os.walk(os.path.join(ROOT, a)):
            for f in sorted(fs): yield os.path.join(dp, f)
    # MageSuite carries CHANGELOG.md inside its folder (the CurseForge zip may have no loose root files)
    # remove zips of earlier versions so only the current one is left
    for f in os.listdir(ROOT):
        if re.match(r"AddonSuite3000-(Bundle|Repo)(-v[\d.]+)?\.zip$", f): os.remove(os.path.join(ROOT, f))
    names = (BUNDLE_ZIP.format(v=v["bundle"]), REPO_ZIP.format(v=v["bundle"]))
    for name, extra in ((names[0], False), (names[1], True)):
        out = os.path.join(ROOT, name)
        with zipfile.ZipFile(out, "w") as z:
            if extra:
                for f in REPO_FILES + repo_dev():
                    if os.path.exists(os.path.join(ROOT, f)): add(z, os.path.join(ROOT, f), f)
            for a in folders:
                for p in files_of(a): add(z, p, os.path.relpath(p, ROOT).replace(os.sep, "/"))
    zb = zipfile.ZipFile(os.path.join(ROOT, names[0]))
    loose = [n for n in zb.namelist() if "/" not in n]
    if loose: sys.exit("loose files at the top level of the bundle: %s" % loose)
    print("built %s and %s" % names)

def main(a):
    v = load()
    if not a or a[0] == "status":
        print("bundle", v["bundle"], v.get("date", ""))
        for k, x in v["addons"].items(): print("  %-16s %s" % (k, x))
    elif a[0] == "set" and len(a) == 3 and a[1] in v["addons"]:
        v["addons"][a[1]] = a[2]; save(v); print(a[1], "->", a[2])
    elif a[0] == "bundle" and len(a) >= 2:
        v["bundle"] = a[1]; v["date"] = a[2] if len(a) > 2 else datetime.date.today().isoformat(); save(v); print("bundle ->", a[1])
    elif a[0] == "build":
        stamp(v); check(v)
        # keep the changelog copy inside MageSuite in step with the root one
        open(os.path.join(ROOT, "MageSuite", "CHANGELOG.md"), "w", encoding="utf-8", newline="\n").write(open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read())
        genlog()
        build(v)
    else: print(__doc__)

if __name__ == "__main__": main(sys.argv[1:])
