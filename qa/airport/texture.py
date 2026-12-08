"""The airport's two ground textures, as functions of where a pixel is on the map, so every tile gets the same ground.
grass: detail of a clean patch of the present art, scattered at random over a 2048 px square that repeats (256 m), on the
patch's mean colour. concrete: the art's grey, slab joints along the two ground axes, faint stains. Scale: AI-layer pixels;
the base is half that (pass half=True)."""
import os
import numpy as np
from PIL import Image
C, P = 4096, 2048
def art(x0, y0, w, h):
    out = np.zeros((h, w, 3), np.uint8)
    for cy in range(y0 // C, (y0 + h - 1) // C + 1):
        for cx in range(x0 // C, (x0 + w - 1) // C + 1):
            p = next(f'{f}/chunks/{cx}_{cy}.png' for f in ('out_ai_x6f', 'out_ai_x6') if os.path.exists(f'{f}/chunks/{cx}_{cy}.png'))
            a = np.asarray(Image.open(p).convert('RGB')); ax, ay, bx, by = max(x0, cx * C), max(y0, cy * C), min(x0 + w, cx * C + C), min(y0 + h, cy * C + C)
            out[ay - y0:by - y0, ax - x0:bx - x0] = a[ay - cy * C:by - cy * C, ax - cx * C:bx - cx * C]
    return out
def _grass():
    im = Image.fromarray(art(200950, 232770, 290, 170)); p = np.asarray(im).astype(np.float32); mean = np.median(p.reshape(-1, 3), 0)
    from PIL import ImageFilter
    d = p - np.asarray(im.filter(ImageFilter.GaussianBlur(10))).astype(np.float32); h, w = d.shape[:2]     # the tufts only: the patch's own shading stays out
    win = np.outer(np.clip(np.minimum(np.arange(h), h - 1 - np.arange(h)) / 24, 0, 1), np.clip(np.minimum(np.arange(w), w - 1 - np.arange(w)) / 24, 0, 1)).astype(np.float32)
    acc = np.zeros((P, P, 3), np.float32); wt = np.zeros((P, P), np.float32); r = np.random.default_rng(11)
    for _ in range(420):
        y, x = int(r.integers(P)), int(r.integers(P)); q, ww = d, win
        if r.random() < 0.5: q, ww = q[:, ::-1], ww[:, ::-1]
        if r.random() < 0.5: q, ww = q[::-1], ww[::-1]
        ys, xs = (np.arange(y, y + h) % P)[:, None], (np.arange(x, x + w) % P)[None, :]
        take = ww > wt[ys, xs]                                # the patch with the most weight wins: detail stays crisp, never averaged
        a = acc[ys, xs]; a[take] = q[take]; acc[ys, xs] = a; k = wt[ys, xs]; k[take] = ww[take]; wt[ys, xs] = k
    return np.clip(mean + acc * np.minimum(wt, 1)[..., None], 0, 255).astype(np.uint8), mean
GRASS, GRASS_MEAN = _grass()
GREY = np.median(art(203200, 234100, 300, 200).reshape(-1, 3), 0).astype(np.float32)
def grass(x0, y0, w, h, half=False):
    s = 2 if half else 1; ys, xs = (np.arange(y0, y0 + h) * s % P)[:, None], (np.arange(x0, x0 + w) * s % P)[None, :]
    if not half: return GRASS[ys, xs]
    g = GRASS.astype(np.float32); return ((g[ys, xs] + g[ys, (xs + 1) % P] + g[(ys + 1) % P, xs] + g[(ys + 1) % P, (xs + 1) % P]) / 4).astype(np.uint8)
def concrete(x0, y0, w, h, half=False, J=144):
    s = 2 if half else 1; y, x = np.mgrid[y0:y0 + h, x0:x0 + w]; y, x = y * s, x * s
    r = np.random.default_rng(7).random((64, 64)); stain = sum(np.sin(x * fx + y * fy + ph) for fx, fy, ph in ((0.0055, 0.0035, 1.0), (-0.003, 0.0065, 2.2), (0.0095, -0.002, 0.3))) / 3
    out = GREY[None, None, :] + (stain * 4)[..., None] + (r[y // 4 % 64, x // 4 % 64] - 0.5)[..., None] * 5
    out[((x - 2 * y) % (2 * J) < 3) | ((x + 2 * y) % (2 * J) < 3)] -= 16      # slab joints along the two ground axes
    return np.clip(out, 0, 255).astype(np.uint8)
if __name__ == '__main__':
    import sys
    Image.fromarray(np.concatenate([grass(0, 0, 1400, 900), concrete(0, 0, 700, 900)], 1)).save(sys.argv[1], quality=92); print(GRASS_MEAN, GREY)
