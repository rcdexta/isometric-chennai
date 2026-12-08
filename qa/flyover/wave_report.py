"""What the repaint did, from the pipeline's own checks (read only).
usage (repo root): PYTHONPATH=. AI_RUN=ai_run_x6f AI_CAP_SINCE=40 .venv/bin/python wave_report.py KEYS.json [PAIRS_DIR]
PAIRS_DIR gets one picture per repainted tile, input on the left and the chosen art on the right, to look at the decks."""
import sys, json, os, collections
from PIL import Image
import ai_city as A
W0 = int(os.environ.get('MIN_WAVE', 40))          # count tries from this wave on (the metro repaint: MIN_WAVE=50)
st = A.jload(f'{A.RUN}/state.json'); T = st['tiles']; keys = json.load(open(sys.argv[1]))
new = {k: [x for x in T[k]['tries'] if x.get('wave', -1) >= W0] for k in keys}
got = [k for k in keys if A.chosen(T[k]) and A.chosen(T[k]).get('wave', -1) >= W0]
print(f'{len(keys)} tiles listed; tries made in waves 40+: {sum(map(len, new.values()))} (~${A.spent(st):.2f} by the pipeline estimate)')
print('tiles by number of tries:', sorted(collections.Counter(len(v) for v in new.values()).items()))
print(f'repainted and passing the checks (the new art is chosen): {len(got)}')
kept = [k for k in keys if k not in got]
print(f'still showing the old art: {len(kept)}', {'never tried': sum(1 for k in kept if not new[k]), 'no result (error or open job)': sum(1 for k in kept if new[k] and not any(x.get("check") for x in new[k])),
      'tried, every try below the bar': sum(1 for k in kept if any(x.get("check") for x in new[k]))})
why = collections.Counter()
for k in kept:
    for x in new[k]:
        c = x.get('check')
        if c: why.update(n for n, bad in (('invented water', c['invented_water'] >= 0.01), ('lost water', c['lost_water'] >= 0.35), ('built on grass', c['grass_built'] >= 0.22), ('built on sand', c['sand_built'] >= 0.22),
                                         ('layout', c.get('layout', 1) < 0.5), ('untouched', c.get('untouched', 0) >= 0.3), ('reference leak', c.get('ref_leak', 0) > A.LEAK_MAX)) if bad)
print('  reasons seen in failed tries (a try can have several; thresholds as in ai_checks, roughly):', dict(why))
print('  keys:', ' '.join(sorted(kept)[:80]))
open(f'{A.RUN}/flyover_kept_old.txt', 'w').write('\n'.join(sorted(kept)) + '\n')
if len(sys.argv) > 2:
    os.makedirs(sys.argv[2], exist_ok=True)
    for k in got:
        c = A.chosen(T[k]); o = Image.new('RGB', (2058, 1024), 'white'); o.paste(Image.open(c['input']).convert('RGB'), (0, 0)); o.paste(Image.open(c['path']).convert('RGB').resize((1024, 1024), Image.LANCZOS), (1034, 0))
        o.save(f'{sys.argv[2]}/{k}.jpg', quality=88)
    print(f'{len(got)} input and art pairs in {sys.argv[2]}')
