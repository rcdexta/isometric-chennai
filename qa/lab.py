"""Lab baseline: cold loads of the map as a phone, in the agent's own headless Chrome. lab.py URL RUNS LABEL
Reports medians of: first byte, first paint, largest paint, first art tile asked / shown, art complete, tiles fetched."""
import json, statistics, sys, time
from jev_ultrafast.browser import Browser
url, runs, label = sys.argv[1], int(sys.argv[2]), sys.argv[3]
UA = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
out = []
for i in range(runs):
    b = Browser("about:blank")
    b.call("Network.enable"); b.call("Network.setCacheDisabled", cacheDisabled=True)
    b.call("Emulation.setDeviceMetricsOverride", width=412, height=915, deviceScaleFactor=2.625, mobile=True)
    b.call("Emulation.setUserAgentOverride", userAgent=UA)
    b.call("Storage.clearDataForOrigin", origin=url.split("/?")[0].rstrip("/"), storageTypes="all")
    b.call("Page.addScriptToEvaluateOnNewDocument", source="window.__lcp = 0; new PerformanceObserver(l => { for (const e of l.getEntries()) window.__lcp = e.startTime; }).observe({type: 'largest-contentful-paint', buffered: true});")
    b.call("Page.navigate", url=url)
    done = None
    for _ in range(240):
        r = b.evaluate("(() => { if (!window.viewer || viewer.world.getItemCount() < 2) return null; const a = viewer.world.getItemAt(1); return a.getFullyLoaded() ? performance.now() : null; })()")
        if r: done = r; break
        time.sleep(0.25)
    time.sleep(1.0)
    m = json.loads(b.evaluate("""JSON.stringify((() => { const n = performance.getEntriesByType('navigation')[0], R = performance.getEntriesByType('resource');
      const T = R.filter(e => e.name.includes('_files/')), A = T.filter(e => e.name.includes('_ai_')), P = T.filter(e => !e.name.includes('_ai_'));
      const fcp = (performance.getEntriesByName('first-contentful-paint')[0] || {}).startTime || 0;
      return {ttfb: n.responseStart, fcp, lcp: window.__lcp, artAsked: A.length ? Math.min(...A.map(e => e.startTime)) : 0, artFirst: A.length ? Math.min(...A.map(e => e.responseEnd)) : 0,
        artTiles: A.length, plainTiles: P.length, appRequests: R.filter(e => e.name.startsWith(location.origin)).length}; })())"""))
    m["artDone"] = done or 0; out.append(m); b.call("Page.close")
    print(f"  run {i + 1}: " + ", ".join(f"{k} {v:.0f}" for k, v in m.items()), flush=True)
med = {k: statistics.median(r[k] for r in out) for k in out[0]}
print(f"MEDIAN {label}: " + json.dumps({k: round(v) for k, v in med.items()}))
