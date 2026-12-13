"""k1, 10 Dec 2026: the airport's leftovers after v70 and j1 (rc: "sweep and fix all"), fixed by clone stamps, at no cost.

A patch is a polygon (art px of data/airport2/final.npy) and an offset: the art at (x + dx, y + dy) is laid over the polygon,
fading in over `feather` px from its edge, so a building on a straight taxiway goes when the same taxiway a little further
along is copied over it. Patches live in qa/airport/k1/*.json (one file per group, a list of
{"id", "poly": [[x, y], ...], "src": [dx, dy], "feather": 16, "tone": false, "note"}), are built in file-name order then list
order, and each sees the patches built before it (so a later stamp may copy from an earlier one's result).
"tone": true moves the copy's mean colour to the target's, measured on a ring just outside the polygon.

usage (repo root; system python3):
  python3 qa/airport/k1.py look X0 Y0 X1 Y1 [STEP]   a crop of the art as k1 leaves it, with an art-px grid -> data/airport2/k1_work/look.png
  python3 qa/airport/k1.py build [GROUP]             every patch (or one group's) -> data/airport2/k1_work/ID.npz and ID.png (before | after)
  python3 qa/airport/k1.py apply                     saves each patch's box of final.npy to data/airport2/k1_before/, then writes the patches
  python3 qa/airport/k1.py undo                      writes the saved boxes back into final.npy
  python3 qa/airport/k1.py cut                       tiles that differ -> out/tiles/chennai_ai_x6a4_files (levels 20 to 0) and k1_cells.txt"""
import glob, io, json, math, os, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
Image.MAX_IMAGE_PIXELS = None

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); os.chdir(ROOT)
O, SPEC, WORK, BEFORE = 'data/airport2', 'qa/airport/k1', 'data/airport2/k1_work', 'data/airport2/k1_before'
RING = 24                                                       # px: the ring outside a polygon that tone matching measures


def specs():
    out = []
    for p in sorted(glob.glob(f'{SPEC}/*.json')):
        g = os.path.basename(p)[:-5]
        for s in json.load(open(p)): out.append(dict(s, group=g))
    ids = [s['id'] for s in out]; assert len(ids) == len(set(ids)), 'patch ids must be unique'
    return out


def box(s, pad=0):
    xs, ys = [q[0] for q in s['poly']], [q[1] for q in s['poly']]
    return int(min(ys)) - pad, int(max(ys)) + 1 + pad, int(min(xs)) - pad, int(max(xs)) + 1 + pad


def view(F, y0, y1, x0, x1, upto):
    """final.npy's art in a box, with the built patches before `upto` (a list of specs) laid on it"""
    a = np.array(F[y0:y1, x0:x1])
    for s in upto:
        by0, by1, bx0, bx1 = box(s, RING + 2)                   # the box stamp() saved, known without reading the file
        ya, yb, xa, xb = max(y0, by0), min(y1, by1), max(x0, bx0), min(x1, bx1)
        if not (ya < yb and xa < xb): continue
        p = f'{WORK}/{s["id"]}.npz'
        if not os.path.exists(p): continue
        z = np.load(p); assert tuple(int(v) for v in z['box']) == (by0, by1, bx0, bx1), s['id']
        a[ya - y0:yb - y0, xa - x0:xb - x0] = z['after'][ya - by0:yb - by0, xa - bx0:xb - bx0]
    return a


def stamp(F, s, upto):
    y0, y1, x0, x1 = box(s, RING + 2); dx, dy = (int(v) for v in s['src']); fe = float(s.get('feather', 16))
    tgt = view(F, y0, y1, x0, x1, upto); src = view(F, y0 + dy, y1 + dy, x0 + dx, x1 + dx, upto).astype(np.float32)
    im = Image.new('L', (x1 - x0, y1 - y0)); ImageDraw.Draw(im).polygon([(x - x0, y - y0) for x, y in s['poly']], fill=1)
    m = np.asarray(im) > 0
    al = np.clip(ndimage.distance_transform_edt(m) / max(fe, 1e-6), 0, 1)[..., None] if fe > 0 else m[..., None].astype(np.float32)
    if s.get('tone'):
        ring = ndimage.binary_dilation(m, iterations=RING) & ~m
        src += (tgt[ring].mean(0) - src[ring].mean(0))
    out = tgt.astype(np.float32) * (1 - al) + src * al
    return (y0, y1, x0, x1), tgt, np.rint(out).clip(0, 255).astype(np.uint8), m


def preview(s, b, before, after, m):
    pv = Image.new('RGB', (before.shape[1] * 2 + 8, before.shape[0]), (255, 0, 255))
    bi = Image.fromarray(before); d = ImageDraw.Draw(bi); y0, _, x0, _ = b
    d.line([(x - x0, y - y0) for x, y in s['poly'] + s['poly'][:1]], fill=(255, 0, 255), width=2)
    pv.paste(bi, (0, 0)); pv.paste(Image.fromarray(after), (before.shape[1] + 8, 0))
    k = min(1.0, 1600 / pv.width, 1000 / pv.height)
    if k < 1: pv = pv.resize((round(pv.width * k), round(pv.height * k)), Image.LANCZOS)
    pv.save(f'{WORK}/{s["id"]}.png')


def build(group=None):
    os.makedirs(WORK, exist_ok=True); F = np.load(f'{O}/final.npy', mmap_mode='r'); S = specs()
    for i, s in enumerate(S):
        if group and s['group'] != group: continue
        b, before, after, m = stamp(F, s, S[:i])
        np.savez(f'{WORK}/{s["id"]}.npz', box=np.array(b), after=after); preview(s, b, before, after, m)
        print(s['id'], 'box', b, 'changed px', int((np.abs(after.astype(int) - before).sum(2) > 0).sum()), flush=True)


def look(x0, y0, x1, y1, step=None, out=None):
    os.makedirs(WORK, exist_ok=True); F = np.load(f'{O}/final.npy', mmap_mode='r')
    x0, y0, x1, y1 = (int(v) for v in (x0, y0, x1, y1)); a = view(F, y0, y1, x0, x1, specs())
    f = max(1, math.ceil(max((x1 - x0) / 1600, (y1 - y0) / 1000))); im = Image.fromarray(a[::f, ::f]); d = ImageDraw.Draw(im)
    st = int(step) if step and step != '0' else [g for g in (50, 100, 200, 500, 1000, 2000) if (x1 - x0) / g <= 16][0]
    for gx in range(-(-x0 // st) * st, x1, st):
        X = (gx - x0) / f; d.line([(X, 0), (X, im.height)], fill=(255, 0, 255), width=1); d.text((X + 2, 2), str(gx), fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0))
    for gy in range(-(-y0 // st) * st, y1, st):
        Y = (gy - y0) / f; d.line([(0, Y), (im.width, Y)], fill=(255, 0, 255), width=1); d.text((2, Y + 2), str(gy), fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0))
    out = out or f'{WORK}/look.png'
    im.save(out); print(out, im.size, 'one px =', f, 'art px; grid', st)


def apply():
    S = specs(); F = np.load(f'{O}/final.npy', mmap_mode='r+'); os.makedirs(BEFORE, exist_ok=True)
    for s in S:
        z = np.load(f'{WORK}/{s["id"]}.npz'); y0, y1, x0, x1 = (int(v) for v in z['box']); p = f'{BEFORE}/{y0}_{y1}_{x0}_{x1}.npy'
        if not os.path.exists(p): np.save(p, np.array(F[y0:y1, x0:x1]))
    for s in S:
        z = np.load(f'{WORK}/{s["id"]}.npz'); y0, y1, x0, x1 = (int(v) for v in z['box']); F[y0:y1, x0:x1] = z['after']
    F.flush(); print(len(S), 'patches written into final.npy; the old boxes are in', BEFORE)


def undo():
    F = np.load(f'{O}/final.npy', mmap_mode='r+'); ps = sorted(glob.glob(f'{BEFORE}/*.npy'), key=os.path.getmtime, reverse=True)
    for p in ps:
        y0, y1, x0, x1 = (int(v) for v in os.path.basename(p)[:-4].split('_')); F[y0:y1, x0:x1] = np.load(p)
    F.flush(); print(len(ps), 'boxes written back: final.npy is as before k1')


# ---------------------------------------------------------------- tiles: as j1's cut, against the art live after j1 (v72)
OUT, NAME, LIVE = 'out/tiles/chennai_ai_x6a4_files', 'chennai_ai_x6_files', ('out/tiles/chennai_ai_x6a3_files', 'out/tiles/chennai_ai_x6a2_files')
HOST, UA, TILE = 'https://tiles.pixelchennai.com/tiles/' + NAME, {'User-Agent': 'pixel-map-research/0.1'}, 512
WD, HD = 621702, 439344
LMAX = math.ceil(math.log2(max(WD, HD)))


def dims(level): f = 2 ** (LMAX - level); return math.ceil(WD / f), math.ceil(HD / f)


def webp(img, level, tx, ty):
    p = f'{OUT}/{level}/{tx}_{ty}.webp'; os.makedirs(os.path.dirname(p), exist_ok=True); img.save(p, 'WEBP', quality=86, method=4)


def live(level, tx, ty):
    """the tile live now (v72): j1's own, else i1's, else the copy read before v70, else the host"""
    for d in LIVE:
        p = f'{d}/{level}/{tx}_{ty}.webp'
        if os.path.exists(p): return Image.open(p)
    p = f'{O}/cache/pyr/{level}/{tx}_{ty}.webp'
    if level == LMAX and os.path.exists(f'{O}/cache/{NAME}/{tx}_{ty}.webp'): p = f'{O}/cache/{NAME}/{tx}_{ty}.webp'
    if os.path.exists(p): return Image.open(p) if os.path.getsize(p) else None
    os.makedirs(os.path.dirname(p), exist_ok=True)
    for i in range(4):
        try:
            data = urllib.request.urlopen(urllib.request.Request(f'{HOST}/{level}/{tx}_{ty}.webp', headers=UA), timeout=30).read()
            open(p + '.part', 'wb').write(data); os.replace(p + '.part', p); return Image.open(io.BytesIO(data))
        except urllib.error.HTTPError as ex:
            if ex.code == 404: open(p, 'wb').close(); return None
        except Exception: pass
        time.sleep(1 + i)
    raise RuntimeError(f'could not read live tile {level}/{tx}_{ty}')


def parent(level, tx, ty):
    lw, lh = dims(level); tw, th = min(TILE, lw - tx * TILE), min(TILE, lh - ty * TILE); kids = {}
    for dx in (0, 1):
        for dy in (0, 1):
            p = f'{OUT}/{level + 1}/{tx * 2 + dx}_{ty * 2 + dy}.webp'
            im = Image.open(p) if os.path.exists(p) else live(level + 1, tx * 2 + dx, ty * 2 + dy)
            if im is not None: kids[dx, dy] = im
    if not kids: return None
    big = Image.new('RGBA', (tw * 2, th * 2), (0, 0, 0, 0))
    for (dx, dy), im in kids.items(): big.paste(im.convert('RGBA'), (dx * TILE, dy * TILE))
    im = big.resize((tw, th), Image.BOX)
    return im.convert('RGB') if np.asarray(im)[..., 3].min() == 255 else im


def cut():
    t0 = time.time(); b = json.load(open(f'{O}/box.json')); F = np.load(f'{O}/final.npy', mmap_mode='r')
    c0, r0 = 2 * b['x0'] // TILE, 2 * b['y0'] // TILE; tiles = set()
    for p in glob.glob(f'{BEFORE}/*.npy'):
        y0, y1, x0, x1 = (int(v) for v in os.path.basename(p)[:-4].split('_')); old = np.load(p)
        for r in range(y0 // TILE, -(-y1 // TILE)):
            for c in range(x0 // TILE, -(-x1 // TILE)):
                ya, yb, xa, xb = max(y0, r * TILE), min(y1, (r + 1) * TILE), max(x0, c * TILE), min(x1, (c + 1) * TILE)
                if not np.array_equal(F[ya:yb, xa:xb], old[ya - y0:yb - y0, xa - x0:xb - x0]): tiles.add((r, c))
    def one(rc):
        r, c = rc; webp(Image.fromarray(np.asarray(F[r * TILE:(r + 1) * TILE, c * TILE:(c + 1) * TILE])), LMAX, c0 + c, r0 + r); return (c0 + c, r0 + r)
    with ThreadPoolExecutor(8) as ex: done = {LMAX: set(ex.map(one, sorted(tiles)))}
    print(f'level {LMAX}: {len(done[LMAX])} tiles differ from v72; {time.time() - t0:.0f} s', flush=True)
    for level in range(LMAX - 1, -1, -1):
        def up(a):
            im = parent(level, *a)
            if im is not None: webp(im, level, *a); return a
        with ThreadPoolExecutor(12) as ex: done[level] = {t for t in ex.map(up, sorted({(x // 2, y // 2) for x, y in done[level + 1]})) if t}
    json.dump({str(l): sorted(f'{x}_{y}' for x, y in ts) for l, ts in done.items()}, open(f'{OUT}/tiles.json', 'w'))
    cells = sorted({(x * TILE // 4096, y * TILE // 4096) for x, y in done[LMAX]})
    open(f'{O}/k1_cells.txt', 'w').write(' '.join(f'{c}_{r}' for c, r in cells) + '\n')
    print(f'{sum(map(len, done.values()))} tiles in {OUT}, levels {LMAX} to 0; {len(cells)} cells in {O}/k1_cells.txt; {time.time() - t0:.0f} s')


if __name__ == '__main__':
    {'build': build, 'look': look, 'apply': apply, 'undo': undo, 'cut': cut}[sys.argv[1]](*sys.argv[2:])
