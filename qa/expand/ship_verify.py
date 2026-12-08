"""After a publish: does the live host give the new tiles? Compares a sample, byte for byte, through a fresh address.
usage (repo root): python3 qa/expand/ship_verify.py [N]"""
import os, sys, time, random, urllib.request
from concurrent.futures import ThreadPoolExecutor
N = int(sys.argv[1]) if len(sys.argv) > 1 else 1500; Q = f"?sv={int(time.time())}"; jobs = []
for new, live in (("chennai_x6t_files", "chennai_x6b_files"), ("chennai_ai_x6t_files", "chennai_ai_x6_files")):
    for lvl in os.listdir(f"out/tiles/{new}"):
        if lvl.isdigit(): jobs += [(new, live, lvl, f) for f in os.listdir(f"out/tiles/{new}/{lvl}") if f.endswith(".webp")]
random.seed(7); low = [j for j in jobs if int(j[2]) <= 13]; pick = low + random.sample(jobs, min(N, len(jobs)))
def one(j):
    new, live, lvl, f = j
    try: return urllib.request.urlopen(urllib.request.Request(f"https://tiles.pixelchennai.com/tiles/{live}/{lvl}/{f}{Q}", headers={"User-Agent": "Mozilla/5.0 tile-publish"}), timeout=60).read() == open(f"out/tiles/{new}/{lvl}/{f}", "rb").read()
    except Exception as e: return str(e)
with ThreadPoolExecutor(24) as ex: res = list(ex.map(one, pick))
print(len(pick), "tiles checked;", sum(r is True for r in res), "the same as the new tile;", sum(r is False for r in res), "differ;", sum(isinstance(r, str) for r in res), "not read")
for j, r in zip(pick, res):
    if r is not True: print(" ", j[1], j[2], j[3], r)
