"""Rebuild the plain layer's parent tiles with the page's charcoal where a child tile is missing. cut.py filled such places
with cream (the render's paper colour), which showed as cream rectangles around the city at whole-map zoom (22 Nov 2026).
A child comes from the new pyramid, else from the live host, else it is charcoal. Writes only tiles that change.
usage (repo root): python3 qa/expand/reparent.py   ->  launch/ship_1122/reparent_changed.txt"""
import io, math, os, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
N, HOST, W, H, T, TOP, BG = "out/tiles/chennai_x6t_files", "https://tiles.pixelchennai.com/tiles/chennai_x6b_files", 310851, 219672, 512, 19, (0x20, 0x1e, 0x1c)
CACHE = "launch/ship_1122/reparent_live"; Q = f"?rp={int(time.time())}"
def dims(level): f = 2 ** (TOP - level); return math.ceil(W / f), math.ceil(H / f)
def live(level, x, y):
    p = f"{CACHE}/{level}/{x}_{y}.webp"
    if os.path.exists(p): return Image.open(p) if os.path.getsize(p) else None
    os.makedirs(os.path.dirname(p), exist_ok=True)
    for i in range(5):
        try:
            data = urllib.request.urlopen(urllib.request.Request(f"{HOST}/{level}/{x}_{y}.webp{Q}", headers={"User-Agent": "Mozilla/5.0 tile-publish"}), timeout=30).read()
            open(p, "wb").write(data); return Image.open(io.BytesIO(data))
        except urllib.error.HTTPError as e:
            if e.code == 404: open(p, "wb").close(); return None
        except Exception: time.sleep(1 + i)
    raise RuntimeError(f"could not read live tile {level}/{x}_{y}")
def one(a):
    level, x, y = a; lw, lh = dims(level); tw, th = min(T, lw - x * T), min(T, lh - y * T); big = Image.new("RGB", (tw * 2, th * 2), BG); gap = 0
    for dx in (0, 1):
        for dy in (0, 1):
            cw, ch = dims(level + 1)
            if (x * 2 + dx) * T >= cw or (y * 2 + dy) * T >= ch: continue                    # beyond the picture's edge: no such child
            p = f"{N}/{level + 1}/{x * 2 + dx}_{y * 2 + dy}.webp"; im = Image.open(p) if os.path.exists(p) else live(level + 1, x * 2 + dx, y * 2 + dy)
            if im is None: gap += 1
            else: big.paste(im.convert("RGB"), (dx * T, dy * T))
    buf = io.BytesIO(); big.resize((tw, th), Image.BOX).save(buf, "WEBP", quality=86, method=4); p = f"{N}/{level}/{x}_{y}.webp"
    if open(p, "rb").read() == buf.getvalue(): return None
    open(p, "wb").write(buf.getvalue()); return f"{level}/{x}_{y}.webp", gap
if __name__ == "__main__":
    changed = []
    for level in range(TOP - 1, -1, -1):
        todo = [(level, *map(int, f[:-5].split("_"))) for f in os.listdir(f"{N}/{level}") if f.endswith(".webp")]
        with ThreadPoolExecutor(12) as ex: got = [g for g in ex.map(one, todo) if g]
        changed += got; print(f"level {level}: {len(todo)} tiles, {len(got)} rewritten, {sum(1 for g in got if g[1])} of them had a missing child", flush=True)
    open("launch/ship_1122/reparent_changed.txt", "w").write("\n".join(g[0] for g in changed)); print(len(changed), "plain tiles rewritten")
