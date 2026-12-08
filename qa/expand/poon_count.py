"""Poonamallee (the Yellow Line's west end): how many new tiles each outline needs. Nothing is written but qa/expand/poon_options.json.
usage (repo root): AI_BASE=out_x6t AI_RUN=ai_run_x6m AI_DATA=data_x6t PYTHONPATH=. .venv/bin/python qa/expand/poon_count.py"""
import json
import numpy as np, shapely
from shapely.geometry import shape, box, LineString, mapping
from shapely.ops import unary_union, linemerge
from pyproj import Transformer
import ai_city as A, proj
T, ST, T_ = A.jload(f'{A.RUN}/state.json')['tiles'], A.ST, A.T; meta = A.META
fw = Transformer.from_crs('EPSG:4326', 'EPSG:32644', always_xy=True); bw = Transformer.from_crs('EPSG:32644', 'EPSG:4326', always_xy=True)
utm = lambda g: shapely.transform(g, lambda c: np.column_stack(fw.transform(c[:, 0], c[:, 1])))
geo = lambda g: shapely.transform(g, lambda c: np.column_stack(bw.transform(c[:, 0], c[:, 1])))
topx = lambda g: shapely.transform(g, lambda c: np.column_stack(proj.ll_to_px(meta, c[:, 0], c[:, 1])))
city = utm(shape(json.load(open('data_x6t/region.geojson'))['geometry'])); wide = utm(shape(json.load(open('data_x6t/region_wide.geojson'))['geometry']))
rel = next(e for e in json.load(open('data_x6/metro_routes.json'))['elements'] if e['type'] == 'relation' and e['id'] == 12824987)
track = utm(unary_union([LineString([(p['lon'], p['lat']) for p in m['geometry']]) for m in rel['members'] if m['type'] == 'way' and m['role'] == '']))
out = track.difference(city)                                               # the line beyond the bright city
print(f'Yellow Line beyond the city: {out.length / 1000:.1f} km; of it beyond the drawn map: {out.difference(wide).length / 1000:.1f} km')
def count(add):
    new = unary_union([city, add]); new = unary_union([new, new.buffer(600).buffer(-600).intersection(add.buffer(1500))])      # no narrow inlets beside the added land
    core = topx(geo(new)); added = topx(geo(new.difference(city).buffer(1))); shapely.prepare(core); shapely.prepare(added)
    x0, y0, x1, y1 = added.bounds; n = 0
    for i in range(int(x0 // ST) - 1, int(x1 // ST) + 1):
        for j in range(int(y0 // ST) - 1, int(y1 // ST) + 1):
            b = box(i * ST, j * ST, i * ST + T_, j * ST + T_)
            if i >= 0 and j >= 0 and f'{i}_{j}' not in T and core.intersects(b) and added.intersects(b): n += 1
    return new, n
opts = {}
for name, add in (('corridor 600 m', out.buffer(300)), ('corridor 1 km', out.buffer(500)), ('corridor 1.6 km', out.buffer(800)), ('corridor 2.4 km', out.buffer(1200)),
                  ('Porur to Poonamallee, 4 km', out.buffer(2000))):
    new, n = count(add); km2 = (new.area - city.area) / 1e6
    print(f'{name:28} +{km2:5.1f} km2, {n:4} new tiles, first paint ${n * A.COST:.2f}, with 1.3 tries ${n * 1.3 * A.COST:.2f}')
    opts[name] = dict(km2=round(km2, 1), tiles=n, outline=mapping(geo(new.difference(city))))
json.dump(opts, open('qa/expand/poon_options.json', 'w'))
