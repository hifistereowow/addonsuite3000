import numpy as np, cv2, cairocffi as cairo
from scipy import ndimage

W, H, S = 780, 600, 2
PW, PH = W * S, H * S
HZ = 532                      # horizon (logical px)
SUN = (390.0, 468.0, 92.0)    # sun centre x, y, radius (logical)

def hexc(h):
    h = h.lstrip('#'); return tuple(int(h[i:i+2], 16) / 255.0 for i in (0, 2, 4))

def lin(c):
    c = np.asarray(c, dtype=np.float32)
    return np.power(np.clip(c, 0, None), 2.2)

def srgb(x):
    return np.power(np.clip(x, 0, 1), 1 / 2.2)

def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)

def grid(w=PW, h=PH, s=S):
    xs = (np.arange(w, dtype=np.float32) + 0.5) / s
    ys = (np.arange(h, dtype=np.float32) + 0.5) / s
    return np.meshgrid(xs, ys)           # xx, yy (logical coordinates)

def blur(img, sigma):
    """Gaussian blur, sigma in device px. Fast for big sigma."""
    if sigma <= 0.3: return img
    if sigma > 10:
        f = int(sigma / 5)
        small = cv2.resize(img, (img.shape[1] // f, img.shape[0] // f), interpolation=cv2.INTER_AREA)
        small = cv2.GaussianBlur(small, (0, 0), sigma / f)
        return cv2.resize(small, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_CUBIC)
    return cv2.GaussianBlur(img, (0, 0), sigma)

def new_surface(w=PW, h=PH):
    return cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)

def surf_to_array(surf):
    surf.flush()
    h, w = surf.get_height(), surf.get_width()
    a = np.frombuffer(surf.get_data(), np.uint8).reshape(h, surf.get_stride() // 4, 4)[:, :w].astype(np.float32) / 255.0
    return a[..., [2, 1, 0, 3]].copy()      # premultiplied RGBA, sRGB values

def cairo_layer(draw, w=PW, h=PH, scale=S):
    surf = new_surface(w, h)
    ctx = cairo.Context(surf)
    ctx.scale(scale, scale)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    draw(ctx)
    return surf_to_array(surf)

def to_lin(p):
    """premultiplied sRGB RGBA -> premultiplied linear RGBA"""
    a = p[..., 3:4]
    rgb = np.where(a > 1e-4, p[..., :3] / np.maximum(a, 1e-4), 0)
    return np.concatenate([np.power(rgb, 2.2) * a, a], -1)

def over(dst, src):
    a = src[..., 3:4]
    out = dst.copy()
    out[..., :3] = src[..., :3] + dst[..., :3] * (1 - a)
    out[..., 3:4] = a + dst[..., 3:4] * (1 - a)
    return out

def add(dst, rgb, k=1.0):
    dst[..., :3] += rgb[..., :3] * k
    return dst

def tonemap(rgb, white=3.0, contrast=1.06):
    rgb = np.clip(rgb, 0, None)
    out = rgb * (1 + rgb / (white * white)) / (1 + rgb)
    out = np.power(np.clip(out, 0, 1), 1 / 2.2)
    # gentle S curve
    out = np.clip((out - 0.5) * contrast + 0.5, 0, 1)
    return out

def dither(img, rng, amount=1.2):
    n = (rng.random(img.shape[:2] + (1,), dtype=np.float32) + rng.random(img.shape[:2] + (1,), dtype=np.float32) - 1.0) * amount / 255.0
    return np.clip(img + n, 0, 1)

def save_rgb(path, arr, quality=92):
    a = (np.clip(arr, 0, 1) * 255 + 0.5).astype(np.uint8)
    if path.endswith('.jpg'):
        cv2.imwrite(path, a[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, quality, cv2.IMWRITE_JPEG_OPTIMIZE, 1])
    else:
        cv2.imwrite(path, a[..., ::-1])

def save_rgba(path, premul_lin=None, straight_srgb=None):
    """save RGBA png. Pass either premultiplied linear or straight sRGB rgba"""
    if premul_lin is not None:
        a = premul_lin[..., 3:4]
        rgb = np.where(a > 1e-4, premul_lin[..., :3] / np.maximum(a, 1e-4), 0)
        rgb = srgb(rgb)
        arr = np.concatenate([rgb, a], -1)
    else:
        arr = straight_srgb
    a8 = (np.clip(arr, 0, 1) * 255 + 0.5).astype(np.uint8)
    cv2.imwrite(path, a8[..., [2, 1, 0, 3]])

def fbm(shape_xy, rng, octaves=5, base=(4, 4), persistence=0.5, size=256):
    """tileable-ish value noise sampled at float coords. shape_xy = (X, Z) float arrays."""
    X, Z = shape_xy
    total = np.zeros(X.shape, np.float32); amp = 1.0; norm = 0.0
    for o in range(octaves):
        grid_ = rng.random((size, size)).astype(np.float32)
        fx, fz = base[0] * (2 ** o), base[1] * (2 ** o)
        v = ndimage.map_coordinates(grid_, [(Z * fz) % size, (X * fx) % size], order=3, mode='grid-wrap')
        total += v * amp; norm += amp; amp *= persistence
    return total / norm
