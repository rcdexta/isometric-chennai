"""Before the airport tiles go live: prove the live art has not changed since the repaint read it, and save the tiles it replaces.
For each tile of out/tiles/chennai_ai_x6a2_files at levels MIN to 20 (the ones ship_cluster.sh uploads) the live tile is read through
a fresh address and saved under BACKUP. A level 20 tile must match the live art the repaint started from (live.npy, pixel for
pixel). A parent was built from four children; each child that was not cut came from the cutter's cache of live tiles, and that
cache must still match live byte for byte. Any mismatch is listed and the script exits 1: then nothing may be uploaded.
usage (repo root): python3 qa/airport/ship_check.py [MIN=10] [BACKUP=out/tiles_live_backup_20261208]"""
import io, json, os, sys, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image

MIN = int(sys.argv[1]) if len(sys.argv) > 1 else 10
BACKUP = sys.argv[2] if len(sys.argv) > 2 else 'out/tiles_live_backup_20261208'
O, CUT, NAME, TILE, LMAX = 'data/airport2', 'out/tiles/chennai_ai_x6a2_files', 'chennai_ai_x6_files', 512, 20
HOST, Q = 'https://tiles.pixelchennai.com/tiles/' + NAME, f'?check={int(time.time())}'      # a fresh address: never a cached answer


def fetch(level, tx, ty):
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(f'{HOST}/{level}/{tx}_{ty}.webp{Q}', headers={'User-Agent': 'Mozilla/5.0 tile-check'}), timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as ex:
            if ex.code == 404: return b''
        except Exception: pass
        time.sleep(1 + i)
    raise RuntimeError(f'could not read live tile {level}/{tx}_{ty}')


def main():
    b = json.load(open(f'{O}/box.json')); old = np.load(f'{O}/live.npy', mmap_mode='r'); c0, r0 = 2 * b['x0'] // TILE, 2 * b['y0'] // TILE
    cut = {int(l): {tuple(map(int, k.split('_'))) for k in ks} for l, ks in json.load(open(f'{CUT}/tiles.json')).items()}
    up = [(l, x, y) for l in range(MIN, LMAX + 1) for x, y in sorted(cut.get(l, ()))]
    kids = sorted({(l + 1, 2 * x + dx, 2 * y + dy) for l, x, y in up if l < LMAX for dx in (0, 1) for dy in (0, 1)} - {(l, x, y) for l, x, y in up})
    bad = []

    def replaced(t):
        l, x, y = t; data = fetch(l, x, y); p = f'{BACKUP}/{NAME}/{l}/{x}_{y}.webp'
        os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'wb').write(data)
        if l == LMAX:
            a = np.asarray(Image.open(io.BytesIO(data)).convert('RGB')) if data else None
            ref = np.asarray(old[(y - r0) * TILE:(y - r0 + 1) * TILE, (x - c0) * TILE:(x - c0 + 1) * TILE])
            if a is None or a.shape != ref.shape or not np.array_equal(a, ref): return f'{l}/{x}_{y}: live differs from the art the repaint started from'
    def kept(t):
        l, x, y = t; p = f'{O}/cache/pyr/{l}/{x}_{y}.webp'
        if l == LMAX and os.path.exists(f'{O}/cache/{NAME}/{x}_{y}.webp'): p = f'{O}/cache/{NAME}/{x}_{y}.webp'
        if not os.path.exists(p): return None if (l == LMAX and c0 <= x < c0 + old.shape[1] // TILE and r0 <= y < r0 + old.shape[0] // TILE) else f'{l}/{x}_{y}: no cached copy'
        if fetch(l, x, y) != open(p, 'rb').read(): return f'{l}/{x}_{y}: live differs from the cached child used in its parent'
    with ThreadPoolExecutor(24) as ex:
        bad += [r for r in ex.map(replaced, up) if r]
        bad += [r for r in ex.map(kept, kids) if r]
    print(f'{len(up)} tiles to upload (levels {MIN} to {LMAX}), saved under {BACKUP}; {len(kids)} kept children checked; {len(bad)} mismatches')
    for r in bad[:20]: print('  ', r)
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
