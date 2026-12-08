"""Check the metro preview (qa/flyover/metro_preview.py) in the agent's own headless Chrome; never the user's browser.
usage: BU_NAME=pixelheadless BU_CDP_URL=http://127.0.0.1:9377 uv run --project ~/jev-ultrafast python qa/flyover/metro_preview_check.py MODE OUT.png LON LAT [ZOOM]
  view   open the map there and report what loaded (add 'plain' as a last word for the plain layer)
  train  the same, then stop the trains' clock at a moment when one is in the open within 35 m of that spot, and zoom in on it
  edge   the same, but a moment when a car is half under the end of a station roof or a hidden stretch near that spot
  ride   press the Metro tool there, wait, and report that the view follows a train"""
import base64, json, sys, time
from jev_ultrafast.browser import Browser
mode, out, lon, lat = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4]); zoom = sys.argv[5] if len(sys.argv) > 5 and sys.argv[5] != 'plain' else '0.7'
b = Browser("about:blank")
def ev(expr, wait=False):
    r = b.call("Runtime.evaluate", expression=expr, returnByValue=True, awaitPromise=wait)
    if r.get("exceptionDetails"): print("page script error:", json.dumps(r["exceptionDetails"])[:500]); return None
    return r.get("result", {}).get("value")
b.call("Emulation.setDeviceMetricsOverride", width=1600, height=1000, deviceScaleFactor=1, mobile=False)
b.call("Network.enable"); b.call("Network.setCacheDisabled", cacheDisabled=True); b.call("Page.enable")
b.call("Page.addScriptToEvaluateOnNewDocument", source="window.__errs = []; window.addEventListener('error', e => window.__errs.push(String(e.message || (e.target && (e.target.src || e.target.href)) || e)), true); window.addEventListener('unhandledrejection', e => window.__errs.push('rejection: ' + e.reason)); const ce = console.error; console.error = (...a) => { window.__errs.push('console.error: ' + a.join(' ').slice(0, 200)); ce(...a); };")
b.call("Page.navigate", url=f"http://127.0.0.1:8794/?lat={lat}&lng={lon}&zoom={zoom}")
def loaded():
    for _ in range(240):
        if ev("(() => { if (!window.viewer || viewer.world.getItemCount() < 2) return null; return viewer.world.getItemAt(0).getFullyLoaded() && viewer.world.getItemAt(1).getFullyLoaded() ? 1 : null; })()"): return True
        time.sleep(0.25)
    return False
ok = loaded()
for _ in range(80):
    if ev("!!(window.icMetro && icMetro.trains.length)"): break
    time.sleep(0.25)
note = {}
if 'plain' in sys.argv: ev("document.querySelector('[data-tool=\"layer\"]').click()"); time.sleep(1.5)
if mode in ('train', 'edge'):
    # the target in AI-layer pixels, from the view's own centre; then the trains' clock is searched in 1 s steps
    ev("window.__c = (() => { const it = viewer.world.getItemAt(1), c = it.viewportToImageCoordinates(viewer.viewport.getCenter(true)); return {x: c.x, y: c.y}; })(); icMetro.sim.speed = 0; 1")
    find = ("var EDGE = true;" if mode == 'edge' else "var EDGE = false;") + """JSON.stringify((() => { const c = window.__c, inside = (s, d) => s.some(a => d >= a[0] && d <= a[1]);
      for (const T of icMetro.trains) { const R = T.line.routes[T.seg.r]; if (!R || T.d == null) continue; const i = Math.max(0, Math.min(R.n - 1, Math.round(T.d / R.step)));
        const near = Math.hypot(R.x[i] - c.x, R.y[i] + R.h[i] - c.y) < (EDGE ? 700 : 280), edge = EDGE && R.hid.some(s => [s[0], s[1]].some(e => [-34.5, -11.5, 11.5, 34.5].some(o => Math.abs(T.d + o - e) < 4)));
        if (near && (EDGE ? edge : !inside(R.tun, T.d) && !inside(R.hid, T.d) && !inside(R.hid, T.d - 45) && !inside(R.hid, T.d + 45)))
          return {t: icMetro.sim.t, line: T.line.id || T.line.en, d: Math.round(T.d), x: R.x[i], y: R.y[i], h: R.h[i]}; }
      return null; })())"""
    note = None
    for t in range(0, 1800, 2):                    # the trains' clock, searched in 2 s steps (each step waits for a frame to place the trains)
        ev(f"icMetro.sim.t = {t}; 1"); time.sleep(0.05)
        note = json.loads(ev(find) or 'null')
        if note: break
    if note: ev(f"(() => {{ const it = viewer.world.getItemAt(1); viewer.viewport.panTo(it.imageToViewportCoordinates({note['x']}, {note['y']}), true); viewer.viewport.zoomTo(it.imageToViewportZoom(1.0), null, true); }})(); 1")
    else: note = {'none': True}
    loaded(); time.sleep(2)
if mode == 'ride':
    ev("document.querySelector('[data-tool=\"metro\"]').click()"); time.sleep(6)
    a = json.loads(ev("JSON.stringify((() => { const c = viewer.viewport.getCenter(true); return {riding: !!icMetro.riding, line: icMetro.riding && (icMetro.riding.line.id || icMetro.riding.line.en), x: c.x, y: c.y, card: (document.querySelector('.metro-card, #metro-card') || {}).innerText || ''}; })())"))
    time.sleep(4)
    c2 = json.loads(ev("JSON.stringify((() => { const c = viewer.viewport.getCenter(true); return {x: c.x, y: c.y, riding: !!icMetro.riding}; })())"))
    note = dict(a, moved_in_4s=round(((c2['x'] - a['x']) ** 2 + (c2['y'] - a['y']) ** 2) ** 0.5 * 621702), still_riding=c2['riding']); loaded()
m = json.loads(ev("""JSON.stringify((() => { const R = performance.getEntriesByType('resource').filter(e => e.name.includes('_files/'));
  const loc = R.filter(e => e.name.includes('/tiles_local/')), live = R.filter(e => !e.name.includes('/tiles_local/'));
  return {items: window.viewer ? viewer.world.getItemCount() : 0, localAi: loc.filter(e => e.name.includes('_ai_')).length, localPlain: loc.filter(e => !e.name.includes('_ai_')).length, live: live.length,
          failed: R.filter(e => e.responseStatus >= 400).map(e => e.name).slice(0, 5), errors: (window.__errs || ['no error hook']).slice(0, 8), metro: !!window.icMetro, trains: window.icMetro ? icMetro.trains.length : 0,
          tool: !!document.querySelector('[data-tool="metro"]'), canvas: !!document.querySelector('#metro-layer'), title: document.title}; })())"""))
png = b.call("Page.captureScreenshot", format="png")["data"]; open(out, "wb").write(base64.b64decode(png))
b.call("Page.close"); print(json.dumps({**m, 'note': note})); print("both layers fully loaded:", bool(ok), "->", out)
