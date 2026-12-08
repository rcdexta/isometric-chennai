"""Before a publish: the squares the live repair worker has repainted stay as they are on the live map. Every new art tile
that touches such a square takes the square's pixels from the live tile it will replace. Run it with the worker paused.
usage (repo root): python3 qa/expand/keep_repairs.py [KEEP_DIR [LIVE_DIR]]     KEEP_DIR gets the new tiles as they were before this;
LIVE_DIR is a saved copy of the live tiles, to read in place of the live host. Tiles keep their transparency: a first version of
this script saved them as RGB, and the map's soft edge turned solid black at whole-map zoom (22 Nov 2026)."""
import io, json, os, sys, time, shutil, urllib.request
from PIL import Image
NEW, LIVE, TOP, T = "out/tiles/chennai_ai_x6t_files", "https://tiles.pixelchennai.com/tiles/chennai_ai_x6_files", 20, 512
KEEP = sys.argv[1] if len(sys.argv) > 1 else "launch/ship_1122/before_repairs"; SAVED = sys.argv[2] if len(sys.argv) > 2 else None; Q = f"?kr={int(time.time())}"
get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 tile-publish"}), timeout=60).read()
rows = [r for r in json.loads(get(f"https://pixelchennai.com/api/repairs{Q}")) if r["status"] == "redrawn"]
work = {}                                                   # (level, x, y) -> boxes of the tile to keep, in the tile's own pixels
for r in rows:
    for L in range(0, TOP + 1):
        f = 2 ** (TOP - L); s = T * f
        for x in range(r["x0"] // s, (r["x1"] - 1) // s + 1):
            for y in range(r["y0"] // s, (r["y1"] - 1) // s + 1):
                if not os.path.exists(f"{NEW}/{L}/{x}_{y}.webp"): continue
                b = (max(0, r["x0"] // f - x * T), max(0, r["y0"] // f - y * T), min(T, -(-r["x1"] // f) - x * T), min(T, -(-r["y1"] // f) - y * T))
                if b[2] - b[0] >= 2 and b[3] - b[1] >= 2: work.setdefault((L, x, y), []).append(b)
done = 0
for (L, x, y), boxes in sorted(work.items()):
    p = f"{NEW}/{L}/{x}_{y}.webp"; k = f"{KEEP}/{L}/{x}_{y}.webp"
    if not os.path.exists(k): os.makedirs(os.path.dirname(k), exist_ok=True); shutil.copy2(p, k)
    mine = Image.open(k).convert("RGBA"); live = Image.open(f"{SAVED}/{L}/{x}_{y}.webp" if SAVED else io.BytesIO(get(f"{LIVE}/{L}/{x}_{y}.webp{Q}"))).convert("RGBA")   # from the kept copy: a second run gives the same tile
    if live.size != mine.size: print("size differs, left alone:", p); continue
    for b in boxes: mine.paste(live.crop(b), b[:2])
    mine.save(p, "WEBP", quality=86, method=4); done += 1
print(f"{len(rows)} repaired squares on the live map; {done} new tiles took a square from the live tile; their earlier copies are in {KEEP}")
