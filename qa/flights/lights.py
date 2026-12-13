"""The airport's lights for the flights layer at night, from OpenStreetMap (data_x6/landuse.json, the map's own copy): runway edge,
centre, threshold and approach lights, the four lights of each glide path indicator, taxiway centre (green) and edge (blue) lights,
and the floodlit ground: the aprons and the terminals as areas, and a pool over each place where a plane parked in the recorded day.
Writes out/flights/lights.json: {'pts': [[x, y, kind]], 'areas': [[level, reach m, [x, y, ...]]], 'pools': [[x, y, radius m, level]]}, places
in AI-layer px. level: how brightly it is lit, 1 to 4; reach: how far the light spills past an area's edge.
kinds: 0 runway edge, 1 runway centre, 2 threshold (green), 3 runway end (red), 4 approach, 5 glide path white, 6 glide path red,
7 taxiway centre, 8 taxiway edge.
usage (repo root): python3 qa/flights/lights.py [DAY=2026-12-08]"""
import json, math, os, sys
import numpy as np
from matplotlib.path import Path
from scipy.spatial import cKDTree
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'web-app'))
from app import proj  # noqa: E402

FIELD = 'Chennai International Airport'
K = 8.0


def art(e, n):
    a = proj.A
    return 2 * (a[0] * e + a[1] * n + a[2]), 2 * (a[3] * e + a[4] * n + a[5])


def walk(line, step, start=0.0):
    """points every step metres along a line, with the way it runs there: (e, n, ue, un)"""
    out, need = [], start
    for (e0, n0), (e1, n1) in zip(line, line[1:]):
        d = math.dist((e0, n0), (e1, n1))
        if d < 1e-6: continue
        u = ((e1 - e0) / d, (n1 - n0) / d)
        while need <= d: out.append((e0 + u[0] * need, n0 + u[1] * need, *u)); need += step
        need -= d
    return out


def main(day):
    els = [e for e in json.load(open('data_x6/landuse.json'))['elements'] if e.get('tags', {}).get('aeroway') and e.get('geometry')]
    utm = lambda e: [proj.utm(q['lat'], q['lon']) for q in e['geometry']]
    field = Path(next(utm(e) for e in els if e['tags'].get('name') == FIELD))
    inside = lambda line: field.contains_points(line).all()
    kind = lambda k: [(utm(e), e['tags']) for e in els if e['tags']['aeroway'] == k and inside(utm(e))]
    closed = lambda line: math.dist(line[0], line[-1]) < 0.5
    runways = [(utm(e), e['tags']) for e in els if e['tags']['aeroway'] == 'runway' and field.contains_points(utm(e)).any()]   # 12/30 goes on past the fence, over the river
    runways = [(l, t) for l, t in runways if not closed(l) and t.get('abandoned') != 'yes']
    taxi = [l for l, _ in kind('taxiway')]
    centre = cKDTree([q[:2] for l in taxi + [l for l, _ in runways] for q in walk(l, 5.0)])
    lines = cKDTree([art(*q[:2]) for l in taxi + [l for l, _ in runways] for q in walk(l, 5.0)])   # the same, in art px
    pts, pools = [], []
    put = lambda e, n, k: pts.append([*map(round, art(e, n)), k])

    ends = [(l[i], l[i + (1 if i == 0 else -1)]) for l, _ in runways for i in (0, -1)]
    for l, t in runways:
        half = float(t.get('width', 45)) / 2
        for e, n, ue, un in walk(l, 60.0):
            for s in (-1, 1): put(e - s * un * half, n + s * ue * half, 0)
        for e, n, _, _ in walk(l, 30.0, 15.0): put(e, n, 1)
    for end, nxt in ends:                               # a runway's end: where no other piece of it goes on
        if sum(math.dist(end, o) < 2 for o, _ in ends) > 1: continue
        d = math.dist(end, nxt); ue, un = (end[0] - nxt[0]) / d, (end[1] - nxt[1]) / d   # outwards
        for k in range(-7, 8):
            put(end[0] - un * k * 3, end[1] + ue * k * 3, 2)
            put(end[0] + ue * 4 - un * k * 3, end[1] + un * 4 + ue * k * 3, 3)
        for m in range(60, 301, 30):                    # approach lights, as far as the field goes
            q = (end[0] + ue * m, end[1] + un * m)
            if not field.contains_point(q): break
            for k in ((-1, 0, 1) if m % 60 else (0,)): put(q[0] - un * k * 2, q[1] + ue * k * 2, 4)
        for k in range(4):                              # the glide path indicator: left of the runway as its pilot sees it, 400 m in
            off = 22.5 + 15 + 9 * k
            put(end[0] - ue * 400 - un * off, end[1] - un * 400 + ue * off, 5 if k > 1 else 6)

    for l in taxi:
        for e, n, _, _ in walk(l, 30.0, 10.0): put(e, n, 7)
        for e, n, ue, un in walk(l, 30.0, 25.0):
            for s in (-1, 1):
                q = (e - s * un * 11.5, n + s * ue * 11.5)
                if centre.query(q)[0] > 10.5: put(*q, 8)

    flat = lambda l: [round(c) for q in l for c in art(*q)]
    areas = [[2, 45, flat(l)] for l, _ in kind('apron')] + [[2, 12, flat(l)] for l, _ in kind('terminal')]
    seen = set()                                        # where planes parked that day, off the taxiways: a pool over each stand
    for T in json.load(open(f'out/flights/replay_{day}.json'))['ac']:
        f = T['fx'][-1]; e, n = (f[1] / K - 2 * f[2] / K) / 2, (-2 * f[2] / K - f[1] / K) / 2      # metres, up to a shift: far enough to bin by
        if 'until' not in T or (e // 40, n // 40) in seen or lines.query((f[1], f[2]))[0] < 35 * K: continue
        seen.add((e // 40, n // 40)); pools.append([round(f[1]), round(f[2]), 75, 4])
    json.dump({'pts': pts, 'areas': areas, 'pools': pools}, open('out/flights/lights.json', 'w'), separators=(',', ':'))
    by = {k: sum(p[2] == k for p in pts) for k in range(9)}
    print(f'{len(runways)} runway pieces, {len(taxi)} taxiways: {len(pts)} lights {by}, {len(areas)} areas, {len(pools)} pools')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '2026-12-08')
