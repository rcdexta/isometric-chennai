"""The ride ideas prototype as one HTML file (rc, 22 Nov 2026: "a html prototype of the ride ideas").
usage (repo root): .venv/bin/python qa/flyover/ride_ideas_build.py     writes launch/ride_ideas/ride_ideas.html
It fills qa/flyover/ride_ideas.html with the trains' core of web-app/web/public/metro.js (as it is), metro_x6.json, the places
of viewer_x6.json, and one overview picture of the map: pyramid level 13 of both layers, local tiles first (out/tiles), then the
live tiles (a plain GET of the public tile host, cached in launch/ride_ideas/tiles)."""
import os, io, math, json, base64, urllib.request
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); PUB = f'{ROOT}/web-app/web/public'; OUT = f'{ROOT}/launch/ride_ideas'
L, W, H = 13, 621702, 439344; s = 2 ** (20 - L); w, h = math.ceil(W / s), math.ceil(H / s)
CFG = dict(plain=('chennai_x6t_files', 'chennai_x6b_files'), ai=('chennai_ai_x6t_files', 'chennai_ai_x6_files'))
def tile(layer, x, y):
    loc, live = CFG[layer]; p = f'{ROOT}/out/tiles/{loc}/{L}/{x}_{y}.webp'; c = f'{OUT}/tiles/{layer}/{x}_{y}.webp'
    if os.path.exists(p): return Image.open(p).convert('RGBA')
    if not os.path.exists(c):
        os.makedirs(os.path.dirname(c), exist_ok=True)
        try:
            with urllib.request.urlopen(urllib.request.Request(f'https://tiles.pixelchennai.com/tiles/{live}/{L}/{x}_{y}.webp?v=x6m', headers={'User-Agent': 'Mozilla/5.0 tile-preview'}), timeout=30) as r: open(c, 'wb').write(r.read())
        except Exception: open(c, 'wb').write(b'')
    return Image.open(c).convert('RGBA') if os.path.getsize(c) else None
pic = Image.new('RGBA', (w, h), (0x20, 0x1e, 0x1c, 255))
for layer in ('plain', 'ai'):
    for x in range(math.ceil(w / 512)):
        for y in range(math.ceil(h / 512)):
            t = tile(layer, x, y)
            if t is None: continue
            cols = t.convert('RGB').resize((64, 64), Image.NEAREST).getcolors(4096); top = max(c for c, _ in cols) / 4096
            if top < 0.6: pic.alpha_composite(t, (x * 512, y * 512))      # a tile that is mostly one flat colour lies off the map: left dark
buf = io.BytesIO(); pic.convert('RGB').save(buf, 'WEBP', quality=64, method=5)
js = open(f'{PUB}/metro.js', encoding='utf-8').read(); core = js[js.index('// metro core: from here'):js.index('// metro core: end')]
metro = json.load(open(f'{PUB}/metro_x6.json', encoding='utf-8'))
places = [{k: p.get(k, '') for k in ('name', 'ta', 'area', 'x', 'y')} for p in json.load(open(f'{PUB}/viewer_x6.json', encoding='utf-8'))['places']]
page = open(f'{ROOT}/qa/flyover/ride_ideas.html', encoding='utf-8').read()
for a, b in (('/*CORE*/', core), ('/*METRO*/', json.dumps(metro, ensure_ascii=False, separators=(',', ':'))), ('/*PLACES*/', json.dumps(places, ensure_ascii=False, separators=(',', ':'))),
             ('/*MAP*/', 'data:image/webp;base64,' + base64.b64encode(buf.getvalue()).decode()), ('/*MAPW*/', str(w)), ('/*MAPH*/', str(h))):
    assert page.count(a) == 1, a; page = page.replace(a, b)
os.makedirs(OUT, exist_ok=True); open(f'{OUT}/ride_ideas.html', 'w', encoding='utf-8').write(page)
print(f'{OUT}/ride_ideas.html: {len(page.encode()) / 1e6:.2f} MB (the map {len(buf.getvalue()) / 1e6:.2f} MB, {w} x {h})')
