"""Lay repainted tiles into copies of the master chunks: inside the repainted tiles' windows the new stitch shows, outside them the
master stays pixel for pixel, with a soft fade over FADE px just outside the windows (there both show the same unchanged tiles).
Writes OUT/chunks (only chunks that changed), OUT/changed_chunks.txt and OUT/changed_tiles.txt (pyramid tiles, 'level/x_y').
usage (repo root): .venv/bin/python flyover_patch.py MASTER STITCHED OUT RUN KEYS.json [MIN_WAVE=40]
  MASTER    out_ai_x6 (read only)          STITCHED  the local stitch of the affected chunks, regraded
  RUN       the run folder with the new tries     KEYS  the repaint list; a tile counts once its chosen try is of wave MIN_WAVE or later"""
import sys, json, os, math
import numpy as np
from PIL import Image
import ai_city as A
master, stitched, out, run, keyfile = sys.argv[1:6]; wave = int(sys.argv[6]) if len(sys.argv) > 6 else 40
C, N, FADE, TILE = 4096, A.T * A.UP, 128, 512
T = json.load(open(f'{run}/state.json'))['tiles']
done = [k for k in json.load(open(keyfile)) if A.chosen(T[k]) and A.wave_of(T[k], A.chosen(T[k])) >= wave]
print(f'{len(done)} repainted tiles (chosen try of wave {wave} or later)')
meta = json.load(open(f'{master}/meta.json')); W, H = meta['width'], meta['height']; LMAX = math.ceil(math.log2(max(W, H)))
os.makedirs(f'{out}/chunks', exist_ok=True); chunks, tiles, missing = [], set(), []
by = {}
for k in done:
    x0, y0 = T[k]['x0'] * A.UP, T[k]['y0'] * A.UP
    for cx in range((x0 - FADE) // C, (x0 + N + FADE - 1) // C + 1):
        for cy in range((y0 - FADE) // C, (y0 + N + FADE - 1) // C + 1): by.setdefault((cx, cy), []).append((x0, y0))
ramp = lambda v, lo, hi: np.clip(1 - np.maximum(np.maximum(lo - v, v - (hi - 1)), 0) / FADE, 0, 1).astype(np.float32)
for (cx, cy), rects in sorted(by.items()):
    pm, ps = f'{master}/chunks/{cx}_{cy}.png', f'{stitched}/chunks/{cx}_{cy}.png'
    if not os.path.exists(pm): continue
    if not os.path.exists(ps): missing.append(f'{cx}_{cy}'); continue
    xs, ys = np.arange(C) + cx * C, np.arange(C) + cy * C; a = np.zeros((C, C), np.float32)
    for x0, y0 in rects: a = np.maximum(a, np.minimum(ramp(ys, y0, y0 + N)[:, None], ramp(xs, x0, x0 + N)[None, :]))
    m = np.asarray(Image.open(pm).convert('RGB')); s = np.asarray(Image.open(ps).convert('RGB'))
    o = (m * (1 - a[..., None]) + s * a[..., None] + 0.5).astype(np.uint8); d = (o != m).any(-1)
    if not d.any(): continue
    Image.fromarray(o).save(f'{out}/chunks/{cx}_{cy}.png', compress_level=1); chunks.append(f'{cx}_{cy}')
    if os.environ.get('PATCH_RM'): os.remove(ps)                # short of disk: the stitched chunk is not needed again
    blocks = d.reshape(C // TILE, TILE, C // TILE, TILE).any((1, 3))
    for by_, bx_ in zip(*np.nonzero(blocks)):
        tx, ty = cx * C // TILE + bx_, cy * C // TILE + by_
        for lev in range(LMAX, -1, -1): tiles.add(f'{lev}/{tx >> (LMAX - lev)}_{ty >> (LMAX - lev)}')
open(f'{out}/changed_chunks.txt', 'w').write('\n'.join(chunks) + '\n'); open(f'{out}/changed_tiles.txt', 'w').write('\n'.join(sorted(tiles)) + '\n')
print(f'{len(chunks)} chunks changed -> {out}/chunks; {len(tiles)} pyramid tiles to rebuild ({sum(t.startswith(str(LMAX) + "/") for t in tiles)} at full size, level {LMAX})')
if missing: print(f'NOT DONE: {len(missing)} chunks have repainted tiles but no stitched chunk: {missing[:20]}')
