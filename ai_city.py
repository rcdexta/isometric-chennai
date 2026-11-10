"""Full-city AI redraw with the Gemini Batch API.

  uv run python ai_city.py plan            # tile grid, hints, pass-1 inputs
  uv run python ai_city.py run [--limit N] # submit / wait / check / retry both passes (resumable)
  uv run python ai_city.py stitch          # seam-cut stitch into out_ai/chunks + meta.json
  uv run python ai_city.py status

Tiles are 1024 px of the 4 px/m procedural render (out/), redrawn at 2048 px (8 px/m), overlapping by 256 px.
Pass 1 draws a checkerboard of tiles from the render alone; pass 2 draws the rest with finished neighbour art
in all four border strips. Every result is checked against the render (ai_checks) and redrawn up to TRIES times.
"""
import argparse, base64, io, json, math, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import numpy as np
from PIL import Image, ImageFilter
from google import genai
from google.genai import types
import ai_tile
from proj import ll_to_px
from ai_checks import check

BASE, RUN, OUT = (os.environ.get(k, d) for k, d in (('AI_BASE', 'out'), ('AI_RUN', 'ai_run'), ('AI_OUT', 'out_ai')))
DATA = os.environ.get('AI_DATA', 'data')          # named places (pois.json) for automatic hints
IMPORT = os.environ.get('AI_IMPORT')            # earlier run dir whose finished tiles are reused (expansion), aligned via AI_IMPORT_META
CORE = os.environ.get('AI_CORE')                # outline (lon/lat GeoJSON) the AI draws; the render's ring beyond it stays procedural (edge_x.py)
COST = 99.19 / 3356                              # $ per batch request, measured on the core run
CAP = float(os.environ.get('AI_CAP_USD', 'inf'))
ONLY = set()                                     # run --only FILE: restrict submissions to these tile keys (samples)
MODEL = 'models/gemini-nano-banana-2.1'
T, OV, UP, TRIES, JOB_MAX = 1024, 256, 2, 3, 400
ST = T - OV
OFFMAP = (207, 201, 188)

LANDMARKS = [
    (13.03969, 80.27940, 'the Chennai Lighthouse: a slender TRIANGULAR concrete shaft with red and white horizontal bands, a double gallery and a small glass lantern with a red cap, rising from a round white three-storey base building'),
    (13.03384, 80.26979, 'Kapaleeshwarar Temple, Mylapore: towering Dravidian gopurams densely covered in brightly painted sculpted figures, and the large stepped temple tank with a small pavilion in its centre'),
    (13.05392, 80.27631, 'Parthasarathy Temple, Triplicane: Dravidian gopurams with painted sculptures and its stepped temple tank'),
    (13.03360, 80.27782, 'San Thome Cathedral Basilica: a white neo-Gothic church with one tall pointed spire'),
    (13.08190, 80.27157, 'Ripon Building: a brilliant white neo-classical municipal building with a tall central clock tower'),
    (13.08078, 80.27406, 'Chennai Central railway station: a red Indo-Saracenic building with a tall central clock tower and corner turrets'),
    (13.08615, 80.28659, 'the Madras High Court: red Indo-Saracenic buildings with domes and minaret-like towers'),
    (13.06518, 80.28291, 'Senate House: a red Indo-Saracenic hall with domes and corner towers'),
    (13.06353, 80.28167, 'Chepauk Palace: a red and white Indo-Saracenic palace'),
    (13.06289, 80.27930, 'the M. A. Chidambaram cricket stadium: tiered stands around an oval cricket field'),
    (13.07981, 80.28558, 'Fort St. George: colonial fort ramparts, the Secretariat buildings and a tall flagstaff'),
    (13.08200, 80.27261, 'Victoria Public Hall: a red-brick Indo-Saracenic hall with a tower'),
    (13.06366, 80.27262, 'the Wallajah Big Mosque: a grey granite mosque with two slender minarets'),
    (13.07122, 80.25679, 'the Government Museum, Egmore: red Indo-Saracenic buildings with domes'),
    (13.07792, 80.26048, 'Egmore railway station: a red-brick Indo-Saracenic station with domed towers'),
    (13.05464, 80.24177, 'Valluvar Kottam: a monument shaped like a giant carved stone temple chariot'),
    (13.06500, 80.28490, 'the Marina memorials: white memorial arches and pavilions in landscaped gardens'),
    (13.04993, 80.28044, 'Vivekananda House (the Ice House): a curved heritage building facing the Marina'),
    (13.05201, 80.25329, "St George's Cathedral: a white neo-classical church with a tall spire"),
    (13.08555, 80.27169, 'the Jawaharlal Nehru Stadium: a large sports stadium with stands'),
    (13.06950, 80.27490, 'Rajaji Hall: a white classical hall with a colonnade'),
    (12.61650, 80.19930, 'the Shore Temple, Mamallapuram: an 8th-century Pallava temple of weathered grey-brown granite with two pyramidal stepped towers, rows of small Nandi bull statues on its enclosure wall, at the edge of the beach'),
    (12.60910, 80.18980, 'the Pancha Rathas: five small monolithic granite shrines each carved from a single rock (stepped pyramid, barrel vault and hut roofs) with a stone elephant, lion and Nandi, on a sandy lawn'),
    (12.61910, 80.19240, "Krishna's Butterball: a giant round granite boulder balanced on a smooth sloping rock hillside"),
    (12.61540, 80.19180, 'the old Mamallapuram lighthouse: a round granite-coloured stone tower with a white lantern on the rocky hill'),
    (12.65700, 80.20930, 'the Tiger Cave: a small Pallava rock-cut shrine whose entrance is ringed by carved tiger heads, in a sandy grove'),
    (13.00000, 80.27210, "Elliot's Beach, Besant Nagar: a wide sandy beach with the white Karl Schmidt memorial, food stalls and evening crowds"),
    (12.99260, 80.27030, 'the Ashtalakshmi Temple: a multi-tiered white and colourful temple tower right beside the sea'),
    (12.99900, 80.22670, 'Guindy National Park: dense dry evergreen forest with blackbuck and spotted deer in grassy clearings'),
    (13.08650, 80.21390, 'Anna Nagar Tower Park: a leafy park with a slender 41 m concrete observation tower ringed by spiral platforms'),
    (13.06830, 80.20580, 'the Koyambedu bus terminus (CMBT): a huge terminal with long rows of platforms and hundreds of intercity buses'),
    (12.98950, 80.24970, 'Tidel Park: a large modern glass and steel IT office complex'),
    (12.82980, 80.21790, 'the TCS Siruseri campus: modern glass office blocks on landscaped lawns'),
    (13.12650, 80.29750, 'Kasimedu fishing harbour: hundreds of colourful wooden fishing trawlers moored side by side, fish auction sheds'),
    (13.26650, 80.33200, 'Ennore (Kamarajar) port: container cranes, coal conveyors and stockpiles inside a breakwater harbour'),
    (12.79050, 80.25400, 'Kovalam (Covelong) beach: colourful fishing boats drawn up on the sand beside a fishing village'),
]
STYLE = ('The SECOND image is a style reference from another part of the same map. Match its palette, light grey concrete '
         'ground, warm lighting, pixel scale, outline style and density of street-level detail exactly, but do not copy any of its '
         'content: the layout comes only from the FIRST image. Keep open ground light grey concrete as in the first image, never desert sand.')
ANTI_COPY = ('The flat colours, untextured boxes, stick-figure people and plain blue water in the first image are only placeholders. '
             'Redraw EVERY part of the tile in full detail: textured roofs, rich facades, real crowds, rippled water and textured sand. '
             'No flat placeholder area may survive unchanged.')
STANDING = ('Red and white vertically striped walls are Hindu temple compound walls; the multicoloured stepped towers are '
            'Dravidian temple gopurams and must stay tall, tapered and covered in painted sculpture.')

def jload(p, default=None):
    return json.load(open(p)) if os.path.exists(p) else default

def jsave(p, d):
    tmp = p + '.tmp'; json.dump(d, open(tmp, 'w'), indent=1); os.replace(tmp, p)

def log(msg):
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True); open(f'{RUN}/log.txt', 'a').write(line + '\n')

# ---------------------------------------------------------------- base render access
META = jload(f'{BASE}/meta.json')

@lru_cache(maxsize=24)
def chunk(cx, cy):
    p = f'{BASE}/chunks/{cx}_{cy}.png'
    return Image.open(p).convert('RGB') if os.path.exists(p) else None

def base_crop(x0, y0, w, h):
    C = META['chunk']; out = Image.new('RGB', (w, h), OFFMAP)
    for cx in range(max(0, x0 // C), (x0 + w - 1) // C + 1):
        for cy in range(max(0, y0 // C), (y0 + h - 1) // C + 1):
            im = chunk(cx, cy)
            if im is not None: out.paste(im, (cx * C - x0, cy * C - y0))
    return out

# ---------------------------------------------------------------- plan
def hint_marks():
    """canvas positions of the hand-written LANDMARKS (rank -1) and of named OSM places (DATA/pois.json)"""
    xy = lambda lon, lat: ll_to_px(META, lon, lat)
    marks = [(*xy(lon, lat), text, -1) for lat, lon, text in LANDMARKS]
    for p in (jload(f'{DATA}/pois.json') or []):
        x, y = xy(p['lon'], p['lat'])
        if all(math.hypot(x - mx, y - my) > 600 for mx, my, _, r in marks if r < 0):     # ~150 m clear of a landmark
            marks.append((x, y, f"{p['name']}, {p['what']}", p['rank']))
    return marks

def area_marks():
    """area hints (DATA/area_hints.json, e.g. the airport) as canvas polygons"""
    from shapely.geometry import shape
    from shapely import transform as stf
    def iso(c): return np.column_stack(ll_to_px(META, c[:, 0], c[:, 1]))
    return [(stf(shape(a['geometry']), iso), a['text']) for a in (jload(f'{DATA}/area_hints.json') or [])]

def tile_hints(x0, y0, marks, most=6, areas=()):
    """what this tile contains, most important first, each with a rough position"""
    inside = sorted((r, x, y, text) for x, y, text, r in marks if x0 + 40 <= x <= x0 + T - 40 and y0 + 40 <= y <= y0 + T - 40)[:most]
    def where(x, y):
        u, v = (x - x0) / T, (y - y0) / T
        return (('top ' if v < 0.38 else 'bottom ' if v > 0.62 else '') + ('left' if u < 0.38 else 'right' if u > 0.62 else '')).strip() or 'centre'
    from shapely.geometry import box as sbox
    cell = sbox(x0 + 128, y0 + 128, x0 + T - 128, y0 + T - 128)
    whole = [text for poly, text in areas if poly.intersection(cell).area > 0.1 * cell.area]
    return dict(hints=whole + [f'{text} (near the {where(x, y)})' for r, x, y, text in inside],
                landmarks=[text for r, x, y, text in inside if r < 0])

def refresh_hints():
    st = jload(f'{RUN}/state.json'); marks = hint_marks(); areas = area_marks(); n = 0
    for t in st['tiles'].values():
        if t['status'] == 'pending' and not t.get('imported'): t.update(tile_hints(t['x0'], t['y0'], marks, areas=areas)); n += bool(t['hints'])
    jsave(f'{RUN}/state.json', st); log(f'hints refreshed: {n} pending tiles have hints ({len(marks)} marks)')

def plan():
    os.makedirs(f'{RUN}/inputs', exist_ok=True); os.makedirs(f'{RUN}/outs', exist_ok=True)
    W, H = META['width'], META['height']
    prev = Image.open(f'{BASE}/preview.png').convert('RGB'); f = W / prev.width
    a = np.asarray(prev).astype(int)
    content = ~((abs(a[..., 0] - OFFMAP[0]) < 4) & (abs(a[..., 1] - OFFMAP[1]) < 4) & (abs(a[..., 2] - OFFMAP[2]) < 4))
    marks = hint_marks(); areas = area_marks()
    core = None
    if CORE:                                      # the outline at preview scale
        from shapely.geometry import shape
        from PIL import ImageDraw
        g = shape(jload(CORE)['geometry']); m = Image.new('L', prev.size, 0); d = ImageDraw.Draw(m)
        for poly in getattr(g, 'geoms', [g]):
            x, y = ll_to_px(META, *np.array(poly.exterior.coords).T); d.polygon(list(zip(x / f, y / f)), fill=1)
        core = np.asarray(m).astype(bool)
    tiles = {}
    for j in range(math.ceil((H - OV) / ST)):
        for i in range(math.ceil((W - OV) / ST)):
            x0, y0 = i * ST, j * ST
            sl = content[int(y0 / f):int((y0 + T) / f) + 1, int(x0 / f):int((x0 + T) / f) + 1]
            if not sl.size or sl.mean() <= 0.02: continue
            if core is not None and not core[int(y0 / f):int((y0 + T) / f) + 1, int(x0 / f):int((x0 + T) / f) + 1].any(): continue
            tiles[f'{i}_{j}'] = dict(i=i, j=j, x0=x0, y0=y0, pas=(i + j) % 2, tries=[], status='pending', **tile_hints(x0, y0, marks, areas=areas))
    deep = np.abs(a - np.array([63, 143, 184])).sum(-1) < 12      # open sea needs no AI: the stitch lays one sea texture there
    for t in tiles.values():
        sl = (slice(int(t['y0'] / f), int((t['y0'] + T) / f) + 1), slice(int(t['x0'] / f), int((t['x0'] + T) / f) + 1))
        if deep[sl][content[sl]].mean() > 0.97: t['status'] = 'sea'
    if IMPORT:                                    # expansion: finished tiles carry over
        im = jload(os.environ.get('AI_IMPORT_META', 'out/meta.json'))
        assert im.get('view', 'ne') == META.get('view', 'ne'), 'that run was drawn from another viewpoint; its tiles cannot be reused'
        o0 = im['origin']
        di, dj = (o0[0] - META['origin'][0]) // ST, (o0[1] - META['origin'][1]) // ST
        n_imp = 0
        for t0 in jload(f'{IMPORT}/state.json')['tiles'].values():
            t = tiles.get(f"{t0['i'] + di}_{t0['j'] + dj}"); c0 = chosen(t0)
            if t is None or c0 is None or t['status'] == 'sea': continue
            t.update(status='accepted', imported=True, tries=[dict(c0, wave=wave_of(t0, c0))]); n_imp += 1
        log(f"imported {n_imp} finished tiles from {IMPORT} (shift {di},{dj}); {sum(t['status'] == 'sea' for t in tiles.values())} open-sea tiles skipped")
    for k, t in sorted(tiles.items(), key=lambda kv: (kv[1]['j'], kv[1]['i'])):
        if t['pas'] != 0 or t['status'] != 'pending': continue
        if IMPORT: t['border'] = border_input(k, t, tiles, f'{RUN}/inputs/{k}.png')   # finished neighbours in the border strips
        else: base_crop(t['x0'], t['y0'], T, T).save(f'{RUN}/inputs/{k}.png')
    jsave(f'{RUN}/state.json', dict(tiles=tiles, jobs=[]))
    n0 = sum(t['pas'] == 0 for t in tiles.values())
    log(f'plan: {len(tiles)} tiles ({n0} pass 1, {len(tiles) - n0} pass 2), {sum(bool(t["hints"]) for t in tiles.values())} with landmark hints')

# ---------------------------------------------------------------- pass-2 inputs
def best(t):
    ok = [x for x in t['tries'] if x.get('check')]
    return min(ok, key=lambda x: x['check']['score']) if ok else None

def chosen(t):
    tries = [x for x in t['tries'] if x.get('check')]
    if not tries: return None
    ok_redo = [x for x in tries if x.get('wave', 0) >= 2 and x['check']['ok']]
    return min(ok_redo or tries, key=lambda x: x['check']['score'])

def wave_of(t, tr_):
    return tr_.get('wave', t['pas'])

NEIGH = {'left': (-1, 0, (0, 0, OV, T), (ST, 0, T, T)), 'right': (1, 0, (ST, 0, T, T), (0, 0, OV, T)),
         'top': (0, -1, (0, 0, T, OV), (0, ST, T, T)), 'bottom': (0, 1, (0, ST, T, T), (0, 0, T, OV))}

def pass2_input(k, t, tiles):  # original pass 2 (kept for resumability)
    inp = base_crop(t['x0'], t['y0'], T, T); border = []
    for side, (di, dj, dst_box, src_box) in NEIGH.items():
        nb = tiles.get(f"{t['i'] + di}_{t['j'] + dj}")
        b = best(nb) if nb else None
        if not b: continue
        art = Image.open(b['path']).resize((T, T), Image.LANCZOS)
        inp.paste(art.crop(src_box), dst_box[:2]); border.append(side)
    inp.save(f'{RUN}/inputs/{k}.png'); t['border'] = border

# ---------------------------------------------------------------- batch I/O
def no_water(k, t):
    from ai_checks import is_water
    a = np.asarray(base_crop(t['x0'], t['y0'], T, T).resize((128, 128), Image.BOX)).astype(int)
    return is_water(a).mean() < 0.002

@lru_cache(maxsize=1)
def style_ref():
    buf = io.BytesIO(); Image.open(f'{RUN}/style_ref.png').save(buf, 'JPEG', quality=94, subsampling=0)
    return {'inline_data': {'mime_type': 'image/jpeg', 'data': base64.b64encode(buf.getvalue()).decode()}}

def client():
    return genai.Client(api_key=os.environ['GEMINI_API_KEY'],                 # a stalled download fails after 10 min
                        http_options=types.HttpOptions(timeout=600_000))      # instead of hanging the run (2026-11-10)

@lru_cache(maxsize=1)
def refs():
    """landmark text -> openly licensed reference photo (refs_x.py), as an inline image part"""
    out = {}
    for text, c in (jload(f'{RUN}/refs/credits.json') or {}).items():
        buf = io.BytesIO(); Image.open(c['path']).convert('RGB').save(buf, 'JPEG', quality=90)
        out[text] = (c['name'], {'inline_data': {'mime_type': 'image/jpeg', 'data': base64.b64encode(buf.getvalue()).decode()}})
    return out

def request_line(key, k, t, inp=None, border=None):
    prompt = ai_tile.PROMPT + '\n' + STYLE + '\n' + ANTI_COPY + '\n' + STANDING
    if t['hints']:
        prompt += ('\nThis tile contains these real places (positions approximate): ' + '; '.join(t['hints'])
                   + '. Draw each one as described, where it stands in the first image.')
    border = t.get('border') if border is None else border
    if no_water(k, t):
        prompt += '\nThere is NO sea, river or pond anywhere in this tile; do not draw any water.'
    if border:
        prompt += (f"\nThe {', '.join(border)} border strips of the input ({OV * 100 // T}% wide) are ALREADY finished art from "
                   'neighbouring tiles. Continue them seamlessly where they meet the centre, and redraw the whole centre, which is still a '
                   'flat placeholder, in the same rich detail.')
    buf = io.BytesIO(); Image.open(inp or f'{RUN}/inputs/{k}.png').save(buf, 'JPEG', quality=94, subsampling=0)
    img = {'inline_data': {'mime_type': 'image/jpeg', 'data': base64.b64encode(buf.getvalue()).decode()}}
    photos = [refs()[x] for x in t.get('landmarks', []) if x in refs()][:2]
    if photos:
        prompt += ('\nThe images after the style reference are real photographs of ' + ' and '.join(n for n, _ in photos)
                   + ', in that order. Use them only for each landmark\'s true shape, materials and colours; keep its position and size '
                   'from the first image and draw it in the same isometric pixel-art style as the rest of the map, never as a photo.')
    return json.dumps({'key': key, 'request': {
        'contents': [{'role': 'user', 'parts': [{'text': prompt}, img, style_ref(), *[p for _, p in photos]]}],
        'generation_config': {'response_modalities': ['IMAGE'], 'image_config': {'aspect_ratio': '1:1', 'image_size': '2K'}}}})

def spent(st): return sum(1 for t in st['tiles'].values() if not t.get('imported') for _ in t['tries']) * COST

def over_cap(st, n):
    if spent(st) + n * COST <= CAP: return False
    log(f'spend cap ${CAP:.0f} reached (spent ~${spent(st):.0f}, next job ~${n * COST:.0f}); not submitting'); return True

def submit(st, pas, rnd, limit=None):
    tiles = st['tiles']
    todo = [k for k, t in sorted(tiles.items()) if t['pas'] == pas and t['status'] == 'pending' and len(t['tries']) == rnd]
    if limit: todo = sorted(todo, key=lambda k: not tiles[k]['hints'])[:limit]
    if ONLY: todo = [k for k in todo if k in ONLY]
    if not todo: return 0
    c = client()
    for n, s in enumerate(range(0, len(todo), JOB_MAX)):
        part = todo[s:s + JOB_MAX]
        if over_cap(st, len(part)): return s
        path = f'{RUN}/batch_p{pas + 1}_r{rnd + 1}_{n}.jsonl'
        with open(path, 'w') as fh:
            for k in part: fh.write(request_line(f'{k}|{rnd}', k, tiles[k]) + '\n')
        log(f'uploading {path} ({os.path.getsize(path) / 1e6:.0f} MB, {len(part)} tiles)')
        f = c.files.upload(file=path, config=types.UploadFileConfig(display_name=os.path.basename(path), mime_type='jsonl'))
        while True:
            try:
                job = c.batches.create(model=MODEL, src=f.name, config={'display_name': f'chennai-p{pas + 1}-r{rnd + 1}-{n}'}); break
            except Exception as ex:
                log(f'create failed ({str(ex)[:160]}), waiting for running jobs'); wait(st, quiet=True); time.sleep(120)
        st['jobs'].append(dict(name=job.name, pas=pas, rnd=rnd, keys=part, state='SUBMITTED', file=path, src=f.name))
        for k in part: tiles[k]['tries'].append(dict(job=job.name))
        jsave(f'{RUN}/state.json', st)
        log(f'submitted {job.name} with {len(part)} tiles')
    return len(todo)

def collect(st, job, j):
    c = client(); tiles = st['tiles']
    raw = c.files.download(file=j.dest.file_name)
    os.makedirs(f'{RUN}/results', exist_ok=True)
    rp = f"{RUN}/results/{job['name'].split('/')[-1]}.jsonl"; open(rp, 'wb').write(raw)
    def handle(line):
        d = json.loads(line); k, rnd = d['key'].split('|'); rnd = int(rnd); t = tiles[k]
        img = None
        for cand in (d.get('response') or {}).get('candidates', []):
            for part in (cand.get('content') or {}).get('parts', []):
                blob = part.get('inlineData') or part.get('inline_data')
                if blob: img = Image.open(io.BytesIO(base64.b64decode(blob['data']))).convert('RGB')
        if img is None: return k, rnd, None, str(d.get('error') or d.get('response', {}).get('promptFeedback') or 'no image')[:200]
        img = img.resize((T * UP, T * UP), Image.LANCZOS)
        p = f'{RUN}/outs/{k}_t{rnd}.png'; img.save(p, compress_level=1)
        tr0 = t['tries'][rnd]
        return k, rnd, p, check(Image.open(tr0.get('input', f'{RUN}/inputs/{k}.png')), img, centre_only=bool(tr0.get('border', t.get('border'))))
    lines = [l for l in raw.decode().splitlines() if l.strip()]
    with ThreadPoolExecutor(8) as ex:
        for k, rnd, p, res in ex.map(handle, lines):
            tr_ = tiles[k]['tries'][rnd]
            if p: tr_.update(path=p, check=res)
            else: tr_.update(error=res)
    for k in job['keys']:
        t = tiles[k]; last = t['tries'][-1]
        if t.get('force_redo') and last.get('check', {}).get('ok'): t.pop('force_redo')
        if last.get('check', {}).get('ok'): t['status'] = 'accepted'
        elif len(t['tries']) >= TRIES: t['status'] = 'done_best' if best(t) else 'failed'
    job['state'] = 'COLLECTED'
    idx = job.get('idx') or {k: job['rnd'] for k in job['keys']}
    ok = sum(1 for k in job['keys'] if tiles[k]['tries'][idx[k]].get('check', {}).get('ok'))
    log(f"collected {job['name']}: {len(lines)} results, {ok}/{len(job['keys'])} passed checks")
    if IMPORT:                                   # expansion runs keep only the extracted PNGs, not the raw downloads / uploads
        for f in (rp, job.get('file')):
            if f and os.path.exists(f): os.remove(f)

def drop_upload(c, job):
    """free Gemini file storage (20 GB cap) once a job no longer needs its input"""
    if not job.get('src'): return
    try: c.files.delete(name=job.pop('src'))
    except Exception as ex: log(f"could not delete input of {job['name']}: {str(ex)[:120]}")

def wait(st, quiet=False):
    c = client()
    while True:
        open_jobs = [j for j in st['jobs'] if j['state'] not in ('COLLECTED', 'DEAD')]
        if not open_jobs: return
        for job in open_jobs:
            try: j = c.batches.get(name=job['name']); s = j.state.name
            except Exception as ex: log(f"status check failed for {job['name']} ({str(ex)[:100]}), retrying"); continue
            if s != job['state']:
                job['state'] = s; jsave(f'{RUN}/state.json', st); log(f"{job['name']}: {s}")
            if s in ('JOB_STATE_SUCCEEDED', 'JOB_STATE_PARTIALLY_SUCCEEDED'):
                collect(st, job, j); drop_upload(c, job); jsave(f'{RUN}/state.json', st)
            elif s in ('JOB_STATE_FAILED', 'JOB_STATE_CANCELLED', 'JOB_STATE_EXPIRED'):
                log(f"{job['name']} ended {s}: {j.error}"); job['state'] = 'DEAD'
                idx = job.get('idx') or {k: job['rnd'] for k in job['keys']}
                for k in job['keys']: st['tiles'][k]['tries'][idx[k]]['error'] = s
                drop_upload(c, job); jsave(f'{RUN}/state.json', st)
        if quiet: return
        time.sleep(60)

def run(limit=None):
    st = jload(f'{RUN}/state.json')
    for pas in (0, 1):
        if pas == 1:
            for k, t in st['tiles'].items():
                if t['pas'] == 1 and (not ONLY or k in ONLY) and not os.path.exists(f'{RUN}/inputs/{k}.png'): pass2_input(k, t, st['tiles'])
            jsave(f'{RUN}/state.json', st); log('pass 2 inputs built')
        for rnd in range(TRIES):
            wait(st)
            n = submit(st, pas, rnd, limit)
            if n: log(f'pass {pas + 1} round {rnd + 1}: {n} tiles submitted')
            wait(st)
        left = [k for k, t in st['tiles'].items() if t['pas'] == pas and t['status'] == 'pending']
        if left and not (limit or ONLY): log(f'pass {pas + 1}: {len(left)} tiles still pending'); return
        if limit: log('sample run: stopping after pass 1'); return
    log('both passes complete')

# ---------------------------------------------------------------- stitch
def vseam(cost):
    H, W = cost.shape; M = cost.astype(np.float64).copy(); back = np.zeros((H, W), np.int8)
    for y in range(1, H):
        p = M[y - 1]; cand = np.vstack([np.r_[np.inf, p[:-1]], p, np.r_[p[1:], np.inf]])
        idx = cand.argmin(0); M[y] += cand[idx, np.arange(W)]; back[y] = idx - 1
    path = np.zeros(H, int); path[-1] = int(M[-1].argmin())
    for y in range(H - 1, 0, -1): path[y - 1] = path[y] + back[y, path[y]]
    return path

def seam_mask(k, t, tiles):
    """alpha for a layered tile: 1 inside the min-difference seams cut through each neighbour's overlap strip"""
    me = np.asarray(Image.open(chosen(t)['path'])).astype(np.int16); N = T * UP; O = OV * UP
    alpha = np.ones((N, N), bool); lo, hi = int(O * 0.12), int(O * 0.88)
    for side, (di, dj, dst_box, src_box) in NEIGH.items():
        nb = tiles.get(f"{t['i'] + di}_{t['j'] + dj}"); b = chosen(nb) if nb else None
        if not b: continue
        other = np.asarray(Image.open(b['path'])).astype(np.int16)
        sx0, sy0, sx1, sy1 = [v * UP for v in src_box]; dx0, dy0, dx1, dy1 = [v * UP for v in dst_box]
        diff = np.abs(me[dy0:dy1, dx0:dx1] - other[sy0:sy1, sx0:sx1]).sum(-1).astype(np.float32)
        diff = np.asarray(Image.fromarray(np.clip(diff / 3, 0, 255).astype(np.uint8)).filter(ImageFilter.BoxBlur(3))).astype(np.float32)
        if side in ('top', 'bottom'): diff = diff.T
        band = diff[:, lo:hi] if side in ('left', 'top') else diff[:, O - hi:O - lo]
        path = vseam(band) + (lo if side in ('left', 'top') else O - hi)
        cols = np.arange(O)[None, :]
        keep = cols >= path[:, None] if side in ('left', 'top') else cols < path[:, None]
        full = np.ones((N, N), bool)
        if side == 'left': full[:, :O] = keep
        elif side == 'right': full[:, N - O:] = keep
        elif side == 'top': full[:O, :] = keep.T
        else: full[N - O:, :] = keep.T
        alpha &= full
    m = Image.fromarray((alpha * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))
    m.save(mask_path(k, t))

def mask_path(k, t):
    return f"{RUN}/masks/{k}_{t['tries'].index(chosen(t))}.png"

def match_neighbours(tiles, iters=400, lam=0.05):
    """per-tile RGB gains that make neighbouring tiles agree where they overlap (the Isometric SF colour correction)"""
    from ai_checks import is_water
    keys = [k for k, t in tiles.items() if chosen(t)]; idx = {k: n for n, k in enumerate(keys)}; o = OV * 256 // T
    with ThreadPoolExecutor(8) as ex:
        sm = dict(zip(keys, ex.map(lambda k: np.asarray(Image.open(chosen(tiles[k])['path']).resize((256, 256), Image.BOX)).astype(np.float32), keys)))
    I, J, D, Wt = [], [], [], []
    for k in keys:
        t = tiles[k]
        for di, dj in ((1, 0), (0, 1)):
            nb = f"{t['i'] + di}_{t['j'] + dj}"
            if nb not in sm: continue
            a, b = (sm[k][:, 256 - o:], sm[nb][:, :o]) if di else (sm[k][256 - o:, :], sm[nb][:o, :])
            m = ~(is_water(a) | is_water(b)) & (np.abs(a - OFFMAP).sum(-1) > 12) & (np.abs(b - OFFMAP).sum(-1) > 12)
            if m.sum() < 300: continue
            I.append(idx[k]); J.append(idx[nb]); D.append(np.log(b[m].mean(0) + 1) - np.log(a[m].mean(0) + 1)); Wt.append(min(m.sum(), 4000) / 4000)
    I, J, D, Wt = np.array(I), np.array(J), np.array(D), np.array(Wt)[:, None]
    g = np.zeros((len(keys), 3))
    for _ in range(iters):                        # Jacobi relaxation of  g_a - g_b = log(b) - log(a), pulled weakly towards 1
        num = np.zeros_like(g); den = np.full((len(keys), 1), lam)
        np.add.at(num, I, Wt * (g[J] + D)); np.add.at(den, I, Wt)
        np.add.at(num, J, Wt * (g[I] - D)); np.add.at(den, J, Wt)
        g = num / den
    log(f'colour matching: {len(I)} overlaps between {len(keys)} tiles')
    return {k: np.clip(np.exp(g[n]), 0.85, 1.15) for k, n in idx.items()}

def clashes(pct=94.0, floor=28.0):
    """mark force_redo on tiles whose land clashes with a neighbour in the overlap (sand against grey ground, two different
    pavements): after the stitch's own colour matching, compare 16 px block means of the two overlap strips; pairs above
    the pct percentile (and the floor) clash, and one tile of each pair is redrawn around the other by `redo`"""
    from ai_checks import is_water
    st = jload(f'{RUN}/state.json'); tiles = st['tiles']
    keys = [k for k, t in tiles.items() if chosen(t)]; o = OV * 256 // T
    with ThreadPoolExecutor(8) as ex:
        sm = dict(zip(keys, ex.map(lambda k: np.asarray(Image.open(chosen(tiles[k])['path']).resize((256, 256), Image.BOX)).astype(np.float32), keys)))
    gains = match_neighbours(tiles)
    def blocks(a): h, w = a.shape[:2]; return a[:h - h % 16, :w - w % 16].reshape(h // 16, 16, w // 16, 16, 3).mean((1, 3))
    pairs = []
    for k in keys:
        t = tiles[k]
        for di, dj in ((1, 0), (0, 1)):
            nb = f"{t['i'] + di}_{t['j'] + dj}"
            if nb not in sm: continue
            a, b = (sm[k][:, 256 - o:], sm[nb][:, :o]) if di else (sm[k][256 - o:, :], sm[nb][:o, :])
            land = blocks((~(is_water(a) | is_water(b))).astype(np.float32)[..., None].repeat(3, -1))[..., 0] > 0.9
            if land.sum() < 6: continue
            d = np.abs(blocks(a * gains[k]) - blocks(b * gains[nb])).sum(-1)[land]
            pairs.append((float(np.median(d)), k, nb))
    if not pairs: log('clashes: no land overlaps'); return
    cut = max(floor, float(np.percentile([p[0] for p in pairs], pct)))
    bad = [(sc, a, b) for sc, a, b in pairs if sc > cut]
    count = {}
    for _, a, b in bad: count[a] = count.get(a, 0) + 1; count[b] = count.get(b, 0) + 1
    mark = set()
    for _, a, b in bad:
        if any(x in mark for x in (a, b)): continue
        mark.add(max((a, b), key=lambda x: (count[x], tiles[x]['pas'] == 0)))   # the tile in more clashes; pass 1 on a tie
    for k in mark: tiles[k]['force_redo'] = True
    jsave(f'{RUN}/state.json', st)
    q = np.percentile([p[0] for p in pairs], [50, 90, 99]).round(1)
    log(f'clashes: {len(pairs)} land overlaps (median, 90th, 99th: {q.tolist()}), cut {cut:.1f}, {len(bad)} clash; '
        f'{len(mark)} tiles marked for redo (~${len(mark) * 1.5 * COST:.0f})')

def stitch():
    st = jload(f'{RUN}/state.json'); tiles = st['tiles']
    os.makedirs(f'{RUN}/masks', exist_ok=True); os.makedirs(f'{OUT}/chunks', exist_ok=True)
    layered = [(k, t) for k, t in tiles.items() if chosen(t) and wave_of(t, chosen(t)) >= 1]
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(lambda kt: seam_mask(kt[0], kt[1], tiles) if not os.path.exists(mask_path(*kt)) else None, layered))
    log(f'{len(layered)} seam masks ready')
    from ai_checks import is_water
    def tone(t):
        a = np.asarray(Image.open(chosen(t)['path']).resize((256, 256), Image.BOX)).astype(np.float32); w = is_water(a)
        land, water = a[~w], a[w]
        return (land.mean(0) if len(land) > 2000 else None), (water.mean(0) if len(water) > 2000 else None)
    tones = {k: tone(t) for k, t in tiles.items() if chosen(t)}
    gains = {}
    for i, name in ((1, 'water'),):
        target = np.median(np.array([v[i] for v in tones.values() if v[i] is not None]), 0)
        for k, v in tones.items():
            gains.setdefault(k, [np.ones(3), np.ones(3)])[i] = np.clip(1 + 0.8 * (target / v[i] - 1), 0.82, 1.18) if v[i] is not None else np.ones(3)
        log(f'{name} tone target {target.round(1)}, gain spread {np.std([g[i] for g in gains.values()], 0).round(3)}')
    for k, g in match_neighbours(tiles).items(): gains[k][0] = g
    log(f"land: per-tile neighbour matching, gain spread {np.std([g[0] for g in gains.values()], 0).round(3)}")
    def load(k, t):
        img = np.asarray(Image.open(chosen(t)['path'])).astype(np.float32)
        w = np.asarray(Image.fromarray((is_water(img) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(6))).astype(np.float32)[..., None] / 255
        gl, gw = (g.astype(np.float32)[None, None, :] for g in gains[k])
        return img * (gl * (1 - w) + gw * w)
    sea_tex = np.asarray(Image.open(f'{RUN}/sea_seamless.png')).astype(np.float32) if os.path.exists(f'{RUN}/sea_seamless.png') else None
    W, H, C = META['width'] * UP, META['height'] * UP, 4096
    N = T * UP; ramp = np.clip(np.minimum(np.arange(N), np.arange(N)[::-1]) / (OV * UP), 0.02, 1).astype(np.float32)
    feather = (ramp[:, None] * ramp[None, :])[..., None]
    def one(key):
        cx, cy = key; X0, Y0 = cx * C, cy * C
        base = base_crop(X0 // UP, Y0 // UP, C // UP, C // UP).resize((C, C), Image.NEAREST)
        canvas = np.asarray(base).astype(np.float32); off = np.all(canvas == np.array(OFFMAP, np.float32), -1)
        acc = np.zeros((C, C, 3), np.float32); ws = np.zeros((C, C, 1), np.float32)
        near = by_chunk.get(key, [])
        def window(t):
            tx, ty = t['x0'] * UP - X0, t['y0'] * UP - Y0
            return (slice(max(0, ty), min(C, ty + N)), slice(max(0, tx), min(C, tx + N))), (slice(max(0, -ty), min(N, C - ty)), slice(max(0, -tx), min(N, C - tx)))
        for k, t in near:
            if wave_of(t, chosen(t)) != 0: continue
            dst, src = window(t); img = load(k, t)
            acc[dst] += img[src] * feather[src]; ws[dst] += feather[src]
        canvas = np.where(ws > 0, acc / np.maximum(ws, 1e-6), canvas)
        for k, t in sorted(near, key=lambda kt: wave_of(kt[1], chosen(kt[1]))):
            if wave_of(t, chosen(t)) == 0: continue
            dst, src = window(t); img = load(k, t)
            a = (np.asarray(Image.open(mask_path(k, t))).astype(np.float32) / 255)[..., None]
            canvas[dst] = canvas[dst] * (1 - a[src]) + img[src] * a[src]
        if sea_tex is not None:   # one coherent texture for sea more than ~7 m offshore (harbour basins too), feathered into the AI foam line
            bsm = np.asarray(base.resize((C // 32, C // 32), Image.BOX)).astype(np.float32)   # 32 px cells average out wave lines
            deep = ((np.abs(bsm - np.array([63, 143, 184], np.float32)).sum(-1) < 22) |      # sea beyond 90 m
                    (np.abs(bsm - np.array([79, 158, 196], np.float32)).sum(-1) < 16) |      # 35-90 m
                    (np.abs(bsm - np.array([102, 179, 207], np.float32)).sum(-1) < 16)).astype(np.uint8) * 255   # 7-35 m: the AI keeps only the foam line
            dm = Image.fromarray(deep).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(7))   # close the speckle wave lines leave, then pull back from the shore
            dm = dm.filter(ImageFilter.GaussianBlur(2)).resize((C, C), Image.BILINEAR)
            m = (np.asarray(dm).astype(np.float32) / 255)[..., None]
            if m.max() > 0:
                n = sea_tex.shape[0]; ys, xs = (np.arange(C) + Y0) % n, (np.arange(C) + X0) % n
                canvas = canvas * (1 - m) + sea_tex[ys][:, xs] * m
        canvas[off] = OFFMAP
        Image.fromarray(canvas.clip(0, 255).astype(np.uint8)).save(f'{OUT}/chunks/{cx}_{cy}.png', compress_level=1)
        return key
    by_chunk = {}
    for k, t in tiles.items():
        if not chosen(t): continue
        for cx in range(t['x0'] * UP // C, (t['x0'] * UP + N - 1) // C + 1):
            for cy in range(t['y0'] * UP // C, (t['y0'] * UP + N - 1) // C + 1): by_chunk.setdefault((cx, cy), []).append((k, t))
    keys = sorted({(cx, cy) for bx, by in ((int(a), int(b)) for a, b in (os.path.basename(f)[:-4].split('_') for f in os.listdir(f'{BASE}/chunks')))
                   for cx in range(bx * META['chunk'] * UP // C, ((bx + 1) * META['chunk'] * UP - 1) // C + 1)
                   for cy in range(by * META['chunk'] * UP // C, ((by + 1) * META['chunk'] * UP - 1) // C + 1)})
    keys = [k for k in keys if k in by_chunk]          # only where the AI drew; the ring lives in the procedural layer underneath
    if ONLY: keys = sorted(k for k in keys if any(kt[0] in ONLY for kt in by_chunk.get(k, [])))   # a sample: just its chunks
    log(f'{len(keys)} output chunks with content')
    with ThreadPoolExecutor(6) as ex:
        for n, _ in enumerate(ex.map(one, keys), 1):
            if n % 50 == 0: log(f'stitched {n}/{len(keys)} chunks')
    places = [dict(p, x=p['x'] * UP, y=p['y'] * UP) for p in META['places']]
    jsave(f'{OUT}/meta.json', dict(width=W, height=H, chunk=C, ncx=math.ceil(W / C), ncy=math.ceil(H / C), scale=META['scale'] * UP,
                                   origin=[o * UP for o in META['origin']], view=META.get('view', 'ne'), bbox=META['bbox'], places=places))
    log('stitch complete')

def border_input(k, t, tiles, path):
    """procedural tile with finished neighbour art pasted into its border strips, skipping strips that are placeholders"""
    from ai_checks import surface_lazy
    inp = base_crop(t['x0'], t['y0'], T, T); base = inp.copy(); border = []
    for side, (di, dj, dst_box, src_box) in NEIGH.items():
        nb = tiles.get(f"{t['i'] + di}_{t['j'] + dj}"); b = chosen(nb) if nb else None
        if not b: continue
        strip = Image.open(b['path']).resize((T, T), Image.LANCZOS).crop(src_box)
        if any(v is not None and v > 0.5 for v in surface_lazy(base.crop(dst_box), strip)): continue
        inp.paste(strip, dst_box[:2]); border.append(side)
    inp.save(path); return border

def redo(attempts=3, waves=((2, 0), (3, 1))):
    st = jload(f'{RUN}/state.json'); tiles = st['tiles']; c = client()
    for wave, pas in waves:
        for a in range(attempts):
            wait(st)
            keys = [k for k, t in sorted(tiles.items()) if t['pas'] == pas and chosen(t) and not t.get('imported') and (not chosen(t)['check']['ok'] or t.get('force_redo'))
                    and sum(1 for x in t['tries'] if x.get('wave') == wave) == a]
            if not keys: break
            log(f'redo wave {wave} attempt {a + 1}: {len(keys)} tiles')
            for n, s0 in enumerate(range(0, len(keys), JOB_MAX)):
                part = keys[s0:s0 + JOB_MAX]; path = f'{RUN}/batch_w{wave}_a{a + 1}_{n}.jsonl'; idx = {}
                if over_cap(st, len(part)): return
                with open(path, 'w') as fh:
                    for k in part:
                        t = tiles[k]; ip = f'{RUN}/inputs/{k}_w{wave}a{a}.png'; border = border_input(k, t, tiles, ip)
                        idx[k] = len(t['tries']); t['tries'].append(dict(wave=wave, input=ip, border=border))
                        fh.write(request_line(f'{k}|{idx[k]}', k, t, inp=ip, border=border) + '\n')
                log(f'uploading {path} ({os.path.getsize(path) / 1e6:.0f} MB, {len(part)} tiles)')
                f = c.files.upload(file=path, config=types.UploadFileConfig(display_name=os.path.basename(path), mime_type='jsonl'))
                job = c.batches.create(model=MODEL, src=f.name, config={'display_name': f'chennai-w{wave}-a{a + 1}-{n}'})
                for k in part: tiles[k]['tries'][idx[k]]['job'] = job.name
                st['jobs'].append(dict(name=job.name, pas=pas, rnd=None, idx=idx, keys=part, state='SUBMITTED', file=path, src=f.name))
                jsave(f'{RUN}/state.json', st); log(f'submitted {job.name} with {len(part)} tiles')
            wait(st)
    left = sum(1 for t in tiles.values() if chosen(t) and not chosen(t)['check']['ok'])
    log(f'redo complete, {left} tiles still below the bar (best attempt kept)')

def full_surface_check():
    """flag tiles whose chosen art leaves placeholder sand or water anywhere in the tile (borders included)"""
    from ai_checks import surface_lazy
    st = jload(f'{RUN}/state.json'); tiles = st['tiles']
    def one(kt):
        k, t = kt; c = chosen(t)
        if not c: return k, (None, None)
        return k, surface_lazy(base_crop(t['x0'], t['y0'], T, T), Image.open(c['path']))
    with ThreadPoolExecutor(8) as ex: res = dict(ex.map(one, tiles.items()))
    flagged = [k for k, (sa, wa) in res.items() if (sa or 0) > 0.5 or (wa or 0) > 0.5]
    for k in flagged: tiles[k]['force_redo'] = True
    jsave(f'{RUN}/state.json', st); log(f'full surface check: {len(flagged)} tiles flagged for placeholder sand or water')
    return flagged

def recheck():
    """re-score every finished try with the current checks and refresh tile status"""
    st = jload(f'{RUN}/state.json'); n = flipped = 0
    for k, t in st['tiles'].items():
        for tr_ in t['tries']:
            if tr_.get('path'):
                was = tr_.get('check', {}).get('ok')
                tr_['check'] = check(Image.open(tr_.get('input', f'{RUN}/inputs/{k}.png')), Image.open(tr_['path']),
                                     centre_only=bool(tr_.get('border', t.get('border') if t['pas'] else None))); n += 1
                flipped += (not was) and tr_['check']['ok']
        if t['tries'] and any(x.get('check', {}).get('ok') for x in t['tries']): t['status'] = 'accepted'
        elif len(t['tries']) >= TRIES: t['status'] = 'done_best' if best(t) else 'failed'
        elif t['tries'] and all(x.get('path') or x.get('error') for x in t['tries']): t['status'] = 'pending'
    jsave(f'{RUN}/state.json', st); log(f'rechecked {n} results, {flipped} now pass')

def status():
    st = jload(f'{RUN}/state.json')
    from collections import Counter
    print(Counter((('pass %d' % (t['pas'] + 1)), t['status'], len(t['tries'])) for t in st['tiles'].values()))
    for j in st['jobs']: print(j['name'], j['state'], f"pass {j['pas'] + 1} round {j['rnd'] + 1}", len(j['keys']))

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('cmd'); ap.add_argument('--limit', type=int); ap.add_argument('--only')
    a = ap.parse_args(); os.makedirs(RUN, exist_ok=True)
    if a.only: ONLY.update(open(a.only).read().split())
    {'plan': plan, 'run': lambda: run(a.limit), 'stitch': stitch, 'status': status, 'recheck': recheck, 'redo': redo,
     'polish': lambda: redo(waves=((4, 0), (5, 1))), 'surface': full_surface_check,
     'polish2': lambda: redo(waves=((6, 0), (7, 1))), 'hints': refresh_hints, 'clashes': clashes}[a.cmd]()
