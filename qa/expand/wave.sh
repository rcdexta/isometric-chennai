#!/bin/zsh
# Expansion painting: tiles of KEYS.json (a list), first-pass tiles as wave W, then second-pass tiles as wave W+1 with the fresh
# art of the first in their border strips. A tile that fails its check is tried again, up to ATTEMPTS times per wave.
# usage: qa/expand/wave.sh W KEYS.json [ATTEMPTS=2]     (AI_DRY=1 in front: build the inputs only, nothing sent)
#   AI_BASE (default out_x6t), AI_NOTES ({key: note}) and AI_CAP_USD (default 110, counted from wave 90) can be set in front.
cd /Users/rc/isometric-chennai
export AI_BASE=${AI_BASE:-out_x6t} AI_RUN=ai_run_x6m AI_OUT=out_ai_x6t_stitch AI_DATA=data_x6t AI_CORE=data_x6t/region.geojson
export AI_NO_REF=1 AI_NEW_BASE=1 AI_CAP_USD=${AI_CAP_USD:-110} AI_CAP_SINCE=90
W=$1 KEYS=$2 N=${3:-2} .venv/bin/python -c "
import os, json, ai_city as A
keys = set(json.load(open(os.environ['KEYS']))); W = int(os.environ['W'])
st = A.jload(f'{A.RUN}/state.json'); T = st['tiles']
for k, t in T.items():
    c = A.chosen(t)
    if t.get('expand') and (c is None or c.get('standin')): t['force_redo'] = t['new_base'] = True     # not painted yet: passes nothing on
    elif not t.get('expand'): t.pop('new_base', None); t.pop('force_redo', None)                       # old art: passes its borders on
for k in keys: T[k]['force_redo'] = T[k]['new_base'] = True
A.jsave(f'{A.RUN}/state.json', st)
paid = sum(1 for t in T.values() for x in t['tries'] if x.get('wave', -1) >= 90 and not x.get('repair')) * A.COST
A.log(f'expansion: waves {W} and {W + 1}, {len(keys)} tiles, paid since wave 90 \${paid:.2f}')
A.redo(attempts=int(os.environ['N']), waves=[(W, {k for k in keys if T[k]['pas'] == 0}), (W + 1, {k for k in keys if T[k]['pas'] == 1})], prefer=True)
"
echo "expansion wave exit $?"
