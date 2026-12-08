"""Where MTC's buses ride up on a flyover, and where something drawn in front of them hides them: for the app's bus.js.

usage: uv run python bus_cover.py APP_PUBLIC [--data data_x6t] [--dry]
  APP_PUBLIC is the app's web/public folder as its tools/bus_routes.py wrote it (bus_x6.json and bus_x6/N.json). Run this after
  every run of bus_routes.py: it adds two keys to the shapes in bus_x6/N.json and writes those files again in place.
  --dry  measures and prints, and writes nothing.

The keys, both in metres along the shape as the page measures them from the shape's own points:
  "up":  [d, z, d, z, ...]   the road's height over the ground where the shape runs on a flyover deck: knots of metres along
                             and decimetres of height, linear between them; 0 at each foot. Absent on a shape that stays on the ground.
  "hid": [[d0, d1], ...]     stretches where a building, a road deck, the metro's viaduct or a station hall stands between the bus
                             and the viewer (metro_routes.py's test: a ray towards the viewer, from the bus's middle for a deck
                             or a hall, from its roof for a building; see ROOF).

A shape runs on a deck where it lies within NEAR metres of a raised road of the renderer's (render.py --flyovers) and runs the
same way, for at least RUN metres, and climbs at least half a deck's height. MTC's route lines follow the mapped roads closely
(at Kathipara and on the long straight flyovers, a line on a deck stays within about 3 m of its centre line, and one on the
road beside or under it 5 to 12 m away), so a bus on the road under a flyover is told from one on top by that distance.
"""
import json, math, os, sys, time
from pathlib import Path

ROOT = os.path.dirname(os.path.abspath(__file__))
STEP = 2.0                 # metres between the points tested along a shape
NEAR = 3.5                 # metres: a shape this near a deck's centre line, running its way, is on it
ALIGN = math.cos(math.radians(20))
RUN = 40.0                 # metres: a shorter run on a deck is a crossing or a brush past, not a ride
ROOF, MIDDLE = 3.2, 1.6    # heights on a bus (m). A deck, the viaduct or a station hall hides a bus where it hides its middle; a
                           # building only where it hides its roof too, the whole bus (3 Dec 2026: the metro's test, roof, middle or wheels, hid
                           # buses on open roads, where MTC's lines run a few metres off the painted road and the painted buildings differ)
SNAP = 8.0                 # metres: a ground point is tested from the nearest road centre line this near (see the hidden test)
ROOF_EXTRA = 0.5           # metres over a building's drawn height for what stands on its roof (the metro test's 2 m hid too much here)
K = 8.0                    # art pixels to a metre (out_ai_x6/meta.json's scale)


def main():
    argv = sys.argv[:]; pub = Path(argv[1]); dry = '--dry' in argv
    data = argv[argv.index('--data') + 1] if '--data' in argv else 'data_x6t'
    sys.argv = ['render.py', '--data', f'{ROOT}/{data}', '--region', f'{ROOT}/{data}/region_wide.geojson', '--flyovers', '--metro']
    sys.path.insert(0, ROOT)
    import numpy as np, shapely
    from shapely.geometry import Polygon
    import render as R
    t0 = time.time()
    def log(msg): print(f'[{time.time() - t0:5.0f}s] {msg}', flush=True)
    ai = json.load(open(f'{ROOT}/ai_x6t_view/meta.json')); ox, oy = ai['origin']
    assert ai.get('view') == 'sw' and ai['scale'] == K

    # ---- the shapes, as the page has them: art pixels, and metres along from the same points
    index = json.load(open(pub / 'bus_x6.json'))
    shapes = {}
    for f in sorted((pub / 'bus_x6').glob('*.json')):
        for k_, s in json.load(open(f))['shapes'].items():
            x, y = np.cumsum(s['x']).astype(float), np.cumsum(s['y']).astype(float)
            e, n = ((x + ox) / K + (y + oy) / (K / 2)) / 2, ((y + oy) / (K / 2) - (x + ox) / K) / 2   # the renderer's view frame (metres)
            cum = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(e), np.diff(n)))])
            shapes[int(k_)] = dict(f=f, e=e, n=n, cum=cum)
    assert len(shapes) == len(index['shapes'])
    # every STEP metres along every shape; a point's place is kept to a metre, so shapes on one road share their tests
    pe, pn, pd, ps, hx, hy = [], [], [], [], [], []
    for k_, s in shapes.items():
        d = np.arange(0.0, s['cum'][-1] + 1e-9, STEP); s['d'] = d
        e, n = np.interp(d, s['cum'], s['e']), np.interp(d, s['cum'], s['n'])
        seg = np.clip(np.searchsorted(s['cum'], d, side='right') - 1, 0, len(s['e']) - 2)
        ux, uy = np.diff(s['e'])[seg], np.diff(s['n'])[seg]; L = np.hypot(ux, uy); L[L == 0] = 1
        pe.append(e); pn.append(n); pd.append(d); ps.append(np.full(len(d), k_)); hx.append(ux / L); hy.append(uy / L)
    pe, pn, pd, ps, hx, hy = (np.concatenate(a) for a in (pe, pn, pd, ps, hx, hy))
    log(f'{len(shapes)} shapes, {len(pe):,} points every {STEP:.0f} m')

    # ---- the renderer's raised roads and the pieces that can hide a bus, as metro_routes.py builds them
    D = R.load(); sea = R.sea_polygon(D['coast'])
    R.raise_roads(D['roads'], [p for p, _ in D['water']] + [sea] * (sea is not None))
    up = R.raise_metro(D['metro'], D['stops'], D['roads']); objs = []
    R.make_decks(D['roads'], objs, []); R.make_metro(up, D, objs, [])
    decks = [r for r in D['roads'] if r['lay']]
    log(f'renderer geometry: {len(decks)} raised roads, {len(objs)} deck and station pieces')
    if '--dump' in argv:                       # for looking at: the decks and the shapes, in the view frame
        import pickle
        ground = [(list(r['line'].coords), r['cls'], r['w']) for r in D['roads'] if not r['lay'] and r['cls'] not in R.PATHS]
        pickle.dump(dict(decks=[(list(r['deck'].coords), list(r['z']), r['lay']) for r in decks], ground=ground,
                         shapes={k_: (s['e'], s['n']) for k_, s in shapes.items()}), open(argv[argv.index('--dump') + 1], 'wb'))
        log('dumped')

    # ---- on a deck: near a raised road's centre line and running its way
    lines = np.array([r['deck'] for r in decks]); tree = shapely.STRtree(lines)
    pts = shapely.points(pe, pn)
    pi, li = tree.query(pts, predicate='dwithin', distance=NEAR)
    dist = shapely.distance(pts[pi], lines[li])
    t_ = shapely.line_locate_point(lines[li], pts[pi])
    a_ = shapely.line_interpolate_point(lines[li], np.maximum(t_ - 1.0, 0.0)); b_ = shapely.line_interpolate_point(lines[li], t_ + 1.0)
    dx, dy = shapely.get_x(b_) - shapely.get_x(a_), shapely.get_y(b_) - shapely.get_y(a_); dl = np.hypot(dx, dy); dl[dl == 0] = 1
    ok = np.abs(dx / dl * hx[pi] + dy / dl * hy[pi]) >= ALIGN
    pi, li, dist, t_ = pi[ok], li[ok], dist[ok], t_[ok]
    order = np.lexsort((dist, pi)); pi, li, t_ = pi[order], li[order], t_[order]
    first = np.concatenate([[True], pi[1:] != pi[:-1]]); pi, li, t_ = pi[first], li[first], t_[first]   # each point's nearest such deck
    zdeck = np.zeros(len(pe)); on = np.zeros(len(pe), bool); on[pi] = True
    zdeck[pi] = [float(np.interp(t, decks[l]['cum'], decks[l]['z'])) for t, l in zip(t_, li)]
    log(f'{on.sum():,} points within {NEAR} m of a deck running its way')

    # per shape: runs on a deck (short gaps closed), kept when long enough and climbing; then no faster rise or fall than a ramp
    grade = R.DECK / R.RAMP * 1.5
    pz = np.zeros(len(pe)); span = {}
    o = 0
    for k_, s in shapes.items():
        m = len(s['d']); span[k_] = (o, o + m); f, z = on[o:o + m].copy(), zdeck[o:o + m].copy(); o += m
        idx_ = np.flatnonzero(f)
        if not len(idx_): continue
        for a, b in zip(idx_, idx_[1:]):                       # a gap of up to 30 m inside a run: across it, the height runs straight
            if 1 < b - a <= 15: z[a + 1:b] = np.interp(np.arange(a + 1, b), [a, b], [z[a], z[b]]); f[a + 1:b] = True
        keep = np.zeros(m, bool); i = 0
        while i < m:
            if not f[i]: i += 1; continue
            j = i
            while j < m and f[j]: j += 1
            if (j - i) * STEP >= RUN and z[i:j].max() >= R.DECK / 2: keep[i:j] = True
            i = j
        z = np.where(keep, z, 0.0)
        for i in range(1, m): z[i] = max(z[i], z[i - 1] - grade * STEP)
        for i in range(m - 2, -1, -1): z[i] = max(z[i], z[i + 1] - grade * STEP)
        pz[span[k_][0]:span[k_][1]] = z
    log(f'{(pz > 0).sum() * STEP / 1000:,.0f} km of bus route up on decks')
    if dry: return

    # ---- hidden: metro_routes.py's test. A ray from the bus towards the viewer, direction (1, 1, VZ), meets a building, a deck
    # or a station hall. Every place along the shapes is tested once: to a metre, and its height to half a metre
    B_, halls, tops = D['buildings'], [q for w in up for q in w['stops']], {}
    def top_of(i):                                 # a building's height as the renderer draws it, worked out only for buildings a ray meets
        if i not in tops:
            poly, tags, oid = B_[i]
            if R.station_block(poly, tags, halls): tops[i] = R.RAIL - 2.8
            else: b = R.prep_building(poly, tags, oid); tops[i] = b['h'] + (b.get('pitch', 0) or 0)
        return tops[i]
    def tall(tags):
        return any(k_ in tags for k_ in ('height', 'building:levels', '_gh', 'man_made', 'tower:type')) or tags.get('building') in ('lighthouse', 'tower')
    polys = np.array([b for b, _, _ in B_]); high = np.flatnonzero([tall(t) for _, t, _ in B_])
    slab, sbot, stop_ = [], [], []
    for _, kind, d_, _ in objs:
        if kind == 'deck':
            ring, z0, z1, solid, *rest = d_; metro = len(rest) > 3
            slab.append(Polygon(ring)); stop_.append(max(z0, z1) + (0 if metro else R.PARAPET)); sbot.append(0.0 if solid else min(z0, z1) - (R.BOX if metro else R.GIRDER))
        elif kind == 'hall':
            ring, z_, b_, *_ = d_; slab.append(Polygon(ring)); sbot.append(b_); stop_.append(z_ + R.HALL + R.VAULT)
    slab = np.array(slab); bad = ~shapely.is_valid(slab); slab[bad] = shapely.buffer(slab[bad], 0)
    sbot, stop_ = np.array(sbot), np.array(stop_)
    sets = [(shapely.STRtree(polys), None, 24.0), (shapely.STRtree(polys[high]), high, 260.0), (shapely.STRtree(slab), None, float(stop_.max()))]
    # tested from the road itself: a point on the ground moves to the nearest mapped road's centre line within SNAP metres (half of
    # MTC's line runs within 2 m of it, but a sixth more than 5 m off, into the shop fronts the painted road is lined with)
    ground = np.array([r['line'] for r in D['roads'] if not r['lay'] and r['cls'] not in R.PATHS]); gt = shapely.STRtree(ground)
    low = np.flatnonzero(pz == 0); gp = shapely.points(pe[low], pn[low])
    (qi, ri), qd = gt.query_nearest(gp, max_distance=SNAP, return_distance=True, all_matches=False)
    on_road = shapely.line_interpolate_point(ground[ri], shapely.line_locate_point(ground[ri], gp[qi]))
    te, tn = pe.copy(), pn.copy(); te[low[qi]] = shapely.get_x(on_road); tn[low[qi]] = shapely.get_y(on_road)
    log(f'{len(qi):,} of {len(low):,} ground points tested from a road centre line, moved {np.median(qd):.1f} m in the middle')
    pe, pn = te, tn
    e0, n0 = pe.min(), pn.min()
    ei, ni, zi = np.rint(pe - e0).astype(np.int64), np.rint(pn - n0).astype(np.int64), np.rint(pz * 2).astype(np.int64)
    key = (ei * 200000 + ni) * 128 + zi
    uk, first_, back = np.unique(key, return_index=True, return_inverse=True)
    ue, un, uz = pe[first_], pn[first_], pz[first_]
    log(f'{len(polys):,} buildings ({len(high):,} may be tall) and {len(slab):,} deck pieces and halls can hide a bus; {len(uk):,} places to test')
    hid = np.zeros(len(uk), bool); tests = 0; CH = 200_000
    for c0 in range(0, len(uk), CH):
        e, n, z = ue[c0:c0 + CH], un[c0:c0 + CH], uz[c0:c0 + CH]; h_ = np.zeros(len(e), bool)
        for which, (tr_, index, reach) in enumerate(sets):
            pt = z + (MIDDLE if which == 2 else ROOF); live = np.flatnonzero(~h_)
            if not len(live): continue
            far = np.maximum((reach - pt[live]) / R.VZ, 1.0)
            rays = shapely.linestrings(np.stack([np.column_stack([e[live], n[live]]), np.column_stack([e[live] + far, n[live] + far])], 1))
            ri, gi = tr_.query(rays, predicate='intersects'); tests += len(ri)
            if not len(ri): continue
            bx = shapely.bounds(shapely.intersection(rays[ri], tr_.geometries[gi]))
            ta, tb = bx[:, 0] - e[live][ri], bx[:, 2] - e[live][ri]
            if which == 2: top, bot = stop_[gi], sbot[gi]
            else: top, bot = np.array([top_of(int(i)) for i in (gi if index is None else index[gi])]) + ROOF_EXTRA, 0.0
            hit = (pt[live][ri] + ta * R.VZ <= top) & (pt[live][ri] + tb * R.VZ >= bot) & ~np.isnan(ta)
            h_[live[ri[hit]]] = True
        hid[c0:c0 + CH] = h_
        log(f'tested {min(c0 + CH, len(uk)):,} of {len(uk):,} places ({tests:,} ray meets), {hid[:c0 + CH].mean() * 100:.1f}% hidden')
    phid = hid[back]

    # ---- write: each shape's height knots and hidden stretches, in its route file
    files, km_up, km_hid = {}, 0.0, 0.0
    for k_, s in shapes.items():
        a, b = span[k_]; d, z, hh = s['d'], pz[a:b], phid[a:b]; total = s['cum'][-1]
        files.setdefault(s['f'], json.load(open(s['f'])))
        body = files[s['f']]['shapes'][str(k_)]; body.pop('up', None); body.pop('hid', None)
        if z.max() > 0:
            keep = knots(d, z, 0.15)
            body['up'] = [v for i in keep for v in (round(float(d[i]), 1), int(round(z[i] * 10)))]
            km_up += (z > 0).sum() * STEP / 1000
        ss = spans(hh, STEP, total)
        if ss: body['hid'] = ss; km_hid += sum(q - p for p, q in ss) / 1000
    for f, body in files.items():
        f.write_text(json.dumps(body, separators=(',', ':')), encoding='utf-8')
    log(f'wrote {len(files)} route files: {km_up:,.0f} km up on decks, {km_hid:,.0f} km hidden (of {sum(s["cum"][-1] for s in shapes.values()) / 1000:,.0f} km)')


def knots(d, z, eps):
    """the points of a height profile to keep (Douglas-Peucker in metres), its feet and every turn of it within eps"""
    nz = [i for i in range(len(z)) if z[i] > 0 or (i > 0 and z[i - 1] > 0) or (i + 1 < len(z) and z[i + 1] > 0)]
    keep, i = set(), 0
    while i < len(nz):                             # each lifted run with a ground point at each end
        j = i
        while j + 1 < len(nz) and nz[j + 1] == nz[j] + 1: j += 1
        a, b = nz[i], nz[j]; todo = [(a, b)]; keep |= {a, b}
        while todo:
            p, q = todo.pop()
            if q - p < 2: continue
            f = z[p] + (z[q] - z[p]) * (d[p + 1:q] - d[p]) / (d[q] - d[p]); err = abs(z[p + 1:q] - f); m = int(err.argmax())
            if err[m] > eps: keep.add(p + 1 + m); todo += [(p, p + 1 + m), (p + 1 + m, q)]
        i = j + 1
    return sorted(keep)


def spans(flags, step, total, gap=6.0, least=0.0):
    """runs of true flags as stretches of distance: short gaps between runs are closed (metro_routes.py's)"""
    out = []
    for i, f in enumerate(flags):
        if not f: continue
        a, b = max(0.0, (i - 0.5) * step), min(total, (i + 0.5) * step)
        if out and a - out[-1][1] <= gap + 1e-6: out[-1][1] = b
        else: out.append([a, b])
    return [[round(a, 1), round(b, 1)] for a, b in out if b - a >= least]


if __name__ == '__main__':
    main()
