"""Building heights for the added land, the way heights_x.py makes them (Google Open Buildings 2.5D, the same calibration curve),
without touching the old city's heights. usage (repo root): .venv/bin/python qa/expand/heights.py
  reads   data_x/heights.json, data_x/heights_raw.npy (the old run's raw values, for the curve), data/heights_google/*.tif
  writes  data_x6t/heights.json = the old heights + footprints of the added land (new city minus old city, plus 600 m)"""
import glob, json, numpy as np, rasterio, shapely
from rasterio.enums import Resampling
from rasterio.features import rasterize
from rasterio.transform import from_origin
from pyproj import Transformer
from shapely.geometry import Polygon, shape
DEC = 4
tr = Transformer.from_crs('EPSG:4326', 'EPSG:32644', always_xy=True)
utm = lambda g: shapely.transform(g, lambda c: np.column_stack(tr.transform(c[:, 0], c[:, 1])))
def ring(pts): return Polygon(list(zip(*tr.transform(*zip(*pts)))))
def tag_h(t):
    for k, mult in (('height', 1.0), ('building:levels', 3.3)):
        try: return float(''.join(c for c in t[k] if c.isdigit() or c == '.')) * mult + (1.0 if mult > 1 else 0)
        except (KeyError, ValueError): pass
def rings_of(data):                                   # (key, lon/lat ring), in heights_x.py's order
    for e in json.load(open(f'{data}/buildings.json'))['elements']:
        for g in ([e['geometry']] if e['type'] == 'way' else [m['geometry'] for m in e.get('members', []) if m.get('role') == 'outer']):
            if len(g) >= 4: yield str(e['id']), [(p['lon'], p['lat']) for p in g], tag_h(e.get('tags', {}))
    for i, f in enumerate(json.load(open(f'{data}/overture_buildings.geojson'))['features']):
        if (f['properties'].get('sources') or [{}])[0].get('dataset') == 'OpenStreetMap': continue
        g = f['geometry']
        for rs in ([g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']): yield f'ov{i}', rs[0], None
# the old run's curve: its raw values lie in data_x/heights_raw.npy, one per footprint in the same order
raw = np.load('data_x/heights_raw.npy'); pairs = []
for i, (k, _, th) in enumerate(rings_of('data_x')):
    if th is not None and not np.isnan(raw[i]) and 3 <= th <= 150: pairs.append((raw[i], th))
assert i + 1 == len(raw), (i + 1, len(raw))
pairs = np.array(pairs); edges = np.array([0, 4, 6, 8, 10, 13, 17, 22, 30, 45, 200]); mids, meds = [], []
for lo, hi in zip(edges[:-1], edges[1:]):
    m = (pairs[:, 0] >= lo) & (pairs[:, 0] < hi)
    if m.sum() >= 20: mids.append(np.median(pairs[m, 0])); meds.append(np.median(pairs[m, 1]))
cal = lambda h: np.interp(h, mids, meds, left=meds[0], right=None) if h <= mids[-1] else meds[-1] * h / mids[-1]
print('curve from', len(pairs), 'old pairs:', [round(float(v), 1) for v in mids], '->', [round(float(v), 1) for v in meds], flush=True)
import os                                             # a later addition (Poonamallee): HEIGHTS_BASE=the heights so far, EXPAND_OLD=the outline before it
old = json.load(open(os.environ.get('HEIGHTS_BASE', 'data_x/heights.json')))
new = utm(shape(json.load(open('data_x6t/region.geojson'))['geometry'])); core = utm(shape(json.load(open(os.environ.get('EXPAND_OLD', 'data_x/region.geojson')))['geometry']))
zone = new.difference(core).buffer(600); shapely.prepare(zone); zb = zone.bounds
keys, polys = [], []
for k, r, _ in rings_of('data_x6t'):
    if k in old: continue
    x, y = tr.transform(r[0][0], r[0][1])
    if not (zb[0] <= x <= zb[2] and zb[1] <= y <= zb[3]): continue
    p = ring(r)
    if p.is_valid and zone.contains(p.centroid): keys.append(k); polys.append(p)
cx = np.array([p.centroid.x for p in polys]); cy = np.array([p.centroid.y for p in polys])
print(len(polys), 'footprints in the added land without a height', flush=True)
sum_h = np.zeros(len(polys) + 1); sum_w = np.zeros(len(polys) + 1)
for n, path in enumerate(sorted(glob.glob('data/heights_google/*.tif'))):
    with rasterio.open(path) as r:
        b = r.bounds; sel = np.nonzero((cx >= b.left) & (cx < b.right) & (cy >= b.bottom) & (cy < b.top))[0]
        if not len(sel): continue
        shp = (r.height // DEC, r.width // DEC)
        hgt = r.read(2, out_shape=shp, resampling=Resampling.average); pres = r.read(3, out_shape=shp, resampling=Resampling.average)
        t = from_origin(b.left, b.top, r.res[0] * DEC, r.res[1] * DEC)
    ids = rasterize(((polys[i], i + 1) for i in sel), out_shape=shp, transform=t, all_touched=True, dtype='int32')
    ok = (ids > 0) & (pres > 0.3) & (hgt > 0); w = pres[ok].astype(np.float64)
    sum_h += np.bincount(ids[ok], weights=hgt[ok] * w, minlength=len(polys) + 1); sum_w += np.bincount(ids[ok], weights=w, minlength=len(polys) + 1)
    print(f'tile {n + 1}: {len(sel)} footprints', flush=True)
g = np.where(sum_w[1:] > 0, sum_h[1:] / np.maximum(sum_w[1:], 1e-9), np.nan); out = dict(old); n = 0
for i, k in enumerate(keys):
    if not np.isnan(g[i]): out[k] = round(float(np.clip(cal(g[i]), 3.0, 200.0)), 1); n += 1
json.dump(out, open('data_x6t/heights.json', 'w'))
hs = np.array([out[k] for k in keys if k in out])
print(f'{n} of {len(keys)} footprints got a height (median {np.median(hs):.1f} m, 95th {np.percentile(hs, 95):.1f} m); {len(out)} heights written')
