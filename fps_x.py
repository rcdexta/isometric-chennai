"""Export a street-level 3D corridor along a ride route for the first-person viewer (out/fps.html).

usage: uv run python fps_x.py out/ride_mount_road_x.json out_x/meta.json out/fps/mount_road.json [half-width m]
Buildings, colours, heights, trees and gopurams come from render.py itself, so the street matches the map.
"""
import json, math, os, sys, tempfile
import numpy as np
RIDE, META, OUTF = sys.argv[1:4]; HALF = float(sys.argv[4]) if len(sys.argv) > 4 else 250.0
ride, meta = json.load(open(RIDE)), json.load(open(META))
from pyproj import Transformer
S, (ox, oy) = meta['scale'], meta['origin']
utm = np.array([(((x + ox) / S + 2 * (y + oy) / S) / 2, (2 * (y + oy) / S - (x + ox) / S) / 2) for x, y in ride['points']])
from shapely.geometry import LineString, mapping
from shapely.ops import transform as stf
corr = LineString(utm).buffer(HALF)
bw = Transformer.from_crs('EPSG:32644', 'EPSG:4326', always_xy=True)
reg = tempfile.NamedTemporaryFile('w', suffix='.geojson', delete=False)
json.dump({'type': 'Feature', 'properties': {}, 'geometry': mapping(stf(bw.transform, corr))}, reg); reg.close()

sys.argv = ['render.py', '--data', 'data_x', '--region', reg.name, '--out', tempfile.mkdtemp()]
exec(open('render.py').read().split("if __name__ == '__main__':")[0])          # load(), prep_building(), make_trees() ... as the map uses them
D = load(); sea = sea_polygon(D['coast']); objs, shadows, extra = [], [], []
drop = make_temples(D, D['buildings'], objs, extra)
e0, n0 = utm[0]
L = lambda e, n: [round(e - e0, 1), round(-(n - n0), 1)]                      # three.js: x east, z south
ring = lambda coords: [v for e, n in coords for v in L(e, n)]
hexc = lambda c: '#%02x%02x%02x' % tuple(int(v) for v in c)
out = dict(name=ride['name'], metres=ride['metres'], step=ride['step'], places=ride['places'],
           route=[L(e, n) for e, n in utm], buildings=[], roofs=[], ground=[], water=[], roads=[], marks=[], trees=[], gopurams=[])
for i, (poly, tags, oid) in enumerate(D['buildings']):
    if i in drop: continue
    if tags.get('building') == 'temple' and tags.get('historic'):
        for g in stone_vimanas(poly, oid): out['gopurams'].append([*L(*g['c']), round(g['u'][0], 3), round(-g['u'][1], 3), round(g['hl'], 1), round(g['hs'], 1), round(g['H'], 1), 0])
        continue
    b = prep_building(poly.simplify(0.3), tags, oid)
    h = b['h'] + (0.6 * b.get('pitch', 0) if b['kind'] == 'pitched' else 0)
    out['buildings'].append(dict(r=ring(b['ring'][:-1]), h=round(h, 1), w=hexc(b['wall']), f=hexc(b['roof']),
                                 o=1 if (b.get('win') or ('',))[0] == 'office' else 0, k=b['kind'][0]))
make_trees(D, D['buildings'], sea, objs, shadows)
for o in objs:
    if o[1] == 'tree':
        x, y, h, r, kind, ci = o[2]; out['trees'].append([*L(x, y), round(h, 1), round(r, 1), {'round': 0, 'palm': 1, 'column': 2}.get(kind, 0)])
    elif o[1] == 'gopuram':
        g = o[2]; out['gopurams'].append([*L(*g['c']), round(g['u'][0], 3), round(-g['u'][1], 3), round(g['hl'], 1), round(g['hs'], 1), round(g['H'], 1), int(g['paint'])])
def polys(geom):
    for p in getattr(geom, 'geoms', [geom]):
        if p.geom_type == 'Polygon' and p.area > 20: yield [ring(p.exterior.coords[:-1])] + [ring(h.coords[:-1]) for h in p.interiors]
for o_, k, p in sorted(D['ground'] + [g for g in extra if g[0] != 'shadow'], key=lambda g: (g[0], -g[2].area)):
    for pp in polys(p.intersection(corr).simplify(1.0)): out['ground'].append(dict(p=pp, c=hexc(LAND[k])))
for p, t in D['water']:
    for pp in polys(p.intersection(corr).simplify(1.0)): out['water'].append(pp)
for r in sorted(D['roads'], key=lambda r: r['w']):
    col = hexc(ASPHALT if r['w'] >= 8 else ASPHALT_MINOR)
    for pp in polys(r['poly'].intersection(corr).simplify(0.4)): out['roads'].append(dict(p=pp, c=col))
    if r['w'] >= 8:
        g = r['line'].intersection(corr)
        for part in getattr(g, 'geoms', [g]):
            if part.geom_type == 'LineString' and part.length > 5: out['marks'].append(ring(part.simplify(0.5).coords))
os.makedirs(os.path.dirname(OUTF), exist_ok=True)
json.dump(out, open(OUTF, 'w'), separators=(',', ':'))
print({k: len(v) for k, v in out.items() if isinstance(v, list)}, f'{os.path.getsize(OUTF) / 1e6:.1f} MB')
