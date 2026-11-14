"""Bake the AI map art onto the street view's buildings: each roof, and each wall the map's camera can see, is cut from
the AI pyramid and packed into atlas pages. The projection is affine, so the browser maps any wall point (e, n, height)
straight to its pixel in the art; walls the map never shows (and ones hidden behind a nearer building) stay procedural.

usage: .venv/bin/python fps_art.py out/fps/mount_road.json out/ride_mount_road_x.json out_x/meta.json \
         out/tiles/chennai_ai_x5_files out/fps/art [from_m to_m]
"""
import json, os, sys
from collections import OrderedDict
import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import LineString, Polygon
from proj import en_to_px, px_to_en

FPS, RIDE, META, PYR, OUT = sys.argv[1:6]
D0, D1 = (float(sys.argv[6]), float(sys.argv[7])) if len(sys.argv) > 7 else (0.0, 3100.0)
NEAR, UP, PAGE, PAD, SEEN, Q, TS = 120, 2, 4096, 3, 0.6, 4, 512   # m from the road, AI/proc scale, atlas, margin px, seen share, id-buffer step

d, ride, meta = json.load(open(FPS)), json.load(open(RIDE)), json.load(open(META))
S, HS, K = meta['scale'], 1.2 * meta['scale'], -1.0 if meta.get('view') == 'sw' else 1.0
e0, n0 = px_to_en(meta, *ride['points'][0])
LVL = max(int(x) for x in os.listdir(PYR) if x.isdigit())

def iso(e, n, z):                                                    # AI-layer px, as the map drew it
    x, y = en_to_px(meta, e, n); return UP * x, UP * (y - z * HS)

def en(ring):                                                        # three.js (x east, z south) -> UTM e, n
    r = np.asarray(ring, float).reshape(-1, 2); return r[:, 0] + e0, n0 - r[:, 1]

route = np.asarray(d['route'], float); i0, i1 = int(D0 / d['step']), int(D1 / d['step']) + 1
road = LineString(np.column_stack([route[i0:i1, 0] + e0, n0 - route[i0:i1, 1]]))
reach = road.buffer(NEAR + 150)                                      # occluders can stand a little further out

B = {}
for bi, b in enumerate(d['buildings']):
    e, n = en(b['r'])
    if len(e) < 3: continue
    poly = Polygon(np.column_stack([e, n]))
    if not poly.is_valid or not reach.intersects(poly): continue
    area2 = np.sum(e * np.roll(n, -1) - np.roll(e, -1) * n)          # > 0: counter-clockwise
    faces = []
    for i in range(len(e)):
        j = (i + 1) % len(e); de, dn = e[j] - e[i], n[j] - n[i]; L = np.hypot(de, dn)
        if L < 0.3: faces.append(False); continue
        ne_, nn_ = (dn / L, -de / L) if area2 > 0 else (-dn / L, de / L)   # outward normal
        faces.append(K * (ne_ + nn_) / np.sqrt(2) > 0.12)            # turned toward the map's camera
    B[bi] = dict(e=e, n=n, h=b['h'], faces=faces, near=road.distance(poly) < NEAR, depth=K * (e.mean() + n.mean()))
print(f'{len(B)} buildings in reach, {sum(b["near"] for b in B.values())} along the road from {D0:.0f} to {D1:.0f} m')

def shapes(b):                                                       # what of a building the map shows: roof, then seen walls
    e, n, h = b['e'], b['n'], b['h']
    roof = [iso(*p, h) for p in zip(e, n)]
    walls = {}
    for i, ok in enumerate(b['faces']):
        if not ok: continue
        j = (i + 1) % len(e)
        walls[i] = [iso(e[i], n[i], 0), iso(e[j], n[j], 0), iso(e[j], n[j], h), iso(e[i], n[i], h)]
    return roof, walls

allpts = np.array([p for b in B.values() for s in (shapes(b)[0],) for p in s] + [p for b in B.values() for w in shapes(b)[1].values() for p in w])
X0, Y0 = allpts.min(0) - 8; X1, Y1 = allpts.max(0) + 8
W, H = int((X1 - X0) / Q) + 1, int((Y1 - Y0) / Q) + 1
idb = Image.new('I', (W, H), 0); dr = ImageDraw.Draw(idb)
q = lambda pts: [((x - X0) / Q, (y - Y0) / Q) for x, y in pts]
for bi in sorted(B, key=lambda k: B[k]['depth']):                    # far first: a nearer building paints over
    roof, walls = shapes(B[bi])
    for w in walls.values(): dr.polygon(q(w), fill=bi + 1)
    dr.polygon(q(roof), fill=bi + 1)
ID = np.asarray(idb)

def seen(bi, pts):
    pp = q(pts); xs, ys = [p[0] for p in pp], [p[1] for p in pp]
    a, b_ = int(min(xs)), int(min(ys)); w, h = int(max(xs)) - a + 2, int(max(ys)) - b_ + 2
    m = Image.new('1', (w, h), 0); ImageDraw.Draw(m).polygon([(x - a, y - b_) for x, y in pp], fill=1); m = np.asarray(m)
    if m.sum() < 3: return False
    return (ID[b_:b_ + h, a:a + w][m] == bi + 1).mean() >= SEEN

tiles = OrderedDict(); missing = set()
def tile(c, r):
    if (c, r) in tiles: tiles.move_to_end((c, r)); return tiles[(c, r)]
    p = f'{PYR}/{LVL}/{c}_{r}.webp'
    im = Image.open(p).convert('RGB') if os.path.exists(p) else None
    if im is None: missing.add((c, r))
    tiles[(c, r)] = im
    if len(tiles) > 600: tiles.popitem(last=False)
    return im

def crop(x0, y0, x1, y1):
    out = Image.new('RGB', (x1 - x0, y1 - y0), (128, 120, 110))
    for r in range(y0 // TS, (y1 - 1) // TS + 1):
        for c in range(x0 // TS, (x1 - 1) // TS + 1):
            im = tile(c, r)
            if im is not None: out.paste(im, (c * TS - x0, r * TS - y0))
    return out

jobs = []
for bi, b in B.items():
    if not b['near']: continue
    roof, walls = shapes(b)
    roof_ok = seen(bi, roof); wall_ok = [i for i, w in walls.items() if seen(bi, w)]
    if not roof_ok and not wall_ok: continue
    pts = np.array(roof + [p for w in walls.values() for p in w])
    x0, y0 = np.floor(pts.min(0)).astype(int) - PAD; x1, y1 = np.ceil(pts.max(0)).astype(int) + PAD
    jobs.append((bi, roof_ok, wall_ok, x0, y0, x1, y1))
print(f'{len(jobs)} buildings get art: {sum(j[1] for j in jobs)} roofs, {sum(len(j[2]) for j in jobs)} walls')

os.makedirs(OUT, exist_ok=True)
pages, place, cur, sx, sy, row = [], {}, None, 0, 0, 0
for bi, roof_ok, wall_ok, x0, y0, x1, y1 in sorted(jobs, key=lambda j: -(j[6] - j[4])):     # shelf packing, tallest first
    w, h = x1 - x0, y1 - y0
    if w > PAGE or h > PAGE: continue
    if cur is None or sx + w > PAGE: sx, sy, row = 0, sy + row, 0
    if cur is None or sy + h > PAGE:
        cur = Image.new('RGB', (PAGE, PAGE), (128, 120, 110)); pages.append(cur); sx = sy = row = 0
    place[bi] = (len(pages) - 1, int(sx - x0), int(sy - y0), int(roof_ok), wall_ok, (x0, y0, x1, y1), (sx, sy))
    sx += w; row = max(row, h)
for bi in sorted(place, key=lambda k: (place[k][5][1] // TS, place[k][5][0] // TS)):   # crop in map order: the tile cache stays warm
    p, _, _, _, _, (x0, y0, x1, y1), (sx, sy) = place[bi]
    pages[p].paste(crop(int(x0), int(y0), int(x1), int(y1)), (int(sx), int(sy)))
names = []
for i, im in enumerate(pages):
    nm = f'p{i}.webp'; im.save(f'{OUT}/{nm}', quality=92, method=4); names.append(nm)
ox, oy = meta['origin']
json.dump(dict(up=UP, s=S, hs=HS, k=K, ox=ox, oy=oy, e0=e0, n0=n0, page=PAGE, pages=names, d0=D0, d1=D1,
               b={str(bi): list(v[:5]) for bi, v in place.items()}),
          open(f'{OUT}/art.json', 'w'), separators=(',', ':'))
print(f'{len(pages)} atlas pages, {len(missing)} AI tiles missing (filled grey)')
