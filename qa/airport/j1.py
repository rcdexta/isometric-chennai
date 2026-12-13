"""j1, 10 Dec 2026: two faults of the repainted airport (v70), fixed in code, at no cost.

1. West of the Adyar, runway 12/30 carried a row of long grey blocks: wrong building footprints in the drawing, painted as
   hangars. The blocks and their shadows go: the runway band is laid again from a clean stretch of the same runway east of
   the river (column by column, each column moved to the OSM centre line), the grass round it is the airfield's own tone with
   its tufts (as finish's grass_texture makes it), and the diagonal taxiway's mouth is asphalt again.
2. The runway and taxiway N cross the river on one wide deck (OSM way 535357231, aeroway=apron, man_made=bridge), but the art
   showed open water between the two service road bridges at its edges. The deck is laid as apron concrete with the apron's
   10 m slab joints; runway and taxiway N run across it.
The runway's centre line is drawn again over the whole new band, as the art's own motif at a regular pace (a 350 px dash, then
two 33 px dashes, gaps of 42 px). Edge lines and taxiway N's yellow line come with the copied columns.

usage (repo root; system python3):
  python3 qa/airport/j1.py build    the new region -> data/airport2/j1_work/after.npy and pictures; final.npy is not touched
  python3 qa/airport/j1.py apply    saves the region of final.npy to data/airport2/j1_before/, then writes the new region in
  python3 qa/airport/j1.py undo     writes the saved region back into final.npy
  python3 qa/airport/j1.py cut      out/tiles/chennai_ai_x6a3_files (levels 20 to 0, as v70) and data/airport2/j1_cells.txt (nothing is uploaded)"""
import io, json, math, os, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
Image.MAX_IMAGE_PIXELS = None

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); os.chdir(ROOT)
sys.path.insert(0, 'web-app')
from app import proj  # noqa: E402

O, WORK, BEFORE = 'data/airport2', 'data/airport2/j1_work', 'data/airport2/j1_before'
X0, Y0, X1, Y1 = 4608, 8448, 16384, 12544                     # the region, box art px (even, so cls.png lines up)
LUM = np.float32([.299, .587, .114])
ASPH = np.float32([85, 84, 91])
RW = (1064827588, 1064827589, 535357159)                       # runway 12/30: west, its bridge, east
TAXI = (158081452, 383858405, 535357162, 535357161)            # taxiway N west, the diagonal, N on the bridge, N east
DECK, SVC_N, SVC_S = 535357231, 535357236, 535357232
XB0, XB1 = 5290, 15760                                         # the new runway band, box art px
SRC0, SRC_L, FADE = 15950, 568, 32                             # a clean stretch east of the river: columns SRC0 .. SRC0 + SRC_L + FADE
UP, DN = 136, 137                                              # the band's rows above and below the centre line (grass edge included)
TSRC0, TSRC_L = 15420, 448                                     # taxiway N east of the river, for its run across the deck
TUP = 78
DECK_RGB, STAIN_RGB, DECK_PATCH, JOINT = (186, 179, 168), (162, 159, 152), 3.5, 10.0   # j1 pass 2: the deck's concrete
FACE, SH, SDX, SHADE = 18, 40, 20, np.float32([.52, .57, .64])   # the south face's height, its shadow's length and offset (px), its darkening
DASH = ((350, 1), (42, 0), (33, 1), (42, 0), (33, 1), (42, 0)) # the art's centre line motif, east to west


def osm():
    b = json.load(open(f'{O}/box.json')); a = proj.A; bx, by = 2 * b['x0'], 2 * b['y0']
    land = {e['id']: e for e in json.load(open('data_x6/landuse.json'))['elements'] if e.get('geometry')}
    def line(i):
        return [(2 * (a[0] * e + a[1] * n + a[2]) - bx, 2 * (a[3] * e + a[4] * n + a[5]) - by)
                for e, n in (proj.utm(q['lat'], q['lon']) for q in land[i]['geometry'])]
    return line, land


def centre(pts):
    p = sorted(pts); xs, ys = np.array([q[0] for q in p]), np.array([q[1] for q in p])
    return lambda x: np.interp(x, xs, ys)


def build():
    line, land = osm()
    cy = centre([p for i in RW for p in line(i)])
    tn = centre([p for i in (158081452, 535357162, 535357161) for p in line(i) if p[0] > 12000])   # taxiway N's straight run
    F = np.load(f'{O}/final.npy', mmap_mode='r')
    A = np.load(f'{BEFORE}/region.npy') if os.path.exists(f'{BEFORE}/region.npy') else np.array(F[Y0:Y1, X0:X1]); H, W = A.shape[:2]   # always from v70
    # the copied stretches (x 15420 and on) lie outside what j1 changes, so final.npy gives them as v70 had them
    cls = np.asarray(Image.open(f'{O}/cls.png'))[Y0 // 2:Y1 // 2, X0 // 2:X1 // 2].repeat(2, 0).repeat(2, 1)
    yy = np.arange(H)[:, None] + Y0; xx = np.arange(W)[None, :] + X0
    off = yy - np.round(cy(xx))                                 # rows from the runway's centre line
    lum = A @ LUM

    def poly(pts):
        im = Image.new('L', (W, H)); ImageDraw.Draw(im).polygon([(x - X0, y - Y0) for x, y in pts], fill=1); return np.asarray(im) > 0

    # the blocks: what the ground classes call "other", in the strip along the west runway, in parts that touch the band
    near = (xx >= 5250) & (xx <= 12100) & (off > -900) & (off < 300)
    lab, n = ndimage.label((cls == 0) & near)
    hit = np.unique(lab[(np.abs(off) < 110) & (lab > 0)])
    Mb = np.isin(lab, hit[hit > 0])
    # their shadows: dark grass or dark asphalt in parts that touch them
    dark = ((cls == 1) & (lum < 112)) | ((cls == 3) & (lum < 72))
    lab, n = ndimage.label(dark & near)
    hit = np.unique(lab[ndimage.binary_dilation(Mb, iterations=8) & (lab > 0)])
    sz = ndimage.sum(np.ones_like(lab), lab, hit) if len(hit) else []
    Ms = np.isin(lab, [h for h, s in zip(hit, sz) if h > 0 and s > 300])
    # the roofs' painted outlines reach a few px past the footprint: what is not grass right round the blocks goes too
    grassy = (A[..., 1].astype(np.int16) - A[..., 2] > 28) & (lum > 95)
    bandrows = (off >= -UP) & (off <= DN)
    Mx = ndimage.binary_dilation(Mb, iterations=24) & ~grassy & ~bandrows & (cls != 3)
    M = ndimage.binary_dilation(Mb | Ms | Mx, iterations=4)
    print(f'blocks {int(Mb.sum()):,} px, shadows {int(Ms.sum()):,} px, outlines {int((Mx & ~Mb).sum()):,} px', flush=True)

    # the deck between the two service road bridges, which stay as they are
    deck = poly(line(DECK))
    sn, ss = centre(line(SVC_N)), centre(line(SVC_S))
    keep = ((yy - sn(xx) > -64) & (yy - sn(xx) < 28)) | ((yy - ss(xx) > -22) & (yy - ss(xx) < 27))
    D = deck & ~keep
    # the taxiway lanes, as prep() draws them: OSM width, a box per segment and a disc per joint (drawing px there, art px here)
    T = np.zeros((H, W), bool); im = Image.new('L', (W, H)); d = ImageDraw.Draw(im)
    for i in TAXI:
        t = land[i]['tags']; pts = [proj.utm(q['lat'], q['lon']) for q in land[i]['geometry']]
        wd = float(t.get('width', '18').split()[0]); b = json.load(open(f'{O}/box.json')); a = proj.A
        to = lambda e_, n_: (2 * (a[0] * e_ + a[1] * n_ + a[2]) - 2 * b['x0'] - X0, 2 * (a[3] * e_ + a[4] * n_ + a[5]) - 2 * b['y0'] - Y0)
        for (ea, na), (eb, nb) in zip(pts, pts[1:]):
            L = max(1e-6, math.hypot(eb - ea, nb - na)); ux, uy = -(nb - na) / L * wd / 2, (eb - ea) / L * wd / 2
            d.polygon([to(ea + ux, na + uy), to(eb + ux, nb + uy), to(eb - ux, nb - uy), to(ea - ux, na - uy)], fill=1)
        for e_, n_ in pts[1:-1]:
            d.polygon([to(e_ + wd / 2 * math.cos(k * math.pi / 8), n_ + wd / 2 * math.sin(k * math.pi / 8)) for k in range(16)], fill=1)
    T = np.asarray(im) > 0

    out = A.astype(np.float32)
    # 1. grass where the blocks and shadows were, off the band and the taxiways: the local tone (sigma 60), then the tufts
    band = (xx >= XB0) & (xx < XB1) & (off >= -UP) & (off <= DN)
    G = M & ~bandrows & ~T & ~D
    ok = ((cls == 1) & ~M & (lum > 112)).astype(np.float32)
    s8 = (slice(None, None, 8), slice(None, None, 8))
    def nconv(sg):                                              # normalised blur at 1/8: the colour and how much grass it saw
        d_ = ndimage.gaussian_filter(ok[s8], sg)
        return np.stack([ndimage.gaussian_filter((A[..., c].astype(np.float32) * ok)[s8], sg) for c in range(3)], -1) / np.maximum(d_, 1e-9)[..., None], d_
    (t1, d1), (t2, d2), (t3, _) = nconv(7.5), nconv(25), nconv(75)   # 60, 200 and 600 px: far inside the blocks only the wider ones see grass
    w1, w2 = np.clip(d1 / .05, 0, 1)[..., None], np.clip(d2 / .05, 0, 1)[..., None]
    tone = w1 * t1 + (1 - w1) * (w2 * t2 + (1 - w2) * t3)
    tone = np.stack([ndimage.zoom(tone[..., c], 8, order=1)[:H, :W] for c in range(3)], -1)
    bank = np.load(f'{O}/grass_bank.npy'); win = np.sqrt(np.outer(np.hanning(256), np.hanning(256))).astype(np.float32)[..., None]
    tuft = np.zeros((H, W, 3), np.float32)
    gy, gx = np.nonzero(G)
    for ny in range(((Y0 + gy.min()) // 128 - 2) * 128, Y0 + gy.max() + 256, 128):
        for nx in range(((X0 + gx.min()) // 128 - 2) * 128, X0 + gx.max() + 256, 128):
            p0, p1, q0, q1 = max(Y0, ny), min(Y1, ny + 256), max(X0, nx), min(X1, nx + 256)
            if p1 <= p0 or q1 <= q0: continue
            k = ((ny // 128 + 7) * 73856093 ^ (nx // 128 + 7) * 19349663) % len(bank)
            tuft[p0 - Y0:p1 - Y0, q0 - X0:q1 - X0] += (bank[k] * win)[p0 - ny:p1 - ny, q0 - nx:q1 - nx]
    # the tufts as strong as the grass round about: rms of the fine detail (sigma 3) of plain grass near the blocks, block median
    r_f = float(np.mean([np.sqrt(((d @ LUM) ** 2).mean()) for d in bank]))
    plain_ = (cls == 1) & near & ~ndimage.binary_dilation(M, iterations=40) & (lum > 112) & (lum < 160)
    hp = lum - ndimage.gaussian_filter(lum, 3)
    hb_, wb_ = H // 64, W // 64
    e2 = (hp[:hb_ * 64, :wb_ * 64] ** 2).reshape(hb_, 64, wb_, 64).mean((1, 3)); okb = plain_[:hb_ * 64, :wb_ * 64].reshape(hb_, 64, wb_, 64).mean((1, 3)) > .95
    k_ = float(np.clip(np.sqrt(np.median(e2[okb])) / r_f, .2, 1.0)); print(f'tufts at {k_:.2f} of the bank (round about rms {np.sqrt(np.median(e2[okb])):.1f})', flush=True)
    wg = ndimage.gaussian_filter(G.astype(np.float32), 1.5)[..., None]
    out = out + (np.clip(tone + tuft * k_, 0, 255) - out) * wg
    # the blocks' soft shadow edge, outside the mask: lift the grass to its tone where it is darker, keep its texture
    ring = ndimage.binary_dilation(M, iterations=110) & ~M & (cls == 1) & ~bandrows
    lo = ndimage.gaussian_filter(out @ LUM, 6); tl = tone @ LUM
    lift = np.clip(tl - lo - 4, 0, 40) * ndimage.gaussian_filter(ring.astype(np.float32), 4)
    out = out + (lift / np.maximum(lo, 1))[..., None] * out * ring[..., None]
    del tone, tuft, wg, lo, tl, lift, hp
    # the blocks' soft shadow on the grass below the band (x 6000 to 9400, up to 12 darker): lifted to the grass round about
    zr = np.nonzero(((xx >= 6000) & (xx < 9400) & (off > DN) & (off < 440)).any(1))[0]; q0, q1 = zr.min(), zr.max() + 1
    o = out[q0:q1]; gl = o @ LUM; of = off[q0:q1]; xs = xx[0]
    gm = ((o[..., 1] - o[..., 2] > 28) & (gl > 95) & (gl < 175)).astype(np.float32)
    ref = float(np.median(gl[(gm > 0) & (of > 450)])) if ((gm > 0) & (of > 450)).any() else 135.2
    smg = ndimage.gaussian_filter(gl * gm, 14) / np.maximum(ndimage.gaussian_filter(gm, 14), 1e-3)
    zone = ((xs >= 6000) & (xs < 9400))[None, :] & (of > DN) & (of < 420) & ~T[q0:q1]
    wz = ndimage.gaussian_filter(zone.astype(np.float32), 8) * zone
    gain = 1 + (np.clip(ref / np.maximum(smg, 1), 1, 1.15) - 1) * wz * (gl > 95)
    out[q0:q1] = o * gain[..., None]; print(f'west shadow: grass lifted to {ref:.1f}, at most x{gain.max():.3f}', flush=True)
    del o, gl, gm, smg, zone, wz, gain

    # 2. the deck: weathered concrete like the aprons round about (soft patches, grey stains with stippled edges), 10 m slab
    #    joints (in ground metres, so they line up with the airport's own), a parapet on both river edges, the south face lit
    #    and its shadow on the water to the bottom right (the art's light), the north service road as asphalt (it was see-through)
    b = json.load(open(f'{O}/box.json')); a = proj.A
    dy_, dx_ = np.nonzero(D); r0_, r1_, c0_, c1_ = dy_.min(), dy_.max() + 1, dx_.min(), dx_.max() + 1
    rng = np.random.default_rng(10); rng.normal(0, 1.4, (r1_ - r0_, c1_ - c0_, 1))   # the first pass's draw: the noise after it stays the same
    i16 = A.astype(np.int16); water = (i16[..., 2] - i16[..., 0] > 40) & (i16[..., 1] - i16[..., 0] > 25)
    rel_n = yy - sn(xx)
    road = deck & (rel_n > -44) & (rel_n < -20) & (i16[..., 2] - i16[..., 0] > 15)
    Dn = D | (deck & water & ~road)                            # with the water left between the deck and the service bridges
    dy_, dx_ = np.nonzero(Dn); R0, R1, C0, C1 = dy_.min(), dy_.max() + 1, dx_.min(), dx_.max() + 1; h, w = R1 - R0, C1 - C0
    g = np.random.default_rng(11)
    def field(sg):                                              # smooth noise, std 1, about sg art px across, made at 1/8
        n_ = ndimage.zoom(ndimage.gaussian_filter(g.normal(0, 1, (h // 8 + 2, w // 8 + 2)), sg / 8), 8, order=1)[:h, :w]
        return (n_ - n_.mean()) / n_.std()
    patch = .5 * field(40) + .7 * field(120) + .5 * field(360); patch /= patch.std()
    st = .7 * field(24) + .6 * field(70); st /= st.std()
    c = np.float32(DECK_RGB) + (DECK_PATCH * patch)[..., None] * np.float32([1.05, 1, .9])
    s_ = st + g.uniform(-.28, .28, (h, w)); al = np.where(s_ > 1.3, .4 + .3 * np.clip((st - 1.3) / .7, 0, 1), 0)[..., None]
    c = c * (1 - al) + np.float32(STAIN_RGB) * al; del s_, al, st, patch
    c += g.normal(0, 1.8, (h, w, 1)).astype(np.float32); c[g.random((h, w)) < .03] -= 9
    Xd = (xx[:, C0:C1] + 2 * b['x0']) / 2.0 + .25; Yd = (yy[R0:R1] + 2 * b['y0']) / 2.0 + .25
    u = (Xd - a[2]) / 4.0; v = (Yd - a[5]) / -2.0; e_, n_ = (u + v) / 2, (v - u) / 2
    jd = np.minimum(np.abs((e_ + 5) % 10 - 5), np.abs((n_ + 5) % 10 - 5)) / .13975   # px to the nearest joint (0.14 m per px across a line)
    c -= (JOINT * np.exp(-(jd / 1.5) ** 2))[..., None]; del Xd, Yd, u, v, e_, n_, jd
    out[R0:R1, C0:C1] = np.where(Dn[R0:R1, C0:C1, None], c, out[R0:R1, C0:C1])
    lr = A[road] @ LUM; out[road] = lr[:, None] + np.float32([0, -1, 6])
    LIP, OUTL = np.float32([214, 208, 196]), np.float32([74, 82, 88])
    # the north parapet: a light kerb just outside the service road's outer railing, where water was
    for x in range(C0, C1):
        y = int(round(sn(x + X0))) - Y0; col = water[y - 80:y - 40, x]
        if not deck[:, x].any() or col.all() or not col[0]: continue
        top = y - 80 + int(np.argmin(col))                     # the railing's first row
        if not (y - 66 <= top <= y - 50): continue
        for r, cc in ((top - 1, LIP), (top - 2, LIP), (top - 3, LIP * .97), (top - 4, OUTL)):
            if water[r, x]: out[r, x] = cc
    # the south edge: a light lip on the deck's edge, the face below it, then its shadow on the water
    pts = line(DECK); xsw = int(round(max(pts, key=lambda q: q[1])[0])) - X0   # the south edge runs from the lowest corner east
    cols = np.nonzero(deck.any(0))[0]; cols = cols[cols >= xsw]; bot = H - 1 - np.argmax(deck[::-1, cols], 0)
    slope = np.polyfit(cols, bot, 1)[0]
    bot_at = lambda x: np.interp(x, cols, bot) if x <= cols.max() else bot[-1] + slope * (x - cols.max())
    for x, bt in zip(cols, bot):
        out[bt - 1:bt + 1, x] = LIP
        for i in range(FACE):
            r = bt + 1 + i
            if not water[r, x]: continue
            f = (.5 if i < 2 else .7 - .1 * i / FACE) - (.06 if (x + X0) % 88 < 2 else 0)   # the lip's shadow, then the face, darker down
            out[r, x] = np.float32(DECK_RGB) * f + g.normal(0, 1.2)
        if water[bt + FACE, x]: out[bt + FACE, x] = OUTL * .8
    for x in range(cols.min() + SDX, min(W, cols.max() + SDX + 1)):
        top = int(round(bot_at(x))) + FACE + 1; n_ = SH - 6 + int(g.integers(0, 7))
        for i in range(n_):
            r = top + i
            if r < H and water[r, x] and not deck[r, x]:
                f = SHADE * (.92 if i < 3 else 1) if (i < n_ - 4 or g.random() < .5) else 1
                out[r, x] = A[r, x] * f

    # 3. the runway band, column by column from the clean stretch east of the river, its centre rows cleaned
    sy0 = int(round(cy(SRC0 + SRC_L + FADE))) - UP - 20; sy1 = int(round(cy(SRC0))) + DN + 20
    S = np.array(F[sy0:sy1, SRC0:SRC0 + SRC_L + FADE]).astype(np.float32)
    def column(sx):
        y = int(round(cy(sx))) - sy0; c = S[y - UP:y + DN + 1, sx - SRC0].copy()
        c[UP - 4:UP + 6] = S[y + 10 - 4:y + 10 + 6, sx - SRC0]   # no centre line
        return c
    for x in range(XB0, XB1):
        k = x - XB0; t = k % SRC_L; c = column(SRC0 + t)
        if t < FADE and k >= SRC_L: f = t / FADE; c = c * f + column(SRC0 + SRC_L + t) * (1 - f)
        y = int(round(cy(x))) - Y0; r0 = y - UP
        rows = np.arange(r0, r0 + UP + DN + 1); m = (rows >= 0) & (rows < H)
        inner = np.abs(rows - y) <= 133                         # on the deck, the band's own rows only (no grass edge)
        use = m & (inner | ~D[np.clip(rows, 0, H - 1), x - X0])
        f = min(1.0, (x - XB0 + 1) / 16, (XB1 - x) / 32)        # into the old paint at both ends
        out[rows[use], x - X0] = c[use] * f + out[rows[use], x - X0] * (1 - f)
    # the taxiway's mouth: no edge line and no gravel there, the band runs into the taxiway as plain asphalt
    mouth = T[np.clip(np.round(cy(xx[0])).astype(int) - Y0 + DN + 10, 0, H - 1), np.arange(W)] & (xx[0] >= XB0) & (xx[0] < XB1)
    for x in np.nonzero(mouth)[0]:
        y = int(round(cy(x + X0))) - Y0
        out[y + 98:y + DN + 1, x] = out[y + 58:y + DN - 39, x]

    # 4. taxiway N across the deck, from its own run east of the river (yellow centre line included)
    ty0 = int(round(tn(TSRC0 + TSRC_L))) - TUP - 10; ty1 = int(round(tn(TSRC0))) + TUP + 10
    TS = np.array(F[ty0:ty1, TSRC0:TSRC0 + TSRC_L]).astype(np.float32)
    for x in range(13150, 15420):
        sx = TSRC0 + (x - 13150) % TSRC_L; ys = int(round(tn(sx))) - ty0; c = TS[ys - TUP:ys + TUP + 1, sx - TSRC0]
        y = int(round(tn(x))) - Y0; rows = np.arange(y - TUP, y + TUP + 1)
        use = (np.abs(rows - y) <= 75) & D[rows, x - X0]
        out[rows[use], x - X0] = c[use]

    # 5. asphalt where the blocks covered a taxiway, then the yellow line of the diagonal taxiway into the runway's centre
    ta = M & T & ~band & ~D
    out[ta] = ASPH + rng.normal(0, .8, (int(ta.sum()), 1)).astype(np.float32)
    im = Image.new('L', (W, H)); dl = ImageDraw.Draw(im)
    dl.line([(x - X0, y - Y0) for x, y in line(383858405)], fill=1, width=2)
    yl = (np.asarray(im) > 0) & (M | band) & ~D
    out[yl] = np.float32([224, 186, 92])

    # 6. the runway's centre line, east to west from the art's own long dash at x 15771
    x, i = 15729, 0
    while x > XB0:
        L_, on = DASH[i % len(DASH)]
        if on:
            for xc in range(max(XB0, x - L_), x):
                y = int(round(cy(xc))) - Y0; out[y, xc - X0] = 250; out[y - 1, xc - X0] = out[y - 1, xc - X0] * .5 + 125
        x -= L_; i += 1

    after = np.clip(out, 0, 255).astype(np.uint8)
    np.save(f'{WORK}/after.npy', after)
    ch = np.any(after != A, -1); print(f'changed {int(ch.sum()):,} px', flush=True)
    for name, (x0, y0, w, h, s) in {'after_west': (4200 - X0, 8600 - Y0, 9400, 4200, 4), 'after_river': (11500 - X0, 8448 - Y0, 4884, 4096, 4),
                                    'after_junction': (8900 - X0, 9900 - Y0, 1600, 1000, 1), 'after_deck_zoom': (12800 - X0, 9700 - Y0, 2900, 2100, 2)}.items():
        x0 = max(0, x0); Image.fromarray(after[y0:y0 + h:s, x0:x0 + w:s]).save(f'{WORK}/{name}.png')
        Image.fromarray(A[y0:y0 + h:s, x0:x0 + w:s]).save(f'{WORK}/{name.replace("after", "before")}.png')


def apply():
    after = np.load(f'{WORK}/after.npy'); F = np.load(f'{O}/final.npy', mmap_mode='r+')
    os.makedirs(BEFORE, exist_ok=True)
    if not os.path.exists(f'{BEFORE}/region.npy'):
        np.save(f'{BEFORE}/region.npy', np.array(F[Y0:Y1, X0:X1])); json.dump({'x0': X0, 'y0': Y0, 'x1': X1, 'y1': Y1}, open(f'{BEFORE}/region.json', 'w'))
    old = np.load(f'{BEFORE}/region.npy', mmap_mode='r'); assert old.shape == after.shape
    F[Y0:Y1, X0:X1] = after; F.flush(); print('written into final.npy; the old region is in', BEFORE)


def undo():
    F = np.load(f'{O}/final.npy', mmap_mode='r+'); F[Y0:Y1, X0:X1] = np.load(f'{BEFORE}/region.npy'); F.flush(); print('final.npy is back to v70 there')


# ---------------------------------------------------------------- tiles: as qa/airport/cut.py, against the v70 art
OUT, NAME, LIVE_A2 = 'out/tiles/chennai_ai_x6a3_files', 'chennai_ai_x6_files', 'out/tiles/chennai_ai_x6a2_files'
HOST, UA, TILE = 'https://tiles.pixelchennai.com/tiles/' + NAME, {'User-Agent': 'pixel-map-research/0.1'}, 512
WD, HD = 621702, 439344
LMAX = math.ceil(math.log2(max(WD, HD)))


def dims(level): f = 2 ** (LMAX - level); return math.ceil(WD / f), math.ceil(HD / f)


def webp(img, level, tx, ty):
    p = f'{OUT}/{level}/{tx}_{ty}.webp'; os.makedirs(os.path.dirname(p), exist_ok=True); img.save(p, 'WEBP', quality=86, method=4)


def live(level, tx, ty):
    """the tile live now (v70): i1's own where i1 changed it, else the copy read before v70 (unchanged by it), else the host"""
    p = f'{LIVE_A2}/{level}/{tx}_{ty}.webp'
    if os.path.exists(p): return Image.open(p)
    p = f'{O}/cache/pyr/{level}/{tx}_{ty}.webp'
    if level == LMAX and os.path.exists(f'{O}/cache/{NAME}/{tx}_{ty}.webp'): p = f'{O}/cache/{NAME}/{tx}_{ty}.webp'
    if os.path.exists(p): return Image.open(p) if os.path.getsize(p) else None
    os.makedirs(os.path.dirname(p), exist_ok=True)
    for i in range(4):
        try:
            data = urllib.request.urlopen(urllib.request.Request(f'{HOST}/{level}/{tx}_{ty}.webp', headers=UA), timeout=30).read()
            open(p + '.part', 'wb').write(data); os.replace(p + '.part', p); return Image.open(io.BytesIO(data))
        except urllib.error.HTTPError as ex:
            if ex.code == 404: open(p, 'wb').close(); return None
        except Exception: pass
        time.sleep(1 + i)
    raise RuntimeError(f'could not read live tile {level}/{tx}_{ty}')


def parent(level, tx, ty):
    lw, lh = dims(level); tw, th = min(TILE, lw - tx * TILE), min(TILE, lh - ty * TILE); kids = {}
    for dx in (0, 1):
        for dy in (0, 1):
            p = f'{OUT}/{level + 1}/{tx * 2 + dx}_{ty * 2 + dy}.webp'
            im = Image.open(p) if os.path.exists(p) else live(level + 1, tx * 2 + dx, ty * 2 + dy)
            if im is not None: kids[dx, dy] = im
    if not kids: return None
    big = Image.new('RGBA', (tw * 2, th * 2), (0, 0, 0, 0))
    for (dx, dy), im in kids.items(): big.paste(im.convert('RGBA'), (dx * TILE, dy * TILE))
    im = big.resize((tw, th), Image.BOX)
    return im.convert('RGB') if np.asarray(im)[..., 3].min() == 255 else im


def cut():
    t0 = time.time(); b = json.load(open(f'{O}/box.json'))
    new = np.load(f'{O}/final.npy', mmap_mode='r'); old = np.load(f'{BEFORE}/region.npy', mmap_mode='r')
    c0, r0 = 2 * b['x0'] // TILE, 2 * b['y0'] // TILE
    tiles = set()
    for r in range(Y0 // TILE, -(-Y1 // TILE)):
        for c in range(X0 // TILE, -(-X1 // TILE)):
            ya, yb, xa, xb = max(Y0, r * TILE), min(Y1, (r + 1) * TILE), max(X0, c * TILE), min(X1, (c + 1) * TILE)
            if not np.array_equal(new[ya:yb, xa:xb], old[ya - Y0:yb - Y0, xa - X0:xb - X0]): tiles.add((r, c))
    def one(rc):
        r, c = rc; webp(Image.fromarray(np.asarray(new[r * TILE:(r + 1) * TILE, c * TILE:(c + 1) * TILE])), LMAX, c0 + c, r0 + r); return (c0 + c, r0 + r)
    with ThreadPoolExecutor(8) as ex: done = {LMAX: set(ex.map(one, sorted(tiles)))}
    print(f'level {LMAX}: {len(done[LMAX])} tiles differ from v70; {time.time() - t0:.0f} s', flush=True)
    for level in range(LMAX - 1, -1, -1):
        def up(a):
            im = parent(level, *a)
            if im is not None: webp(im, level, *a); return a
        with ThreadPoolExecutor(12) as ex: done[level] = {t for t in ex.map(up, sorted({(x // 2, y // 2) for x, y in done[level + 1]})) if t}
    json.dump({str(l): sorted(f'{x}_{y}' for x, y in ts) for l, ts in done.items()}, open(f'{OUT}/tiles.json', 'w'))
    cells = sorted({(x * TILE // 4096, y * TILE // 4096) for x, y in done[LMAX]})
    open(f'{O}/j1_cells.txt', 'w').write(' '.join(f'{c}_{r}' for c, r in cells) + '\n')
    print(f'{sum(map(len, done.values()))} tiles in {OUT}, levels {LMAX} to 0; {len(cells)} cells in {O}/j1_cells.txt; {time.time() - t0:.0f} s')


if __name__ == '__main__':
    {'build': build, 'apply': apply, 'undo': undo, 'cut': cut}[sys.argv[1]]()
