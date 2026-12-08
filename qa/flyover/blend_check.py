"""Does the local model's painting stand out? Lay the 6 test paintings into the live art around them (soft edges) and save
the whole view, the same view of the live art alone, and two close views of the border between new and old."""
import json, sys
import numpy as np
from PIL import Image
sys.path.insert(0, "/Users/rc/isometric-chennai")
from proj import ll_to_px
F = "/private/tmp/claude-501/-Users-rc-isometric-chennai/15423a19-9a95-4031-97be-c9d507dc143f/scratchpad/fly"; AI = "/Users/rc/isometric-chennai/out_ai_x6"
m = json.load(open(f"{AI}/meta.json")); C = m["chunk"]; cx, cy = ll_to_px(m, 80.20364, 13.00775); M = 512
x0, y0, W, H = int(cx) - (1408 + M) * 2, int(cy) - (896 + M) * 2, (2560 + 2 * M) * 2, (1792 + 2 * M) * 2
big = Image.new("RGB", (W, H))
for gx in range(x0 // C, (x0 + W) // C + 1):
    for gy in range(y0 // C, (y0 + H) // C + 1):
        try: big.paste(Image.open(f"{AI}/chunks/{gx}_{gy}.png"), (gx * C - x0, gy * C - y0))
        except FileNotFoundError: pass
old = big.resize((W // 2, H // 2), Image.Resampling.LANCZOS); new = np.asarray(old).astype(np.float32).copy()
r = np.minimum(np.arange(1024), 1023 - np.arange(1024)); a = np.clip(np.minimum.outer(r, r) / 96, 0, 1)[..., None]
for j in range(2):
    for i in range(3):
        t = np.asarray(Image.open(f"{F}/test/paint_on_{i}{j}.png").convert("RGB")).astype(np.float32); px, py = M + i * 768, M + j * 768
        new[py:py + 1024, px:px + 1024] = new[py:py + 1024, px:px + 1024] * (1 - a) + t * a
new = Image.fromarray(new.astype(np.uint8))
old.save(f"{F}/test/blend_old.png"); new.save(f"{F}/test/blend_new.png")
new.resize((1792, 1408), Image.Resampling.LANCZOS).save(f"{F}/test/blend_new_small.png")
new.crop((0, 300, 1100, 1300)).save(f"{F}/test/blend_edge_left.png"); new.crop((2400, 1500, 3500, 2500)).save(f"{F}/test/blend_edge_right.png")
# tone: mean colour of the old art and of the new painting over the same ground, away from the junction itself
for name, box in (("top strip", (M, M, M + 2560, M + 200)), ("left strip", (M, M, M + 200, M + 1792))):
    o = np.asarray(old.crop(box)).reshape(-1, 3).mean(0); n = np.asarray(new.crop((box[0] + 100, box[1] + 100, box[2] - 100 if box[2] - box[0] > 400 else box[2], box[3] - 100 if box[3] - box[1] > 400 else box[3]))).reshape(-1, 3).mean(0)
    print(name, "old art RGB", o.round(1), "| new RGB", n.round(1))
