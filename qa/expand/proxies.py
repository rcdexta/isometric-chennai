"""Stand-in art for old tiles around tiles to repaint, where the raw painting is no longer on disk: the tile's window cut from the
current art (ai_x6t_view), added as one more try (wave 0, 'proxy', preferred), as prepare.py and qa/flyover/metro_prepare.sh do.
The painter pastes it into the border strips of a repaint, and the stitch cuts its seams against it. Nothing paid.
usage (repo root): AI_BASE=out_x6t AI_RUN=ai_run_x6m AI_DATA=data_x6t PYTHONPATH=. .venv/bin/python qa/expand/proxies.py KEYS.json"""
import sys, json, os
from PIL import Image
import ai_city as A
C, N, V = 4096, A.T * A.UP, 'ai_x6t_view/chunks'
st = A.jload(f'{A.RUN}/state.json'); T = st['tiles']; keys = json.load(open(sys.argv[1]))
ring = sorted({f"{T[k]['i'] + a}_{T[k]['j'] + b}" for k in keys for a in (-1, 0, 1) for b in (-1, 0, 1)} - set(keys))
ring = [k for k in ring if k in T and A.chosen(T[k]) and not os.path.exists(A.chosen(T[k])['path'])]
def art(x0, y0):
    out = Image.new('RGB', (N, N), A.OFFMAP)
    for cx in range(x0 // C, (x0 + N - 1) // C + 1):
        for cy in range(y0 // C, (y0 + N - 1) // C + 1):
            p = f'{V}/{cx}_{cy}.png'
            if os.path.exists(p): out.paste(Image.open(p).convert('RGB'), (cx * C - x0, cy * C - y0))
    return out
for k in ring:
    p = f'{A.RUN}/outs/proxy_{k}.png'; art(T[k]['x0'] * A.UP, T[k]['y0'] * A.UP).save(p, compress_level=3)
    T[k]['tries'].append(dict(wave=0, proxy=True, prefer=True, path=p, check=dict(ok=True, score=0.0, proxy=True)))
A.jsave(f'{A.RUN}/state.json', st); print(f'{len(ring)} old tiles around {len(keys)} keys got a stand-in: {ring}')
