"""What the viewer needs to draw a whole metro line, where the trains' file holds only the part inside the painted city.

usage: uv run python qa/flyover/metro_more.py FULL [FILE]
  FULL   the routes with no cut to the painted map: uv run python metro_routes.py --out FULL
  FILE   the trains' file, changed in place (default web-app/web/public/metro_x6.json, made with --painted)

metro_routes.py --painted ends a route at the last station inside the painted map, so the Yellow Line's trains turn at
Thelliyaragaram. The line itself runs on to Poonamallee Bypass. This adds two fields to each LINE of FILE, both read only by
the viewer's drawing of the lines (metro.js), never by its trains:
  "km":   12.3     length of the whole line in service, from OpenStreetMap's relation: the map may hold less of it
  "more": [{"at": 1,                    which end of routes[0] the stretch leaves from: 0 its start, 1 its end
            "x": [x0, dx, ...],         points as in a ROUTE, at rail level, at routes[0]'s step, outwards from that end
            "y": [y0, dy, ...],           (the first point is the route's own end point)
            "st": [[i, "en", "ta"]],    stations on the stretch, outwards: i is the point a station stands at
            "off": [["en", "ta"]]}]     stations further out than the drawn map reaches, outwards
  A line with nothing beyond its routes has "more": [].
Tamil names OpenStreetMap lacks come from TA below (they deserve a native speaker's check).
"""
import json, math, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = f'{ROOT}/data_x6/metro_routes.json'
TA = {'Iyappanthangal': 'ஐயப்பன்தாங்கல்', 'Kattupakkam': 'காட்டுப்பாக்கம்', 'Kumananchavadi': 'குமணன்சாவடி', 'Karayanchavadi': 'கரையான்சாவடி',
      'Poonamallee Government Hospital': 'பூந்தமல்லி அரசு மருத்துவமனை', 'Poonamallee Bus Stand': 'பூந்தமல்லி பேருந்து நிலையம்',
      'Poonamallee Bypass': 'பூந்தமல்லி புறவழிச்சாலை'}

def tamil(s): return any('஀' <= c <= '௿' for c in s)
def plain(a):                                      # [x0, dx, dx, ...] as positions
    out, s = [], 0
    for v in a: s += v; out.append(s)
    return out
def metres(a, b):
    f = math.cos(math.radians((a['lat'] + b['lat']) / 2))
    return 6371008.8 * math.radians(math.hypot((a['lon'] - b['lon']) * f, a['lat'] - b['lat']))

def main():
    full = json.load(open(sys.argv[1])); path = sys.argv[2] if len(sys.argv) > 2 else f'{ROOT}/web-app/web/public/metro_x6.json'
    file = json.load(open(path)); els = json.load(open(RAW))['elements']
    rel = {e['id']: e for e in els if e['type'] == 'relation'}; node = {e['id']: e for e in els if e['type'] == 'node'}
    whole = {r['id']: r for L in full['lines'] for r in L['routes']}
    for L in file['lines']:
        R = L['routes'][0]; W = whole[R['id']]; r = rel[R['id']]
        L['km'] = round(sum(metres(a, b) for m in r['members'] if m['type'] == 'way' and m['role'] == '' for a, b in zip(m['geometry'], m['geometry'][1:])) / 1000, 1)
        x, y, X, Y = plain(R['x']), plain(R['y']), plain(W['x']), plain(W['y'])
        assert abs(R['step'] - W['step']) < 1e-3, 'the two files were not made from the same tracks'
        i0 = next(i for i in range(len(X)) if (X[i], Y[i]) == (x[0], y[0]) and (X[i + 1], Y[i + 1]) == (x[1], y[1])); i1 = i0 + len(x) - 1
        assert (X[i1], Y[i1]) == (x[-1], y[-1]), 'the cut route is not a piece of the whole one'
        names = [[n.get('name:en') or ('' if tamil(n.get('name', '')) else n.get('name', '')), n.get('name:ta') or (n.get('name', '') if tamil(n.get('name', '')) else '')]
                 for n in (node[m['ref']].get('tags', {}) for m in r['members'] if m['type'] == 'node' and m['role'] == 'stop' and m['ref'] in node)]
        names = [[en, ta or TA.get(en, '')] for en, ta in names]
        on = [s[1] for s in W['st']]; a, b = names.index(next(n for n in names if n[0] == on[0])), names.index(next(n for n in names if n[0] == on[-1]))
        assert [n[0] for n in names[a:b + 1]] == on, 'the stations on the map are not one run of the relation'
        L['more'] = []
        for at, px, py, sts, off in ((0, X[i0::-1], Y[i0::-1], [s for s in W['st'] if s[0] < i0 * W['step'] - 1][::-1], names[:a][::-1]),
                                     (1, X[i1:], Y[i1:], [s for s in W['st'] if s[0] > i1 * W['step'] + 1], names[b + 1:])):
            if len(px) < 2 and not off: continue
            st = [[round(abs(s[0] / W['step'] - (i0 if at == 0 else i1))), s[1], s[2] or TA.get(s[1], '')] for s in sts]
            L['more'].append({'at': at, 'x': [px[0]] + [q - p for p, q in zip(px, px[1:])], 'y': [py[0]] + [q - p for p, q in zip(py, py[1:])], 'st': st, 'off': off})
        print(f"{L['en']:20} {L['km']} km, {len(names)} stations: {len(R['st'])} where the trains run"
              + ''.join(f"; beyond end {m['at']}: {(len(m['x']) - 1) * R['step'] / 1000:.1f} km with {len(m['st'])} stations, {len(m['off'])} more off the map ({', '.join(n[0] for n in m['off'])})" for m in L['more']))
    body = json.dumps(file, ensure_ascii=False, separators=(',', ':')); open(path, 'w', encoding='utf-8').write(body)
    print(f'{path}: {len(body.encode()) / 1e3:.0f} kB')

if __name__ == '__main__':
    main()
