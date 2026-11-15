"""Self-repair: a fault someone flags on the map is inspected, redrawn and published with nobody in the loop.

For one report: read the 2048 px square of the map around the spot (16 tiles, straight from the tile host) and the plain
drawing under it; ask a vision model whether the art really is wrong there; if so have the image model that painted the map
draw the square afresh from the plain drawing, with the art around it as its border; pin the new ground to the tone of that
border; ask the vision model whether the result is better and kept the layout; then replace the 16 tiles and the smaller
tiles above them, keeping every replaced tile under backups/. The outer ring of the square is never changed, so the redraw
meets its neighbours exactly, and water is never repainted (the map's water is one laid texture).

It needs GEMINI_API_KEY, R2_ACCESS_KEY_ID and R2_SECRET_ACCESS_KEY (a person sets them in the console); without them, and in
a release's rehearsal, it does nothing. `python -m app.redraw X Y KIND "note" --out DIR` tries one spot and saves the pictures
without touching the database or the tiles."""

import base64
import io
import json
import math
import os
import sys
from typing import Any

import httpx
import numpy as np
from PIL import Image, ImageFilter

from . import log

TILES = os.environ.get("TILES_URL", "https://tiles.pixelchennai.com/tiles")
R2_ENDPOINT = os.environ.get("R2_ENDPOINT", "https://9b3a4637d156db40bd85c878181819ec.r2.cloudflarestorage.com")
BUCKET = os.environ.get("R2_BUCKET", "pixelchennai")
ART, PLAIN = "chennai_ai_x6", "chennai_x6b"  # the AI layer, and the procedural drawing at half its size
W, H, LMAX, TILE = 621702, 439344, 20, 512
SIDE, RING = 2048, 256  # the square looked at, and its outer ring that stays as it is
VISION, PAINTER = "gemini-3.8-flash", "gemini-nano-banana-2.1"
ART_KINDS = ("Seam", "Looks off", "Other")  # "Wrong place" is about a pin or a name, "Sea" about the laid water texture
DAILY_MAX = int(os.environ.get("REDRAW_DAILY_MAX", "20"))
ROUNDS = 2  # how many fresh paintings one fault may get
SECRETS = ("GEMINI_API_KEY", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY")
WATER = np.array([[63, 143, 184], [79, 158, 196], [102, 179, 207], [94, 168, 200]], np.int16)  # the drawing's water colours
CACHE = "public, max-age=31536000, immutable"
# open ground in the plain drawing: bare ground, beach sand, grass
GROUND = {
    "bare": ((219, 213, 199), (217, 209, 191)),
    "sand": ((239, 223, 174), (226, 206, 154)),
    "grass": ((166, 198, 158), (156, 199, 122), (142, 202, 110)),
}


def ready() -> bool:
    """Whether self-repair may run here: its secrets are set, and this isn't a release's rehearsal (which holds
    production's secrets and would spend real money and repaint the real map)."""
    return os.environ.get("AGC_RUN") != "rehearsal" and all(os.environ.get(n) for n in SECRETS)


def square(x: float, y: float) -> tuple[int, int]:
    """The top-left tile of the 4 x 4 tiles (at the deepest level) whose middle is nearest the spot."""
    tx = min(max(round(x / TILE) - 2, 0), math.ceil(W / TILE) - 4)
    ty = min(max(round(y / TILE) - 2, 0), math.ceil(H / TILE) - 4)
    return tx, ty


def _tile(layer: str, level: int, tx: int, ty: int) -> Image.Image | None:
    r = httpx.get(f"{TILES}/{layer}_files/{level}/{tx}_{ty}.webp", timeout=30)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return Image.open(io.BytesIO(r.content)).convert("RGBA")


def look(tx: int, ty: int) -> tuple[Image.Image, Image.Image] | None:
    """The art of the square and the plain drawing of the same ground, both 2048 px. None where the art doesn't cover
    the whole square (the edge of the painted map, open sea)."""
    art = Image.new("RGBA", (SIDE, SIDE))
    for dx in range(4):
        for dy in range(4):
            t = _tile(ART, LMAX, tx + dx, ty + dy)
            if t is None or t.size != (TILE, TILE):
                return None
            art.paste(t, (dx * TILE, dy * TILE))
    bx, by = tx * TILE // 2, ty * TILE // 2  # the same ground in the drawing, which is half the size
    plain = Image.new("RGBA", (SIDE // 2 + TILE, SIDE // 2 + TILE))
    for px in range(bx // TILE, (bx + SIDE // 2 - 1) // TILE + 1):
        for py in range(by // TILE, (by + SIDE // 2 - 1) // TILE + 1):
            t = _tile(PLAIN, LMAX - 1, px, py)
            if t is not None:
                plain.paste(t, ((px - bx // TILE) * TILE, (py - by // TILE) * TILE))
    plain = plain.crop((bx % TILE, by % TILE, bx % TILE + SIDE // 2, by % TILE + SIDE // 2)).resize((SIDE, SIDE), Image.Resampling.BICUBIC)
    return art, plain


def water(plain: Image.Image) -> np.ndarray:
    """Where the drawing has water (sea, river, tank), as 0..1, a little wider than drawn and soft at the edge."""
    a = np.asarray(plain.convert("RGB")).astype(np.int16)
    m = np.zeros(a.shape[:2], bool)
    for c in WATER:  # one colour at a time: the worker has 1 GB, and a 2048 px square is 4 million pixels
        m |= np.abs(a - c).sum(-1) < 36
    im = Image.fromarray(m.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(4))
    return np.asarray(im).astype(np.float32) / 255


def _jpeg(im: Image.Image, side: int) -> dict[str, Any]:
    buf = io.BytesIO()
    im.convert("RGB").resize((side, side), Image.Resampling.LANCZOS).save(buf, "JPEG", quality=90)
    return {"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode()}}


def _gemini(model: str, parts: list[dict[str, Any]], config: dict[str, Any]) -> list[dict[str, Any]]:
    r = httpx.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
        json={"contents": [{"role": "user", "parts": parts}], "generationConfig": config},
        timeout=300,
    )
    r.raise_for_status()
    cands = r.json().get("candidates") or [{}]
    return (cands[0].get("content") or {}).get("parts") or []


def _ask(prompt: str, images: list[Image.Image], fields: dict[str, str]) -> dict[str, Any]:
    """One question to the vision model, answered as JSON with these fields (name -> BOOLEAN or STRING)."""
    schema = {"type": "OBJECT", "properties": {k: {"type": v} for k, v in fields.items()}, "required": list(fields)}
    parts = _gemini(
        VISION,
        [{"text": prompt}, *[_jpeg(im, 1024) for im in images]],
        {"responseMimeType": "application/json", "responseSchema": schema, "temperature": 0},
    )
    return json.loads("".join(p.get("text", "") for p in parts))


def where(x: float, y: float, tx: int, ty: int) -> str:
    u, v = (x - tx * TILE) / SIDE, (y - ty * TILE) / SIDE
    return f"{round(u * 100)}% from the left and {round(v * 100)}% from the top"


def inspect(art: Image.Image, plain: Image.Image, kind: str, note: str, spot: str) -> dict[str, Any]:
    return _ask(
        "The FIRST image is a square of a large isometric map of Chennai, painted by an image model tile by tile. The SECOND is "
        "the plain drawing of the same ground from map data: the true layout (buildings, roads, water, open ground).\n"
        f'A visitor flagged a fault at the spot {spot} of the first image. They chose "{kind}" and wrote: "{note or "(nothing)"}".\n'
        "Decide whether the painting really has a visible fault at or near that spot. Faults are things like: a straight-edged "
        "rectangle of different ground colour or texture, a hard straight line where two tiles meet, a building or road cut "
        "in half or doubled, a blurred or smeared patch, ground that contradicts the plain drawing (grass or sand where it "
        "shows bare ground, or the reverse). Ordinary variety in buildings, people, vehicles and trees is not a fault, and "
        "invented small details are fine. If you see no such fault near the spot, say so.\n"
        "Answer with: fault (true or false); what (one sentence naming what is wrong and where in the image, or why it is "
        "fine).",
        [art, plain],
        {"fault": "BOOLEAN", "what": "STRING"},
    )


TILE_PROMPT = (  # the prompt the whole map was painted with (ai_tile.py)
    "You are redrawing one tile of a large isometric pixel-art map of Chennai, India.\nThe input image is a clean procedural"
    " render: treat it as the exact layout. Every building footprint, building height,\nroad, railway, tree, water body, the"
    " beach and the sea must stay in exactly the same position, size and shape, because\nneighbouring tiles must line up. Do"
    " not add, remove, move or resize buildings or roads.\nStrict rules: open grass fields stay open grass with no buildings"
    " on them; sand stays sand; only draw sea where the input\nalready shows sea; empty ground stays empty apart from small "
    "street furniture; every building in the input keeps its exact\noutline and number of floors; nothing new taller than a "
    "person may appear outside existing building footprints, except\ntrees, poles, stalls, vehicles and people. Add detail O"
    "N the existing shapes, never new shapes.\n\nRedraw it as rich, hand-made isometric pixel art in the spirit of SimCity 20"
    "00 and RollerCoaster Tycoon, at a much\nhigher level of detail: window frames and iron window grills, sunshades over wi"
    "ndows, balconies with railings,\nground-floor shopfronts on busy streets with colourful signboards, awnings and rolling"
    " shutters, faded paint and dark\nmonsoon stains on walls, black Sintex water tanks and laundry lines on terraces, compo"
    "und walls and gates, power poles and\nwires, auto-rickshaws, two-wheelers, buses, pedestrians, street vendors, tea stal"
    "ls, crowds and stalls on the Marina beach,\nwaves with foam. Warm South Indian afternoon light from the left, consisten"
    "t 2:1 isometric angle, crisp pixels, no blur,\nno text overlays, no border, no perspective change. Output only the redr"
    "awn tile."
)
BORDER_PROMPT = (
    "The outer eighth of the input on every side is ALREADY finished art from the neighbouring tiles. Continue it seamlessly "
    "into the middle: the same ground colour and texture, the same palette, lighting, outline style and density of detail. "
    "Redraw the whole middle, which is still a flat placeholder, in that same finished style. Open ground in the middle must "
    "look like the open ground of the finished border, as one continuous surface with no straight edges, bands or rectangles "
    "in it. Where the middle shows open ground with nothing on it, draw quiet open ground: sparse scrub, a few bushes, a "
    "footpath or two. Add no crowds, markets, stalls, vehicles, buildings or roads that the input does not show. The flat "
    "colours, untextured boxes and stick figures of the placeholder must not survive. Do not draw water where the input "
    "shows none."
)


def _inset() -> np.ndarray:
    """Each pixel's distance from the square's edge."""
    d = np.minimum(np.arange(SIDE), np.arange(SIDE)[::-1]).astype(np.float32)
    return np.minimum(d[:, None], d[None, :])


def paint(art: Image.Image, plain: Image.Image, what: str) -> Image.Image | None:
    """The square drawn afresh, the way the map itself was made: the plain drawing in the middle, the finished art kept
    in the outer ring for the model to continue. Editing the faulty art in place was tried first and changes too little."""
    given = plain.convert("RGB").copy()
    given.paste(art.convert("RGB"), (0, 0), Image.fromarray(((_inset() < RING) * 255).astype(np.uint8)))
    parts = _gemini(
        PAINTER,
        [
            {"text": f"{TILE_PROMPT}\n{BORDER_PROMPT}\nAn earlier painting of this tile had this fault, which must not come back: {what}"},
            _jpeg(given, 1024),
        ],
        {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "1:1", "imageSize": "2K"}},
    )
    for p in parts:
        blob = p.get("inlineData") or p.get("inline_data")
        if blob:
            return Image.open(io.BytesIO(base64.b64decode(blob["data"]))).convert("RGB").resize((SIDE, SIDE), Image.Resampling.LANCZOS)
    return None


def _keep() -> np.ndarray:
    """How much of a repaint is used at each pixel: none in the outer half of the ring, all of it inside the ring."""
    return np.clip((_inset() - RING / 2) / (RING / 2), 0, 1)


def blend(art: Image.Image, new: Image.Image, plain: Image.Image) -> Image.Image:
    """The redraw laid into the old art: nothing in the outer ring, nothing on water, a soft edge between. The redraw is
    first brought to the old art's tone, measured on the ring, where both show the same thing."""
    out = np.asarray(art).copy()  # RGBA bytes; one channel at a time below, to stay small
    fresh = np.asarray(new)
    edge = _inset() < RING
    m = _keep() * (1 - water(plain))
    for c in range(3):
        old = out[..., c].astype(np.float32)
        ch = fresh[..., c].astype(np.float32)
        ch += old[edge].mean() - ch[edge].mean()
        out[..., c] = np.clip(old + (ch - old) * m, 0, 255).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def _blur(a: np.ndarray, radius: float) -> np.ndarray:
    """Gaussian blur of a 0..1 array."""
    im = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius))
    return np.asarray(im).astype(np.float32) / 255


def level(art: Image.Image, plain: Image.Image) -> Image.Image:
    """Open ground made one even surface, with no model: the map's commonest fault is a tile whose ground is a shade or a
    texture off its neighbours. Where the plain drawing has bare ground, sand or grass (and nothing standing on it), every
    ground-coloured pixel of the art takes that ground's one colour, measured on the ring that stays as it is, with only
    a trace of its own shading. Buildings, roads, trees, people and their shadows are not ground-coloured and stay."""
    out = np.asarray(art).copy()
    p = np.asarray(plain.convert("RGB")).astype(np.int16)
    r, g, b = (out[..., c].astype(np.int16) for c in range(3))
    lum = ((r + g + b) / 3).astype(np.float32)
    # ground-coloured: lit, and an earth or grass hue (beige, sand, dry yellow, green); never blue, red or dark, which
    # are water, tarpaulins, roofs, people, foliage in shade and shadows
    like = (lum > 110) & (b <= np.minimum(r, g) + 12) & (g > r * 0.62)
    del r, g, b
    kinds = {}
    for name, colours in GROUND.items():
        k = np.zeros(p.shape[:2], bool)
        for c in colours:
            k |= np.abs(p - np.array(c, np.int16)).sum(-1) < 30
        kinds[name] = k
    del p
    open_ground = np.logical_or.reduce(list(kinds.values()))
    clear = (
        np.asarray(Image.fromarray(open_ground.astype(np.uint8) * 255).filter(ImageFilter.MinFilter(21))) > 0
    )  # off whatever stands there
    ring = _inset() < RING
    m = _keep() * (1 - water(plain))
    for name in GROUND:
        w = _blur((kinds[name] & clear & like).astype(np.float32), 1.5)
        if w.mean() < 0.02:
            continue
        on = w > 0.5
        sample = on & ring
        where_ = sample if sample.sum() > 4000 else on
        near = _blur(lum / 255 * w, 48) / np.maximum(_blur(w, 48), 0.02) * 255  # the ground's own brightness nearby
        shade = np.clip(lum / np.maximum(near, 1), 0.94, 1.05)
        del near
        w *= m  # and never in the ring or on water
        for c in range(3):
            old = out[..., c].astype(np.float32)
            tone = float(np.median(old[where_]))
            out[..., c] = np.clip(old + (shade * tone - old) * w, 0, 255).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def judge(art: Image.Image, fixed: Image.Image, plain: Image.Image, what: str) -> dict[str, Any]:
    return _ask(
        "Three images of the same square of an isometric map of Chennai: FIRST the painting as it was, SECOND a repainted "
        "version, THIRD the plain drawing from map data (the true layout).\n"
        f"The fault that was to be repaired: {what}\n"
        "Answer with: better (true only if that fault is gone or clearly less visible in the second image, and the second "
        "image has no new straight seam, rectangle of different ground, smear, blur, text or garbled patch); kept (true only "
        "if every building, road and water body of the first image is still in the same place in the second, and the second "
        "has nothing large that is in neither the first image nor the third: no new building, road, water, market or crowd. "
        "Anything already in the first image is not new. Small differences in trees, bushes, single people and ground "
        "texture are fine); why (one sentence).",
        [art, fixed, plain],
        {"better": "BOOLEAN", "kept": "BOOLEAN", "why": "STRING"},
    )


def consider(x: float, y: float, kind: str, note: str) -> dict[str, Any]:
    """Everything short of publishing, for one spot. -> status (redrawn, no_fault, skipped or failed), what, the square
    (tx, ty), and for a redraw the old and new art."""
    tx, ty = square(x, y)
    out: dict[str, Any] = {"tx": tx, "ty": ty}
    if kind not in ART_KINDS:
        return out | {"status": "skipped", "what": f"A “{kind}” report isn't about the painting; left for a person."}
    seen = look(tx, ty)
    if seen is None:
        return out | {"status": "skipped", "what": "The spot is at the edge of the painted map or in open sea."}
    art, plain = seen
    wet = water(plain)
    if wet[int(y - ty * TILE) % SIDE, int(x - tx * TILE) % SIDE] > 0.5:
        return out | {"status": "skipped", "what": "The spot is on water, which is one laid texture and isn't repainted."}
    found = inspect(art, plain, kind, note, where(x, y, tx, ty))
    if not found["fault"]:
        return out | {"status": "no_fault", "what": found["what"][:900]}
    what, why, last = found["what"], "The painter returned no image.", art
    for _ in range(ROUNDS):  # each try is a fresh painting; the first that passes is used
        new = paint(art, plain, what)
        if new is None:
            continue
        last = level(blend(art, new, plain), plain)  # the new ground pinned to the tone of the ring that stays
        verdict = judge(art, last, plain, what)
        why = verdict["why"]
        if verdict["better"] and verdict["kept"]:
            return out | {"status": "redrawn", "what": what[:900], "art": art, "fixed": last}
    said = f"Repair not used ({why}). Seen: {what}"[:900]
    return out | {"status": "failed", "what": said, "art": art, "fixed": last}


# ---------------------------------------------------------------- publishing


def _dims(level: int) -> tuple[int, int]:
    f = 2 ** (LMAX - level)
    return math.ceil(W / f), math.ceil(H / f)


def _webp(im: Image.Image) -> bytes:
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=86, method=4)  # as tile.py saves them
    return buf.getvalue()


def publish(fixed: Image.Image, tx: int, ty: int, tag: str) -> int:
    """Replace the square's 16 tiles and rebuild every smaller tile above them, as tile.py builds them (each from its four
    children, halved). Every replaced tile is first copied under backups/redraws/<tag>/. -> how many tiles were written."""
    import boto3  # here, so the web process never loads it

    s3 = boto3.client(
        "s3",
        endpoint_url=R2_ENDPOINT,
        region_name="auto",
        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
    )
    key = lambda level, x, y: f"tiles/{ART}_files/{level}/{x}_{y}.webp"  # noqa: E731

    def get(level: int, x: int, y: int) -> bytes | None:
        try:
            return s3.get_object(Bucket=BUCKET, Key=key(level, x, y))["Body"].read()
        except s3.exceptions.NoSuchKey:
            return None

    def put(level: int, x: int, y: int, im: Image.Image) -> None:
        old = get(level, x, y)
        if old is not None:
            s3.put_object(Bucket=BUCKET, Key=f"backups/redraws/{tag}/{level}/{x}_{y}.webp", Body=old, ContentType="image/webp")
        s3.put_object(Bucket=BUCKET, Key=key(level, x, y), Body=_webp(im), ContentType="image/webp", CacheControl=CACHE)

    fresh: dict[tuple[int, int], Image.Image] = {}
    for dx in range(4):
        for dy in range(4):
            fresh[(tx + dx, ty + dy)] = fixed.crop((dx * TILE, dy * TILE, (dx + 1) * TILE, (dy + 1) * TILE))
    written = 0
    for level in range(LMAX, -1, -1):
        for (x, y), im in fresh.items():
            put(level, x, y, im)
            written += 1
        if level == 0:
            break
        lw, lh = _dims(level - 1)
        above: dict[tuple[int, int], Image.Image] = {}
        for px, py in {(x // 2, y // 2) for x, y in fresh}:
            tw, th = min(TILE, lw - px * TILE), min(TILE, lh - py * TILE)
            big = Image.new("RGBA", (tw * 2, th * 2), (0, 0, 0, 0))
            for dx in (0, 1):
                for dy in (0, 1):
                    kid = fresh.get((px * 2 + dx, py * 2 + dy))
                    if kid is None:
                        raw = get(level, px * 2 + dx, py * 2 + dy)
                        kid = Image.open(io.BytesIO(raw)).convert("RGBA") if raw else None
                    if kid is not None:
                        big.paste(kid, (dx * TILE, dy * TILE))
            above[(px, py)] = big.resize((tw, th), Image.Resampling.BOX)
        fresh = above
    return written


# ---------------------------------------------------------------- the worker's step

CLAIM = """
WITH pick AS (
  SELECT id FROM reports
   WHERE map = 'x6' AND status = 'new' AND layer = 'ai' AND created_at < now() - interval '2 minutes'
   ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 1)
UPDATE reports r SET status = 'filed' FROM pick WHERE r.id = pick.id
RETURNING r.id::text AS id, r.x, r.y, r.kind, r.note"""


def step() -> bool:
    """Take the oldest report nobody has looked at (two minutes old, so its sender can still take it back) and see it
    through. -> whether there was one. A report that can't be repaired stays 'filed' for a person, with the reason on
    its redraws row; one with no fault is dismissed; a repaired one is 'fixed'."""
    from .jobs import connect

    with connect() as conn:
        conn.execute(
            "UPDATE redraws SET status = 'failed', what = 'The worker stopped part-way through this repair.', done_at = now() "
            "WHERE status = 'working' AND created_at < now() - interval '30 minutes'"
        )
        busy = conn.execute(
            "SELECT count(*) AS c FROM redraws WHERE created_at > now() - interval '24 hours' "
            "AND status IN ('working', 'redrawn', 'failed')"
        ).fetchone()
        if busy and busy["c"] >= DAILY_MAX:
            return False  # enough paid redraws for one day: the rest wait, still new
        r = conn.execute(CLAIM).fetchone()
        if not r:
            return False
        tx, ty = square(r["x"], r["y"])
        box = (tx * TILE, ty * TILE, tx * TILE + SIDE, ty * TILE + SIDE)
        near = conn.execute(
            "SELECT 1 FROM redraws WHERE status = 'redrawn' AND done_at > now() - interval '24 hours' "
            "AND x0 < %s AND x1 > %s AND y0 < %s AND y1 > %s LIMIT 1",
            (box[2], box[0], box[3], box[1]),
        ).fetchone()
        row = conn.execute(
            "INSERT INTO redraws (report_id, x0, y0, x1, y1) VALUES (%s, %s, %s, %s, %s) RETURNING id::text AS id, n", (r["id"], *box)
        ).fetchone()
        assert row is not None
    try:
        if near:
            res: dict[str, Any] = {"status": "skipped", "what": "This spot was redrawn within the last day; left for a person."}
        else:
            res = consider(r["x"], r["y"], r["kind"], r["note"])
            if res["status"] == "redrawn":
                publish(res["fixed"], tx, ty, row["id"])
    except Exception as e:  # noqa: BLE001 - recorded on the row; the report stays filed for a person
        log.error("self-repair failed", exc=e, report=r["id"])
        res = {"status": "failed", "what": f"{type(e).__name__}: {e}"[:900]}
    after = {"redrawn": "fixed", "no_fault": "dismissed"}.get(res["status"], "filed")
    with connect() as conn, conn.transaction():
        conn.execute("UPDATE redraws SET status = %s, what = %s, done_at = now() WHERE id = %s", (res["status"], res["what"], row["id"]))
        conn.execute("UPDATE reports SET status = %s WHERE id = %s", (after, r["id"]))
    log.event("report." + res["status"], f"report:{r['id']}", attrs={"kind": r["kind"]})
    return True


if __name__ == "__main__":  # try one spot: python -m app.redraw X Y KIND "note" --out DIR (no database, no tiles written)
    X, Y, kind_, note_ = float(sys.argv[1]), float(sys.argv[2]), sys.argv[3], sys.argv[4]
    out_dir = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else "."
    got = consider(X, Y, kind_, note_)
    print(json.dumps({k: v for k, v in got.items() if k not in ("art", "fixed")}, ensure_ascii=False))
    if "art" in got:
        got["art"].convert("RGB").save(f"{out_dir}/before.png")
        got["fixed"].convert("RGB").save(f"{out_dir}/after.png")
