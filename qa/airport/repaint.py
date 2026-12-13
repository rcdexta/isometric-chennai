"""Repaint Chennai airport with Nano Banana, from the live tiles (Dec 2026).

The live airport carries the plain drawing's flaws, painted in: the main terminal's tan roof read as a dirt lot, apartment
windows on the terminals, aircraft and vans painted onto the aprons, one flat lime grass. This tool repaints the airport only.
Its region R is what the drawing shows as airfield grass, apron, runway and taxiway, the airport's own buildings, and what
those enclose, inside the OpenStreetMap outline of the airport, never water. The landside roads, hotel and metro station stay.
Squares of 2048 art px (1024 px of drawing) overlap by a quarter. A first pass paints every other square; a second pass fills
between them with the first pass's art in its border strips, as the map pipeline does. The brief is prompt.txt beside this
file. No planes are painted: the flights layer draws them live.

usage (repo root; system python3, which has scipy and google-genai):
  python3 qa/airport/repaint.py prep                       fetch the live drawing and art of the airport, make R, squares, canvas
  python3 qa/airport/repaint.py paint N [X0 Y0 X1 Y1]      paint up to N squares (pass 0 first), only squares inside the art px box
  python3 qa/airport/repaint.py look X Y                   before and after pictures at three zooms around art px X Y
  python3 qa/airport/repaint.py fix X Y [X Y ...]           repaint the middle of a 2048 art px window around each point, in order
  python3 qa/airport/repaint.py redo region X0 Y0 X1 Y1 ... | redo run [N]   the built-up parts again, in order (see redo)
  python3 qa/airport/repaint.py patch NAME X Y             Nano Banana 3 repaints the white of patches/NAME_mask.png in the 2048 art px
                                                           window centred on art px X Y, as patches/NAME_note.txt says; finish lays it
  python3 qa/airport/repaint.py finish                     the composite made into the final art (final.npy): grass levelled, stripes, hangars
  python3 qa/airport/repaint.py replay                     after prep: lay every saved answer again, free (levelling or blend changes)
Everything goes to data/airport2/ (gitignored). Every request is written to data/airport2/ledger.jsonl first, and paint stops
before the true paid spend since wave 90 would pass rc's ceiling of $195 (set 7 Dec 2026). The Gemini key comes from the
environment and is never printed."""
import base64, io, json, os, sys, time, urllib.error, urllib.request, warnings
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage
Image.MAX_IMAGE_PIXELS = None   # the airport's own masks are larger than PIL's guard against hostile files

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); os.chdir(ROOT)
sys.path.insert(0, 'web-app')
from app import proj  # noqa: E402

OUT, HERE = 'data/airport2', os.path.dirname(os.path.abspath(__file__))
TILES, UA = 'https://tiles.pixelchennai.com/tiles', {'User-Agent': 'pixel-map-research/0.1'}
ART, PLAIN = ('chennai_ai_x6_files', 20), ('chennai_x6b_files', 19)
PAID_BEFORE, CAP, COST = 169.33, 195.0, 2 * 99.19 / 3356     # true paid since wave 90 before this tool; rc's ceiling; one direct 2K call
AIRPORT = 23633604                                            # OSM way: Chennai International Airport
AIRFIELD, APRON = (195, 201, 154), (180, 177, 169)            # render.py's flat airport colours
GREENS = (AIRFIELD, (156, 199, 122), (136, 185, 104), (143, 203, 108), (179, 215, 147))   # every flat green of the drawing
WATER = ((63, 143, 184), (79, 158, 196), (102, 179, 207), (94, 168, 200))
# one colour per ground class for the whole airport, the median each square is levelled to (cls.png: 1 grass, 2 apron,
# 3 runway and taxiway, 4 terminal roof). Grass and roof are the first pilot's own medians, the apron a step darker than its near-white
TARGET = {1: (142, 144, 82), 2: (194, 191, 182), 3: (86, 84, 90), 4: (192, 194, 188)}
NAMES = {1: 'grass', 2: 'apron', 3: 'asphalt', 4: 'roof'}
S, P = 1024, 768                                              # square and pitch, drawing px
EDGE = ('The {sides} border strips of the input (25% wide) are ALREADY finished art from neighbouring tiles. Continue them '
        'seamlessly where they meet the centre, and redraw the whole centre, which is still a flat placeholder, in the same rich '
        'detail. Match the palette, lighting, pixel scale, outline style and density of detail of those finished borders exactly.')


def jload(name, default=None):
    p = f'{OUT}/{name}'
    return json.load(open(p)) if os.path.exists(p) else default


def jsave(name, d):
    json.dump(d, open(f'{OUT}/{name}.tmp', 'w')); os.replace(f'{OUT}/{name}.tmp', f'{OUT}/{name}')


def dpx(lat, lon):
    """latitude and longitude to drawing px (half the art px)"""
    e, n = proj.utm(lat, lon); a = proj.A
    return a[0] * e + a[1] * n + a[2], a[3] * e + a[4] * n + a[5]


def fetch(layer, x0, y0, w, h):
    """the live layer's pixels in a box of its own px, from tiles cached under data/airport2/cache"""
    name, lvl = layer; out = np.zeros((h, w, 3), np.uint8)

    def one(cr):
        c, r = cr; p = f'{OUT}/cache/{name}/{c}_{r}.webp'
        for i in range(4):
            if os.path.exists(p): break
            try:
                data = urllib.request.urlopen(urllib.request.Request(f'{TILES}/{name}/{lvl}/{c}_{r}.webp', headers=UA), timeout=30).read()
                os.makedirs(os.path.dirname(p), exist_ok=True); open(p + '.part', 'wb').write(data); os.replace(p + '.part', p)
            except Exception:
                time.sleep(2 * (i + 1))
        return cr, (np.asarray(Image.open(p).convert('RGB')) if os.path.exists(p) else None)
    cells = [(c, r) for r in range(y0 // 512, (y0 + h - 1) // 512 + 1) for c in range(x0 // 512, (x0 + w - 1) // 512 + 1)]
    with ThreadPoolExecutor(16) as ex:
        for (c, r), a in ex.map(one, cells):
            if a is None: print('missing tile', name, c, r); continue
            ax, ay = c * 512 - x0, r * 512 - y0
            sx, sy = max(0, -ax), max(0, -ay); ex_, ey = min(a.shape[1], w - ax), min(a.shape[0], h - ay)
            out[ay + sy:ay + ey, ax + sx:ax + ex_] = a[sy:ey, sx:ex_]
    return out


def near(a, col, tol):
    return np.abs(a.astype(np.int16) - np.array(col, np.int16)).max(-1) <= tol


def prep():
    land = json.load(open('data_x6/landuse.json'))['elements']; bld = json.load(open('data_x6/buildings.json'))['elements']
    ring = [dpx(p['lat'], p['lon']) for p in next(e for e in land if e['id'] == AIRPORT)['geometry']]
    xs, ys = [x for x, _ in ring], [y for _, y in ring]
    x0, y0 = int(min(xs)) // 512 * 512 - 512, int(min(ys)) // 512 * 512 - 512       # drawing px, on the tile grid
    w, h = -(-(int(max(xs)) + 512 - x0) // 512) * 512, -(-(int(max(ys)) + 512 - y0) // 512) * 512
    print(f'airport box: drawing px {x0} {y0} {w} x {h}, art px {2 * x0} {2 * y0} {2 * w} x {2 * h}')
    os.makedirs(OUT, exist_ok=True)

    def mask(polys):
        im = Image.new('L', (w, h)); d = ImageDraw.Draw(im)
        for p in polys: d.polygon([(x - x0, y - y0) for x, y in p], fill=255)
        return np.asarray(im) > 0
    plain = fetch(PLAIN, x0, y0, w, h); Image.fromarray(plain).save(f'{OUT}/plain.png')
    aero = mask([ring])
    # runways and taxiways mapped as centre lines get their width, as render.py gives them: a box per segment, a disc per joint
    lanes = []
    for e in land:
        t = e.get('tags', {})
        if t.get('aeroway') not in ('runway', 'taxiway', 'stopway') or not e.get('geometry'): continue
        pts = [proj.utm(p['lat'], p['lon']) for p in e['geometry']]
        try: wd = float(t.get('width', '').split()[0])
        except (ValueError, IndexError): wd = 45.0 if t['aeroway'] == 'runway' else 18.0
        a = proj.A; to = lambda e_, n_: (a[0] * e_ + a[1] * n_ + a[2], a[3] * e_ + a[4] * n_ + a[5])
        for (ea, na), (eb, nb) in zip(pts, pts[1:]):
            L = max(1e-6, ((eb - ea) ** 2 + (nb - na) ** 2) ** .5); ux, uy = -(nb - na) / L * wd / 2, (eb - ea) / L * wd / 2
            lanes.append([to(ea + ux, na + uy), to(eb + ux, nb + uy), to(eb - ux, nb - uy), to(ea - ux, na - uy)])
        for e_, n_ in pts[1:-1]:
            lanes.append([to(e_ + wd / 2 * np.cos(k * np.pi / 8), n_ + wd / 2 * np.sin(k * np.pi / 8)) for k in range(16)])
    runway = mask(lanes)
    foot = mask([[dpx(p['lat'], p['lon']) for p in e['geometry']] for e in bld + land
                 if e.get('tags', {}).get('aeroway') in ('terminal', 'hangar', 'tower') and e.get('geometry')])
    build = foot.copy()
    for dy in range(4, 196, 4): build[:-dy] |= foot[dy:]     # up to 40 m of wall above the footprint (4.8 drawing px a metre)
    water = np.logical_or.reduce([near(plain, c, 3) for c in WATER])
    # the drawing paints the whole outline airfield-coloured, landside gaps too: leave out the strip between the GST road and the
    # terminals' fronts (forecourts, car parks, hotel, staff quarters), from the cargo terminal to Terminal 2, then add the airport's
    # own buildings back. The road's line is read off the live map (art px (203480, 240000) to (199800, 248192)).
    p0 = np.array([101740.0, 120000.0]); d = np.array([99900.0, 124096.0]) - p0; d /= np.hypot(*d); nrm = np.array([d[1], -d[0]])
    if nrm[0] > 0: nrm = -nrm                                   # the normal that points from the road into the airport
    ss = [((np.array(dpx(q['lat'], q['lon'])) - p0) @ d) for e in land if e.get('tags', {}).get('aeroway') == 'terminal' for q in e['geometry']]
    xx, yy = np.arange(x0, x0 + w, dtype=np.float32) - p0[0], np.arange(y0, y0 + h, dtype=np.float32) - p0[1]
    perp = np.add.outer(yy * np.float32(nrm[1]), xx * np.float32(nrm[0])); along = np.add.outer(yy * np.float32(d[1]), xx * np.float32(d[0]))
    landside = (perp < 1300) & (along > min(ss) - 400) & (along < max(ss) + 3000); del perp, along   # past Terminal 2 only city lines the road
    # inside the outline everything else is airside: grass in any green, scrub, small buildings, the perimeter road
    R = ((aero & ~landside) | (build & aero)) & ~water
    R = ndimage.binary_closing(ndimage.binary_opening(R, iterations=2), iterations=4) & aero & ~water
    Image.fromarray(landside.astype(np.uint8) * 255).save(f'{OUT}/landside.png'); del landside
    Image.fromarray(R.astype(np.uint8) * 255).save(f'{OUT}/R.png')
    Image.fromarray(runway.astype(np.uint8) * 255).save(f'{OUT}/runway.png')
    pl16 = plain.astype(np.int16)
    roof = build & R & ((np.abs(pl16 - (172, 148, 126)).sum(-1) < 24) | (np.abs(pl16 - (175, 170, 156)).sum(-1) < 8)); del pl16
    Image.fromarray(roof.astype(np.uint8) * 255).save(f'{OUT}/roof.png')
    # the airfield is drawn in several greens, the park green with a texture up to 27 steps wide: one grass. The opening drops
    # lone tree highlights, the closing fills the texture's last specks
    # (the flat airfield colour gets a tight test: it is exactly 24 steps from the apron's)
    grass = (near(plain, AIRFIELD, 4) | np.logical_or.reduce([near(plain, c, 24) for c in GREENS[1:]])) & R
    grass = ndimage.binary_closing(ndimage.binary_opening(grass, iterations=2), iterations=2) & R
    print(f'R: {R.mean() * 100:.0f}% of the box; roof px {roof.sum():,}; grass px {grass.sum():,}')
    # build is a crude extrusion that also sweeps over open ground behind each pier: solid is what the drawing shows built there
    solid = build & ~(near(plain, APRON, 3) | grass | near(plain, (85, 84, 91), 6))
    apron = near(plain, APRON, 3) & R & ~runway & ~solid
    # jet bridges (18 in OSM) as raised grey corridors 3.5 m wide, roofed 5 m up, behind the terminal where it hides them; and a
    # stand at each bridge or pair of bridges: the aircraft points into the terminal along the frontage's normal, its nose about
    # 7 m ahead of the front door the bridge reaches and its centre line 2 m to the door's right. Saved for the flights layer.
    a = proj.A; u2d = lambda e_, n_: (a[0] * e_ + a[1] * n_ + a[2] - x0, a[3] * e_ + a[4] * n_ + a[5] - y0)
    Mi = np.linalg.inv(np.array([[a[0], a[1]], [a[3], a[4]]], np.float64))   # drawing px to UTM metres
    fu = Mi @ d; out_ = np.array([-fu[1], fu[0]]) / np.hypot(*fu)
    if out_[1] < 0: out_ = -out_                                 # the frontage's normal that points out to the apron (north-west)
    hd = -out_; left = np.array([-hd[1], hd[0]])                  # the parked aircraft's heading and its left side
    footd = ndimage.binary_dilation(foot, iterations=12); jw, jr = Image.new('L', (w, h)), Image.new('L', (w, h))
    dw, drf = ImageDraw.Draw(jw), ImageDraw.Draw(jr); lift = 5 * 4.8; ends = []
    for e in land:
        if e.get('tags', {}).get('aeroway') != 'jet_bridge' or not e.get('geometry'): continue
        pts = [np.array(proj.utm(q['lat'], q['lon'])) for q in e['geometry']]
        at = lambda q: footd[int(min(h - 1, max(0, u2d(*q)[1]))), int(min(w - 1, max(0, u2d(*q)[0])))]
        if at(pts[-1]) and not at(pts[0]): pts = pts[::-1]          # root at the terminal first, the door end last
        for qa, qb in zip(pts, pts[1:]):
            v = qb - qa; v = v / max(1e-6, np.hypot(*v)); side = np.array([-v[1], v[0]]) * 1.75
            poly = [u2d(*(qa + side)), u2d(*(qb + side)), u2d(*(qb - side)), u2d(*(qa - side))]
            for dy in range(int(lift)): dw.polygon([(px_, py_ - dy) for px_, py_ in poly], fill=255)
            drf.polygon([(px_, py_ - lift) for px_, py_ in poly], fill=255)
        ends.append(pts[-1])
    stands = []
    for q in sorted(ends, key=lambda q: float(q @ out_)):        # nearest the terminal first: a pair's front door leads
        if any(np.hypot(*(q - s_['door'])) < 22 for s_ in stands): continue
        stands.append({'door': q, 'nose': q - 2 * left + 7 * hd})
    # the drawing shows each bridge as a cream footpath on the ground under it, inside the crude extrusion too: that ground is the
    # bridge's shadow on the apron, and it must not hide the bridge
    raw = (np.asarray(jw) > 0) | (np.asarray(jr) > 0)
    jfoot = near(plain, (215, 206, 177), 14) & ndimage.binary_dilation(raw, iterations=30) & R & ~roof; solid &= ~jfoot
    jb = raw & ~solid; jbr = (np.asarray(jr) > 0) & ~solid; del jw, jr, raw
    jsave('stands.json', [{'nose_utm': [round(float(v), 1) for v in s_['nose']], 'heading_deg': round(float(np.degrees(np.arctan2(hd[1], hd[0]))), 1),
                           'nose_art': [round(2 * (u2d(*s_['nose'])[0] + x0)), round(2 * (u2d(*s_['nose'])[1] + y0))]} for s_ in stands])
    print(f'jet bridges: {len(ends)}, stands: {len(stands)}')
    cls = np.zeros((h, w), np.uint8); cls[grass] = 1; cls[apron] = 2; cls[runway & R & ~solid & near(plain, (85, 84, 91), 10)] = 3; cls[roof] = 4; cls[jb] = 0
    Image.fromarray(cls).save(f'{OUT}/cls.png'); del cls
    # centre lines from OSM, so the painter cannot mistake a taxiway for a runway: a yellow line on every taxiway (1 = 1 px of
    # the painter's input), white dashes 30 m long every 50 m on the runways (2)
    mk = Image.new('L', (w, h)); dr = ImageDraw.Draw(mk)
    for s_ in stands:                                            # 3: a yellow lead-in line 60 m out and a stop bar at the nose
        dr.line([u2d(*s_['nose']), u2d(*(s_['nose'] - 60 * hd))], fill=3, width=1)
        dr.line([u2d(*(s_['nose'] + 1 * hd + 4 * left)), u2d(*(s_['nose'] + 1 * hd - 4 * left))], fill=3, width=1)
    for e in land:
        kind = e.get('tags', {}).get('aeroway')
        if kind not in ('runway', 'taxiway') or not e.get('geometry'): continue
        pts = [proj.utm(p['lat'], p['lon']) for p in e['geometry']]
        if kind == 'taxiway': dr.line([u2d(*q) for q in pts], fill=1, width=1); continue
        for (ea, na), (eb, nb_) in zip(pts, pts[1:]):
            L = ((eb - ea) ** 2 + (nb_ - na) ** 2) ** .5
            for s0 in np.arange(0, L, 50.0):
                f0, f1 = s0 / L, min(s0 + 30, L) / L
                dr.line([u2d(ea + (eb - ea) * f0, na + (nb_ - na) * f0), u2d(ea + (eb - ea) * f1, na + (nb_ - na) * f1)], fill=2, width=2)
    mk = np.asarray(mk); marks = np.where((mk == 3) & apron | (mk > 0) & (mk < 3) & runway & R & ~solid, mk, 0).astype(np.uint8); del mk

    live = np.lib.format.open_memmap(f'{OUT}/live.npy', 'w+', np.uint8, (2 * h, 2 * w, 3))
    canvas = np.lib.format.open_memmap(f'{OUT}/art.npy', 'w+', np.uint8, (2 * h, 2 * w, 3))
    for r0 in range(0, 2 * h, 4096):                       # in bands of 4096 art rows, to keep memory small
        rh = min(4096, 2 * h - r0)
        band = fetch(ART, 2 * x0, 2 * y0 + r0, 2 * w, rh); live[r0:r0 + rh] = band
        up = lambda m: np.repeat(np.repeat(m[r0 // 2:(r0 + rh) // 2], 2, 0), 2, 1)
        base = up(plain); rf = up(roof); base[up(grass)] = TARGET[1]; base[up(apron)] = TARGET[2]   # finished art's colours: no box
        # apron slabs: a joint every 10 m along both ground axes, about a quarter metre wide, in float32 from 1-D float64 parts
        cx_ = np.arange(2 * w) / 2 + x0 - a[2]; cy_ = np.arange(r0, r0 + rh) / 2 + y0 - a[5]
        em = ((Mi[0, 1] * cy_ % 10)[:, None].astype(np.float32) + (Mi[0, 0] * cx_ % 10)[None].astype(np.float32)) % 10
        nm = ((Mi[1, 1] * cy_ % 10)[:, None].astype(np.float32) + (Mi[1, 0] * cx_ % 10)[None].astype(np.float32)) % 10
        joint = up(apron) & ((em < .25) | (nm < .25)); del em, nm
        base[joint] = (184, 181, 172); del joint
        mk_ = up(marks); base[(mk_ == 1) | (mk_ == 3)] = (222, 182, 58); base[mk_ == 2] = (236, 236, 230); del mk_
        base[up(jfoot)] = (164, 161, 154)
        base[up(jb)] = (126, 130, 137); base[up(jbr)] = (212, 212, 207)                   # bridge walls, then roofs
        yy, xx = np.mgrid[r0:r0 + rh, 0:2 * w]; u = (xx + 2 * yy) // 7       # ribs run along the east axis (8, -4)
        rib = np.where((u % 2 == 1)[..., None], np.uint8([194, 193, 188]), np.uint8([206, 204, 197])); rib[u % 14 == 0] = (150, 170, 182)
        base[rf] = rib[rf]
        canvas[r0:r0 + rh] = np.where(up(R)[..., None], base, band)
        print(f'art rows {r0 + rh} of {2 * h}', flush=True)
    live.flush(); canvas.flush(); del canvas
    import shutil; shutil.copyfile(f'{OUT}/art.npy', f'{OUT}/base.npy')   # the placeholder canvas, kept for repaints
    done = np.lib.format.open_memmap(f'{OUT}/done.npy', 'w+', bool, (h, w)); done[:] = ~R; done.flush()
    sq = {}
    for j, sy in enumerate(range(0, h - S + 1, P)):
        for i, sx in enumerate(range(0, w - S + 1, P)):
            f = R[sy:sy + S, sx:sx + S].mean()
            if f >= .03: sq[f'{i}_{j}'] = {'x0': sx, 'y0': sy, 'pass': (i + j) % 2, 'R': round(float(f), 3), 'state': 'todo'}
    jsave('box.json', {'x0': x0, 'y0': y0, 'w': w, 'h': h}); jsave('squares.json', sq)
    print(f'{len(sq)} squares ({sum(1 for s in sq.values() if s["pass"] == 0)} first pass)')


def spent():
    p = f'{OUT}/ledger.jsonl'
    return sum(json.loads(l)['cost'] for l in open(p)) if os.path.exists(p) else 0.0


def nb(img, prompt):
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=os.environ['GEMINI_API_KEY'])  # held in a name: a client nobody holds is closed before the call
    buf = io.BytesIO(); img.save(buf, 'JPEG', quality=94, subsampling=0)
    r = client.models.generate_content(
        model='gemini-nano-banana-2.1', contents=[prompt, types.Part.from_bytes(data=buf.getvalue(), mime_type='image/jpeg')],
        config=types.GenerateContentConfig(response_modalities=['IMAGE'], image_config=types.ImageConfig(aspect_ratio='1:1', image_size='2K')))
    for p in (r.candidates[0].content.parts if r.candidates and r.candidates[0].content else []):
        if p.inline_data: return Image.open(io.BytesIO(p.inline_data.data)).convert('RGB')
    raise RuntimeError('no image in the answer')


def level(new, cls, unf):
    """-> a smooth shift that takes the painter's median colour of each ground class to the airport's one colour for it
    (TARGET), and the classes the painter swapped: grass drawn as apron or apron as grass, in more than half of its pixels"""
    small = new[::2, ::2]; off = np.zeros((S, S, 3), np.float32); wsum = np.zeros((S, S), np.float32); swap = []
    for c, tgt in TARGET.items():
        m = (cls == c) & unf
        if m.sum() < max(2000, .015 * unf.sum()): continue
        px, t = small[m], np.float32(tgt)
        if c in (1, 2) and (np.abs(px - np.float32(TARGET[3 - c])).sum(-1) < np.abs(px - t).sum(-1)).mean() > .5: swap.append(NAMES[c])
        mb = ndimage.gaussian_filter((cls == c).astype(np.float32), 4)
        off += mb[..., None] * np.clip(t - np.median(px, 0), -28, 28); wsum += mb
    field = off / np.maximum(wsum, 1e-6)[..., None] * np.clip(wsum, 0, 1)[..., None]
    return np.repeat(np.repeat(field, 2, 0), 2, 1), swap


def painted(out, old, fin, cls_sq):
    """the painter's answer at art scale, toned to the finished art beside it and levelled per ground class; and any swap"""
    new = np.asarray(out.resize((2 * S, 2 * S), Image.LANCZOS)).astype(np.float32)
    fin2 = np.repeat(np.repeat(fin, 2, 0), 2, 1)
    if fin2.any(): new += np.clip(np.median(old[fin2] - new[fin2], axis=0), -18, 18)    # the painter's tone to the finished art's
    field, swap = level(new, cls_sq, ~fin)
    return new + field, swap


def commit(canvas, done, x, y, old, new, fin):
    """all of the new art where nothing was finished, and a soft band of it over the finished art beside that"""
    fin2 = np.repeat(np.repeat(fin, 2, 0), 2, 1); unf = Image.fromarray((~fin2 * 255).astype(np.uint8))
    wgt = np.clip(2 * np.asarray(unf.filter(ImageFilter.GaussianBlur(12))).astype(np.float32) / 255, 0, 1); wgt[~fin2] = 1
    canvas[2 * y:2 * y + 2 * S, 2 * x:2 * x + 2 * S] = np.clip(old + (new - old) * wgt[..., None], 0, 255).astype(np.uint8)
    done[y:y + S, x:x + S] = True; canvas.flush(); done.flush()


def paint(n, box=None):
    sq, b = jload('squares.json'), jload('box.json')
    canvas, done = np.load(f'{OUT}/art.npy', mmap_mode='r+'), np.load(f'{OUT}/done.npy', mmap_mode='r+')
    cls = np.asarray(Image.open(f'{OUT}/cls.png'))
    prompt0 = open(f'{HERE}/prompt.txt').read().strip(); os.makedirs(f'{OUT}/raw', exist_ok=True)
    inside = lambda s: box is None or (box[0] <= 2 * (b['x0'] + s['x0']) and 2 * (b['x0'] + s['x0'] + S) <= box[2]
                                        and box[1] <= 2 * (b['y0'] + s['y0']) and 2 * (b['y0'] + s['y0'] + S) <= box[3])
    todo = sorted((k for k, s in sq.items() if s['state'] == 'todo' and inside(s)), key=lambda k: (sq[k]['pass'], sq[k]['y0'], sq[k]['x0']))
    for k in todo[:n]:
        s = sq[k]; x, y = s['x0'], s['y0']
        fin = np.array(done[y:y + S, x:x + S])
        if fin.all(): s['state'] = 'done'; jsave('squares.json', sq); continue
        q = S // 4
        sides = [d for d, m in (('left', fin[:, :q]), ('right', fin[:, -q:]), ('top', fin[:q]), ('bottom', fin[-q:])) if m.mean() > .6]
        crop = Image.fromarray(np.array(canvas[2 * y:2 * y + 2 * S, 2 * x:2 * x + 2 * S]))
        inp = crop.resize((S, S), Image.BOX); old = np.asarray(crop).astype(np.float32)
        prompt = prompt0 + ('\n' + EDGE.format(sides=', '.join(sides)) if sides else '')
        res = None
        for attempt in (0, 1):                                  # one more try when the painter swapped grass and apron
            if PAID_BEFORE + spent() + COST > CAP: print(f'stopping: the next call would pass ${CAP:.0f}'); return
            with open(f'{OUT}/ledger.jsonl', 'a') as f: f.write(json.dumps({'t': int(time.time()), 'square': k, 'cost': COST}) + '\n')
            t0 = time.time(); s['tries'] = s.get('tries', 0) + 1
            try: out = nb(inp, prompt)
            except Exception as e: print(f'{k}: failed ({str(e)[:160]})'); jsave('squares.json', sq); continue
            tag = f'{k}_{s["tries"] - 1}'; inp.save(f'{OUT}/raw/{tag}_in.jpg', quality=92); out.save(f'{OUT}/raw/{tag}.png')
            res = painted(out, old, fin, cls[y:y + S, x:x + S])
            if res[1]: print(f'{k}: the painter swapped {res[1]}' + ('; one more try' if attempt == 0 else '; kept and flagged'), flush=True)
            else: break
        if res is None: continue
        commit(canvas, done, x, y, old, res[0], fin)
        s['state'] = 'done'; s['sides'] = sides; s['swap'] = res[1]; jsave('squares.json', sq)
        print(f'{k} pass {s["pass"]} sides {sides or "none"} in {time.time() - t0:.0f} s; spent ${PAID_BEFORE + spent():.2f} of ${CAP:.0f}', flush=True)


def fix_input(X, Y, b, canvas, base, R):
    """a window of 2048 art px around art px (X, Y): its middle half inside the airport put back to the placeholder"""
    x = int(np.clip(X // 2 - b['x0'] - S // 2, 0, b['w'] - S)); y = int(np.clip(Y // 2 - b['y0'] - S // 2, 0, b['h'] - S))
    fin = np.ones((S, S), bool); q = S // 4; fin[q:-q, q:-q] = False; fin |= ~R[y:y + S, x:x + S]
    fin2 = np.repeat(np.repeat(fin, 2, 0), 2, 1)
    inp = np.where(fin2[..., None], np.array(canvas[2 * y:2 * y + 2 * S, 2 * x:2 * x + 2 * S]), np.array(base[2 * y:2 * y + 2 * S, 2 * x:2 * x + 2 * S]))
    return x, y, fin, inp


def fix(points):
    """repaint the middle of a window around each art px point, in order, with the window's current art all round it as
    finished borders: for a fault the first painting left (a patch, a building that changes style from square to square)"""
    b = jload('box.json'); canvas, done = np.load(f'{OUT}/art.npy', mmap_mode='r+'), np.load(f'{OUT}/done.npy', mmap_mode='r+')
    base, cls, R = np.load(f'{OUT}/base.npy', mmap_mode='r'), np.asarray(Image.open(f'{OUT}/cls.png')), np.asarray(Image.open(f'{OUT}/R.png')) > 0
    prompt = open(f'{HERE}/prompt.txt').read().strip() + '\n' + EDGE.format(sides='left, right, top, bottom')
    if os.environ.get('FIX_NOTE'): prompt += '\n' + os.environ['FIX_NOTE']     # a one-off note for these windows only
    for X, Y in points:
        x, y, fin, inp = fix_input(X, Y, b, canvas, base, R)
        if fin.all(): print(f'fix {X} {Y}: nothing of the airport in the middle'); continue
        if PAID_BEFORE + spent() + COST > CAP: print(f'stopping: the next call would pass ${CAP:.0f}'); return
        key = f'fix_{X}_{Y}'; n = len([1 for l in open(f'{OUT}/ledger.jsonl') if json.loads(l)['square'] == key])
        with open(f'{OUT}/ledger.jsonl', 'a') as f: f.write(json.dumps({'t': int(time.time()), 'square': key, 'cost': COST}) + '\n')
        img = Image.fromarray(inp).resize((S, S), Image.BOX); t0 = time.time()
        try: out = nb(img, prompt)
        except Exception as e: print(f'{key}: failed ({str(e)[:160]})'); continue
        img.save(f'{OUT}/raw/{key}_{n}_in.jpg', quality=92); out.save(f'{OUT}/raw/{key}_{n}.png')
        if os.environ.get('FIX_RULE'):                # e.g. grass_only: kept for replay in fix_rules.json
            rules = json.load(open(f'{OUT}/fix_rules.json')) if os.path.exists(f'{OUT}/fix_rules.json') else {}
            rules[key] = [os.environ['FIX_RULE'], None]; jsave('fix_rules.json', rules)
        lay_fix(key, out, canvas, done, b, base, R, cls)
        print(f'{key} in {time.time() - t0:.0f} s; spent ${PAID_BEFORE + spent():.2f} of ${CAP:.0f}', flush=True)


# fix answers judged after the fact: 'drop' = never laid again (it made the spot worse); ('off_roof', box) = laid only off
# the terminal roofs (cls 4), ('grass_only', box) = laid only on grass (cls 1), both only inside the art px box (x0, y0, x1, y1)
# (None = anywhere), the old art kept elsewhere under a 1.5 px feather. fix_rules.json adds the rules given with FIX_RULE.
FIX_RULES = {'fix_197357_244700': 'drop',            # turned a finished glass jet bridge into a solid slab
             # two slab bridges became real bridges, but a new skylight split the roof and a bridge stub was invented below
             'fix_197760_243975': ('off_roof', (0, 0, 10 ** 7, 244380))}


def fix_rule(k):
    extra = json.load(open(f'{OUT}/fix_rules.json')) if os.path.exists(f'{OUT}/fix_rules.json') else {}
    r = FIX_RULES.get(k, extra.get(k))
    return tuple(r) if isinstance(r, list) else r


def lay_fix(k, raw, canvas, done, b, base, R, cls):
    """lay one fix answer (a PIL image) onto the canvas, under its rule in FIX_RULES"""
    X, Y = map(int, k.split('_')[1:3]); x, y, fin, inp = fix_input(X, Y, b, canvas, base, R)
    new, _ = painted(raw, inp.astype(np.float32), fin, cls[y:y + S, x:x + S])
    rule = fix_rule(k)
    if isinstance(rule, tuple):
        c = cls[y:y + S, x:x + S]; keep = np.repeat(np.repeat(c == 4 if rule[0] == 'off_roof' else c != 1, 2, 0), 2, 1)
        X0, Y0, X1, Y1 = rule[1] or (0, 0, 10 ** 7, 10 ** 7); ax, ay = 2 * (b['x0'] + x) + np.arange(2 * S), 2 * (b['y0'] + y) + np.arange(2 * S)
        keep |= ~(((ay >= Y0) & (ay < Y1))[:, None] & ((ax >= X0) & (ax < X1))[None, :])
        keep = ndimage.gaussian_filter(keep.astype(np.float32), 1.5)[..., None]
        cur = np.array(canvas[2 * y:2 * y + 2 * S, 2 * x:2 * x + 2 * S]).astype(np.float32)   # the art as it is, not the input
        new = new * (1 - keep) + cur * keep
    commit(canvas, done, x, y, inp.astype(np.float32), new, fin)


def replay():
    """lay every saved answer again onto a fresh placeholder canvas (run prep first), in the order it was painted: the last
    call per square in the ledger, its newest raw answer. Costs nothing; for changes to levelling or blending."""
    import glob
    sq = jload('squares.json'); canvas, done = np.load(f'{OUT}/art.npy', mmap_mode='r+'), np.load(f'{OUT}/done.npy', mmap_mode='r+')
    cls = np.asarray(Image.open(f'{OUT}/cls.png'))
    keys = [json.loads(l)['square'] for l in open(f'{OUT}/ledger.jsonl')]
    last = {k: i for i, k in enumerate(keys)}
    b, base, R = jload('box.json'), np.load(f'{OUT}/base.npy', mmap_mode='r'), np.asarray(Image.open(f'{OUT}/R.png')) > 0
    newest = lambda k: max(glob.glob(f'{OUT}/raw/{k}_*.png'), key=lambda p: int(p.rsplit('_', 1)[1][:-4]))
    for k in sorted((k for k in last if glob.glob(f'{OUT}/raw/{k}_*.png')), key=last.get):
        if k.startswith('redo_'): continue      # laid again by `redo run`, after this
        if k.startswith('fix_'):
            if fix_rule(k) != 'drop': lay_fix(k, Image.open(newest(k)).convert('RGB'), canvas, done, b, base, R, cls)
            continue
        s = sq[k]; x, y = s['x0'], s['y0']; fin = np.array(done[y:y + S, x:x + S])
        if not fin.all():
            f = max(glob.glob(f'{OUT}/raw/{k}_*.png'), key=lambda p: int(p.rsplit('_', 1)[1][:-4]))
            old = np.array(canvas[2 * y:2 * y + 2 * S, 2 * x:2 * x + 2 * S]).astype(np.float32)
            new, swap = painted(Image.open(f).convert('RGB'), old, fin, cls[y:y + S, x:x + S])
            commit(canvas, done, x, y, old, new, fin); s['swap'] = swap
        s['state'] = 'done'
    for k, s in sq.items():
        if s['state'] == 'todo' and np.array(done[s['y0']:s['y0'] + S, s['x0']:s['x0'] + S]).all(): s['state'] = 'done'
    jsave('squares.json', sq); print('replayed;', sum(s['state'] == 'done' for s in sq.values()), 'of', len(sq), 'squares done')


REDO_EDGE = ('The {sides} parts of the input (up to half of the image) are ALREADY finished art. Continue them seamlessly and '
             'redraw the rest, which is still a flat placeholder, in exactly the same style: the same roof seams running in the '
             'same direction, the same wall and window style, the same concrete, palette, lighting, pixel scale, outline style and '
             'density of detail.')


def grassy(new, cls_sq, unf):
    """-> the largest blob (art px) of green grass the painter put on apron that is still to be painted, and the drawing px
    mask of such blobs over 600 art px, widened by 10 px"""
    a2 = np.repeat(np.repeat((cls_sq == 2) & unf, 2, 0), 2, 1)
    g = a2 & (new[..., 1] - new[..., 2] > 35) & (new[..., 0] - new[..., 1] < 12)
    g = ndimage.binary_opening(g, iterations=3)
    if not g.any(): return 0, np.zeros(cls_sq.shape, bool)
    lab, n = ndimage.label(g); sz = ndimage.sum(g, lab, range(1, n + 1))
    m = np.isin(lab, [i + 1 for i, s_ in enumerate(sz) if s_ > 600]).reshape(S, 2, S, 2).any((1, 3))
    return int(sz.max()), ndimage.binary_dilation(m, iterations=10) & unf


def redo(args):
    """the built-up parts painted again in one ordered pass, so that one style runs across each terminal and apron.
    redo region X0 Y0 X1 Y1 [...]   the region: aprons, roofs and solid buildings (no thin roads or walls) inside the art px
                                    boxes, 16 px round them, in the airport; kept in redo.npy (and redone.npy, all False)
    redo run [N]                    paint up to N more windows: a window of 2048 art px round each 1024 px cell of the region,
                                    in reading order, where the cell is not yet painted in this pass; finished art (outside the
                                    region, or painted earlier in this pass) is its border. Grass painted on apron is not
                                    laid: it stays open, and running `redo run` again paints what is left with full borders. A saved answer for a window is laid
                                    again at no cost (so after replay, run this again). One more try when the painter swaps grass
                                    and apron or paints grass on the apron."""
    b = jload('box.json'); cls = np.asarray(Image.open(f'{OUT}/cls.png')); R = np.asarray(Image.open(f'{OUT}/R.png')) > 0
    h, w = cls.shape
    if args[0] == 'region':
        c0 = ndimage.binary_opening((cls == 0) & R, iterations=8)
        core = R & ((cls == 2) | (cls == 4) | c0)
        lab, n = ndimage.label(core); sz = ndimage.sum(core, lab, range(1, n + 1))
        core = np.isin(lab, [i + 1 for i, s_ in enumerate(sz) if s_ > 20000])
        box = np.zeros((h, w), bool); v = list(map(int, args[1:]))
        for X0, Y0, X1, Y1 in zip(v[::4], v[1::4], v[2::4], v[3::4]):
            box[max(0, Y0 // 2 - b['y0']):max(0, Y1 // 2 - b['y0']), max(0, X0 // 2 - b['x0']):max(0, X1 // 2 - b['x0'])] = True
        reg = ndimage.binary_dilation(core & box, iterations=16) & R & box
        np.save(f'{OUT}/redo.npy', reg); np.save(f'{OUT}/redone.npy', np.zeros((h, w), bool))
        C = S // 2; cells = sum(1 for cy in range(0, h, C) for cx in range(0, w, C) if reg[cy:cy + C, cx:cx + C].sum() >= 2000)
        print(f'redo region: {int(reg.sum()):,} drawing px, {cells} cells, about ${cells * COST:.2f}'); return
    if args[0] == 'keep':           # keep X Y ...: these buildings (art px inside each) keep their art from before the pass
        keep = jload('redo_keep.json', []) + [[int(v) for v in args[i:i + 2]] for i in range(1, len(args), 2)]
        jsave('redo_keep.json', keep); redo_keep(b, cls, R); return
    N = int(args[1]) if len(args) > 1 else 10 ** 6
    reg, redone = np.load(f'{OUT}/redo.npy'), np.load(f'{OUT}/redone.npy')
    canvas, done = np.load(f'{OUT}/art.npy', mmap_mode='r+'), np.load(f'{OUT}/done.npy', mmap_mode='r+')
    base = np.load(f'{OUT}/base.npy', mmap_mode='r')
    prompt0 = open(f'{HERE}/prompt.txt').read().strip(); C = S // 2; q = S // 4; calls = 0
    import glob
    for cy in range(0, h, C):
        for cx in range(0, w, C):
            if (reg[cy:cy + C, cx:cx + C] & ~redone[cy:cy + C, cx:cx + C]).sum() < 2000: continue
            x, y = int(np.clip(cx - q, 0, w - S)), int(np.clip(cy - q, 0, h - S))
            unf = reg[y:y + S, x:x + S] & ~redone[y:y + S, x:x + S]; fin = ~unf
            key = f'redo_{cx}_{cy}'; have = sorted(glob.glob(f'{OUT}/raw/{key}_*.png'), key=lambda p_: int(p_.rsplit('_', 1)[1][:-4]))
            fin2 = np.repeat(np.repeat(fin, 2, 0), 2, 1)
            old = np.array(canvas[2 * y:2 * y + 2 * S, 2 * x:2 * x + 2 * S])
            inp = np.where(fin2[..., None], old, np.array(base[2 * y:2 * y + 2 * S, 2 * x:2 * x + 2 * S]))
            sides = [d for d, m in (('left', fin[:, :q]), ('right', fin[:, -q:]), ('top', fin[:q]), ('bottom', fin[-q:])) if m.mean() > .6]
            prompt = prompt0 + ('\n' + REDO_EDGE.format(sides=', '.join(sides)) if sides else '')
            best = None; t0 = time.time()
            for attempt in (0, 1):
                if have and attempt == 0: out = Image.open(have[-1]).convert('RGB'); tag = 'saved'
                else:
                    if calls >= N: print(f'stopping after {calls} new windows'); return
                    if PAID_BEFORE + spent() + COST > CAP - 1: print(f'stopping: keeping $1 of the ${CAP:.0f} cap'); return
                    n_ = len(have) + attempt
                    with open(f'{OUT}/ledger.jsonl', 'a') as f: f.write(json.dumps({'t': int(time.time()), 'square': key, 'cost': COST}) + '\n')
                    img = Image.fromarray(inp).resize((S, S), Image.BOX)
                    try: out = nb(img, prompt)
                    except Exception as e: print(f'{key}: failed ({str(e)[:160]})'); continue
                    calls += 1; img.save(f'{OUT}/raw/{key}_{n_}_in.jpg', quality=92); out.save(f'{OUT}/raw/{key}_{n_}.png'); tag = 'new'
                new, swap = painted(out, inp.astype(np.float32), fin, cls[y:y + S, x:x + S]); gb, gm = grassy(new, cls[y:y + S, x:x + S], unf)
                bad = bool(swap) or gb > 1500
                if best is None or (not bad) or gb < best[2]: best = (new, swap, gb, tag, gm)
                if not bad or tag == 'saved': break
                print(f'{key}: {"swapped " + str(swap) if swap else ""} grass on apron {gb} px' + ('; one more try' if attempt == 0 else '; kept the better one'), flush=True)
            if best is None: continue
            hold = best[4] if best[2] > 1500 else np.zeros((S, S), bool)   # grass on apron: left open for a later window
            commit(canvas, done, x, y, inp.astype(np.float32), best[0], fin | hold)
            redone[y:y + S, x:x + S] |= unf & ~hold; np.save(f'{OUT}/redone.npy', redone)
            if hold.any(): print(f'{key}: {int(hold.sum()):,} px of apron left open', flush=True)
            left = int((reg & ~redone).sum())
            print(f'{key} ({best[3]}) sides {sides or "none"} in {time.time() - t0:.0f} s; {left:,} px left; spent ${PAID_BEFORE + spent():.2f} of ${CAP:.0f}', flush=True)
    print('redo pass complete'); canvas.flush(); del canvas
    redo_keep(b, cls, R)


def redo_keep(b, cls, R):
    """The ordered pass is for terminal roofs, their walls, jet bridges and aprons; on other buildings it only added clutter or
    invented new shapes (a car park became a hangar round an apron court). So every solid building in the redo region (not
    ground, 5 px thick or more, small pale roofs included), with 40 px round it for its shadow and the pass's halo, gets its art from before the
    pass back, except within 80 px of a terminal roof (the two pale roofs over 300,000 px). The pass's soft edge reaches past
    its region, so this does too, by 32 px. Points in redo_keep.json (art px) add more: the building there."""
    reg = np.load(f'{OUT}/redo.npy'); rl, rn = ndimage.label(cls == 4); rs = ndimage.sum(cls == 4, rl, range(1, rn + 1))
    T = np.isin(rl, [i + 1 for i, v in enumerate(rs) if v > 300000])
    B = ndimage.binary_opening(((cls == 0) | ((cls == 4) & ~T)) & R, iterations=2)
    K = ndimage.binary_dilation(B, iterations=40) & ndimage.binary_dilation(reg, iterations=32) & ~ndimage.binary_dilation(T, iterations=80)
    # the terminals too: there the pass changed the architecture (roofs in new directions, a courtyard of trees, slabs for jet
    # bridges), while the earlier terminal is one continuous roof with real bridges. So the pass stays only on open apron and
    # ground: everything within 260 px (65 m, past the jet bridges) of a terminal roof gets its earlier art back as well.
    K |= ndimage.binary_dilation(T, iterations=260) & ndimage.binary_dilation(reg, iterations=32)
    lab, _ = ndimage.label(B)
    for X, Y in jload('redo_keep.json', []):
        x, y = X // 2 - b['x0'], Y // 2 - b['y0']; l = lab[y, x]
        if l: K |= ndimage.binary_dilation(lab == l, iterations=40) & ndimage.binary_dilation(reg, iterations=32)
        else: print(f'keep {X} {Y}: no building there')
    art, old = np.load(f'{OUT}/art.npy', mmap_mode='r+'), np.load(f'{OUT}/art_before_redo.npy', mmap_mode='r')
    ys, xs = np.nonzero(K.reshape(K.shape[0] // 64, 64, -1, 64).any((1, 3)))   # the box is a whole number of 64 px blocks
    n = 0
    for by, bx in zip(ys, xs):                                  # 64 drawing px blocks, 8 px of margin for the soft edge
        y0, x0 = max(0, by * 64 - 8), max(0, bx * 64 - 8); y1, x1 = min(K.shape[0], by * 64 + 72), min(K.shape[1], bx * 64 + 72)
        w = ndimage.gaussian_filter(np.repeat(np.repeat(K[y0:y1, x0:x1], 2, 0), 2, 1).astype(np.float32), 2)
        iy0, ix0 = 2 * (by * 64 - y0), 2 * (bx * 64 - x0); w = w[iy0:iy0 + 128, ix0:ix0 + 128][..., None]
        sl = np.s_[2 * by * 64:2 * by * 64 + w.shape[0], 2 * bx * 64:2 * bx * 64 + w.shape[1]]; cur = np.array(art[sl]).astype(np.float32)
        art[sl] = np.clip(cur + (np.array(old[sl]).astype(np.float32) - cur) * w, 0, 255).astype(np.uint8); n += 1
    art.flush(); print(f'redo keep: {int(K.sum()):,} drawing px of other buildings have their earlier art back ({n} blocks)', flush=True)


NB3_URL = 'https://generativelanguage.googleapis.com/v1beta/interactions'
NB3_EDIT = ('Edit only the white area of the mask (the second image); every pixel outside it stays as it is. {note} Match the art '
            'round it exactly: the same palette, outline style, pixel scale, 2:1 isometric angle and soft even light from the left, '
            'so the edit has no visible edge. No text and no border.')


def nb3(base, mask, note):
    """one hard-mask edit by Nano Banana 3 (8 Dec 2026). Masks need the Interactions API, which this python's older google-genai
    does not have, so this is plain HTTPS; the request is the one google-genai 3.8 sends"""
    def part(im, ref):
        buf = io.BytesIO(); im.save(buf, 'PNG')
        return {'type': 'image', 'mime_type': 'image/png', 'data': base64.b64encode(buf.getvalue()).decode(),
                'annotations': [{'type': 'image_metadata', 'reference_type': ref}]}
    body = {'model': 'gemini-nano-banana-3', 'response_modalities': ['image'], 'response_mime_type': 'image/png',
            'response_format': {'type': 'image', 'image_size': '2K', 'aspect_ratio': '1:1'},
            'input': [{'type': 'user_input', 'content': [{'type': 'text', 'text': NB3_EDIT.format(note=note)}, part(base, 'base_image'), part(mask, 'mask')]}]}
    req = urllib.request.Request(NB3_URL, data=json.dumps(body).encode(),
                                 headers={'Content-Type': 'application/json', 'x-goog-api-key': os.environ['GEMINI_API_KEY']})
    r = json.loads(urllib.request.urlopen(req, timeout=600).read()); found = []
    def walk(x):
        if isinstance(x, dict):
            if x.get('type') == 'image' and x.get('data'): found.append(x['data'])
            for v in x.values(): walk(v)
        elif isinstance(x, list):
            for v in x: walk(v)
    walk(r.get('outputs', r))
    if not found: raise RuntimeError('no image in the answer')
    return Image.open(io.BytesIO(base64.b64decode(found[0]))).convert('RGB')


def patch(name, X, Y):
    """Nano Banana 3 repaints the white of data/airport2/patches/NAME_mask.png (2048 x 2048) in the 2048 art px window centred on
    art px (X, Y), with the window's final art as the base image and NAME_note.txt saying what to draw. The answer is kept as
    NAME_out.png beside NAME_in.png and listed in patches.json; finish lays every listed patch."""
    b = jload('box.json'); P = f'{OUT}/patches'; x0, y0 = X - 2 * b['x0'] - 1024, Y - 2 * b['y0'] - 1024
    fin = np.load(f'{OUT}/final.npy', mmap_mode='r'); base = Image.fromarray(np.ascontiguousarray(fin[y0:y0 + 2048, x0:x0 + 2048]))
    mask = Image.open(f'{P}/{name}_mask.png').convert('L'); note = open(f'{P}/{name}_note.txt').read().strip()
    assert base.size == mask.size == (2048, 2048), 'the window or mask is not 2048 x 2048'
    if PAID_BEFORE + spent() + COST > CAP - 1: print(f'stopping: the call would pass ${CAP - 1:.0f} (the cap less a $1 reserve)'); return
    key = f'nb3_{name}'
    with open(f'{OUT}/ledger.jsonl', 'a') as f: f.write(json.dumps({'t': int(time.time()), 'square': key, 'cost': COST}) + '\n')
    t0 = time.time()
    try: out = nb3(base, mask, note)
    except urllib.error.HTTPError as e:
        if e.code == 400:                              # refused before any image was made: not billed, so off the ledger
            L = open(f'{OUT}/ledger.jsonl').read().splitlines(); assert json.loads(L[-1])['square'] == key
            open(f'{OUT}/ledger.jsonl', 'w').write('\n'.join(L[:-1]) + '\n')
        print(f'{key}: refused ({e.code}) {e.read()[:300]!r}'); return
    if out.size != (2048, 2048): out = out.resize((2048, 2048), Image.LANCZOS)
    base.save(f'{P}/{name}_in.png'); out.save(f'{P}/{name}_out.png')
    reg = jload('patches.json', {}); reg[name] = [X, Y]; jsave('patches.json', reg)
    print(f'{key} in {time.time() - t0:.0f} s; spent ${PAID_BEFORE + spent():.2f} of ${CAP:.0f}', flush=True)


def lay_patches(final):
    """lay every patch in patches.json into the final art. The edit reaches a little past its mask, on purpose (a wall carried on to
    the ground), so what is laid is the mask widened by 16 px plus any change of more than 12 that touches it within 80 px of the
    mask, feathered 2 px; the rest of the window stays as it is. A patch listed with 'tight' lays only its mask and 2 px more
    (when the edit spilled onto things that must stay)"""
    b = jload('box.json'); P = f'{OUT}/patches'
    for name, v in jload('patches.json', {}).items():
        (X, Y), tight = v[:2], 'tight' in v[2:]; x0, y0 = X - 2 * b['x0'] - 1024, Y - 2 * b['y0'] - 1024
        base = np.asarray(Image.open(f'{P}/{name}_in.png').convert('RGB')).astype(np.float32)
        out = np.asarray(Image.open(f'{P}/{name}_out.png').convert('RGB')).astype(np.float32)
        m = np.asarray(Image.open(f'{P}/{name}_mask.png').convert('L')) > 127; core = ndimage.binary_dilation(m, iterations=16)
        ch = ndimage.binary_closing(np.abs(out - base).max(-1) > 12, iterations=2) & ndimage.binary_dilation(m, iterations=80)
        lab, n = ndimage.label(ch); touch = np.unique(lab[core & (lab > 0)])
        paste = ndimage.binary_dilation(m, iterations=2) if tight else core | np.isin(lab, touch[touch > 0])
        w = ndimage.gaussian_filter(paste.astype(np.float32), 2)[..., None]
        cur = np.asarray(final[y0:y0 + 2048, x0:x0 + 2048]).astype(np.float32)
        final[y0:y0 + 2048, x0:x0 + 2048] = np.clip(cur + (out - cur) * w, 0, 255).astype(np.uint8)
        print(f'patch {name}: {int(paste.sum()):,} art px laid ({int(m.sum()):,} in its mask)', flush=True)


def finish():
    """the composite (art.npy) made into the final art (final.npy), at no cost: the grass levelled to one tone by a robust local
    median (square-shaped patches go, dry patches stay), and the west hangar row made one neutral grey
    where squares painted it pink, tan and white"""
    b = jload('box.json'); art = np.load(f'{OUT}/art.npy', mmap_mode='r'); H, W = art.shape[:2]
    cls = np.asarray(Image.open(f'{OUT}/cls.png'))
    final = np.lib.format.open_memmap(f'{OUT}/final.npy', 'w+', np.uint8, (H, W, 3))
    # grass: means of 64 art px blocks, then a median over 7 x 7 blocks (448 px), its shift to the airfield's own median
    a8 = np.ascontiguousarray(art[::8, ::8]).astype(np.float32); g8 = (cls[::4, ::4] == 1)[:a8.shape[0], :a8.shape[1]]
    B = 8; hb, wb = a8.shape[0] // B, a8.shape[1] // B
    blk = a8[:hb * B, :wb * B].reshape(hb, B, wb, B, 3).transpose(0, 2, 1, 3, 4).reshape(hb, wb, B * B, 3)
    gm = g8[:hb * B, :wb * B].reshape(hb, B, wb, B).transpose(0, 2, 1, 3).reshape(hb, wb, B * B)
    # the eye sees a block's mean (a dotted texture has a light median but a darker mean); the 7 x 7 median ignores dry patches
    med = np.where((gm.mean(-1) > .5)[..., None], np.nanmean(np.where(gm[..., None], blk, np.nan), 2), np.nan)
    pad = np.pad(med, ((3, 3), (3, 3), (0, 0)), constant_values=np.nan)
    F = np.nanmedian(np.stack([pad[dy:dy + hb, dx:dx + wb] for dy in range(7) for dx in range(7)]), 0)
    T = np.nanmedian(med.reshape(-1, 3), 0); C = np.clip(T - F, -24, 24); ok = ~np.isnan(C[..., 0])
    C = np.where(ok[..., None], C, 0); wv = ndimage.gaussian_filter(ok.astype(np.float32), 1)
    C = np.stack([ndimage.gaussian_filter(C[..., c], 1) for c in range(3)], -1) / np.maximum(wv, 1e-3)[..., None] * (wv > .05)[..., None]
    print('grass: airfield median', T.round(1), 'shift p5/p95', np.nanpercentile(np.abs(C).max(-1), [5, 95]).round(1), flush=True)
    for r0 in range(0, H, 4096):
        rh = min(4096, H - r0); band = np.array(art[r0:r0 + rh]).astype(np.float32)
        ys = (np.arange(r0, r0 + rh) + .5) / 64 - .5; xs = (np.arange(W) + .5) / 64 - .5
        y0_ = np.clip(np.floor(ys).astype(int), 0, hb - 1); y1_ = np.clip(y0_ + 1, 0, hb - 1); fy = np.clip(ys - np.floor(ys), 0, 1)[:, None, None]
        x0_ = np.clip(np.floor(xs).astype(int), 0, wb - 1); x1_ = np.clip(x0_ + 1, 0, wb - 1); fx = np.clip(xs - np.floor(xs), 0, 1)[None, :, None]
        Cb = (C[y0_][:, x0_] * (1 - fx) + C[y0_][:, x1_] * fx) * (1 - fy) + (C[y1_][:, x0_] * (1 - fx) + C[y1_][:, x1_] * fx) * fy
        gw = ndimage.gaussian_filter(np.repeat(np.repeat(cls[r0 // 2:(r0 + rh) // 2] == 1, 2, 0), 2, 1).astype(np.float32), 3)
        final[r0:r0 + rh] = np.clip(band + Cb * gw[..., None], 0, 255).astype(np.uint8); del band, Cb, gw
        print(f'grass rows {r0 + rh} of {H}', flush=True)
    def region(x0, y0, x1, y1, m=600):
        return slice(max(0, y0 - 2 * b['y0'] - m), y1 - 2 * b['y0'] + m), slice(max(0, x0 - 2 * b['x0'] - m), x1 - 2 * b['x0'] + m)
    # the west hangar row: warm walls and roofs to neutral grey. The hangars are the large parts of the repaint there that are
    # not grass or asphalt and do not touch the window's border (the perimeter road and the houses beyond it do)
    R = np.asarray(Image.open(f'{OUT}/R.png')) > 0
    ys_, xs_ = region(170900, 234900, 178300, 237200, 0); d0, d1 = ys_.start // 2, xs_.start // 2
    c = cls[d0:ys_.stop // 2, d1:xs_.stop // 2]; bld = R[d0:ys_.stop // 2, d1:xs_.stop // 2] & ((c == 0) | (c == 4))
    lab, n = ndimage.label(bld); sz = ndimage.sum(bld, lab, range(1, n + 1))
    edge = set(np.unique(np.r_[lab[0], lab[-1], lab[:, 0], lab[:, -1]]).tolist())
    bld = np.isin(lab, [i + 1 for i, s_ in enumerate(sz) if s_ > 4000 and i + 1 not in edge])
    print('hangar parts:', int(sum(1 for i, s_ in enumerate(sz) if s_ > 4000 and i + 1 not in edge)), 'px', int(bld.sum()), flush=True)
    wgt = ndimage.gaussian_filter(np.repeat(np.repeat(ndimage.binary_dilation(bld, iterations=1), 2, 0), 2, 1).astype(np.float32), 1.5)
    f = final[ys_, xs_][:wgt.shape[0], :wgt.shape[1]].astype(np.float32); grey = f @ np.float32([.299, .587, .114])
    neutral = grey[..., None] + (f - grey[..., None]) * .1
    final[ys_.start:ys_.start + wgt.shape[0], xs_.start:xs_.start + wgt.shape[1]] = np.clip(f + (neutral - f) * wgt[..., None], 0, 255).astype(np.uint8)
    lay_patches(final)
    roof_level(final, cls)
    roof_fill(final, cls)
    apron_level(final, cls, R)
    apron_clean(final, cls, R, np.load(f'{OUT}/base.npy', mmap_mode='r'))
    grass_texture(final, cls)
    final.flush(); print('final art written:', f'{OUT}/final.npy')


LUM = np.float32([.299, .587, .114])


def _blur(a, s_): return np.stack([ndimage.gaussian_filter(a[..., c], s_) for c in range(3)], -1)


def _energy(d, w): l = d @ LUM; return np.sqrt(np.maximum(ndimage.uniform_filter(l * l, w), 0))


def _up(grid, f, y0, x0, h, w):
    """bilinear values at pixels [y0, y0 + h) x [x0, x0 + w) of a grid with one node every f px"""
    ys, xs = np.arange(y0, y0 + h) / f, np.arange(x0, x0 + w) / f
    i, j = np.floor(ys).astype(int), np.floor(xs).astype(int); u, v = (ys - i)[:, None], (xs - j)[None, :]
    i0, j0 = i.min(), j.min(); g = grid[i0:i.max() + 2, j0:j.max() + 2]; i, j = i - i0, j - j0
    return (g[i][:, j] * (1 - u) + g[i + 1][:, j] * u) * (1 - v) + (g[i][:, j + 1] * (1 - u) + g[i + 1][:, j + 1] * u) * v


def grass_texture(final, cls, crop=None):
    """Squares painted the grass in different textures (plain, stipple, stripes), which meet along straight lines. All grass is
    cut back to its local tone (a mean over sigma 60), except dense dry patches and bushes (straw or bush pixels over half of a
    15 px window, with 6 px round them) and signs, lights and posts; then all of it gets the same fine tufts (detail below
    sigma 3) from textured, grid free, stripe free patches of this airfield. Tiles of 4096 art px, four at a time, in place. crop = (x0, y0, w, h) in box
    art px: returns that part done (a test; reuses the saved block map and patches) and writes nothing."""
    H, W = final.shape[:2]; T, M, TF = 4096, 320, 5.0
    def gpx(y0, x0, h, w): return np.repeat(np.repeat(cls[y0 // 2:(y0 + h) // 2 + 1, x0 // 2:(x0 + w) // 2 + 1] == 1, 2, 0), 2, 1)[:h, :w]
    Bh, Bw = H // 64, W // 64
    if crop is None or not os.path.exists(f'{OUT}/grass_eb.npy'):
        def blk(t):
            ty, tx = t; y0, x0, y1, x1 = max(0, ty - 64), max(0, tx - 64), min(H, ty + T + 64), min(W, tx + T + 64)
            a = np.asarray(final[y0:y1, x0:x1]).astype(np.float32); e = _energy(a - _blur(a, 8), 64)[ty - y0:ty - y0 + T, tx - x0:tx - x0 + T]
            hb, wb = min(e.shape[0] // 64, Bh - ty // 64), min(e.shape[1] // 64, Bw - tx // 64)
            return ty // 64, tx // 64, e[:hb * 64, :wb * 64].reshape(hb, 64, wb, 64).mean((1, 3))
        eb = np.zeros((Bh, Bw), np.float32)
        with ThreadPoolExecutor(4) as ex:
            for by, bx, e in ex.map(blk, [(ty, tx) for ty in range(0, H, T) for tx in range(0, W, T)]): eb[by:by + e.shape[0], bx:bx + e.shape[1]] = e
        gb = (cls[:Bh * 32, :Bw * 32] == 1).reshape(Bh, 32, Bw, 32).mean((1, 3))
        rng = np.random.default_rng(7); P = 256; bank = []; good = (gb > .999)
        lo, hi = np.percentile(eb[gb > .9], [60, 90]); ys, xs = np.nonzero(good & (eb > lo) & (eb < hi))
        for i in rng.permutation(len(ys))[:6000]:
            y0, x0 = ys[i] * 64 + 32 - P // 2, xs[i] * 64 + 32 - P // 2
            if y0 < 0 or x0 < 0 or y0 + P > H or x0 + P > W or not gpx(y0, x0, P, P).all(): continue
            q = np.asarray(final[y0:y0 + P, x0:x0 + P]).astype(np.float32)
            if ((q[..., 0] - q[..., 1] > 40) | (q.max(-1) > 235) | (q[..., 1] - q[..., 0] > 40)).any(): continue   # signs, lights, trees
            d = q - _blur(q, 3); l = d @ LUM
            F = np.fft.fftshift(np.abs(np.fft.fft2(l * np.outer(np.hanning(P), np.hanning(P))))); F[P // 2 - 3:P // 2 + 4, P // 2 - 3:P // 2 + 4] = 0
            if F.max() / np.median(F[F > 0]) > 16: continue                                    # a regular dot grid
            if (_energy(d, 32) > 3).mean() < .85: continue                                     # plain in part
            gy, gx = np.gradient(ndimage.gaussian_filter(l, 1)); ev = np.linalg.eigvalsh(np.array([[(gx * gx).mean(), (gx * gy).mean()], [(gx * gy).mean(), (gy * gy).mean()]]))
            if (ev[1] - ev[0]) / (ev[1] + ev[0]) > .25: continue                               # stripes
            bank.append(d)
            if len(bank) == 60: break
        np.save(f'{OUT}/grass_eb.npy', np.stack([eb, gb])); np.save(f'{OUT}/grass_bank.npy', np.stack(bank))
    eb, gb = np.load(f'{OUT}/grass_eb.npy'); bank = np.load(f'{OUT}/grass_bank.npy'); flat = (gb > .5) & (eb < 2.5)
    r_f = float(np.mean([np.sqrt(((d @ LUM) ** 2).mean()) for d in bank]))
    print(f'grass texture: {int(flat.sum()):,} plain blocks of {int((gb > .5).sum()):,}; {len(bank)} tuft patches, rms {r_f:.1f}', flush=True)
    win = np.sqrt(np.outer(np.hanning(256), np.hanning(256))).astype(np.float32)[..., None]

    def do(ty, tx, th, tw):
        y0, x0, y1, x1 = max(0, ty - M), max(0, tx - M), min(H, ty + th + M), min(W, tx + tw + M); h, w = y1 - y0, x1 - x0
        g = gpx(y0, x0, h, w); a = np.asarray(final[y0:y1, x0:x1]).astype(np.float32)
        if not g.any(): return None
        out = a.copy(); R_, G_, lum = a[..., 0], a[..., 1], a @ LUM
        obj = ndimage.binary_dilation((a.max(-1) > 200) | (R_ - G_ > 35) | (lum < 75), iterations=4)   # signs, lights, posts: never cut
        straw, bush = (R_ - G_ > 10) & (R_ > 150), (G_ - R_ > 12) & (G_ > 100)
        patch = ndimage.binary_dilation((ndimage.uniform_filter(straw.astype(np.float32), 15) > .5)
                                        | (ndimage.uniform_filter(bush.astype(np.float32), 15) > .4), iterations=6)   # dry patches, bushes
        cut = g & ~obj & ~patch
        if cut.any():
            wf = cut.astype(np.float32); den = ndimage.gaussian_filter(wf, 60)
            Lf = np.stack([ndimage.gaussian_filter(a[..., c] * wf, 60) for c in range(3)], -1) / np.maximum(den, 1e-3)[..., None]
            out = a + (Lf - a) * ndimage.gaussian_filter(wf, 1.5)[..., None]
        reg = ndimage.gaussian_filter(cut.astype(np.float32), 4) * ndimage.gaussian_filter(ndimage.binary_erosion(g, iterations=4).astype(np.float32), 2)
        if reg.max() > .01:
            D = np.zeros_like(a)
            for ny in range((y0 // 128 - 2) * 128, y1, 128):
                for nx in range((x0 // 128 - 2) * 128, x1, 128):
                    p0, p1, q0, q1 = max(y0, ny), min(y1, ny + 256), max(x0, nx), min(x1, nx + 256)
                    if p1 <= p0 or q1 <= q0: continue
                    k = ((ny // 128 + 7) * 73856093 ^ (nx // 128 + 7) * 19349663) % len(bank)
                    D[p0 - y0:p1 - y0, q0 - x0:q1 - x0] += (bank[k] * win)[p0 - ny:p1 - ny, q0 - nx:q1 - nx]
            out += D * (np.clip((TF - _energy(out - _blur(out, 3), 48)) / r_f, 0, 1) * reg)[..., None]
        out = np.where(g[..., None], np.clip(out, 0, 255), a).astype(np.uint8)
        return out[ty - y0:ty - y0 + th, tx - x0:tx - x0 + tw], int(cut[ty - y0:ty - y0 + th, tx - x0:tx - x0 + tw].sum())
    if crop is not None:
        x0, y0, w, h = crop; return do(y0, x0, h, w)[0]
    def run(t):
        ty, tx = t; th, tw = min(T, H - ty), min(T, W - tx); r = do(ty, tx, th, tw)
        if r is None: return 0
        final[ty:ty + th, tx:tx + tw] = r[0]; return r[1]
    with ThreadPoolExecutor(4) as ex: n = sum(ex.map(run, [(ty, tx) for ty in range(0, H, T) for tx in range(0, W, T)]))
    print(f'grass texture: {n:,} px of textured grass cut back to plain', flush=True)


def terminal_roofs(cls):
    """the two terminal roofs: the pale roofs (class 4) over 300,000 drawing px, and the part of the layout under each ROOF_ADD
    point (under 100,000 drawing px)"""
    rl, rn = ndimage.label(cls == 4); rs = ndimage.sum(cls == 4, rl, range(1, rn + 1))
    T = np.isin(rl, [i + 1 for i, v in enumerate(rs) if v > 300000]); b = jload('box.json')
    for X, Y in ROOF_ADD:
        dx, dy = (X - 2 * b['x0']) // 2, (Y - 2 * b['y0']) // 2; lab, _ = ndimage.label(cls == cls[dy, dx]); part = lab == lab[dy, dx]
        assert part.sum() < 100000, ('ROOF_ADD part too large', X, Y); T |= part
    return T


def block_level(final, M, name, s):
    """Neighbouring squares left tone steps on one class of ground. Each 64 art px block of the class (M, drawing px, 3 px in)
    gets a robust mean (samples within 25 of the block's median, so markings, skylights and vents drop out); a 7 x 7 median of
    those keeps a step sharp, and its shift to the class's own median (clipped to 24) is laid on the class's pixels. s = the
    sampling step in art px (4 or 8)."""
    H, W = final.shape[:2]; ys, xs = np.nonzero(M); n = 64 // s
    Y0, X0 = (2 * ys.min()) // 64 * 64, (2 * xs.min()) // 64 * 64; Y1, X1 = min(H, -(-2 * (ys.max() + 1) // 64) * 64), min(W, -(-2 * (xs.max() + 1) // 64) * 64)
    a_ = np.asarray(final[Y0:Y1:s, X0:X1:s]).astype(np.float32)
    m_ = ndimage.binary_erosion(M, iterations=3)[Y0 // 2:Y1 // 2:s // 2, X0 // 2:X1 // 2:s // 2][:a_.shape[0], :a_.shape[1]]
    hb, wb = a_.shape[0] // n, a_.shape[1] // n
    blk = a_[:hb * n, :wb * n].reshape(hb, n, wb, n, 3).transpose(0, 2, 1, 3, 4).reshape(hb, wb, n * n, 3)
    mb = m_[:hb * n, :wb * n].reshape(hb, n, wb, n).transpose(0, 2, 1, 3).reshape(hb, wb, n * n)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        md = np.nanmedian(np.where(mb[..., None], blk, np.nan), 2)
        inl = mb & (np.abs(blk - md[:, :, None]).sum(-1) < 25); cnt = inl.sum(-1)
        Mn = np.where(((mb.mean(-1) >= .5) & (cnt > n * n // 6))[..., None], (blk * inl[..., None]).sum(2) / np.maximum(cnt, 1)[..., None], np.nan)
        pad = np.pad(Mn, ((3, 3), (3, 3), (0, 0)), constant_values=np.nan)
        F = np.nanmedian(np.stack([pad[dy:dy + hb, dx:dx + wb] for dy in range(7) for dx in range(7)]), 0)
        tgt = np.nanmedian(Mn.reshape(-1, 3), 0)
    C = np.clip(tgt - F, -24, 24); ok = ~np.isnan(C[..., 0]); C[~ok] = 0
    print(f'{name}: target', tgt.round(1), 'shift p50/p95', np.percentile(np.abs(C[ok]).max(-1), [50, 95]).round(1), flush=True)
    Cp = np.pad(C, ((1, 2), (1, 2), (0, 0)), mode='edge')         # node k + 1 = block k, centred on art px 64 k + 32
    for r0 in range(0, Y1 - Y0, 1024):
        r1 = min(Y1 - Y0, r0 + 1024); band = np.asarray(final[Y0 + r0:Y0 + r1, X0:X1]).astype(np.float32); h, w = band.shape[:2]
        Cu = np.stack([_up(Cp[..., k], 64, r0 + 32, 32, h, w) for k in range(3)], -1)
        wt = ndimage.gaussian_filter(np.repeat(np.repeat(M[(Y0 + r0) // 2:(Y0 + r1 + 1) // 2, X0 // 2:(X1 + 1) // 2], 2, 0), 2, 1)[:h, :w].astype(np.float32), 2)
        final[Y0 + r0:Y0 + r1, X0:X1] = np.clip(band + Cu * wt[..., None], 0, 255).astype(np.uint8)


def roof_level(final, cls): block_level(final, terminal_roofs(cls), 'roof level', 4)


def apron_level(final, cls, R): block_level(final, (cls == 2) & R, 'apron level', 8)


ROOF_DONOR = (198857, 243648)      # art px: a clean patch of the main terminal roof, whose ribs are tiled over both terminals
ROOF_DROP = [(199617, 242588),     # art px [radius, default 160]: roof objects not kept (a ghost wedge: a pale dormer at the wrong angle)
             (199732, 243958, 30), (199601, 244101, 30), (199553, 244166, 30), (199509, 244201, 30),   # road dashes strewn on the roof
             (199458, 244193, 30)]   # a ghost of a rooftop item
ROOF_ADD = [(199560, 244450), (199458, 244193), (199602, 244390)]   # art px: terminal roof too (the roof between the two front flyovers; the rooftop item; the van)
ROOF_CLEAR = ['under_road', 'between_roads',     # patches whose masks keep no roof objects: the ribs run through (pillars are not roof)
              (199601, 244393, 20)]              # and art px discs (x, y, r): a van parked on the roof, joined to the parapet


def roof_fill(final, cls):
    """Squares painted the terminal roofs with different rib spacings, tones and square edges. Both roofs get one standing seam
    roof: the ribs run along x + 2y = const, 98 apart, so a 98 x 49 art px block of clean main roof tiles without a break; the
    median of 9 such blocks next to ROOF_DONOR is laid over the roofs, 6 art px in from their edge. Real roof objects stay
    (skylights, vents, the courtyard and its railing): pixels more than 12 off a median along their own rib line (121 px on the
    rib direction, so ribs of any spacing match), taken 10 px in from the edge, closed, hole filled, 60 to 300,000 px.
    Objects at a ROOF_DROP point go."""
    b = jload('box.json'); H, W = final.shape[:2]; T = terminal_roofs(cls); ys, xs = np.nonzero(T); L, Mg = 60, 128
    Y0, X0 = max(0, 2 * ys.min() - Mg), max(0, 2 * xs.min() - Mg); Y0 -= Y0 % 2; X0 -= X0 % 2
    Y1, X1 = min(H, 2 * ys.max() + 2 + Mg), min(W, 2 * xs.max() + 2 + Mg)
    dx0, dy0 = ROOF_DONOR[0] - 2 * b['x0'], ROOF_DONOR[1] - 2 * b['y0']
    D = np.median(np.stack([np.asarray(final[dy0 + 49 * i:dy0 + 49 * i + 49, dx0 + 98 * j:dx0 + 98 * j + 98]).astype(np.float32)
                            for i in range(3) for j in range(3)]), 0)
    im = np.asarray(final[Y0:Y1, X0:X1]).astype(np.float32); h, w = im.shape[:2]
    fill = D[((np.arange(h) + Y0 - dy0) % 49)[:, None], ((np.arange(w) + X0 - dx0) % 98)[None, :]]
    def art(m): return np.repeat(np.repeat(m[Y0 // 2:(Y1 + 1) // 2, X0 // 2:(X1 + 1) // 2], 2, 0), 2, 1)[:h, :w]
    Ti, To = art(ndimage.binary_erosion(T, iterations=3)), art(ndimage.binary_erosion(T, iterations=5))
    fp = np.zeros((2 * L + 1, 4 * L + 1), bool)
    for j in range(-L, L + 1): fp[L - j, 2 * L + 2 * j] = True
    g = im.mean(-1); dl = np.abs(g - ndimage.median_filter(g, footprint=fp, mode='nearest'))
    obj = ndimage.binary_opening(ndimage.binary_fill_holes(ndimage.binary_closing((dl > 12) & To, iterations=3)), iterations=1) & Ti
    lab, n = ndimage.label(obj); sz = ndimage.sum(obj, lab, range(1, n + 1)); cm = ndimage.center_of_mass(obj, lab, range(1, n + 1))
    drop = {i for i in range(n) if any(np.hypot(cm[i][1] + X0 + 2 * b['x0'] - q[0], cm[i][0] + Y0 + 2 * b['y0'] - q[1]) < (q[2] if len(q) > 2 else 160) for q in ROOF_DROP)}
    kid = [i + 1 for i in range(n) if 60 <= sz[i] <= 300000 and i not in drop]
    keep = ndimage.binary_dilation(np.isin(lab, kid), iterations=2); reg = jload('patches.json', {})
    for name in ROOF_CLEAR:                       # a cleared patch mask, placed on its window, or a disc
        if not isinstance(name, str):
            yy, xx = np.ogrid[Y0:Y1, X0:X1]; keep &= np.hypot(xx + 2 * b['x0'] - name[0], yy + 2 * b['y0'] - name[1]) >= name[2]; continue
        cl = np.asarray(Image.open(f'{OUT}/patches/{name}_mask.png').convert('L')) > 127
        wx, wy = reg[name][0] - 2 * b['x0'] - 1024 - X0, reg[name][1] - 2 * b['y0'] - 1024 - Y0
        sy, sx = slice(max(0, wy), min(h, wy + 2048)), slice(max(0, wx), min(w, wx + 2048))
        keep[sy, sx] &= ~cl[sy.start - wy:sy.stop - wy, sx.start - wx:sx.stop - wx]
    wt = np.clip(ndimage.gaussian_filter(Ti.astype(np.float32), 1.2) * 1.5 - .25, 0, 1) * (1 - ndimage.gaussian_filter(keep.astype(np.float32), 1))
    final[Y0:Y1, X0:X1] = np.clip(im + (fill - im) * wt[..., None], 0, 255).astype(np.uint8)
    big = sorted((int(sz[i - 1]) for i in kid), reverse=True)[:4]
    print(f'roof fill: {int((wt > .5).sum()):,} art px of terminal roof in one rib pattern; {len(kid)} roof objects kept '
          f'(largest {big}), {len(drop)} dropped, {sum(1 for v in sz if v > 300000)} over 300,000 px refused', flush=True)


def apron_clean(final, cls, R, base, crop=None):
    """Aprons are clean concrete in the brief, but squares left smudges, scribbles, stipple and pale or dark ghost shapes on
    them. On apron (3 px in from its edge, inside R), any variation from the local concrete tone (a mean of the plain concrete
    round it, sigma 24) is cut to 12%, except: thin dark lines along the two map axes (the joint grid), yellow and white
    markings thinner than 9 px (a straw blob is not a marking; white strokes go unless they touch a building or bridge), thick dark areas that touch a building or bridge (shadows),
    jet bridges (drawn into the placeholder in two exact greys; the map has no building under them) and very dark outlines. Tiles of 4096 art px, four at a time, in place.
    crop = (x0, y0, w, h) in box art px returns that part done and writes nothing."""
    H, W = final.shape[:2]; T, M = 4096, 400

    def line_fp(dy, n=12):
        fp = np.zeros((2 * n + 1, 4 * n + 2), bool)
        for k in range(-n, n + 1): fp[n + k * dy, 2 * n + 2 * k] = fp[n + k * dy, 2 * n + 2 * k + 1] = True
        return fp
    FP = (line_fp(1), line_fp(-1))

    def do(ty, tx, th, tw):
        y0, x0, y1, x1 = max(0, ty - M), max(0, tx - M), min(H, ty + th + M), min(W, tx + tw + M); h, w = y1 - y0, x1 - x0
        c = np.repeat(np.repeat(cls[y0 // 2:(y0 + h) // 2 + 1, x0 // 2:(x0 + w) // 2 + 1], 2, 0), 2, 1)[:h, :w]
        r = np.repeat(np.repeat(R[y0 // 2:(y0 + h) // 2 + 1, x0 // 2:(x0 + w) // 2 + 1], 2, 0), 2, 1)[:h, :w]
        ap = ndimage.binary_erosion((c == 2) & r, iterations=3)
        if ap.sum() < 1000: return None
        a = np.asarray(final[y0:y1, x0:x1]).astype(np.float32); lum = a @ LUM
        inl = ap & (np.abs(a - np.median(a[ap], 0)).sum(-1) < 30); f_ = inl.astype(np.float32)
        d24, d96 = ndimage.gaussian_filter(f_, 24), ndimage.gaussian_filter(f_, 96)
        b24 = np.stack([ndimage.gaussian_filter(a[..., k] * f_, 24) for k in range(3)], -1) / np.maximum(d24, 1e-3)[..., None]
        b96 = np.stack([ndimage.gaussian_filter(a[..., k] * f_, 96) for k in range(3)], -1) / np.maximum(d96, 1e-3)[..., None]
        wt = np.clip(d24 / .3, 0, 1)[..., None]; bg = wt * b24 + (1 - wt) * b96          # inside a large blob: the wider tone
        dark, light = np.maximum(bg @ LUM - lum, 0), np.maximum(lum - bg @ LUM, 0)
        ok = d96 > .05                                                 # plain concrete near enough to know its tone
        thin = dark - ndimage.grey_opening(dark, size=(5, 5))         # thin dark detail only (a broad dark patch drops out)
        kd = np.maximum(ndimage.grey_opening(thin, footprint=FP[0]), ndimage.grey_opening(thin, footprint=FP[1]))
        thick = ndimage.binary_opening(dark > 10, iterations=2)
        line = ndimage.binary_dilation(kd > 4, iterations=1) & ~thick
        lab, n = ndimage.label(ndimage.binary_opening((dark > 8) & ap, iterations=2))   # on the apron itself, not the taxiway
        bld = ndimage.binary_dilation((c == 0) | (c == 4), iterations=6)
        sh = ndimage.binary_dilation(np.isin(lab, np.unique(lab[bld & (lab > 0)])), iterations=3) if n else np.zeros_like(ap)
        yel = (a[..., 2] < (a[..., 0] + a[..., 1]) / 2 - 25) & (a[..., 0] > 120)
        yel &= ~ndimage.binary_dilation(ndimage.binary_opening(ndimage.binary_closing(yel, iterations=3), iterations=4), iterations=6)   # lines, not straw
        mark = ndimage.binary_dilation(yel, iterations=2)               # yellow lead-in lines come from the map; white strokes do not
        near = ndimage.binary_dilation((c == 0) | (c == 4), iterations=20)    # painted walls stray a little off the map
        pb = np.asarray(base[y0:y1, x0:x1]); jb = (pb == (126, 130, 137)).all(-1) | (pb == (212, 212, 207)).all(-1)
        near |= ndimage.binary_dilation(jb, iterations=40) | ndimage.binary_dilation(lum < 95, iterations=10)
        wl = ap & ok & ndimage.binary_dilation(light > 30, iterations=2) & ~ndimage.binary_dilation((c == 0) | (c == 4), iterations=20) \
            & ~ndimage.binary_dilation(jb, iterations=16)
        do_ = (ap & ok & ~sh & ~mark & ~near & ~(line & (dark > 0))) | wl
        if os.environ.get('APRON_DEBUG'): np.savez_compressed(f'{OUT}/apron_debug.npz', ap=ap, ok=ok, sh=sh, mark=mark, near=near, line=line & (dark > 0), do_=do_, y0=y0, x0=x0)
        out = np.where(do_[..., None], bg + (a - bg) * np.where(np.abs(a - bg).sum(-1) > 60, 0, .12)[..., None], a)   # strong blotches go whole
        out = np.where(wl[..., None], bg, out)
        jl = ap & ok & ~sh & ~mark & ~near & ~wl & line & (dark > 16)        # joint lines: all at one strength
        out = np.where(jl[..., None], bg + (a - bg) * (16 / np.maximum(dark, 1e-3))[..., None], out)
        out = np.clip(out, 0, 255).astype(np.uint8)
        return out[ty - y0:ty - y0 + th, tx - x0:tx - x0 + tw], int(do_[ty - y0:ty - y0 + th, tx - x0:tx - x0 + tw].sum())
    if crop is not None:
        x0, y0, w, h = crop; r = do(y0, x0, h, w); return np.array(final[y0:y0 + h, x0:x0 + w]) if r is None else r[0]
    def run(t):
        ty, tx = t; th, tw = min(T, H - ty), min(T, W - tx); r = do(ty, tx, th, tw)
        if r is None: return 0
        final[ty:ty + th, tx:tx + tw] = r[0]; return r[1]
    with ThreadPoolExecutor(4) as ex: n = sum(ex.map(run, [(ty, tx) for ty in range(0, H, T) for tx in range(0, W, T)]))
    print(f'apron clean: {n:,} px of apron set back to plain concrete', flush=True)


def look(X, Y):
    b = jload('box.json'); live, art = np.load(f'{OUT}/live.npy', mmap_mode='r'), np.load(f'{OUT}/art.npy', mmap_mode='r')
    R = np.asarray(Image.open(f'{OUT}/R.png')) > 0; done = np.load(f'{OUT}/done.npy', mmap_mode='r')
    cx, cy = X - 2 * b['x0'], Y - 2 * b['y0']
    for name, (w, h, k) in {'far': (8192, 6144, 4), 'mid': (4096, 3072, 2), 'near': (2048, 1536, 1)}.items():
        x0, y0 = max(0, min(live.shape[1] - w, cx - w // 2)), max(0, min(live.shape[0] - h, cy - h // 2))
        before = np.array(live[y0:y0 + h, x0:x0 + w])
        open_ = np.repeat(np.repeat(R[y0 // 2:(y0 + h) // 2, x0 // 2:(x0 + w) // 2] & ~np.array(done[y0 // 2:(y0 + h) // 2, x0 // 2:(x0 + w) // 2]), 2, 0), 2, 1)
        after = np.where(open_[..., None], before, np.array(art[y0:y0 + h, x0:x0 + w]))   # not yet painted: still the live art
        sheet = Image.new('RGB', (2 * (w // k) + 16, h // k), (32, 30, 28))
        for i, a in enumerate((before, after)): sheet.paste(Image.fromarray(a).resize((w // k, h // k), Image.LANCZOS), (i * (w // k + 16), 0))
        sheet.save(f'{OUT}/look_{name}.jpg', quality=88); print(f'{OUT}/look_{name}.jpg')


if __name__ == '__main__':
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == 'prep': prep()
    elif cmd == 'paint': paint(int(args[0]), [int(v) for v in args[1:5]] if len(args) >= 5 else None)
    elif cmd == 'look': look(int(args[0]), int(args[1]))
    elif cmd == 'replay': replay()
    elif cmd == 'finish': finish()
    elif cmd == 'patch': patch(args[0], int(args[1]), int(args[2]))
    elif cmd == 'redo': redo(args)
    elif cmd == 'apron-test':       # apron-test X Y W H (art px): before and after of apron_clean on art.npy, nothing written
        b_ = jload('box.json'); X, Y, W_, H_ = map(int, args); x0, y0 = X - 2 * b_['x0'], Y - 2 * b_['y0']
        art_ = np.load(f'{OUT}/art.npy', mmap_mode='r'); R_ = np.asarray(Image.open(f'{OUT}/R.png')) > 0
        after = apron_clean(art_, np.asarray(Image.open(f'{OUT}/cls.png')), R_, np.load(f'{OUT}/base.npy', mmap_mode='r'), (x0, y0, W_, H_))
        Image.fromarray(np.concatenate([np.array(art_[y0:y0 + H_, x0:x0 + W_]), after], 1)).save(f'{OUT}/apron_test.png'); print(f'{OUT}/apron_test.png')
    elif cmd == 'texture-test':     # texture-test X Y W H (art px): before and after of grass_texture on final.npy, nothing written
        b_ = jload('box.json'); X, Y, W_, H_ = map(int, args); x0, y0 = X - 2 * b_['x0'], Y - 2 * b_['y0']
        fin_ = np.load(f'{OUT}/final.npy', mmap_mode='r'); after = grass_texture(fin_, np.asarray(Image.open(f'{OUT}/cls.png')), (x0, y0, W_, H_))
        Image.fromarray(np.concatenate([np.array(fin_[y0:y0 + H_, x0:x0 + W_]), after], 1)).save(f'{OUT}/texture_test.png'); print(f'{OUT}/texture_test.png')
    elif cmd == 'fix': fix([(int(args[i]), int(args[i + 1])) for i in range(0, len(args) - 1, 2)])
    else: sys.exit(__doc__)
