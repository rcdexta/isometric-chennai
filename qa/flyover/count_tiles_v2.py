"""How many of the painted map's 1024 px tiles hold a raised road piece, with the v2 rules (ramps inside the bridge chain,
bridges over water flat)? Reads only local files; no network, nothing paid.  usage (repo root): uv run python count_tiles_v2.py [WET]"""
import sys, json, math, os, collections
wet_arg = float(sys.argv[1]) if len(sys.argv) > 1 else None
sys.argv = ['render.py', '--data', 'data_x6', '--region', 'data_x6/region_wide.geojson', '--flyovers']
sys.path.insert(0, '.')
import render as R
from shapely.geometry import LineString
from proj import ll_to_px
if wet_arg is not None: R.WET = wet_arg; print('TEST RUN with WET =', wet_arg)
BASE, RUN, T, ST = 'out_x6w', 'ai_run_x6', 1024, 768            # ai_city.py: T, OV = 1024, 256; tile i_j starts at (i * ST, j * ST)
meta = json.load(open(f'{BASE}/meta.json')); ox, oy = meta['origin']
x, y = R.iso(*R.tr.transform(80.2036, 13.0077)); px = ll_to_px(meta, 80.2036, 13.0077)
assert abs(x - ox - px[0]) < 1e-3 and abs(y - oy - px[1]) < 1e-3, 'render frame and proj.py disagree'
clip = R.WORLD.buffer(300); roads, seen, water, coast = [], set(), [], []      # the road and water parts of render.load()
for fn in ('data_x6/landuse.json', 'data_x6/extra.json'):
    for e in json.load(open(fn))['elements']:
        if (e['type'], e['id']) in seen: continue
        seen.add((e['type'], e['id'])); t = e.get('tags', {})
        if e['type'] == 'node': continue
        if e['type'] == 'way':
            if len(e.get('geometry', [])) < 2: continue
            line = LineString(R.ring_xy(e['geometry']))
            if not line.intersects(clip): continue
            if t.get('natural') == 'coastline': coast.append(line); continue
            if t.get('highway') in R.ROAD_W:
                roads.append(dict(cls=t['highway'], line=line, w=R.ROAD_W[t['highway']], oneway=t.get('oneway') == 'yes', lay=R.deck_level(t), z=None, name=t.get('name'))); continue
            if t.get('highway') in R.PATHS or t.get('natural') == 'tree_row' or (t.get('aeroway') in ('runway', 'taxiway') and not line.is_ring) or t.get('railway') or t.get('barrier'): continue
        if R.land_kind(t) == 'water':
            polys = [p if p.is_valid else p.buffer(0) for p in R.element_polygons(e)]
            water += [g for p in polys for g in getattr(p, 'geoms', [p]) if g.geom_type == 'Polygon' and g.intersects(clip)]
sea = R.sea_polygon(coast)
tagged = [r for r in roads if r['lay']]; lay0 = {id(r): r['lay'] for r in tagged}
print(f'{len(roads)} roads, {len(water)} water polygons, sea {"yes" if sea is not None else "no"}; bridge-tagged {len(tagged)} ways / {sum(r["line"].length for r in tagged) / 1000:.1f} km')
R.raise_roads(roads, water + [sea] * (sea is not None))
up = [r for r in roads if r['z']]; flat = [r for r in tagged if not r['z']]
print(f'raised: {len(up)} ways / {sum(r["line"].length for r in up) / 1000:.1f} km; kept flat: {len(flat)} ways / {sum(r["line"].length for r in flat) / 1000:.1f} km')
print('highest point of each raised way (m):', sorted(collections.Counter(round(max(r['z'])) for r in up).items()))
print('raised ways with layer 2+:', sum(1 for r in up if r['lay'] > 1), '; flat ways with layer 2+:', sum(1 for r in flat if lay0[id(r)] > 1))
print('named ways kept flat (longest):', [(n, round(l)) for n, l in collections.Counter({k: v for k, v in collections.Counter().items()}).items()] or
      sorted({(r['name'], round(r['line'].length)) for r in flat if r['name'] and r['line'].length > 120}, key=lambda t: -t[1])[:40])
print('raised ways whose name says bridge:', sorted({(r['name'], round(r['line'].length)) for r in up if r['name'] and 'ridge' in r['name'] and 'Flyover' not in r['name']}, key=lambda t: -t[1])[:30])
at = collections.Counter(R.pkey(p) for r in up for p in (r['deck'].coords[0], r['deck'].coords[-1]))
print('way ends more than 0.5 m up with no other raised way ending there:', sum(1 for r in up for k in (0, -1) if r['z'][k] > 0.5 and at[R.pkey(r['deck'].coords[k])] == 1), '(these join another deck mid-way)')
objs, shadows = [], []
R.make_decks(roads, objs, shadows)
tiles = json.load(open(f'{RUN}/state.json'))['tiles']
def keys(x0, y0, x1, y1):
    return {f'{i}_{j}' for i in range(max(0, math.ceil((x0 - T + 1) / ST)), int(x1 // ST) + 1) for j in range(max(0, math.ceil((y0 - T + 1) / ST)), int(y1 // ST) + 1)}
hit = set(); n = 0
for o in objs:
    if o[1] == 'deck': ring, top = o[2][0], max(o[2][1], o[2][2]) + 4.5; n += 1          # deck, parapets and the traffic on it
    else: ring, top = o[2][0][0], o[2][0][2]                                             # a pier
    pts = [R.iso(e, n_, h) for e, n_ in ring for h in (0, top)]
    hit |= keys(min(p[0] for p in pts) - ox, min(p[1] for p in pts) - oy, max(p[0] for p in pts) - ox, max(p[1] for p in pts) - oy)
for s in shadows:
    pts = [R.iso(e, n_) for e, n_ in s[1]]
    hit |= keys(min(p[0] for p in pts) - ox, min(p[1] for p in pts) - oy, max(p[0] for p in pts) - ox, max(p[1] for p in pts) - oy)
planned = hit & set(tiles)
print(f'{n} deck pieces; tile areas touched: {len(hit)}; of those in the plan ({len(tiles)} tiles): {len(planned)}')
print('by status:', dict(collections.Counter(tiles[k]['status'] for k in planned)))
here = os.path.dirname(os.path.abspath(__file__))
if wet_arg is None:
    json.dump(sorted(planned), open(f'{here}/flyover_tiles_v2.json', 'w'))
    v1 = set(json.load(open(f'{here}/flyover_tiles.json')))
    print(f'against v1 ({len(v1)} tiles): {len(planned & v1)} in both, {len(v1 - planned)} no longer needed, {len(planned - v1)} new')
