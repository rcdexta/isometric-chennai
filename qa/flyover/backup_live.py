"""Before a publish: save the live copy of every tile that the new pyramids will replace.
usage: backup_live.py OUT_DIR   ->  OUT_DIR/<layer>_files/<level>/<x>_<y>.webp, and a list of names the live host does not have"""
import os, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
OUT = sys.argv[1]; jobs = []
for new, live in (("chennai_ai_x6f_files", "chennai_ai_x6_files"), ("chennai_x6f_files", "chennai_x6b_files")):
    for lvl in sorted(os.listdir(f"out/tiles/{new}")):
        if not lvl.isdigit(): continue
        for f in os.listdir(f"out/tiles/{new}/{lvl}"): jobs.append((live, lvl, f))
def get(j):
    live, lvl, f = j; p = f"{OUT}/{live}/{lvl}/{f}"
    if os.path.exists(p): return "kept"
    os.makedirs(os.path.dirname(p), exist_ok=True)
    for _ in range(4):
        try:
            data = urllib.request.urlopen(urllib.request.Request(f"https://tiles.pixelchennai.com/tiles/{live}/{lvl}/{f}", headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read()
            open(p + ".part", "wb").write(data); os.rename(p + ".part", p); return "ok"
        except urllib.error.HTTPError as e:
            if e.code == 404: return "missing " + f"{live}/{lvl}/{f}"
        except Exception: pass
    return "failed " + f"{live}/{lvl}/{f}"
with ThreadPoolExecutor(24) as ex: res = list(ex.map(get, jobs))
bad = [r for r in res if r.startswith(("missing", "failed"))]; open(f"{OUT}/not_saved.txt", "w").write("\n".join(bad))
print(len(jobs), "tiles;", sum(r in ("ok", "kept") for r in res), "saved;", sum(r.startswith("missing") for r in res), "not on the live host;", sum(r.startswith("failed") for r in res), "failed")
