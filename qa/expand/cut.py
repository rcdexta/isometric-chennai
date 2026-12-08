"""Cut the pyramid tiles that differ from the live map once the expansion is in: every 512 px tile whose picture changed (metro,
airport, expansion) or whose edge fade changed (the bright city grew, so the dimmed ring moved). Format as tile.py and
qa/flyover/cut_pyramid.py: WebP quality 86 method 4, parents a BOX halving of four children; an unchanged child that a parent
needs is read from the live tiles host (a plain GET, cached on disk). Nothing is uploaded.
usage (repo root): .venv/bin/python qa/expand/cut.py ai|plain [MIN_LEVEL=0]
  ai     ai_x6t_view/chunks against the live art (ai_x6f_view)   -> out/tiles/chennai_ai_x6t_files
  plain  out_x6t/chunks against the live plain map (out_x6f)     -> out/tiles/chennai_x6t_files
The fade is edge_x.py's rule with two outlines: data_x/region.geojson (live) and data_x6t/region.geojson (new)."""
import sys, os, io, json, math, time, urllib.request, urllib.error, importlib.util, multiprocessing
import numpy as np
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
layer = sys.argv[1]; MINL = int(sys.argv[2]) if len(sys.argv) > 2 else 0
CFG = dict(ai=dict(new='ai_x6t_view/chunks', old='ai_x6f_view/chunks', src='out_ai_x6', live='chennai_ai_x6_files', out='out/tiles/chennai_ai_x6t_files', alpha=True, tanks=False, cache='ai_m'),
           plain=dict(new='out_x6t/chunks', old='out_x6f/chunks', src='out_x6w', live='chennai_x6b_files', out='out/tiles/chennai_x6t_files', alpha=False, tanks=True, cache='plain_m'))[layer]
HOST = 'https://tiles.pixelchennai.com/tiles/' + CFG['live']; Q = '?v=x6m'
CACHE = '/private/tmp/claude-501/-Users-rc-isometric-chennai/15423a19-9a95-4031-97be-c9d507dc143f/scratchpad/fly/live_cache/' + CFG['cache']
def edge(core, n):                                    # edge_x.py with one outline: its masks and constants, nothing of it is run
    argv = sys.argv; sys.argv = ['edge_x.py', CFG['src'], '/dev/null', 'data_x6', core, '201e1c']; sys.path.insert(0, '.')   # one coastline for both
    spec = importlib.util.spec_from_file_location(f'edge_{n}', 'edge_x.py'); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    sys.argv = argv; return m
E0, E1 = edge('data_x/region.geojson', 0), edge('data_x6t/region.geojson', 1)
m = json.load(open(f"{CFG['src']}/meta.json")); W, H, C, TILE = m['width'], m['height'], m['chunk'], 512
LMAX = math.ceil(math.log2(max(W, H))); BG = (0xcf, 0xc9, 0xbc)
PAL = np.array([(r << 16) | (g << 8) | b for r, g, b in ((42, 43, 47), (67, 68, 75), (25, 25, 28), (84, 86, 94), (232, 230, 223), (213, 211, 205), (139, 138, 133), (255, 255, 255))], np.uint32)
def dims(level): f = 2 ** (LMAX - level); return math.ceil(W / f), math.ceil(H / f)
def webp(img, path): os.makedirs(os.path.dirname(path), exist_ok=True); img.save(path, 'WEBP', quality=86, method=4)
def mask(E, key):
    cx, cy = key; L = E.L; box = (cx * C / L, cy * C / L, (cx + 1) * C / L, (cy + 1) * C / L)
    b = np.asarray(E.BRIGHT.resize((C, C), Image.BILINEAR, box=box))
    return b, (None if b.min() > 0.999 else np.asarray(E.RING.resize((C, C), Image.BILINEAR, box=box)))
def fade(E, a, b, v):
    if v is None: return a
    f = a.astype(np.float32); grey = f @ np.array([0.299, 0.587, 0.114], np.float32)
    ctx = E.BG + ((f * (1 - E.DESAT) + grey[..., None] * E.DESAT) - E.BG) * (E.DIM * v)[..., None]
    return np.clip(f * b[..., None] + ctx * (1 - b)[..., None] + 0.5, 0, 255).astype(np.uint8)
def chunk_job(k):
    """-> tiles cut. A tile is cut when its faded picture differs from the live one's."""
    cx, cy = map(int, k.split('_')); pn, po = f"{CFG['new']}/{k}.png", f"{CFG['old']}/{k}.png"
    b0, v0 = mask(E0, (cx, cy)); b1, v1 = mask(E1, (cx, cy))
    same_fade = (v0 is None and v1 is None) or (v0 is not None and v1 is not None and np.abs(b0 - b1).max() < 0.002 and np.abs(v0 - v1)[b1 < 0.999].max(initial=0) < 0.002)
    same_pic = os.path.exists(po) and os.path.realpath(pn) == os.path.realpath(po)
    if same_fade and same_pic: return []
    new = np.asarray(Image.open(pn).convert('RGB')); fn = fade(E1, new, b1, v1)
    if os.path.exists(po):
        old = new if same_pic else np.asarray(Image.open(po).convert('RGB')); d = (new != old).any(-1)
        if CFG['tanks'] and not same_pic:
            pk = lambda x: (x[..., 0].astype(np.uint32) << 16) | (x[..., 1].astype(np.uint32) << 8) | x[..., 2]
            d &= ~(np.isin(pk(new), PAL) & np.isin(pk(old), PAL))
        if not same_fade: d |= (np.abs(fn.astype(np.int16) - fade(E0, old, b0, v0).astype(np.int16)).max(-1) > 1)
    else: d = np.ones((C, C), bool)
    hit = d.reshape(C // TILE, TILE, C // TILE, TILE).any((1, 3)); out = []
    for by, bx in zip(*np.nonzero(hit)):
        tx, ty = cx * C // TILE + bx, cy * C // TILE + by; x0, y0 = tx * TILE, ty * TILE
        if x0 >= W or y0 >= H: continue
        webp(Image.fromarray(fn[by * TILE:min((by + 1) * TILE, H - cy * C), bx * TILE:min((bx + 1) * TILE, W - cx * C)]), f"{CFG['out']}/{LMAX}/{tx}_{ty}.webp"); out.append((int(tx), int(ty)))
    return out
def live(level, tx, ty):
    """a live tile as a PIL image, or None where the pyramid has none"""
    p = f'{CACHE}/{level}/{tx}_{ty}.webp'
    if os.path.exists(p): return Image.open(p) if os.path.getsize(p) else None
    os.makedirs(os.path.dirname(p), exist_ok=True)
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(f'{HOST}/{level}/{tx}_{ty}.webp{Q}', headers={'User-Agent': 'Mozilla/5.0 tile-preview'}), timeout=30) as r: data = r.read()
            open(p, 'wb').write(data); return Image.open(io.BytesIO(data))
        except urllib.error.HTTPError as ex:
            if ex.code == 404: open(p, 'wb').close(); return None
        except Exception: pass
        time.sleep(1 + i)
    raise RuntimeError(f'could not read live tile {level}/{tx}_{ty}')
def parent(args):
    level, tx, ty = args; lw, lh = dims(level); tw, th = min(TILE, lw - tx * TILE), min(TILE, lh - ty * TILE); kids = {}
    for dx in (0, 1):
        for dy in (0, 1):
            p = f"{CFG['out']}/{level + 1}/{tx * 2 + dx}_{ty * 2 + dy}.webp"
            im = Image.open(p) if os.path.exists(p) else live(level + 1, tx * 2 + dx, ty * 2 + dy)
            if im is not None: kids[dx, dy] = im
    if not kids: return None
    big = Image.new('RGBA', (tw * 2, th * 2), (0, 0, 0, 0)) if CFG['alpha'] else Image.new('RGB', (tw * 2, th * 2), BG)
    for (dx, dy), im in kids.items(): big.paste(im.convert(big.mode), (dx * TILE, dy * TILE))
    return big.resize((tw, th), Image.BOX)
if __name__ == '__main__':
    t0 = time.time()
    for E in (E0, E1): E.BRIGHT, E.RING = E.masks()
    keys = sorted(f[:-4] for f in os.listdir(CFG['new']) if f.endswith('.png'))
    with multiprocessing.get_context('fork').Pool(6) as pool: res = pool.map(chunk_job, keys, chunksize=2)
    cut = {LMAX: {t for ts in res for t in ts}}
    print(f'{layer}: {sum(1 for ts in res if ts)} of {len(keys)} chunks differ from the live map, {len(cut[LMAX])} tiles cut at level {LMAX}; {time.time() - t0:.0f}s', flush=True)
    for level in range(LMAX - 1, MINL - 1, -1):
        todo = sorted({(level, tx // 2, ty // 2) for tx, ty in cut[level + 1]})
        def one(a):
            im = parent(a)
            if im is not None: webp(im, f"{CFG['out']}/{a[0]}/{a[1]}_{a[2]}.webp")
            return a[1:]
        with ThreadPoolExecutor(12) as ex: cut[level] = set(ex.map(one, todo))
    json.dump({str(l): sorted(f'{x}_{y}' for x, y in ts) for l, ts in cut.items()}, open(f"{CFG['out']}/tiles.json", 'w'))
    print(f"{layer}: {sum(map(len, cut.values()))} tiles in {CFG['out']}, levels {LMAX} to {MINL}; {time.time() - t0:.0f}s")
