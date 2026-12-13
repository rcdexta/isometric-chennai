"""The city's main roads lit at night, for the flights layer: OpenStreetMap trunk, primary, secondary and tertiary roads (and their
links) from data_x6/landuse.json, the map's own copy, simplified to a few metres and laid in AI-layer px.
Writes out/flights/streets.json: {'lines': [[level, reach m, [x, y, ...]]]}. level: how brightly the road is lit, 1 to 3, as in
lights.json's areas; reach: how far the light spreads either side of the road's middle.
usage (repo root): python3 qa/flights/streets.py"""
import json, math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'web-app'))
from app import proj  # noqa: E402

LIT = {'trunk': (3, 20), 'primary': (3, 17), 'secondary': (2, 14), 'tertiary': (1, 11)}   # level, reach m
TOL = 4.0   # m: a bend smaller than this is dropped


def art(e, n):
    a = proj.A
    return 2 * (a[0] * e + a[1] * n + a[2]), 2 * (a[3] * e + a[4] * n + a[5])


def simplify(p, tol):
    """Douglas and Peucker: the fewest points that stay within tol of the line"""
    if len(p) < 3: return p
    (x0, y0), (x1, y1) = p[0], p[-1]
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy) or 1e-9
    i, far = 0, -1.0
    for k in range(1, len(p) - 1):
        d = abs(dy * (p[k][0] - x0) - dx * (p[k][1] - y0)) / L if L > 1e-9 else math.dist(p[k], p[0])
        if d > far: i, far = k, d
    return simplify(p[: i + 1], tol)[:-1] + simplify(p[i:], tol) if far > tol else [p[0], p[-1]]


def main():
    els = json.load(open('data_x6/landuse.json'))['elements']
    lines, km = [], {}
    for e in els:
        hw = (e.get('tags') or {}).get('highway', '')
        kind = hw.removesuffix('_link')
        if kind not in LIT or not e.get('geometry'): continue
        p = simplify([proj.utm(q['lat'], q['lon']) for q in e['geometry']], TOL)
        km[kind] = km.get(kind, 0) + sum(math.dist(a, b) for a, b in zip(p, p[1:])) / 1000
        lv, reach = LIT[kind]
        if hw.endswith('_link'): lv, reach = max(1, lv - 1), reach * 0.8
        lines.append([lv, round(reach, 1), [round(v) for e_, n_ in p for v in art(e_, n_)]])
    lines.sort(key=lambda l: l[0])   # the dimmer ones first
    os.makedirs('out/flights', exist_ok=True)
    json.dump({'lines': lines}, open('out/flights/streets.json', 'w'), separators=(',', ':'))
    pts = sum(len(l[2]) // 2 for l in lines)
    print(f'{len(lines)} roads, {pts} points, {os.path.getsize("out/flights/streets.json") / 1e6:.2f} MB;', {k: round(v) for k, v in km.items()}, 'km')


main()
