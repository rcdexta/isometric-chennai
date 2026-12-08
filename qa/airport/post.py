"""Airport repaint, after a wave: judge each new painting and lay the common ground back into it.
For each tile of qa/airport/tiles.json whose chosen or latest try is of wave W or later (or, with 'old', its present art):
  measure  how much of the tile's flat airfield ground (grass, concrete of the base) the painting turned into something else
           (dry patches, tracks, invented things): 'off'
  paste    where the painting still shows plain ground there, put the texture itself (texture.py), so all tiles meet exactly
The result is one more try (wave 80, preferred) when off <= MAX; other tiles are listed for another painting.
usage (repo root): PYTHONPATH=. AI_BASE=base_x6m_view AI_RUN=ai_run_x6m .venv/bin/python qa/airport/post.py W [MAX=0.12] [old KEY ...]"""
import json, os, sys
import numpy as np
from PIL import Image, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import texture as TX, ai_city as A
W = int(sys.argv[1]); MAX = float(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2] != 'old' else 0.12
old = sys.argv[sys.argv.index('old') + 1:] if 'old' in sys.argv else []
PW = int(os.environ.get('AIR_WAVE', 80))                  # the wave number the result is filed under (the expansion: AIR_TILES, AIR_WAVE=99, AIR_AGAIN)
GREENS = ((195, 201, 154), (156, 199, 122), (136, 185, 104), (143, 203, 108), (179, 215, 147)); APRON = (180, 177, 169)
st = A.jload(f'{A.RUN}/state.json'); T = st['tiles']; keys = json.load(open(os.environ.get('AIR_TILES', 'qa/airport/tiles.json'))); N = A.T * A.UP
def is_(a, col): return np.abs(a.astype(np.int16) - np.array(col, np.int16)).max(-1) <= 2
def up(m): return np.asarray(Image.fromarray((m * 255).astype(np.uint8)).resize((N, N), Image.NEAREST).filter(ImageFilter.MinFilter(5))) > 127   # to art size, a little off the edge
def one(k, x):
    t = T[k]; out = np.asarray(Image.open(x['path']).convert('RGB').resize((N, N), Image.LANCZOS)).astype(np.float32)
    b = np.asarray(A.base_crop(t['x0'], t['y0'], A.T, A.T).convert('RGB'))
    soft = np.asarray(Image.fromarray(out.astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))).astype(np.float32); r, g, bl = soft[..., 0], soft[..., 1], soft[..., 2]
    mg = up(np.any([is_(b, c) for c in GREENS], 0)); ma = up(is_(b, APRON))
    grassy = (g > bl * 1.2) & (r < g * 1.2) & (soft.mean(-1) > 80)                         # green, olive or dry-yellow ground: not soil, not the dark of a tree
    grey = (np.abs(soft - soft.mean(-1, keepdims=True)).max(-1) < 22) & (np.abs(soft.mean(-1) - TX.GREY.mean()) < 50)   # plain concrete, not a marking, an aircraft or a shadow
    near = lambda m: np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(17))) > 127
    thing_g, thing_a = near(mg & ~grassy), near(ma & ~grey)                               # a tree, a hut, an aircraft keeps its own highlights: nothing is pasted within 8 px of it
    n = mg.sum() + ma.sum(); off = float(((mg & ~grassy).sum() + (ma & ~grey).sum()) / max(n, 1))
    new = out.copy(); x0, y0 = t['x0'] * A.UP, t['y0'] * A.UP
    for m, tex in ((mg & grassy & ~thing_g, TX.grass), (ma & grey & ~thing_a, TX.concrete)):
        if not m.any(): continue
        w = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5))).astype(np.float32)[..., None] / 255
        new = new * (1 - w) + tex(x0, y0, N, N).astype(np.float32) * w
    return off, float(n / N / N), Image.fromarray(np.clip(new, 0, 255).astype(np.uint8))
again = []
for k in keys:
    t = T[k]; c = A.chosen(t)
    if c.get('repair') == 'airport ground' and k not in old: continue
    xs = [x for x in t['tries'] if x.get('wave', 0) >= W and x.get('wave') != PW and x.get('path') and os.path.exists(x['path'])]
    x = c if k in old else (xs[-1] if xs else None)
    if x is None: continue
    off, share, img = one(k, x)
    if off > MAX and k not in old: again.append(k); print(f'{k} wave {x.get("wave")}: off {off:.2f} of {share:.2f} ground -> paint again'); continue
    p = f'{A.RUN}/outs/{k}_air{len(t["tries"])}.png'; img.save(p, compress_level=3)
    t['tries'].append(dict(wave=PW, repair='airport ground', prefer=True, path=p, **{a: x[a] for a in ('input', 'border', 'cover', 'yield', 'window') if a in x},
                           check=dict(x.get('check') or {}, ok=True, airport_off=round(off, 3), by_rule='airport ground kept')))
    t.pop('force_redo', None); assert A.chosen(t)['path'] == p
    print(f'{k} wave {x.get("wave")}: off {off:.2f} of {share:.2f} ground -> kept')
A.jsave(f'{A.RUN}/state.json', st); json.dump(again, open(os.environ.get('AIR_AGAIN', 'qa/airport/again.json'), 'w')); print(len(again), 'to paint again:', ' '.join(again))
