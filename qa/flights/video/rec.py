"""Record the flights page frame by frame on a virtual clock (my own headless Chrome on 9377), following one plane.
usage: BU_CDP_URL=http://127.0.0.1:9377 python rec.py OUTDIR '{json options}'
options: url, cs, w, h, dpr, mobile, fps, secs, start (s after clip.json's ws), w0, w1 (view width in art px at start and end),
         lead (art px the camera looks ahead of the plane along its way), up (share of the plane's lift the camera follows),
         dy (CSS px the plane sits below the middle), ui ('keep' or 'hide'), only (frame numbers: stills)"""
import base64, json, math, pathlib, sys, time
from browser_harness.admin import ensure_daemon
from browser_harness.helpers import cdp

out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
O = {'url': 'http://127.0.0.1:8801/?light=night&lat=12.9925&lng=80.1495&zoom=0.8', 'cs': 'UAE542', 'w': 360, 'h': 640, 'dpr': 3,
     'mobile': True, 'fps': 60, 'secs': 10, 'start': 0.0, 'w0': 2400, 'w1': 3000, 'lead': 0, 'up': 0.5, 'dy': 40, 'ui': 'hide', 'only': None,
     'intro': 0.0, 'hold': 1.5, 'c0': [197000, 243900], 'wi': 5400, 'drift': [0, 0], 'bump': 0.9}
O.update(json.loads(sys.argv[2]) if len(sys.argv) > 2 else {})
clip = json.load(open(pathlib.Path(__file__).with_name('clip.json')))

VC = r"""(() => {   // a clock the recorder moves: off until __vc.start(), then Date.now, performance.now and frames are its own
  const RD = Date.now.bind(Date), RP = performance.now.bind(performance), RAF = requestAnimationFrame.bind(window), CAF = cancelAnimationFrame.bind(window), F = fetch.bind(window);
  const vc = window.__vc = { on: false, wall: 0, perf: 0, q: new Map(), id: 1e9, block: false };
  Date.now = () => vc.on ? vc.wall : RD();
  performance.now = () => vc.on ? vc.perf : RP();
  window.requestAnimationFrame = cb => { if (!vc.on) return RAF(cb); const id = ++vc.id; vc.q.set(id, cb); return id; };
  window.cancelAnimationFrame = id => { if (vc.q.has(id)) vc.q.delete(id); else CAF(id); };
  window.fetch = (u, o) => vc.block && String(u).includes('/api/flights') ? new Promise(() => {}) : F(u, o);
  vc.start = () => { vc.wall = RD(); vc.perf = RP(); vc.on = true; vc.block = true; };
  vc.go = (wall, dperf) => { vc.wall = wall; vc.perf += dperf; const cbs = [...vc.q.values()]; vc.q.clear(); for (const cb of cbs) { try { cb(vc.perf); } catch (e) { console.error(e); } } };
})();"""

ensure_daemon()
tgt = cdp("Target.createTarget", url="about:blank", background=True)["targetId"]
ses = cdp("Target.attachToTarget", targetId=tgt, flatten=True)["sessionId"]
call = lambda m, **p: cdp(m, session_id=ses, **p)
call("Page.enable"); call("Runtime.enable"); call("Page.bringToFront")   # my own isolated headless Chrome: a hidden tab runs no frames
def ev(js):
    r = call("Runtime.evaluate", expression=js, returnByValue=True, awaitPromise=True)
    if "exceptionDetails" in r: raise RuntimeError(json.dumps(r["exceptionDetails"])[:600])
    return r.get("result", {}).get("value")
try:
    call("Emulation.setDeviceMetricsOverride", width=O['w'], height=O['h'], deviceScaleFactor=O['dpr'], mobile=O['mobile'])
    call("Emulation.setTouchEmulationEnabled", enabled=O['mobile'])
    call("Page.addScriptToEvaluateOnNewDocument", source=VC)
    call("Page.navigate", url=O['url']); time.sleep(6)
    print('flights button', ev("(() => { const b = document.querySelector('[data-tool=\"flights\"]'); if (!b) return 'none'; b.click(); return 'ok'; })()"))
    for _ in range(60):
        if ev("!!(window.icFlights && icFlights.on && icFlights.data && icFlights.data.ac)"): break
        time.sleep(0.5)
    else: raise RuntimeError('flights did not start')
    time.sleep(3)
    if O['ui'] == 'hide':   # the map, the planes, the title with Chennai's time and weather, and the map's credits: the toolbar goes
        ev("(() => { const s = document.createElement('style'); s.textContent = 'nav.tools{visibility:hidden !important}'; document.head.appendChild(s); })()")
    # the plane's ground point and height at every frame, from the page's own where()
    ni = int(round(O['intro'] * O['fps'])); nl = int(round(O['secs'] * O['fps'])); n = ni + nl   # the opening over the terminals, then the follow
    D_t0 = ev("icFlights.data.t0")
    ts = [clip['ws'] + O['start'] - O['intro'] - D_t0 + k / O['fps'] for k in range(n)]
    pts = ev(f"""(() => {{ const T = icFlights.data.ac.find(a => a.cs === {json.dumps(O['cs'])}); const o = {{}};
        return {json.dumps(ts)}.map(t => icFlights.where(T, t, o) ? [o.x, o.y, o.h] : null); }})()""")
    assert all(pts), 'the plane is not shown at every frame'
    def smooth(v, r):
        return [sum(v[max(0, i - r):i + r + 1]) / len(v[max(0, i - r):i + r + 1]) for i in range(len(v))]
    gx, gy, hh = smooth([p[0] for p in pts], 12), smooth([p[1] for p in pts], 12), smooth([p[2] for p in pts], 20)
    ease = lambda u: 0.5 - math.cos(math.pi * u) / 2
    def follow(k):
        u = ease(max(0, k - ni) / max(1, nl - 1)); W = O['w0'] + (O['w1'] - O['w0']) * u          # view width, art px
        j0, j1 = max(0, k - 6), min(n - 1, k + 6); dx, dy = gx[j1] - gx[j0], gy[j1] - gy[j0]; L = math.hypot(dx, dy) or 1
        cx = gx[k] + O['lead'] * dx / L; cy = gy[k] + O['lead'] * dy / L - 9.6 * hh[k] * O['up']
        return (cx, cy - O['dy'] * W / O['w'], W)                                                    # the plane a little below the middle
    def hold(k):                                                                                    # over the terminals: a slow drift and push-in
        u = k / max(1, ni); return (O['c0'][0] + O['drift'][0] * u, O['c0'][1] + O['drift'][1] * u, O['wi'] * (1 - 0.06 * u))
    smoother = lambda p: p * p * p * (p * (6 * p - 15) + 10)
    nh = int(round(O['hold'] * O['fps'])); cams = []
    for k in range(n):
        if k >= ni: cams.append(follow(k)); continue
        H = hold(k)
        if k < nh: cams.append(H); continue
        F = follow(k); p = (k - nh) / (ni - nh); e = smoother(p)                                   # glide from the terminals onto the plane
        lw = math.log(H[2]) + (math.log(F[2]) - math.log(H[2])) * e + O['bump'] * math.sin(math.pi * p)
        cams.append((H[0] + (F[0] - H[0]) * e, H[1] + (F[1] - H[1]) * e, math.exp(lw)))
    SET = """window.__cam = (x, y, W) => { const it = viewer.world.getItemAt(0), cw = viewer.container.clientWidth;
        viewer.viewport.panTo(it.imageToViewportCoordinates(x / 2, y / 2), true); viewer.viewport.zoomTo(it.imageToViewportZoom(2 * cw / W), null, true); };
        window.__loaded = () => { for (let i = 0; i < viewer.world.getItemCount(); i++) if (viewer.world.getItemAt(i).getOpacity() > 0 && !viewer.world.getItemAt(i).getFullyLoaded()) return false; return true; };"""
    ev(SET)
    frames = O['only'] if O['only'] is not None else list(range(n))
    for k in frames[::max(1, len(frames) // 25)] + [frames[-1]]:   # warm the tiles along the way, in real time
        ev(f"__cam({cams[k][0]}, {cams[k][1]}, {cams[k][2]})"); time.sleep(0.6)
    time.sleep(2)
    ev("__vc.start()"); ev("__vc.go(__vc.wall, 16)"); time.sleep(0.05); ev("__vc.go(__vc.wall, 16)")
    K = ev("icFlights.sim.t") - ev("__vc.wall") / 1000      # sim.t = wall / 1000 + K
    assert ev("icFlights.sim.t") < ts[frames[0]] - 1, 'the page is already past the clip: the clock would go back'
    dperf = 1000 / O['fps']; waits = 0
    for i, k in enumerate(frames):
        wall = (ts[k] - K) * 1000
        ev(f"__cam({cams[k][0]}, {cams[k][1]}, {cams[k][2]}); __vc.go({wall}, {dperf})")
        for _ in range(100):                                   # a tile not drawn yet: wait for it, without moving the clock
            if ev("__loaded()"): break
            time.sleep(0.05); ev(f"__vc.go({wall}, 0)"); waits += 1
        ev(f"__vc.go({wall}, 0)")
        st = ev("icFlights.sim.t")
        if O.get('debug'): print('dbg', k, cams[k], ev("(() => { const b = viewer.viewport.getBounds(true); return [b.x, b.y, b.width, (icFlights.hit && icFlights.hit.planes || []).length, viewer.world.getItemCount(), [...Array(viewer.world.getItemCount()).keys()].map(i => [viewer.world.getItemAt(i).getOpacity(), viewer.world.getItemAt(i).getFullyLoaded()])]; })()"))
        if abs(st - ts[k]) > 0.002: print('clock off at', k, st, ts[k])
        d = call("Page.captureScreenshot", format="png", optimizeForSpeed=True)["data"]
        (out / f"f{k:04d}.png").write_bytes(base64.b64decode(d))
        if i % 60 == 0: print('frame', k, 'h', round(pts[k][2], 1), 'waits', waits, flush=True)
    print('done', len(frames), 'frames, tile waits', waits)
finally:
    cdp("Target.closeTarget", targetId=tgt)
