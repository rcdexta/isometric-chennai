"""Repair metro painting faults without a new painting where one exists already: for each fault of FAULTS.json (made from the
inventory, checked by eye) and each tile that shows it,
  graft  take the fault's band of track (with the space over and under it) from another painting of the same ground that shows
         open track there: another try of the tile, or the overlapping neighbour's art;
  clone  if none does: fill the band with the tile's own painting from a clean stretch further along the same track.
The result is one more try of the tile (wave 60, preferred). Nothing is sent anywhere.
usage (repo root): PYTHONPATH=. AI_BASE=base_x6m_view AI_RUN=ai_run_x6m .venv/bin/python qa/flyover/metro_repair.py FAULTS.json ROUTES_FULL.json [dry]
A fault may carry "donor": [tile, try]: graft only from that try (one picked by eye), never clone; and "band": band_mask sizes."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import metro_faults as MF
import ai_city as A
faults = json.load(open(sys.argv[1])); F = json.load(open(sys.argv[2])); dry = 'dry' in sys.argv
routes = {(L['id'], ri): MF.decode(r) for L in F['lines'] for ri, r in enumerate(L['routes'])}
st = A.jload(f'{A.RUN}/state.json'); T = st['tiles']; GOOD = 0.93; log = []
def score(path, k, f): return MF.score_at(MF.tile_getter(path, T[k]['x0'] * 2, T[k]['y0'] * 2), routes, f)
def register(k, img, how):
    t = T[k]; c = A.chosen(t); n = len(t['tries']); p = f'{A.RUN}/outs/{k}_fix{n}.png'
    if not dry:
        img.save(p, compress_level=3)
        t['tries'].append(dict(wave=60, repair=how, prefer=True, path=p, **{a: c[a] for a in ('input', 'border', 'cover', 'yield', 'window') if a in c},
                               check=dict(c['check'], ok=True, by_eye='2026-11-20 metro fault repair: ' + how)))
        t.pop('force_redo', None); assert A.chosen(t)['path'] == p
    return p
for n, f in enumerate(faults):
    cands = []
    for k in f['tiles'] + [f['donor'][0]] * bool(f.get('donor')):
        for i, x in enumerate(T[k]['tries']):
            if x.get('wave', -1) >= 50 and x.get('path') and os.path.exists(x['path']):
                s, v = score(x['path'], k, f); cands.append((s - 5 * v, s, v, k, i, x['path']))
    cands.sort(reverse=True)
    if f.get('donor'): cands = [c_ for c_ in cands if [c_[3], c_[4]] == f['donor']]     # a donor picked by eye: [tile, try]
    for k in f['tiles']:
        t = T[k]; c = A.chosen(t); s0, v0 = score(c['path'], k, f)
        if s0 >= GOOD and v0 < 0.01: log.append((n, f['kind'], k, 'fine as it is', round(s0, 2))); continue
        mask = MF.band_mask(routes, f, t['x0'] * 2, t['y0'] * 2, **f.get('band', {})); done = False      # "band": {up, down, half} for a tighter band
        for _, s, v, dk, di, dpath in cands:
            if s < GOOD or v >= 0.01: break
            img, lost = MF.graft(c['path'], t['x0'] * 2, t['y0'] * 2, dpath, T[dk]['x0'] * 2, T[dk]['y0'] * 2, mask)
            if lost > 0.03: continue                      # the donor does not reach over the whole band
            tmp = f'{A.RUN}/outs/_tmp_{k}.png'; img.save(tmp, compress_level=1); s1, v1 = score(tmp, k, f); os.remove(tmp)
            if s1 >= GOOD or (f.get('donor') and v1 < 0.01 and s1 >= s0): register(k, img, f'graft from {dk} try {di}'); log.append((n, f['kind'], k, f'graft from {dk} try {di}', round(s0, 2), round(s1, 2))); done = True; break
        if done or f.get('donor'):
            if not done: log.append((n, f['kind'], k, 'NOT REPAIRED: the donor does not cover the band', round(s0, 2)))
            continue
        best = None                                       # clone: a clean stretch of the same painting, the nearest first
        L_ = f['d1'] - f['d0']
        for sh in sorted(np.arange(L_ + 30, 300, 8).tolist() + (-np.arange(L_ + 30, 300, 8)).tolist(), key=abs):
            g = dict(f, parts=[dict(p, d0=p['d0'] + sh, d1=p['d1'] + sh) for p in f['parts'][:1]])
            R_ = routes[(f['parts'][0]['line'], f['parts'][0]['route'])]; mid = (f['parts'][0]['d0'] + f['parts'][0]['d1']) / 2
            if mid + sh < 20 or mid + sh > R_[3][-1] - 20: continue
            _, _, _, u0 = MF.at_distance(R_, np.array([mid - L_ / 2 - 14, mid, mid + L_ / 2 + 14])); _, _, _, u1 = MF.at_distance(R_, np.array([mid + sh - L_ / 2 - 14, mid + sh, mid + sh + L_ / 2 + 14]))
            if (u0 * u1).sum(1).min() < 0.9986: continue  # the track turns more than 3 degrees between the two stretches
            s, v = score(c['path'], k, g)
            if s < 0.97 or v >= 0.005: continue
            img, lost, vec = MF.clone(c['path'], t['x0'] * 2, t['y0'] * 2, routes, f, sh, mask)
            if lost > 0.02: continue
            tmp = f'{A.RUN}/outs/_tmp_{k}.png'; img.save(tmp, compress_level=1); s1, v1 = score(tmp, k, f); os.remove(tmp)
            if s1 >= GOOD: best = (img, sh, s1); break
        if best: register(k, best[0], f'clone of the same tile from {best[1]:+.0f} m along the track'); log.append((n, f['kind'], k, f'clone {best[1]:+.0f} m', round(s0, 2), round(best[2], 2)))
        else: log.append((n, f['kind'], k, 'NOT REPAIRED', round(s0, 2), [(round(c_[1], 2), c_[3], c_[4]) for c_ in cands[:3]]))
if not dry: A.jsave(f'{A.RUN}/state.json', st)
for r in log: print(*r)
json.dump(log, open(os.path.join(os.path.dirname(sys.argv[1]), 'repair_log.json'), 'w'))
