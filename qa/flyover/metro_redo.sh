#!/bin/zsh
# One more paid try for a few tiles of the metro repaint, as a wave of its own. Same switches, cap and prompt note as metro_wave.sh.
# usage: qa/flyover/metro_redo.sh RUN WAVE "KEY KEY ..."        (AI_DRY=1 in front for a dry run; NOTE="..." replaces the note)
# The tiles must be marked force_redo in RUN/state.json.
# NOTES=file.json in front: a note of its own for each tile ({key: text}), in place of the common note.
cd /Users/rc/isometric-chennai
export AI_BASE=base_x6m_view AI_RUN=$1 AI_OUT=out_ai_x6m_stitch AI_DATA=data_x6 AI_CORE=data_x/region.geojson
export AI_NO_REF=1 AI_NEW_BASE=1 AI_CAP_USD=40 AI_CAP_SINCE=50
export AI_NOTE=${NOTE-'The long pale concrete deck raised on single piers, with thin dark lines along it, is the elevated metro railway: keep it raised on its piers exactly where it is, with two railway tracks on it. It is not a road: draw no cars, buses or people on it, and draw no train anywhere on the tracks. The long buildings with a pale blue curved roof over the tracks are metro stations: keep their shape, curved roof and length.'}
[ -n "$NOTES" ] && export AI_NOTES=$NOTES
W=$2 KEYS=$3 .venv/bin/python -c "
import os, ai_city as A
keys = set(os.environ['KEYS'].split()); W = int(os.environ['W'])
st = A.jload(f'{A.RUN}/state.json'); miss = [k for k in keys if not st['tiles'][k].get('force_redo')]
assert not miss, f'not marked force_redo: {miss}'
A.log(f'metro extra try: wave {W}, tiles {sorted(keys)}, spent since wave 50 \${A.spent(st):.2f}')
A.redo(attempts=1, waves=[(W, keys)], prefer=True)
"
echo "metro redo exit $?"
