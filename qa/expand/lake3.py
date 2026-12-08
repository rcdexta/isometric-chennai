"""Expansion, third round: lakes the painter still drew as beaches after lake.py's round. The pale flat ground beside the water
is what reads as a beach, so the input now shows a finished grass bank there (the airport's grass) and the note says keep it.
usage (repo root): AI_BASE=out_x6t AI_RUN=ai_run_x6m PYTHONPATH=. .venv/bin/python qa/expand/lake3.py
  qa/expand/sand3.json, sand3_notes.json   tiles whose chosen painting is still more than 5% sand, a note each
  base_x6ta_view                           in the windows of those with water: open ground within 40 m of water -> grass texture
  state.json                               every try of those tiles that is more than 5% sand is marked rejected (never chosen again)
Paint: AI_NO_SAND=1 AI_BASE=base_x6ta_view AI_NOTES=qa/expand/sand3_notes.json qa/expand/wave.sh 96 qa/expand/sand3.json 2"""
import json, os, sys
import numpy as np
from PIL import Image, ImageFilter
from concurrent.futures import ThreadPoolExecutor
import ai_city as A
from ai_checks import is_water, is_sand
sys.path.insert(0, 'qa/airport'); import texture as TX
NAME = sys.argv[1] if len(sys.argv) > 1 else 'sand3'      # a later round: write its list to qa/expand/NAME.json first, then run this with NAME
C = 4096; st = A.jload(f'{A.RUN}/state.json'); T = st['tiles']; new = json.load(open('qa/expand/tiles.json'))
sand = lambda p: float(is_sand(np.asarray(Image.open(p).convert('RGB').resize((256, 256), Image.BOX)).astype(int)).mean())
def stat(k):
    t = T[k]; b = np.asarray(A.base_crop(t['x0'], t['y0'], 1024, 1024).resize((256, 256), Image.NEAREST)).astype(int)
    return k, float(is_water(b).mean()), sand(A.chosen(t)['path'])
with ThreadPoolExecutor(8) as ex: S = {k: (w, s) for k, w, s in ex.map(stat, new)}
air = set(json.load(open('qa/expand/air_tiles.json')))
keys = json.load(open(f'qa/expand/{NAME}.json')) if os.path.exists(f'qa/expand/{NAME}.json') else sorted(k for k, (w, s) in S.items() if s > 0.05 and k not in air)   # a second run keeps the first run's list
lake = [k for k in keys if S[k][0] > 0.01]; n = 0
for k in keys:
    for x in T[k]['tries']:
        if x.get('path') and not x.get('standin') and os.path.exists(x['path']) and sand(x['path']) > 0.05: x['rejected'] = True; n += 1
A.jsave(f'{A.RUN}/state.json', st)
old = json.load(open('qa/expand/sand_notes.json')); INLAND = next(v for k, v in old.items() if k not in air).split(' The textured blue water')[0]
LAKE = (" The textured blue water in the first image is ALREADY finished art: it is a still inland lake or river (a freshwater tank), not the sea. "
        "Keep that water exactly as it is and where it is, and draw no waves, foam or surf on it. The textured green grass around the water is "
        "ALREADY finished art too: it is the lake's grassy bank. Keep it green grass everywhere the first image shows it; you may add reeds, bushes, "
        "trees, a footpath or grazing cattle on it, but never sand, never a beach, never crowds. Where streets and houses of the first image reach "
        "the bank, draw them as they are.")
json.dump(keys, open(f'qa/expand/{NAME}.json', 'w')); json.dump({k: INLAND + (LAKE if k in lake else '') for k in keys}, open(f'qa/expand/{NAME}_notes.json', 'w'), indent=0)
xy = lambda k: (T[k]['x0'], T[k]['y0']); G = np.array([219, 213, 199])
tex = np.asarray(Image.open(f'{A.RUN}/sea_seamless.png').convert('RGB')).astype(np.float32); lum = tex.mean(-1); med = np.median(tex.reshape(-1, 3), 0)
CALM = np.asarray(Image.fromarray(np.where((lum > np.percentile(lum, 88))[..., None], med, tex).clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1))); NT = CALM.shape[0]
chunks = sorted({(cx, cy) for k in lake for cx in range(xy(k)[0] // C, (xy(k)[0] + 1023) // C + 1) for cy in range(xy(k)[1] // C, (xy(k)[1] + 1023) // C + 1)})
for cx, cy in chunks:
    p = f'base_x6ta_view/chunks/{cx}_{cy}.png'; a = np.asarray(Image.open(p).convert('RGB')).copy(); h, w = a.shape[:2]
    plain = np.asarray(Image.open(f'out_x6t/chunks/{cx}_{cy}.png').convert('RGB')).astype(int)      # the untextured base tells water and ground
    win = np.zeros((h, w), bool)
    for k in lake:
        x, y = xy(k); win[max(0, y - cy * C):max(0, y + 1024 - cy * C), max(0, x - cx * C):max(0, x + 1024 - cx * C)] = True
    wat = is_water(plain); small = Image.fromarray((wat * 255).astype(np.uint8)).resize((w // 8, h // 8), Image.BOX).point(lambda v: 255 if v > 0 else 0)
    near = np.asarray(small.filter(ImageFilter.MaxFilter(41)).resize((w, h), Image.NEAREST)) > 0       # within ~160 px (40 m) of water
    m = (np.abs(plain - G).max(-1) <= 2) & near & win & ~wat                                           # the open-ground colour itself: no roof, no plot tint
    if not m.any(): continue
    a[win] = plain[win]; ys, xs = ((cy * C + np.arange(h)) * 2) % NT, ((cx * C + np.arange(w)) * 2) % NT    # these windows from scratch: calm water, then the bank
    a[wat & win] = CALM[ys][:, xs][wat & win]; a[m] = TX.grass(cx * C, cy * C, w, h, half=True)[m]
    if os.path.islink(p): os.remove(p)
    Image.fromarray(a).save(p, compress_level=3)
print(f'{len(keys)} tiles to paint again ({len(lake)} with water); {n} sandy tries rejected; {len(chunks)} chunks got a grass bank')
