"""Cut the paint test's windows: 6 windows of 1024 px at 4 px per meter around Kathipara (3 x 2, step 768), from the base
drawing with flyovers, the base drawing without, and the art on the live map (halved to the same scale)."""
import json, sys
from PIL import Image
sys.path.insert(0, "/Users/rc/isometric-chennai")
from proj import ll_to_px
F = "/private/tmp/claude-501/-Users-rc-isometric-chennai/15423a19-9a95-4031-97be-c9d507dc143f/scratchpad/fly"
LON, LAT = 80.20364, 13.00775
def window(od, x0, y0, w):
    m = json.load(open(f"{od}/meta.json")); C = m["chunk"]; out = Image.new("RGB", (w, w), (217, 210, 194))
    for cx in range(max(0, x0 // C), (x0 + w) // C + 1):
        for cy in range(max(0, y0 // C), (y0 + w) // C + 1):
            try: out.paste(Image.open(f"{od}/chunks/{cx}_{cy}.png"), (cx * C - x0, cy * C - y0))
            except FileNotFoundError: pass
    return out
import os; os.makedirs(f"{F}/test", exist_ok=True)
for name, od, k in (("on", f"{F}/kathi_on", 1), ("off", f"{F}/kathi_off", 1), ("art", "/Users/rc/isometric-chennai/out_ai_x6", 2)):
    m = json.load(open(f"{od}/meta.json")); cx, cy = ll_to_px(m, LON, LAT)
    for j in range(2):
        for i in range(3):
            x0, y0 = int(cx) + (-1408 + i * 768) * k, int(cy) + (-896 + j * 768) * k
            window(od, x0, y0, 1024 * k).resize((1024, 1024), Image.Resampling.LANCZOS).save(f"{F}/test/{name}_{i}{j}.png")
print("cut 18 windows")
