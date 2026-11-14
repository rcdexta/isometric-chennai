"""chunks of the stitched map whose base map shows sea (the bands the sea rule acts on): writes ai_run_x6/coast_chunks.txt"""
import os, numpy as np
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
import ai_city as A
C = 4096
keys = [tuple(int(v) for v in f[:-4].split('_')) for f in os.listdir('out_ai_x6/chunks') if f.endswith('.png')]
def sea(k):
    b = np.asarray(A.base_crop(k[0] * C // A.UP, k[1] * C // A.UP, C // A.UP, C // A.UP).resize((128, 128), Image.BOX)).astype(np.float32)
    d = ((np.abs(b - np.array([63, 143, 184], np.float32)).sum(-1) < 22) | (np.abs(b - np.array([79, 158, 196], np.float32)).sum(-1) < 16)
         | (np.abs(b - np.array([102, 179, 207], np.float32)).sum(-1) < 16))
    return bool(d.any())
with ThreadPoolExecutor(6) as ex: hit = [k for k, v in zip(keys, ex.map(sea, keys)) if v]
open('ai_run_x6/coast_chunks.txt', 'w').write('\n'.join(f'{a}_{b}' for a, b in sorted(hit)))
print(len(hit), 'of', len(keys), 'chunks touch the sea')
