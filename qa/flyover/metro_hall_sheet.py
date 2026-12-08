"""Every station hall of the route file, unrolled (rails along the middle, the roof side up) from 40 m before to 40 m after the drawn
hall, with bars under it: grey = the hall as drawn in the base, magenta = the measured painted hall (metro_faults.py cover output),
ticks every 10 m (taller every 50 m, counted from the drawn hall's start). To judge the hall fit by eye.
usage (repo root): .venv/bin/python qa/flyover/metro_hall_sheet.py ROUTES_FULL.json COVER.json OUT_DIR"""
import json, os, sys
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, '.')
import metro_faults as MF
F = json.load(open(sys.argv[1])); drawn = json.load(open(sys.argv[1] + '.halls_drawn.json')); cov = json.load(open(sys.argv[2])); out = sys.argv[3]
os.makedirs(out, exist_ok=True); painted = MF.painted_test(); S, UP, DN, PPM = 2.5, 150, 90, 8 / 2.5
cells = []
for L in F['lines']:
    for r in L['routes']:
        R = MF.decode(r); o_ = drawn[str(r['id'])]['d0']; meas = [[a - o_, b - o_] for a, b in cov[str(r['id'])]['halls']]
        for k, (a, b) in enumerate(drawn[str(r['id'])]['halls']):
            (x,), (y,), (h,), _ = MF.at_distance(R, np.array([(a + b) / 2]))
            if not painted(x, y + h): continue
            d0, d1 = a - 40, b + 40; dd = np.arange(d0, d1 + 0.01, S / 8.0); X, Y, H, u = MF.at_distance(R, dd); n = np.column_stack([-u[:, 1], u[:, 0]])
            n = np.where((n[:, 1] < 0)[:, None], n, -n); s_ = np.arange(-UP, DN, S)
            img = Image.fromarray(MF.sample(MF.art_chunk, X[None, :] - s_[:, None] * n[None, :, 0], Y[None, :] - s_[:, None] * n[None, :, 1]))
            c = Image.new('RGB', (img.width, img.height + 30), 'white'); c.paste(img, (0, 12)); dr = ImageDraw.Draw(c); y0 = img.height + 12
            st = min(r['st'], key=lambda q: abs(q[0] - (a + b) / 2), default=[0, '?'])
            m = [q for q in meas if q[1] >= a - 40 and q[0] <= b + 40]
            dr.text((2, 0), f"{L['id']} {r['id']} #{k} {st[1][:22]}  drawn {a:.0f}-{b:.0f}  measured {', '.join(f'{p:.0f}-{q:.0f}' for p, q in m)}", fill='black')
            px = lambda D: (D - d0) * PPM
            dr.rectangle([px(a), y0 + 2, px(b), y0 + 6], fill=(150, 150, 150))
            for p, q in m: dr.rectangle([px(p), y0 + 9, px(q), y0 + 14], fill=(255, 0, 255))
            for t_ in np.arange(a - 40, b + 40.1, 10.0): dr.line([(px(t_), y0 + 15), (px(t_), y0 + (17 if (t_ - a) % 50 else 20))], fill='black')
            cells.append(c)
PER = 16
for k in range(0, len(cells), PER):
    part = cells[k:k + PER]; cols = 2; rows = (len(part) + 1) // 2; Wc = max(c.width for c in part); Hc = max(c.height for c in part)
    sh = Image.new('RGB', (cols * (Wc + 8), rows * (Hc + 6)), (205, 205, 205))
    for i, c in enumerate(part): sh.paste(c, ((i % cols) * (Wc + 8), (i // cols) * (Hc + 6)))
    sh.save(f'{out}/halls_{k // PER:02d}.png'); print(f'{out}/halls_{k // PER:02d}.png', sh.size)
print(len(cells), 'halls')
