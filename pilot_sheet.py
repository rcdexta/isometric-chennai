"""Before/after sheet for an AI pilot: each sample block's procedural render (left) beside its AI redraw (right).

usage: uv run python pilot_sheet.py PROC_DIR AI_DIR WHERE.json OUT.png
  PROC_DIR / AI_DIR  finished chunk folders (e.g. out_x6e and out_ai_x6e, both faded by edge_x.py)
  WHERE.json         {block name: [tile keys]} from the pilot plan (ai_run_x6/pilot_where.json)
"""
import json, sys
from PIL import Image, ImageDraw, ImageFont

PROC, AI, WHERE, OUT = sys.argv[1:5]
T, ST, UP, SHOW = 1024, 768, 2, 0.5          # tile, step (procedural px), AI upscale, shown at half the AI resolution
pm, am = json.load(open(f'{PROC}/meta.json')), json.load(open(f'{AI}/meta.json'))

def crop(d, m, x0, y0, w, h):
    C = m['chunk']; out = Image.new('RGB', (w, h), (32, 30, 28))
    for cx in range(x0 // C, (x0 + w - 1) // C + 1):
        for cy in range(y0 // C, (y0 + h - 1) // C + 1):
            try: im = Image.open(f'{d}/chunks/{cx}_{cy}.png')
            except FileNotFoundError: continue
            out.paste(im, (cx * C - x0, cy * C - y0))
    return out

rows = []
for name, keys in json.load(open(WHERE)).items():
    ij = [tuple(map(int, k.split('_'))) for k in keys]
    i0, i1, j0, j1 = min(i for i, _ in ij), max(i for i, _ in ij), min(j for _, j in ij), max(j for _, j in ij)
    x0, y0 = i0 * ST, j0 * ST                                                   # block bounds in procedural px
    w, h = (i1 - i0) * ST + T, (j1 - j0) * ST + T
    m = 256; x0, y0, w, h = x0 + m, y0 + m, w - 2 * m, h - 2 * m             # skip the outer overlap, which pass 2 never reworks
    ai = crop(AI, am, x0 * UP, y0 * UP, w * UP, h * UP).resize((int(w * UP * SHOW), int(h * UP * SHOW)), Image.LANCZOS)
    pr = crop(PROC, pm, x0, y0, w, h).resize(ai.size, Image.NEAREST)
    rows.append((name, pr, ai))

pad, head = 24, 44
W = max(p.width for _, p, _ in rows) * 2 + pad * 3; H = sum(p.height + head + pad for _, p, _ in rows) + pad
sheet = Image.new('RGB', (W, H), (32, 30, 28)); d = ImageDraw.Draw(sheet)
try: font = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Bold.ttf', 26)
except OSError: font = ImageFont.load_default()
y = pad
for name, pr, ai in rows:
    d.text((pad, y + 8), f'{name}: procedural render', fill=(241, 232, 210), font=font)
    d.text((pad * 2 + pr.width, y + 8), f'{name}: AI redraw', fill=(233, 196, 106), font=font)
    sheet.paste(pr, (pad, y + head)); sheet.paste(ai, (pad * 2 + pr.width, y + head)); y += pr.height + head + pad
sheet.save(OUT); print(OUT, sheet.size)
