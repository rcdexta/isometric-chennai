"""NOT USED: tried 21 Nov 2026 and undone. The grass paste left speckled patches with hard edges and the sand rule also hit normal warm ground.
Kept only as a record of what not to repeat.

"""Expansion, after the painting: two repairs laid into the paintings themselves, nothing paid (the airport's paste-back, for lakes).
For every new tile that is not airfield:
  bank   open ground of the base within 40 m of water gets the grass texture (qa/airport/texture.py), so every lake has one
         continuous grass bank whichever round painted the tile; nothing is pasted within 8 px of a thing the painter drew there
  sand   sand-coloured paint on the base's open ground turns the pale grey-beige of the map's ground, shading kept
         (the added land has no beach)
A tile that changes by more than 0.5% gets one more try (wave 102, repair 'inland ground', preferred).
usage (repo root): PYTHONPATH=. AI_BASE=out_x6t AI_RUN=ai_run_x6m .venv/bin/python qa/expand/inland.py     writes qa/expand/inland_chunks.txt"""
import json, os, sys
import numpy as np
from PIL import Image, ImageFilter
from concurrent.futures import ProcessPoolExecutor
import ai_city as A
from ai_checks import is_water
sys.path.insert(0, 'qa/airport'); import texture as TX
N = A.T * A.UP; G = np.array([219, 213, 199]); PALE = np.array([228, 222, 208], np.float32)
def mk(m): return Image.fromarray((m * 255).astype(np.uint8))
def one(args):
    k, x0, y0, path, out = args
    b = np.asarray(A.base_crop(x0, y0, A.T, A.T)).astype(int); wat = is_water(b); ground = np.abs(b - G).max(-1) <= 2
    if not ground.any(): return k, 0.0, 0.0
    art = np.asarray(Image.open(path).convert('RGB').resize((N, N), Image.LANCZOS)).astype(np.float32)
    up = lambda m: np.asarray(mk(m).resize((N, N), Image.NEAREST).filter(ImageFilter.MinFilter(5))) > 127
    g2 = up(ground); soft = np.asarray(Image.fromarray(art.astype(np.uint8)).filter(ImageFilter.GaussianBlur(2))).astype(np.float32)
    r, g, bl = soft[..., 0], soft[..., 1], soft[..., 2]; new = art.copy()
    sandy = g2 & (r > 180) & (r - bl > 50) & (g > 125) & (g <= r + 4) & (r - g < 75)
    if sandy.mean() > 0.002:
        w = np.asarray(mk(sandy).filter(ImageFilter.GaussianBlur(2))).astype(np.float32)[..., None] / 255
        lum = art.mean(-1, keepdims=True); med = max(float(np.median(lum[sandy])), 1.0)
        new = new * (1 - w) + np.clip(PALE * (0.55 + 0.45 * lum / med), 0, 255) * w
    bank = np.zeros((N, N), bool)
    if wat.mean() > 0.002:
        small = mk(wat).resize((A.T // 8, A.T // 8), Image.BOX).point(lambda v: 255 if v > 0 else 0)
        near = np.asarray(small.filter(ImageFilter.MaxFilter(41)).resize((A.T, A.T), Image.NEAREST)) > 0
        band = up(ground & near & ~wat); mean = soft.mean(-1); sat = soft.max(-1) - soft.min(-1)
        plain = ((mean > 150) & (sat < 45)) | sandy | ((g > bl * 1.15) & (r < g * 1.2) & (mean > 70)) | ((bl > r + 25) & (mean > 120))   # pale ground, sand, grass, or surf and shallow water drawn on land
        thing = np.asarray(mk(band & ~plain).filter(ImageFilter.MaxFilter(17))) > 127
        bank = band & plain & ~thing
        if bank.any():
            w = np.asarray(mk(bank).filter(ImageFilter.GaussianBlur(3))).astype(np.float32)[..., None] / 255
            new = new * (1 - w) + TX.grass(x0 * A.UP, y0 * A.UP, N, N).astype(np.float32) * w
    changed = float((np.abs(new - art).max(-1) > 12).mean())
    if changed > 0.005: Image.fromarray(np.clip(new, 0, 255).astype(np.uint8)).save(out, compress_level=3)
    return k, changed, float(sandy.mean())
if __name__ == '__main__':
    st = A.jload(f'{A.RUN}/state.json'); T = st['tiles']; new = json.load(open('qa/expand/tiles.json')); air = set(json.load(open('qa/expand/air_tiles.json')))
    jobs = []
    for k in new:
        c = A.chosen(T[k])
        if k in air or c.get('standin') or c.get('repair') == 'inland ground': continue
        jobs.append((k, T[k]['x0'], T[k]['y0'], c['path'], f"{A.RUN}/outs/{k}_inl{len(T[k]['tries'])}.png"))
    with ProcessPoolExecutor(8) as ex: res = list(ex.map(one, jobs, chunksize=8))
    done = []; C = 4096
    for (k, x0, y0, path, out), (_, ch, sd) in zip(jobs, res):
        if ch <= 0.005: continue
        t = T[k]; c = A.chosen(t)
        t['tries'].append(dict(wave=102, repair='inland ground', prefer=True, path=out, **{a: c[a] for a in ('input', 'border', 'cover', 'window') if a in c},
                               check=dict(c.get('check') or {}, ok=True, inland_changed=round(ch, 3), by_rule='lake bank and pale ground laid in')))
        t.pop('force_redo', None); assert A.chosen(t)['path'] == out; done.append(k)
    A.jsave(f'{A.RUN}/state.json', st)
    chunks = sorted({f'{cx}_{cy}' for k in done for cx in range((T[k]['x0'] * 2 - 128) // C, (T[k]['x0'] * 2 + N + 127) // C + 1) for cy in range((T[k]['y0'] * 2 - 128) // C, (T[k]['y0'] * 2 + N + 127) // C + 1)})
    open('qa/expand/inland_chunks.txt', 'w').write('\n'.join(chunks) + '\n')
    print(f'{len(done)} of {len(jobs)} tiles changed ({sum(1 for _, _, s in res if s > 0.002)} had sand on open ground); {len(chunks)} chunks to stitch again')
