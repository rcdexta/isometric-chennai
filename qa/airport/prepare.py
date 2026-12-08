"""Airport repaint, step 1: a base view whose airfield ground is finished texture instead of flat colour, so every tile is
given the same grass and the same concrete to keep (the way the sea is handled), and the list of airport tiles with a note each.
usage (repo root): .venv/bin/python qa/airport/prepare.py          writes base_x6a_view/, qa/airport/tiles.json, qa/airport/notes.json
The textures are in texture.py."""
import json, os, sys
import numpy as np
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); os.chdir(ROOT)
SRC, DST, C = 'out_x6m/chunks', 'base_x6a_view', 4096
AIRFIELD, APRON, GREEN = (195, 201, 154), (180, 177, 169), (156, 199, 122)      # render.py: airfield, apron, park
RUN = 'ai_run_x6m'

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import texture as TX
GREENS = (AIRFIELD, GREEN, (136, 185, 104), (143, 203, 108), (179, 215, 147))     # every flat green of the base: one grass

def is_(a, col): return (np.abs(a.astype(np.int16) - np.array(col, np.int16)).max(-1) <= 2)
st = json.load(open(f'{RUN}/state.json')); T = st['tiles']
def base(x0, y0, w, h):
    out = np.zeros((h, w, 3), np.uint8)
    for cy in range(y0 // C, (y0 + h - 1) // C + 1):
        for cx in range(x0 // C, (x0 + w - 1) // C + 1):
            p = f'{SRC}/{cx}_{cy}.png'
            if not os.path.exists(p): continue
            a = np.asarray(Image.open(p).convert('RGB')); ax, ay, bx, by = max(x0, cx * C), max(y0, cy * C), min(x0 + w, cx * C + C), min(y0 + h, cy * C + C)
            out[ay - y0:by - y0, ax - x0:bx - x0] = a[ay - cy * C:by - cy * C, ax - cx * C:bx - cx * C]
    return out
tiles = {}; METRO = set(json.load(open('qa/flyover/metro_tiles.json')))
for k, t in T.items():
    if not (118 <= t['i'] <= 140 and 142 <= t['j'] <= 160): continue
    a = base(t['x0'], t['y0'], 1024, 1024)[::4, ::4]; f = {n: float(is_(a, c).mean()) for n, c in (('airfield', AIRFIELD), ('apron', APRON), ('green', GREEN))}
    if f['airfield'] + f['apron'] >= 0.03: tiles[k] = dict(f, pas=t['pas'], metro=k in METRO)
print(len(tiles), 'airport tiles;', sum(v['metro'] for v in tiles.values()), 'of them repainted for the metro:', sorted(k for k, v in tiles.items() if v['metro']))
os.makedirs(f'{DST}/chunks', exist_ok=True)
for f in os.listdir(SRC):
    if not os.path.lexists(f'{DST}/chunks/{f}'): os.symlink(os.path.abspath(f'{SRC}/{f}'), f'{DST}/chunks/{f}')
if not os.path.lexists(f'{DST}/meta.json'): os.symlink(os.path.abspath('out_x6m/meta.json'), f'{DST}/meta.json')
chunks = sorted({(cx, cy) for k in tiles for cx in range(T[k]['x0'] // C, (T[k]['x0'] + 1023) // C + 1) for cy in range(T[k]['y0'] // C, (T[k]['y0'] + 1023) // C + 1)})
for cx, cy in chunks:
    a = np.asarray(Image.open(f'{SRC}/{cx}_{cy}.png').convert('RGB')).copy(); x0, y0 = cx * C, cy * C; h, w = a.shape[:2]
    m = np.any([is_(a, c) for c in GREENS], 0); a[m] = TX.grass(x0, y0, w, h, half=True)[m]
    m = is_(a, APRON); a[m] = TX.concrete(x0, y0, w, h, half=True)[m]
    p = f'{DST}/chunks/{cx}_{cy}.png'
    if os.path.lexists(p): os.remove(p); Image.fromarray(a).save(p, compress_level=3)
print(len(chunks), 'chunks textured in', DST)
NOTE = ("This tile shows part of Chennai airport. The textured green grass and the textured grey concrete with slab joints in the first image are "
        "ALREADY finished art: keep them exactly as they are, in the same colours and with the same fine texture, everywhere the first image shows them. "
        "Do not repaint them in another shade, and do not turn grass into concrete, sand or bare soil, or concrete into grass. "
        "On the airport grass draw nothing new: no roads, dirt tracks, footpaths, huts, shops, bus stops, vehicles, people, animals, ponds, rocks, bushes "
        "or trees, except the trees that the first image shows. On the concrete you may draw a few parked aircraft, baggage carts and thin painted guide "
        "lines. Keep the dark asphalt runways and taxiways exactly where they are, with white and yellow markings, and the airport buildings where they stand.")
json.dump(tiles, open('qa/airport/tiles.json', 'w'), indent=1); json.dump({k: NOTE for k in tiles}, open('qa/airport/notes.json', 'w'), indent=1)
