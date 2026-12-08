"""Poonamallee (the Yellow Line's west end; rc, 21 Nov 2026: "Whole Porur to Poonamallee"): the notes and the lake banks for its
tiles, made before the first paint so that the faults of the Tambaram rounds (lakes as beaches, sand on open ground) are not paid for.
usage (repo root): AI_BASE=out_x6t AI_RUN=ai_run_x6m AI_DATA=data_x6t PYTHONPATH=. .venv/bin/python qa/expand/poon.py ROUTES.json [KEYS.json]
  ROUTES                      the metro routes with no cut to the painted map, on this map: METRO_DATA=data_x6t metro_routes.py --out ROUTES
  KEYS                        the new tiles (default qa/expand/tiles_poon.json, from prepare.py)
  qa/expand/poon_notes.json   {key: note}. Every tile: inland, no sand. A tile with a lake or its bank: keep the calm water and the grass. A tile the
                              metro crosses: what the deck is, and whether a station stands in the tile (the note of the metro fault fix).
  qa/expand/poon_stats.json   {key: {water, bank, deck, station}}
  base_x6ta_view              a link for every chunk of out_x6t; in the new tiles' windows: calm water on water, grass on open ground near it.
The bank is round and uneven: a disc grown from the water, its reach 25 to 55 m varying smoothly over the map, worked out on a whole chunk
with its neighbours' water. lake3.py's bank was a square grown from the water inside each listed tile, so it ended in straight lines.
Paint: AI_NO_SAND=1 AI_BASE=base_x6ta_view AI_NOTES=qa/expand/poon_notes.json AI_CAP_USD=175 qa/expand/wave.sh 106 qa/expand/tiles_poon.json 2"""
import json, os, sys
import numpy as np
from PIL import Image, ImageFilter
import ai_city as A
from ai_checks import is_water
sys.path.insert(0, 'qa/airport'); import texture as TX
Image.MAX_IMAGE_PIXELS = None
C, PAD, V = 4096, 256, 'base_x6ta_view/chunks'
KEEP = bool(os.environ.get('POON_KEEP'))             # a later round in chunks that hold other textures (the airfield, earlier lake banks): lay on what is there
T = A.jload(f'{A.RUN}/state.json')['tiles']; keys = sorted(json.load(open(sys.argv[2] if len(sys.argv) > 2 else 'qa/expand/tiles_poon.json')))
F = json.load(open(sys.argv[1])); drawn = json.load(open(sys.argv[1] + '.halls_drawn.json'))
xy = lambda k: (T[k]['x0'], T[k]['y0'])

# ---- the base as the painter gets it: every chunk of the plain map, linked
for f in os.listdir('out_x6t/chunks'):
    p = f'{V}/{f}'
    if os.path.islink(p) or not os.path.exists(p):
        if os.path.lexists(p): os.remove(p)
        os.symlink(os.path.abspath(f'out_x6t/chunks/{f}'), p)

# ---- lakes: calm water, and a grass bank on the open ground near it
def plain(cx, cy):
    p = f'out_x6t/chunks/{cx}_{cy}.png'
    return np.asarray(Image.open(p).convert('RGB')) if os.path.exists(p) else None
def disc(mask, r):                                 # mask grown by a disc of r pixels (by Fourier transform: no library here has a distance transform)
    n = 2 * int(r) + 1; h, w = mask.shape; k = np.zeros((h, w), np.float32); yy, xx = np.ogrid[-int(r):int(r) + 1, -int(r):int(r) + 1]
    k[:n, :n] = (yy * yy + xx * xx <= r * r); k = np.roll(k, (-int(r), -int(r)), (0, 1))
    return np.fft.irfft2(np.fft.rfft2(mask.astype(np.float32)) * np.fft.rfft2(k), s=mask.shape) > 0.5
tex = np.asarray(Image.open(f'{A.RUN}/sea_seamless.png').convert('RGB')).astype(np.float32); lum = tex.mean(-1); med = np.median(tex.reshape(-1, 3), 0)
CALM = np.asarray(Image.fromarray(np.where((lum > np.percentile(lum, 88))[..., None], med, tex).clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1))); NT = CALM.shape[0]
G = np.array([219, 213, 199]); REACH = np.array([100, 124, 148, 172, 196, 220])       # the open-ground colour; the bank's reach in base pixels (4 to a metre)
chunks = sorted({(cx, cy) for k in keys for cx in range(xy(k)[0] // C, (xy(k)[0] + 1023) // C + 1) for cy in range(xy(k)[1] // C, (xy(k)[1] + 1023) // C + 1)})
done = 0
for cx, cy in chunks:
    me = plain(cx, cy)
    if me is None: continue
    h, w = me.shape[:2]; big = np.zeros((C + 2 * PAD, C + 2 * PAD, 3), np.uint8); big[...] = A.OFFMAP
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):                       # with a margin from the chunks around: a lake next door has its bank here too
            q = me if (a, b) == (0, 0) else plain(cx + a, cy + b)
            if q is None: continue
            x0, y0 = PAD + a * C, PAD + b * C; sx0, sy0, sx1, sy1 = max(0, -x0), max(0, -y0), min(q.shape[1], C + 2 * PAD - x0), min(q.shape[0], C + 2 * PAD - y0)
            if sx1 > sx0 and sy1 > sy0: big[y0 + sy0:y0 + sy1, x0 + sx0:x0 + sx1] = q[sy0:sy1, sx0:sx1]
    p = f'{V}/{cx}_{cy}.png'                         # from scratch: a link to the plain chunk, until something is laid on it
    cur = np.asarray(Image.open(p).convert('RGB')) if KEEP and os.path.exists(p) and not os.path.islink(p) else None   # POON_KEEP: what is laid there already stays
    if cur is None:
        if os.path.lexists(p): os.remove(p)
        os.symlink(os.path.abspath(f'out_x6t/chunks/{cx}_{cy}.png'), p)
    watb = is_water(big.astype(int))
    small = np.asarray(Image.fromarray((watb * 255).astype(np.uint8)).resize((big.shape[1] // 8, big.shape[0] // 8), Image.BOX)) > 127
    small = disc(~disc(~small, 3), 3)              # only water at least about 12 m across: a roof tank, a well or a blue roof is no lake
    if not small.any(): continue
    body = np.asarray(Image.fromarray((disc(small, 3) * 255).astype(np.uint8)).resize((big.shape[1], big.shape[0]), Image.NEAREST)) > 0   # those waters, to their own edge
    Y, X = np.mgrid[0:small.shape[0], 0:small.shape[1]]; X = (X * 8 + cx * C - PAD).astype(np.float32); Y = (Y * 8 + cy * C - PAD).astype(np.float32)   # where on the map
    n = 0.5 + 0.22 * np.sin(X / 310 + 1.3) * np.cos(Y / 270 + 0.4) + 0.18 * np.sin((X + Y) / 190 + 2.1) + 0.10 * np.sin(X / 37 + Y / 53) * np.cos(X / 61 - Y / 29)
    idx = np.clip((n * len(REACH)).astype(int), 0, len(REACH) - 1); near = np.zeros(small.shape, bool)
    for i, r in enumerate(REACH):
        if (idx == i).any(): near |= disc(small, r / 8) & (idx == i)
    near = np.asarray(Image.fromarray((near * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5)).resize((big.shape[1], big.shape[0]), Image.BILINEAR)) > 127
    near = near[PAD:PAD + h, PAD:PAD + w]; wat = (watb & body)[PAD:PAD + h, PAD:PAD + w]
    win = np.zeros((h, w), bool)
    for k in keys:
        x, y = xy(k); win[max(0, y - cy * C):max(0, y + 1024 - cy * C), max(0, x - cx * C):max(0, x + 1024 - cx * C)] = True
    m = (np.abs(me.astype(int) - G).max(-1) <= 2) & near & win & ~wat          # the open-ground colour itself: no roof, no plot tint
    if not (m.any() or (wat & win).any()): continue
    a = (me if cur is None else cur).copy(); ys, xs = ((cy * C + np.arange(h)) * 2) % NT, ((cx * C + np.arange(w)) * 2) % NT
    a[wat & win] = CALM[ys][:, xs][wat & win]; a[m] = TX.grass(cx * C, cy * C, w, h, half=True)[m]
    if os.path.lexists(p): os.remove(p)
    Image.fromarray(a).save(p, compress_level=3); done += 1

# ---- what each tile holds, and its note
def crop(folder, k):
    x, y = xy(k); out = np.zeros((1024, 1024, 3), np.uint8); out[...] = A.OFFMAP
    for cx in range(x // C, (x + 1023) // C + 1):
        for cy in range(y // C, (y + 1023) // C + 1):
            p = f'{folder}/{cx}_{cy}.png'
            if not os.path.exists(p): continue
            q = np.asarray(Image.open(p).convert('RGB')); ax, ay, bx, by = max(x, cx * C), max(y, cy * C), min(x + 1024, cx * C + q.shape[1]), min(y + 1024, cy * C + q.shape[0])
            if bx > ax and by > ay: out[ay - y:by - y, ax - x:bx - x] = q[ay - cy * C:by - cy * C, ax - cx * C:bx - cx * C]
    return out
pts = []                                           # every point of every route above ground, in base pixels, and whether a station's hall is drawn there
for L in F['lines']:
    for r in L['routes']:
        x, y = np.cumsum(r['x']) / 2, np.cumsum(r['y']) / 2; d = np.arange(len(x)) * r['step']
        tun = np.any([(d >= a) & (d <= b) for a, b in r['tun']] or [np.zeros(len(d), bool)], 0)
        hall = np.any([(d >= a) & (d <= b) for a, b in drawn[str(r['id'])]['halls']] or [np.zeros(len(d), bool)], 0)
        pts.append(np.column_stack([x, y, hall])[~tun])
pts = np.concatenate(pts)
old = json.load(open('qa/expand/sand_notes.json')); air = set(json.load(open('qa/expand/air_tiles.json')))
INLAND = next(v for k, v in old.items() if k not in air).split(' The textured blue water')[0]
LAKE = (" The textured blue water in the first image is ALREADY finished art: it is a still inland lake or river (a freshwater tank), not the sea. "
        "Keep that water exactly as it is and where it is, and draw no waves, foam or surf on it. The textured green grass around the water is "
        "ALREADY finished art too: it is the lake's grassy bank. Keep it green grass everywhere the first image shows it; you may add reeds, bushes, "
        "trees, a footpath or grazing cattle on it, but never sand, never a beach, never crowds. Where streets and houses of the first image reach "
        "the bank, draw them as they are.")
DECK = ("The long pale concrete deck raised on single piers, with thin dark lines along it, is the elevated metro railway: keep it raised on its piers "
        "exactly where it is, with two railway tracks on it. It is not a road: draw no cars, buses, lorries, auto-rickshaws or people on it, and draw no "
        "train anywhere on the tracks. ")
NONE = ("There is NO metro station in this tile. The track is open to the sky along its whole length: draw no roof, no canopy, no shed, no arch and no "
        "building over or on the deck anywhere, only the two tracks and thin overhead-wire masts. ")
HALL = ("The long building with a pale blue curved roof over the tracks is a metro station: keep its shape, its curved roof and its length exactly as "
        "the first image shows them. Outside that one building the track is open to the sky: draw no other roof, canopy, shed or building over the deck. ")
notes, stats = {}, {}
for k in keys:
    x, y = xy(k); p = crop('out_x6t/chunks', k).astype(int); v = crop(V, k).astype(int)
    laid = np.abs(p - v).max(-1) > 0; water = float((laid & is_water(p)).mean()); bank = float((laid & ~is_water(p)).mean())   # what was laid on the plain map: calm water, grass bank
    inw = (pts[:, 0] >= x + 8) & (pts[:, 0] < x + 1016) & (pts[:, 1] >= y + 8) & (pts[:, 1] < y + 1016)
    deck, station = bool(inw.any()), bool((inw & (pts[:, 2] > 0)).any())
    stats[k] = dict(water=round(water, 4), bank=round(bank, 4), deck=deck, station=station)
    notes[k] = (DECK + (HALL if station else NONE) if deck else '') + INLAND + (LAKE if water > 0.002 or bank > 0.002 else '')
NAME = sys.argv[3] if len(sys.argv) > 3 else 'poon'      # a later round with more tiles (old edge tiles to paint again): another name
json.dump(notes, open(f'qa/expand/{NAME}_notes.json', 'w'), indent=0); json.dump(stats, open(f'qa/expand/{NAME}_stats.json', 'w'), indent=0)
S = stats.values()
print(f"{len(keys)} tiles: {sum(s['water'] > 0.002 or s['bank'] > 0.002 for s in S)} with a lake or its bank ({done} chunks textured), "
      f"{sum(s['deck'] for s in S)} with the metro deck, {sum(s['station'] for s in S)} of them with a station")
