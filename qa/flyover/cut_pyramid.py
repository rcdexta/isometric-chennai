"""Cut new pyramid tiles for the places the flyover work changed, in the live pyramid's format (tile.py: 512 px tiles, no overlap,
WebP quality 86 method 4, parents a BOX halving of four children). Only changed tiles are written; an unchanged child that a
parent needs is read from the live tiles host (a plain GET, cached on disk). Nothing is uploaded.
usage (repo root): .venv/bin/python qa/flyover/cut_pyramid.py ai|plain|ai_m|plain_m [MIN_LEVEL=12] [check]
  ai_m     out_ai_x6m/chunks against the current art (ai_x6f_view) -> out/tiles/chennai_ai_x6m_files     (the metro repaint)
  plain_m  out_x6m/chunks against out_x6f                          -> out/tiles/chennai_x6m_files
  ai     out_ai_x6f/chunks against out_ai_x6   -> out/tiles/chennai_ai_x6f_files   (edge fade applied where edge_x.py touches a chunk)
  plain  out_x6f/chunks against out_x6w        -> out/tiles/chennai_x6f_files      (roof tank colour flips are not counted as a change)
  check  cut nothing: compare a few unchanged tiles, cut the same way, with the live ones"""
import sys, os, io, json, math, time, urllib.request, urllib.error
import numpy as np
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
import multiprocessing
layer = sys.argv[1]; MINL = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 12; CHECK = 'check' in sys.argv
CFG = dict(ai=dict(new='out_ai_x6f/chunks', old='out_ai_x6/chunks', faded='out_ai_x6e/chunks', src='out_ai_x6', live='chennai_ai_x6_files', out='out/tiles/chennai_ai_x6f_files', alpha=True, tanks=False),
           plain=dict(new='out_x6f/chunks', old='out_x6w/chunks', faded='out_x6e/chunks', src='out_x6w', live='chennai_x6b_files', out='out/tiles/chennai_x6f_files', alpha=False, tanks=True),
           # the metro repaint. No stored faded copy of the old chunks to compare with: the edge fade is applied by edge_x's own rule.
           # Live tiles are asked for with a query of their own, so the tiles host's cache cannot answer with a tile from before the flyovers.
           ai_m=dict(new='out_ai_x6m/chunks', old='ai_x6f_view/chunks', faded=None, src='out_ai_x6', live='chennai_ai_x6_files', out='out/tiles/chennai_ai_x6m_files', alpha=True, tanks=False, q='?v=x6m'),
           plain_m=dict(new='out_x6m/chunks', old='out_x6f/chunks', faded=None, src='out_x6w', live='chennai_x6b_files', out='out/tiles/chennai_x6m_files', alpha=False, tanks=True, q='?v=x6m'))[layer]
HOST = 'https://tiles.pixelchennai.com/tiles/' + CFG['live']
CACHE = '/private/tmp/claude-501/-Users-rc-isometric-chennai/15423a19-9a95-4031-97be-c9d507dc143f/scratchpad/fly/live_cache/' + layer
sys.argv = ['edge_x.py', CFG['src'], '/dev/null', 'data_x6', 'data_x/region.geojson', '201e1c']; sys.path.insert(0, '.')
import edge_x as E                                                    # its masks and constants; nothing of it is run on import
m = json.load(open(f"{CFG['src']}/meta.json")); W, H, C, TILE = m['width'], m['height'], m['chunk'], 512
LMAX = math.ceil(math.log2(max(W, H))); BG = (0xcf, 0xc9, 0xbc)
PAL = np.array([(r << 16) | (g << 8) | b for r, g, b in ((42, 43, 47), (67, 68, 75), (25, 25, 28), (84, 86, 94), (232, 230, 223), (213, 211, 205), (139, 138, 133), (255, 255, 255))], np.uint32)
def dims(level): f = 2 ** (LMAX - level); return math.ceil(W / f), math.ceil(H / f)
def webp(img, path): os.makedirs(os.path.dirname(path), exist_ok=True); img.save(path, 'WEBP', quality=86, method=4)

def fade(key, a):
    """edge_x.finish on an array: the same sums, for one chunk"""
    cx, cy = key; L = E.L; box = (cx * C / L, cy * C / L, (cx + 1) * C / L, (cy + 1) * C / L)
    b = np.asarray(E.BRIGHT.resize((C, C), Image.BILINEAR, box=box))
    if b.min() > 0.999: return a
    v = np.asarray(E.RING.resize((C, C), Image.BILINEAR, box=box)); f = a.astype(np.float32)
    grey = f @ np.array([0.299, 0.587, 0.114], np.float32)
    ctx = E.BG + ((f * (1 - E.DESAT) + grey[..., None] * E.DESAT) - E.BG) * (E.DIM * v)[..., None]
    return np.clip(f * b[..., None] + ctx * (1 - b)[..., None] + 0.5, 0, 255).astype(np.uint8)

def same_file(a, b):
    sa, sb = os.stat(a), os.stat(b)
    return sa.st_ino == sb.st_ino or (sa.st_size == sb.st_size and open(a, 'rb').read() == open(b, 'rb').read())

def chunk_job(k):
    """-> (key, changed tiles cut, fade check). Cuts the changed full-size tiles of one chunk."""
    cx, cy = map(int, k.split('_')); pn, po, pf = (f"{CFG[d]}/{k}.png" for d in ('new', 'old', 'faded'))
    if CFG['faded'] is None: pf = '/nonexistent'
    if not os.path.exists(po) or same_file(pn, po): return k, [], None
    new, old = np.asarray(Image.open(pn).convert('RGB')), np.asarray(Image.open(po).convert('RGB'))
    d = (new != old).any(-1)
    if CFG['tanks']:
        pk = lambda x: (x[..., 0].astype(np.uint32) << 16) | (x[..., 1].astype(np.uint32) << 8) | x[..., 2]
        d &= ~(np.isin(pk(new), PAL) & np.isin(pk(old), PAL))
    if not d.any(): return k, [], None
    chk = None
    if os.path.exists(pf) and not same_file(po, pf):               # the edge fade touches this chunk: fade the new one the same way
        chk = int(np.abs(fade((cx, cy), old).astype(int) - np.asarray(Image.open(pf).convert('RGB')).astype(int)).max())
        new = fade((cx, cy), new)
    elif CFG['faded'] is None:
        f2 = fade((cx, cy), new); chk = 0 if f2 is not new else None; new = f2
    hit = d.reshape(C // TILE, TILE, C // TILE, TILE).any((1, 3)); out = []
    for by, bx in zip(*np.nonzero(hit)):
        tx, ty = cx * C // TILE + bx, cy * C // TILE + by; x0, y0 = tx * TILE, ty * TILE
        if x0 >= W or y0 >= H: continue
        webp(Image.fromarray(new[by * TILE:min((by + 1) * TILE, H - cy * C), bx * TILE:min((bx + 1) * TILE, W - cx * C)]), f"{CFG['out']}/{LMAX}/{tx}_{ty}.webp"); out.append((int(tx), int(ty)))
    return k, out, chk

def live(level, tx, ty):
    """a live tile as a PIL image, or None where the pyramid has none"""
    p = f'{CACHE}/{level}/{tx}_{ty}.webp'
    if os.path.exists(p): return Image.open(p) if os.path.getsize(p) else None
    os.makedirs(os.path.dirname(p), exist_ok=True)
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(f'{HOST}/{level}/{tx}_{ty}.webp' + CFG.get('q', ''), headers={'User-Agent': 'Mozilla/5.0 tile-preview'}), timeout=30) as r: data = r.read()
            open(p, 'wb').write(data); return Image.open(io.BytesIO(data))
        except urllib.error.HTTPError as ex:
            if ex.code == 404: open(p, 'wb').close(); return None
        except Exception: pass
        time.sleep(1 + i)
    raise RuntimeError(f'could not read live tile {level}/{tx}_{ty}')

def parent(args, read=None):
    """tile.py down_tile for one tile; a child comes from the new folder if it was cut, else from the live pyramid"""
    level, tx, ty = args; lw, lh = dims(level); tw, th = min(TILE, lw - tx * TILE), min(TILE, lh - ty * TILE)
    kids = {}
    for dx in (0, 1):
        for dy in (0, 1):
            p = f"{CFG['out']}/{level + 1}/{tx * 2 + dx}_{ty * 2 + dy}.webp"
            im = (read or (lambda l, x, y: Image.open(p) if os.path.exists(p) else live(l, x, y)))(level + 1, tx * 2 + dx, ty * 2 + dy)
            if im is not None: kids[dx, dy] = im
    if not kids: return None
    big = Image.new('RGBA', (tw * 2, th * 2), (0, 0, 0, 0)) if CFG['alpha'] else Image.new('RGB', (tw * 2, th * 2), BG)
    for (dx, dy), im in kids.items(): big.paste(im.convert(big.mode), (dx * TILE, dy * TILE))
    return big.resize((tw, th), Image.BOX)

def compare(a, b):
    x, y = np.asarray(a.convert('RGB')).astype(int), np.asarray(b.convert('RGB')).astype(int)
    if x.shape != y.shape: return f'sizes differ {x.shape} {y.shape}'
    d = np.abs(x - y); return f'mean |diff| {d.mean():.3f}, max {d.max()}, identical px {100 * (d.max(-1) == 0).mean():.1f}%'

if __name__ == '__main__':
    t0 = time.time(); E.BRIGHT, E.RING = E.masks()
    keys = sorted(f[:-4] for f in os.listdir(CFG['new']) if f.endswith('.png'))
    if CHECK:
        import random; random.seed(3); n = 0
        for k in random.sample(keys, len(keys)):
            cx, cy = map(int, k.split('_')); po, pf = f"{CFG['old']}/{k}.png", f"{CFG['faded']}/{k}.png"
            if not os.path.exists(pf): continue
            fd = not same_file(po, pf)
            if n >= 3 and not fd: continue
            src = np.asarray(Image.open(pf).convert('RGB')); tx, ty = cx * C // TILE + 3, cy * C // TILE + 5
            buf = io.BytesIO(); Image.fromarray(src[5 * TILE:6 * TILE, 3 * TILE:4 * TILE]).save(buf, 'WEBP', quality=86, method=4); lv = live(LMAX, tx, ty)
            if lv is None: continue
            raw = open(f'{CACHE}/{LMAX}/{tx}_{ty}.webp', 'rb').read()
            print(f"level {LMAX} tile {tx}_{ty} (chunk {k}{', in the edge fade' if fd else ''}): my cut of the old chunk against the live tile: {compare(Image.open(buf), lv)}; same bytes: {buf.getvalue() == raw}; live mode {lv.mode}")
            if fd: print(f'   my fade of the old chunk against the stored faded chunk: max diff {int(np.abs(fade((cx, cy), np.asarray(Image.open(po).convert("RGB"))).astype(int) - src.astype(int)).max())}')
            px, py = tx // 2, ty // 2; mine = parent((LMAX - 1, px, py), read=live); lp = live(LMAX - 1, px, py)
            if mine is not None and lp is not None:
                b2 = io.BytesIO(); mine.save(b2, 'WEBP', quality=86, method=4)
                print(f'   level {LMAX - 1} tile {px}_{py}: built from the four live children, saved, against the live tile: {compare(Image.open(b2), lp)}; same bytes: {b2.getvalue() == open(f"{CACHE}/{LMAX - 1}/{px}_{py}.webp", "rb").read()}')
            n += 1
            if n >= 6: break
        sys.exit()
    with multiprocessing.get_context('fork').Pool(6) as pool: res = pool.map(chunk_job, keys, chunksize=2)
    cut = {LMAX: {t for _, ts, _ in res for t in ts}}; fades = [c for _, _, c in res if c is not None]
    print(f'{layer}: {sum(1 for _, ts, _ in res if ts)} chunks changed, {len(cut[LMAX])} tiles cut at level {LMAX}; edge fade applied to {len(fades)} chunks (my fade of the old chunk against the stored one: max diff {max(fades, default=0)}); {time.time() - t0:.0f}s', flush=True)
    for level in range(LMAX - 1, MINL - 1, -1):
        todo = sorted({(level, tx // 2, ty // 2) for tx, ty in cut[level + 1]})
        def one(a):
            im = parent(a)
            if im is not None: webp(im, f"{CFG['out']}/{a[0]}/{a[1]}_{a[2]}.webp")
            return a[1:]
        with ThreadPoolExecutor(12) as ex: cut[level] = set(ex.map(one, todo))
        print(f'level {level}: {len(cut[level])} tiles', flush=True)
    json.dump({str(l): sorted(f'{x}_{y}' for x, y in ts) for l, ts in cut.items()}, open(f"{CFG['out']}/tiles.json", 'w'))
    print(f"{layer}: {sum(map(len, cut.values()))} tiles in {CFG['out']}, levels {LMAX} to {MINL}; live tiles read: {sum(len(fs) for _, _, fs in os.walk(CACHE))}; {time.time() - t0:.0f}s")
