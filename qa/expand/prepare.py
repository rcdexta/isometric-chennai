"""Expansion, step 0 of the painting: put the new tiles into the run of record (ai_run_x6m). Nothing paid, no network.
usage (repo root): AI_BASE=out_x6t AI_RUN=ai_run_x6m AI_DATA=data_x6t PYTHONPATH=. .venv/bin/python qa/expand/prepare.py
  ai_x6m_view            the current art as one folder: a chunk of out_ai_x6m where it has one, else of ai_x6f_view (links)
  state.json             a new tile for every 1024 px window that touches the new city (data_x6t/region.geojson) and was never
                         drawn. Each starts with one stand-in try (wave -1, a blank picture, check not ok) so the redo loop takes it.
  inputs/K.png           the new tiles' base (out_x6t)
  outs/proxy_K.png       for old tiles around the new ones: their window of the current art, one more try (wave 0, preferred),
                         as in the metro repaint. Their raw tries are gone or older than the fixes laid over them.
  qa/expand/tiles.json   {key: {pas, land (share of the window inside the new city), air (airfield and apron share), edge (touches old art)}}"""
import json, os, sys
import numpy as np, shapely
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
from shapely.geometry import shape, box
from pyproj import Transformer
import ai_city as A, proj
RUN, T_, ST, UP = A.RUN, A.T, A.ST, A.UP
st = A.jload(f'{RUN}/state.json'); T = st['tiles']; meta = A.META; W, H = meta['width'], meta['height']
fw = Transformer.from_crs('EPSG:4326', 'EPSG:32644', always_xy=True)
topx = lambda g: shapely.transform(g, lambda c: np.column_stack(proj.ll_to_px(meta, c[:, 0], c[:, 1])))
core = topx(shape(json.load(open('data_x6t/region.geojson'))['geometry']))
added = max(getattr(core.difference(topx(shape(json.load(open(os.environ.get('EXPAND_OLD', 'data_x/region.geojson')))['geometry']))), 'geoms', [core]), key=lambda p: p.area).buffer(2000)   # the added land; the two outlines also differ by rounding dust all along the old edge
shapely.prepare(core); shapely.prepare(added)
os.makedirs('ai_x6m_view/chunks', exist_ok=True)
if not os.path.exists('ai_x6m_view/meta.json'): os.symlink(os.path.abspath('out_ai_x6/meta.json'), 'ai_x6m_view/meta.json')
for f in os.listdir('ai_x6f_view/chunks'):
    src = f'out_ai_x6m/chunks/{f}' if os.path.exists(f'out_ai_x6m/chunks/{f}') else os.path.realpath(f'ai_x6f_view/chunks/{f}')
    dst = f'ai_x6m_view/chunks/{f}'
    if os.path.lexists(dst): os.remove(dst)
    os.symlink(os.path.abspath(src), dst)
x0, y0, x1, y1 = core.bounds; new = {}
for i in range(int(x0 // ST) - 1, int(x1 // ST) + 1):
    for j in range(int(y0 // ST) - 1, int(y1 // ST) + 1):
        k = f'{i}_{j}'; b = box(i * ST, j * ST, i * ST + T_, j * ST + T_)
        if i < 0 or j < 0 or k in T or not core.intersects(b) or not added.intersects(b): continue          # a tile the old plan knows (drawn, or open sea) is not new
        new[k] = dict(i=i, j=j, x0=i * ST, y0=j * ST, land=round(core.intersection(b).area / b.area, 3))
blank = f'{RUN}/outs/standin.png'
if not os.path.exists(blank): Image.new('RGB', (T_ * UP, T_ * UP), A.OFFMAP).save(blank)
marks = A.hint_marks(); areas = A.area_marks()
AIR = np.array([(195, 201, 154), (180, 177, 169)])                      # render.py's airfield grass and apron
def base_input(k):
    t = new[k]; im = A.base_crop(t['x0'], t['y0'], T_, T_); im.save(f'{RUN}/inputs/{k}.png')
    a = np.asarray(im.resize((256, 256), Image.NEAREST)).astype(int)
    return k, float((np.abs(a[:, :, None, :] - AIR).sum(-1) < 6).any(-1).mean())
with ThreadPoolExecutor(8) as ex: air = dict(ex.map(base_input, new))
for k, t in new.items():
    old = T.get(k, {})
    T[k] = dict(old, i=t['i'], j=t['j'], x0=t['x0'], y0=t['y0'], pas=(t['i'] + t['j']) % 2, status='pending', expand=True,
                tries=[dict(wave=-1, standin=True, path=blank, check=dict(ok=False, score=99.0, standin=True))],
                **A.tile_hints(t['x0'], t['y0'], marks, areas=areas))
ring = sorted({f"{t['i'] + a}_{t['j'] + b}" for t in new.values() for a in (-1, 0, 1) for b in (-1, 0, 1)} - set(new))
ring = [k for k in ring if k in T and A.chosen(T[k]) and not (A.chosen(T[k]).get('proxy') or (A.wave_of(T[k], A.chosen(T[k])) >= 50 and os.path.exists(A.chosen(T[k])['path'])))]
C, N = 4096, T_ * UP
def proxy(k):
    X, Y = T[k]['x0'] * UP, T[k]['y0'] * UP; out = Image.new('RGB', (N, N), A.OFFMAP)
    for cx in range(X // C, (X + N - 1) // C + 1):
        for cy in range(Y // C, (Y + N - 1) // C + 1):
            p = f'ai_x6m_view/chunks/{cx}_{cy}.png'
            if os.path.exists(p): out.paste(Image.open(p).convert('RGB'), (cx * C - X, cy * C - Y))
    p = f'{RUN}/outs/proxy_{k}.png'; out.save(p, compress_level=3); return k, p
with ThreadPoolExecutor(8) as ex:
    for k, p in ex.map(proxy, ring):
        T[k]['tries'].append(dict(wave=0, proxy=True, prefer=True, path=p, check=dict(ok=True, score=0.0, proxy=True)))
        assert A.chosen(T[k])['path'] == p
edge = {k for k, t in new.items() if any(f"{t['i'] + a}_{t['j'] + b}" in T and f"{t['i'] + a}_{t['j'] + b}" not in new for a, b in ((-1, 0), (1, 0), (0, -1), (0, 1)))}
json.dump({k: dict(pas=T[k]['pas'], land=t['land'], air=round(air[k], 3), edge=k in edge) for k, t in sorted(new.items())}, open(os.environ.get('EXPAND_TILES', 'qa/expand/tiles.json'), 'w'), indent=0)      # a later addition: name another file, then merge
A.jsave(f'{RUN}/state.json', st)
A.log(f"expansion prepared: {len(new)} new tiles ({sum(T[k]['pas'] == 0 for k in new)} first pass), {sum(bool(T[k]['hints']) for k in new)} with hints, "
      f"{sum(v > 0.03 for v in air.values())} with airfield ground, {len(edge)} touch old art, {len(ring)} old tiles around them got a proxy")
