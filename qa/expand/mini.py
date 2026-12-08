"""Expansion: the app's small data that follows the city's shape, rebuilt for the new outline from the tiles that will be live.
usage (repo root): .venv/bin/python qa/expand/mini.py     (after qa/expand/cut.py ai)
  web-app/web/public/minimap_x6.webp + 'mini' in viewer_x6.json   the corner locator (viewer_data.minimap, new outline)
  web-app/web/public/cover_x6.json                                where the art is solid (qa/cover_mask.py, level 11)
Art tiles come from out/tiles/chennai_ai_x6t_files where one was cut, else from the live tiles host. Old copies: launch/expand/before/."""
import io, json, math, os, sys, urllib.request
import numpy as np, pyproj
from PIL import Image, ImageFilter
from shapely import contains_xy
from shapely.geometry import shape
from shapely.ops import transform
sys.path.insert(0, '.'); from proj import affine, en_to_px
W, H, T, LMAX = 621702, 439344, 512, 20
LOCAL, HOST, PUB = 'out/tiles/chennai_ai_x6t_files', 'https://tiles.pixelchennai.com/tiles/chennai_ai_x6_files', 'web-app/web/public'
def level(L):
    f = 2 ** (LMAX - L); w, h = math.ceil(W / f), math.ceil(H / f); im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    for i in range(math.ceil(w / T)):
        for j in range(math.ceil(h / T)):
            p = f'{LOCAL}/{L}/{i}_{j}.webp'
            try: t = Image.open(p) if os.path.exists(p) else Image.open(io.BytesIO(urllib.request.urlopen(urllib.request.Request(f'{HOST}/{L}/{i}_{j}.webp?v=x6m', headers={'User-Agent': 'Mozilla/5.0'}), timeout=40).read()))
            except Exception as e: print('no tile', L, i, j, e); continue
            im.paste(t.convert('RGBA'), (i * T, j * T))
    return im
# cover: one cell per 512 art px, solid spans per row, two cells in from the true edge (qa/cover_mask.py)
a = np.asarray(level(11))[..., 3]; f = 2 ** (LMAX - 11)
solid = Image.fromarray(((a >= 250) * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(5)); m = np.asarray(solid) > 0; rows = []
for y in range(m.shape[0]):
    d = np.diff(np.concatenate(([0], m[y].astype(np.int8), [0]))); rows.append([int(v) for pair in zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)) for v in pair])
old = json.load(open(f'{PUB}/cover_x6.json')); json.dump({'px': f, 'aw': W, 'w': m.shape[1], 'h': m.shape[0], 'rows': rows}, open(f'{PUB}/cover_x6.json', 'w'), separators=(',', ':'))
print('cover: solid cells', int(m.sum()), 'was', sum(b - a_ for r in old['rows'] for a_, b in zip(r[::2], r[1::2])))
# minimap (viewer_data.minimap with the new outline; the art from pyramid level 13)
META = json.load(open('out_x6t/meta.json')); AIM = dict(META, scale=META['scale'] * 2, origin=[v * 2 for v in META['origin']])
fwd = pyproj.Transformer.from_crs(4326, 32644, always_xy=True); Hm, k, pad = 600, 3, 1500
R = transform(fwd.transform, shape(json.load(open('data_x6t/region.geojson'))['geometry']))
e0, n0, e1, n1 = R.bounds; e0, n0, e1, n1 = e0 - pad, n0 - pad, e1 + pad, n1 + pad
w = max(e1 - e0, (n1 - n0) / 2.4); c = (e0 + e1) / 2; e0, e1 = c - w / 2, c + w / 2
Wm = round(Hm * (e1 - e0) / (n1 - n0))
E, N = np.meshgrid(e0 + (np.arange(Wm * k) + 0.5) / (Wm * k) * (e1 - e0), n1 - (np.arange(Hm * k) + 0.5) / (Hm * k) * (n1 - n0))
pv = np.asarray(level(13)); ax, ay = en_to_px(AIM, E, N)
px = np.clip(ax * pv.shape[1] / W, 0, pv.shape[1] - 1).astype(int); py = np.clip(ay * pv.shape[0] / H, 0, pv.shape[0] - 1).astype(int)
art = pv[py, px, :3].astype(np.float32); inside = contains_xy(R, E, N) & (pv[py, px, 3] > 200)
coast = [fwd.transform(q['lon'], q['lat']) for el in json.load(open('data_x/landuse.json'))['elements']
         if el['type'] == 'way' and el.get('tags', {}).get('natural') == 'coastline' for q in el.get('geometry', []) if 79.9 < q['lon'] < 80.6 and 12.3 < q['lat'] < 13.6]
ce, cn = np.array(coast).T; row = ((n1 - cn) / (n1 - n0) * Hm * k).astype(int); ok = (row >= 0) & (row < Hm * k)
best = np.full(Hm * k, -1e12); np.maximum.at(best, row[ok], ce[ok]); have = best > -1e12
edge = np.interp(np.arange(Hm * k), np.flatnonzero(have), best[have]); sea = E > edge[:, None]
blue = np.median(art[inside & sea & (art[..., 2] > art[..., 0] + 20)], 0)
out = np.empty_like(art); out[:] = (46, 43, 39); out[sea] = blue * 0.5 + 16; land = inside & ~sea; out[land] = art[land]
Image.fromarray(out.reshape(Hm, k, Wm, k, 3).mean((1, 3)).round().astype(np.uint8)).save(f'{PUB}/minimap_x6.webp', 'WEBP', quality=86, method=6)
v = json.load(open(f'{PUB}/viewer_x6.json')); was = dict(v['mini'])
v['mini'] = dict(img='minimap_x6.webp?v=2', w=Wm, h=Hm, e=[round(e0), round(e1)], n=[round(n0), round(n1)], A=affine(META))
json.dump(v, open(f'{PUB}/viewer_x6.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print('minimap', Wm, 'x', Hm, 'frame e', v['mini']['e'], 'n', v['mini']['n'], '| was', was['w'], 'x', was['h'], was['e'], was['n'], '| A same:', was['A'] == v['mini']['A'])
