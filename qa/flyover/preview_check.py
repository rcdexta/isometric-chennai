"""Open the flyover preview in the agent's own headless Chrome and report what it loaded. Never the user's browser.
usage: BU_NAME=pixelheadless BU_CDP_URL=http://127.0.0.1:9377 uv run --project ~/jev-ultrafast python qa/flyover/preview_check.py URL OUT.png [plain]"""
import base64, json, sys, time
from jev_ultrafast.browser import Browser
url, out = sys.argv[1], sys.argv[2]; plain = 'plain' in sys.argv
b = Browser("about:blank")
def ev(expr):
    r = b.call("Runtime.evaluate", expression=expr, returnByValue=True)
    if r.get("exceptionDetails"): print("page script error:", json.dumps(r["exceptionDetails"])[:400]); return None
    return r.get("result", {}).get("value")
b.call("Emulation.setDeviceMetricsOverride", width=1600, height=1000, deviceScaleFactor=1, mobile=False)
b.call("Network.enable"); b.call("Network.setCacheDisabled", cacheDisabled=True)
b.call("Page.enable"); b.call("Page.addScriptToEvaluateOnNewDocument", source="window.__errs = []; window.addEventListener('error', e => window.__errs.push(String(e.message || (e.target && (e.target.src || e.target.href)) || e)), true); window.addEventListener('unhandledrejection', e => window.__errs.push('rejection: ' + e.reason)); const ce = console.error; console.error = (...a) => { window.__errs.push('console.error: ' + a.join(' ')); ce(...a); };")
b.call("Page.navigate", url=url)
ok = None
for _ in range(240):
    ok = ev("(() => { if (!window.viewer || viewer.world.getItemCount() < 2) return null; return viewer.world.getItemAt(0).getFullyLoaded() && viewer.world.getItemAt(1).getFullyLoaded() ? 1 : null; })()")
    if ok: break
    time.sleep(0.25)
if plain: ev("document.querySelector('[data-tool=\"layer\"]').click()"); time.sleep(1.5)
time.sleep(1.5)
m = json.loads(ev("""JSON.stringify((() => { const R = performance.getEntriesByType('resource').filter(e => e.name.includes('_files/'));
  const loc = R.filter(e => e.name.startsWith(location.origin)), live = R.filter(e => !e.name.startsWith(location.origin));
  return {loaded: !!window.viewer, items: window.viewer ? viewer.world.getItemCount() : 0, tilesLocal: loc.length, tilesLive: live.length,
          localAi: loc.filter(e => e.name.includes('_ai_')).length, localPlain: loc.filter(e => !e.name.includes('_ai_')).length,
          failed: R.filter(e => e.responseStatus >= 400).map(e => e.name).slice(0, 5), errors: window.__errs ? window.__errs.slice(0, 8) : ['error hook not installed'], asked: window.X6F_USED, title: document.title,
          view: location.search, aiOpacity: window.viewer && viewer.world.getItemCount() > 1 ? viewer.world.getItemAt(1).opacity : null}; })())"""))
png = b.call("Page.captureScreenshot", format="png")["data"]; open(out, "wb").write(base64.b64decode(png))
b.call("Page.close"); print(json.dumps(m)); print("both layers fully loaded:", bool(ok), "->", out)
