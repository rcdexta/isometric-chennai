"""Open ground in one tone across tile borders, on freshly stitched chunks, before the regrade. Nothing paid, no network.

One tile paints bare ground dark grey where the next paints it cream, and a second-pass tile copies its neighbours' art into its
border strips and paints its own centre in another tone. Both leave a straight step on the tile lattice (the lines where tile
windows begin and end: every 1536 px of art, and 512 px after each). The regrade evens only light ground, and its tone
reference blurs across the step, so a line stays.

This pass works on ground-like art on the base's bare ground only: buildings, roads, trees and people stay as drawn.
  1 measure  the step of ground tone across every lattice line, per lattice cell border (a 32 px band on each side).
  2 ramps    at each border with a step, the ground on both sides is brought to the tone between them, the change fading out
             over RAMP px into each cell. Where one side is outside the windows of the KEYS tiles (the old city), that side stays
             as it is and the other side comes all the way.
  3 lift     open land whose lit ground is still darker than the common tone is brightened to it, smoothly. Only where much of
             the neighbourhood is open ground: the shade between the houses of a dense quarter stays.
A global solve (one gain per cell that closes every step) was tried first and left more step than it removed: the art's tone
drifts inside a cell, so the borders do not agree with one another.

usage (repo root): AI_BASE=out_x6t AI_RUN=ai_run_x6m AI_DATA=data_x6t PYTHONPATH=. .venv/bin/python qa/expand/ground.py RAW OUT KEYS.json
  RAW   stitched chunks before the regrade (out_ai_x6t_stitch)      OUT   the same chunks with the ground evened (others linked)
Then: AI_OUT=OUT .venv/bin/python ai_city.py regrade, and qa/expand/patch.py OUT ..."""
import sys, json, os
import numpy as np
from PIL import Image, ImageFilter
from concurrent.futures import ProcessPoolExecutor
import ai_city as A
C, N, ST, OV = 4096, A.T * A.UP, (A.T - A.OV) * A.UP, A.OV * A.UP
FLOOR, B0, B1, RAMP, SIG, HI = int(os.environ.get('GROUND_FLOOR', 80)), 3, 35, 256, 80, 1.9
def idx(v): return 2 * (v // ST) + (1 if v % ST >= OV else 0)          # lattice interval that holds coordinate v
def start(i): return (i // 2) * ST + (OV if i % 2 else 0)
def spans(o0):                                                          # the intervals inside a chunk: (index, from, to) in chunk px
    out, i = [], idx(o0)
    while start(i) < o0 + C: out.append((i, max(start(i), o0) - o0, min(start(i + 1), o0 + C) - o0)); i += 1
    return out
def load(raw, key):
    """a chunk's art, and where it is ground-like art on the base's bare ground (0..1)"""
    cx, cy = map(int, key.split('_')); X0, Y0 = cx * C, cy * C
    canvas = np.asarray(Image.open(f'{raw}/chunks/{key}.png').convert('RGB')).astype(np.float32)
    P = 64; bx0, by0, bs = X0 // A.UP, Y0 // A.UP, C // A.UP
    bp = np.asarray(A.base_crop(bx0 - P, by0 - P, bs + 2 * P, bs + 2 * P)).astype(np.float32)
    near = lambda c, tol: np.abs(bp - np.array(c, np.float32)).sum(-1) < tol
    g = Image.fromarray((near((219, 213, 199), 16) | near((217, 209, 191), 16)).astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5))
    bm = np.asarray(g.crop((P, P, P + bs, P + bs)).resize((C, C), Image.BILINEAR).filter(ImageFilter.GaussianBlur(2))).astype(np.float32) / 255
    plain = np.abs(canvas - np.asarray(Image.fromarray(bp[P:P + bs, P:P + bs].astype(np.uint8)).resize((C, C), Image.NEAREST)).astype(np.float32)).max(-1) <= 2   # the render itself: the ring, never art
    r_, g_, b_ = canvas[..., 0], canvas[..., 1], canvas[..., 2]
    sandlike = (r_ > 150) & (r_ - b_ > 35) & (r_ - b_ < 140) & (g_ > r_ * 0.7) & (g_ < r_ * 0.97)
    like = (canvas.min(-1) > FLOOR) & (canvas.max(-1) - canvas.min(-1) < 45) & ~sandlike & ~plain
    w = bm * np.asarray(Image.fromarray((like * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1))).astype(np.float32) / 255
    return canvas, w
def side(lum, ok, c0, c1):                                              # per row: mean ground tone in columns c0:c1, and how many px
    o = ok[:, c0:c1]; n = o.sum(1); return (lum[:, c0:c1] * o).sum(1) / np.maximum(n, 1), n
def steps(mL, nL, mR, nR, sy, cell):                                    # per cell border along the line: median log step, rows
    good = (nL >= 10) & (nR >= 10); d = np.log(np.maximum(mR, 1) / np.maximum(mL, 1)); res = []
    for j, a, b in sy:
        g = good[a:b]
        if g.sum() >= 24: res.append((*cell(j), float(np.clip(np.median(d[a:b][g]), -0.7, 0.7)), int(g.sum())))
    return res
def measure(args):
    raw, key = args; cx, cy = map(int, key.split('_')); canvas, w = load(raw, key)
    lum, ok = canvas.mean(-1), w > 0.5; sx, sy = spans(cx * C), spans(cy * C); res, edge = [], {}
    for L, O, s1, s2, cell in ((lum, ok, sx, sy, lambda i: lambda j: ((i - 1, j), (i, j))), (lum.T, ok.T, sy, sx, lambda i: lambda j: ((j, i - 1), (j, i)))):
        for i, a, b in s1[1:]: res += steps(*side(L, O, a - B1, a - B0), *side(L, O, a + B0, a + B1), s2, cell(i))
    for name, L, O in (('l', lum, ok), ('t', lum.T, ok.T)):             # bands along the chunk's own edges, paired with the next chunk by the caller
        edge[name] = side(L, O, B0, B1); edge[{'l': 'r', 't': 'b'}[name]] = side(L, O, C - B1, C - B0)
    cells = {}
    for i, a, b in sx:
        for j, c, d in sy:
            v = lum[c:d:4, a:b:4][ok[c:d:4, a:b:4]]
            if len(v) >= 50: cells[(i, j)] = (float(np.percentile(v, 75)), len(v))
    return key, res, {k: (m.astype(np.float32), n.astype(np.int32)) for k, (m, n) in edge.items()}, cells
def ramps(L, o0, p0, lines):
    """adds the ramps of the lines that run along axis 0 to L (log gain). lines: {coordinate: [(from, to, step, share before, share after)]}"""
    pad = 256; g = np.exp(-np.arange(-144, 145) ** 2 / (2 * 48.0 ** 2)); g /= g.sum(); tp = 0.5 * (1 + np.cos(np.pi * (np.arange(RAMP) + 0.5) / RAMP))
    for v, segs in lines.items():
        x = v - o0
        if x < 0 or x > C: continue
        prof = np.zeros((2, C + 2 * pad), np.float32)
        for a, b, D, cA, cB in segs:
            ia, ib = max(a - p0 + pad, 0), min(b - p0 + pad, C + 2 * pad)
            if ib > ia: prof[0, ia:ib] = cA * D; prof[1, ia:ib] = -cB * D
        pA, pB = (np.convolve(q, g, 'same')[pad:pad + C] for q in prof)      # the step eased along the line, so two borders in a row meet softly
        a0, b1 = max(0, x - RAMP), min(C, x + RAMP)
        if x > a0: L[:, a0:x] += pA[:, None] * tp[:x - a0][::-1][None, :]
        if b1 > x: L[:, x:b1] += pB[:, None] * tp[:b1 - x][None, :]
def apply(args):
    raw, out, key, V, H, lit = args; cx, cy = map(int, key.split('_')); dst = f'{out}/chunks/{key}.png'
    if os.path.lexists(dst): os.remove(dst)
    canvas, w = load(raw, key)
    if w.max() <= 0.01: os.link(f'{raw}/chunks/{key}.png', dst); return key, 0.0
    L = np.zeros((C, C), np.float32); ramps(L, cx * C, cy * C, V); ramps(L.T, cy * C, cx * C, H)
    res = canvas * (1 + (np.exp(L) - 1) * w)[..., None]
    gb = lambda a: np.asarray(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(SIG))).astype(np.float32)
    lum = res.mean(-1); cover = gb(w * 255) / 255; mean = gb(lum * w) / np.maximum(cover, 0.02)
    w2 = w * (lum >= mean * 0.97); c2 = gb(w2 * 255) / 255; ref = gb(lum * w2) / np.maximum(c2, 0.01)      # the lit ground near each pixel: the brighter half, so shade does not count
    G = np.where(c2 > 0.02, np.clip(0.97 * lit / np.maximum(ref, 1), 1, HI), 1)
    G = 1 + (G - 1) * np.clip((cover - 0.25) / 0.35, 0, 1)
    res = res * (1 + (G - 1) * w)[..., None]
    Image.fromarray((res + 0.5).clip(0, 255).astype(np.uint8)).save(dst, compress_level=1)
    return key, float(np.abs(res - canvas).mean())
def gather(got):
    """the cell borders of every chunk as one list {(cell before, cell after): (step, rows)}, and the lit tone of the ground"""
    E, cells, edges = [], {}, {k: e for k, _, e, _ in got}
    for key, res, _, cs in got:
        E += res; cx, cy = map(int, key.split('_'))
        for c, (p, n) in cs.items(): q = cells.get(c, (0.0, 0)); cells[c] = ((q[0] * q[1] + p * n) / (q[1] + n), q[1] + n)
        for nb, mine, theirs, v, sp, cell in ((f'{cx + 1}_{cy}', 'r', 'l', (cx + 1) * C, spans(cy * C), lambda i: lambda j: ((i - 1, j), (i, j))),
                                              (f'{cx}_{cy + 1}', 'b', 't', (cy + 1) * C, spans(cx * C), lambda i: lambda j: ((j, i - 1), (j, i)))):
            if nb in edges and v % ST in (0, OV): E += steps(*edges[key][mine], *edges[nb][theirs], sp, cell(idx(v)))   # a chunk edge that is a lattice line
    B = {}
    for a, b, d, n in E: q = B.get((a, b), (0.0, 0)); B[(a, b)] = ((q[0] * q[1] + d * n) / (q[1] + n), q[1] + n)       # a border cut by a chunk edge: its two parts as one
    return B, float(np.median([p for p, n in cells.values() if n >= 4000]))
if __name__ == '__main__':
    raw, out, keyfile = sys.argv[1:4]; T = json.load(open(f'{A.RUN}/state.json'))['tiles']
    free = {(2 * T[k]['i'] + a, 2 * T[k]['j'] + b) for k in json.load(open(keyfile)) for a in range(3) for b in range(3)}
    keys = sorted(f[:-4] for f in os.listdir(f'{raw}/chunks') if f.endswith('.png') and not f.endswith('.tmp.png'))
    with ProcessPoolExecutor(int(os.environ.get('AI_WORKERS', '8'))) as ex: B, lit = gather(list(ex.map(measure, [(raw, k) for k in keys])))
    V, H, used = {}, {}, []
    for (a, b), (d, n) in B.items():
        cA, cB = ((0.5, 0.5) if b in free else (1.0, 0.0)) if a in free else (0.0, 1.0) if b in free else (0.0, 0.0)
        if cA + cB == 0: continue
        used.append(abs(d))
        if abs(d) < 0.012: continue
        if a[1] == b[1]: V.setdefault(start(b[0]), []).append((start(a[1]), start(a[1] + 1), d, cA, cB))        # side by side: a line that runs down
        else: H.setdefault(start(b[1]), []).append((start(a[0]), start(a[0] + 1), d, cA, cB))
    print(f'{len(keys)} chunks, {len(B)} cell borders, {len(used)} of them on the KEYS tiles; lit ground tone {lit:.0f}; step before: median {np.median(used):.3f}, '
          f'90th {np.percentile(used, 90):.3f}, 99th {np.percentile(used, 99):.3f}', flush=True)
    os.makedirs(f'{out}/chunks', exist_ok=True)
    def part(d, o0): return {v: s for v, s in d.items() if o0 <= v <= o0 + C}
    with ProcessPoolExecutor(int(os.environ.get('AI_WORKERS', '8'))) as ex:
        done = list(ex.map(apply, [(raw, out, k, part(V, int(k.split('_')[0]) * C), part(H, int(k.split('_')[1]) * C), lit) for k in keys]))
    for f in ('meta.json',):
        if os.path.exists(f'{raw}/{f}') and not os.path.lexists(f'{out}/{f}'): os.link(f'{raw}/{f}', f'{out}/{f}')
    print(f'{sum(d > 0 for _, d in done)} of {len(done)} chunks changed, mean change in those {np.mean([d for _, d in done if d > 0] or [0]):.2f}', flush=True)
    with ProcessPoolExecutor(int(os.environ.get('AI_WORKERS', '8'))) as ex: B2, _ = gather(list(ex.map(measure, [(out, k) for k in keys])))
    after = [abs(d) for (a, b), (d, n) in B2.items() if a in free or b in free]
    print(f'step after: median {np.median(after):.3f}, 90th {np.percentile(after, 90):.3f}, 99th {np.percentile(after, 99):.3f} ({len(after)} borders)')
