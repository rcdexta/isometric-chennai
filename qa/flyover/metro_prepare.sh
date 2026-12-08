#!/bin/zsh
# Metro repaint, step 0: the views and a working copy of the painting run. Nothing paid, no network.
# usage: qa/flyover/metro_prepare.sh RUN [KEYS.json]        RUN is a new folder, for example ai_run_x6m (a dry copy: ai_run_x6m_dry)
#   base_x6m_view   the new base for ai_city.py: chunks and meta.json of out_x6m, preview.png of out_x6w (links)
#   ai_x6f_view     the current art as one folder: each chunk from out_ai_x6f where it has one, else from out_ai_x6 (links)
#   RUN             state.json copied from ai_run_x6f (the run of record, only read), its inputs linked, and for the repaint:
#                   - inputs/K.png for every tile to repaint, cut from the new base (the pipeline reads it to tell open land)
#                   - outs/proxy_K.png for every tile around them: its window cut from the current art. The raw tries of most of
#                     these tiles were cleared from disk; the current art is what they became, so it serves as their finished
#                     art for the border strips of the new inputs and for the seams of the stitch. In the state each proxy is
#                     one more try of its tile (wave 0, 'proxy': true, preferred).
cd /Users/rc/isometric-chennai; RUN=$1; KEYS=${2:-qa/flyover/metro_tiles.json}
[ -e $RUN/state.json ] && { echo "$RUN already has a state.json; not touching it"; exit 1; }
mkdir -p base_x6m_view ai_x6f_view/chunks $RUN/inputs $RUN/outs $RUN/masks
ln -sfn ../out_x6m/chunks base_x6m_view/chunks; ln -sfn ../out_x6m/meta.json base_x6m_view/meta.json; ln -sfn ../out_x6w/preview.png base_x6m_view/preview.png
ln -sfn ../out_ai_x6/meta.json ai_x6f_view/meta.json
for f in out_ai_x6/chunks/*.png; do n=${f:t}; if [ -e out_ai_x6f/chunks/$n ]; then ln -sfn $PWD/out_ai_x6f/chunks/$n ai_x6f_view/chunks/$n; else ln -sfn $PWD/$f ai_x6f_view/chunks/$n; fi; done
cp ai_run_x6f/state.json $RUN/state.json
for f in ai_run_x6f/inputs/*(N); do ln -s ${f:A} $RUN/inputs/${f:t}; done
for f in style_ref.png sea_seamless.png refs; do ln -s ${${:-ai_run_x6f/$f}:A} $RUN/$f; done
PYTHONPATH=. AI_BASE=base_x6m_view AI_RUN=$RUN KEYS=$KEYS .venv/bin/python - <<'PY'
import json, os
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
import ai_city as A
st = A.jload(f'{A.RUN}/state.json'); T = st['tiles']; keys = json.load(open(os.environ['KEYS'])); M = set(keys)
ring = sorted({f"{T[k]['i'] + a}_{T[k]['j'] + b}" for k in keys for a in (-1, 0, 1) for b in (-1, 0, 1)} - M)
ring = [k for k in ring if k in T and A.chosen(T[k])]
C, N = 4096, A.T * A.UP
def art(x0, y0):                                   # a window of the current art, in output pixels
    out = Image.new('RGB', (N, N), A.OFFMAP)
    for cx in range(x0 // C, (x0 + N - 1) // C + 1):
        for cy in range(y0 // C, (y0 + N - 1) // C + 1):
            p = f'ai_x6f_view/chunks/{cx}_{cy}.png'
            if os.path.exists(p): out.paste(Image.open(p).convert('RGB'), (cx * C - x0, cy * C - y0))
    return out
def proxy(k):
    p = f'{A.RUN}/outs/proxy_{k}.png'; art(T[k]['x0'] * A.UP, T[k]['y0'] * A.UP).save(p, compress_level=3); return k, p
def base_input(k):
    p = f'{A.RUN}/inputs/{k}.png'
    if os.path.islink(p): os.remove(p)
    A.base_crop(T[k]['x0'], T[k]['y0'], A.T, A.T).save(p)
with ThreadPoolExecutor(8) as ex:
    list(ex.map(base_input, keys))
    for k, p in ex.map(proxy, ring):
        T[k]['tries'].append(dict(wave=0, proxy=True, prefer=True, path=p, check=dict(ok=True, score=0.0, proxy=True)))
        assert A.chosen(T[k])['path'] == p
A.jsave(f'{A.RUN}/state.json', st)
A.log(f'metro repaint prepared: {len(keys)} tiles to repaint (their base inputs written), {len(ring)} tiles around them stand in with the current art (proxies)')
PY
echo "prepare exit $?"
