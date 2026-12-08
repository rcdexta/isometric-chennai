"""Inventory of metro painting faults, driven by the route file: at every point where a train is drawn in the open, what does the
painted art show at the rails, against the base drawing?
usage (repo root): uv run python qa/flyover/metro_faults.py features OUT.npz [ROUTES.json]   measure every route point (art: out_ai_x6m, else
                   out_ai_x6f, else out_ai_x6). ROUTES: a route file; default out/metro_x6.json. Use the uncut one to cover all painted viaduct.
Other steps import this file."""
import json, os, sys
import numpy as np
from PIL import Image
from functools import lru_cache
Image.MAX_IMAGE_PIXELS = None
C = 4096
ART = tuple(os.environ['METRO_ART'].split(',')) if os.environ.get('METRO_ART') else ('out_ai_x6m/chunks', 'out_ai_x6f/chunks', 'out_ai_x6/chunks')      # since the expansions: METRO_ART=ai_x6t_view/chunks METRO_BASE=out_x6t/chunks
BASE = os.environ.get('METRO_BASE', 'out_x6m/chunks')
HALF_T, HALF_S = 32, 22          # the window around a rail point, in art pixels: along the track and across it

@lru_cache(maxsize=48)
def art_chunk(cx, cy):
    for d in ART:
        p = f'{d}/{cx}_{cy}.png'
        if os.path.exists(p): return np.asarray(Image.open(p).convert('RGB'))
    return None
@lru_cache(maxsize=48)
def base_chunk(cx, cy):
    p = f'{BASE}/{cx}_{cy}.png'
    return np.asarray(Image.open(p).convert('RGB')) if os.path.exists(p) else None

def sample(get, xs, ys):
    """pixels at float positions (nearest), from chunked images"""
    xi, yi = np.rint(xs).astype(int), np.rint(ys).astype(int); out = np.zeros(xi.shape + (3,), np.uint8)
    for cx in np.unique(xi // C):
        for cy in np.unique(yi // C):
            m = (xi // C == cx) & (yi // C == cy); ch = get(int(cx), int(cy))
            if ch is not None and m.any(): out[m] = ch[yi[m] - cy * C, xi[m] - cx * C]
    return out

def decode(r):
    x, y = np.cumsum(r['x']).astype(float), np.cumsum(r['y']).astype(float); h = np.repeat(r['h'][0::2], r['h'][1::2]).astype(float); n = len(x)
    d = np.arange(n) * r['step']; d[-1] = r['len']
    inside = lambda spans: np.any([(d >= a) & (d <= b) for a, b in spans], 0) if spans else np.zeros(n, bool)
    return x, y, h, d, inside(r['tun']), inside(r['hid'])

def windows(x, y, i):
    """sample positions of the window at point i: [across, along] grids of x and y, and the unit vectors"""
    a, b = max(i - 1, 0), min(i + 1, len(x) - 1); u = np.array([x[b] - x[a], y[b] - y[a]]); u /= np.hypot(*u) or 1; n = np.array([-u[1], u[0]])
    t, s = np.arange(-HALF_T, HALF_T + 1), np.arange(-HALF_S, HALF_S + 1)
    return x[i] + t[None, :] * u[0] + s[:, None] * n[0], y[i] + t[None, :] * u[1] + s[:, None] * n[1], u, n

DECK = np.array([[196, 190, 176], [110, 106, 99], [143, 135, 123], [91, 72, 56], [163, 168, 173], [125, 117, 106], [164, 156, 144]])   # trackbed, rails, ballast, sleeper, steel + speckles
def painted_test(run='ai_run_x6m'):
    T = json.load(open(f'{run}/state.json'))['tiles']
    drawn = {(t['i'], t['j']) for t in T.values() if t['status'] != 'sea' and any(x.get('check') for x in t['tries'])}
    def painted(x, y):                             # AI-layer pixels of the ground point
        px, py = x / 2, y / 2
        return any((i, j) in drawn for i in (int(px // 768), int(px // 768) - 1) for j in (int(py // 768), int(py // 768) - 1) if i >= 0 and j >= 0 and px < i * 768 + 1024 and py < j * 768 + 1024)
    return painted

def features(F):
    rows = []; painted = painted_test()
    for L in F['lines']:
        for ri, r in enumerate(L['routes']):
            x, y, h, d, tun, hid = decode(r)
            for i in range(len(x)):
                if tun[i] or not painted(x[i], y[i] + h[i]): continue
                X, Y, u, n = windows(x, y, i)
                a = sample(art_chunk, X, Y).astype(np.float32); b = sample(base_chunk, X / 2, Y / 2).astype(np.int32)
                core = slice(HALF_S - 10, HALF_S + 11)
                lum = a.mean(-1); sat = a.max(-1) - a.min(-1)
                # the base at the rails: deck colours only -> the base draws open track here
                bc = b[HALF_S - 5:HALF_S + 6]; k_ = bc.sum(-1, keepdims=True) / 616.0        # the trackbed and rails, or the deck's concrete in any shade
                bd = (np.abs(bc[:, :, None, :] - DECK[None, None]).sum(-1).min(-1) < 24) | ((np.abs(bc - k_ * np.array([214, 208, 194])).sum(-1) < 10) & (k_[..., 0] > 0.5))
                # lines along the track (rails): the profile across the track, averaged along it, high-passed
                p = lum.mean(1); k = np.ones(9) / 9; hp = (p - np.convolve(np.pad(p, 4, mode='edge'), k, 'valid'))[4:-4]
                q = lum[core].mean(0); hq = (q - np.convolve(np.pad(q, 4, mode='edge'), k, 'valid'))[4:-4]
                m = a[core].reshape(-1, 3).mean(0)
                green = ((a[..., 1] > a[..., 0] + 18) & (a[..., 1] > a[..., 2] + 18))[core].mean()
                vivid = ((sat > 90) & ~((a[..., 1] > a[..., 0] + 18) & (a[..., 1] > a[..., 2] + 18)))[core].mean()
                blue = ((a[..., 2] > a[..., 0] + 14) & (lum > 140))[core].mean()
                rows.append((L['id'], ri, i, d[i], bool(hid[i]), x[i], y[i], h[i], float(bd.mean()), *m, float(np.abs(hp).max()), float(hp.std()), float(hq.std()),
                             float(lum[core].std()), float(green), float(vivid), float(blue), float(u[0]), float(u[1])))
    return rows
COLS = 'line route i d hid x y h base_open r g b rail_max rail_std cross_std lum_std green vivid blue ux uy'.split()

if __name__ == '__main__' and sys.argv[1] == 'features':
    F = json.load(open(sys.argv[3] if len(sys.argv) > 3 else 'out/metro_x6.json')); rows = features(F)
    np.savez(sys.argv[2], line=np.array([r[0] for r in rows]), data=np.array([r[1:] for r in rows], float)); print(len(rows), 'points measured ->', sys.argv[2])

# ---------------------------------------------------------------- hits and contact sheets
#   uv run python qa/flyover/metro_faults.py hits FEATURES.npz OUT.json [SHEETS_DIR]
# An open point (not in tun, not in hid) is flagged when the art at the rails does not look like open track:
#   cover    no rails: the profile across the track has no thin lines along it (rail_std < 15), or the window is flat (lum_std < 30),
#            or the rails' place is pale blue (blue > 0.2): a glass or ribbed station roof, whose ribs along the track read as rails
#   vehicle  vivid colours on the deck (vivid > 0.04);  tree: green on the deck (green > 0.10)
#   base     the base itself shows something other than deck at the rails (base_open < 0.8): the hid data misses an occluder
# Flagged points of one route join into stretches (a gap of one point is closed); stretches of different routes at the same place
# (the two tracks, the Inter-Corridor service) make one hit.
def hits(npz):
    z = np.load(npz); line, D = z['line'], z['data']; c = {k: n for n, k in enumerate(COLS[1:])}
    out = []
    for L in sorted(set(line)):
        for ri in (0, 1):
            m = np.flatnonzero((line == L) & (D[:, c['route']] == ri)); R = D[m]
            op = R[:, c['hid']] == 0; bo = R[:, c['base_open']] > 0.8
            kinds = {'cover': op & bo & ((R[:, c['rail_std']] < 15) | (R[:, c['lum_std']] < 30) | (R[:, c['blue']] > 0.2)), 'vehicle': op & bo & (R[:, c['vivid']] > 0.04),
                     'tree': op & bo & (R[:, c['green']] > 0.10), 'base': op & ~bo}
            for kind, f in kinds.items():
                idx = np.flatnonzero(f); runs = []
                for j in idx:
                    if runs and R[j, c['i']] - runs[-1][1] <= 2: runs[-1][1] = R[j, c['i']]; runs[-1][2].append(j)
                    else: runs.append([R[j, c['i']], R[j, c['i']], [j]])
                for a, b, js in runs:
                    out.append(dict(line=L, route=ri, kind=kind, i0=int(a), i1=int(b), d0=float(R[js[0], c['d']]), d1=float(R[js[-1], c['d']]), n=len(js),
                                    x=float(R[js, c['x']].mean()), y=float(R[js, c['y']].mean()), h=float(R[js, c['h']].mean())))
    groups = []                                    # the same place seen from several routes
    for s in sorted(out, key=lambda s: (s['kind'], s['x'])):
        g = next((g for g in groups if g['kind'] == s['kind'] and abs(g['x'] - s['x']) < 220 and abs(g['y'] - s['y']) < 220), None)
        if g: g['parts'].append(s); g['x'] = float(np.mean([p['x'] for p in g['parts']])); g['y'] = float(np.mean([p['y'] for p in g['parts']]))
        else: groups.append(dict(kind=s['kind'], x=s['x'], y=s['y'], parts=[s]))
    order = {'blue': 0, 'green': 1, 'yellow': 2, 'inter': 3}
    for g in groups:
        p = min(g['parts'], key=lambda p: (order[p['line']], p['route'])); g.update(line=p['line'], route=p['route'], d0=p['d0'], d1=p['d1'], len=max(q['d1'] - q['d0'] for q in g['parts']) + 8.0)
    groups.sort(key=lambda g: (g['kind'], order[g['line']], g['route'], g['d0']))
    for n, g in enumerate(groups): g['id'] = f"{g['kind'][0]}{n:03d}"
    return groups

def crop(get, x0, y0, w, h, scale=1):
    out = Image.new('RGB', (w, h))
    for cx in range(int(x0 // C), int((x0 + w * scale - 1) // C) + 1):
        for cy in range(int(y0 // C), int((y0 + h * scale - 1) // C) + 1):
            ch = get(cx, cy)
            if ch is not None: out.paste(Image.fromarray(ch), (int(cx * C - x0), int(cy * C - y0)))
    return out

def sheets(groups, F, folder, tag, W=640, H=448, rows=4):
    from PIL import ImageDraw
    from proj import px_to_ll
    ai = json.load(open('out_ai_x6/meta.json')); R = {(L['id'], ri): decode(r) for L in F['lines'] for ri, r in enumerate(L['routes'])}
    os.makedirs(folder, exist_ok=True)
    for s0 in range(0, len(groups), rows):
        part = groups[s0:s0 + rows]; sheet = Image.new('RGB', (W * 2 + 10, (H + 22) * len(part)), 'white'); dr = ImageDraw.Draw(sheet)
        for n, g in enumerate(part):
            x0, y0 = int(g['x'] - W / 2), int(g['y'] - H / 2 - 20); a = crop(art_chunk, x0, y0, W, H)
            b = crop(base_chunk, x0 // 2, y0 // 2, W // 2, H // 2).resize((W, H), Image.NEAREST); da = ImageDraw.Draw(a)
            for p in g['parts']:                   # the flagged stretch: ticks beside the track, so the rails stay visible
                x, y, h, d, tun, hid = R[(p['line'], p['route'])]
                for i in range(p['i0'], p['i1'] + 1):
                    a_, b_ = max(i - 1, 0), min(i + 1, len(x) - 1); u = np.array([x[b_] - x[a_], y[b_] - y[a_]]); u /= np.hypot(*u) or 1; nn = np.array([-u[1], u[0]])
                    for sg in (-1, 1): da.line([(x[i] - x0 + sg * 30 * nn[0], y[i] - y0 + sg * 30 * nn[1]), (x[i] - x0 + sg * 40 * nn[0], y[i] - y0 + sg * 40 * nn[1])], fill=(255, 0, 255), width=3)
            lon, lat = px_to_ll(ai, g['x'], g['y'] + g['parts'][0]['h']); g['lon'], g['lat'] = round(float(lon), 5), round(float(lat), 5)
            g['tile'] = f"{int((g['x'] / 2 - 128) // 768)}_{int((g['y'] / 2 - 128) // 768)}"
            y1 = n * (H + 22); sheet.paste(a, (0, y1 + 22)); sheet.paste(b, (W + 10, y1 + 22))
            dr.text((4, y1 + 5), f"{g['id']} {g['kind']}  {g['line']} route {g['route']}  d {g['d0']:.0f}-{g['d1']:.0f} m ({g['len']:.0f} m)  {g['lat']}, {g['lon']}  tile ~{g['tile']}  routes: {sorted({(p['line'], p['route']) for p in g['parts']})}", fill='black')
        sheet.save(f'{folder}/{tag}_{s0 // rows:02d}.png')
    return groups

if __name__ == '__main__' and sys.argv[1] == 'hits':
    sys.path.insert(0, '.')
    F = json.load(open(os.environ.get('ROUTES', 'out/metro_x6.json'))); G = hits(sys.argv[2])
    import collections
    print('hits by kind:', dict(collections.Counter(g['kind'] for g in G)), '; by kind and line:', dict(collections.Counter((g['kind'], g['line']) for g in G)))
    if len(sys.argv) > 4:
        for kind in sorted({g['kind'] for g in G}): sheets([g for g in G if g['kind'] == kind], F, sys.argv[4], kind)
    json.dump(G, open(sys.argv[3], 'w'), indent=0)


# ---------------------------------------------------------------- what really covers the rails, for the route file's "hid"
#   uv run python qa/flyover/metro_faults.py cover ROUTES_FULL.json OUT.json
# Every 2 m along every uncut route: does the base drawing show the deck at the rails (else something stands in front), and inside
# and around each drawn station hall: where does the painted hall begin and end (the rails are not to be seen under its roof)?
# Around a painted hall (its drawn extent and 8 m on) only the painting counts: the base's hall roof adds nothing to "more".
# The hall's ends are found by hall_extent (roof against open track, from the same painting), then 2 m are added at each end.
def at_distance(R_, dist):
    x, y, h, d, tun, hid = R_; step = d[1] - d[0]; f = np.clip(dist / step, 0, len(x) - 1.001); i = np.floor(f).astype(int); t = f - i
    X, Y, H = x[i] + (x[i + 1] - x[i]) * t, y[i] + (y[i + 1] - y[i]) * t, h[i] + (h[i + 1] - h[i]) * t
    u = np.column_stack([x[i + 1] - x[i], y[i + 1] - y[i]]); u /= np.maximum(np.hypot(u[:, 0], u[:, 1]), 1e-9)[:, None]
    return X, Y, H, u

def fine(R_, dist, half_t=10):
    """per distance: (the base shows deck at the rails, the art shows rails)"""
    X, Y, H, u = at_distance(R_, dist); n = np.column_stack([-u[:, 1], u[:, 0]]); t, s_ = np.arange(-half_t, half_t + 1), np.arange(-HALF_S, HALF_S + 1)
    gx = X[:, None, None] + t[None, None, :] * u[:, 0, None, None] + s_[None, :, None] * n[:, 0, None, None]
    gy = Y[:, None, None] + t[None, None, :] * u[:, 1, None, None] + s_[None, :, None] * n[:, 1, None, None]
    a = sample(art_chunk, gx, gy).astype(np.float32); b = sample(base_chunk, gx / 2, gy / 2).astype(np.int32)
    bc = b[:, HALF_S - 5:HALF_S + 6]; k_ = bc.sum(-1, keepdims=True) / 616.0
    bd = (np.abs(bc[..., None, :] - DECK).sum(-1).min(-1) < 24) | ((np.abs(bc - k_ * np.array([214, 208, 194])).sum(-1) < 10) & (k_[..., 0] > 0.5))
    lum = a.mean(-1); p = lum.mean(2); pad = np.pad(p, ((0, 0), (4, 4)), mode='edge'); sm = np.stack([pad[:, j:j + p.shape[1]] for j in range(9)]).mean(0)
    core = slice(HALF_S - 10, HALF_S + 11); blue = ((a[..., 2] > a[..., 0] + 14) & (lum > 140))[:, core].reshape(len(dist), -1).mean(1)
    return bd.reshape(len(dist), -1).mean(1) > 0.8, ((p - sm)[:, 4:-4].std(1) >= 15) & (blue <= 0.2)     # a pale blue roof's ribs are no rails

def runs(flags, dist, gap=4.0):
    out = []
    for f, d_ in zip(flags, dist):
        if not f: continue
        if out and d_ - out[-1][1] <= gap + 1e-6: out[-1][1] = float(d_)
        else: out.append([float(d_), float(d_)])
    return out

def hall_extent(R_, a, b, ok, dist, scale=1.5, floor=10.0):
    """where the painted hall over a drawn hall [a, b] begins and ends: every 2 m from 40 m before to 40 m after it, the art across the
    rails is compared with the open track of the same painting just before the drawn hall and just after it (12 to 40 m out). A step
    that looks like neither is under the roof; the hall is the run of such steps through the middle. None where a reference is
    missing or the middle looks like open track (no hall painted)."""
    d = np.arange(a - 40, b + 40.1, 2.0); X, Y, H, u = at_distance(R_, d); n = np.column_stack([-u[:, 1], u[:, 0]]); t, s_ = np.arange(-6, 7), np.arange(-HALF_S, HALF_S + 1)
    gx = X[:, None, None] + t[None, None, :] * u[:, 0, None, None] + s_[None, :, None] * n[:, 0, None, None]
    gy = Y[:, None, None] + t[None, None, :] * u[:, 1, None, None] + s_[None, :, None] * n[:, 1, None, None]
    f = sample(art_chunk, gx, gy).astype(np.float32).mean(2).reshape(len(d), -1)          # per step: the mean colour of each row across the rails
    pd = np.interp(d, dist, ok.astype(float)) > 0.5
    dist_to, thr = [], []
    for side in ((d >= a - 40) & (d <= a - 12), (d >= b + 12) & (d <= b + 40)):
        side &= pd
        if side.sum() < 4: continue
        ref = np.median(f[side], 0); dd = np.abs(f - ref).mean(1); dist_to.append(dd); thr.append(max(floor, scale * float(np.percentile(dd[side], 90))))
    if not dist_to: return None
    is_roof = pd & np.all([dd > th for dd, th in zip(dist_to, thr)], 0)
    mid = (a + b) / 2; c = np.flatnonzero((np.abs(d - mid) <= (b - a) / 4) & is_roof)
    if len(c) < 0.5 * max(1, ((np.abs(d - mid) <= (b - a) / 4) & pd).sum()): return None
    i = int(c[np.argmin(np.abs(d[c] - mid))]); j0, j1 = i, i
    while j0 > 0 and (is_roof[j0 - 1] or (j0 > 1 and is_roof[j0 - 2])): j0 -= 1      # a gap of one step (2 m) is closed
    while j1 < len(d) - 1 and (is_roof[j1 + 1] or (j1 < len(d) - 2 and is_roof[j1 + 2])): j1 += 1
    return [float(d[j0]) - 1.0, float(d[j1]) + 1.0]

if __name__ == '__main__' and sys.argv[1] == 'cover':
    F = json.load(open(sys.argv[2])); drawn = json.load(open(sys.argv[2] + '.halls_drawn.json')); painted = painted_test(); out = {}; table = []
    for L in F['lines']:
        for r in L['routes']:
            R_ = decode(r); dist = np.arange(0, r['len'], 2.0); X, Y, H, u = at_distance(R_, dist)
            ok = np.array([painted(a, b + c) for a, b, c in zip(X, Y, H)]) & ~np.any([(dist >= a) & (dist <= b) for a, b in r['tun']] or [np.zeros(len(dist), bool)], 0)
            deck, rails = np.ones(len(dist), bool), np.ones(len(dist), bool); halls = []
            for i0 in range(0, int(ok.sum()), 1500):                       # only where a train shows, in pieces that fit in memory
                idx = np.flatnonzero(ok)[i0:i0 + 1500]; deck[idx], rails[idx] = fine(R_, dist[idx])
            for a, b in drawn[str(r['id'])]['halls']:
                if not ok[(dist >= a) & (dist <= b)].any(): halls.append([a, b]); continue          # not painted: as drawn
                q = hall_extent(R_, a, b, ok, dist)
                # the painter follows the drawn hall (checked by eye on all 70 painted halls, 2026-11-20); the measure is trusted only to
                # lengthen it where the painted roof reaches past the drawn end (at most 12 m), never to shorten it; then 2 m more
                qa, qb = q if q else (a, b); h0, h1 = a - min(max(a - qa, 0.0), 12.0), b + min(max(qb - b, 0.0), 12.0)
                halls.append([round(h0 - 2, 1), round(h1 + 2, 1)])
                st = min(r['st'], key=lambda s_: abs(s_[0] - (a + b) / 2)); table.append((L['id'], r['id'], a, b, *(q if q else (None, None)), st[1]))
            inh = np.any([(dist >= a - 2) & (dist <= b + 2) for a, b in halls] or [np.zeros(len(dist), bool)], 0)
            # around a painted hall the painting decides: the base's own hall roof (it can reach a few metres past the drawn hall) hides nothing
            dz = np.any([(dist >= a - 8) & (dist <= b + 8) for a, b in drawn[str(r['id'])]['halls'] if ok[(dist >= a) & (dist <= b)].any()] or [np.zeros(len(dist), bool)], 0)
            more = [[round(a - 2, 1), round(b + 2, 1)] for a, b in runs(~deck & ok & ~inh & ~dz, dist)]
            o_ = drawn[str(r['id'])]['d0']                # metro_routes --halls takes distances along the whole relation: this file's start is o_ m into it
            out[str(r['id'])] = dict(halls=[[round(a + o_, 1), round(b + o_, 1)] for a, b in halls], more=[[round(a + o_, 1), round(b + o_, 1)] for a, b in more])
            print(f"{L['id']:7} {r['from'][:22]:22} -> {r['to'][:22]:22}: {len(halls)} halls; base not deck outside them: {len(more)} stretches, {sum(b - a for a, b in more):.0f} m")
    json.dump(out, open(sys.argv[3], 'w')); json.dump(table, open(sys.argv[3] + '.table.json', 'w'))
    d0 = np.array([t[4] - t[2] for t in table if t[4] is not None]); d1 = np.array([t[5] - t[3] for t in table if t[4] is not None])
    print(f'{len(table)} painted halls measured. Painted start minus drawn start (m, minus = longer): median {np.median(d0):.0f}, range {d0.min():.0f}..{d0.max():.0f}; painted end minus drawn end (plus = longer): median {np.median(d1):.0f}, range {d1.min():.0f}..{d1.max():.0f}')
    print('halls painted more than 6 m longer at an end:', sum(1 for a, b in zip(d0, d1) if a < -6 or b > 6), '; more than 6 m shorter at an end:', sum(1 for a, b in zip(d0, d1) if a > 6 or b < -6))
    for t in table:
        if t[4] is None or t[4] - t[2] > 6 or t[5] - t[3] < -6 or t[4] - t[2] < -12 or t[5] - t[3] > 12: print('   ', t)

# ---------------------------------------------------------------- a tile's tries, measured at a fault
def tile_getter(path, x0, y0):
    """a chunk getter that shows one tile's art (2048 px, corner at AI pixel x0, y0) and nothing else"""
    img = np.asarray(Image.open(path).convert('RGB')); cache = {}
    def get(cx, cy):
        if (cx, cy) not in cache:
            ch = np.zeros((C, C, 3), np.uint8); ax0, ay0 = max(x0, cx * C), max(y0, cy * C); ax1, ay1 = min(x0 + 2048, (cx + 1) * C), min(y0 + 2048, (cy + 1) * C)
            if ax1 > ax0 and ay1 > ay0: ch[ay0 - cy * C:ay1 - cy * C, ax0 - cx * C:ax1 - cx * C] = img[ay0 - y0:ay1 - y0, ax0 - x0:ax1 - x0]
            cache[(cx, cy)] = ch
        return cache[(cx, cy)]
    return get

def score_at(get, routes, fault, pad=10.0):
    """share of the fault's stretch (every 2 m, on each route through it) where this art shows rails, and the vivid share on the deck"""
    global art_chunk
    keep = art_chunk; art_chunk = get; ok, n, viv = 0, 0, 0.0
    try:
        for p in fault['parts']:
            R_ = routes[(p['line'], p['route'])]; dist = np.arange(p['d0'] - pad, p['d1'] + pad + 0.1, 2.0); deck, rails = fine(R_, dist)
            X, Y, H, u = at_distance(R_, dist); nn = np.column_stack([-u[:, 1], u[:, 0]])
            a = sample(get, X[:, None] + np.arange(-8, 9)[None, :] * nn[:, :1], Y[:, None] + np.arange(-8, 9)[None, :] * nn[:, 1:]).astype(int)
            sat = a.max(-1) - a.min(-1); green = (a[..., 1] > a[..., 0] + 18) & (a[..., 1] > a[..., 2] + 18)
            ok += int(rails.sum()); n += len(dist); viv = max(viv, float(((sat > 90) & ~green).mean()))
    finally: art_chunk = keep
    return ok / max(n, 1), viv

# ---------------------------------------------------------------- repair without a new painting
def band_mask(routes, fault, x0, y0, size=2048, pad=14.0, up=96, down=132, half=64, feather=12):
    """0..1 mask in a tile's own pixels: the fault's stretch of track with the space over it (a roof) and under it (legs), soft-edged"""
    from PIL import ImageDraw, ImageFilter
    m = Image.new('L', (size, size), 0); dr = ImageDraw.Draw(m)
    for p in fault['parts']:
        dist = np.arange(p['d0'] - pad, p['d1'] + pad + 0.1, 2.0); X, Y, H, u = at_distance(routes[(p['line'], p['route'])], dist)
        for sh in range(-up, down + 1, 16):
            pts = [(float(a - x0), float(b - y0 + sh)) for a, b in zip(X, Y)]
            dr.line(pts, fill=255, width=2 * half, joint='curve')
            for q in (pts[0], pts[-1]): dr.ellipse([q[0] - half, q[1] - half, q[0] + half, q[1] + half], fill=255)
    return np.asarray(m.filter(ImageFilter.GaussianBlur(feather))).astype(np.float32) / 255

def graft(target, tx, ty, donor, dx, dy, mask):
    """the target tile's art with the masked region taken from the donor (another painting of the same ground, corner at dx, dy)"""
    t = np.asarray(Image.open(target).convert('RGB')).astype(np.float32); d = np.asarray(Image.open(donor).convert('RGB'))
    full = np.zeros_like(t); have = np.zeros(t.shape[:2], bool)
    ox, oy = dx - tx, dy - ty; ax0, ay0, ax1, ay1 = max(0, ox), max(0, oy), min(2048, ox + 2048), min(2048, oy + 2048)
    if ax1 > ax0 and ay1 > ay0: full[ay0:ay1, ax0:ax1] = d[ay0 - oy:ay1 - oy, ax0 - ox:ax1 - ox]; have[ay0:ay1, ax0:ax1] = True
    inner = np.zeros_like(have)                    # not right at the donor's edge (where the donor runs on past the target's edge, no margin)
    inner[ay0 + 24 * (oy > 0):ay1 - 24 * (oy + 2048 < 2048), ax0 + 24 * (ox > 0):ax1 - 24 * (ox + 2048 < 2048)] = True
    m = np.where(inner, mask, 0.0); lost = float((mask > 0.5).sum() - (m > 0.5).sum()) / max(1.0, float((mask > 0.5).sum()))
    return Image.fromarray((t * (1 - m[..., None]) + full * m[..., None] + 0.5).astype(np.uint8)), lost

def clone(target, tx, ty, routes, fault, shift_m, mask):
    """plain viaduct in the tile's own painting: the masked region is filled with the same tile's art from shift_m metres further
    along the track (the deck, its rails and piers, the street under it), following the route"""
    t = np.asarray(Image.open(target).convert('RGB')).astype(np.float32); p = fault['parts'][0]; R_ = routes[(p['line'], p['route'])]
    mid = (p['d0'] + p['d1']) / 2; (xa,), (ya,), _, _ = at_distance(R_, np.array([mid])); (xb,), (yb,), _, _ = at_distance(R_, np.array([mid + shift_m]))
    sx, sy = int(round(xb - xa)), int(round(yb - ya)); src = np.zeros_like(t); ok = np.zeros(t.shape[:2], bool)
    ys, xs = np.mgrid[0:2048, 0:2048]; qx, qy = xs + sx, ys + sy; inb = (qx >= 0) & (qx < 2048) & (qy >= 0) & (qy < 2048)
    src[inb] = t[qy[inb], qx[inb]]; ok[inb] = True
    m = np.where(ok, mask, 0.0); lost = float((mask > 0.5).sum() - (m > 0.5).sum()) / max(1.0, float((mask > 0.5).sum()))
    return Image.fromarray((t * (1 - m[..., None]) + src * m[..., None] + 0.5).astype(np.uint8)), lost, (sx, sy)
