"""Look at the whole painted viaduct: every painted stretch of track that is not in a tunnel, unrolled into straight strips (the rails
along the middle, 3 art px per strip px), stacked into contact sheets. A roof, shed or vehicle of any colour on the deck stands out;
a magenta bar under a strip marks the route file's "hid" (station halls and other cover), so a roof there is a real station.
usage (repo root): .venv/bin/python qa/flyover/metro_sweep.py ROUTES.json OUT_DIR [STRIP_M=450]
  one route per line (route 0, or ROUTE=1 in front for the other direction) plus the Inter-Corridor service where it leaves the other
  lines' tracks; HALLS=1 in front: only the strips that hold a "hid" stretch (to check the station hall fit)"""
import json, os, sys
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, '.')
import metro_faults as MF
from proj import px_to_ll
F = json.load(open(sys.argv[1])); out = sys.argv[2]; SM = float(sys.argv[3]) if len(sys.argv) > 3 else 450.0
os.makedirs(out, exist_ok=True); meta = json.load(open('out_ai_x6/meta.json')); painted = MF.painted_test()
S, UP, DN, PER = 3.0, 150, 90, 18                     # art px per strip px; strip px above and below the rails (screen side); strips per sheet
strips, seen = [], np.zeros((0, 2))
for L in F['lines']:
    r = L['routes'][int(os.environ.get('ROUTE', 0))]; R = MF.decode(r); dist = np.arange(0, r['len'], 4.0); X, Y, H, u = MF.at_distance(R, dist)
    tun = np.any([(dist >= a) & (dist <= b) for a, b in r['tun']] or [np.zeros(len(dist), bool)], 0)
    hid = np.any([(dist >= a) & (dist <= b) for a, b in r['hid']] or [np.zeros(len(dist), bool)], 0)
    ok = ~tun & np.array([painted(a, b + c) for a, b, c in zip(X, Y, H)])
    if L['id'] == 'inter' and len(seen):                  # only where it runs on its own track
        near = np.array([np.hypot(*(seen - (a, b)).T).min() < 60 for a, b in zip(X, Y)]); ok &= ~near
    seen = np.vstack([seen, np.column_stack([X[ok], Y[ok]])])
    idx = np.flatnonzero(ok)
    if not len(idx): continue
    runs = np.split(idx, np.flatnonzero(np.diff(idx) > 3) + 1)
    for run in runs:
        for s0 in range(0, len(run), int(SM / 4)):
            part = run[s0:s0 + int(SM / 4)]
            if len(part) < 5: continue
            if os.environ.get('HALLS') and not hid[part].any(): continue
            strips.append((L['id'], dist[part[0]], dist[part[-1]], R, hid))
print(len(strips), 'strips')
def strip(Lid, d0, d1, R, hid):
    dd = np.arange(d0, d1 + 0.01, S / 8.0); X, Y, H, u = MF.at_distance(R, dd); n = np.column_stack([-u[:, 1], u[:, 0]])
    n = np.where((n[:, 1] < 0)[:, None], n, -n)          # across: towards screen up first (negative y), so roofs show above the rails
    s_ = np.arange(-UP, DN, S)
    gx = X[None, :] + s_[:, None] * -n[None, :, 0]; gy = Y[None, :] + s_[:, None] * -n[None, :, 1]
    img = Image.fromarray(MF.sample(MF.art_chunk, gx, gy)); W = int(SM * 8 / S) + 2
    o = Image.new('RGB', (W, img.height + 18), 'white'); o.paste(img, (0, 12)); d = ImageDraw.Draw(o)
    lon, lat = px_to_ll(meta, X[0], Y[0] + H[0]); d.text((2, 0), f'{Lid} d {d0:.0f}-{d1:.0f} m  start {lat:.5f}, {lon:.5f}', fill='black')
    h = np.interp(dd, np.arange(len(hid)) * 4.0, hid.astype(float)) > 0.5
    for j in np.flatnonzero(h): d.line([(j, img.height + 13), (j, img.height + 17)], fill=(255, 0, 255))
    for t_ in range(0, len(dd), int(50 * 8 / S)): d.line([(t_, img.height + 12), (t_, img.height + 14)], fill='black')   # every 50 m
    return o
for k in range(0, len(strips), PER):
    ims = [strip(*s) for s in strips[k:k + PER]]; sh = Image.new('RGB', (max(i.width for i in ims), sum(i.height + 4 for i in ims)), (200, 200, 200)); y = 0
    for i in ims: sh.paste(i, (0, y)); y += i.height + 4
    sh.save(f'{out}/sweep_{k // PER:02d}.png')
print('sheets in', out)
