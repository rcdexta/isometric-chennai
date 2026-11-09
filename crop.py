"""Crop a full-res window around a lon/lat. usage: uv run python crop.py OUTDIR LON LAT NAME [W H]"""
import json, sys
from PIL import Image
from pyproj import Transformer
od, lon, lat, name = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
cw, ch = (int(sys.argv[5]), int(sys.argv[6])) if len(sys.argv) > 6 else (1600, 1000)
m = json.load(open(f'{od}/meta.json')); S = m['scale']; ox, oy = m['origin']; C = m['chunk']
e, n = Transformer.from_crs("EPSG:4326", "EPSG:32644", always_xy=True).transform(lon, lat)
x, y = (e - n) * S - ox, (e + n) * 0.5 * S - oy
x0, y0 = int(x - cw / 2), int(y - ch / 2)
out = Image.new('RGB', (cw, ch), (217, 210, 194))
for cx in range(max(0, x0 // C), (x0 + cw) // C + 1):
    for cy in range(max(0, y0 // C), (y0 + ch) // C + 1):
        try: out.paste(Image.open(f'{od}/chunks/{cx}_{cy}.png'), (cx * C - x0, cy * C - y0))
        except FileNotFoundError: pass
out.save(f'{od}/crop_{name}.png'); print(f'{od}/crop_{name}.png')
