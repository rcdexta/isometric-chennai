"""usage: python xy_shot.py OUT X Y ZOOM [PLAIN]   a shot of the metro preview centred on AI-layer pixel X, Y"""
import base64, json, sys, time
from jev_ultrafast.browser import Browser
out, X, Y, Z = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]); plain = len(sys.argv) > 5
b = Browser("about:blank")
def ev(expr):
    res = b.call("Runtime.evaluate", expression=expr, returnByValue=True)
    return None if res.get("exceptionDetails") else res.get("result", {}).get("value")
b.call("Emulation.setDeviceMetricsOverride", width=1342, height=1384, deviceScaleFactor=1, mobile=False)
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
if plain: ev("document.querySelector('[data-tool=\"layer\"]').click()")
ev(f"(() => {{ const it = viewer.world.getItemAt(1); viewer.viewport.panTo(it.imageToViewportCoordinates({X}, {Y}), true); viewer.viewport.zoomTo(it.imageToViewportZoom({Z}), null, true); }})(); 1")
time.sleep(0.5); loaded(); time.sleep(2)
open(out, "wb").write(base64.b64decode(b.call("Page.captureScreenshot", format="png")["data"])); b.call("Page.close"); print("ok")
