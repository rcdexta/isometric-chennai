"""Lay a trial stitch of a repainted cluster inside the old city into the current art. Over the whole window of each repainted
tile the new stitch shows, with a soft fade over FADE px just outside it; everywhere else the current art stays pixel for pixel.
(patch.py keeps the current art inside every old tile's window, which is right for an expansion and leaves stale strips here.)
Writes only chunks that change. Nothing is relinked: ai_x6t_view is changed by hand after the publish.
usage (repo root): AI_BASE=out_x6t AI_RUN=ai_run_x6m AI_DATA=data_x6t PYTHONPATH=. .venv/bin/python qa/expand/cluster_layin.py STITCHED OUT KEYS.json MIN_WAVE"""
import sys, json, os
import numpy as np
from PIL import Image
import ai_city as A
stitched, out, keyfile, wave = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
MASTER, C, N, FADE = 'ai_x6t_view', 4096, A.T * A.UP, 128
T = A.jload(f'{A.RUN}/state.json')['tiles']
done = [k for k in json.load(open(keyfile)) if A.wave_of(T[k], A.chosen(T[k])) >= wave]
ramp = lambda v, lo, hi: np.clip(1 - np.maximum(np.maximum(lo - v, v - (hi - 1)), 0) / FADE, 0, 1).astype(np.float32)
os.makedirs(f'{out}/chunks', exist_ok=True); changed = {}
for f in sorted(os.listdir(f'{stitched}/chunks')):
    if not f.endswith('.png'): continue
    cx, cy = map(int, f[:-4].split('_')); xs = np.arange(C, dtype=np.float32)[None, :] + cx * C; ys = np.arange(C, dtype=np.float32)[:, None] + cy * C
    a = np.zeros((C, C), np.float32)
    for k in done:
        x0, y0 = T[k]['x0'] * A.UP, T[k]['y0'] * A.UP
        if x0 - FADE >= (cx + 1) * C or x0 + N + FADE <= cx * C or y0 - FADE >= (cy + 1) * C or y0 + N + FADE <= cy * C: continue
        a = np.maximum(a, ramp(xs, x0, x0 + N) * ramp(ys, y0, y0 + N))
    if not a.any(): continue
    cur = np.asarray(Image.open(f'{MASTER}/chunks/{f}').convert('RGB')); s = np.asarray(Image.open(f'{stitched}/chunks/{f}').convert('RGB'))
    new = (s.astype(np.float32) * a[..., None] + cur.astype(np.float32) * (1 - a[..., None])).round().astype(np.uint8)
    d = (new != cur).any(-1)
    if not d.any(): continue
    Image.fromarray(new).save(f'{out}/chunks/{f}', compress_level=3)
    yy, xx = np.nonzero(d); changed[f[:-4]] = [int(xx.min()), int(yy.min()), int(xx.max()) + 1, int(yy.max()) + 1]
json.dump(dict(keys=done, changed=changed), open(f'{out}/layin.json', 'w'), indent=0)
print(f'{len(done)} repainted tiles laid in; {len(changed)} chunks change:', changed)
