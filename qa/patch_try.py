"""Self-repair experiment: repaint only a hole around the fault, with the old art kept everywhere else (dry run: nothing is
published). Run from the app folder: PYTHONPATH=. uv run python /Users/rc/isometric-chennai/qa/patch_try.py NAME X Y KIND "note" [--reuse]
Writes ai_run_x6/qa/patch/NAME/{before,given,raw,after,sheet}.*"""
import base64, io, json, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from app import redraw as R

name, x, y, kind, note = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4], sys.argv[5]
reuse = "--reuse" in sys.argv
repaint = "--repaint" in sys.argv   # with --reuse: keep the located fault, paint again
TAG = sys.argv[sys.argv.index("--tag") + 1] if "--tag" in sys.argv else ""   # suffix for this round's files
D = f"/Users/rc/isometric-chennai/ai_run_x6/qa/patch/{name}/"; os.makedirs(D, exist_ok=True)
S, GROW, FEATHER, EDGE = R.SIDE, 110, 36, 150   # hole = fault box + GROW px; blended over FEATHER px inside it; never within EDGE of the square's side

tx, ty = R.square(x, y)
art, plain = R.look(tx, ty)
art.convert("RGB").save(D + "before.png"); plain.convert("RGB").save(D + "plain.png")

def locate():
    schema = {"type": "OBJECT", "properties": {"fault": {"type": "BOOLEAN"}, "what": {"type": "STRING"}, "box": {"type": "ARRAY", "items": {"type": "INTEGER"}}}, "required": ["fault", "what", "box"]}
    prompt = (
        "The FIRST image is a square of a large isometric map of Chennai, painted by an image model tile by tile. The SECOND is "
        "the plain drawing of the same ground from map data: the true layout (buildings, roads, water, open ground).\n"
        f'A visitor flagged a fault at the spot {R.where(x, y, tx, ty)} of the first image. They chose "{kind}" and wrote: "{note or "(nothing)"}".\n'
        "Decide whether the painting really has a visible fault at or near that spot. Faults are things like: a straight-edged "
        "rectangle of different ground colour or texture, a hard straight line where two tiles meet, a building or road cut "
        "in half or doubled, a blurred or smeared patch, ground that contradicts the plain drawing (grass or sand where it "
        "shows bare ground, or the reverse), or something large that the plain drawing does not have at that place: a railway "
        "line, a train, a flyover, a road, a building or water where the drawing shows ordinary streets, buildings or open "
        "ground. Ordinary variety in buildings, people, trees and vehicles on roads is not a fault, and invented small "
        "details (a stall, a sign, a parked car) are fine. If you see no such fault near the spot, say so.\n"
        "Answer with: fault (true or false); what (one sentence naming what is wrong and where in the image, or why it is "
        "fine); box (the smallest rectangle of the first image that holds the whole fault together with every building, "
        "road or object the fault cuts through or spoils, as [ymin, xmin, ymax, xmax], each a whole number from 0 to 1000 "
        "measured from the top left of the image; [0, 0, 0, 0] when there is no fault)."
    )
    parts = R._gemini(R.VISION, [{"text": prompt}, R._jpeg(art, 1024), R._jpeg(plain, 1024)], {"responseMimeType": "application/json", "responseSchema": schema, "temperature": 0})
    return json.loads("".join(p.get("text", "") for p in parts))

if reuse and os.path.exists(D + "found.json"): found = json.load(open(D + "found.json"))
else: found = locate(); json.dump(found, open(D + "found.json", "w"))
print("located:", json.dumps(found)[:400])
if not found["fault"]: sys.exit(0)
ymin, xmin, ymax, xmax = [v * S / 1000 for v in found["box"]]
x0, y0, x1, y1 = [int(v) for v in (max(EDGE, xmin - GROW), max(EDGE, ymin - GROW), min(S - EDGE, xmax + GROW), min(S - EDGE, ymax + GROW))]
print("hole px:", (x0, y0, x1, y1), f"= {100 * (x1 - x0) * (y1 - y0) / S / S:.0f}% of the square")

given = art.convert("RGB").copy(); given.paste(plain.convert("RGB").crop((x0, y0, x1, y1)), (x0, y0)); given.save(D + "given.png")
HOLE = (
    "Most of the input is ALREADY finished art. One rectangular region of it is still the flat placeholder render (flat "
    "colours, untextured boxes): it starts {l}% from the left and {t}% from the top and ends {r}% from the left and {b}% from "
    "the top. Redraw ONLY that region, in the same finished style, so that it continues the finished art around it without a "
    "visible join: a building, road, wall or tree that crosses the region's edge carries on through it unbroken, with the "
    "same ground colour and texture, palette, lighting, outline style and density of detail. Leave the finished art outside "
    "the region as it is. Open ground in the region must look like the open ground beside it, as one continuous surface "
    "with no straight edges, bands or rectangles. Add no crowds, markets, vehicles, railways, buildings or roads that the "
    "placeholder does not show. Every road, lane and building the placeholder shows inside the region must be drawn, in the "
    "same place and at the same size: none may be dropped, merged or moved. The flat colours, untextured boxes and stick figures of the placeholder must not survive. "
    "Do not draw water where the placeholder shows none."
).format(l=round(100 * x0 / S), t=round(100 * y0 / S), r=round(100 * x1 / S), b=round(100 * y1 / S))
RAW = D + (f"raw{TAG}.png" if repaint else "raw.png")
if reuse and not repaint and os.path.exists(RAW): new = Image.open(RAW).convert("RGB")
else:
    import time
    for attempt in range(4):   # the answer is a few megabytes: a slow link drops it now and then
        try:
            parts = R._gemini(R.PAINTER, [{"text": f"{R.TILE_PROMPT}\n{HOLE}\nAn earlier painting of this region had this fault, which must not come back: {found['what']}"}, R._jpeg(given, 1024)],
                              {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "1:1", "imageSize": "2K"}})
            break
        except Exception as e:
            print("paint attempt", attempt + 1, "failed:", type(e).__name__, flush=True); time.sleep(5)
    else: sys.exit("the painter could not be reached")
    blob = next((p.get("inlineData") or p.get("inline_data") for p in parts if p.get("inlineData") or p.get("inline_data")), None)
    if not blob: print("the painter returned no image"); sys.exit(1)
    new = Image.open(io.BytesIO(base64.b64decode(blob["data"]))).convert("RGB").resize((S, S), Image.Resampling.LANCZOS); new.save(RAW)

# lay the hole in: full strength FEATHER px inside its edge, nothing outside, nothing on water; tone matched on a band around it
yy, xx = np.mgrid[0:S, 0:S]
inside = np.minimum.reduce([xx - x0, x1 - 1 - xx, yy - y0, y1 - 1 - yy]).astype(np.float32)
m = np.clip(inside / FEATHER, 0, 1) * (1 - R.water(plain))
band = (inside < 0) & (inside > -60)
old = np.asarray(art.convert("RGB")).astype(np.float32); fresh = np.asarray(new).astype(np.float32)
shift = old[band].mean(0) - fresh[band].mean(0); print("tone shift", [round(float(v), 1) for v in shift])
fresh = fresh + np.clip(shift, -18, 18)
out = Image.fromarray(np.clip(old + (fresh - old) * m[..., None], 0, 255).astype(np.uint8))

def level_hole(img):
    """Open ground inside the hole takes the tone of the same kind of ground just outside it (as app/redraw.py's level
    does for a whole square), so a repaired patch isn't a shade warmer or sandier than what surrounds it."""
    o = np.asarray(img).copy(); p = np.asarray(plain.convert("RGB")).astype(np.int16)
    def ground_like(a):
        r, g, b = (a[..., c].astype(np.int16) for c in range(3)); lum = ((r + g + b) / 3).astype(np.float32)
        return (lum > 110) & (b <= np.minimum(r, g) + 12) & (g > r * 0.62), lum
    like_new, lum = ground_like(o); like_old, _ = ground_like(old.astype(np.uint8))
    kinds = {}
    for name, colours in R.GROUND.items():
        k = np.zeros(p.shape[:2], bool)
        for c in colours: k |= np.abs(p - np.array(c, np.int16)).sum(-1) < 30
        kinds[name] = k
    open_ground = np.logical_or.reduce(list(kinds.values()))
    clear = np.asarray(Image.fromarray(open_ground.astype(np.uint8) * 255).filter(ImageFilter.MinFilter(21))) > 0
    around = (inside < 0) & (inside > -260)
    for name, k in kinds.items():
        w0 = R._blur((k & clear & like_new).astype(np.float32), 1.5); sample = k & clear & like_old & around
        if sample.sum() < 3000 or ((w0 > 0.5) & (m > 0.5)).sum() < 3000: continue
        near = R._blur(lum / 255 * w0, 48) / np.maximum(R._blur(w0, 48), 0.02) * 255
        shade = np.clip(lum / np.maximum(near, 1), 0.94, 1.05); w = w0 * m
        tones = [float(np.median(old[..., c][sample])) for c in range(3)]
        for c in range(3):
            ch = o[..., c].astype(np.float32); o[..., c] = np.clip(ch + (shade * tones[c] - ch) * w, 0, 255).astype(np.uint8)
        print(f"  levelled {name}: tone {[round(t) for t in tones]} over {int((w > 0.5).sum())} px")
    return Image.fromarray(o)
out = level_hole(out); out.save(D + f"after{TAG}.png")

verdict = R._ask(
    "Three images of the same square of an isometric map of Chennai: FIRST the painting as it was, SECOND a repaired "
    "version, THIRD the plain drawing from map data (the true layout).\n"
    f"The fault that was to be repaired: {found['what']}\n"
    f"Only a rectangle was repainted: from {round(100 * x0 / S)}% to {round(100 * x1 / S)}% across and {round(100 * y0 / S)}% to {round(100 * y1 / S)}% down. Everything outside it is unchanged.\n"
    "Judge it as a visitor looking at the map would. The map repairs itself a little at a time, so the test is whether "
    "this repair leaves the picture no worse than it was, not whether it is perfect. The repainted rectangle may show "
    "its buildings, vehicles, trees and small details differently from before. A faint change of ground tone, a soft "
    "join, or a building drawn differently are acceptable.\n"
    "Answer with: better (true only if that fault is gone or clearly less visible in the second image); worse (true only "
    "if, taken as a whole, a visitor would find the second image worse than the first: the repair draws the eye more "
    "than the fault it replaced, or it put in something plainly wrong (a railway, train, water or flyover where the "
    "third image has none), or it left a hard straight edge, a smear, a garbled patch or text); why (one sentence).",
    [art, out, plain], {"better": "BOOLEAN", "worse": "BOOLEAN", "why": "STRING"})
verdict["publish"] = bool(verdict["better"] and not verdict["worse"])
print("judge:", json.dumps(verdict)); json.dump(verdict, open(D + f"verdict{TAG}.json", "w"))

sheet = Image.new("RGB", (S * 3 + 40, S), "white")
a = art.convert("RGB").copy(); ImageDraw.Draw(a).rectangle((x0, y0, x1, y1), outline=(255, 0, 255), width=6)
for i, im in enumerate((a, out, plain.convert("RGB"))): sheet.paste(im, (i * (S + 20), 0))
sheet.resize((sheet.width // 3, sheet.height // 3), Image.LANCZOS).save(D + f"sheet{TAG}.jpg", quality=90)
cx0, cy0, cx1, cy1 = max(0, x0 - 160), max(0, y0 - 160), min(S, x1 + 160), min(S, y1 + 160)
zoom = Image.new("RGB", ((cx1 - cx0) * 2 + 20, cy1 - cy0), "white"); zoom.paste(art.convert("RGB").crop((cx0, cy0, cx1, cy1)), (0, 0)); zoom.paste(out.crop((cx0, cy0, cx1, cy1)), (cx1 - cx0 + 20, 0))
if zoom.width > 2400: zoom = zoom.resize((2400, round(zoom.height * 2400 / zoom.width)), Image.LANCZOS)
zoom.save(D + f"zoom{TAG}.jpg", quality=92)
