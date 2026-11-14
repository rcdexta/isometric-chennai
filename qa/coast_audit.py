"""coast audit: for every tile whose base holds both sea and land, compare classes (sea / sand / other land) between the base,
the model's input (border strips included) and the chosen art. Writes {RUN}/coast_audit.json; prints the breakdown."""
import json, os, sys, numpy as np
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
import ai_city as A
from ai_checks import is_water
n = 128; o = A.OV * n // A.T
SEA = np.array([[63, 143, 184], [79, 158, 196], [102, 179, 207], [94, 168, 200]], np.float32)
def base_cls(a):
    sea = (np.abs(a[:, :, None, :] - SEA[None, None]).sum(-1) < 24).any(-1) | is_water(a)
    sand = (a[..., 0] > 200) & (a[..., 1] > 180) & (a[..., 0] - a[..., 2] > 40) & ~sea
    return np.where(sea, 0, np.where(sand, 1, 2))
def art_cls(a):
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    water = is_water(a) | ((b - r > 22) & (b >= g) & (r < 120)) | ((g - r > 12) & (b - r > -5) & (r > 110) & (b > 150))
    sand = (r > 160) & (g > 120) & (r - b > 35) & (g - b > 8) & ~water
    return np.where(water, 0, np.where(sand, 1, 2))
def load(p): return np.asarray(Image.open(p).convert('RGB').resize((n, n), Image.BOX)).astype(np.float32)
st = A.jload(f'{A.RUN}/state.json'); T = st['tiles']
def one(kt):
    k, t = kt; c = A.chosen(t)
    if not c: return None
    B = base_cls(np.asarray(A.base_crop(t['x0'], t['y0'], A.T, A.T).resize((n, n), Image.BOX)).astype(np.float32))
    if (B == 0).mean() < 0.03 or (B != 0).mean() < 0.03: return None
    X = art_cls(load(c['path']))
    ip = c.get('input', f'{A.RUN}/inputs/{k}.png'); I = base_cls(load(ip)) if os.path.exists(ip) else None
    sides = c['border'] if 'border' in c else (t.get('border') or [])
    strip = np.zeros((n, n), bool)
    for s_ in sides:
        if s_ == 'left': strip[:, :o] = True
        elif s_ == 'right': strip[:, n - o:] = True
        elif s_ == 'top': strip[:o, :] = True
        else: strip[n - o:, :] = True
    # strips are art: classify the input strip like art, the centre like base
    centre = np.zeros((n, n), bool); centre[o:n - o, o:n - o] = True
    if I is not None and strip.any():
        Ia = art_cls(load(ip)); strip_geo = float(((Ia[strip] == 0) != (B[strip] == 0)).mean())
    else: strip_geo = None
    W, BW = X == 0, B == 0
    land = (X != 0) & (B != 0)
    return dict(k=k, pas=t['pas'], wave=A.wave_of(t, c), bordered=bool(sides), sea_px=float(BW.mean()),
                geo=float((W != BW).mean()), geo_centre=float((W != BW)[centre].mean()), strip_geo=strip_geo,
                ground=float((((X == 1) != (B == 1)) & land).sum() / max(land.sum(), 1)))
with ThreadPoolExecutor(8) as ex: res = [r for r in ex.map(one, T.items()) if r]
json.dump(res, open(f'{A.RUN}/coast_audit.json', 'w'), indent=0)
def grp(r): return ('pass1' if r['pas'] == 0 else 'pass2') + (' redo' if r['wave'] >= 2 else ' orig') + (' +borders' if r['bordered'] else '')
G = defaultdict(list)
for r in res: G[grp(r)].append(r); G['ALL'].append(r)
GEO = 0.06
print(f"{len(res)} coastal tiles. coastline wrong = more than {GEO:.0%} of the tile is water where the base has land or the reverse")
print(f"{'group':26s} {'n':>5s} {'coast wrong':>11s} {'med geo':>8s} {'med geo centre':>14s} {'med strip geo':>13s} {'med ground':>10s}")
for g in sorted(G, key=lambda g: (g != 'ALL', g)):
    rs = G[g]; md = lambda f: np.nanmedian([r[f] if r[f] is not None else np.nan for r in rs])
    print(f"{g:26s} {len(rs):5d} {sum(r['geo'] > GEO for r in rs) / len(rs):11.0%} {md('geo'):8.3f} {md('geo_centre'):14.3f} {md('strip_geo'):13.3f} {md('ground'):10.2f}")
sb = [r for r in res if r['strip_geo'] is not None]
for lo, hi in ((0, .02), (.02, .05), (.05, .1), (.1, .2), (.2, 1.01)):
    rs = [r for r in sb if lo <= r['strip_geo'] < hi]
    if rs: print(f"border strips {lo:.0%}-{hi:.0%} off the base coastline: {len(rs):4d} tiles; centre coastline wrong (>{GEO:.0%}) in {sum(r['geo_centre'] > GEO for r in rs) / len(rs):.0%}")
