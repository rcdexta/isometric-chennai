#!/bin/zsh
# One more paid try for a few tiles of the flyover repaint, as a wave of its own. Same switches and cap as repaint_wave.sh.
# usage: redo_some.sh WAVE "KEY KEY ..." ["one more prompt line"]        (AI_DRY=1 in front for a dry run)
cd /Users/rc/isometric-chennai
export AI_BASE=base_x6f_view AI_RUN=ai_run_x6f AI_OUT=out_ai_x6f_stitch AI_DATA=data_x6 AI_CORE=data_x/region.geojson
export AI_NO_REF=1 AI_NEW_BASE=1 AI_CAP_USD=40 AI_CAP_SINCE=40
[ -n "$3" ] && export AI_NOTE=$3
W=$1 KEYS=$2 .venv/bin/python -c "
import os, ai_city as A
keys = set(os.environ['KEYS'].split()); W = int(os.environ['W'])
st = A.jload(f'{A.RUN}/state.json'); miss = [k for k in keys if not st['tiles'][k].get('force_redo')]
assert not miss, f'not marked force_redo: {miss}'
A.log(f'flyover extra try: wave {W}, tiles {sorted(keys)}, note {bool(A.NOTE)}, spent so far \${A.spent(st):.2f}')
A.redo(attempts=1, waves=[(W, keys)], prefer=True)
"
echo "redo_some exit $?"
