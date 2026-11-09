"""Render core Chennai from OSM data as a 2:1 isometric pixel-art map, in chunks.

usage: uv run python render.py [px_per_metre]
writes out/chunks/{cx}_{cy}.png and out/meta.json
"""
import json, math, os, sys, hashlib
import multiprocessing
from PIL import Image, ImageDraw
from shapely.geometry import LineString, Polygon, MultiPolygon, box, Point
from shapely.ops import linemerge, unary_union, split, polygonize
from pyproj import Transformer

SCALE = float(sys.argv[1]) if len(sys.argv) > 1 else 2.0   # px per metre on the ground
HEIGHT_SCALE = 1.0 * SCALE                                   # px per metre of height
CHUNK = 4096
OUT = 'out'
BBOX = (80.22, 13.02, 80.30, 13.10)  # W S E N

tr = Transformer.from_crs("EPSG:4326", "EPSG:32644", always_xy=True)
W0, S0 = tr.transform(BBOX[0], BBOX[1])
E0, N0 = tr.transform(BBOX[2], BBOX[3])
WORLD = box(W0, S0, E0, N0)

def iso(e, n, h=0.0):
    """metric easting/northing/height -> screen (x right, y down). 2:1 dimetric."""
    return ((e - n) * SCALE, (e + n) * 0.5 * SCALE - h * HEIGHT_SCALE)

# ---------------------------------------------------------------- colours
def hexc(s): return tuple(int(s[i:i+2], 16) for i in (1, 3, 5))
def shade(c, f): return tuple(max(0, min(255, int(v * f))) for v in c)

GROUND   = hexc('#e9dfc8'); OFFMAP = hexc('#d9d2c2')
SEA      = hexc('#5aa9c9'); SEA_EDGE = hexc('#8fcbe0')
WATER    = hexc('#6fb3cf')
PARK     = hexc('#9fc97a'); PITCH = hexc('#8fcf6e'); CEMETERY = hexc('#a9bf86')
WOOD     = hexc('#7cb061'); BEACH = hexc('#f1e3b2'); WETLAND = hexc('#a8c9a0')
CAMPUS   = hexc('#dfd6be')  # school / college / hospital grounds
ROAD     = hexc('#5c5a62'); ROAD_MAJOR = hexc('#4f4d56'); ROAD_LINE = hexc('#d9c977')
RAIL     = hexc('#6b5a4e'); RAIL_TIE = hexc('#8c7a68')

# base roof colours by building type
TYPE_COLOURS = {
    'apartments': '#d8d2c6', 'residential': '#e3cdb4', 'house': '#e6cfae',
    'commercial': '#c9cfd6', 'office': '#bcc8d4', 'retail': '#d4c9c0',
    'school': '#e8d9a8', 'college': '#e8d9a8', 'university': '#e8d9a8',
    'hospital': '#dfe7ee', 'temple': '#f0b55a', 'hindu': '#f0b55a',
    'church': '#f3efe3', 'mosque': '#e9f0e6', 'train_station': '#c96a4a',
    'industrial': '#b9b4ad', 'warehouse': '#b9b4ad', 'roof': '#cfc6b8',
    'construction': '#c8c0b5', 'hotel': '#d7c7c0', 'government': '#e4d7c4',
    'public': '#e4d7c4', 'yes': '#ddd0b8',
}
YES_PALETTE = ['#ddd0b8', '#e2cdb0', '#d6cbbb', '#e6d6b9', '#d9c6ad', '#cfc9c0', '#e4d2c2']

def jitter(osm_id, n):
    return int(hashlib.md5(str(osm_id).encode()).hexdigest()[:6], 16) % n

ROAD_W = {'motorway': 16, 'trunk': 16, 'primary': 14, 'secondary': 11, 'tertiary': 8,
          'residential': 5.5, 'living_street': 4.5, 'unclassified': 6, 'service': 3.5,
          'pedestrian': 4, 'motorway_link': 8, 'trunk_link': 8, 'primary_link': 7,
          'secondary_link': 6}
ROAD_ORDER = ['service', 'pedestrian', 'living_street', 'residential', 'unclassified',
              'secondary_link', 'primary_link', 'trunk_link', 'motorway_link',
              'tertiary', 'secondary', 'primary', 'trunk', 'motorway']

def height_for(tags, area_m2, osm_id):
    h = tags.get('height')
    if h:
        try: return max(3.0, float(h.split()[0].replace('m', '')))
        except ValueError: pass
    lv = tags.get('building:levels')
    if lv:
        digits = ''.join(ch for ch in lv if ch.isdigit() or ch == '.')
        try:
            if digits: return max(3.0, float(digits) * 3.3 + 1.0)
        except ValueError: pass
    t = tags.get('building', 'yes')
    fixed = {'apartments': 17, 'commercial': 13, 'office': 16, 'retail': 10, 'hotel': 16,
             'hospital': 13, 'college': 11, 'university': 11, 'school': 9,
             'temple': 9, 'church': 13, 'mosque': 10, 'train_station': 11,
             'house': 7, 'residential': 8, 'roof': 3.5, 'shed': 3, 'garage': 3,
             'hut': 3, 'industrial': 8, 'warehouse': 8, 'construction': 6}
    if t in fixed:
        return fixed[t] + (jitter(osm_id, 3) - 1) * 1.5
    # unknown: guess floors from footprint area, Chennai is mostly G+1 / G+2
    if area_m2 < 50: floors = 1
    elif area_m2 < 150: floors = 2
    elif area_m2 < 500: floors = 3
    else: floors = 3 + jitter(osm_id, 2)
    floors += (jitter(osm_id + 7, 3) - 1) * (1 if area_m2 > 80 else 0)
    return max(1, floors) * 3.3 + 1.0

# ---------------------------------------------------------------- load
def ring_xy(geom):
    return [tr.transform(p['lon'], p['lat']) for p in geom]

def element_polygons(e):
    """return list of shapely Polygons for a way/relation element (relations: outer rings, holes kept)"""
    if e['type'] == 'way':
        pts = ring_xy(e.get('geometry', []))
        if len(pts) >= 4 and pts[0] == pts[-1]:
            return [Polygon(pts)]
        return []
    outers, inners = [], []
    for m in e.get('members', []):
        if m.get('type') == 'way' and 'geometry' in m and len(m['geometry']) >= 2:
            (outers if m.get('role') != 'inner' else inners).append(LineString(ring_xy(m['geometry'])))
    if not outers: return []
    outer_polys = list(polygonize(unary_union(outers)))
    if not outer_polys: return []
    if inners:
        holes = unary_union(list(polygonize(unary_union(inners))))
        outer_polys = [p.difference(holes) for p in outer_polys]
    polys = []
    for p in outer_polys:
        if p.geom_type == 'MultiPolygon': polys.extend(p.geoms)
        elif p.geom_type == 'Polygon' and not p.is_empty: polys.append(p)
    return polys

def load():
    buildings = []
    for e in json.load(open('data/buildings.json'))['elements']:
        tags = e.get('tags', {})
        for p in element_polygons(e):
            if not p.is_valid: p = p.buffer(0)
            if p.is_empty or p.area < 4: continue
            if p.geom_type == 'MultiPolygon':
                parts = list(p.geoms)
            else:
                parts = [p]
            for part in parts:
                buildings.append((part, tags, e['id']))
    ground = []  # (layer, colour, polygon)
    roads = []   # (order, polygon)
    coast = []
    for e in json.load(open('data/landuse.json'))['elements']:
        t = e.get('tags', {})
        if t.get('natural') == 'coastline':
            if e['type'] == 'way': coast.append(LineString(ring_xy(e['geometry'])))
            continue
        if 'highway' in t and e['type'] == 'way':
            hw = t['highway']
            if hw in ROAD_W:
                line = LineString(ring_xy(e['geometry']))
                roads.append((ROAD_ORDER.index(hw), hw, line.buffer(ROAD_W[hw] / 2, join_style=2)))
            continue
        if 'railway' in t and e['type'] == 'way':
            if t['railway'] == 'rail' and t.get('tunnel') != 'yes':
                line = LineString(ring_xy(e['geometry']))
                ground.append((3, RAIL, line.buffer(2.2, join_style=2)))
            continue
        polys = element_polygons(e)
        if not polys: continue
        if t.get('natural') == 'water' or t.get('waterway') == 'riverbank' or 'water' in t:
            layer, col = 2, WATER
        elif t.get('natural') == 'beach' or t.get('natural') == 'sand': layer, col = 1, BEACH
        elif t.get('natural') in ('wood', 'scrub'): layer, col = 1, WOOD
        elif t.get('natural') == 'wetland': layer, col = 1, WETLAND
        elif t.get('leisure') in ('pitch', 'playground', 'stadium', 'sports_centre'): layer, col = 1, PITCH
        elif t.get('leisure') in ('park', 'garden', 'golf_course'): layer, col = 1, PARK
        elif t.get('landuse') == 'cemetery': layer, col = 1, CEMETERY
        elif t.get('landuse') in ('grass', 'recreation_ground', 'village_green', 'meadow', 'forest'): layer, col = 1, PARK
        elif t.get('amenity') in ('school', 'university', 'college', 'hospital'): layer, col = 0, CAMPUS
        else: continue
        for p in polys:
            if not p.is_valid: p = p.buffer(0)
            if not p.is_empty: ground.append((layer, col, p))
    roads = [(o, hw, p.intersection(WORLD)) for o, hw, p in roads if p.intersects(WORLD)]
    ground = [(l, c, p.intersection(WORLD)) for l, c, p in ground if p.intersects(WORLD)]
    roads.sort(key=lambda r: r[0])
    ground.sort(key=lambda g: g[0])
    return buildings, ground, roads, coast

def sea_polygon(coast):
    merged = linemerge(unary_union(coast))
    lines = list(merged.geoms) if hasattr(merged, 'geoms') else [merged]
    clipped = unary_union([l.intersection(WORLD) for l in lines])
    pieces = split(WORLD, clipped)
    sea = []
    for p in pieces.geoms:
        q = p.representative_point()
        # OSM coastline: land on the left, water on the right
        d = merged.project(q)
        a = merged.interpolate(max(0, d - 1)); b = merged.interpolate(min(merged.length, d + 1))
        cross = (b.x - a.x) * (q.y - a.y) - (b.y - a.y) * (q.x - a.x)
        if cross < 0: sea.append(p)
    return unary_union(sea) if sea else None

# ---------------------------------------------------------------- draw
def poly_screen(poly, h=0.0):
    return [iso(x, y, h) for x, y in poly.exterior.coords]

def draw_polygon(dr, poly, fill, ox, oy, outline=None, h=0.0):
    geoms = poly.geoms if hasattr(poly, 'geoms') else [poly]
    for g in geoms:
        if g.is_empty or g.geom_type != 'Polygon': continue
        pts = [(x - ox, y - oy) for x, y in poly_screen(g, h)]
        if len(pts) >= 3:
            dr.polygon(pts, fill=fill, outline=outline)
        for ring in g.interiors:
            ipts = [(x - ox, y - oy) for x, y in (iso(x, y, h) for x, y in ring.coords)]
            if len(ipts) >= 3:
                dr.polygon(ipts, fill=GROUND if fill != WATER else fill)

def building_colour(tags, osm_id):
    t = tags.get('building', 'yes')
    if t == 'yes':
        if tags.get('religion') == 'hindu': base = TYPE_COLOURS['temple']
        elif tags.get('religion') == 'christian': base = TYPE_COLOURS['church']
        elif tags.get('religion') == 'muslim': base = TYPE_COLOURS['mosque']
        elif tags.get('amenity') == 'place_of_worship': base = TYPE_COLOURS['temple']
        elif tags.get('railway') or tags.get('public_transport') == 'station': base = TYPE_COLOURS['train_station']
        else: base = YES_PALETTE[jitter(osm_id, len(YES_PALETTE))]
    else:
        base = TYPE_COLOURS.get(t, YES_PALETTE[jitter(osm_id, len(YES_PALETTE))])
    return hexc(base)

def draw_building(dr, poly, tags, osm_id, h, ox, oy):
    roof = building_colour(tags, osm_id)
    left, right = shade(roof, 0.80), shade(roof, 0.62)
    edge = shade(roof, 0.45)
    coords = list(poly.exterior.coords)
    if len(coords) < 4: return
    # Shapely exterior orientation can be either; normalise to CCW in metric space
    if not poly.exterior.is_ccw: coords = coords[::-1]
    base = [iso(x, y) for x, y in coords]
    top = [iso(x, y, h) for x, y in coords]
    walls = []
    for i in range(len(coords) - 1):
        (x1, y1), (x2, y2) = base[i], base[i + 1]
        # CCW in metric (y up) -> outward normal is to the right of travel in metric
        # in screen (y down) iso: wall faces viewer when it points toward +screen-y
        # outward normal (metric) = (dy, -dx) of edge
        dxm, dym = coords[i + 1][0] - coords[i][0], coords[i + 1][1] - coords[i][1]
        nx, ny = dym, -dxm
        # screen y of normal direction: iso(nx,ny)-iso(0,0) -> y = (nx+ny)*0.5
        facing = (nx + ny) > 0
        if not facing: continue
        # which side: normal pointing more east (+e) -> right-ish wall in screen (x = e - n grows)
        col = right if (nx - ny) > 0 else left
        quad = [base[i], base[i + 1], top[i + 1], top[i]]
        depth = (y1 + y2) * 0.5
        walls.append((depth, quad, col))
    walls.sort(key=lambda w: w[0])
    for _, quad, col in walls:
        dr.polygon([(x - ox, y - oy) for x, y in quad], fill=col, outline=edge)
    dr.polygon([(x - ox, y - oy) for x, y in top], fill=roof, outline=edge)

# ---------------------------------------------------------------- main
G = {}

def screen_bbox(poly, h=0.0):
    minx, miny, maxx, maxy = poly.bounds
    xs = []; ys = []
    for e, n in ((minx, miny), (minx, maxy), (maxx, miny), (maxx, maxy)):
        x, y = iso(e, n); xs.append(x); ys.append(y)
    return min(xs), min(ys) - h * HEIGHT_SCALE, max(xs), max(ys)

def chunks_for(bb, ox, oy):
    x0, y0, x1, y1 = bb
    for cx in range(int((x0 - ox) // CHUNK), int((x1 - ox) // CHUNK) + 1):
        for cy in range(int((y0 - oy) // CHUNK), int((y1 - oy) // CHUNK) + 1):
            yield (cx, cy)

def main():
    print('loading...', flush=True)
    buildings, ground, roads, coast = load()
    sea = sea_polygon(coast) if coast else None
    print(f'{len(buildings)} buildings, {len(ground)} ground polys, {len(roads)} roads, sea={sea is not None}', flush=True)

    blds = []
    for poly, tags, osm_id in buildings:
        h = height_for(tags, poly.area, osm_id)
        blds.append((poly, tags, osm_id, h))
    # painter's order: back (small e+n) to front
    blds.sort(key=lambda b: b[0].centroid.x + b[0].centroid.y)

    # canvas extents from the world bbox (plus tallest building headroom)
    xs, ys = zip(*[iso(e, n) for e, n in WORLD.exterior.coords])
    hmax = max(b[3] for b in blds)
    ox, oy = math.floor(min(xs)) - 64, math.floor(min(ys) - hmax * HEIGHT_SCALE) - 64
    W, H = math.ceil(max(xs)) + 64 - ox, math.ceil(max(ys)) + 64 - oy
    ncx, ncy = math.ceil(W / CHUNK), math.ceil(H / CHUNK)
    print(f'canvas {W}x{H} px, {ncx}x{ncy} chunks of {CHUNK}', flush=True)

    bld_by_chunk, ground_by_chunk, roads_by_chunk = {}, {}, {}
    for i, b in enumerate(blds):
        for key in chunks_for(screen_bbox(b[0], b[3]), ox, oy):
            bld_by_chunk.setdefault(key, []).append(i)
    for g in ground:
        for key in chunks_for(screen_bbox(g[2]), ox, oy):
            ground_by_chunk.setdefault(key, []).append(g)
    for r in roads:
        for key in chunks_for(screen_bbox(r[2]), ox, oy):
            roads_by_chunk.setdefault(key, []).append(r)

    G.update(buildings=blds, sea=sea, bld_by_chunk=bld_by_chunk,
             ground_by_chunk=ground_by_chunk, roads_by_chunk=roads_by_chunk)
    # shift so chunk (0,0) starts at (ox, oy): bake offsets into keys by adjusting draw origin
    keys = [(cx, cy) for cx in range(ncx) for cy in range(ncy)]
    os.makedirs(OUT, exist_ok=True)
    json.dump(dict(width=W, height=H, chunk=CHUNK, ncx=ncx, ncy=ncy, scale=SCALE,
                   origin=[ox, oy], bbox=BBOX), open(f'{OUT}/meta.json', 'w'))
    # render_chunk uses ox,oy = cx*CHUNK + origin; pass via G
    G['origin'] = (ox, oy)
    with multiprocessing.get_context("fork").Pool(min(12, os.cpu_count())) as pool:
        for n, key in enumerate(pool.imap_unordered(_render, keys), 1):
            print(f'  chunk {key} done ({n}/{len(keys)})', flush=True)
    print('done')

def _render(key):
    cx, cy = key
    ox0, oy0 = G['origin']
    ox, oy = ox0 + cx * CHUNK, oy0 + cy * CHUNK
    img = Image.new('RGB', (CHUNK, CHUNK), OFFMAP)
    dr = ImageDraw.Draw(img)
    draw_polygon(dr, WORLD, GROUND, ox, oy)
    if G['sea'] is not None:
        draw_polygon(dr, G['sea'], SEA, ox, oy)
    for layer, col, p in G['ground_by_chunk'].get(key, []):
        draw_polygon(dr, p, col, ox, oy)
    for order, hw, p in G['roads_by_chunk'].get(key, []):
        draw_polygon(dr, p, ROAD_MAJOR if order >= ROAD_ORDER.index('tertiary') else ROAD, ox, oy)
    for idx in G['bld_by_chunk'].get(key, []):
        poly, tags, osm_id, h = G['buildings'][idx]
        draw_building(dr, poly, tags, osm_id, h, ox, oy)
    os.makedirs(f'{OUT}/chunks', exist_ok=True)
    img.save(f'{OUT}/chunks/{cx}_{cy}.png', compress_level=1)
    return key

if __name__ == '__main__':
    main()
