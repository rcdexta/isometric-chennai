"""Write out/x6f_tiles.js: the tiles that were cut again for the flyover preview, for out/x6f.html to read.
usage (repo root): python3 qa/flyover/preview_manifest.py          (the flyover preview)
       qa/flyover/metro_preview.py lists the metro preview's tiles itself"""
import json, os, time
out = {'v': int(time.time())}
for name, d in (('ai', 'out/tiles/chennai_ai_x6f_files'), ('plain', 'out/tiles/chennai_x6f_files')):
    out[name] = sorted(f'{lev}/{f[:-5]}' for lev in os.listdir(d) if lev.isdigit() for f in os.listdir(f'{d}/{lev}') if f.endswith('.webp')) if os.path.isdir(d) else []
open('out/x6f_tiles.js', 'w').write('window.X6F_TILES = ' + json.dumps(out, separators=(',', ':')) + ';\n')
print({k: (len(v) if isinstance(v, list) else v) for k, v in out.items()})
