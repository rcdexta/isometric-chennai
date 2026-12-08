#!/bin/zsh
# Metro repaint, after the wave: stitch the repainted tiles with the tiles around them and lay their windows into copies of the
# current art. Nothing paid, no network. The current art (out_ai_x6, out_ai_x6f) is only read.
# usage: qa/flyover/metro_patch.sh RUN [KEYS.json] [MIN_WAVE=50]
#   writes  RUN_stitch          a run folder for this stitch only: the repainted tiles and the 8 tiles around each (their proxies)
#           out_ai_x6m_stitch   the stitched and finished chunks (working folder)
#           out_ai_x6m          the result: the changed chunks, changed_chunks.txt and changed_tiles.txt (pyramid tiles 'level/x_y')
#   SAMPLE=file with chunk keys limits it to those chunks (a test); STITCH_OUT= and PATCH_OUT= move the two output folders
cd /Users/rc/isometric-chennai; H=${0:A:h}; RUN=$1; KEYS=${2:-qa/flyover/metro_tiles.json}; W=${3:-50}; S=${RUN}_stitch
export AI_BASE=base_x6m_view AI_RUN=$S AI_OUT=${STITCH_OUT:-out_ai_x6m_stitch} AI_DATA=data_x6 AI_CORE=data_x/region.geojson
export AI_FEATHER_POW=6 AI_SEA_ON_WATER=1 AI_TWO_BAND=24 AI_LEVEL=1 AI_STALE=1 AI_SEA_RING=1 AI_PLAIN_WATER=1 AI_GROUND=1
export AI_CHUNKS=$S/chunks.txt
rm -rf $S/masks; mkdir -p $S/masks
for f in style_ref.png sea_seamless.png; do ln -sfn ${${:-$RUN/$f}:A} $S/$f; done
FULL=$RUN KEYS=$KEYS W=$W .venv/bin/python -c "
import json, os, ai_city as A
T = A.jload(os.environ['FULL'] + '/state.json')['tiles']; W = int(os.environ['W'])
have = lambda k: k in T and A.chosen(T[k]) and os.path.exists(A.chosen(T[k])['path'])
done = [k for k in json.load(open(os.environ['KEYS'])) if have(k) and A.wave_of(T[k], A.chosen(T[k])) >= W]
near = {f\"{T[k]['i'] + a}_{T[k]['j'] + b}\" for k in done for a in (-1, 0, 1) for b in (-1, 0, 1)}
use = {k: T[k] for k in sorted(near) if have(k)}          # a tile of the list that failed and whose old art is gone is left out
C, N, M = 4096, A.T * A.UP, 128
ch = sorted({f'{cx}_{cy}' for k in done for cx in range((T[k]['x0'] * A.UP - M) // C, (T[k]['x0'] * A.UP + N + M - 1) // C + 1) for cy in range((T[k]['y0'] * A.UP - M) // C, (T[k]['y0'] * A.UP + N + M - 1) // C + 1)})
if os.environ.get('SAMPLE'): ch = [c for c in ch if c in set(open(os.environ['SAMPLE']).read().split())]
open(os.environ['AI_CHUNKS'], 'w').write('\n'.join(ch) + '\n')
A.jsave(f'{A.RUN}/state.json', dict(tiles=use, jobs=[]))
A.log(f'metro stitch: {len(done)} repainted tiles, {len(use) - len(done)} tiles around them, {len(ch)} chunks to stitch')
" || exit 1
.venv/bin/python ai_city.py stitch || exit 1
.venv/bin/python ai_city.py regrade || exit 1          # in place, in the working folder only (AI_CHUNKS limits it)
PATCH_RM=1 PYTHONPATH=. .venv/bin/python $H/flyover_patch.py ai_x6f_view $AI_OUT ${PATCH_OUT:-out_ai_x6m} $RUN $KEYS $W
echo "metro stitch and patch exit $?"
