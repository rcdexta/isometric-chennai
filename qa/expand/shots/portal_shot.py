"""Shots of the metro preview at a route distance, in the agent's own headless Chrome.
usage: python portal_shot.py OUT_PREFIX LINE ROUTE D [ZOOM ...]  (ZOOM: AI px per screen px; adds a frozen train near D)"""
import base64, json, sys, time
from jev_ultrafast.browser import Browser
out, line, r, D = sys.argv[1], sys.argv[2], int(sys.argv[3]), float(sys.argv[4]); zooms = [float(z) for z in sys.argv[5:]] or [0.35]
b = Browser("about:blank")
def ev(expr):
    res = b.call("Runtime.evaluate", expression=expr, returnByValue=True)
    if res.get("exceptionDetails"): print("err", json.dumps(res["exceptionDetails"])[:300]); return None
    return res.get("result", {}).get("value")
b.call("Emulation.setDeviceMetricsOverride", width=1600, height=1000, deviceScaleFactor=1, mobile=False)
b.call("Network.enable"); b.call("Network.setCacheDisabled", cacheDisabled=True); b.call("Page.enable")
b.call("Page.navigate", url="http://127.0.0.1:8794/?lat=12.99985&lng=80.19400&zoom=0.5")
def loaded():
    for _ in range(240):
        if ev("(() => window.viewer && viewer.world.getItemCount() > 1 && viewer.world.getItemAt(1).getFullyLoaded() ? 1 : null)()"): return True
        time.sleep(0.25)
for _ in range(120):
    if ev("!!(window.icMetro && icMetro.trains.length)"): break
    time.sleep(0.25)
loaded()
ev("icMetro.sim.speed = 0; 1")
P = json.loads(ev(f"""JSON.stringify((() => {{ const L = icMetro.trains.find(T => T.line.id === '{line}').line, R = L.routes[{r}], i = Math.round({D} / R.step);
  return {{x: R.x[i], y: R.y[i], h: R.h[i], tun: R.tun.filter(s => Math.abs(s[0] - {D}) < 2000), len: R.len}}; }})())"""))
print(P)
# a moment when a train of this line on this route has its front car's middle within 30 m before D
for t in range(0, 2400, 1):
    ev(f"icMetro.sim.t = {t}; 1"); time.sleep(0.02)
    hit = ev(f"(() => icMetro.trains.some(T => T.line.id === '{line}' && T.seg && T.seg.r === {r} && T.d != null && T.d > {D} - 45 && T.d < {D} - 15))()")
    if hit: print('clock', t); break
for z in zooms:
    ev(f"(() => {{ const it = viewer.world.getItemAt(1); viewer.viewport.panTo(it.imageToViewportCoordinates({P['x']}, {P['y']}), true); viewer.viewport.zoomTo(it.imageToViewportZoom({z}), null, true); }})(); 1")
    time.sleep(0.5); loaded(); time.sleep(1.5)
    open(f"{out}_{z}.png", "wb").write(base64.b64decode(b.call("Page.captureScreenshot", format="png")["data"]))
b.call("Page.close"); print("done")
