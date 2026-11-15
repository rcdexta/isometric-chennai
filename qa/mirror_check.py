"""Does the changed viewer work? Loads a URL in the agent's headless Chrome as a new visitor and reports what it did."""
import json, sys, time
from jev_ultrafast.browser import Browser
url = sys.argv[1]
b = Browser("about:blank")
b.call("Network.enable"); b.call("Network.setCacheDisabled", cacheDisabled=True)
b.call("Emulation.setDeviceMetricsOverride", width=1400, height=900, deviceScaleFactor=1, mobile=False)
b.evaluate("try { localStorage.clear() } catch (e) {}")
b.call("Page.navigate", url=url)
ok = False
for _ in range(160):
    if b.evaluate("!!(window.viewer && viewer.world.getItemCount() >= 2 && viewer.world.getItemAt(1).getFullyLoaded())"): ok = True; break
    time.sleep(0.25)
time.sleep(1.5)
print("both layers loaded:", ok)
print(b.evaluate("""JSON.stringify((() => {
  const R = performance.getEntriesByType('resource'), n = s => R.filter(e => e.name.includes(s)).length;
  const tiles = R.filter(e => e.name.includes('_files/'));
  const ai = tiles.filter(e => e.name.includes('_ai_')), firstAi = ai.length ? Math.round(Math.min(...ai.map(e => e.startTime))) : null;
  const rb = document.querySelector('[data-tool="report"]');
  return {dzi: n('.dzi'), issuesGET: n('/api/issues'), json: n('viewer_x6.json'), placePics: n('/places_x6/'), stripOpen: !document.querySelector('.strip').hidden,
    stripImgs: document.querySelectorAll('.strip img').length, stripImgsWithSrc: document.querySelectorAll('.strip img[src]').length,
    tiles: tiles.length, aiTiles: ai.length, firstAiTileAskedMs: firstAi, sampleAi: ai.length ? ai[0].name.slice(-40) : null,
    reportButton: rb ? !rb.hidden : null, presence: document.querySelector('.presence').textContent.trim(), items: viewer.world.getItemCount(),
    aiOpacity: viewer.world.getItemAt(1).getOpacity(), errors: window.__errs || 0};
})())"""))
# the strip: open it, scroll it, pictures come as cards near view
b.evaluate("document.querySelector('.strip').hidden && document.querySelector('[data-tool=\"places\"]').click()"); time.sleep(1.5)
a = b.evaluate("[document.querySelectorAll('.strip img').length, document.querySelectorAll('.strip img[src]').length, [...document.querySelectorAll('.strip img[src]')].filter(i => i.complete && i.naturalWidth > 0).length].join(' / ')")
b.evaluate("document.querySelector('.strip-row').scrollLeft = 99999"); time.sleep(1.5)
c = b.evaluate("[document.querySelectorAll('.strip img').length, document.querySelectorAll('.strip img[src]').length, [...document.querySelectorAll('.strip img[src]')].filter(i => i.complete && i.naturalWidth > 0).length].join(' / ')")
print("strip cards / with picture asked / loaded: on open", a, "| after scrolling to the end", c)
# reporting still works end to end in the page (the form opens); nothing is saved
b.evaluate("document.querySelector('[data-tool=\"report\"]').click()"); time.sleep(0.4)
print("reporting on:", b.evaluate("document.getElementById('map').classList.contains('reporting')"))
import base64
if len(sys.argv) > 2: open(sys.argv[2], "wb").write(base64.b64decode(b.call("Page.captureScreenshot", format="png")["data"]))
b.call("Page.close")
