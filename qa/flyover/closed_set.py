"""Closed-set check: which planned tiles have a base window that differs between two base renders, and are they all in the repaint list?
usage (repo root): uv run python closed_set.py OLD_BASE NEW_BASE KEYS.json [OUT.json]     reads only; writes OUT.json if given"""
import sys, json, os, collections
import numpy as np
from PIL import Image
from concurrent.futures import ProcessPoolExecutor
Image.MAX_IMAGE_PIXELS = None
old, new, keyfile = sys.argv[1:4]
m0, m1 = (json.load(open(f'{d}/meta.json')) for d in (old, new))
assert all(m0[k] == m1[k] for k in ('width', 'height', 'chunk', 'origin', 'scale', 'view')), 'the two bases are not on the same canvas'
TANKS = os.environ.get('IGNORE_TANKS')
PAL = np.array([(r << 16) | (g << 8) | b for r, g, b in ((42, 43, 47), (67, 68, 75), (25, 25, 28), (84, 86, 94), (232, 230, 223), (213, 211, 205), (139, 138, 133), (255, 255, 255))], np.uint32)
C, B = m0['chunk'], 256                                   # 256 px blocks: a tile is 4 x 4 of them, every 3 blocks
def one(f):
    a, b = f'{old}/chunks/{f}', f'{new}/chunks/{f}'
    if not os.path.exists(a) or not os.path.exists(b): return f, 'missing', None
    if os.path.getsize(a) == os.path.getsize(b) and open(a, 'rb').read() == open(b, 'rb').read(): return f, 'same', None
    A_, B_ = np.asarray(Image.open(a).convert('RGB')), np.asarray(Image.open(b).convert('RGB')); d = (A_ != B_).any(-1)
    if TANKS:      # roof water tanks draw black or white from a random stream that is used at draw time, so their colour differs from run to run
        pk = lambda x: (x[..., 0].astype(np.uint32) << 16) | (x[..., 1].astype(np.uint32) << 8) | x[..., 2]
        d &= ~(np.isin(pk(A_), PAL) & np.isin(pk(B_), PAL))
    return f, 'diff', d.reshape(C // B, B, C // B, B).sum((1, 3)).astype(np.int32)
if __name__ == '__main__':
    files = sorted(set(os.listdir(f'{old}/chunks')) | set(os.listdir(f'{new}/chunks')))
    grid = np.zeros((m0['ncy'] * C // B, m0['ncx'] * C // B), np.int64); kinds = collections.Counter()
    with ProcessPoolExecutor(6) as ex:
        for f, kind, d in ex.map(one, files, chunksize=8):
            kinds[kind] += 1
            if d is not None:
                cx, cy = map(int, f[:-4].split('_')); grid[cy * C // B:(cy + 1) * C // B, cx * C // B:(cx + 1) * C // B] = d
    print('chunks:', dict(kinds), '; differing px in all:', int(grid.sum()))
    tiles = json.load(open('ai_run_x6/state.json'))['tiles']; keys = set(json.load(open(keyfile)))
    px = {k: int(grid[t['y0'] // B:t['y0'] // B + 4, t['x0'] // B:t['x0'] // B + 4].sum()) for k, t in tiles.items()}
    changed = {k for k, n in px.items() if n}
    print(f'planned tiles: {len(tiles)}; base window changed: {len(changed)}; in the list: {len(keys)}')
    print(f'changed and in the list: {len(changed & keys)}; changed but NOT in the list: {len(changed - keys)}; in the list but unchanged: {len(keys - changed)}')
    extra = sorted(changed - keys, key=lambda k: -px[k])
    print('  not in the list, by status:', dict(collections.Counter(tiles[k]['status'] for k in extra)))
    print('  not in the list, differing px (largest first):', [(k, px[k]) for k in extra[:25]])
    print('  smallest change among listed tiles:', sorted((px[k], k) for k in keys & changed)[:8])
    if len(sys.argv) > 4: json.dump(dict(changed=sorted(changed), extra=extra, unchanged_listed=sorted(keys - changed), px={k: px[k] for k in changed}), open(sys.argv[4], 'w'))
