#!/bin/zsh
# After the repaint: rebuild the seam masks around the repainted tiles, stitch only the chunks they touch from the art on disk
# (AI_LOCAL), finish them (regrade), then lay the repainted windows into copies of the master chunks. The master is only read.
# usage: stitch_patch.sh RUN_FOLDER KEYS.json [MIN_WAVE=40]      writes out_ai_x6f_stitch (working) and out_ai_x6f (result)
#        SAMPLE=file with chunk keys limits the stitch to those chunks (a test)
cd /Users/rc/isometric-chennai; H=${0:A:h}; W=${3:-40}
export AI_BASE=base_x6f_view AI_RUN=$1 AI_OUT=${STITCH_OUT:-out_ai_x6f_stitch} AI_DATA=data_x6 AI_CORE=data_x/region.geojson
export AI_FEATHER_POW=6 AI_SEA_ON_WATER=1 AI_TWO_BAND=24 AI_LEVEL=1 AI_STALE=1 AI_SEA_RING=1 AI_PLAIN_WATER=1 AI_GROUND=1 AI_LOCAL=1
export AI_CHUNKS=$AI_RUN/flyover_chunks.txt
KEYS=$2 W=$W .venv/bin/python -c "
import json, os, ai_city as A
st = A.jload(f'{A.RUN}/state.json'); T = st['tiles']; W = int(os.environ['W'])
done = [k for k in json.load(open(os.environ['KEYS'])) if A.chosen(T[k]) and A.wave_of(T[k], A.chosen(T[k])) >= W]
ring = {f\"{T[k]['i'] + a}_{T[k]['j'] + b}\" for k in done for a in (-1, 0, 1) for b in (-1, 0, 1)}; n = 0
for f in os.listdir(f'{A.RUN}/masks'):
    if f.rsplit('_', 1)[0] in ring: os.remove(f'{A.RUN}/masks/{f}'); n += 1          # in a run copy these are links: the old masks stay
C, N, M = 4096, A.T * A.UP, 128
ch = sorted({f'{cx}_{cy}' for k in done for cx in range((T[k]['x0'] * A.UP - M) // C, (T[k]['x0'] * A.UP + N + M - 1) // C + 1) for cy in range((T[k]['y0'] * A.UP - M) // C, (T[k]['y0'] * A.UP + N + M - 1) // C + 1)})
if os.environ.get('SAMPLE'): ch = [c for c in ch if c in set(open(os.environ['SAMPLE']).read().split())]
open(os.environ['AI_CHUNKS'], 'w').write('\n'.join(ch) + '\n')
A.log(f'flyover stitch: {len(done)} repainted tiles, {n} masks around them removed, {len(ch)} chunks to stitch')
" || exit 1
.venv/bin/python ai_city.py stitch || exit 1
.venv/bin/python ai_city.py regrade || exit 1          # in place, in the working folder only (AI_CHUNKS limits it)
PYTHONPATH=. .venv/bin/python $H/flyover_patch.py out_ai_x6 $AI_OUT ${PATCH_OUT:-out_ai_x6f} $AI_RUN $2 $W
echo "stitch and patch exit $?"
