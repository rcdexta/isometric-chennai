"""Move art the live map no longer uses to the private R2 bucket pixelchennai-archive. Uploads with the Cloudflare CLI
(the store keys in .env reach only the public tile bucket), checks each object's MD5 against the file, and keeps a log, so
a second run takes up where the first stopped. It deletes nothing: `delete` does, and only files the log says are stored.
usage (repo root): python3 qa/archive_r2.py list | upload [WORKERS] | status | delete
ARCHIVE_BATCH=1203 picks the second move (3 Dec 2026, rc: the chosen paintings and the painter's inputs); the first (1122) is the default."""
import re
import os, sys, json, hashlib, subprocess, time, threading
from concurrent.futures import ThreadPoolExecutor
BUCKET, BATCH = "pixelchennai-archive", os.environ.get("ARCHIVE_BATCH", "1122")
DAY, DIR = {"1122": ("2026-11-22", "launch/ship_1122/archive"), "1203": ("2026-12-03", "launch/archive_1203")}[BATCH]
MAN, LOG = f"{DIR}/manifest.json", f"{DIR}/stored.log"
CENTRAL = re.compile(r"^135_9[89][_.]")              # Chennai Central: its decision is open, so every try and input of it stays on disk
def manifest_1203():
    """the chosen paintings, the painter's inputs and its result sheets; links between the runs' inputs go in links.json"""
    out, links = [], {}
    for g, dirs in (("raw_chosen", ("ai_run_x6m/outs", "ai_run_x6f/outs", "ai_run_x6/outs")),
                    ("inputs", ("ai_run_x6m/inputs", "ai_run_x6f/inputs", "ai_run_x6/inputs", "ai_run_x6m/results"))):
        for d in dirs:
            for root, _, files in os.walk(d):
                for f in sorted(files):
                    p = f"{root}/{f}"
                    if f == ".DS_Store" or CENTRAL.match(f): continue
                    if os.path.islink(p): links[p] = os.readlink(p)
                    else: out.append((p, f"{DAY}/{g}/{p}"))
    json.dump(links, open(f"{DIR}/links.json", "w"), indent=0)
    notes = [(p, f"{DAY}/notes/{p}") for p in ("ai_run_x6m/state.json", "ai_run_x6f/state.json", "ai_run_x6/state.json", f"{DIR}/links.json") if os.path.exists(p)]
    return [dict(path=p, key=k, size=os.path.getsize(p), keep=(p, k) in notes) for p, k in out + notes]
def manifest():
    if BATCH == "1203": return manifest_1203()
    need = set(json.load(open("launch/ship_1122/raw_needed.json"))); out = []
    for d in ("ai_run_x6m/outs", "ai_run_x6f/outs", "ai_run_x6/outs"):          # raw paintings no tile uses
        for f in sorted(os.listdir(d)):
            p = f"{d}/{f}"
            if os.path.isfile(p) and not os.path.islink(p) and os.path.realpath(p) not in need: out.append((p, f"{DAY}/raw_unused/{p}"))
    used = {os.path.realpath(f"ai_x6t_view/chunks/{f}") for f in os.listdir("ai_x6t_view/chunks")}
    for d in ("out_ai_x6", "out_ai_x6f", "out_ai_x6m", "out_ai_x6t"):           # master chunks the current view does not link to
        for f in sorted(os.listdir(f"{d}/chunks")):
            p = f"{d}/chunks/{f}"
            if not os.path.islink(p) and os.path.realpath(p) not in used: out.append((p, f"{DAY}/master_replaced/{p}"))
    for root, _, files in os.walk("out_ai"):                                    # the first, smaller map
        for f in sorted(files):
            if f != ".DS_Store": out.append((f"{root}/{f}", f"{DAY}/first_map/{root}/{f}"))
    notes = [(p, f"{DAY}/notes/{p}") for p in ("ai_run_x6m/state.json", "ai_run_x6f/state.json", "ai_run_x6/state.json", "out_ai_x6/meta.json") if os.path.exists(p)]
    return [dict(path=p, key=k, size=os.path.getsize(p), keep=(p, k) in notes) for p, k in out + notes]
def stored(): return {l.split("\t")[0]: l.rstrip("\n").split("\t")[1] for l in open(LOG)} if os.path.exists(LOG) else {}
def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()
if __name__ == "__main__":
    os.makedirs(DIR, exist_ok=True); cmd = sys.argv[1]
    if cmd == "list":
        m = manifest(); json.dump(m, open(MAN, "w")); by = {}
        for e in m: g = e["key"].split("/")[1]; by[g] = (by.get(g, (0, 0))[0] + 1, by.get(g, (0, 0))[1] + e["size"])
        for g, (n, s) in by.items(): print(f"{g:16s} {n:6d} files {s / 1e9:6.1f} GB")
        print("largest file: %.0f MB" % (max(e["size"] for e in m) / 1e6))
    elif cmd == "upload":
        m = json.load(open(MAN)); have = stored(); todo = [e for e in m if e["path"] not in have]; lock = threading.Lock(); t0 = time.time(); sent = [0, 0]
        def one(e):
            want = md5(e["path"])
            for i in range(6):
                r = subprocess.run(["cf", "r2", "objects", "put", e["key"], "--bucket-name", BUCKET, "--file", e["path"], "--content-type", "application/octet-stream"], capture_output=True, text=True)
                try:
                    j = json.loads(r.stdout[r.stdout.index("{"):])
                    if j.get("etag") == want and int(j.get("size", -1)) == e["size"]:
                        with lock:
                            open(LOG, "a").write(f"{e['path']}\t{want}\t{e['size']}\n"); sent[0] += 1; sent[1] += e["size"]
                            if sent[0] % 50 == 0: open(f"{DIR}/progress.txt", "w").write(f"{sent[0]} of {len(todo)} files, {sent[1] / 1e9:.1f} GB in {(time.time() - t0) / 60:.0f} min, {sent[1] / 1e6 / (time.time() - t0):.1f} MB/s\n")
                        return None
                except Exception: pass
                time.sleep(3 + 5 * i)
            return e["path"] + " :: " + (r.stderr or r.stdout)[-200:].replace("\n", " ")
        with ThreadPoolExecutor(int(sys.argv[2]) if len(sys.argv) > 2 else 6) as ex: bad = [b for b in ex.map(one, todo) if b]
        open(f"{DIR}/failed.txt", "w").write("\n".join(bad)); print(f"{len(todo) - len(bad)} stored, {len(bad)} failed, {(time.time() - t0) / 60:.0f} min")
    elif cmd == "status":
        m = json.load(open(MAN)); have = stored(); print(f"{sum(e['path'] in have for e in m)} of {len(m)} files stored; {sum(e['size'] for e in m if e['path'] in have) / 1e9:.1f} of {sum(e['size'] for e in m) / 1e9:.1f} GB")
    elif cmd == "delete":
        m = json.load(open(MAN)); have = stored(); n = s = 0
        for e in m:
            if e["keep"] or e["path"] not in have or not os.path.exists(e["path"]): continue
            if os.path.getsize(e["path"]) != e["size"]: print("changed since the upload, left alone:", e["path"]); continue
            os.remove(e["path"]); n += 1; s += e["size"]
        if os.path.exists(f"{DIR}/links.json"):                                # links whose file is now only in the archive
            gone = [l for l in json.load(open(f"{DIR}/links.json")) if os.path.islink(l) and not os.path.exists(l)]
            for l in gone: os.remove(l)
            print(f"removed {len(gone)} links to archived files (listed in {DIR}/links.json, stored with the notes)")
        print(f"deleted {n} files, {s / 1e9:.1f} GB; every one is stored in {BUCKET}/{DAY}/")
