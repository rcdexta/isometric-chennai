"""Ride routes for the viewer: a real road path (Dijkstra over OSM major roads, preferring the named road) in map pixels,
plus the places you pass. usage: uv run python ride_x.py DATA OUTDIR META ... (one JSON per meta)

  uv run python ride_x.py data_x out out/meta.json:ride_mount_road.json out_x/meta.json:ride_mount_road_x.json
"""
import heapq, json, math, re, sys
import numpy as np
from pyproj import Transformer
from shapely.geometry import LineString, Point
from proj import en_to_px

DATA, OUT, TARGETS = sys.argv[1], sys.argv[2], [a.split(':') for a in sys.argv[3:]]
NAME, PREFER = 'Mount Road (Anna Salai)', re.compile(r'^Anna Salai')
START, END = (80.2816, 13.0785), (80.2052, 13.0070)            # Anna statue end near the Fort -> Kathipara, Guindy
MAJOR = {'motorway': 1.3, 'trunk': 1.3, 'primary': 1.3, 'secondary': 2, 'tertiary': 3, 'motorway_link': 1.5, 'trunk_link': 1.5,
         'primary_link': 1.5, 'secondary_link': 2.5}
tr = Transformer.from_crs('EPSG:4326', 'EPSG:32644', always_xy=True)
els = json.load(open(f'{DATA}/landuse.json'))['elements']

graph = {}                                                     # node -> [(next node, cost)]
for e in els:
    t = e.get('tags', {}); hw = t.get('highway')
    if e['type'] != 'way' or hw not in MAJOR: continue
    name = t.get('name:en') or t.get('name') or ''
    w = 1.0 if PREFER.match(name) else MAJOR[hw]
    pts = [tuple(round(v, 1) for v in tr.transform(p['lon'], p['lat'])) for p in e['geometry']]
    ow = t.get('oneway')
    for a, b in zip(pts, pts[1:]):
        d = math.dist(a, b) * w
        if ow != '-1': graph.setdefault(a, []).append((b, d))
        if ow not in ('yes', '-1') or t.get('junction') == 'roundabout' and False: graph.setdefault(b, []).append((a, d))
        elif ow == '-1': graph.setdefault(b, []).append((a, d))
nodes = np.array(list(graph))
near = lambda lonlat: tuple(nodes[np.argmin(((nodes - np.array(tr.transform(*lonlat))) ** 2).sum(1))])
s, g = near(START), near(END)
dist, prev, pq = {s: 0.0}, {}, [(0.0, s)]
while pq:
    d, u = heapq.heappop(pq)
    if u == g: break
    if d > dist.get(u, 1e18): continue
    for v, c in graph.get(u, []):
        if d + c < dist.get(v, 1e18): dist[v] = d + c; prev[v] = u; heapq.heappush(pq, (d + c, v))
path = [g]
while path[-1] != s: path.append(prev[path[-1]])
line = LineString(path[::-1])
pts = np.array([line.interpolate(d).coords[0] for d in np.arange(0, line.length, 4.0)])     # every 4 m
k = 9; pad = np.pad(pts, ((k, k), (0, 0)), mode='edge')                                      # smooth corners for the camera
pts = np.array([pad[i:i + 2 * k + 1].mean(0) for i in range(len(pts))])
print(f'route {line.length / 1000:.1f} km, {len(pts)} points')

# places you pass: hand-written landmarks + named OSM places within ~120 m of the road
sys.argv = ['x']; from ai_city import LANDMARKS
cands = [(re.sub(r'^the ', '', txt.split(':')[0]), lon, lat) for lat, lon, txt in LANDMARKS]
cands += [(p['name'], p['lon'], p['lat']) for p in json.load(open(f'{DATA}/pois.json')) if p['rank'] <= 2]
for e in els:
    t = e.get('tags', {}); n = t.get('name:en') or t.get('name') or ''
    if n and t.get('place') in ('suburb', 'neighbourhood', 'quarter') and e['type'] == 'node': cands.append((n, e['lon'], e['lat']))
places, seen = [], set()
for n, lon, lat in cands:
    q = Point(tr.transform(lon, lat))
    if line.distance(q) < 120 and n not in seen:
        seen.add(n); places.append(dict(name=n, d=round(line.project(q))))
places.sort(key=lambda p: p['d'])
print(len(places), 'places along the way:', [p['name'] for p in places][:40])
for meta_path, out_name in TARGETS:
    m = json.load(open(meta_path))
    xy = [[round(float(c), 1) for c in en_to_px(m, e, n)] for e, n in pts]
    from PIL import Image                                       # keep the longest stretch this map actually draws
    pv = Image.open(meta_path.replace('meta.json', 'preview.png')).convert('RGB'); f = m['width'] / pv.width
    off = sum(pv.getpixel((0, 0)))                                # the off-map colour, beige or charcoal
    drawn = [abs(sum(pv.getpixel((min(pv.width - 1, int(x / f)), min(pv.height - 1, int(y / f))))) - off) > 6 for x, y in xy]
    runs, a = [], None
    for i, ok in enumerate(drawn + [False]):
        if ok and a is None: a = i
        if not ok and a is not None: runs.append((a, i)); a = None
    a, b = max(runs, key=lambda r: r[1] - r[0]); step = 4.0
    pl = [dict(p, d=round(p['d'] - a * step)) for p in places if a * step - 50 <= p['d'] <= b * step + 50]
    json.dump(dict(name=NAME, metres=round((b - a) * step), step=step, points=xy[a:b], places=pl, **{'from': round(a * step)}), open(f'{OUT}/{out_name}', 'w'))
    print(f'{out_name}: {(b - a) * step / 1000:.1f} km drawn on that map, {len(pl)} places')
