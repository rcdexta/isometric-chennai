#!/bin/zsh
# Metro repaint: paint tiles from the base with the metro (out_x6m), as waves 50 (first-pass tiles) and 51 (second-pass tiles, with
# the fresh art of wave 50 in their border strips). Border strips from tiles that are not repainted come from the current art (the
# proxies of metro_prepare.sh); a tile of the list that is not painted yet passes nothing on.
# usage: qa/flyover/metro_wave.sh RUN [KEYS.json] [ONLY.json]      AI_DRY=1 in front: build inputs and batch files only, nothing sent
#   KEYS  the whole repaint list (default qa/flyover/metro_tiles.json); every tile of it is marked as showing the old base
#   ONLY  paint only these tiles of the list now (a pilot); the rest wait for a later call
#   NOTE= in front leaves out the prompt note; NOTE="..." replaces it
cd /Users/rc/isometric-chennai
export AI_BASE=base_x6m_view AI_RUN=$1 AI_OUT=out_ai_x6m_stitch AI_DATA=data_x6 AI_CORE=data_x/region.geojson
export AI_NO_REF=1 AI_NEW_BASE=1 AI_CAP_USD=40 AI_CAP_SINCE=50
export AI_NOTE=${NOTE-'The long pale concrete deck raised on single piers, with thin dark lines along it, is the elevated metro railway: keep it raised on its piers exactly where it is, with two railway tracks on it. It is not a road: draw no cars, buses or people on it, and draw no train anywhere on the tracks. The long buildings with a pale blue curved roof over the tracks are metro stations: keep their shape, curved roof and length.'}
[ -z "$AI_NOTE" ] && unset AI_NOTE
KEYS=${2:-qa/flyover/metro_tiles.json} ONLY=$3 .venv/bin/python -c "
import json, os, ai_city as A
st = A.jload(f'{A.RUN}/state.json'); T = st['tiles']; keys = json.load(open(os.environ['KEYS']))
todo = [k for k in keys if A.wave_of(T[k], A.chosen(T[k])) < 50]          # not repainted by an earlier call
for k, t in T.items(): t.pop('new_base', None)                           # marks left by the flyover repaint mean nothing here
for k in todo: T[k]['force_redo'] = T[k]['new_base'] = True               # new_base: its finished art shows the old base
A.jsave(f'{A.RUN}/state.json', st)
now = set(json.load(open(os.environ['ONLY']))) & set(todo) if os.environ.get('ONLY') else set(todo)
A.log(f'metro repaint: {len(todo)} tiles of {len(keys)} still show the old base; painting {len(now)} now; base {A.BASE}; cap \${A.CAP:.0f} counted from wave 50; note {bool(A.NOTE)}')
A.redo(waves=[(50, {k for k in now if T[k]['pas'] == 0}), (51, {k for k in now if T[k]['pas'] == 1})], prefer=True)
"
echo "metro wave exit $?"
