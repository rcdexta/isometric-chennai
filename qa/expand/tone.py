"""Tone steps on tile borders across every surface (roads, paving, roofs), on finished art chunks. Nothing paid, no network.

A repainted tile shows a shade paler or darker than the art around it, and the change sits on the tile lattice as a straight
line (rc, 22 Nov 2026, Chennai Central: the flyover repaint of waves 40 and 41). ground.py closes such steps on open ground
before the regrade. This pass works on finished chunks and on grey surfaces of every kind: next to each lattice line it compares
the dark greys (asphalt, shade) and the light greys (paving, walls, roofs) of the two sides, each with its own kind, and ramps
every pixel on both sides towards the tone between them, fading out over RAMP px. A side outside the windows of the KEYS tiles
stays as it is and the other side comes all the way. A border whose two kinds of grey disagree, or with too few grey pixels, is
left alone: there the content differs, not the tone.

usage (repo root): AI_BASE=out_x6t AI_RUN=ai_run_x6m AI_DATA=data_x6t PYTHONPATH=. .venv/bin/python qa/expand/tone.py VIEW OUT KEYS.json [CHUNKS.txt]
  VIEW  art folder to read      OUT  folder for the chunks that change      KEYS  tiles whose windows may change      CHUNKS  only these"""
import sys, json, os
import numpy as np
from PIL import Image
from concurrent.futures import ProcessPoolExecutor
import ai_city as A
from ai_checks import is_water
sys.path.insert(0, 'qa/expand'); import ground as G
C, B0, B1, RAMP, DARK, LIGHT, FEW, MIN, CLIP = 4096, 3, 51, 256, 125, 150, 900, 0.02, 0.3
def greys(a):                                       # a band of pixels (n, 3) -> its dark greys and its light greys
    lo, hi = a.min(-1), a.max(-1); g = a[(hi - lo < 30) & (lo > 35) & ~is_water(a[None])[0]]; lum = g.mean(-1)
    return g[lum < DARK], g[lum >= LIGHT]
def step(L, R):
    """two bands across a line -> (log step per channel for dark greys, for light greys, their median tones) or None"""
    out = []
    for l, r in zip(greys(L), greys(R)):
        if len(l) < FEW or len(r) < FEW: out.append(None); continue
        ml, mr = np.median(l, 0), np.median(r, 0); out.append((np.log(mr / ml), float((ml.mean() + mr.mean()) / 2)))
    if out[0] is None and out[1] is None: return None
    if out[0] and out[1] and abs(out[0][0].mean() - out[1][0].mean()) > 0.10 + 0.5 * max(abs(out[0][0].mean()), abs(out[1][0].mean())): return None   # the two kinds disagree
    return out
def measure(args):
    view, key = args; cx, cy = map(int, key.split('_')); a = np.asarray(Image.open(f'{view}/chunks/{key}.png').convert('RGB')).astype(np.float32)
    sx, sy = G.spans(cx * C), G.spans(cy * C); res = []
    for arr, s1, s2, cell in ((a, sx, sy, lambda i: lambda j: ((i - 1, j), (i, j))), (a.transpose(1, 0, 2), sy, sx, lambda i: lambda j: ((j, i - 1), (j, i)))):
        for i, x, _ in s1[1:]:
            for j, p, q in s2:
                if q - p < 256: continue             # a border cut short by the chunk's edge: too little to judge
                st = step(arr[p:q, x - B1:x - B0].reshape(-1, 3), arr[p:q, x + B0:x + B1].reshape(-1, 3))
                if st: res.append((*cell(i)(j), st, q - p))
    edge = {'l': a[:, B0:B1].astype(np.uint8), 'r': a[:, C - B1:C - B0].astype(np.uint8), 't': a[B0:B1].transpose(1, 0, 2).astype(np.uint8), 'b': a[C - B1:C - B0].transpose(1, 0, 2).astype(np.uint8)}
    return key, res, edge
def gains(lum, d):
    """the log gain of a pixel of tone lum (rows x cols) for a border's step d = (dark, light): between the two kinds of grey the gain runs straight"""
    dk, lt = d
    if dk is None: return lt[0][None, None, :] * np.ones(lum.shape + (1,), np.float32)
    if lt is None: return dk[0][None, None, :] * np.ones(lum.shape + (1,), np.float32)
    f = np.clip((lum - dk[1]) / max(lt[1] - dk[1], 1), 0, 1)[..., None]
    return dk[0][None, None, :] * (1 - f) + lt[0][None, None, :] * f
def apply(args):
    view, out, key, V, H = args; cx, cy = map(int, key.split('_'))
    if not V and not H: return key, 0.0
    a = np.asarray(Image.open(f'{view}/chunks/{key}.png').convert('RGB')).astype(np.float32); L = np.zeros((C, C, 3), np.float32)
    tp = 0.5 * (1 + np.cos(np.pi * (np.arange(RAMP) + 0.5) / RAMP)); soft = np.minimum(np.arange(1, 97) / 96, 1)
    for lines, arr, Lv, o0, p0 in ((V, a, L, cx * C, cy * C), (H, a.transpose(1, 0, 2), L.transpose(1, 0, 2), cy * C, cx * C)):
        for v, segs in lines.items():
            x = v - o0
            for p, q, d, cA, cB in segs:
                ia, ib = max(p - p0, 0), min(q - p0, C)
                if ib <= ia: continue
                n = ib - ia; along = np.minimum(np.minimum(np.arange(n) + (ia + p0 - p), (q - p0 - ia) - np.arange(n) - 1 + 0), 95); ea = soft[np.clip(along, 0, 95)][:, None, None]   # eased in at both ends of the border
                a0, b1 = max(0, x - RAMP), min(C, x + RAMP)
                if x > a0 and cA: Lv[ia:ib, a0:x] += cA * gains(arr[ia:ib, a0:x].mean(-1), d) * tp[:x - a0][::-1][None, :, None] * ea
                if b1 > x and cB: Lv[ia:ib, x:b1] -= cB * gains(arr[ia:ib, x:b1].mean(-1), d) * tp[:b1 - x][None, :, None] * ea
    res = a * np.exp(np.clip(L, -CLIP, CLIP)); res[is_water(a)] = a[is_water(a)]
    os.makedirs(f'{out}/chunks', exist_ok=True); Image.fromarray((res + 0.5).clip(0, 255).astype(np.uint8)).save(f'{out}/chunks/{key}.png', compress_level=1)
    return key, float(np.abs(res - a).mean())
def gather(got, view):
    B, edges = {}, {k: e for k, _, e in got}
    def add(a, b, st, n):
        if (a, b) not in B or n > B[(a, b)][1]: B[(a, b)] = (st, n)          # a border cut by a chunk edge: its longer part speaks for it
    for key, res, _ in got:
        for a, b, st, n in res: add(a, b, st, n)
        cx, cy = map(int, key.split('_'))
        for nb, mine, theirs, v, sp, cell in ((f'{cx + 1}_{cy}', 'r', 'l', (cx + 1) * C, G.spans(cy * C), lambda i: lambda j: ((i - 1, j), (i, j))),
                                              (f'{cx}_{cy + 1}', 'b', 't', (cy + 1) * C, G.spans(cx * C), lambda i: lambda j: ((j, i - 1), (j, i)))):
            if nb in edges and v % G.ST in (0, G.OV):
                for j, p, q in sp:
                    if q - p < 256: continue
                    st = step(edges[key][mine][p:q].reshape(-1, 3).astype(np.float32), edges[nb][theirs][p:q].reshape(-1, 3).astype(np.float32))
                    if st: add(*cell(G.idx(v))(j), st, q - p)
    return B
size = lambda st: float(np.mean([abs(s[0].mean()) for s in st if s]))
if __name__ == '__main__':
    view, out, keyfile = sys.argv[1:4]; T = json.load(open(f'{A.RUN}/state.json'))['tiles']; keys_t = json.load(open(keyfile))
    free = {(2 * T[k]['i'] + a, 2 * T[k]['j'] + b) for k in keys_t for a in range(3) for b in range(3)}
    keys = sorted({f'{cx}_{cy}' for k in keys_t for cx in range((T[k]['x0'] * 2 - RAMP) // C, (T[k]['x0'] * 2 + 2048 + RAMP - 1) // C + 1) for cy in range((T[k]['y0'] * 2 - RAMP) // C, (T[k]['y0'] * 2 + 2048 + RAMP - 1) // C + 1)})
    keys = [k for k in keys if os.path.exists(f'{view}/chunks/{k}.png')]
    if len(sys.argv) > 4: want = set(open(sys.argv[4]).read().split()); keys = [k for k in keys if k in want]
    W = int(os.environ.get('AI_WORKERS', '8'))
    with ProcessPoolExecutor(W) as ex: B = gather(list(ex.map(measure, [(view, k) for k in keys])), view)
    V, H, used = {}, {}, []
    for (a, b), (st, n) in B.items():
        cA, cB = ((0.5, 0.5) if b in free else (1.0, 0.0)) if a in free else (0.0, 1.0) if b in free else (0.0, 0.0)
        if cA + cB == 0: continue
        used.append(size(st))
        if size(st) < MIN: continue
        if a[1] == b[1]: V.setdefault(G.start(b[0]), []).append((G.start(a[1]), G.start(a[1] + 1), st, cA, cB))
        else: H.setdefault(G.start(b[1]), []).append((G.start(a[0]), G.start(a[0] + 1), st, cA, cB))
    print(f'{len(keys)} chunks, {len(used)} borders judged on the KEYS tiles; step before: median {np.median(used):.3f}, 90th {np.percentile(used, 90):.3f}, 99th {np.percentile(used, 99):.3f}; '
          f'{sum(len(s) for s in V.values()) + sum(len(s) for s in H.values())} borders to ramp', flush=True)
    def part(d, o0): return {v: s for v, s in d.items() if o0 <= v <= o0 + C}
    with ProcessPoolExecutor(W) as ex: done = list(ex.map(apply, [(view, out, k, part(V, int(k.split('_')[0]) * C), part(H, int(k.split('_')[1]) * C)) for k in keys]))
    ch = [k for k, d in done if d > 0]; open(f'{out}/changed_chunks.txt', 'w').write('\n'.join(ch) + '\n')
    print(f'{len(ch)} of {len(done)} chunks changed, mean change in those {np.mean([d for _, d in done if d > 0] or [0]):.2f}', flush=True)
    mixed = lambda k: f'{out}/chunks/{k}.png' if os.path.exists(f'{out}/chunks/{k}.png') else f'{view}/chunks/{k}.png'
    os.makedirs(f'{out}.check/chunks', exist_ok=True)
    for k in keys:
        if not os.path.lexists(f'{out}.check/chunks/{k}.png'): os.symlink(os.path.abspath(os.path.realpath(mixed(k))), f'{out}.check/chunks/{k}.png')
    with ProcessPoolExecutor(W) as ex: B2 = gather(list(ex.map(measure, [(f'{out}.check', k) for k in keys])), f'{out}.check')
    after = [size(st) for (a, b), (st, n) in B2.items() if a in free or b in free]
    print(f'step after: median {np.median(after):.3f}, 90th {np.percentile(after, 90):.3f}, 99th {np.percentile(after, 99):.3f} ({len(after)} borders)')
    import shutil; shutil.rmtree(f'{out}.check')
