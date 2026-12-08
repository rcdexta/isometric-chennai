"""Local preview of the metro: the web app's CURRENT viewer, with the trains on, the new local tiles where one was cut and
the live tiles everywhere else. Nothing under web-app/ is changed: its files are read as they are on every request.
usage (repo root): python3 qa/flyover/metro_preview.py [port=8794]      then open http://127.0.0.1:8794/
  /                      web-app/web/index.html, changed in memory only: data-metro set on the viewer's script tag, the tile
                         switch added before it, the report button's script and the visitor statistics script left out
  /x6m_tiles.js          the list of local tiles (out/tiles/chennai_ai_x6m_files, chennai_x6m_files), read from disk
  /tiles_local/...       out/tiles/...
  /api/...               answered here with nothing ({} or []): a preview sends nothing to the live app
  anything else          web-app/web/public (viewer.js, metro.js, metro_x6.json, fonts, ...)"""
import json, os, re, sys, time
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WEB, TILES = f'{ROOT}/web-app/web', f'{ROOT}/out/tiles'
LOCAL = {'ai': os.environ.get('PREVIEW_AI', 'chennai_ai_x6m_files'), 'plain': os.environ.get('PREVIEW_PLAIN', 'chennai_x6m_files')}   # the expansion: chennai_ai_x6t_files, chennai_x6t_files
SWITCH = """<script src="/x6m_tiles.js"></script>
<script>
(() => {       // metro preview: a tile that was cut again comes from this machine, every other tile from the live map as the viewer asks for it
  const T = window.X6M_TILES, has = { ai: new Set(T.ai), plain: new Set(T.plain) }, live = OpenSeadragon.DziTileSource.prototype.getTileUrl;
  window.X6M_USED = { local: 0, live: 0 };
  OpenSeadragon.DziTileSource.prototype.getTileUrl = function (level, x, y) {
    const ai = this.tilesUrl.includes('_ai_'), k = level + '/' + x + '_' + y, mine = has[ai ? 'ai' : 'plain'].has(k);
    window.X6M_USED[mine ? 'local' : 'live']++;
    return mine ? '/tiles_local/' + T.dir[ai ? 'ai' : 'plain'] + '/' + k + '.webp' : live.call(this, level, x, y);   // the viewer adds ?v=N itself
  };
})();
</script>"""

def page():
    s = open(f'{WEB}/index.html', encoding='utf-8').read()
    tag = re.search(r'<script src="/viewer\.js[^>]*></script>', s).group(0)
    new = tag if 'data-metro=' in tag else tag.replace('<script ', '<script data-metro="/metro_x6.json?v=%d" ' % time.time(), 1)
    s = s.replace(tag, SWITCH + '\n' + new)      # before the viewer: put after it, the viewer asked the live map for its first tiles while the list was still on its way
    s = re.sub(r'<script src="/report\.js[^>]*></script>', '', s); s = re.sub(r'<script[^>]*cloudflareinsights[^>]*></script>', '', s)
    return s.replace('<title>', '<title>[metro preview] ', 1).encode()

LIST = {}
def tiles():
    key = tuple(max((os.path.getmtime(f) for f in (f'{TILES}/{d}', f'{TILES}/{d}/tiles.json') if os.path.exists(f)), default=0) for d in LOCAL.values())
    if LIST.get('key') != key: LIST.update(key=key, body=listing())      # read again only when a tile folder changed
    return LIST['body']

def listing():
    out = {'v': int(time.time()), 'dir': LOCAL}
    for name, d in LOCAL.items():
        d = f'{TILES}/{d}'
        out[name] = sorted(f'{lev}/{f[:-5]}' for lev in os.listdir(d) if lev.isdigit() for f in os.listdir(f'{d}/{lev}') if f.endswith('.webp')) if os.path.isdir(d) else []
    return ('window.X6M_TILES = ' + json.dumps(out, separators=(',', ':')) + ';\n').encode()

class Handler(SimpleHTTPRequestHandler):
    def send(self, body, kind):
        self.send_response(200); self.send_header('Content-Type', kind); self.send_header('Content-Length', str(len(body)))
        self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        path = self.path.split('?')[0]
        if path in ('/', '/index.html'): return self.send(page(), 'text/html; charset=utf-8')
        if path == '/x6m_tiles.js': return self.send(tiles(), 'text/javascript')
        if path.startswith('/api/'): return self.send(b'[]' if 'issues' in path or 'memories' in path else b'{}', 'application/json')
        super().do_GET()
    def do_POST(self):
        self.rfile.read(int(self.headers.get('Content-Length') or 0)); self.send(b'{}', 'application/json')
    def translate_path(self, path):
        p = path.split('?')[0]
        if p.startswith('/tiles_local/'): return os.path.join(TILES, os.path.normpath(p[len('/tiles_local/'):]).lstrip('./'))
        return super().translate_path(path)
    def end_headers(self):
        self.send_header('Cache-Control', 'no-cache')
        super().end_headers()
    def log_message(self, *a): pass

if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8794
    print(f'metro preview on http://127.0.0.1:{port}/', flush=True)
    ThreadingHTTPServer(('127.0.0.1', port), partial(Handler, directory=f'{WEB}/public')).serve_forever()
