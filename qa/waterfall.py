"""The live site's load sequence from a fresh browser (agent-owned headless Chrome): waterfall.py [URL]"""
import json, sys, time
from jev_ultrafast.browser import Browser
url = sys.argv[1] if len(sys.argv) > 1 else "https://pixelchennai.com/"
b = Browser("about:blank")
b.call("Network.enable"); b.call("Network.setCacheDisabled", cacheDisabled=True)
b.call("Emulation.setDeviceMetricsOverride", width=1400, height=900, deviceScaleFactor=1, mobile=False)
b.call("Page.navigate", url=url)
for _ in range(120):
    if b.evaluate("!!(window.viewer && viewer.world.getItemCount() >= 2 && viewer.world.getItemAt(1).getFullyLoaded())"): break
    time.sleep(0.25)
time.sleep(1)
rows = json.loads(b.evaluate("""JSON.stringify((() => {
  const nav = performance.getEntriesByType('navigation')[0];
  const out = [{name: 'PAGE', start: 0, dns: nav.domainLookupEnd - nav.domainLookupStart, conn: nav.connectEnd - nav.connectStart, ttfb: nav.responseStart - nav.requestStart, end: nav.responseEnd, proto: nav.nextHopProtocol, size: nav.transferSize}];
  for (const e of performance.getEntriesByType('resource')) out.push({name: e.name.replace(location.origin, ''), start: e.startTime, dns: e.domainLookupEnd - e.domainLookupStart, conn: e.connectEnd - e.connectStart, ttfb: e.responseStart - e.requestStart, end: e.responseEnd, proto: e.nextHopProtocol, size: e.transferSize, type: e.initiatorType});
  return out; })())"""))
tiles = [r for r in rows if "_files/" in r["name"]]
print(f"{'start':>6} {'conn':>5} {'ttfb':>5} {'end':>6} {'kB':>6} proto  name")
for r in rows:
    if "_files/" in r["name"]: continue
    print(f"{r['start']:6.0f} {r['conn']:5.0f} {r['ttfb']:5.0f} {r['end']:6.0f} {r['size']/1024:6.1f} {r['proto'] or '?':5}  {r['name'][:90]}")
if tiles:
    print(f"tiles: {len(tiles)}; first asked at {min(t['start'] for t in tiles):.0f} ms, first done {min(t['end'] for t in tiles):.0f} ms, last done {max(t['end'] for t in tiles):.0f} ms, proto {tiles[0]['proto']}")
b.call("Page.close")
