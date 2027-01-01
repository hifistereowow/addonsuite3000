"""Fetches the game's own icon files that the gallery pictures, the videos and the thumbnails draw (gallery_icons.py).

The icons are files of the game: they are not part of this repository and not part of any package.  This script only puts the ones that the
pictures need (64 px PNG files, one per icon) into a folder on this computer, named in lower case.  The folder is read by gallery_icons.py
(WOW_ICONS, default /home/claude/work/icons); without it the pictures use painted stand-ins.

    python3 -I tools/fetch_game_icons.py [icon folder]

The names come from gallery_icons.py (the items, spells and slots it maps) and from every icon path that the addon files and the scripts
in tools/ write out.  The files come from a public copy of the game's interface textures: the classic set first, the current one for a
name that the classic set does not have.  (It needs git and a connection to github.com.)
"""
import os, re, sys, glob, subprocess, tempfile, urllib.request, urllib.error
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import gallery_icons as gi

REPO = 'https://github.com/Gethe/wow-ui-textures'
RAW = 'https://raw.githubusercontent.com/Gethe/wow-ui-textures/%s/ICONS/%s'
BRANCHES = ('classic', 'live')
PATH_RE = re.compile(r'Interface\\{1,4}Icons\\{1,4}([A-Za-z0-9_]+)')
MOCK_RE = re.compile(r'^(gem|stone|spell|item|SLOT|SCROLL|WATER|FOOD|GEM|STONE)[_]?[A-Za-z0-9]*$')


def written_names():
    """the icon names that the addons and the scripts write out as an icon path"""
    names = set()
    files = glob.glob(ROOT + '/*/*.lua') + glob.glob(ROOT + '/*/*.toc') + [f for f in glob.glob(HERE + '/*.py') if not os.path.basename(f).startswith('tests_')] + glob.glob(HERE + '/*.lua')
    for f in files:
        try:
            text = open(f, encoding='utf-8', errors='replace').read()
        except OSError:
            continue
        for n in PATH_RE.findall(text):
            if not MOCK_RE.match(n) and not n.lower().endswith('_'):
                names.add(n)
    return names


def listing(branch, work):
    """{lower-case name: file name} of the icons of a branch (the tree only; no file is downloaded)"""
    d = os.path.join(work, branch)
    subprocess.run(['git', 'clone', '--depth', '1', '--filter=blob:none', '--no-checkout', '--branch', branch, REPO + '.git', d],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300)
    out = subprocess.run(['git', '-C', d, 'ls-tree', '-r', '--name-only', 'HEAD'], check=True, capture_output=True, text=True, timeout=300).stdout
    res = {}
    for line in out.splitlines():
        if line.startswith('ICONS/') and line.upper().endswith('.PNG'):
            f = line[len('ICONS/'):]
            res[f[:-4].lower()] = f
    return res


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else gi.ICON_DIR
    os.makedirs(out, exist_ok=True)
    names = sorted(gi.needed_names() | written_names(), key=str.lower)
    have = {f[:-4].lower() for f in os.listdir(out) if f.lower().endswith('.png')}
    todo = [n for n in names if n.lower() not in have]
    print('%d icon names, %d already in %s' % (len(names), len(names) - len(todo), out))
    if not todo:
        return 0
    missing = []
    with tempfile.TemporaryDirectory() as work:
        lists = {b: listing(b, work) for b in BRANCHES}
        for n in todo:
            for b in BRANCHES:
                f = lists[b].get(n.lower())
                if not f:
                    continue
                try:
                    data = urllib.request.urlopen(RAW % (b, urllib.request.quote(f)), timeout=60).read()
                except (urllib.error.URLError, OSError) as e:
                    print('  %s: %s' % (n, e))
                    continue
                if data[:8] != b'\x89PNG\r\n\x1a\n':
                    print('  %s: not a PNG' % n)
                    continue
                with open(os.path.join(out, n.lower() + '.png'), 'wb') as fh:
                    fh.write(data)
                print('  %-34s %s' % (n, b))
                break
            else:
                missing.append(n)
    if missing:
        print('not in the public set (painted stand-ins are used): ' + ', '.join(missing))
    return 0


if __name__ == '__main__':
    sys.exit(main())
