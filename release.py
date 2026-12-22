#!/usr/bin/env python3
"""Addon Suite 3000 release helper. versions.json is the single source of truth.

  python3 release.py status                 show the bundle and addon versions
  python3 release.py set <Addon> <ver>      change one addon version
  python3 release.py bundle <ver> [date]    change the bundle version
  python3 release.py build                  stamp the .toc files, check the changelog, build both zips
"""
import json, re, sys, os, zipfile, datetime

ROOT = os.path.dirname(os.path.abspath(__file__))
VF = os.path.join(ROOT, "versions.json")
BUNDLE_ZIP = "AddonSuite3000-Bundle-v{v}.zip"   # the bundle version is part of the file name and also inside the .toc files
REPO_ZIP = "AddonSuite3000-Repo-v{v}.zip"
REPO_FILES = [".gitignore", ".pkgmeta", "README.md", "CHANGELOG.md", "versions.json", "release.py", "AddonSuite3000.toc", "assets/readme-banner.png"]

def load(): return json.load(open(VF))
def save(v): json.dump(v, open(VF, "w"), indent=2); open(VF, "a").write("\n")

def stamp(v):
    # the repo root needs its own .toc: the CurseForge packager looks for <package-as>/<package-as>.toc
    p = os.path.join(ROOT, "AddonSuite3000.toc")
    t = open(p, encoding="utf-8").read()
    open(p, "w", encoding="utf-8", newline="\n").write(re.sub(r"^## Version:.*$", "## Version: " + v["bundle"], t, flags=re.M))
    for a, ver in v["addons"].items():
        p = os.path.join(ROOT, a, a + ".toc")
        t = open(p, encoding="utf-8").read()
        t = re.sub(r"^## Version:.*$", "## Version: " + ver, t, flags=re.M)
        if a == "MageSuite":
            if "## X-Bundle-Version:" in t: t = re.sub(r"^## X-Bundle-Version:.*$", "## X-Bundle-Version: " + v["bundle"], t, flags=re.M)
            else: t = t.replace("## Version: " + ver, "## Version: %s\n## X-Bundle-Version: %s" % (ver, v["bundle"]))
        open(p, "w", encoding="utf-8", newline="\n").write(t)

def check(v):
    ch = open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read()
    if not re.search(r"^## v" + re.escape(v["bundle"]) + r"\b", ch, re.M):
        sys.exit("CHANGELOG.md has no heading '## v%s'. Add the changelog entry first." % v["bundle"])
    for a, ver in v["addons"].items():
        t = open(os.path.join(ROOT, a, a + ".toc"), encoding="utf-8").read()
        m = re.search(r"^## Version:\s*(\S+)", t, re.M)
        if not m or m.group(1) != ver: sys.exit("%s.toc version mismatch" % a)
    # the old Author line must never come back, and no private data in any shipped file
    bad = re.compile(r"(## Author:|proton\.me|C:\\Users|@users\.noreply|api[_-]?key|password\s*=|token\s*=\s*['\"])", re.I)
    for a in v["addons"]:
        for dp, _, fs in os.walk(os.path.join(ROOT, a)):
            for f in fs:
                txt = open(os.path.join(dp, f), encoding="utf-8", errors="ignore").read()
                if bad.search(txt): sys.exit("possible private data in %s/%s" % (os.path.relpath(dp, ROOT), f))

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
                for f in REPO_FILES:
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
        build(v)
    else: print(__doc__)

if __name__ == "__main__": main(sys.argv[1:])
