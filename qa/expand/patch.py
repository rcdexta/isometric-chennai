"""Lay the expansion's stitch into the current art. Inside the windows of old tiles that were not repainted the current art stays
pixel for pixel; everywhere else the new stitch shows (new tiles, and the plain map beside them), with a soft fade over FADE px
just outside each new tile's window, where both show the same unchanged tiles. A chunk the current art lacks is taken whole.
usage (repo root): PYTHONPATH=. .venv/bin/python qa/expand/patch.py STITCHED OUT KEYS.json [MIN_WAVE=90]
  writes OUT/chunks (chunks that differ from the current art, ai_x6m_view), OUT/changed_chunks.txt, and ai_x6t_view (links)"""
import sys, json, os
import numpy as np
from PIL import Image
import ai_city as A
stitched, out, keyfile = sys.argv[1:4]; wave = int(sys.argv[4]) if len(sys.argv) > 4 else 90
MASTER, RUN, C, N, FADE = os.environ.get('PATCH_MASTER', 'ai_x6m_view'), 'ai_run_x6m', 4096, A.T * A.UP, 128      # a later expansion: PATCH_MASTER=ai_x6t_view, the art so far
T = json.load(open(f'{RUN}/state.json'))['tiles']
real = lambda t: A.chosen(t) and not A.chosen(t).get('standin')
done = {k for k in json.load(open(keyfile)) if real(T[k]) and A.wave_of(T[k], A.chosen(T[k])) >= wave}
old = [k for k, t in T.items() if k not in done and real(t)]
print(f'{len(done)} new tiles (chosen try of wave {wave} or later), {len(old)} tiles keep the current art')
def by_chunk(keys, pad):
    d = {}
    for k in keys:
        x0, y0 = T[k]['x0'] * A.UP, T[k]['y0'] * A.UP
        for cx in range((x0 - pad) // C, (x0 + N + pad - 1) // C + 1):
            for cy in range((y0 - pad) // C, (y0 + N + pad - 1) // C + 1): d.setdefault((cx, cy), []).append((x0, y0))
    return d
new_at, old_at = by_chunk(done, FADE), by_chunk(old, 0)
ramp = lambda v, lo, hi: np.clip(1 - np.maximum(np.maximum(lo - v, v - (hi - 1)), 0) / FADE, 0, 1).astype(np.float32)
os.makedirs(f'{out}/chunks', exist_ok=True); changed = []
for f in sorted(os.listdir(f'{stitched}/chunks')):
    if not f.endswith('.png'): continue
    cx, cy = map(int, f[:-4].split('_')); pm, ps, po = f'{MASTER}/chunks/{f}', f'{stitched}/chunks/{f}', f'{out}/chunks/{f}'
    s = np.asarray(Image.open(ps).convert('RGB'))
    if os.path.exists(pm):
        xs, ys = np.arange(C) + cx * C, np.arange(C) + cy * C; a = np.zeros((C, C), np.float32); keep = np.zeros((C, C), bool)
        for x0, y0 in old_at.get((cx, cy), []): keep[max(0, y0 - cy * C):max(0, y0 + N - cy * C), max(0, x0 - cx * C):max(0, x0 + N - cx * C)] = True
        for x0, y0 in new_at.get((cx, cy), []): a = np.maximum(a, np.minimum(ramp(ys, y0, y0 + N)[:, None], ramp(xs, x0, x0 + N)[None, :]))
        a = np.maximum(a, ~keep)
        m = np.asarray(Image.open(pm).convert('RGB')); o = (m * (1 - a[..., None]) + s * a[..., None] + 0.5).astype(np.uint8)
        if not (o != m).any(): continue
    else: o = s
    Image.fromarray(o).save(po, compress_level=1); changed.append(f[:-4])
open(f'{out}/changed_chunks.txt', 'w').write('\n'.join(changed) + '\n')
os.makedirs('ai_x6t_view/chunks', exist_ok=True)
for f in set(os.listdir(f'{MASTER}/chunks')) | set(os.listdir(f'{out}/chunks')):
    src = f'{out}/chunks/{f}' if os.path.exists(f'{out}/chunks/{f}') else os.path.realpath(f'{MASTER}/chunks/{f}'); dst = f'ai_x6t_view/chunks/{f}'
    if os.path.lexists(dst): os.remove(dst)
    os.symlink(os.path.abspath(src), dst)
if not os.path.lexists('ai_x6t_view/meta.json'): os.symlink(os.path.abspath('out_ai_x6/meta.json'), 'ai_x6t_view/meta.json')
print(f'{len(changed)} chunks written to {out}/chunks ({sum(not os.path.exists(f"{MASTER}/chunks/{c}.png") for c in changed)} of them new); ai_x6t_view has {len(os.listdir("ai_x6t_view/chunks"))} chunks')
