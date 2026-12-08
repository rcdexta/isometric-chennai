import base64, json, sys, time
from jev_ultrafast.browser import Browser
out, X, Y, Z = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4])
b = Browser("about:blank")
def ev(expr):
    res = b.call("Runtime.evaluate", expression=expr, returnByValue=True)
    return None if res.get("exceptionDetails") else res.get("result", {}).get("value")
b.call("Emulation.setDeviceMetricsOverride", width=1342, height=1384, deviceScaleFactor=1, mobile=False)
b.call("Network.enable"); b.call("Network.setCacheDisabled", cacheDisabled=True); b.call("Page.enable")
def loaded():
    for _ in range(240):
        if ev("(() => window.viewer && viewer.world.getItemCount() > 1 && viewer.world.getItemAt(1).getFullyLoaded() ? 1 : null)()"): return True
        time.sleep(0.25)
b.call("Page.navigate", url="https://pixelchennai.com/"); time.sleep(3); loaded()
ev(f"(() => {{ const it = viewer.world.getItemAt(1); viewer.viewport.panTo(it.imageToViewportCoordinates({X}, {Y}), true); viewer.viewport.zoomTo(it.imageToViewportZoom({Z}), null, true); }})(); 1")
time.sleep(1); loaded(); time.sleep(3); print(ev("location.href"))
open(out, "wb").write(base64.b64decode(b.call("Page.captureScreenshot", format="png")["data"])); b.call("Page.close")
