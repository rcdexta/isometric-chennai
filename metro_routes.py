"""Routes of the metro lines in service, for the viewer to run trains along: out/metro_x6.json.

usage: uv run python metro_routes.py [--fetch] [--painted RUN] [--halls FILE] [--out FILE]
  --halls FILE    stretches measured on the pictures by qa/flyover/metro_faults.py, in distances of the uncut route:
                  {"relation id": {"halls": [[d0, d1], ...], "more": [[d0, d1], ...]}}. "halls" is what each station's painted
                  hall really covers: it replaces the drawn halls in "hid". "more" is added to "hid": places where the base
                  drawing shows something else than the deck at the rails (a roof edge in front, a frame over the track).
  --out FILE      write there instead of out/metro_x6.json
  --painted RUN   end a route inside the painted map: RUN is a painting run folder (ai_run_x6m). Where more than 300 m at an end
                  of a route lies outside the tiles that run has drawn, the route is cut to end 50 m beyond the last station
                  that is inside the painted area or within 100 m of it, and its "from" or "to" becomes that station.
  The order of the tracks comes from OpenStreetMap's route relations (route=subway), read once from Overpass and kept as
  data_x6/metro_routes.json (--fetch reads them again). Positions and rail heights come from render.py's own metro code
  (--flyovers --metro), so a train drawn from this file sits on the deck the renderer draws.

The file (JSON):
  {"v": 1, "lift": 9.6, "lines": [LINE, ...]}
  All pixels are pixels of the AI layer (out_ai_x6/meta.json: 8 px per metre, south-west view), x to the right, y down.
  lift is the number of pixels one metre of height raises a point on screen.
  LINE  = {"id": "blue", "ref": "1", "en": "Blue Line", "ta": "நீல வழித்தடம்", "c": "#3281c4", "routes": [ROUTE, ROUTE]}
          one ROUTE for each direction of travel
          qa/flyover/metro_more.py then adds "km" and "more" to each LINE (the whole line, for the viewer's drawing of the
          lines: a route cut with --painted holds only what the trains run). Run it after every run of this script.
  ROUTE = {"id": 7845610,            the OSM relation
           "from": "...", "to": "...",   the two ends, in English
           "len": 31312.4,           length of the path in metres
           "step": 8.0003,           metres between two points; point i is at distance i * step, the last point at len
           "x": [x0, dx, dx, ...],   where the train stands on the rails, at rail level: the first value is the pixel,
           "y": [y0, dy, dy, ...],     every later one is the step from the point before (x[i] = x0 + dx1 + ... + dxi)
           "h": [h, n, h, n, ...],   how far the rails are above the ground under them, in pixels, as runs: n points at h,
                                       then the next run. The ground under point i (for a shadow) is (x[i], y[i] + h[i]).
           "tun": [[d0, d1], ...],   stretches of distance in a tunnel; x, y there is the ground over the tunnel and h is 0
           "hid": [[d0, d1], ...],   stretches where a building, a higher deck or a station roof hides the train, measured every
                                       2 m: draw only the part of a car that lies outside them (a car is 22 m, a stretch can be 4 m)
           "st": [[d, "en", "ta"], ...]}   the stations in order: the distance where the middle of the train stops, and the
                                       name in English and Tamil ("" where OpenStreetMap has none)
  A train at distance d stands at the point between i = floor(d / step) and i + 1; its heading on screen is the direction from
  point i to point i + 1. To draw a train of several cars, place each car at its own distance. tun and hid never overlap.
"""
import json, math, os, sys, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
RAW, OUT = f'{ROOT}/data_x6/metro_routes.json', f'{ROOT}/out/metro_x6.json'
QUERY = """[out:json][timeout:180];
relation["route"="subway"](12.55,80.05,13.33,80.42)->.r;
.r out geom;
node(r.r); out;
way(r.r); out tags;
rel(br.r)["route_master"]; out tags;"""
STEP, ROOF = 8.0, 3.8                              # metres between points; a train's roof over the rails
NAMES = {'1': ('blue', 'Blue Line', 'நீல வழித்தடம்', '#3281c4'), '2': ('green', 'Green Line', 'பச்சை வழித்தடம்', '#53b848'),
         '4': ('yellow', 'Yellow Line', 'மஞ்சள் வழித்தடம்', '#ffdf00'), '2A': ('inter', 'Inter-Corridor Line', '', '#53b848')}

def fetch():
    req = urllib.request.Request('https://overpass-api.de/api/interpreter', data=urllib.parse.urlencode({'data': QUERY}).encode(),
                                 headers={'User-Agent': 'metro-routes-script/1.0'})
    raw = urllib.request.urlopen(req, timeout=240).read(); json.loads(raw)
    open(RAW, 'wb').write(raw); print(f'fetched {len(raw)} bytes -> {RAW}')

def tamil(s): return any('஀' <= c <= '௿' for c in s)

def spans(flags, step, total, gap=15.0, least=12.0):
    """runs of true flags as stretches of distance: short gaps between runs are closed, lone points dropped"""
    out = []
    for i, f in enumerate(flags):
        if not f: continue
        a, b = max(0.0, (i - 0.5) * step), min(total, (i + 0.5) * step)
        if out and a - out[-1][1] <= gap + 1e-6: out[-1][1] = b
        else: out.append([a, b])
    return [[round(a, 1), round(b, 1)] for a, b in out if b - a >= least]

def main():
    if '--fetch' in sys.argv or not os.path.exists(RAW): fetch()
    paint = sys.argv[sys.argv.index('--painted') + 1] if '--painted' in sys.argv else None
    halls_in = json.load(open(sys.argv[sys.argv.index('--halls') + 1])) if '--halls' in sys.argv else None
    out_file = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else OUT
    els = json.load(open(RAW))['elements']
    data = os.environ.get('METRO_DATA', 'data_x6')    # the map data the plain render was made from: data_x6t since the expansions (a wider map, the same tracks)
    sys.argv = ['render.py', '--data', f'{ROOT}/{data}', '--region', f'{ROOT}/{data}/region_wide.geojson', '--flyovers', '--metro']
    sys.path.insert(0, ROOT)
    import time, numpy as np, shapely
    import render as R
    t0 = time.time()
    def log(msg): print(f'[{time.time() - t0:5.0f}s] {msg}', flush=True)
    from shapely.geometry import LineString, Point, Polygon
    ai = json.load(open(f'{ROOT}/out_ai_x6/meta.json')); k = ai['scale']; ox, oy = ai['origin']; lift = 1.2 * k
    assert ai.get('view') == 'sw' and k == 2 * R.S
    D = R.load(); sea = R.sea_polygon(D['coast'])
    R.raise_roads(D['roads'], [p for p, _ in D['water']] + [sea] * (sea is not None))
    up = R.raise_metro(D['metro'], D['stops'], D['roads']); objs = []
    R.make_decks(D['roads'], objs, []); R.make_metro(up, D, objs, [])
    track = {w['id']: w for w in D['metro']}       # the tracks in service, as the renderer has them
    log(f'renderer geometry ready: {len(track)} tracks in service, {len(up)} of them raised')

    drawn = {(t_['i'], t_['j']) for t_ in json.load(open(f'{paint}/state.json'))['tiles'].values()
             if t_['status'] != 'sea' and any(x.get('check') for x in t_['tries'])} if paint else None
    def painted(e_, n_):                           # is the ground here inside a drawn tile (1024 px of the base, every 768 px)?
        px, py = ((e_ - n_) * k - ox) / 2, ((e_ + n_) * 0.5 * k - oy) / 2
        return any((i, j) in drawn for i in (int(px // 768), int(px // 768) - 1) for j in (int(py // 768), int(py // 768) - 1)
                   if i >= 0 and j >= 0 and px < i * 768 + 1024 and py < j * 768 + 1024)
    # ---- one path for each relation: its track ways in order, each turned the way the train runs
    nodes = {e['id']: e for e in els if e['type'] == 'node'}
    paths, lines = [], {}
    for r in els:
        t = r.get('tags', {})
        if r['type'] != 'relation' or t.get('type') != 'route' or t.get('construction') or t.get('ref') not in NAMES: continue
        ids = [m['ref'] for m in r['members'] if m['type'] == 'way' and m['role'] == '']
        if not ids or any(i not in track for i in ids): print(f"skipped {t['name']}: a track of it is not in service in the map data"); continue
        ends = lambda w: (R.pkey(w['line'].coords[0]), R.pkey(w['line'].coords[-1]))
        at, E, N, Z, T, broken = None, [], [], [], [], 0
        for n, i in enumerate(ids):
            w = track[i]; a, b = ends(w)
            if at is None: rev = len(ids) > 1 and a in ends(track[ids[1]]) and b not in ends(track[ids[1]])
            else: rev = b == at; broken += at not in (a, b)
            c = list((w['deck'] if w['up'] else w['line']).coords); z = list(w['zc']) if w['up'] else [0.0] * len(c)
            if rev: c, z = c[::-1], z[::-1]
            at = R.pkey(c[-1]); skip = 1 if E else 0      # the joint is the last point already
            E += [p[0] for p in c[skip:]]; N += [p[1] for p in c[skip:]]; Z += z[skip:]; T += [w['tun']] * (len(c) - skip)
        if broken: print(f"BROKEN relation {r['id']} {t['name']}: {broken} joints do not meet")
        E, N, Z = np.array(E), np.array(N), np.array(Z); dist = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(E), np.diff(N)))])
        n = max(2, round(dist[-1] / STEP) + 1); d = np.linspace(0.0, dist[-1], n)
        seg = np.clip(np.searchsorted(dist, d, side='right'), 1, len(dist) - 1)       # the piece each point lies on
        e, nn, z, tun = np.interp(d, dist, E), np.interp(d, dist, N), np.interp(d, dist, Z), np.array(T)[seg]
        inside = shapely.contains_xy(R.WORLD, e, nn)                                  # the part on the map: the longest run inside
        runs, i = [], 0
        while i < n:
            j = i
            while j < n and inside[j] == inside[i]: j += 1
            if inside[i]: runs.append((i, j))
            i = j
        i0, i1 = max(runs, key=lambda ab: ab[1] - ab[0]); cut = (d[i0], d[-1] - d[i1 - 1])
        e, nn, z, tun, d0 = e[i0:i1], nn[i0:i1], z[i0:i1], tun[i0:i1], d[i0]; total = d[i1 - 1] - d0; step = total / (len(e) - 1)
        stops = []
        line = LineString(np.column_stack([E, N]))
        for m in r['members']:
            if m['type'] != 'node' or m['role'] != 'stop' or m['ref'] not in nodes: continue
            nt = nodes[m['ref']].get('tags', {}); p = Point(R.tr.transform(m['lon'], m['lat'])); s = line.project(p) - d0
            name = nt.get('name', '')
            if 0 <= s <= total and line.distance(p) < 30:
                stops.append([round(s, 1), nt.get('name:en') or ('' if tamil(name) else name), nt.get('name:ta') or (name if tamil(name) else '')])
        stops.sort(); ends = [t.get('from', ''), t.get('to', '')]
        if drawn is not None:
            pt = np.array([painted(a, b) for a, b in zip(e, nn)]); m = len(pt)
            near = lambda d_: pt[max(0, int((d_ - 100) / step)):int((d_ + 100) / step) + 1].any()
            lead, trail = int(np.argmax(pt)) * step, int(np.argmax(pt[::-1])) * step
            ia, ib, inside = 0, m - 1, [s_ for s_ in stops if near(s_[0])]
            if lead > 300: ia = max(0, int((inside[0][0] - 50) / step)); ends[0] = inside[0][1]
            if trail > 300: ib = min(m - 1, int(math.ceil((inside[-1][0] + 50) / step))); ends[1] = inside[-1][1]
            if ia or ib < m - 1:
                lost = [s_[1] for s_ in stops if not ia * step <= s_[0] <= ib * step]
                print(f"{t['name']}: cut to the painted map: {ia * step / 1000:.2f} km off the start, {(m - 1 - ib) * step / 1000:.2f} km off the end "
                      f"(of that outside the painted area: {lead / 1000:.2f} and {trail / 1000:.2f} km); stations dropped: {lost}; now {ends[0]} -> {ends[1]}")
                e, nn, z, tun = e[ia:ib + 1], nn[ia:ib + 1], z[ia:ib + 1], tun[ia:ib + 1]; total = (ib - ia) * step; d0 += ia * step
                stops = [[round(s_[0] - ia * step, 1), s_[1], s_[2]] for s_ in stops if ia * step <= s_[0] <= ib * step]
        paths.append(dict(r=r, t=t, e=e, n=nn, z=z, tun=tun, total=total, step=step, stops=stops, cut=cut, ends=ends, d0=d0,
                          idle=sum(1 for m in r['members'] if m['type'] == 'node' and m['role'] != 'stop')))

    # ---- hidden: a ray from the train's roof towards the viewer, direction (1, 1, VZ), meets a building, a deck or a station roof
    B, halls, tops = D['buildings'], [q for w in up for q in w['stops']], {}
    def top_of(i):                                 # a building's height as the renderer draws it, worked out only for buildings a ray meets
        if i not in tops:
            poly, tags, oid = B[i]
            if R.station_block(poly, tags, halls): tops[i] = R.RAIL - 2.8             # a station's concourse block, under the platforms
            else: b = R.prep_building(poly, tags, oid); tops[i] = b['h'] + (b.get('pitch', 0) or 0)
        return tops[i]
    def tall(tags):                                # no building without one of these is drawn higher than 24 m
        return any(k_ in tags for k_ in ('height', 'building:levels', '_gh', 'man_made', 'tower:type')) or tags.get('building') in ('lighthouse', 'tower')
    polys = np.array([b for b, _, _ in B]); high = np.flatnonzero([tall(t) for _, t, _ in B])
    slab, sbot, stop_, hall = [], [], [], []       # the pieces of road decks, of the viaduct and of stations
    for _, kind, d_, _ in objs:
        if kind == 'deck':
            ring, z0, z1, solid, *rest = d_; metro = len(rest) > 3
            slab.append(Polygon(ring)); stop_.append(max(z0, z1) + (0 if metro else R.PARAPET)); sbot.append(0.0 if solid else min(z0, z1) - (R.BOX if metro else R.GIRDER)); hall.append(False)
        elif kind == 'hall':
            ring, z_, b_, *_ = d_; slab.append(Polygon(ring)); sbot.append(b_); stop_.append(z_ + R.HALL + R.VAULT); hall.append(True)
    slab = np.array(slab); bad = ~shapely.is_valid(slab); slab[bad] = shapely.buffer(slab[bad], 0)      # a piece folded over itself in a tight bend
    sbot, stop_, hall = np.array(sbot), np.array(stop_), np.array(hall)
    sets = [(shapely.STRtree(polys), None, 24.0), (shapely.STRtree(polys[high]), high, 260.0), (shapely.STRtree(slab), None, float(stop_.max()))]
    log(f'{len(polys)} buildings ({len(high)} may be tall) and {len(slab)} deck pieces and station bays can hide a train')
    FINE = 2.0                                     # the hidden test runs every 2 m, at the train's roof, the middle of its side and its wheels
    for p in paths:
        m = int(p['total'] // FINE) + 1; df = np.arange(m) * FINE; at = df / p['step']
        e, n, z = (np.interp(at, np.arange(len(p['e'])), p[k_]) for k_ in ('e', 'n', 'z'))
        tun = p['tun'][np.minimum(np.rint(at).astype(int), len(p['e']) - 1)]
        hid, inhall, tests = np.zeros(m, bool), np.zeros(m, bool), 0
        for up_ in (ROOF, ROOF / 2, 0.3):                  # hidden if any of the three is: a train half behind a roof is not drawn over it
            pt = z + up_
            for which, (tree, index, reach) in enumerate(sets):
                far = np.maximum((reach - pt) / R.VZ, 1.0)
                rays = shapely.linestrings(np.stack([np.column_stack([e, n]), np.column_stack([e + far, n + far])], 1))
                ri, gi = tree.query(rays, predicate='intersects'); tests += len(ri)
                bx = shapely.bounds(shapely.intersection(rays[ri], tree.geometries[gi]))     # the ray runs along (1, 1): t = x - e
                ta, tb = bx[:, 0] - e[ri], bx[:, 2] - e[ri]
                if which == 2: top, bot = stop_[gi], sbot[gi]
                else: top, bot = np.array([top_of(int(i)) for i in (gi if index is None else index[gi])]) + 2.0, 0.0     # 2 m more: parapets, tanks, roof huts
                hit = (pt[ri] + ta * R.VZ <= top) & (pt[ri] + tb * R.VZ >= bot) & ~np.isnan(ta)
                if which == 2: inhall[ri[hit & hall[gi]]] = True; hid[ri[hit & ~hall[gi]]] = True
                else: hid[ri[hit]] = True
        p['halls_drawn'] = spans(inhall & ~tun, FINE, p['total'], gap=10.0, least=0.0)
        if halls_in is not None:                   # the painted halls, given in distances of the uncut route
            inhall[:] = False
            got = halls_in.get(str(p['r']['id']), {})
            for a_, b_ in got.get('halls', []) + got.get('more', []): inhall |= (df >= a_ - p['d0']) & (df <= b_ - p['d0'])
        p['hid'] = spans((hid | inhall) & ~tun, FINE, p['total'], gap=6.0, least=0.0)
        log(f"{p['t']['name'][:60]}: {tests} ray tests")

    # ---- write
    for p in paths:
        t = p['t']; lid, en, ta, col = NAMES[t['ref']]
        x = np.rint((p['e'] - p['n']) * k - ox).astype(int); y = np.rint((p['e'] + p['n']) * 0.5 * k - p['z'] * lift - oy).astype(int)
        h = np.rint(p['z'] * lift).astype(int); rl = []
        for v in h.tolist():
            if rl and rl[-2] == v: rl[-1] += 1
            else: rl += [v, 1]
        tun = [[max(0.0, a_ - 6.0), min(round(p['total'], 1), b_ + 6.0)] for a_, b_ in spans(p['tun'], p['step'], p['total'], gap=0.0, least=0.0)]    # 6 m more: the mouth's frame
        route = {'id': p['r']['id'], 'from': p['ends'][0], 'to': p['ends'][1], 'len': round(p['total'], 1), 'step': round(p['step'], 4),
                 'x': [int(x[0])] + np.diff(x).tolist(), 'y': [int(y[0])] + np.diff(y).tolist(), 'h': rl,
                 'tun': tun, 'hid': p['hid'], 'st': p['stops']}
        lines.setdefault(t['ref'], {'id': lid, 'ref': t['ref'], 'en': en, 'ta': ta, 'c': t.get('colour', col).lower(), 'routes': []})['routes'].append(route)
        km = lambda ss: sum(b - a for a, b in ss) / 1000
        print(f"{en:20} {route['from']} -> {route['to']}: {p['total'] / 1000:.1f} km, {len(x)} points, {len(p['stops'])} stations"
              f" (+{p['idle']} not open), tunnel {km(tun):.1f} km, hidden {km(route['hid']):.1f} km in {len(route['hid'])} stretches,"
              f" cut off the map: {p['cut'][0] / 1000:.1f} km at the start, {p['cut'][1] / 1000:.1f} km at the end")
    body = json.dumps({'v': 1, 'lift': lift, 'lines': [lines[k_] for k_ in sorted(lines)]}, ensure_ascii=False, separators=(',', ':'))
    open(out_file, 'w', encoding='utf-8').write(body)
    json.dump({str(p['r']['id']): dict(d0=p['d0'], halls=p['halls_drawn']) for p in paths}, open(out_file + '.halls_drawn.json', 'w'))
    import gzip
    print(f'{out_file}: {len(body.encode()) / 1e3:.0f} kB, {len(gzip.compress(body.encode())) / 1e3:.0f} kB gzipped')

if __name__ == '__main__':
    main()
