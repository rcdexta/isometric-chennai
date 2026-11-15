"""File reports through the live site's own Report button, in an agent-owned headless Chrome (never the user's browser).
Run: BU_NAME=pixelheadless BU_CDP_URL=http://127.0.0.1:9377 uv run --project ~/jev-ultrafast python qa/report_browser.py OUT_DIR"""
import base64, json, sys, time
from jev_ultrafast.browser import Browser

OUT = sys.argv[1]
G = json.load(open("/Users/rc/agc-apps/pixel-chennai-rc/web/public/viewer_x6.json"))["geo"]
def px2ll(x, y):  # plain-layer px (half the AI layer's) -> lon, lat
    u, w = (x - G["p0"][0]) / 1e5, (y - G["p0"][1]) / 1e5; t = [1, u, w, u * u, u * w, w * w]
    return sum(a * b for a, b in zip(G["glo"], t)), sum(a * b for a, b in zip(G["gla"], t))

SPOTS = [  # AI-layer px, the note a visitor would write
    ("viaduct", 233836, 165224, "A train on a raised railway runs through this neighbourhood. There is no railway here: it should be an ordinary street with buildings and trees."),
    ("yard", 235422, 161586, "A train coach and tracks sit in the middle of this housing block. There is no railway here, only streets and buildings."),
    ("bus", 234154, 160291, "An orange bus is parked on the railway line, stuck to the side of a building. Buses belong on the road, not on the tracks."),
]
KIND = "Looks off"

def shot(b, name):
    open(f"{OUT}/{name}.png", "wb").write(base64.b64decode(b.call("Page.captureScreenshot", format="png")["data"]))
def click(b, x, y):
    for kind in ("mousePressed", "mouseReleased"):
        b.call("Input.dispatchMouseEvent", type=kind, x=x, y=y, button="left", clickCount=1)
def wait(b, js, secs=30):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        if b.evaluate(js): return True
        time.sleep(0.25)
    return False
def centre_of(b, sel):
    return b.evaluate(f"(() => {{ const r = document.querySelector({json.dumps(sel)}).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")

for name, x, y, note in SPOTS:
    lon, lat = px2ll(x / 2, y / 2)
    b = Browser(f"https://pixelchennai.com/?lat={lat:.5f}&lng={lon:.5f}&zoom=1")
    b.call("Emulation.setDeviceMetricsOverride", width=1400, height=900, deviceScaleFactor=1, mobile=False)
    assert wait(b, "!!(window.viewer && viewer.world.getItemCount() >= 2)"), "viewer did not open"
    assert wait(b, "(() => { const t = document.querySelector('[data-tool=\"report\"]'); return t && !t.hidden; })()"), "no Report button"
    wait(b, "(() => { const n = viewer.world.getItemCount(); for (let i = 0; i < n; i++) if (!viewer.world.getItemAt(i).getFullyLoaded()) return false; return true; })()", 40)
    time.sleep(1)
    click(b, *centre_of(b, '[data-tool="report"]'))
    assert wait(b, "document.getElementById('map').classList.contains('reporting')"), "reporting did not switch on"
    p = b.evaluate(f"(() => {{ const W = viewer.world.getItemAt(0).source.dimensions.x * 2, q = viewer.viewport.pixelFromPoint(new OpenSeadragon.Point({x} / W, {y} / W), true), r = viewer.element.getBoundingClientRect(); return [q.x + r.left, q.y + r.top]; }})()")
    click(b, *p)
    assert wait(b, "document.getElementById('rep-pop').style.display === 'block'", 8), "the report box did not open"
    click(b, *centre_of(b, f'#rep-pop [data-k="{KIND}"]'))
    click(b, *centre_of(b, "#rep-pop textarea"))
    b.call("Input.insertText", text=note)
    time.sleep(0.4); shot(b, name + "_form")
    picked = b.evaluate("document.querySelector('#rep-pop [data-k].on').dataset.k + ' | ' + document.querySelector('#rep-pop textarea').value")
    click(b, *centre_of(b, '#rep-pop [data-a="save"]'))
    ok = wait(b, "document.getElementById('rep-pop').style.display === 'none'", 15)
    time.sleep(0.6); shot(b, name + "_sent")
    print(name, "sent" if ok else "NOT SENT", "| at screen", [round(v) for v in p], "|", picked[:70], "| hint:", b.evaluate("document.getElementById('rep-hint').textContent"))
    b.call("Page.close")
