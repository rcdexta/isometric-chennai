"""Cut a view of the patched art (new chunks where they exist, the master elsewhere). usage: look_patch.py LON LAT OUT.png [W H at 4 px per meter]"""
import json, os, sys
from PIL import Image
sys.path.insert(0, "/Users/rc/isometric-chennai")
from proj import ll_to_px
lon, lat, out = float(sys.argv[1]), float(sys.argv[2]), sys.argv[3]; w, h = (int(sys.argv[4]), int(sys.argv[5])) if len(sys.argv) > 5 else (1800, 1400)
R = "/Users/rc/isometric-chennai"; m = json.load(open(f"{R}/out_ai_x6/meta.json")); C = m["chunk"]; cx, cy = ll_to_px(m, lon, lat)
K = 1 if os.environ.get("FULL") else 2   # FULL=1: W H are pixels of the art itself, 8 px per meter
x0, y0, W, H = int(cx) - w * K // 2, int(cy) - h * K // 2, K * w, K * h; big = Image.new("RGB", (W, H))
for gx in range(x0 // C, (x0 + W) // C + 1):
    for gy in range(y0 // C, (y0 + H) // C + 1):
        p = next((f for f in ((f"{R}/out_ai_x6f/chunks/{gx}_{gy}.png",) if not os.environ.get("OLD") else ()) + (f"{R}/out_ai_x6/chunks/{gx}_{gy}.png",) if os.path.exists(f)), None)   # OLD=1: the art before the flyover repaint
        if p: big.paste(Image.open(p), (gx * C - x0, gy * C - y0))
big.resize((w, h), Image.Resampling.LANCZOS).save(out); print(out)
