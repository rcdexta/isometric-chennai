"""Local preview of the flights replay: the metro preview (qa/flyover/metro_preview.py) with qa/flights/web/flights.js added to the
page and a recorded day as its data. Nothing under web-app/ is changed.
usage (repo root): PREVIEW_AI=chennai_ai_x6a2_files PREVIEW_PLAIN=none python3 qa/flights/preview.py [port=8795] [DAY=2026-12-08]
then open http://127.0.0.1:8795/   (the airport's gates, from 18:46 Chennai time at 8 times real speed; ?at=HH:MM[:SS]&speed=N and
?lat=..&lng=..&zoom=.. change that)"""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'flyover'))
import metro_preview as mp  # noqa: E402

DAY = sys.argv[2] if len(sys.argv) > 2 else '2026-12-08'
HERE = os.path.dirname(os.path.abspath(__file__))
HOME, AT, SPEED = 'lat=12.98496&lng=80.16629&zoom=0.83', '18:46', 8   # the gates of the main terminal; where the replay starts (Chennai time) and how fast, unless the address says
page0 = mp.page


def page():
    s = page0().decode()
    tag = f'<script src="/flights.js?v={int(time.time())}" data-src="/flights/replay.json?v={int(time.time())}" data-occluder="/flights/occluder" data-lights="/flights/lights.json?v={int(time.time())}" data-weather="/flights/weather.json?v={int(time.time())}" data-at="{AT}" data-speed="{SPEED}"></script>'
    assert '</body>' in s
    return s.replace('</body>', tag + '\n</body>', 1).replace('[metro preview]', '[flights replay]', 1).encode()


class Handler(mp.Handler):
    def do_GET(self):
        p = self.path.split('?')[0]
        if p in ('/', '/index.html'):
            q = self.path.partition('?')[2]
            if 'lat=' not in q:                                # no place asked for: the airport's gates (the viewer would open on a random featured place)
                self.send_response(302); self.send_header('Location', '/?' + HOME + ('&' + q if q else '')); self.end_headers(); return
            return self.send(page(), 'text/html; charset=utf-8')
        if p == '/flights.js': return self.send(open(f'{HERE}/web/flights.js', 'rb').read(), 'text/javascript')
        if p == '/flights/replay.json': return self.send(open(f'{mp.ROOT}/out/flights/replay_{DAY}.json', 'rb').read(), 'application/json')
        if p == '/flights/occluder.png': return self.send(open(f'{mp.ROOT}/out/flights/occluder.png', 'rb').read(), 'image/png')
        if p == '/flights/lights.json': return self.send(open(f'{mp.ROOT}/out/flights/lights.json', 'rb').read(), 'application/json')
        if p == '/flights/weather.json': return self.send(open(f'{mp.ROOT}/out/flights/weather_{DAY}.json', 'rb').read(), 'application/json')
        if p == '/flights/occluder.json': return self.send(open(f'{mp.ROOT}/out/flights/occluder.json', 'rb').read(), 'application/json')
        super().do_GET()


if __name__ == '__main__':
    from functools import partial
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8795
    print(f'flights replay preview on http://127.0.0.1:{port}/', flush=True)
    mp.ThreadingHTTPServer(('127.0.0.1', port), partial(Handler, directory=f'{mp.WEB}/public')).serve_forever()
