"""Write OUT/changed_chunks.txt and OUT/changed_tiles.txt again from the chunks in OUT against the current art (after a patch of
only some chunks, which lists only those). usage (repo root): uv run python qa/flyover/patch_lists.py OUT MASTER
  for example: qa/flyover/patch_lists.py out_ai_x6m ai_x6f_view"""
import sys, os, json, math
import numpy as np
from PIL import Image
from concurrent.futures import ProcessPoolExecutor
out, master = sys.argv[1:3]; C, TILE = 4096, 512
meta = json.load(open(f'{master}/meta.json')); LMAX = math.ceil(math.log2(max(meta['width'], meta['height'])))
def one(f):
    cx, cy = map(int, f[:-4].split('_'))
    d = (np.asarray(Image.open(f'{out}/chunks/{f}').convert('RGB')) != np.asarray(Image.open(f'{master}/chunks/{f}').convert('RGB'))).any(-1)
    return f[:-4], [(cx * C // TILE + int(bx), cy * C // TILE + int(by)) for by, bx in zip(*np.nonzero(d.reshape(C // TILE, TILE, C // TILE, TILE).any((1, 3))))]
if __name__ == '__main__':
    files = sorted(f for f in os.listdir(f'{out}/chunks') if f.endswith('.png'))
    with ProcessPoolExecutor(6) as ex: res = list(ex.map(one, files, chunksize=4))
    tiles = {f'{lev}/{tx >> (LMAX - lev)}_{ty >> (LMAX - lev)}' for _, ts in res for tx, ty in ts for lev in range(LMAX, -1, -1)}
    open(f'{out}/changed_chunks.txt', 'w').write('\n'.join(k for k, ts in res if ts) + '\n'); open(f'{out}/changed_tiles.txt', 'w').write('\n'.join(sorted(tiles)) + '\n')
    print(f'{sum(1 for _, ts in res if ts)} chunks changed; {len(tiles)} pyramid tiles ({sum(len(ts) for _, ts in res)} at full size, level {LMAX})')
