"""Hand-guided redraw of specific tiles: N candidates via the standard API, chosen by eye, then layered on top.

  uv run python ai_fix.py gen KEY --sides top,left --n 3 --note "..."   # writes ai_run/fix/KEY_c{i}.png + montage
  uv run python ai_fix.py pick KEY i --wave 6                          # records candidate i as the tile's chosen try
"""
import argparse, base64, io, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
import requests
from PIL import Image
sys.argv, _argv = [sys.argv[0]], sys.argv
import ai_city as A
from ai_checks import check
sys.argv = _argv

BEACH = ('BEACH: part of this tile is Marina Beach. The flat sand and stick figures there are placeholders. Redraw the sand with grain, '
         'ripples and footprints, and fill it with a dense Sunday-evening Marina crowd: families sitting on mats, children, colourful umbrellas, '
         'food and toy stalls with tarps, kite and balloon sellers, a few horses, as busy and detailed as the rest of the map.')

def gen(key, sides, n, note):
    st = A.jload(f'{A.RUN}/state.json'); t = st['tiles'][key]
    inp = A.base_crop(t['x0'], t['y0'], A.T, A.T); border = []
    for side, (di, dj, dst_box, src_box) in A.NEIGH.items():
        if side not in sides: continue
        nb = st['tiles'].get(f"{t['i'] + di}_{t['j'] + dj}"); b = A.chosen(nb) if nb else None
        if not b: continue
        inp.paste(Image.open(b['path']).resize((A.T, A.T), Image.LANCZOS).crop(src_box), dst_box[:2]); border.append(side)
    os.makedirs(f'{A.RUN}/fix', exist_ok=True); ip = f'{A.RUN}/fix/{key}_in.png'; inp.save(ip)
    body = json.loads(A.request_line('x', key, t, inp=ip, border=border))['request']
    body['contents'][0]['parts'][0]['text'] += '\n' + note
    def one(i):
        for _ in range(3):
            r = requests.post(f'https://generativelanguage.googleapis.com/v1beta/{A.MODEL}:generateContent',
                              headers={'x-goog-api-key': os.environ['GEMINI_API_KEY']}, json=body, timeout=300)
            if r.status_code == 200:
                parts = [q for q in r.json()['candidates'][0]['content']['parts'] if 'inlineData' in q]
                if parts:
                    im = Image.open(io.BytesIO(base64.b64decode(parts[0]['inlineData']['data']))).convert('RGB').resize((A.T * A.UP,) * 2, Image.LANCZOS)
                    p = f'{A.RUN}/fix/{key}_c{i}.png'; im.save(p); return i, p, check(inp, im, centre_only=bool(border))
            time.sleep(5)
        return i, None, None
    with ThreadPoolExecutor(n) as ex: res = list(ex.map(one, range(n)))
    mont = Image.new('RGB', (512 * (n + 1), 512)); mont.paste(inp.resize((512, 512)), (0, 0))
    for i, p, c in res:
        if p: mont.paste(Image.open(p).resize((512, 512), Image.LANCZOS), (512 * (i + 1), 0))
        print(key, 'candidate', i, 'ok' if c and c['ok'] else 'x', {a: round(b, 3) for a, b in (c or {}).items() if isinstance(b, float)})
    mont.save(f'{A.RUN}/fix/{key}_montage.png'); json.dump(dict(border=border, input=ip), open(f'{A.RUN}/fix/{key}_meta.json', 'w'))

def pick(key, i, wave):
    st = A.jload(f'{A.RUN}/state.json'); t = st['tiles'][key]; meta = json.load(open(f'{A.RUN}/fix/{key}_meta.json'))
    p = f'{A.RUN}/fix/{key}_c{i}.png'
    c = check(Image.open(meta['input']), Image.open(p), centre_only=bool(meta['border'])); c['ok'] = True; c['score'] = -1.0  # hand-picked wins
    t['tries'].append(dict(wave=wave, input=meta['input'], border=meta['border'], path=p, check=c, manual=True))
    t.pop('force_redo', None); A.jsave(f'{A.RUN}/state.json', st); A.log(f'hand-picked candidate {i} for {key} at wave {wave}')

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('cmd'); ap.add_argument('key'); ap.add_argument('i', nargs='?', type=int)
    ap.add_argument('--sides', default='top,left,right,bottom'); ap.add_argument('--n', type=int, default=3)
    ap.add_argument('--note', default=BEACH); ap.add_argument('--wave', type=int, default=6)
    a = ap.parse_args()
    if a.cmd == 'gen': gen(a.key, a.sides.split(','), a.n, a.note)
    else: pick(a.key, a.i, a.wave)
