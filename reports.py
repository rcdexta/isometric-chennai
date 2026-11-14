"""Faults people flag on the live map (the app's Report button) -> the pipeline.

The app keeps each report in its database and lists them at /api/issues?map=x6: where (AI-layer pixels), what kind (Seam, Sea,
Wrong place, Looks off, Other) and a note. This pulls them into {RUN}/reports.json, with the map tiles under each spot, so a
fix pass can target them, and keeps what became of each on this side (the app has no way to mark one fixed yet).

usage: AI_BASE=out_x6w AI_RUN=ai_run_x6 AI_OUT=out_ai_x6 AI_DATA=data_x6 .venv/bin/python reports.py CMD
  pull [--app URL] [--file issues.json]   fetch new reports (or read a local serve.py list) and print them
  list                                    open reports, with their tiles
  sheet                                   {RUN}/reports_sheet.png: each open report cropped from the stitched map
  keys [KIND ...]                         {RUN}/report_keys.txt: tiles under open reports (all kinds, or the ones named),
                                          for `ai_city.py <pass> --only {RUN}/report_keys.txt`
  done N [N ...] [--as fixed|dismissed]   close reports by number once the map is fixed (or the report was wrong)
"""
import json, os, sys, time, urllib.request
import ai_city as A

APP = 'https://pixelchennai.com'; MAP = 'x6'; BOOK = f'{A.RUN}/reports.json'

def lat_lng(geo, x_ai, y_ai):
    """AI-layer px -> lat/lng with the viewer's own fit (out/viewer_x6.json geo)"""
    u, w = (x_ai / 2 - geo['p0'][0]) / 1e5, (y_ai / 2 - geo['p0'][1]) / 1e5; t = [1, u, w, u * u, u * w, w * w]
    return sum(a * b for a, b in zip(geo['gla'], t)), sum(a * b for a, b in zip(geo['glo'], t))

def tiles_at(tiles, x_ai, y_ai):
    """drawn tiles whose art covers the spot, the one it sits deepest in first"""
    bx, by = x_ai / A.UP, y_ai / A.UP
    hit = [(min(bx - t['x0'], t['x0'] + A.T - bx, by - t['y0'], t['y0'] + A.T - by), k) for k, t in tiles.items()
           if A.chosen(t) and t['x0'] <= bx < t['x0'] + A.T and t['y0'] <= by < t['y0'] + A.T]
    return [k for _, k in sorted(hit, reverse=True)]

def pull(args):
    src = args[args.index('--file') + 1] if '--file' in args else None
    app = args[args.index('--app') + 1] if '--app' in args else APP
    if src: rows = json.load(open(src)); origin = os.path.basename(src)
    else:
        with urllib.request.urlopen(f'{app}/api/issues?map={MAP}', timeout=30) as r: rows = json.load(r)
        origin = app
    book = A.jload(BOOK, {}); tiles = A.jload(f'{A.RUN}/state.json')['tiles']; geo = json.load(open(f'out/viewer_{MAP}.json'))['geo']; new = []
    for r in rows:
        rid = f"{origin}#{r['id']}"
        if rid in book: continue
        lat, lng = lat_lng(geo, r['x'], r['y'])
        book[rid] = dict(n=max([b['n'] for b in book.values()], default=0) + 1, app_n=r.get('n'), kind=r['kind'], note=r.get('note', ''), x=r['x'], y=r['y'],
                         lat=round(lat, 5), lng=round(lng, 5), layer=r.get('layer', 'ai'), at=r.get('at'), tiles=tiles_at(tiles, r['x'], r['y']),
                         state='open', pulled=time.strftime('%Y-%m-%d %H:%M'), source=origin)
        new.append(book[rid])
    A.jsave(BOOK, book)
    print(f"{len(rows)} reports at {origin}; {len(new)} new; {sum(b['state'] == 'open' for b in book.values())} open in {BOOK}")
    for b in new: show(b)

def show(b):
    print(f"  #{b['n']:<3} {b['kind']:<11} {b['lat']:.5f}, {b['lng']:.5f}  tiles {', '.join(b['tiles'][:4]) or '(none drawn: open sea or off the AI map)'}"
          f"{'  note: ' + b['note'] if b['note'] else ''}  {APP}/?lat={b['lat']}&lng={b['lng']}&zoom=0.5")

def open_reports(): return sorted((b for b in A.jload(BOOK, {}).values() if b['state'] == 'open'), key=lambda b: b['n'])

def sheet():
    from PIL import Image, ImageDraw
    sys.path.insert(0, 'qa'); import crops as Q
    rs = open_reports()
    if not rs: return print('no open reports')
    cols = min(3, len(rs)); rows = (len(rs) + cols - 1) // cols; s = Image.new('RGB', (cols * 606, rows * 406), 'white'); d = ImageDraw.Draw(s)
    for i, b in enumerate(rs):
        im = Q.crop(A.OUT, b['x'], b['y'], 2400, 1600); ImageDraw.Draw(im).ellipse((1170, 770, 1230, 830), outline='red', width=6)
        x, y = (i % cols) * 606, (i // cols) * 406; s.paste(im.resize((600, 400), Image.LANCZOS), (x, y))
        d.rectangle((x, y, x + 330, y + 18), fill='white'); d.text((x + 4, y + 3), f"#{b['n']} {b['kind']} {b['note'][:34]}", fill='black')
    s.save(f'{A.RUN}/reports_sheet.png'); print(f'{len(rs)} open reports -> {A.RUN}/reports_sheet.png')

def keys(kinds):
    want = {k.lower() for k in kinds}; ks = []
    for b in open_reports():
        if not want or b['kind'].lower() in want: ks += [k for k in b['tiles'] if k not in ks]
    open(f'{A.RUN}/report_keys.txt', 'w').write('\n'.join(ks)); print(f'{len(ks)} tiles under open reports -> {A.RUN}/report_keys.txt')

def done(args):
    state = args[args.index('--as') + 1] if '--as' in args else 'fixed'; assert state in ('fixed', 'dismissed')
    ns = {int(a) for a in args if a.isdigit()}; book = A.jload(BOOK, {}); n = 0
    for b in book.values():
        if b['n'] in ns and b['state'] == 'open': b['state'] = state; b['closed'] = time.strftime('%Y-%m-%d %H:%M'); n += 1
    A.jsave(BOOK, book); print(f'{n} reports marked {state}')

if __name__ == '__main__':
    cmd, rest = (sys.argv[1] if len(sys.argv) > 1 else 'list'), sys.argv[2:]
    if cmd == 'pull': pull(rest)
    elif cmd == 'sheet': sheet()
    elif cmd == 'keys': keys(rest)
    elif cmd == 'done': done(rest)
    else: [show(b) for b in open_reports()] or print('no open reports')
