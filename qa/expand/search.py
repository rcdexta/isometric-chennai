"""Expansion: add the added land's localities, streets and named places to the app's search index, the way viewer_data.py
builds it. Existing entries stay as they are. usage (repo root): .venv/bin/python qa/expand/search.py
  reads   data/osm/chennai_x6t.osm.pbf (localities), data_x6t/landuse.json (streets), data_x6t/pois.json
  writes  web-app/web/public/search_x6.json (a copy of the old file is in launch/expand/before/)"""
import json, math, subprocess, sys, tempfile
import numpy as np
from shapely.geometry import shape, Point
sys.path.insert(0, '.'); from proj import ll_to_px
META = json.load(open('out_x6t/meta.json')); P = 'web-app/web/public/search_x6.json'
new = shape(json.load(open('data_x6t/region.geojson'))['geometry']); old = shape(json.load(open(__import__('os').environ.get('EXPAND_OLD', 'data_x/region.geojson')))['geometry'])   # a later addition (Poonamallee): EXPAND_OLD=the outline before it, so only its land is added
R = max(getattr(new.difference(old), 'geoms', [new]), key=lambda p: p.area)            # the added land
d = json.load(open(P)); px = lambda lon, lat: tuple(round(float(v)) for v in ll_to_px(META, lon, lat))
with tempfile.TemporaryDirectory() as t:
    subprocess.run(['osmium', 'tags-filter', 'data/osm/chennai_x6t.osm.pbf', 'n/place=suburb,neighbourhood,quarter,village,town,hamlet,city', '-o', f'{t}/p.osm.pbf'], check=True, capture_output=True)
    out = subprocess.run(['osmium', 'export', f'{t}/p.osm.pbf', '-f', 'geojsonseq', '--geometry-types=point'], check=True, capture_output=True, text=True).stdout
have = {(a[0], a[3] // 400, a[4] // 400) for a in d['areas']}; areas = []
for line in out.splitlines():
    if not line.strip(): continue
    f = json.loads(line.lstrip('\x1e')); t = f['properties']; lon, lat = f['geometry']['coordinates']
    if t.get('name') and R.contains(Point(lon, lat)):
        x, y = px(lon, lat)
        if (t['name'], x // 400, y // 400) not in have: areas.append([t['name'], t.get('name:ta', ''), t.get('place', ''), x, y])
allA = d['areas'] + areas; A = np.array([[a[3], a[4]] for a in allA], float)
def near(x, y):
    dist = np.hypot(A[:, 0] - x, A[:, 1] - y); i = int(dist.argmin()); return allA[i][0] if dist[i] < 10000 else ''
RANK = {'motorway': 0, 'trunk': 0, 'primary': 1, 'secondary': 2, 'tertiary': 3, 'residential': 4, 'living_street': 5, 'unclassified': 5, 'service': 6}
best = {}
for e in json.load(open('data_x6t/landuse.json'))['elements']:
    t = e.get('tags', {}); hw = t.get('highway')
    if e['type'] != 'way' or hw not in RANK or not t.get('name') or not e.get('geometry'): continue
    g = e['geometry']; m = g[len(g) // 2]
    if not R.contains(Point(m['lon'], m['lat'])): continue
    L = sum(math.hypot(a['lon'] - c['lon'], a['lat'] - c['lat']) for a, c in zip(g, g[1:]))
    k = (t['name'], round(m['lon'] / 0.02), round(m['lat'] / 0.02))
    if k not in best or L > best[k][0]: best[k] = (L, t['name'], t.get('name:ta', ''), RANK[hw], m['lon'], m['lat'])
streets = []
for L, name, ta, rk, lon, lat in sorted(best.values(), key=lambda v: (v[3], -v[0])):
    x, y = px(lon, lat); streets.append([name, ta, rk, x, y, near(x, y)])
haveP = {(q[0], q[2] // 200, q[3] // 200) for q in d['pois']}; pois = []
for q in json.load(open('data_x6t/pois.json')):
    if not R.contains(Point(q['lon'], q['lat'])): continue
    x, y = px(q['lon'], q['lat'])
    if (q['name'], x // 200, y // 200) not in haveP: pois.append([q['name'], q['what'], x, y, near(x, y)])
if '--dry' not in sys.argv:
    d['areas'] += areas; d['pois'] += pois
    d['outside'] = [o for o in d.get('outside', []) if o[0] != 'Tambaram']      # it is on the map now
    d['streets'] = sorted(d['streets'] + streets, key=lambda s: s[2])        # the file lists main roads first
    json.dump(d, open(P, 'w'), ensure_ascii=False, separators=(',', ':'))
print(f'added {len(areas)} localities, {len(streets)} streets, {len(pois)} places; sample', [a[0] for a in areas[:12]], [s[0] for s in streets[:6]], [q[0] for q in pois[:5]])
