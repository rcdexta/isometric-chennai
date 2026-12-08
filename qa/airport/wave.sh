#!/bin/zsh
# Airport repaint: paint tiles of qa/airport/tiles.json from the textured base (base_x6a_view), first-pass tiles as wave W, then
# second-pass tiles as wave W+1 with the fresh art of the first in their border strips. Each tile has its note (qa/airport/notes.json).
# usage: qa/airport/wave.sh W "KEY KEY ..."      (AI_DRY=1 in front: build the inputs only, nothing sent)
cd /Users/rc/isometric-chennai
export AI_BASE=base_x6a_view AI_RUN=ai_run_x6m AI_OUT=out_ai_x6m_stitch AI_DATA=data_x6 AI_CORE=data_x/region.geojson
export AI_NO_REF=1 AI_NEW_BASE=1 AI_CAP_USD=40 AI_CAP_SINCE=50 AI_NOTES=qa/airport/notes.json
W=$1 KEYS=$2 .venv/bin/python -c "
import os, ai_city as A
keys = set(os.environ['KEYS'].split()); W = int(os.environ['W'])
st = A.jload(f'{A.RUN}/state.json'); T = st['tiles']
for t in T.values(): t.pop('new_base', None)
for k in keys: T[k]['force_redo'] = T[k]['new_base'] = True
A.jsave(f'{A.RUN}/state.json', st)
A.log(f'airport repaint: waves {W} and {W + 1}, {len(keys)} tiles, spent since wave 50 \${A.spent(st):.2f}')
A.redo(attempts=1, waves=[(W, {k for k in keys if T[k]['pas'] == 0}), (W + 1, {k for k in keys if T[k]['pas'] == 1})], prefer=True)
"
echo "airport wave exit $?"
