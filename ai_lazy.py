"""Placeholder detector that ignores tone shifts: per 16 px block, a block is a surviving placeholder if its
structure correlates strongly with the procedural render, or if the render was flat there and it is still flat."""
import numpy as np
from PIL import Image

OFF = np.array([207, 201, 188])

def lazy_map(base, out, block=16):
    """base: 1024 px procedural crop; out: AI/stitched art of the same area (any size). Returns (lazy bool grid, live grid)."""
    n = base.size[0] // block
    b = np.asarray(base.convert('RGB')).astype(np.float32)
    o = np.asarray(out.convert('RGB').resize(base.size, Image.BOX)).astype(np.float32)
    live = (np.abs(b - OFF).sum(-1) > 8).reshape(n, block, n, block).mean((1, 3)) > 0.5
    bl = b.mean(-1).reshape(n, block, n, block).transpose(0, 2, 1, 3).reshape(n, n, -1)
    ol = o.mean(-1).reshape(n, block, n, block).transpose(0, 2, 1, 3).reshape(n, n, -1)
    bc, oc = bl - bl.mean(-1, keepdims=True), ol - ol.mean(-1, keepdims=True)
    bs, os_ = np.sqrt((bc ** 2).mean(-1)), np.sqrt((oc ** 2).mean(-1))
    corr = (bc * oc).mean(-1) / np.maximum(bs * os_, 1e-3)
    lazy = ((bs > 6) & (corr > 0.82)) | ((bs <= 6) & (os_ < 4.5))
    return lazy & live, live

def lazy_share(base, out, region=None):
    lz, lv = lazy_map(base, out)
    if region is not None: lz, lv = lz & region, lv & region
    return float(lz.sum() / lv.sum()) if lv.sum() > 0.05 * lv.size else 0.0
