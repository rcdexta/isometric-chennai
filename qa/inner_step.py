"""squares that survive into the finished map: for each tile, the stitched map (OUT chunks) is read over the tile's area, and
the lines where a border strip met the tile's own centre are tested where the BASE is flat open ground (grass, bare ground,
sand) on both sides. Score = median colour step across the line minus the same on parallel lines nearby; a tile with two or
more stepped sides reads as a square. Writes {RUN}/inner_step.json, worst first."""
import json, os, numpy as np
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from PIL import Image, ImageFilter
import ai_city as A
st = A.jload(f'{A.RUN}/state.json'); T = st['tiles']; n = 256; L = A.OV * n // A.T; C = 4096; N = A.T * A.UP
FLAT = np.array([[219, 213, 199], [217, 209, 191], [239, 223, 174], [226, 206, 154], [166, 198, 158], [156, 199, 122], [142, 202, 110]], np.float32)
@lru_cache(maxsize=40)
def chunk(cx, cy):
    p = f'{A.OUT}/chunks/{cx}_{cy}.png'; return Image.open(p).convert('RGB') if os.path.exists(p) else None
def stitched(t):
    x0, y0 = t['x0'] * A.UP, t['y0'] * A.UP; im = Image.new('RGB', (N, N))
    for cx in range(x0 // C, (x0 + N - 1) // C + 1):
        for cy in range(y0 // C, (y0 + N - 1) // C + 1):
            c = chunk(cx, cy)
            if c is None: return None
            im.paste(c, (cx * C - x0, cy * C - y0))
    return im
def one(k):
    t = T[k]; c = A.chosen(t)
    if not c or A.wave_of(t, c) < 1: return None
    sides = c['border'] if 'border' in c else (t.get('border') or [])
    im = stitched(t) if sides else None
    if im is None: return None
    b = np.asarray(A.base_crop(t['x0'], t['y0'], A.T, A.T).resize((n, n), Image.BOX)).astype(np.float32)
    flat = (np.abs(b[:, :, None, :] - FLAT[None, None]).sum(-1) < 26).any(-1)
    a = np.asarray(im.resize((n, n), Image.BOX).filter(ImageFilter.GaussianBlur(2))).astype(np.float32)
    steps = []
    for s in sides:
        A_, F_ = (a, flat) if s in ('left', 'right') else (a.transpose(1, 0, 2), flat.T)
        line = L if s in ('left', 'top') else n - L; rows = slice(L + 6, n - L - 6)
        ok = F_[rows, line - 12:line + 12].mean(1) > 0.92
        if ok.sum() < 30: continue
        def step(x): return np.abs(A_[rows, x - 9:x - 3].mean(1) - A_[rows, x + 3:x + 9].mean(1)).sum(-1)[ok]
        steps.append(float(np.median(step(line)) - max(np.median(step(line - 20)), np.median(step(line + 20)))))
    if not steps: return None
    steps.sort(reverse=True)
    return dict(k=k, step=round(steps[0], 1), second=round(steps[1], 1) if len(steps) > 1 else 0.0, wave=A.wave_of(t, c))
keys = sorted(T, key=lambda k: (T[k]['j'] // 4, T[k]['i']))                    # walk chunk rows so the cache holds
with ThreadPoolExecutor(1) as ex: res = [r for r in ex.map(one, keys) if r]
res.sort(key=lambda r: -(r['step'] + r['second'])); json.dump(res, open(f'{A.RUN}/inner_step.json', 'w'), indent=0)
v = np.array([r['step'] for r in res]); s2 = np.array([r['second'] for r in res])
print(len(res), 'tiles on open ground; worst side 50/90/99th', np.percentile(v, [50, 90, 99]).round(1).tolist(), '| one side >12:', (v > 12).sum(), '| two sides >12 (a square):', (s2 > 12).sum(), '| two sides >8:', (s2 > 8).sum())
for k in ('168_121', '81_144', '80_144'):
    r = next((r for r in res if r['k'] == k), None); print(' ', k, r and (r['step'], r['second']), 'rank', next((i for i, r in enumerate(res) if r['k'] == k), None))
