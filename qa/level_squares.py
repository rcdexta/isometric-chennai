"""level squares in the finished map: for tiles the scan (qa/inner_step.py) flags, the tile's own centre block is a different
tone from the border strips around it. Measure the colour offset across each edge of the block where the base is flat open
ground, blend the four edge offsets across the block, and add it to the ground-coloured pixels inside (buildings, trees and
people keep their colours). Edits {OUT}/chunks in place; lists the chunks it touched in {RUN}/squares_chunks.txt.
usage: level_squares.py [MIN_STEP=12] [KEYS...]"""
import json, os, sys, numpy as np
from PIL import Image, ImageFilter
import ai_city as A
st = A.jload(f'{A.RUN}/state.json'); T = st['tiles']; C = 4096; N = A.T * A.UP; S = A.OV * A.UP   # 2048, 512
FLAT = np.array([[219, 213, 199], [217, 209, 191], [239, 223, 174], [226, 206, 154], [166, 198, 158], [156, 199, 122], [142, 202, 110]], np.float32)
thr = float(sys.argv[1]) if len(sys.argv) > 1 else 12.0
keys = sys.argv[2:] or [r['k'] for r in json.load(open(f'{A.RUN}/inner_step.json')) if r['step'] > thr and r['second'] > thr]
touched = set(); done = 0
def read(x0, y0):
    im = Image.new('RGB', (N, N)); cs = []
    for cx in range(x0 // C, (x0 + N - 1) // C + 1):
        for cy in range(y0 // C, (y0 + N - 1) // C + 1):
            p = f'{A.OUT}/chunks/{cx}_{cy}.png'
            if not os.path.exists(p): return None, []
            im.paste(Image.open(p).convert('RGB'), (cx * C - x0, cy * C - y0)); cs.append((cx, cy))
    return im, cs
# ---- first: grass blocks on bare ground. One tile drew a field where the base (and its neighbours) have bare ground, so a bright
# green rectangle sits on beige. In the chunks under flagged tiles: where the base is bare ground and the art is a large smooth
# green block (at least ~28 m across; scrub patches and trees are smaller or rougher), it takes the bare-ground colour.
GREY = np.array((212, 200, 186), np.float32)
def degreen(cx, cy):
    p = f'{A.OUT}/chunks/{cx}_{cy}.png'
    if not os.path.exists(p): return False
    a = np.asarray(Image.open(p).convert('RGB')).astype(np.float32); bs = C // A.UP
    b = np.asarray(A.base_crop(cx * bs, cy * bs, bs, bs)).astype(np.float32)
    bare = ((np.abs(b - np.array((219, 213, 199), np.float32)).sum(-1) < 16) | (np.abs(b - np.array((217, 209, 191), np.float32)).sum(-1) < 16))
    bare = np.asarray(Image.fromarray((bare * 255).astype(np.uint8)).resize((256, 256), Image.BOX)) > 204          # 16 px cells, 80% bare
    cells = a.reshape(256, 16, 256, 16, 3); m = cells.mean((1, 3)); lum = cells.mean(-1); sd = lum.std((1, 3))
    green = (m[..., 1] - m[..., 0] > 18) & (m[..., 1] - m[..., 2] > 35) & (m[..., 1] > 110) & (sd < 16) & bare
    g = Image.fromarray((green * 255).astype(np.uint8))
    core = g.filter(ImageFilter.MinFilter(7)).filter(ImageFilter.MaxFilter(7))                                     # blocks at least 7 cells across
    if not np.asarray(core).any(): return False
    grow = np.asarray(core) > 0
    for _ in range(40):                                                                                            # back out to the block's own edge
        nxt = (np.asarray(Image.fromarray((grow * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3))) > 0) & green
        if (nxt == grow).all(): break
        grow = nxt
    mask = np.asarray(Image.fromarray((grow * 255).astype(np.uint8)).resize((C, C), Image.NEAREST).filter(ImageFilter.GaussianBlur(6))).astype(np.float32) / 255
    r_, g_, b_ = a[..., 0], a[..., 1], a[..., 2]
    px = np.clip(((g_ - r_) - 4) / 10, 0, 1) * np.clip(((g_ - b_) - 14) / 12, 0, 1)                                 # greenish pixels only: people, paths, huts stay
    L = (r_ + g_ + b_) / 3; w = mask * px
    ref = np.asarray(Image.fromarray(np.clip(L, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(40))).astype(np.float32)
    ratio = np.clip(L / np.maximum(ref, 1), 0.86, 1.10)
    a += (ratio[..., None] * GREY - a) * w[..., None]
    Image.fromarray(a.clip(0, 255).astype(np.uint8)).save(p, compress_level=1); return True
kind = {r['k']: r.get('kind') for r in json.load(open(f'{A.RUN}/qa/squares_flagged.json'))} if os.path.exists(f'{A.RUN}/qa/squares_flagged.json') else {}
gch = set()
for k in keys:
    if kind.get(k, 'bare') != 'bare': continue
    t = T[k]; x0, y0 = t['x0'] * A.UP, t['y0'] * A.UP
    gch |= {(cx, cy) for cx in range(x0 // C, (x0 + N - 1) // C + 1) for cy in range(y0 // C, (y0 + N - 1) // C + 1)}
ng = 0
for cx, cy in sorted(gch):
    if degreen(cx, cy): touched.add(f'{cx}_{cy}'); ng += 1
print(f'grass blocks on bare ground recoloured in {ng} of {len(gch)} chunks')

for k in keys:
    t = T[k]; x0, y0 = t['x0'] * A.UP, t['y0'] * A.UP; im, cs = read(x0, y0)
    if im is None: continue
    a = np.asarray(im).astype(np.float32)
    b = np.asarray(A.base_crop(t['x0'], t['y0'], A.T, A.T)).astype(np.float32)
    flat = (np.abs(b[:, :, None, :] - FLAT[None, None]).sum(-1) < 26).any(-1)
    flat = np.asarray(Image.fromarray((flat * 255).astype(np.uint8)).resize((N, N), Image.BILINEAR).filter(ImageFilter.GaussianBlur(4))).astype(np.float32) / 255
    lo, hi = S, N - S; offs = {}
    for e in ('left', 'right', 'top', 'bottom'):
        if e in ('left', 'right'):
            edge = lo if e == 'left' else hi; sgn = -1 if e == 'left' else 1
            o_ = (slice(lo + 24, hi - 24), slice(edge + 12, edge + 44) if sgn > 0 else slice(edge - 44, edge - 12))
            i_ = (slice(lo + 24, hi - 24), slice(edge - 44, edge - 12) if sgn > 0 else slice(edge + 12, edge + 44)); ax = 1
        else:
            edge = lo if e == 'top' else hi; sgn = -1 if e == 'top' else 1
            o_ = (slice(edge + 12, edge + 44) if sgn > 0 else slice(edge - 44, edge - 12), slice(lo + 24, hi - 24))
            i_ = (slice(edge - 44, edge - 12) if sgn > 0 else slice(edge + 12, edge + 44), slice(lo + 24, hi - 24)); ax = 0
        ok = (flat[o_].mean(ax) > 0.9) & (flat[i_].mean(ax) > 0.9)
        if ok.sum() < 150: continue
        d = a[o_].mean(ax)[ok] - a[i_].mean(ax)[ok]                              # outside minus inside, per position along the edge
        offs[e] = np.clip(np.median(d, 0), -70, 70)
    # a tone block is lighter (or darker) than its surroundings on every side. Fewer than three such sides, or a side that goes
    # the other way, means the step is content (a field edge, a canal, a shadow), and levelling it would paint a new square.
    if os.environ.get('SQ_DEBUG'): print(k, {e: v.round(0).tolist() for e, v in offs.items()})
    if len(offs) < 3: continue
    lum = np.array([v.mean() for v in offs.values()]); sign = np.sign(lum[np.abs(lum).argmax()])
    if (lum * sign >= 7).sum() < 3 or (lum * sign < -3).any(): continue
    yy, xx = np.mgrid[lo:hi, lo:hi].astype(np.float32)
    dist = {'left': xx - lo, 'right': hi - xx, 'top': yy - lo, 'bottom': hi - yy}
    wsum = np.zeros((hi - lo, hi - lo), np.float32); corr = np.zeros((hi - lo, hi - lo, 3), np.float32)
    for e, off in offs.items():
        w = 1 / (dist[e] + 24) ** 2; wsum += w; corr += w[..., None] * off
    corr /= wsum[..., None]
    blk = a[lo:hi, lo:hi]; fl = flat[lo:hi, lo:hi]
    med = np.median(blk[fl > 0.9].reshape(-1, 3), 0) if (fl > 0.9).sum() > 2000 else None
    if med is None: continue
    like = np.clip(1.6 - np.abs(blk - med).sum(-1) / 60, 0, 1)                   # ground-coloured: within ~60 of the block's ground, fading to 96
    like = np.asarray(Image.fromarray((like * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5))).astype(np.float32) / 255
    ramp = np.clip(np.minimum.reduce([dist['left'], dist['right'], dist['top'], dist['bottom']]) / 20 + 0.5, 0, 1)   # 20 px soft edge centred on the line
    m = (like * fl * ramp)[..., None]
    a[lo:hi, lo:hi] = blk + corr * m
    out = Image.fromarray(a.clip(0, 255).astype(np.uint8))
    for cx, cy in cs:
        p = f'{A.OUT}/chunks/{cx}_{cy}.png'; ch = Image.open(p).convert('RGB'); ch.paste(out, (x0 - cx * C, y0 - cy * C)); ch.save(p, compress_level=1); touched.add(f'{cx}_{cy}')
    done += 1
open(f'{A.RUN}/squares_chunks.txt', 'w').write('\n'.join(sorted(touched)))
print(f'{done} of {len(keys)} tiles levelled; {len(touched)} chunks touched')
