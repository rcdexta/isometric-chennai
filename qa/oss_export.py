"""Build the open-source copy of Pixel Chennai in oss-export/pixelchennai: the map pipeline, the local viewer and the
live site's code, with a fresh history and nothing private. Re-run it to rebuild from scratch; it never pushes anything.
usage: .venv/bin/python qa/oss_export.py [SITE_REPO]   (SITE_REPO: a clone of the live site's code)"""
import re, shutil, subprocess, sys
from pathlib import Path
SRC = Path(__file__).resolve().parents[1]; DST = SRC / "oss-export/pixelchennai"
SITE = Path(sys.argv[1]) if len(sys.argv) > 1 else None
PIPELINE = ["render.py", "proj.py", "osm_extract.py", "region_x.py", "heights_x.py", "canopy_x.py", "beach_x.py", "pois_x.py",
            "refs_x.py", "edge_x.py", "ai_city.py", "ai_checks.py", "ai_tile.py", "tile.py", "viewer_data.py", "serve.py",
            "seam_audit.py", "ref_leak.py", "fetch_fonts.py", "finish_x6.sh", "regrade_x6.sh", "deploy_x6_tiles.sh",
            ".python-version", "uv.lock"]
EXTRA = ["data/q_buildings.ql", "data/q_extra.ql", "data/q_landuse.ql", "data_x/region.geojson", "data_x/gcc.geojson",
         "data_x/aoi_land.geojson", "data_x6/region_wide.geojson", "ai_run_x6/style_ref.png", "ai_run_x6/sea_seamless.png",
         "qa/mosaic.py", "qa/cover_mask.py", "qa/crops.py",
         "out/x6.html", "out/viewer.js", "out/viewer.css", "out/report.js", "out/fonts/fonts.css"] + \
        [str(p.relative_to(SRC)) for p in (SRC / "out/fonts").glob("*.woff2")]
SCRUB = [  # (pattern, replacement): private details that don't belong in a public repo
    (r"9b3a4637d156db40bd85c878181819ec", "<your-r2-account-id>"),
    (r'\{ name = "RC", email = "[^"]+" \}', '{ name = "RC (@rcdexta)" }'),
    (r'^org = "personal-[^"]+".*\n', ""),
    (r"[\w.+-]+@gmail\.com", "<owner@example.com>"),
]
PRIVATE_FILE = Path(__file__).with_name("oss_private.txt")  # one regex a line for private details named nowhere in this repo; local only, never committed
PRIVATE = [ln.strip() for ln in PRIVATE_FILE.read_text().splitlines() if ln.strip()] if PRIVATE_FILE.exists() else []
SCRUB += [(pat, "<private>") for pat in PRIVATE]
if DST.exists(): shutil.rmtree(DST)
DST.mkdir(parents=True)
for rel in PIPELINE + EXTRA:
    s = SRC / rel
    if not s.exists(): print("missing", rel); continue
    d = DST / rel; d.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(s, d)
if SITE:  # the live site (an agent.cloud app): FastAPI + the viewer + self-repair
    shutil.copytree(SITE, DST / "site", ignore=shutil.ignore_patterns(".git", ".agentcloud", "node_modules", ".venv", "dist", "__pycache__", ".pytest_cache", ".ruff_cache", ".env*", "CLAUDE.md"))
pp = (SRC / "pyproject.toml").read_text()
pp = pp.replace('name = "isometric-chennai"', 'name = "pixelchennai"').replace('description = "Add your description here"', 'description = "An AI-painted isometric map of a whole city, from open map data"')
pp = re.sub(r"\n\[project\.scripts\]\n[^\[]*", "\n", pp); pp = re.sub(r"\n\[build-system\]\n[^\[]*", "\n", pp)
(DST / "pyproject.toml").write_text(pp.rstrip() + "\n")
hits = 0
for f in DST.rglob("*"):
    if not f.is_file() or f.suffix in (".png", ".woff2", ".webp", ".jpg", ".ico", ".lock"): continue
    try: t = f.read_text()
    except UnicodeDecodeError: continue
    n = t
    for pat, rep in SCRUB: n = re.sub(pat, rep, n, flags=re.M)
    if n != t: f.write_text(n); hits += 1
print("scrubbed", hits, "files")
left = subprocess.run(["grep", "-rIl", "-E", "|".join([r"/Users/rc|9b3a4637|@gmail\.com|AIza[0-9A-Za-z_-]{30}|AKIA[A-Z0-9]{16}"] + PRIVATE), str(DST)], capture_output=True, text=True).stdout.strip()
print("private details left:", left or "none")
