# browser-harness snippet: screenshot pilot spots once tiles are fully loaded. PREFIX is set by the caller.
import time
SPOTS = [("marina", "lat=13.0500&lng=80.2820&zoom=0.35"), ("mylapore", "lat=13.0337&lng=80.2700&zoom=0.50"), ("reported", "lat=13.02964&lng=80.27823&zoom=0.50"),
         ("adyar", "lat=13.0130&lng=80.2700&zoom=0.25"), ("elliots", "lat=13.0000&lng=80.2721&zoom=0.50"), ("kasimedu", "lat=13.1265&lng=80.2975&zoom=0.40"),
         ("port", "lat=13.1000&lng=80.2950&zoom=0.25"), ("ennore", "lat=13.2400&lng=80.3250&zoom=0.20"), ("kovalam", "lat=12.7900&lng=80.2530&zoom=0.40"),
         ("ecr_reports", "lat=12.7230&lng=80.2340&zoom=0.40"), ("mamalla", "lat=12.6160&lng=80.1950&zoom=0.30"), ("muttukadu", "lat=12.8100&lng=80.2450&zoom=0.22"),
         ("omr", "lat=12.9000&lng=80.2270&zoom=0.40"), ("west", "lat=13.0500&lng=80.1500&zoom=0.40"), ("central", "lat=13.0820&lng=80.2750&zoom=0.50"), ("whole", "lat=12.95&lng=80.25&zoom=0.02")]
ready = "(() => { const v = window.viewer; if (!v || !v.world.getItemCount()) return false; for (let i = 0; i < v.world.getItemCount(); i++) { const it = v.world.getItemAt(i); if (it.getOpacity() > 0 && !it.getFullyLoaded()) return false; } return true; })()"
def pin():
    switch_tab(t); cdp("Emulation.setDeviceMetricsOverride", width=1600, height=1232, deviceScaleFactor=2, mobile=False)
    cdp("Emulation.setFocusEmulationEnabled", enabled=True); cdp("Page.bringToFront")
t = cdp("Target.createTarget", url="about:blank", newWindow=True)["targetId"]; pin(); print("window tab", t)
for name, q in SPOTS:
    pin(); goto_url("http://127.0.0.1:8793/x6.html?p=" + PREFIX + name + "#"); time.sleep(1)
    goto_url("http://127.0.0.1:8793/x6.html?" + q); time.sleep(3)
    ok = False
    for i in range(50):
        pin()
        if js(ready) is True: ok = True; break
        time.sleep(1)
    time.sleep(1.5); pin()
    print(name, js("innerWidth + 'x' + innerHeight"))
    if js("location.host") != "127.0.0.1:8793": print("wrong tab, skipped", name); continue
    capture_screenshot(OUT + "/" + PREFIX + name + ".png", max_dim=1600); print(name, "loaded" if ok else "NOT LOADED")
close_tab(t); print("closed", t)
