#!/bin/zsh
# Expansion, after the painting: stitch the new tiles with the tiles around them, then lay the result into the current art.
# Nothing paid, no network. usage: qa/expand/stitch.sh [KEYS.json=qa/expand/tiles.json] [MIN_WAVE=90]
#   ai_run_x6t_stitch    a run folder for this stitch only: the painted new tiles and the 8 tiles around each
#   out_ai_x6t_stitch    the stitched and finished chunks (working folder)
#   out_ai_x6t           the result (qa/expand/patch.py): chunks that differ from the current art, and new ones
#   ai_x6t_view          the art with the expansion as one folder (links)
cd /Users/rc/isometric-chennai; RUN=ai_run_x6m; KEYS=${1:-qa/expand/tiles.json}; W=${2:-90}; S=ai_run_x6t_stitch
export AI_BASE=out_x6t AI_RUN=$S AI_OUT=out_ai_x6t_stitch AI_DATA=data_x6t AI_CORE=data_x6t/region.geojson
export AI_FEATHER_POW=6 AI_SEA_ON_WATER=1 AI_TWO_BAND=24 AI_LEVEL=1 AI_STALE=1 AI_SEA_RING=1 AI_PLAIN_WATER=1 AI_GROUND=1
export AI_CHUNKS=$S/chunks.txt AI_WATER_ALL=1       # calm water on every pond at regrade, not only on water wider than 200 m
# a later expansion (Poonamallee): CHANGED=out_x6t/changed_now.txt (only its own plain-map changes) and PATCH_MASTER=ai_x6t_view (the art so far)
mkdir -p $S; rm -rf $S/masks; mkdir -p $S/masks
for f in style_ref.png sea_seamless.png; do ln -sfn ${${:-$RUN/$f}:A} $S/$f; done
FULL=$RUN KEYS=$KEYS W=$W .venv/bin/python -c "
import json, os, ai_city as A
T = A.jload(os.environ['FULL'] + '/state.json')['tiles']; W = int(os.environ['W'])
have = lambda k: k in T and A.chosen(T[k]) and not A.chosen(T[k]).get('standin') and os.path.exists(A.chosen(T[k])['path'])
done = [k for k in json.load(open(os.environ['KEYS'])) if have(k) and A.wave_of(T[k], A.chosen(T[k])) >= W]
near = {f\"{T[k]['i'] + a}_{T[k]['j'] + b}\" for k in done for a in (-1, 0, 1) for b in (-1, 0, 1)}
use = {k: T[k] for k in sorted(near) if have(k)}
C, N, M = 4096, A.T * A.UP, 128
ch = {f'{cx}_{cy}' for k in done for cx in range((T[k]['x0'] * A.UP - M) // C, (T[k]['x0'] * A.UP + N + M - 1) // C + 1) for cy in range((T[k]['y0'] * A.UP - M) // C, (T[k]['y0'] * A.UP + N + M - 1) // C + 1)}
n0 = len(ch)
if not os.environ.get('SAMPLE'):                      # art chunks whose plain map under the art changed (out_x6t/changed.txt): their ring is redrawn too
    for c in open(os.environ.get('CHANGED', 'out_x6t/changed.txt')).read().split():
        cx, cy = map(int, c.split('_'))
        ch |= {f'{2 * cx + a}_{2 * cy + b}' for a in (0, 1) for b in (0, 1) if os.path.exists(f\"{os.environ.get('PATCH_MASTER', 'ai_x6m_view')}/chunks/{2 * cx + a}_{2 * cy + b}.png\")}
elif os.path.exists(os.environ['SAMPLE']): ch &= set(open(os.environ['SAMPLE']).read().split())      # SAMPLE=1: only the chunks with new tiles
open(os.environ['AI_CHUNKS'], 'w').write('\n'.join(sorted(ch)) + '\n')
A.jsave(f'{A.RUN}/state.json', dict(tiles=use, jobs=[]))
A.log(f'expansion stitch: {len(done)} new tiles, {len(use) - len(done)} tiles around them, {len(ch)} chunks to stitch ({n0} with new tiles)')
" || exit 1
.venv/bin/python ai_city.py stitch || exit 1
[[ -n $STITCH_ONLY ]] && { echo 'stitch only: stopped before regrade and patch'; exit 0 }   # the open ground pass (qa/expand/ground.py) runs between the two
.venv/bin/python ai_city.py regrade || exit 1          # in place, in the working folder only (AI_CHUNKS limits it)
PYTHONPATH=. .venv/bin/python qa/expand/patch.py $AI_OUT ${PATCH_OUT:-out_ai_x6t} $KEYS $W
echo "expansion stitch and patch exit $?"
