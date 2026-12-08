"""Expansion: the airfield tiles (the airport's southern third and Tambaram Air Force Station) are painted the airport way
(qa/airport): a base view whose flat airfield ground is finished texture, and a note per tile that says keep it.
usage (repo root): .venv/bin/python qa/expand/air.py     writes base_x6ta_view/ (links to out_x6t, textured chunks), qa/expand/air_tiles.json, qa/expand/air_notes.json
Paint:  AI_BASE=base_x6ta_view AI_NOTES=qa/expand/air_notes.json qa/expand/wave.sh W KEYS.json   (the view serves every tile: only airfield tiles' windows are textured)
Then:   PYTHONPATH=. AI_BASE=out_x6t AI_RUN=ai_run_x6m AIR_TILES=qa/expand/air_tiles.json AIR_WAVE=99 AIR_AGAIN=qa/expand/air_again.json .venv/bin/python qa/airport/post.py W 0.3"""
import json, os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, 'qa/airport'); import texture as TX
SRC, DST, C = 'out_x6t/chunks', 'base_x6ta_view', 4096
GREENS = ((195, 201, 154), (156, 199, 122), (136, 185, 104), (143, 203, 108), (179, 215, 147)); APRON = (180, 177, 169)
def is_(a, col): return np.abs(a.astype(np.int16) - np.array(col, np.int16)).max(-1) <= 2
new = json.load(open('qa/expand/tiles.json')); keys = sorted(k for k, v in new.items() if v['air'] > 0.03)
os.makedirs(f'{DST}/chunks', exist_ok=True)
for f in os.listdir(SRC):
    p = f'{DST}/chunks/{f}'
    if os.path.lexists(p): os.remove(p)
    os.symlink(os.path.abspath(f'{SRC}/{f}'), p)
if not os.path.lexists(f'{DST}/meta.json'): os.symlink(os.path.abspath('out_x6t/meta.json'), f'{DST}/meta.json')
xy = lambda k: tuple(int(v) * 768 for v in k.split('_'))
chunks = sorted({(cx, cy) for k in keys for cx in range(xy(k)[0] // C, (xy(k)[0] + 1023) // C + 1) for cy in range(xy(k)[1] // C, (xy(k)[1] + 1023) // C + 1)})
for cx, cy in chunks:
    a = np.asarray(Image.open(f'{SRC}/{cx}_{cy}.png').convert('RGB')).copy(); h, w = a.shape[:2]
    win = np.zeros((h, w), bool)                       # only inside the airfield tiles' windows: other tiles keep the plain base
    for k in keys:
        x, y = xy(k); win[max(0, y - cy * C):max(0, y + 1024 - cy * C), max(0, x - cx * C):max(0, x + 1024 - cx * C)] = True
    m = np.any([is_(a, c) for c in GREENS], 0) & win; a[m] = TX.grass(cx * C, cy * C, w, h, half=True)[m]
    m = is_(a, APRON) & win; a[m] = TX.concrete(cx * C, cy * C, w, h, half=True)[m]
    p = f'{DST}/chunks/{cx}_{cy}.png'; os.remove(p); Image.fromarray(a).save(p, compress_level=3)
NOTE = ("This tile shows part of an airfield. The textured green grass and the textured grey concrete with slab joints in the first image are "
        "ALREADY finished art: keep them exactly as they are, in the same colours and with the same fine texture, everywhere the first image shows them. "
        "Do not repaint them in another shade, and do not turn grass into concrete, sand or bare soil, or concrete into grass. "
        "On the airfield grass draw nothing new: no roads, dirt tracks, footpaths, huts, shops, bus stops, vehicles, people, animals, ponds, rocks, bushes "
        "or trees, except the trees that the first image shows. On the concrete you may draw a few parked aircraft and thin painted guide "
        "lines. Keep the dark asphalt runways and taxiways exactly where they are, with white and yellow markings, and the buildings where they stand.")
json.dump(keys, open('qa/expand/air_tiles.json', 'w')); json.dump({k: NOTE for k in keys}, open('qa/expand/air_notes.json', 'w'), indent=0)
print(len(keys), 'airfield tiles,', len(chunks), 'chunks textured in', DST)
