"""Expansion, second round: the painter drew inland lakes as sea beaches (surf, sand, beach crowds) and some open ground as sand.
usage (repo root): AI_BASE=out_x6t AI_RUN=ai_run_x6m PYTHONPATH=. .venv/bin/python qa/expand/lake.py
  out_x6t/preview.png        the small picture of the base (128 px per px, BOX) with the new render in it: the stitch reads it to
                             find water bodies wider than ~200 m and lays one calm water on them
  qa/expand/sand.json        tiles to paint again: new tiles whose painting is more than 5% sand (the added land has no beach),
                             and the airfield tiles the paste step sent back (qa/expand/air_again.json)
  qa/expand/sand_notes.json  a note per tile: inland, no sand; with water in the tile, the lake lines; airfield tiles keep theirs
  base_x6ta_view             in the windows of those tiles the base's flat water becomes the stitch's calm water (finished art)
Paint: AI_NO_SAND=1 AI_BASE=base_x6ta_view AI_NOTES=qa/expand/sand_notes.json qa/expand/wave.sh 94 qa/expand/sand.json 2"""
import json, os
import numpy as np
from PIL import Image, ImageFilter
from concurrent.futures import ThreadPoolExecutor
import ai_city as A
from ai_checks import is_water, is_sand
Image.MAX_IMAGE_PIXELS = None
C = 4096; T = A.jload(f'{A.RUN}/state.json')['tiles']; new = json.load(open('qa/expand/tiles.json'))
prev = Image.open('out_x6w/preview.png').convert('RGB')
for c in open('out_x6t/changed.txt').read().split():
    cx, cy = map(int, c.split('_')); prev.paste(Image.open(f'out_x6t/chunks/{c}.png').convert('RGB').resize((32, 32), Image.BOX), (cx * 32, cy * 32))
if os.path.islink('out_x6t/preview.png'): os.remove('out_x6t/preview.png')
prev.save('out_x6t/preview.png')
def stat(k):
    t = T[k]; b = np.asarray(A.base_crop(t['x0'], t['y0'], 1024, 1024).resize((256, 256), Image.NEAREST)).astype(int)
    o = np.asarray(Image.open(A.chosen(t)['path']).convert('RGB').resize((256, 256), Image.BOX)).astype(int)
    return k, float(is_water(b).mean()), float(is_sand(o).mean())
with ThreadPoolExecutor(8) as ex: S = {k: (w, s) for k, w, s in ex.map(stat, new)}
air = set(json.load(open('qa/expand/air_tiles.json'))); again = set(json.load(open('qa/expand/air_again.json')))
keys = sorted({k for k, (w, s) in S.items() if s > 0.05 and k not in air} | (again & set(new)))
INLAND = ("This tile is inland, many kilometres from the sea. There is NO beach and NO sand anywhere in it: never draw golden or yellow sand, dunes, "
          "surf, beach crowds, beach umbrellas or boats on land. Open ground is the light grey-beige of the first image: bare earth, dust, gravel and "
          "sparse dry grass.")
LAKE = (" The textured blue water in the first image is ALREADY finished art: it is a still inland lake or river (a freshwater tank), not the sea. "
        "Keep that water exactly as it is and where it is, with the same colour and fine texture, and draw no waves, foam or surf on it. Its shore is "
        "an inland bank: grass, reeds, mud or a low earth or stone bund with a footpath and trees, with the streets and houses of the first image "
        "right up to it. A few small boats on the water are fine.")
air_notes = json.load(open('qa/expand/air_notes.json'))
notes = {k: air_notes[k] if k in air else INLAND + (LAKE if S[k][0] > 0.01 else '') for k in keys}
lake = [k for k in keys if k not in air and S[k][0] > 0.01]
tex = np.asarray(Image.open(f'{A.RUN}/sea_seamless.png').convert('RGB')).astype(np.float32); lum = tex.mean(-1); med = np.median(tex.reshape(-1, 3), 0)
calm = np.where((lum > np.percentile(lum, 88))[..., None], med, tex)                    # ai_city.regrade_ctx's calm water
calm = np.asarray(Image.fromarray(calm.clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1))); n = calm.shape[0]
xy = lambda k: (T[k]['x0'], T[k]['y0'])
chunks = sorted({(cx, cy) for k in lake for cx in range(xy(k)[0] // C, (xy(k)[0] + 1023) // C + 1) for cy in range(xy(k)[1] // C, (xy(k)[1] + 1023) // C + 1)})
for cx, cy in chunks:
    p = f'base_x6ta_view/chunks/{cx}_{cy}.png'; a = np.asarray(Image.open(p).convert('RGB')).copy(); h, w = a.shape[:2]
    win = np.zeros((h, w), bool)
    for k in lake:
        x, y = xy(k); win[max(0, y - cy * C):max(0, y + 1024 - cy * C), max(0, x - cx * C):max(0, x + 1024 - cx * C)] = True
    m = is_water(a.astype(int)) & win
    if not m.any(): continue
    ys, xs = ((cy * C + np.arange(h)) * 2) % n, ((cx * C + np.arange(w)) * 2) % n; a[m] = calm[ys][:, xs][m]     # the texture lives at art size: every second pixel
    if os.path.islink(p): os.remove(p)
    Image.fromarray(a).save(p, compress_level=3)
json.dump(keys, open('qa/expand/sand.json', 'w')); json.dump(notes, open('qa/expand/sand_notes.json', 'w'), indent=0)
print(f'{len(keys)} tiles to paint again: {len(lake)} with water, {len(again & set(new))} airfield, {len(keys) - len(lake) - len(again & set(new))} open ground; {len(chunks)} chunks got calm water; preview rebuilt')
