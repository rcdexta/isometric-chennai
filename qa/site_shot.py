"""A screenshot of the live site with its interface, from the agent's own headless Chrome: site_shot.py SLUG ZOOM OUT [W H]"""
import base64, json, sys, time
from jev_ultrafast.browser import Browser
P = {p["slug"]: p for p in json.load(open("/Users/rc/agc-apps/pixel-chennai-rc/web/public/viewer_x6.json"))["places"]}
p, z, out = P[sys.argv[1]], sys.argv[2], sys.argv[3]
w, h = (int(sys.argv[4]), int(sys.argv[5])) if len(sys.argv) > 5 else (1440, 810)
b = Browser("about:blank")
b.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=2, mobile=False)
b.call("Page.navigate", url=f"https://pixelchennai.com/?lat={p['lat']}&lng={p['lon']}&zoom={z}")
ok = lambda js, s: next((True for _ in range(int(s * 4)) if b.evaluate(js) or time.sleep(0.25)), False)
ok("!!(window.viewer && viewer.world.getItemCount() >= 2)", 30)
time.sleep(2)
print("loaded", ok("(() => { const n = viewer.world.getItemCount(); for (let i = 0; i < n; i++) if (!viewer.world.getItemAt(i).getFullyLoaded()) return false; return true; })()", 60))
time.sleep(1.5)
open(out, "wb").write(base64.b64decode(b.call("Page.captureScreenshot", format="png")["data"]))
b.call("Page.close")
