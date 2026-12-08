"""Before a publish: save the live copy of every tile that the new pyramids will replace. Reads only.
usage (repo root): python3 qa/expand/ship_backup.py OUT_DIR   ->  OUT_DIR/<live layer>_files/<level>/<x>_<y>.webp, and OUT_DIR/not_saved.txt"""
import os, sys, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
OUT = sys.argv[1]; PAIRS = (("chennai_x6t_files", "chennai_x6b_files"), ("chennai_ai_x6t_files", "chennai_ai_x6_files")); Q = f"?bk={int(time.time())}"   # a fresh address: the store's copy, not a cached one
jobs = [(live, lvl, f) for new, live in PAIRS for lvl in sorted(os.listdir(f"out/tiles/{new}")) if lvl.isdigit() for f in os.listdir(f"out/tiles/{new}/{lvl}") if f.endswith(".webp")]
def get(j):
    live, lvl, f = j; p = f"{OUT}/{live}/{lvl}/{f}"
    if os.path.exists(p): return "kept"
    os.makedirs(os.path.dirname(p), exist_ok=True)
    for _ in range(5):
        try:
            data = urllib.request.urlopen(urllib.request.Request(f"https://tiles.pixelchennai.com/tiles/{live}/{lvl}/{f}{Q}", headers={"User-Agent": "Mozilla/5.0 tile-backup"}), timeout=60).read()
            open(p + ".part", "wb").write(data); os.rename(p + ".part", p); return "ok"
        except urllib.error.HTTPError as e:
            if e.code == 404: return f"missing {live}/{lvl}/{f}"
        except Exception: time.sleep(1)
    return f"failed {live}/{lvl}/{f}"
with ThreadPoolExecutor(32) as ex: res = list(ex.map(get, jobs))
bad = [r for r in res if r.startswith(("missing", "failed"))]; open(f"{OUT}/not_saved.txt", "w").write("\n".join(bad))
print(len(jobs), "tiles;", sum(r in ("ok", "kept") for r in res), "saved;", sum(r.startswith("missing") for r in res), "not on the live host;", sum(r.startswith("failed") for r in res), "failed")
