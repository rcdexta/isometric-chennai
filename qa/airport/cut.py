"""Cut the art pyramid tiles of the repainted airport for a local preview: every level 20 tile whose picture in
data/airport2/final.npy differs from the live art (live.npy), then each parent level down to 0, a BOX halving of four
children; an unchanged child is read from the live tiles host (a plain GET, cached under data/airport2/cache/pyr).
Format as qa/expand/cut.py: WebP quality 86 method 4. The plain layer did not change. Nothing is uploaded.
usage (repo root): python3 qa/airport/cut.py       -> out/tiles/chennai_ai_x6a2_files (tiles.json lists every tile)
preview:  PREVIEW_AI=chennai_ai_x6a2_files PREVIEW_PLAIN=none python3 qa/flyover/metro_preview.py"""
import io, json, math, os, time, urllib.request, urllib.error
import numpy as np
from PIL import Image
from concurrent.futures import ThreadPoolExecutor

O, OUT, NAME = 'data/airport2', 'out/tiles/chennai_ai_x6a2_files', 'chennai_ai_x6_files'
HOST, UA, TILE = 'https://tiles.pixelchennai.com/tiles/' + NAME, {'User-Agent': 'pixel-map-research/0.1'}, 512
W, H = 621702, 439344                                          # out/tiles/chennai_ai_x6.dzi
LMAX = math.ceil(math.log2(max(W, H)))


def dims(level): f = 2 ** (LMAX - level); return math.ceil(W / f), math.ceil(H / f)


def webp(img, level, tx, ty):
    p = f'{OUT}/{level}/{tx}_{ty}.webp'; os.makedirs(os.path.dirname(p), exist_ok=True); img.save(p, 'WEBP', quality=86, method=4)


def live(level, tx, ty):
    """a live tile as a PIL image, or None where the pyramid has none"""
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


if __name__ == '__main__':
    t0 = time.time(); b = json.load(open(f'{O}/box.json'))
    fin, old = np.load(f'{O}/final.npy', mmap_mode='r'), np.load(f'{O}/live.npy', mmap_mode='r')
    c0, r0 = 2 * b['x0'] // TILE, 2 * b['y0'] // TILE
    assert 2 * b['x0'] % TILE == 0 and 2 * b['y0'] % TILE == 0 and fin.shape == old.shape, 'the box is not on the tile grid'
    nr, nc = fin.shape[0] // TILE, fin.shape[1] // TILE

    def one(rc):
        r, c = rc; s = np.s_[r * TILE:(r + 1) * TILE, c * TILE:(c + 1) * TILE]; a = np.asarray(fin[s])
        if np.array_equal(a, old[s]): return None
        webp(Image.fromarray(a), LMAX, c0 + c, r0 + r); return (c0 + c, r0 + r)
    with ThreadPoolExecutor(8) as ex: cut = {LMAX: {t for t in ex.map(one, [(r, c) for r in range(nr) for c in range(nc)]) if t}}
    print(f'level {LMAX}: {len(cut[LMAX])} of {nr * nc} tiles differ from the live art; {time.time() - t0:.0f} s', flush=True)
    for level in range(LMAX - 1, -1, -1):
        def up(a):
            im = parent(level, *a)
            if im is not None: webp(im, level, *a); return a
        with ThreadPoolExecutor(12) as ex: cut[level] = {t for t in ex.map(up, sorted({(x // 2, y // 2) for x, y in cut[level + 1]})) if t}
    json.dump({str(l): sorted(f'{x}_{y}' for x, y in ts) for l, ts in cut.items()}, open(f'{OUT}/tiles.json', 'w'))
    print(f'{sum(map(len, cut.values()))} tiles in {OUT}, levels {LMAX} to 0; {time.time() - t0:.0f} s')
