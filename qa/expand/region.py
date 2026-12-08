"""The south-west expansion (rc, 21 Nov 2026: airport, Pallavaram, Chromepet, Tambaram town): the new bright city and its ring.
usage (repo root): .venv/bin/python qa/expand/region.py [wide]    writes data_x6t/region.geojson, and with 'wide' data_x6t/region_wide.geojson (lon/lat; the render's outline: rewrite it only before a new render)
The added land is option C of qa/expand/options.json: the airport, Pallavaram taluk and Tambaram's localities (hull + 1.3 km)."""
import json
import shapely
from shapely.geometry import shape, mapping, Polygon
from shapely.ops import unary_union
from pyproj import Transformer
fw = Transformer.from_crs('EPSG:4326', 'EPSG:32644', always_xy=True); bw = Transformer.from_crs('EPSG:32644', 'EPSG:4326', always_xy=True)
utm = lambda g: shapely.transform(g, lambda c: __import__('numpy').column_stack(fw.transform(c[:, 0], c[:, 1])))
geo = lambda g: shapely.transform(g, lambda c: __import__('numpy').column_stack(bw.transform(c[:, 0], c[:, 1])))
old = utm(shape(json.load(open('data_x/region.geojson'))['geometry'])); wide0 = utm(shape(json.load(open('data_x6/region_wide.geojson'))['geometry']))
add = utm(shape(json.load(open('qa/expand/options.json'))['C + Tambaram town']))
near = add.buffer(400)                                                     # the old outline changes nowhere else
closed = unary_union([old, add]).buffer(80).buffer(-80)                    # close the slivers between two official outlines
new = unary_union([old, add, closed.intersection(near)])
new = unary_union([new] + [Polygon(r) for r in new.interiors if Polygon(r).intersects(near)])   # and the holes they leave
near = add.buffer(1500)                                                    # the inlets the added land leaves beside the old city (rc, 21 Nov: fill them): a dimmed
new = unary_union([new, new.buffer(900).buffer(-900).intersection(near)])  # wedge reached in between Pallavaram and Tambaram. Closed with a 900 m disc.
new = unary_union([new] + [Polygon(r) for r in new.interiors if Polygon(r).intersects(near)])
assert abs(new.difference(near).area - old.difference(near).area) < 1 and len(new.interiors) == len([r for r in old.interiors if not Polygon(r).intersects(near)])
# Poonamallee (rc, 21 Nov 2026 evening: "Whole Porur to Poonamallee"): the Yellow Line beyond the city, with 2 km on each side
from shapely.geometry import LineString, box
rel = next(e for e in json.load(open('data_x6/metro_routes.json'))['elements'] if e['type'] == 'relation' and e['id'] == 12824987)
track = utm(unary_union([LineString([(p['lon'], p['lat']) for p in m['geometry']]) for m in rel['members'] if m['type'] == 'way' and m['role'] == '']))
tam = new; add2 = track.difference(tam).buffer(2000); near2 = add2.buffer(1500)
new = unary_union([tam, add2]); new = unary_union([new, new.buffer(600).buffer(-600).intersection(near2)])      # and no narrow inlet beside it
new = unary_union([new] + [Polygon(r) for r in new.interiors if Polygon(r).intersects(near2)])
assert abs(new.difference(near2).area - tam.difference(near2).area) < 1
sys_ = __import__('sys'); sys_.path.insert(0, '.'); proj = __import__('proj'); m = json.load(open('out_x6t/meta.json'))
canvas = shapely.transform(box(0, 0, m['width'], m['height']), lambda c: __import__('numpy').column_stack(proj.px_to_en(m, c[:, 0], c[:, 1])))   # the drawn canvas keeps its place and size
assert canvas.contains(new), 'the new city leaves the canvas'
wide = unary_union([wide0, new.buffer(4000)]).intersection(canvas).simplify(5)
assert new.geom_type == 'Polygon' and wide.geom_type == 'Polygon' and new.contains(old.buffer(-1))
json.dump({'type': 'Feature', 'properties': {'note': 'data_x/region.geojson plus the airport, Pallavaram taluk, Tambaram town and the Yellow Line to Poonamallee (qa/expand/region.py)'}, 'geometry': mapping(geo(new))}, open('data_x6t/region.geojson', 'w'))
if 'wide' in __import__('sys').argv: json.dump({'type': 'Feature', 'properties': {'note': 'data_x6t/region.geojson plus a 4 km ring of dimmed context (edge_x.py)'}, 'geometry': mapping(geo(wide))}, open('data_x6t/region_wide.geojson', 'w'))
print(f'city {old.area / 1e6:.1f} -> {tam.area / 1e6:.1f} (Tambaram) -> {new.area / 1e6:.1f} km2, with ring {wide0.area / 1e6:.1f} -> {wide.area / 1e6:.1f} km2; wide bounds lon/lat', [round(v, 4) for v in geo(wide).bounds])
