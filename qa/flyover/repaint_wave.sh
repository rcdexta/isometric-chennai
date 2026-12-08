#!/bin/zsh
# Repaint the flyover tiles from the new base, as waves 40 (first-pass tiles) and 41 (second-pass tiles, with the fresh art of
# wave 40 in their border strips). usage: repaint_wave.sh RUN_FOLDER KEYS.json            (AI_DRY=1 in front for a dry run)
# RUN_FOLDER is a copy of ai_run_x6 (state.json copied, the rest linked); ai_run_x6 itself is never written.
cd /Users/rc/isometric-chennai
export AI_BASE=base_x6f_view AI_RUN=$1 AI_OUT=out_ai_x6f_stitch AI_DATA=data_x6 AI_CORE=data_x/region.geojson
export AI_NO_REF=1 AI_NEW_BASE=1 AI_CAP_USD=40 AI_CAP_SINCE=40
KEYS=$2 .venv/bin/python -c "
import json, os, ai_city as A
st = A.jload(f'{A.RUN}/state.json'); T = st['tiles']; keys = json.load(open(os.environ['KEYS']))
keys = [k for k in keys if A.wave_of(T[k], A.chosen(T[k])) < 40]         # already repainted by an earlier call (a pilot): leave it
for k in keys: T[k]['force_redo'] = T[k]['new_base'] = True      # new_base: its finished art shows the old base
A.jsave(f'{A.RUN}/state.json', st)
A.log(f'flyover repaint: {len(keys)} tiles marked; base {A.BASE}; cap \${A.CAP:.0f} counted from wave 40')
A.redo(waves=[(40, {k for k in keys if T[k]['pas'] == 0}), (41, {k for k in keys if T[k]['pas'] == 1})], prefer=True)
"
echo "repaint exit $?"
