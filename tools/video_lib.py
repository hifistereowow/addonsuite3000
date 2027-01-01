"""The engine for the class videos (Paladin Seals, the warlock addons): scenes drawn from the widget simulation, a female synthetic voice (Kokoro),
the same song as the first demo video with the music dipping under the voice, captions in the same pill style, cross-fades.

A scene is a dict made with scene(): the narration it plays (item, seconds after the scene starts), its captions, and make(), which returns
frame(t) -> float RGB (H x W x 3, 0..1) for t seconds after the scene started.  Frames are asked for in time order, so a scene may drive a simulation.

    python3 -I tools/video_class.py paladin [out folder]       (video_class.py makes the scenes and calls build() here)

Needs: lupa, numpy, opencv-python, pillow, soundfile, scipy, kokoro-onnx (+ the Kokoro model and voices files), ffmpeg, the Inter font, the song.
The paths of the song and the Kokoro files are set with VIDEO_SONG and KOKORO_DIR.
"""
import os, sys, json, math, subprocess, time, hashlib, re
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFilter
import gallery_art as ga
from gallery_art import over, screen, shadow, glass, text_at, rr_mask, neon, neon_box

W, H, FPS = 1920, 1080, 30
SONG = os.environ.get('VIDEO_SONG', '/home/claude/vid2/song.mp3')                # "Starry Night Mall" by OpenMindAudio (Pixabay)
KOKORO_DIR = os.environ.get('KOKORO_DIR', '/home/claude/vid2/tts')               # kokoro-v1.0.onnx and voices-v1.0.bin
VOICE = os.environ.get('VOICE', 'af_heart')
XF = 0.45                                                                         # cross-fade between scenes, seconds
CONTENT = (96, 190, 1824, 884)                                                    # where the live pictures go: x0, y0, x1, y1
PINK, CYAN = (1.0, 0.3, 0.65), (0.4, 0.95, 1.0)


# ------------------------------------------------------------------------------------------------------------------ the narration
def synth(narration, outdir):
    """narration: {key: [(text, speed), ...]} -> outdir/n_<key>.wav (24 kHz mono) and the lengths {key: seconds}.  A key that was made before with the
    same text, speeds and voice is kept (the voice is slow on two cores)."""
    import soundfile as sf
    os.makedirs(outdir, exist_ok=True)
    dpath = outdir + '/durations.json'
    dur = json.load(open(dpath)) if os.path.exists(dpath) else {}
    SR = 24000
    k = None

    def trim(x, thr=10 ** (-46 / 20), keep=0.03):
        idx = np.where(np.abs(x) > thr)[0]
        if len(idx) == 0:
            return x
        return x[max(0, idx[0] - int(keep * SR)):min(len(x), idx[-1] + int(keep * SR))]
    for key, sents in narration.items():
        sig = hashlib.sha1(json.dumps([VOICE, sents]).encode()).hexdigest()[:12]
        wav = '%s/n_%s.wav' % (outdir, key)
        if os.path.exists(wav) and dur.get(key + '#sig') == sig and key in dur:
            continue
        if k is None:
            from kokoro_onnx import Kokoro
            k = Kokoro(KOKORO_DIR + '/kokoro-v1.0.onnx', KOKORO_DIR + '/voices-v1.0.bin')
        parts = []
        for i, (txt, spd) in enumerate(sents):
            s, sr = k.create(txt, voice=VOICE, speed=float(spd), lang='en-us')
            assert sr == SR, sr
            parts.append(trim(np.asarray(s, np.float32)))
            if i < len(sents) - 1:                          # a short pause after a comma, a longer one after a full stop
                gap = 0.16 if txt.rstrip().endswith(',') else (0.34 if txt.rstrip().endswith('.') else 0.26)
                parts.append(np.zeros(int(gap * SR), np.float32))
        y = np.concatenate(parts)
        sf.write(wav, y, SR)
        dur[key] = round(len(y) / SR, 3)
        dur[key + '#sig'] = sig
        json.dump(dur, open(dpath, 'w'), indent=1)
        print('  voice %-10s %.2fs' % (key, dur[key]), flush=True)
    return {a: b for a, b in dur.items() if '#' not in a and a in narration}


def segments(path, min_gap=0.1):
    """where the sentences of a narration file are: [(start, end), ...] in seconds (the pauses between them are exact silence)"""
    import soundfile as sf
    x, sr = sf.read(path, dtype='float32')
    z = (x == 0).astype(np.int8)
    d = np.diff(np.concatenate([[0], z, [0]]))
    starts, ends = np.where(d == 1)[0], np.where(d == -1)[0]
    gaps = [(a, b) for a, b in zip(starts, ends) if (b - a) / sr >= min_gap]
    segs, pos = [], 0
    for a, b in gaps:
        if a > pos:
            segs.append((pos / sr, a / sr))
        pos = b
    if pos < len(x):
        segs.append((pos / sr, len(x) / sr))
    return segs


# ------------------------------------------------------------------------------------------------------------------ pieces of the picture
_pill_cache = {}


def caption_pill(text, size=38):
    """the caption of the first demo video: a dark violet pill with a pink-to-cyan ring; returns (rgb 0..1, alpha 0..1)"""
    key = (text, size)
    if key in _pill_cache:
        return _pill_cache[key]
    S = 2
    fnt = ga.font(size * S, 'SemiBold')
    tw = fnt.getlength(text)
    asc, desc = fnt.getmetrics()
    padx, pady = int(size * 0.97 * S), int(size * 0.43 * S)
    w, h = int(tw + 2 * padx), int(asc + desc + 2 * pady)
    sh = int(size * 0.67 * S)
    img = Image.new('RGBA', (w + 2 * sh, h + 2 * sh), (0, 0, 0, 0))
    shd = Image.new('L', img.size, 0)
    ImageDraw.Draw(shd).rounded_rectangle([sh, sh + 6 * S, sh + w, sh + h + 6 * S], radius=h // 2, fill=150)
    shd = shd.filter(ImageFilter.GaussianBlur(9 * S))
    img.paste((0, 0, 0, 255), (0, 0), shd)
    pil = Image.new('L', img.size, 0)
    ImageDraw.Draw(pil).rounded_rectangle([sh, sh, sh + w, sh + h], radius=h // 2, fill=255)
    img.paste(Image.new('RGBA', img.size, (20, 6, 44, 222)), (0, 0), pil)
    bw = max(2, int(size * 0.066 * S))
    inner = Image.new('L', img.size, 0)
    ImageDraw.Draw(inner).rounded_rectangle([sh + bw, sh + bw, sh + w - bw, sh + h - bw], radius=h // 2 - bw, fill=255)
    ring = np.clip(np.asarray(pil).astype(np.int16) - np.asarray(inner).astype(np.int16), 0, 255).astype(np.uint8)
    gx = np.linspace(0, 1, img.size[0], dtype=np.float32)[None, :, None]
    grad = np.array([255, 45, 149], np.float32) * (1 - gx) + np.array([0, 229, 255], np.float32) * gx
    grad = np.broadcast_to(grad, (img.size[1], img.size[0], 3)).astype(np.uint8)
    img.paste(Image.fromarray(grad, 'RGB').convert('RGBA'), (0, 0), Image.fromarray(ring))
    ImageDraw.Draw(img).text((sh + w / 2, sh + h / 2), text, font=fnt, fill=(255, 255, 255, 255), anchor='mm')
    img = img.resize((img.size[0] // S, img.size[1] // S), Image.LANCZOS)
    arr = np.asarray(img).astype(np.float32)
    out = (arr[..., :3] / 255.0, arr[..., 3] / 255.0)
    _pill_cache[key] = out
    return out


def card(img, r=22):
    """a picture of a widget as a rounded dark card with a faint neon edge -> (rgb, mask)"""
    h, w = img.shape[:2]
    m = rr_mask(w, h, r)
    inner = np.zeros((h, w), np.float32)
    inner[2:h - 2, 2:w - 2] = rr_mask(w - 4, h - 4, max(2, r - 2))
    ring = np.clip(m - inner, 0, 1)
    col = ga.border_gradient(w, h, PINK, CYAN) * 0.55
    return (img * (1 - ring[..., None]) + col * ring[..., None]).astype(np.float32), m


def put_card(dst, img, cx, cy, glow=True, r=22):
    """lay a widget picture on the stage with its shadow and edge glow, centred on (cx, cy); returns its box (x, y, w, h)"""
    h, w = img.shape[:2]
    x, y = int(round(cx - w / 2)), int(round(cy - h / 2))
    rgb, m = card(img, r)
    shadow(dst, x, y, w, h, r, grow=8, dy=18, k=0.7, blur=28)
    over(dst, rgb, m, x, y)
    if glow:
        edge = np.clip(m - np.pad(rr_mask(w - 8, h - 8, max(2, r - 4)), 4), 0, 1)
        gl = np.zeros((h + 80, w + 80, 3), np.float32)
        gl[40:40 + h, 40:40 + w] = ga.border_gradient(w, h, PINK, CYAN) * edge[..., None]
        screen(dst, cv2.GaussianBlur(gl, (0, 0), 9) * 0.9, x - 40, y - 40)
    return x, y, w, h


def callout(dst, text, target, label, color=(0.4, 0.95, 1.0), size=27, alpha=1.0, align='ma'):
    """a short label with a thin neon line to a point of the picture: target = (x, y) on the picture, label = (x, y) of the label's anchor"""
    if alpha <= 0.01:
        return
    tx, ty = target
    lx, ly = label
    c = np.array(color, np.float32)
    w = ga.text_width(text, size, 'Bold', tracking=1.5)
    bx = lx - (w / 2 if align[0] == 'm' else (0 if align[0] == 'l' else w))
    by0, by1 = ly - 8, ly + size * 1.25 + 8
    ex = min(max(tx, bx - 8), bx + w + 8)                    # the line leaves the label's top or bottom edge
    ey = by1 if ty > by1 else by0
    x0, x1 = max(0, int(min(ex, tx)) - 30), min(W, int(max(ex, tx)) + 30)
    y0, y1 = max(0, int(min(ey, ty)) - 30), min(H, int(max(ey, ty)) + 30)
    ov = np.zeros((y1 - y0, x1 - x0), np.float32)
    cv2.line(ov, (int(ex - x0), int(ey - y0)), (int(tx - x0), int(ty - y0)), 1.0, 3, cv2.LINE_AA)
    cv2.circle(ov, (int(tx - x0), int(ty - y0)), 7, 1.0, -1, cv2.LINE_AA)
    glow = cv2.GaussianBlur(ov, (0, 0), 6)
    layer = c * np.clip(glow * 1.2, 0, 1)[..., None] + np.clip(c * 1.1 + 0.15, 0, 1) * ov[..., None]
    screen(dst, layer * alpha, x0, y0)
    text_at(dst, lx, ly, text, size, 'Bold', tuple(np.clip(c * 1.1 + 0.25, 0, 1)), tracking=1.5, anchor=align, glow=tuple(c), shadow_k=0.9, alpha=alpha)


def zoom_view(img, cx, cy, width, out_w, out_h):
    """the part of img that is `width` pixels wide around (cx, cy), drawn into out_w x out_h (a smooth zoom: sub-pixel placement)"""
    s = out_w / float(width)
    src, k = img, 1
    if s < 0.5:
        k = int(round(1 / s))
        src = cv2.resize(img, (img.shape[1] // k, img.shape[0] // k), interpolation=cv2.INTER_AREA)
    s2 = s * k
    M = np.array([[s2, 0, out_w / 2 - (cx / k) * s2], [0, s2, out_h / 2 - (cy / k) * s2]], np.float32)
    return cv2.warpAffine(src, M, (out_w, out_h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def fade(t, t0, t1, d=0.3):
    """1 between t0 and t1, ramping over d seconds at both ends"""
    return ease((t - t0) / d) * ease((t1 - t) / d)


def neon_tapered(parts, size, margin=80):
    """ga.neon, with the glow faded out before the edge of its picture (its right edge is cut where the glow is still faintly lit)"""
    im = neon(parts, size)
    h, w = im.shape[:2]

    def taper(n):
        k = np.ones(n, np.float32)
        r = (np.linspace(0, 1, margin, dtype=np.float32)) ** 2 * (3 - 2 * np.linspace(0, 1, margin, dtype=np.float32))
        k[:margin] = r
        k[-margin:] = r[::-1]
        return k
    return (im * taper(w)[None, :, None] * taper(h)[:, None, None]).astype(np.float32)


# ------------------------------------------------------------------------------------------------------------------ the stage
_stage_cache = {}


def stage(cls, a, b=None, color=None, size=80):
    """the background every content scene stands on: the blurred sunset city, the class label and the neon headline"""
    key = (cls, a, b, size)
    if key not in _stage_cache:
        dst = ga.feature_scene().copy()
        col = color or ga.CLASS_COLORS.get(cls, ga.CLASS_COLORS['ALL CLASSES'])
        pw = ga.pill(dst, 96, 40, cls, col, size=22)
        parts = [(a + (' ' if b else ''), ga.PINK, ga.PINK_CORE)] + ([(b, ga.CYAN, ga.CYAN_CORE)] if b else [])
        im = neon_tapered(parts, size)
        bx0, by0, bx1, by1 = neon_box(im)
        screen(dst, im, int(96 - bx0), int(100 - by0))
        text_at(dst, W - 96, 58, 'ADDON SUITE 3000', 21, 'Bold', (0.78, 0.92, 1.0), tracking=5.0, anchor='ra', glow=(0.2, 0.7, 1.0), shadow_k=0.8)
        _stage_cache[key] = dst
    return _stage_cache[key].copy()


def black():
    return np.zeros((H, W, 3), np.float32)


# ------------------------------------------------------------------------------------------------------------------ the scenes and the timeline
def scene(id, make, narr=(), caps=(), tail=0.9, min_dur=0.0, chapter=None):
    """id; make() -> frame(t); narr: [(item, offset)], caps: [(text, t0, t1)], tail: seconds of picture after the last word"""
    return dict(id=id, make=make, narr=list(narr), caps=list(caps), tail=tail, min_dur=min_dur, chapter=chapter)


def layout(scenes, durs):
    """sets start / dur / end of every scene; every scene starts XF seconds before the one before it ends (the cross-fade)"""
    t = 0.0
    for i, sc in enumerate(scenes):
        end_words = max([off + durs[item] for item, off in sc['narr']] + [0.0])
        sc['dur'] = max(sc['min_dur'], end_words + sc['tail'])
        sc['start'] = t if i == 0 else t - XF
        sc['end'] = sc['start'] + sc['dur']
        t = sc['end']
    return t


def timeline(scenes, durs):
    total = layout(scenes, durs)
    tl = dict(total=total, fps=FPS, narration=[], chapters=[])
    for sc in scenes:
        for item, off in sc['narr']:
            tl['narration'].append(dict(item=item, t=round(sc['start'] + off, 3)))
        if sc['chapter']:
            tl['chapters'].append([sc['chapter'], round(sc['start'], 2)])
    tl['narration'].sort(key=lambda n: n['t'])
    for a, b in zip(tl['narration'], tl['narration'][1:]):
        assert b['t'] >= a['t'] + durs[a['item']] - 0.01, 'narration overlaps: %s / %s' % (a['item'], b['item'])
    return tl


def compose(scenes, frames, t, tail_fade=1.2, head_fade=0.6, total=None):
    """the picture at time t: the scene (or two scenes cross-fading), the captions, the fade from and to black"""
    act = [i for i, sc in enumerate(scenes) if sc['start'] <= t < sc['end'] + 1e-9]
    if not act:
        act = [len(scenes) - 1]
    if len(act) == 1:
        sc = scenes[act[0]]
        img = np.array(frames[act[0]](t - sc['start']), np.float32, copy=True)
    else:
        a, b = act[0], act[1]
        fa = frames[a](t - scenes[a]['start'])
        fb = frames[b](t - scenes[b]['start'])
        k = ease((t - scenes[b]['start']) / XF)
        img = fa * (1 - k) + fb * k
    for sc in scenes:
        for text, c0, c1 in sc['caps']:
            g = fade(t - sc['start'], c0, c1, 0.3)
            if g > 0.004:
                rgb, al = caption_pill(text)
                h, w = al.shape
                x, y = (W - w) // 2, H - h - 14
                over(img, rgb, al * g, x, y)
    total = total if total is not None else scenes[-1]['end']
    f = 1.0
    if t < head_fade:
        f = min(f, ease(t / head_fade))
    if t > total - tail_fade:
        f = min(f, ease((total - t) / tail_fade))
    if f < 1:
        img = img * f
    return img


def to_u8(img):
    return np.clip(img * 255.0 + 0.5, 0, 255).astype(np.uint8)


# ------------------------------------------------------------------------------------------------------------------ the sound
def mix(tl, narr_dir, out_dir, song=None):
    """the narration at its times over the song: a polished voice, the music dips 11 dB under it, fades, -16 LUFS, a limiter.  -> out_dir/mix.wav"""
    import soundfile as sf
    from scipy.signal import resample_poly
    from scipy.ndimage import maximum_filter1d
    SR = 48000
    song = song or SONG
    os.makedirs(out_dir, exist_ok=True)
    total = tl['total']
    N = int(round(total * SR))
    narr = np.zeros(N + SR, np.float32)
    for n in tl['narration']:
        x, sr = sf.read('%s/n_%s.wav' % (narr_dir, n['item']), dtype='float32')
        assert sr == 24000, sr
        y = resample_poly(x, 2, 1).astype(np.float32)
        i = int(round(n['t'] * SR))
        narr[i:i + len(y)] += y
        assert n['t'] + len(y) / SR < total - 0.2, '%s runs past the end' % n['item']
    narr = narr[:N]
    sf.write('%s/narr_raw.wav' % out_dir, narr, SR, subtype='FLOAT')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', '%s/narr_raw.wav' % out_dir, '-af',
                    'highpass=f=80,acompressor=threshold=0.125:ratio=2.4:attack=8:release=140:makeup=1.6,equalizer=f=3200:t=q:w=1.1:g=1.8,equalizer=f=250:t=q:w=1.0:g=-1.0',
                    '-ar', str(SR), '-ac', '1', '-c:a', 'pcm_f32le', '%s/narr.wav' % out_dir], check=True)
    narr, _ = sf.read('%s/narr.wav' % out_dir, dtype='float32')
    narr = narr[:N] if len(narr) >= N else np.pad(narr, (0, N - len(narr)))
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', song, '-t', '%.3f' % (total + 0.5), '-ar', str(SR), '-ac', '2', '-f', 'f32le', '-'],
                         capture_output=True, check=True).stdout
    mus = np.frombuffer(raw, np.float32).reshape(-1, 2).copy()
    mus = mus[:N] if len(mus) >= N else np.pad(mus, ((0, N - len(mus)), (0, 0)))
    t = np.arange(N) / SR
    fin = np.clip(t / 0.8, 0, 1)
    fout = np.clip((total - t) / 4.5, 0, 1)
    mus *= ((0.5 - 0.5 * np.cos(np.pi * fin)) * (0.5 - 0.5 * np.cos(np.pi * fout)))[:, None].astype(np.float32)
    k = 48                                                  # the ducking: a 1 kHz control rate
    win = int(0.05 * SR)
    sq = np.convolve(narr.astype(np.float64) ** 2, np.ones(win) / win, 'same')
    env = np.sqrt(sq)[::k]
    speech = maximum_filter1d((env > 0.004).astype(np.float64), size=int(0.55 * 1000))
    a_att = 1 - np.exp(-1 / (0.16 * 1000))
    a_rel = 1 - np.exp(-1 / (0.65 * 1000))
    sm = np.zeros_like(speech)
    v = 0.0
    for i, s in enumerate(speech):
        a = a_att if s > v else a_rel
        v += a * (s - v)
        sm[i] = v
    DEPTH_DB = 11.0
    gain = np.interp(np.arange(N), np.arange(len(sm)) * k, 10 ** (-DEPTH_DB * sm / 20)).astype(np.float32)
    vmask = np.interp(np.arange(N), np.arange(len(speech)) * k, speech) > 0.5
    v_rms = np.sqrt(np.mean(narr[vmask] ** 2))
    m_rms = np.sqrt(np.mean(mus[:int(8 * SR)] ** 2) + 1e-12)
    mus_gain = v_rms * 10 ** (-9 / 20) / m_rms             # the music sits about 9 dB under the voice
    mixed = mus * (gain * mus_gain)[:, None] + np.repeat(narr[:, None], 2, axis=1)
    sf.write('%s/mix_pre.wav' % out_dir, mixed.astype(np.float32), SR, subtype='FLOAT')

    def measure(path):
        r = subprocess.run(['ffmpeg', '-nostats', '-i', path, '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr
        m = r[r.rfind('Summary:'):]
        I = float(re.search(r'I:\s+(-?[\d.]+) LUFS', m).group(1))
        LRA = float(re.search(r'LRA:\s+(-?[\d.]+) LU', m).group(1))
        P = re.search(r'Peak:\s+(-?[\d.]+) dBFS', m)
        return I, LRA, float(P.group(1)) if P else None
    I0, _, _ = measure('%s/mix_pre.wav' % out_dir)
    g = 10 ** ((-16.0 - I0) / 20)
    sf.write('%s/mix_gain.wav' % out_dir, np.clip(mixed * g, -4, 4).astype(np.float32), SR, subtype='FLOAT')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', '%s/mix_gain.wav' % out_dir, '-af', 'alimiter=limit=0.84:attack=3:release=60:level=false',
                    '-c:a', 'pcm_s24le', '%s/mix.wav' % out_dir], check=True)
    I1, L1, P1 = measure('%s/mix.wav' % out_dir)
    stats = dict(I=I1, LRA=L1, peak=P1, voice_rms_db=float(20 * np.log10(v_rms)), duck_db=DEPTH_DB)
    json.dump(stats, open('%s/mix_stats.json' % out_dir, 'w'))
    print('  sound: %.1f LUFS, LRA %.1f, peak %s dBFS' % (I1, L1, P1), flush=True)
    return '%s/mix.wav' % out_dir


# ------------------------------------------------------------------------------------------------------------------ the picture file
def encode(scenes, tl, out_path, times=None, workers_note=''):
    """render every frame in order and pipe it to ffmpeg (H.264, yuv420p, no metadata)"""
    frames = [sc['make']() for sc in scenes]
    total = tl['total']
    n = int(round(total * FPS))
    cmd = ['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-r', str(FPS), '-i', '-',
           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-g', '60',
           '-movflags', '+faststart', '-map_metadata', '-1', '-fflags', '+bitexact', '-flags:v', '+bitexact', out_path]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    for i in range(n):
        img = compose(scenes, frames, i / FPS, total=total)
        p.stdin.write(to_u8(img).tobytes())
        if i % 150 == 0:
            print('  frame %d / %d  (%.0fs)' % (i, n, time.time() - t0), flush=True)
    p.stdin.close()
    p.wait()
    assert p.returncode == 0, 'ffmpeg failed'
    return n


def preview_frames(scenes, tl, times, out_dir, stride=0.1):
    """PNGs of the picture at the given times -- for looking at the design.  The scenes that run a simulation are rolled forward from their start."""
    os.makedirs(out_dir, exist_ok=True)
    frames = [sc['make']() for sc in scenes]
    last = {}
    outs = []
    for t in sorted(times):
        for i, sc in enumerate(scenes):
            if sc['start'] <= t < sc['end'] + 1e-9:
                tl_ = t - sc['start']
                tt = last.get(i, -stride)
                while tt + stride < tl_ - 1e-6:
                    tt += stride
                    frames[i](max(0.0, tt))
                last[i] = tl_
        img = compose(scenes, frames, t, total=tl['total'])
        p = '%s/f_%07.2f.png' % (out_dir, t)
        Image.fromarray(to_u8(img)).save(p)
        outs.append(p)
    return outs


def mux(video, audio, out_path):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', video, '-i', audio, '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k',
                    '-ar', '48000', '-movflags', '+faststart', '-map_metadata', '-1', '-fflags', '+bitexact', '-shortest', out_path], check=True)


# ------------------------------------------------------------------------------------------------------------------ the title card and the closing card
def _tiles(dst, tiles, y, tile=124, gap=56, a=1.0, glass_pad=(70, 34), label_size=22):
    """a glass bar with icon tiles (icon path, label, colour) centred at the bottom of the picture"""
    import gallery_icons as gi
    n = len(tiles)
    total = n * tile + (n - 1) * gap
    bw, bh = total + 2 * glass_pad[0], tile + 2 * glass_pad[1] + label_size + 24
    bx = int((W - bw) / 2)
    tmp = dst.copy() if a < 1 else dst
    glass(tmp, bx, y, bw, bh, r=30, alpha=0.66)
    x = bx + glass_pad[0]
    for path, label, col in tiles:
        tex = gi.texture_for(path)
        t = cv2.resize(tex, (tile, tile), interpolation=cv2.INTER_AREA)
        ty = y + glass_pad[1]
        over(tmp, t[..., :3], t[..., 3] * rr_mask(tile, tile, 20), x, ty)
        ring = np.clip(rr_mask(tile, tile, 20) - np.pad(rr_mask(tile - 6, tile - 6, 17), 3), 0, 1)
        glw = np.zeros((tile + 40, tile + 40, 3), np.float32)
        glw[20:20 + tile, 20:20 + tile] = np.array(col, np.float32) * ring[..., None]
        screen(tmp, cv2.GaussianBlur(glw, (0, 0), 5) * 0.8, x - 20, ty - 20)
        over(tmp, np.zeros((tile, tile, 3), np.float32) + np.clip(np.array(col, np.float32) * 1.1 + 0.05, 0, 1), ring, x, ty)
        text_at(tmp, x + tile / 2, ty + tile + 14, label, label_size, 'Bold', tuple(np.clip(np.array(col) * 1.15 + 0.1, 0, 1)), tracking=3.5, anchor='ma', glow=col, shadow_k=0.8)
        x += tile + gap
    if a < 1:
        dst[:] = dst * (1 - a) + tmp * a


SUITE = [('MAGE', ga.CLASS_COLORS['MAGE'], ['INV_Misc_Gem_Variety_02', 'Spell_Holy_MagicalSentry', 'INV_Scroll_03', 'INV_Misc_Food_73CinnamonRoll',
                                          'Spell_Arcane_PortalStormWind', 'Spell_Nature_Polymorph', 'INV_Wand_07']),
         ('WARLOCK', ga.CLASS_COLORS['WARLOCK'], ['Spell_Shadow_LifeDrain02', 'INV_Stone_04']),
         ('PALADIN', ga.CLASS_COLORS['PALADIN'], ['Ability_ThunderBolt']),
         ('ALL CLASSES', ga.CLASS_COLORS['ALL CLASSES'], ['INV_Misc_Spyglass_03', 'INV_Misc_Book_09', 'INV_Misc_Dust_02', 'INV_Misc_Eye_01'])]


def suite_bar(dst, y, lit, a=1.0, tile=88, gap=14, ggap=46):
    """the glass bar of the fourteen addons, grouped by class; the groups named in `lit` are bright, the others dim"""
    import gallery_icons as gi
    n = sum(len(g[2]) for g in SUITE)
    total = n * tile + sum(len(g[2]) - 1 for g in SUITE) * gap + (len(SUITE) - 1) * ggap
    bw, bh = total + 110, tile + 120
    bx = int((W - bw) / 2)
    tmp = dst.copy() if a < 1 else dst
    glass(tmp, bx, y, bw, bh, r=28, alpha=0.66)
    x = bx + 55
    for label, col, ids in SUITE:
        on = label in lit
        k = 1.0 if on else 0.38
        gx0 = x
        for name in ids:
            tex = gi.texture_for('Interface\\Icons\\' + name)
            t = cv2.resize(tex, (tile, tile), interpolation=cv2.INTER_AREA)
            ty = y + 24
            over(tmp, t[..., :3] * (0.45 + 0.55 * k), t[..., 3] * rr_mask(tile, tile, 16), x, ty)
            ring = np.clip(rr_mask(tile, tile, 16) - np.pad(rr_mask(tile - 6, tile - 6, 13), 3), 0, 1)
            c = np.array(col, np.float32)
            if on:
                glw = np.zeros((tile + 40, tile + 40, 3), np.float32)
                glw[20:20 + tile, 20:20 + tile] = c * ring[..., None]
                screen(tmp, cv2.GaussianBlur(glw, (0, 0), 5) * 0.8, x - 20, ty - 20)
            over(tmp, np.zeros((tile, tile, 3), np.float32) + np.clip(c * 1.1 + 0.05, 0, 1) * (0.5 + 0.5 * k), ring * (0.55 + 0.45 * k), x, ty)
            x += tile + gap
        x -= gap
        text_at(tmp, (gx0 + x) / 2, y + 24 + tile + 12, label, 20, 'Bold', tuple(np.clip(np.array(col) * 1.15 + 0.1, 0, 1) * (0.55 + 0.45 * k)), tracking=3.5,
                anchor='ma', glow=col if on else None, shadow_k=0.8)
        x += ggap
    if a < 1:
        dst[:] = dst * (1 - a) + tmp * a


def title_card(headline, sub, tiles, dur=7.6):
    """the opening card: the sunset city, the neon logo, the video's title, what it is about and three icon tiles -> make()"""
    def make():
        base = ga.hero_full()
        logo = neon_tapered([('Addon Suite ', ga.PINK, ga.PINK_CORE), ('3000', ga.CYAN, ga.CYAN_CORE)], 150)
        lb = neon_box(logo)
        # a soft dark band behind the words so that they read on the bright sky
        yy = np.arange(H, dtype=np.float32)[:, None, None]
        band = np.exp(-((yy - 330) / 190.0) ** 2) * 0.35
        dim = (1 - band).astype(np.float32)

        def frame(t):
            z = 1.07 - 0.04 * ease(t / dur)
            M = np.array([[z, 0, W / 2 - 960 * z], [0, z, H * 0.55 - 560 * z]], np.float32)
            img = cv2.warpAffine(base, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) * dim
            a1 = ease((t - 0.0) / 0.9)
            screen(img, logo * a1, int(W / 2 - (lb[0] + lb[2]) / 2), int(60 - lb[1] + 14 * (1 - a1)))
            a2 = ease((t - 0.7) / 0.9)
            text_at(img, W / 2, 330 + 16 * (1 - a2), headline, 112, 'ExtraBold', (1, 1, 1), tracking=7.0, anchor='ma', glow=(1.0, 0.25, 0.6), shadow_k=1.0, alpha=a2)
            a3 = ease((t - 1.3) / 0.9)
            text_at(img, W / 2, 478, sub, 38, 'SemiBold', (0.88, 0.98, 1.0), tracking=4.0, anchor='ma', glow=(0.2, 0.75, 1.0), shadow_k=1.0, alpha=a3)
            a4 = ease((t - 1.9) / 0.9)
            if a4 > 0.004:
                _tiles(img, tiles, 820, a=a4)
            return img
        return frame
    return make


def end_card(lines, lit, credits, dur=9.0):
    """the closing card: Free on CurseForge, what to search for, the bar of the fourteen addons (the groups in `lit` bright) and the credits -> make()"""
    def make():
        bg = ga.feature_scene()
        bg = (bg * 0.78).astype(np.float32)

        def frame(t):
            img = bg.copy()
            y = 130
            for i, (txt, size, weight, col, glow) in enumerate(lines):
                a = ease((t - 0.2 - 0.5 * i) / 0.8)
                text_at(img, W / 2, y + 14 * (1 - a), txt, size, weight, col, tracking=2.0 if size < 80 else 5.0, anchor='ma', glow=glow, shadow_k=1.0, alpha=a)
                y += int(size * 1.55)
            a = ease((t - 0.2 - 0.5 * len(lines)) / 0.9)
            if a > 0.004:
                suite_bar(img, 640, lit, a=a)
            for i, c in enumerate(credits):
                ac = ease((t - 1.5 - 0.3 * i) / 0.9)
                text_at(img, W / 2, 925 + i * 40, c, 25, 'Medium', (0.80, 0.84, 0.95), tracking=1.0, anchor='ma', shadow_k=0.8, alpha=0.85 * ac)
            return img
        return frame
    return make
