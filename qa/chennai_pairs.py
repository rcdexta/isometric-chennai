"""Training pairs for a Chennai style LoRA: the plain drawing and the finished art of the same 1024 px window, both at
4 px per meter, taken from the live tile layers. Windows lie wholly inside the painted city and cover a spread of
ground: dense city, coast and beach, open ground, green, water, and the named places.
usage: .venv/bin/python qa/chennai_pairs.py OUT_DIR [N_RANDOM]   ->  OUT_DIR/{input,target}/NNN_<kind>.png, pairs.json, sheet_*.jpg"""
import io, json, math, os, random, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ai_checks import is_water, is_sand, is_grass

OUT = Path(sys.argv[1]); N = int(sys.argv[2]) if len(sys.argv) > 2 else 64
PUB = Path("/Users/rc/agc-apps/pixel-chennai-rc/web/public")
C = json.load(open(PUB / "cover_x6.json")); V = json.load(open(PUB / "viewer_x6.json"))
T, W = 512, 1024                       # tile size; window side in plain px (= AI level-19 px)
CELL = C["px"] // 2                    # one cover cell in plain px (256)
def solid(cx, cy):
    r = C["rows"][cy] if 0 <= cy < C["h"] else []
    return any(r[i] <= cx < r[i + 1] for i in range(0, len(r), 2))
def inside(x0, y0):                    # the whole window, plus one cell of margin, on solid art
    return all(solid(cx, cy) for cx in range(x0 // CELL - 1, (x0 + W) // CELL + 2) for cy in range(y0 // CELL - 1, (y0 + W) // CELL + 2))
def fetch(layer, level, x0, y0, w):
    out = Image.new("RGB", (w, w), (32, 30, 28))
    keys = [(i, j) for i in range(x0 // T, (x0 + w - 1) // T + 1) for j in range(y0 // T, (y0 + w - 1) // T + 1)]
    def get(k):
        u = f"https://tiles.pixelchennai.com/tiles/{layer}_files/{level}/{k[0]}_{k[1]}.webp"
        for _ in range(3):
            try: return k, Image.open(io.BytesIO(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read())).convert("RGBA")
            except Exception: pass
        return k, None
    with ThreadPoolExecutor(8) as ex:
        for (i, j), im in ex.map(get, keys):
            if im: out.paste(im, (i * T - x0, j * T - y0), im)
    return out
def kind(plain):
    a = np.asarray(plain.resize((128, 128), Image.BOX)).astype(int)
    water, sand, green = is_water(a).mean(), is_sand(a).mean(), is_grass(a).mean()
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    ground = ((np.abs(a - np.array([219, 213, 199])).sum(-1) < 30)).mean()      # bare open ground in the drawing
    if water > 0.2: return "water" if sand < 0.08 else "coast"
    if sand > 0.15: return "beach"
    if green > 0.3: return "green"
    if ground > 0.35: return "open"
    return "city"

rng = random.Random(int(os.environ.get("SEED", "17")) if "os" in dir() else 17)
cands = []
places = [(p["slug"], int(p["x"]) - W // 2, int(p["y"]) - W // 2) for p in V["places"]]
for slug, x0, y0 in places:
    if inside(x0, y0): cands.append(("place-" + slug, x0, y0))
tries = 0
while len(cands) < len(places) + N * 6 and tries < 20000:
    tries += 1
    cy = rng.randrange(C["h"]); r = C["rows"][cy]
    if not r: continue
    k = rng.randrange(0, len(r), 2); cx = rng.randrange(r[k], r[k + 1])
    x0, y0 = cx * CELL, cy * CELL
    if inside(x0, y0): cands.append(("rand", x0, y0))
print(len(cands), "candidates")
# classify the random candidates from a cheap low-resolution look (plain layer, level 16 = 1/8)
def classify(c):
    name, x0, y0 = c
    lo = fetch("chennai_x6b", 16, x0 // 8, y0 // 8, W // 8)
    return c, kind(lo.resize((W, W)))
with ThreadPoolExecutor(6) as ex:
    labelled = list(ex.map(classify, [c for c in cands if c[0] == "rand"]))
import os
want = json.loads(os.environ["WANT"]) if os.environ.get("WANT") else {"city": int(N * 0.4), "coast": int(N * 0.15), "beach": int(N * 0.1), "open": int(N * 0.15), "green": int(N * 0.1), "water": int(N * 0.1)}
START = int(os.environ.get("START", "0")); NO_PLACES = bool(os.environ.get("NO_PLACES"))
picked = []
used = [tuple(m["plain_px"][:2]) for m in json.load(open(OUT / "pairs.json"))] if (OUT / "pairs.json").exists() else []
def far(x0, y0): return all(abs(x0 - a) >= W or abs(y0 - b) >= W for a, b in used)
for slug, x0, y0 in ([] if NO_PLACES else [c for c in cands if c[0] != "rand"]):
    if far(x0, y0): picked.append((slug, x0, y0)); used.append((x0, y0))
for (name, x0, y0), k in labelled:
    if want.get(k, 0) > 0 and far(x0, y0):
        picked.append((k, x0, y0)); used.append((x0, y0)); want[k] -= 1
print("picked", len(picked), "| short by kind:", {k: v for k, v in want.items() if v})
(OUT / "input").mkdir(parents=True, exist_ok=True); (OUT / "target").mkdir(parents=True, exist_ok=True)
meta = []
def build(item):
    n, (k, x0, y0) = item
    plain, art = fetch("chennai_x6b", 19, x0, y0, W), fetch("chennai_ai_x6", 19, x0, y0, W)
    name = f"{n:03d}_{k}"
    plain.save(OUT / "input" / f"{name}.png"); art.save(OUT / "target" / f"{name}.png")
    return {"name": name, "kind": k, "plain_px": [x0, y0, W], "ai_px": [2 * x0, 2 * y0, 2 * W]}
with ThreadPoolExecutor(4) as ex:
    meta = list(ex.map(build, enumerate(picked, START)))
if START and (OUT / "pairs.json").exists(): meta = json.load(open(OUT / "pairs.json")) + meta
json.dump(meta, open(OUT / "pairs.json", "w"), indent=1)
# contact sheets: input over target, 8 pairs a sheet, for a look by eye
for s in range(0 if not START else len(meta) - len(picked), len(meta), 8):
    sheet = Image.new("RGB", (8 * 260, 2 * 260 + 30), "white"); d = ImageDraw.Draw(sheet)
    for j, m in enumerate(meta[s:s + 8]):
        sheet.paste(Image.open(OUT / "input" / f"{m['name']}.png").resize((256, 256)), (j * 260, 26))
        sheet.paste(Image.open(OUT / "target" / f"{m['name']}.png").resize((256, 256)), (j * 260, 286))
        d.text((j * 260 + 2, 6), m["name"][:36], fill=(0, 0, 0))
    sheet.save(OUT / f"sheet_{s // 8 + 1:02d}.jpg", quality=82)
print("done", len(meta))
