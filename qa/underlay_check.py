"""Is the plain layer skipped where the art covers it, and back where it doesn't? (agent-owned headless Chrome)"""
import base64, json, sys, time
from jev_ultrafast.browser import Browser
url, out = sys.argv[1], sys.argv[2]
C = json.load(open("/Users/rc/agc-apps/pixel-chennai-rc/web/public/cover_x6.json"))
b = Browser("about:blank")
b.call("Network.enable"); b.call("Network.setCacheDisabled", cacheDisabled=True)
b.call("Emulation.setDeviceMetricsOverride", width=1400, height=900, deviceScaleFactor=1, mobile=False)
b.call("Page.navigate", url=url)
def settle(secs=40):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        if b.evaluate("(() => { const w = viewer.world; if (w.getItemCount() < 2) return false; for (let i = 0; i < 2; i++) { const it = w.getItemAt(i); if (it.getOpacity() > 0 && !it.getFullyLoaded()) return false; } return true; })()"): break
        time.sleep(0.3)
    time.sleep(1.2)
def state(label):
    s = json.loads(b.evaluate("""JSON.stringify((() => { const R = performance.getEntriesByType('resource').filter(e => e.name.includes('_files/'));
      return {plainOpacity: viewer.world.getItemAt(0).getOpacity(), aiOpacity: viewer.world.getItemAt(1).getOpacity(), plainTiles: R.filter(e => e.name.includes('x6b_files')).length, aiTiles: R.filter(e => e.name.includes('_ai_')).length}; })())"""))
    print(f"{label:34} plain layer {'ON ' if s['plainOpacity'] else 'off'} | art {'ON ' if s['aiOpacity'] else 'off'} | tiles asked so far: plain {s['plainTiles']}, art {s['aiTiles']}")
    open(f"{out}/underlay_{label.split()[0]}.png", "wb").write(base64.b64decode(b.call("Page.captureScreenshot", format="png")["data"]))
for _ in range(120):
    if b.evaluate("!!(window.viewer && viewer.world.getItemCount() >= 2)"): break
    time.sleep(0.25)
settle(); state("1-landing (a featured place)")
# the art's edge: a solid cell at the left end of a middle row
y = C["h"] // 3; x = C["rows"][y][0]
go = lambda cx, cy, z: b.evaluate(f"viewer.viewport.panTo(new OpenSeadragon.Point({cx * C['px'] / C['aw']}, {cy * C['px'] / C['aw']}), true); viewer.viewport.zoomTo({z}, null, true); viewer.forceRedraw(); 0")
z = b.evaluate("viewer.viewport.getZoom(true)")
go(x - 1, y, z); settle(); state("2-edge of the painted area")
b.evaluate("viewer.viewport.goHome(true); 0"); settle(); state("3-whole map")
go((C["rows"][y][0] + C["rows"][y][1]) // 2, y, z * 2); settle(); state("4-deep in the city, zoomed in")
b.evaluate("document.querySelector('[data-tool=\"layer\"]').click(); 0"); settle(); state("5-art switched off")
b.evaluate("document.querySelector('[data-tool=\"layer\"]').click(); 0"); settle(); state("6-art back on")
b.call("Page.close")
