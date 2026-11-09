"""Drift checks for AI-redrawn tiles against the procedural input they were drawn from."""
import numpy as np
from PIL import Image, ImageFilter

N = 128   # analysis grid (8 input px / 16 output px per cell)

def grid(img):
    return np.asarray(img.convert('RGB').resize((N, N), Image.BOX)).astype(int)

def grow(mask, px):
    return np.asarray(Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(2 * px + 1))) > 0

def shrink(mask, px):
    return ~grow(~mask, px)

def is_water(a):   # blue sea and rivers, or the dark green-teal water of temple tanks
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    return ((b - r > 45) & (b > 110)) | ((g - r > 18) & (b - r > 18) & (b > 70) & (r < 120))
def is_grass(a): return (a[..., 1] > a[..., 0] + 12) & (a[..., 1] > a[..., 2] + 20)
def is_sand(a): return (a[..., 0] > 200) & (a[..., 1] > 185) & (a[..., 0] - a[..., 2] > 45)
def grass_ok(a):   # green, or worn brown earth / dirt paths
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    return ((g > r + 2) & (g > b + 8)) | ((r >= g) & (g > b) & (r - b > 35) & (r < 215))
def sand_ok(a):
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    return (r > 175) & (g > 150) & (r - b > 30)

def check(src, out, centre_only=False):
    """returns dict of drift measures and an overall ok flag"""
    s, a = grid(src), grid(out)
    live = ~grow((np.abs(s - np.array([207, 201, 188])).sum(-1) < 8), 1)   # off-map area is masked out at stitch time
    w = is_water(s)
    invented = float((is_water(a) & ~grow(w, 3) & live).mean())
    core = shrink(w, 2)
    lost = float((core & ~is_water(a)).sum() / core.sum()) if core.mean() > 0.02 else 0.0
    res = dict(invented_water=invented, lost_water=lost)
    for name, base_fn, ok_fn in (('grass', is_grass, grass_ok), ('sand', is_sand, sand_ok)):
        region = shrink(base_fn(s), 2) & live
        res[f'{name}_built'] = float((region & ~ok_fn(a)).sum() / region.sum()) if region.mean() > 0.03 else 0.0
    # laziness: share of 16 px blocks whose colour barely moved (centre only when the borders were given as finished art)
    a4 = np.asarray(src.convert('RGB').resize((256, 256), Image.BOX)).astype(np.float32)
    o4 = np.asarray(out.convert('RGB').resize((256, 256), Image.BOX)).astype(np.float32)
    lv = np.abs(a4 - np.array([207, 201, 188])).sum(-1) > 8
    if centre_only:
        c = np.zeros_like(lv); c[64:192, 64:192] = True; lv &= c
    d = np.abs(o4 - a4).mean(-1).reshape(64, 4, 64, 4).mean((1, 3)); lvb = lv.reshape(64, 4, 64, 4).mean((1, 3)) > 0.5
    res['untouched'] = float((d[lvb] < 6).mean()) if lvb.mean() > 0.05 else 0.0
    # surface-specific laziness: flat placeholder water and sand are the most visible leftovers
    sb = a4.reshape(64, 4, 64, 4, 3).mean((1, 3))
    for name, fn in (('water', is_water), ('sand', is_sand)):
        reg = fn(sb) & lvb
        res[f'{name}_untouched'] = float((d[reg] < 6).mean()) if reg.sum() > 0.03 * reg.size else 0.0
    res['ok'] = (res['invented_water'] < 0.01 and res['lost_water'] < 0.35 and res['grass_built'] < 0.22 and res['sand_built'] < 0.22
                 and res['untouched'] < 0.30 and res['water_untouched'] < 0.5 and res['sand_untouched'] < 0.5)
    res['score'] = (res['invented_water'] * 3 + res['lost_water'] + res['grass_built'] + res['sand_built'] + res['untouched']
                    + 0.5 * (res['water_untouched'] + res['sand_untouched']))
    return res


def surface_lazy(base, art):
    """share of sand / water blocks (16 px, judged on the procedural render) whose colour barely moved.
    base: procedural crop; art: AI art of the same area, any scale. Returns (sand share, water share), None if absent."""
    w, h = base.size; n0, n1 = max(1, h // 16), max(1, w // 16)
    b = np.asarray(base.convert('RGB').resize((n1 * 4, n0 * 4), Image.BOX)).astype(np.float32)
    o = np.asarray(art.convert('RGB').resize((n1 * 4, n0 * 4), Image.BOX)).astype(np.float32)
    d = np.abs(o - b).mean(-1).reshape(n0, 4, n1, 4).mean((1, 3))
    bb = b.reshape(n0, 4, n1, 4, 3).mean((1, 3))
    live = np.abs(bb - np.array([207, 201, 188])).sum(-1) > 8
    out = []
    for fn in (is_sand, is_water):
        reg = fn(bb) & live
        out.append(float((d[reg] < 6).mean()) if reg.sum() > max(8, 0.03 * reg.size) else None)
    return tuple(out)
