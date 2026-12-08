"""A before and after picture of one place: the art before the flyover repaint on the left, the art now on the right.
usage: before_after.py LON LAT OUT.jpg [meters across one panel, default 300] [shift right, shift down in art pixels]"""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, "/Users/rc/isometric-chennai")
from proj import ll_to_px
lon, lat, out = float(sys.argv[1]), float(sys.argv[2]), sys.argv[3]; across = float(sys.argv[4]) if len(sys.argv) > 4 else 300
R = "/Users/rc/isometric-chennai"; m = json.load(open(f"{R}/out_ai_x6/meta.json")); C = m["chunk"]; cx, cy = ll_to_px(m, lon, lat)
PW, PH = 1196, 1350; W = int(across * m["scale"]); H = W * PH // PW; dx, dy = (int(sys.argv[5]), int(sys.argv[6])) if len(sys.argv) > 6 else (0, 0); x0, y0 = int(cx) - W // 2 + dx, int(cy) - H // 2 + dy
def cut(new):
    big = Image.new("RGB", (W, H))
    for gx in range(x0 // C, (x0 + W) // C + 1):
        for gy in range(y0 // C, (y0 + H) // C + 1):
            p = next((f for f in ((f"{R}/out_ai_x6f/chunks/{gx}_{gy}.png",) if new else ()) + (f"{R}/out_ai_x6/chunks/{gx}_{gy}.png",) if os.path.exists(f)), None)
            if p: big.paste(Image.open(p), (gx * C - x0, gy * C - y0))
    return big.resize((PW, PH), Image.Resampling.LANCZOS)
font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 44); s = Image.new("RGB", (2400, 1350), (32, 30, 28))
for i, lab in enumerate(("Before", "After")):
    im = cut(i == 1); d = ImageDraw.Draw(im); w = d.textlength(lab, font=font)
    d.rounded_rectangle([28, 28, 28 + w + 44, 104], 14, fill=(32, 30, 28)); d.text((50, 42), lab, font=font, fill=(241, 232, 210)); s.paste(im, (i * 1204, 0))
s.save(out, quality=93, subsampling=0); print(out)
