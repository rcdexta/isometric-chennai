"""The terminal roofs' edge on the apron side, cut from the final airport art, for the flights layer: a plane docked at a gate
is behind the terminal, so the layer erases the plane where the roof is and its nose tucks under the roof's edge, as it would.
Only the roof within BAND art px below its own upper edge (screen down) is kept: a plane cannot reach further onto it.
usage (repo root): python3 qa/flights/occluder.py     -> out/flights/occluder.png (opaque where the roof is, art px) and
                                                          out/flights/occluder.json {"x": art px of its left, "y": of its top}"""
import json, os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'airport'))
import repaint  # noqa: E402  (changes directory to the repo root)

BAND = 360                                                    # art px: the tallest tail stands about 25 m, 240 art px


def main():
    cls = np.asarray(Image.open('data/airport2/cls.png')); b = repaint.jload('box.json')
    T = repaint.terminal_roofs(cls); del cls
    ys, xs = np.nonzero(T); y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    T = T[y0:y1, x0:x1]
    run = np.zeros(T.shape, np.int32)                         # how many roof px in a row above each px, itself included
    for y in range(T.shape[0]): run[y] = np.where(T[y], (run[y - 1] if y else 0) + 1, 0)
    keep = T & (run <= BAND // 2)                             # drawing px: half the art px
    A = np.repeat(np.repeat(keep, 2, 0), 2, 1)                # to art px
    ys, xs = np.nonzero(A); cy0, cy1, cx0, cx1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    os.makedirs('out/flights', exist_ok=True)
    Image.fromarray(np.ascontiguousarray(np.dstack([np.zeros_like(A), A]).astype(np.uint8)[cy0:cy1, cx0:cx1] * 255)).save('out/flights/occluder.png', optimize=True)
    X, Y = 2 * b['x0'] + 2 * x0 + cx0, 2 * b['y0'] + 2 * y0 + cy0
    json.dump({'x': int(X), 'y': int(Y)}, open('out/flights/occluder.json', 'w'))
    print(f'occluder {cx1 - cx0} x {cy1 - cy0} art px at {X}, {Y}: {os.path.getsize("out/flights/occluder.png") / 1e3:.0f} KB, {int(A.sum()):,} roof px')


if __name__ == '__main__':
    main()
