"""Serve pc-deps/web with one fixed flights answer (clip.json), for the recorder: python3 srv.py PORT"""
import json, sys
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
WEB = Path('/private/tmp/claude-501/s/031831026969/scratchpad/pc-deps/web')
A = json.load(open(Path(__file__).with_name('clip.json')))['answer']
BODY = json.dumps({'served': A['built'] - 60, 'answer': A}).encode()
class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=str(WEB / 'public'), **k)
    def log_message(self, *a): pass
    def send(self, body, ct):
        self.send_response(200); self.send_header('Content-Type', ct); self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        p = self.path.split('?')[0]
        if p == '/api/flights': return self.send(BODY, 'application/json')
        if p.startswith('/api/'): self.send_response(404); self.end_headers(); return
        if p in ('/', '/index.html'): return self.send((WEB / 'index.html').read_bytes(), 'text/html')
        return super().do_GET()
ThreadingHTTPServer(('127.0.0.1', int(sys.argv[1])), H).serve_forever()
