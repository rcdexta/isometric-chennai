"""A window of the stitched art (ai_x6t_view), by tile key or art px. usage: art_crop.py OUT.jpg I_J TILES_W TILES_H [OUT_W=1700]"""
import os, sys
from PIL import Image
out, key, tw, th = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]); sw = int(sys.argv[5]) if len(sys.argv) > 5 else 1700
i, j = map(int, key.split('_')); x0, y0, w, h = i * 1536, j * 1536, tw * 1536 + 512, th * 1536 + 512; C = 4096
im = Image.new('RGB', (w, h), (32, 30, 28))
for cx in range(x0 // C, (x0 + w - 1) // C + 1):
    for cy in range(y0 // C, (y0 + h - 1) // C + 1):
        p = f'ai_x6t_view/chunks/{cx}_{cy}.png'
        if os.path.exists(p): im.paste(Image.open(p).convert('RGB'), (cx * C - x0, cy * C - y0))
im.resize((sw, sw * h // w), Image.LANCZOS).save(out, quality=88)
