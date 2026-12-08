"""The plain map for the expansion: the old render (out_x6m) everywhere, and the new render (out_x6t_raw) only around the added
land. The render scatters trees and vehicles from one random stream, so a render of wider data differs in small things all over
the city; this keeps every old chunk away from the added land byte for byte (a link), and keeps the old city's ground as painted.
usage (repo root): .venv/bin/python qa/expand/composite.py      writes out_x6t/chunks, out_x6t/meta.json, out_x6t/changed.txt
  new render shows:  outside the old city AND within 4.6 km of the added land   (soft edge, 20 px)"""
import json, os, sys, multiprocessing
import numpy as np, shapely
from PIL import Image, ImageDraw, ImageFilter
from shapely.geometry import shape, box
from pyproj import Transformer
sys.path.insert(0, '.'); import proj
OLD, NEW, OUT, C, PAD = os.environ.get('COMPOSITE_OLD', 'out_x6m'), 'out_x6t_raw', 'out_x6t', 4096, 96      # a later addition (Poonamallee): COMPOSITE_OLD=the plain map so far (out_x6t moved aside), EXPAND_OLD=the outline before it
meta = json.load(open(f'{NEW}/meta.json')); m0 = json.load(open(f'{OLD}/meta.json'))
assert meta['origin'] == m0['origin'] and meta['width'] == m0['width'] and 0 <= meta['height'] - m0['height'] < 64, 'the canvas moved'
meta = dict(m0, bbox=meta['bbox'])                 # the old canvas size stays (the new outline is a few px taller at the far south: off-map rows, dropped)
fw = Transformer.from_crs('EPSG:4326', 'EPSG:32644', always_xy=True)
utm = lambda g: shapely.transform(g, lambda c: np.column_stack(fw.transform(c[:, 0], c[:, 1])))
px = lambda g: shapely.transform(g, lambda c: np.column_stack(proj.en_to_px(meta, c[:, 0], c[:, 1])))
core0 = utm(shape(json.load(open(os.environ.get('EXPAND_OLD', 'data_x/region.geojson')))['geometry'])); core1 = utm(shape(json.load(open('data_x6t/region.geojson'))['geometry']))
ZONE = px(core1.difference(core0).buffer(4600).difference(core0))          # where the new render shows
def raster(g, cx, cy):
    w = C + 2 * PAD; b = box(cx * C - PAD, cy * C - PAD, cx * C + C + PAD, cy * C + C + PAD); g = g.intersection(b)
    im = Image.new('L', (w, w), 0); d = ImageDraw.Draw(im)
    for p in getattr(g, 'geoms', [g]):
        if p.geom_type != 'Polygon' or p.is_empty: continue
        d.polygon([(x - cx * C + PAD, y - cy * C + PAD) for x, y in p.exterior.coords], fill=255)
        for r in p.interiors: d.polygon([(x - cx * C + PAD, y - cy * C + PAD) for x, y in r.coords], fill=0)
    return im
def one(key):
    cx, cy = key; po, pn, out = (f'{d}/chunks/{cx}_{cy}.png' for d in (OLD, NEW, OUT))
    if os.path.lexists(out): os.remove(out)
    m = raster(ZONE, cx, cy) if ZONE.intersects(box(cx * C - PAD, cy * C - PAD, cx * C + C + PAD, cy * C + C + PAD)) else None
    if m is None or not m.getbbox() or not os.path.exists(pn):
        if os.path.exists(po): os.symlink(os.path.realpath(po), out)
        return None
    a = np.asarray(m.filter(ImageFilter.GaussianBlur(20)).crop((PAD, PAD, PAD + C, PAD + C)), np.float32)[..., None] / 255
    n = np.asarray(Image.open(pn).convert('RGB'), np.float32)
    o = np.asarray(Image.open(po).convert('RGB'), np.float32) if os.path.exists(po) else n
    Image.fromarray((o + (n - o) * a + 0.5).astype(np.uint8)).save(out, compress_level=3)
    return f'{cx}_{cy}'
if __name__ == '__main__':
    os.makedirs(f'{OUT}/chunks', exist_ok=True)
    keys = sorted({tuple(map(int, f[:-4].split('_'))) for d in (OLD, NEW) for f in os.listdir(f'{d}/chunks') if f.endswith('.png')})
    with multiprocessing.Pool(10) as pool: done = [k for k in pool.map(one, keys, chunksize=8) if k]
    before = open(f'{OLD}/changed.txt').read().split() if os.path.exists(f'{OLD}/changed.txt') else []      # an earlier expansion's chunks stay on the list
    json.dump(meta, open(f'{OUT}/meta.json', 'w')); open(f'{OUT}/changed.txt', 'w').write('\n'.join(sorted(set(done) | set(before))) + '\n'); open(f'{OUT}/changed_now.txt', 'w').write('\n'.join(done) + '\n')
    print(f'{len(keys)} chunks: {len(done)} carry the new render, the rest are links to {OLD}')
