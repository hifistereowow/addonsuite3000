"""Run the Addon Suite 3000 Lua against a small widget simulation and draw what it would show."""
import os, re, sys, math
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont
from lupa.lua51 import LuaRuntime, lua_type

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MEDIA = ROOT + '/MageSuite/Media/'
FONT = '/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf'
FONTB = '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'
_fonts = {}


def font(size, bold=False):
    k = (round(size * 4), bold)
    if k not in _fonts:
        _fonts[k] = ImageFont.truetype(FONTB if bold else FONT, max(1.0, float(size)))
    return _fonts[k]


def strip(s):
    s = re.sub(r'\|H[^|]*\|h(.*?)\|h', r'\1', s)
    return re.sub(r'\|T.*?\|t', '', re.sub(r'\|r', '', re.sub(r'\|c[0-9a-fA-F]{8}', '', s)))


def measure(text, size, flags=''):
    lines = text.split('\n')
    f = font(float(size) * 0.96)
    return max(f.getlength(l) for l in lines) if lines else 0


def wrap_lines(text, size, width):
    f = font(float(size) * 0.96)
    out = []
    for para in text.split('\n'):
        words = para.split(' ')
        cur = ''
        for w in words:
            t = (cur + ' ' + w) if cur else w
            if f.getlength(t) <= width or not cur:
                cur = t
            else:
                out.append(cur); cur = w
        out.append(cur)
    return out


def py_lines(text, size, width):
    return len(wrap_lines(text, size, width))


def tolua(lt):
    """convert a lupa table to python"""
    if lua_type(lt) != 'table':
        return lt
    keys = list(lt.keys())
    if keys and all(isinstance(k, (int, float)) for k in keys) and sorted(keys) == list(range(1, len(keys) + 1)):
        return [tolua(lt[k]) for k in range(1, len(keys) + 1)]
    return {k: tolua(v) for k, v in lt.items()}


class Sim:
    def __init__(self, bundle='2.3.0'):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        g = self.lua.globals()
        g.PY_MEASURE = measure
        g.PY_LINES = py_lines
        g.BUNDLE = bundle
        self.lua.execute(open(HERE + '/wowstub.lua').read())
        self.tex = {}

    def load(self, path, name=None):
        src = open(path, encoding='utf-8').read()
        self.lua.globals().SRC = src
        r = self.lua.execute("local f,e=loadstring(SRC,'%s'); if not f then return e end; local ok,err=pcall(f); if ok then return nil end; return err" % (name or os.path.basename(path)))
        if r:
            raise RuntimeError('%s: %s' % (path, r))

    def run(self, code):
        return self.lua.execute(code)

    def dump(self):
        items, ties = self.lua.eval('DUMP')()
        return tolua(items) or [], tolua(ties) or []

    def missing(self):
        return tolua(self.lua.eval('MISSING')) or {}

    def texture(self, path):
        if path in self.tex:
            return self.tex[path]
        p = str(path).replace('\\', '/')                     # (a number is a file id: drawn as a stand-in icon)
        m = re.search(r'(MageSuite|MageLibrary)/Media/(.+)$', p)
        t = None
        if m:
            f = ROOT + '/' + m.group(1) + '/Media/' + m.group(2)
            if not os.path.exists(f):
                f = f + '.tga'
            t = np.asarray(Image.open(f).convert('RGBA')).astype(np.float32) / 255.0
        elif 'WHITE8X8' in p:
            t = np.ones((8, 8, 4), np.float32)
        else:
            t = np.zeros((16, 16, 4), np.float32); t[...] = (0.55, 0.45, 0.35, 1); t[4:12, 4:12] = (0.8, 0.7, 0.5, 1)
        self.tex[path] = t
        return t

    def render(self, window, scale=2, bg=(0.05, 0.02, 0.12), items=None):
        wl, wt, wr, wb = window
        Wp, Hp = int(round((wr - wl) * scale)), int(round((wb - wt) * scale))
        cv = np.zeros((Hp, Wp, 3), np.float32)
        cv[:] = bg
        items = items if items is not None else self.dump()[0]
        for it in items:
            x0, y0 = (it['l'] - wl) * scale, (it['t'] - wt) * scale
            x1, y1 = (it['r'] - wl) * scale, (it['b'] - wt) * scale
            if x1 <= x0 or y1 <= y0:
                continue
            cx0, cy0, cx1, cy1 = 0, 0, Wp, Hp
            if it.get('clip'):
                c = it['clip']
                cx0, cy0 = max(cx0, (c[0] - wl) * scale), max(cy0, (c[1] - wt) * scale)
                cx1, cy1 = min(cx1, (c[2] - wl) * scale), min(cy1, (c[3] - wt) * scale)
            ix0, iy0 = int(math.floor(max(x0, cx0))), int(math.floor(max(y0, cy0)))
            ix1, iy1 = int(math.ceil(min(x1, cx1))), int(math.ceil(min(y1, cy1)))
            if ix1 <= ix0 or iy1 <= iy0:
                continue
            a_reg = it.get('a', 1.0)
            if it['k'] == 'tex':
                self._tex(cv, it, x0, y0, x1, y1, ix0, iy0, ix1, iy1, a_reg)
            else:
                self._txt(cv, it, scale, wl, wt, ix0, iy0, ix1, iy1, a_reg)
        return cv

    def _tex(self, cv, it, x0, y0, x1, y1, ix0, iy0, ix1, iy1, a_reg):
        ys, xs = np.mgrid[iy0:iy1, ix0:ix1].astype(np.float32)
        px, py = xs + 0.5, ys + 0.5
        sx = (px - x0) / (x1 - x0)
        sy = (py - y0) / (y1 - y0)
        inside = ((px >= x0) & (px <= x1) & (py >= y0) & (py <= y1)).astype(np.float32)
        vc = it.get('vc') or [1, 1, 1, 1]
        if it.get('tpl'):
            rgb = np.zeros(sx.shape + (3,), np.float32); rgb[...] = (0.1, 1, 0.1); a = np.full(sx.shape, 0.6 * a_reg, np.float32)
        elif it.get('grad'):
            o, mn, mx = it['grad']
            t = sx if o == 'HORIZONTAL' else (1 - sy)
            t = np.clip(t, 0, 1)[..., None]
            mn, mx = np.array(mn, np.float32), np.array(mx, np.float32)
            col = mn * (1 - t) + mx * t
            rgb = col[..., :3] * np.array(vc[:3], np.float32)
            a = col[..., 3] * vc[3] * a_reg
        elif it.get('col'):
            c = it['col']
            rgb = np.zeros(sx.shape + (3,), np.float32); rgb[...] = np.array(c[:3], np.float32) * np.array(vc[:3], np.float32)
            a = np.full(sx.shape, c[3] * vc[3] * a_reg, np.float32)
        else:
            tex = self.texture(it['file'])
            th, tw = tex.shape[:2]
            tc = it.get('tc')
            if not tc:
                tc = [0, 1, 0, 1]
            if len(tc) == 4:
                l, r, t_, b = tc
                ulx, uly, llx, lly, urx, ury = l, t_, l, b, r, t_
            else:
                ulx, uly, llx, lly, urx, ury = tc[0], tc[1], tc[2], tc[3], tc[4], tc[5]
            u = ulx + sx * (urx - ulx) + sy * (llx - ulx)
            v = uly + sx * (ury - uly) + sy * (lly - uly)
            mapx = (u * tw - 0.5).astype(np.float32)
            mapy = (v * th - 0.5).astype(np.float32)
            smp = cv2.remap(tex, mapx, mapy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            rgb = smp[..., :3] * np.array(vc[:3], np.float32)
            a = smp[..., 3] * vc[3] * a_reg
        a = a * inside
        if it.get('desat'):
            rgb = np.repeat((rgb @ np.array([0.299, 0.587, 0.114], np.float32))[..., None], 3, axis=2)
        reg = cv[iy0:iy1, ix0:ix1]
        if it.get('blend') == 'ADD':
            reg += rgb * a[..., None]
        else:
            reg[:] = rgb * a[..., None] + reg * (1 - a[..., None])
        np.clip(reg, 0, 4, out=reg)

    def _txt(self, cv, it, scale, wl, wt, ix0, iy0, ix1, iy1, a_reg):
        text = it['text']
        size = float(it['size'])
        bold = False
        col = it.get('col') or [1, 1, 1, 1]
        # colour runs
        runs = []
        pos = 0
        cur = None
        for m in re.finditer(r'\|c([0-9a-fA-F]{2})([0-9a-fA-F]{6})|\|r|\|T.*?\|t|\|H[^|]*\|h|\|h', text):
            if m.start() > pos:
                runs.append((text[pos:m.start()], cur))
            if m.group(0).startswith('|c'):
                h = m.group(2)
                cur = (int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255)
            elif m.group(0) == '|r':
                cur = None
            pos = m.end()
        if pos < len(text):
            runs.append((text[pos:], cur))
        plain = ''.join(r[0] for r in runs)
        width = (it['r'] - it['l'])
        lines = wrap_lines(plain, size, width) if it.get('wrap') else plain.split('\n')
        lh = size * 1.17 + (it.get('spacing') or 0)
        f = font(size * 0.96 * scale)
        outline = 'OUTLINE' in (it.get('flags') or '')
        x0, y0 = (it['l'] - wl) * scale, (it['t'] - wt) * scale
        total_h = lh * len(lines)
        h = (it['b'] - it['t'])
        yoff = max(0, (h - total_h) / 2) if (it.get('jv') in (None, 'MIDDLE') and h > total_h) else 0
        # draw per character onto a layer covering the whole (unclipped) text box, then cut out the visible part
        bx0, by0 = int(math.floor(x0)) - 4, int(math.floor(y0)) - 4
        bw = int(math.ceil((it['r'] - it['l']) * scale)) + 12
        bh = int(max(math.ceil((it['b'] - it['t']) * scale), total_h * scale)) + 12
        if bw <= 0 or bh <= 0 or bw > 5000 or bh > 5000:
            return
        full = Image.new('RGBA', (bw, bh), (0, 0, 0, 0))
        d = ImageDraw.Draw(full)
        colors = []
        for t, c in runs:
            colors += [c] * len(t)
        idx = 0
        for li, line in enumerate(lines):
            lw = f.getlength(line) / scale
            jh = it.get('jh') or 'CENTER'
            if jh == 'LEFT':
                lx = 0
            elif jh == 'RIGHT':
                lx = width - lw
            else:
                lx = (width - lw) / 2
            x = x0 + lx * scale - bx0
            y = y0 + (yoff + li * lh) * scale - by0
            start = plain.find(line, idx) if line else idx
            if start < 0:
                start = idx
            for ci, ch in enumerate(line):
                c = colors[start + ci] if start + ci < len(colors) else None
                rgb = c or (col[0], col[1], col[2])
                fill = (int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255), int(255 * (col[3] if len(col) > 3 else 1)))
                if outline:
                    d.text((x, y), ch, font=f, fill=fill, stroke_width=1, stroke_fill=(0, 0, 0, 220))
                else:
                    d.text((x, y), ch, font=f, fill=fill)
                x += f.getlength(ch)
            idx = start + len(line)
        img = Image.new('RGBA', (ix1 - ix0, iy1 - iy0), (0, 0, 0, 0))
        img.paste(full, (bx0 - ix0, by0 - iy0))
        arr = np.asarray(img).astype(np.float32) / 255.0
        a = arr[..., 3:4] * a_reg
        reg = cv[iy0:iy1, ix0:ix1]
        reg[:] = arr[..., :3] * a + reg * (1 - a)


def save(cv, path):
    Image.fromarray(np.clip(cv * 255 + 0.5, 0, 255).astype(np.uint8)).save(path)
