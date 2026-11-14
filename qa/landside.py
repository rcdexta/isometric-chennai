"""with plain water drawn by the stitch, only land-side mistakes still need a redraw: sea drawn over the base's land, and beach
drawn as grey ground. Counts coastal tiles (coast_audit.json) by those, on their chosen art. Writes {RUN}/landside.json"""
import json, numpy as np
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
import ai_city as A
from ai_checks import coast_base_classes, coast_art_classes
st = A.jload(f'{A.RUN}/state.json'); T = st['tiles']; aud = json.load(open(f'{A.RUN}/coast_audit.json')); n = 128
def one(k):
    t = T[k]; c = A.chosen(t)
    B = coast_base_classes(np.asarray(A.base_crop(t['x0'], t['y0'], A.T, A.T).resize((n, n), Image.BOX)).astype(np.float32))
    X = coast_art_classes(np.asarray(Image.open(c['path']).convert('RGB').resize((n, n), Image.BOX)).astype(np.float32))
    land = B != 0; sand = B == 1
    return dict(k=k, sea_on_land=float((land & (X == 0)).mean()), beach_kept=float((X[sand] == 1).mean()) if sand.mean() > 0.04 else None, pilot=c.get('wave', 0) >= 32)
with ThreadPoolExecutor(8) as ex: res = list(ex.map(one, [r['k'] for r in aud]))
json.dump(res, open(f'{A.RUN}/landside.json', 'w'), indent=0)
bad = lambda r: r['sea_on_land'] > 0.02 or (r['beach_kept'] is not None and r['beach_kept'] < 0.6)
rest = [r for r in res if not r['pilot']]
print(f"{len(res)} coastal tiles; outside the pilot: {len(rest)}")
print(f"  sea drawn over land (>2% of tile): {sum(r['sea_on_land'] > .02 for r in rest)}")
print(f"  beach mostly lost (<60% kept):     {sum(r['beach_kept'] is not None and r['beach_kept'] < .6 for r in rest)}")
print(f"  either (need a redraw):            {sum(map(bad, rest))}")
print(f"pilot tiles still bad: {sum(map(bad, [r for r in res if r['pilot']]))} of {sum(r['pilot'] for r in res)}")
