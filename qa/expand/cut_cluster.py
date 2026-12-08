"""Cut the art tiles that a small repaint inside the bright city changes, and save the live tiles they replace.
A 512 px tile is cut at the top level when its pixels in NEW/chunks differ from the current art (ai_x6t_view). Parents are a BOX
halving of four children; a child that did not change is read from the live host, so live self-repairs in other tiles stay.
Format as cut.py: WebP quality 86 method 4; art parents keep their transparency. Nothing is uploaded.
The script stops if a top-level tile it will replace does not match the current art on the live host (a fade, or a live repair).
usage (repo root): .venv/bin/python qa/expand/cut_cluster.py NEW OUT BACKUP     e.g. out_ai_x6c out/tiles/central_ai_files out/tiles_live_backup_20261128"""
import sys, os, io, json, math, time, urllib.request, urllib.error
import numpy as np
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
NEW, OUT, BACKUP = sys.argv[1:4]; LIVE = 'chennai_ai_x6_files'
HOST = 'https://tiles.pixelchennai.com/tiles/' + LIVE; Q = f'?cut={int(time.time())}'      # a fresh address: never a cached answer
m = json.load(open('out_ai_x6/meta.json')); W, H, C, TILE = m['width'], m['height'], m['chunk'], 512
LMAX = math.ceil(math.log2(max(W, H)))
def dims(level): f = 2 ** (LMAX - level); return math.ceil(W / f), math.ceil(H / f)
def webp(img, path): os.makedirs(os.path.dirname(path), exist_ok=True); img.save(path, 'WEBP', quality=86, method=4)
def live(level, tx, ty):
    """the live tile's bytes, saved under BACKUP; None where the pyramid has none"""
    p = f'{BACKUP}/{LIVE}/{level}/{tx}_{ty}.webp'
    if os.path.exists(p): return open(p, 'rb').read() or None
    os.makedirs(os.path.dirname(p), exist_ok=True)
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(f'{HOST}/{level}/{tx}_{ty}.webp{Q}', headers={'User-Agent': 'Mozilla/5.0 tile-preview'}), timeout=30) as r: data = r.read()
            open(p, 'wb').write(data); return data
        except urllib.error.HTTPError as ex:
            if ex.code == 404: open(p, 'wb').close(); return None
        except Exception: pass
        time.sleep(1 + i)
    raise RuntimeError(f'could not read live tile {level}/{tx}_{ty}')
cut = {LMAX: set()}; worst = 0.0
for f in sorted(os.listdir(f'{NEW}/chunks')):
    if not f.endswith('.png'): continue
    cx, cy = map(int, f[:-4].split('_')); new = np.asarray(Image.open(f'{NEW}/chunks/{f}').convert('RGB')); cur = np.asarray(Image.open(f'ai_x6t_view/chunks/{f}').convert('RGB'))
    hit = (new != cur).any(-1).reshape(C // TILE, TILE, C // TILE, TILE).any((1, 3)); todo = []
    for by, bx in zip(*np.nonzero(hit)):
        tx, ty = cx * C // TILE + bx, cy * C // TILE + by
        if tx * TILE < W and ty * TILE < H: todo.append((int(bx), int(by), int(tx), int(ty)))
    with ThreadPoolExecutor(12) as ex: old = list(ex.map(lambda t: live(LMAX, t[2], t[3]), todo))
    for (bx, by, tx, ty), data in zip(todo, old):
        box = np.s_[by * TILE:(by + 1) * TILE, bx * TILE:(bx + 1) * TILE]
        if data is None: raise SystemExit(f'the live map has no tile {LMAX}/{tx}_{ty}: not a plain repaint')
        lv = Image.open(io.BytesIO(data)); assert lv.size == (TILE, TILE), (tx, ty, lv.size)
        diff = float(np.abs(np.asarray(lv.convert('RGB')).astype(np.int16) - cur[box].astype(np.int16)).mean()); worst = max(worst, diff)
        if diff > 6: raise SystemExit(f'live tile {LMAX}/{tx}_{ty} is not the current art (mean difference {diff:.1f}): a fade or a live repair; look before cutting')
        webp(Image.fromarray(new[box]), f'{OUT}/{LMAX}/{tx}_{ty}.webp'); cut[LMAX].add((tx, ty))
print(f'{len(cut[LMAX])} tiles cut at level {LMAX}; the live tiles they replace match the current art (worst mean difference {worst:.2f})', flush=True)
def parent(a):
    level, tx, ty = a; lw, lh = dims(level); tw, th = min(TILE, lw - tx * TILE), min(TILE, lh - ty * TILE)
    old = live(level, tx, ty)                                                     # saved as the backup of this parent
    big = Image.new('RGBA', (tw * 2, th * 2), (0, 0, 0, 0)); n = 0
    for dx in (0, 1):
        for dy in (0, 1):
            p = f'{OUT}/{level + 1}/{tx * 2 + dx}_{ty * 2 + dy}.webp'
            if os.path.exists(p): im = Image.open(p)
            else:
                data = live(level + 1, tx * 2 + dx, ty * 2 + dy); im = Image.open(io.BytesIO(data)) if data else None
            if im is not None: big.paste(im.convert('RGBA'), (dx * TILE, dy * TILE)); n += 1
    im = big.resize((tw, th), Image.BOX)
    if old is not None and Image.open(io.BytesIO(old)).mode != 'RGBA' and im.getextrema()[3][0] == 255: im = im.convert('RGB')   # an opaque tile stays opaque, as the live one is
    webp(im, f'{OUT}/{level}/{tx}_{ty}.webp'); return tx, ty
for level in range(LMAX - 1, -1, -1):
    with ThreadPoolExecutor(8) as ex: cut[level] = set(ex.map(parent, sorted({(level, tx // 2, ty // 2) for tx, ty in cut[level + 1]})))
json.dump({str(l): sorted(f'{x}_{y}' for x, y in ts) for l, ts in cut.items()}, open(f'{OUT}/tiles.json', 'w'))
print(f"{sum(map(len, cut.values()))} tiles in {OUT}, levels {LMAX} to 0; per level:", {l: len(ts) for l, ts in sorted(cut.items())})
