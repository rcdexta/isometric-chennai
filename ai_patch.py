"""Redraw a patch of the rendered map with a Gemini image model: checkerboard order + water drift check.

Pass 1 draws every other tile from the procedural render alone. Pass 2 draws the rest with finished art from all four
neighbours pasted into its border strips. Each tile is checked against the render's water mask and redrawn if it
invents or loses water. usage: uv run python ai_patch.py BASEDIR LON LAT NX NY OUT.png [model]
"""
import base64, io, json, os, sys, time
import numpy as np, requests
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageFilter
from pyproj import Transformer
import ai_tile

T, OV, UP, TRIES = 1024, 256, 2, 3

def crop(base, x0, y0, w, h):
    m = json.load(open(f'{base}/meta.json')); C = m['chunk']
    out = Image.new('RGB', (w, h), (207, 201, 188))
    for cx in range(max(0, x0 // C), (x0 + w) // C + 1):
        for cy in range(max(0, y0 // C), (y0 + h) // C + 1):
            p = f'{base}/chunks/{cx}_{cy}.png'
            if os.path.exists(p): out.paste(Image.open(p), (cx * C - x0, cy * C - y0))
    return out

def blue(img, n=128):
    a = np.asarray(img.convert('RGB').resize((n, n), Image.BOX)).astype(int)
    return (a[..., 2] - a[..., 0] > 45) & (a[..., 2] > 110)

def grow(mask, px):
    im = Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(2 * px + 1))
    return np.asarray(im) > 0

def drift(src, out):
    """fraction of tile with invented water, fraction of real water lost"""
    b, a = blue(src), blue(out)
    invented = (a & ~grow(b, 3)).mean()
    core = ~grow(~b, 2)
    lost = (core & ~a).sum() / core.sum() if core.sum() > 0.02 * core.size else 0.0
    return invented, lost

def call(img, model, border):
    prompt = ai_tile.PROMPT
    if border:
        prompt += (f"\nThe {', '.join(border)} border strips of the input ({OV * 100 // T}% wide) are ALREADY finished art from neighbouring "
                   "tiles. Reproduce those strips exactly as they are and fill the rest so it continues them seamlessly.")
    buf = io.BytesIO(); img.save(buf, 'PNG')
    body = {'contents': [{'parts': [{'text': prompt}, {'inline_data': {'mime_type': 'image/png', 'data': base64.b64encode(buf.getvalue()).decode()}}]}],
            'generationConfig': {'responseModalities': ['IMAGE'], 'imageConfig': {'aspectRatio': '1:1', 'imageSize': '2K'}}}
    for _ in range(4):
        try:
            r = requests.post(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
                              headers={'x-goog-api-key': os.environ['GEMINI_API_KEY']}, json=body, timeout=300)
            if r.status_code == 200:
                for part in r.json()['candidates'][0]['content']['parts']:
                    if 'inlineData' in part:
                        return Image.open(io.BytesIO(base64.b64decode(part['inlineData']['data']))).convert('RGB').resize((T * UP, T * UP), Image.LANCZOS)
            print('   http', r.status_code, r.text[:120], flush=True)
        except Exception as ex:
            print('   error', ex, flush=True)
        time.sleep(6)
    raise RuntimeError('tile failed')

def best_of(src, model, border, label):
    best = None
    for k in range(TRIES):
        out = call(src, model, border)
        inv, lost = drift(src, out)
        ok = inv < 0.01 and lost < 0.35
        print(f'  {label} try {k + 1}: invented water {inv:.1%}, lost water {lost:.1%} -> {"ok" if ok else "redo"}', flush=True)
        score = inv * 3 + lost
        if best is None or score < best[0]: best = (score, out)
        if ok: break
    return best[1]

def weight(scale):
    r = np.clip(np.minimum(np.arange(T * UP), np.arange(T * UP)[::-1]) / (OV * UP), 0.02, 1.0).astype(np.float32)
    return (r[:, None] * r[None, :])[..., None] * scale

def main():
    base, lon, lat, nx, ny, dst = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), sys.argv[6]
    model = sys.argv[7] if len(sys.argv) > 7 else 'gemini-nano-banana-2.1'
    m = json.load(open(f'{base}/meta.json')); S = m['scale']; ox, oy = m['origin']
    e, n = Transformer.from_crs('EPSG:4326', 'EPSG:32644', always_xy=True).transform(lon, lat)
    ST = T - OV; W, H = ST * (nx - 1) + T, ST * (ny - 1) + T
    x0, y0 = int((e - n) * S - ox - W / 2), int((e + n) * 0.5 * S - oy - H / 2)
    src = crop(base, x0, y0, W, H); src.save(dst.replace('.png', '_input.png'))
    acc = np.zeros((H * UP, W * UP, 3), np.float32); wsum = np.zeros((H * UP, W * UP, 1), np.float32)
    def place(i, j, out, scale):
        sl = (slice(j * ST * UP, (j * ST + T) * UP), slice(i * ST * UP, (i * ST + T) * UP))
        w = weight(scale); acc[sl] += np.asarray(out, np.float32) * w; wsum[sl] += w
    t0 = time.time()
    for pas in (0, 1):
        tiles = [(i, j) for j in range(ny) for i in range(nx) if (i + j) % 2 == pas]
        canvas = Image.fromarray((acc / np.maximum(wsum, 1e-6)).clip(0, 255).astype(np.uint8)).resize((W, H), Image.LANCZOS)
        def job(t):
            i, j = t
            inp = src.crop((i * ST, j * ST, i * ST + T, j * ST + T))
            border = []
            if pas:
                done = canvas.crop((i * ST, j * ST, i * ST + T, j * ST + T))
                for name, ok, box in (('left', i > 0, (0, 0, OV, T)), ('right', i < nx - 1, (T - OV, 0, T, T)),
                                      ('top', j > 0, (0, 0, T, OV)), ('bottom', j < ny - 1, (0, T - OV, T, T))):
                    if ok: inp.paste(done.crop(box), box[:2]); border.append(name)
            return t, best_of(inp, model, border, f'pass {pas + 1} tile {i},{j}')
        with ThreadPoolExecutor(8) as ex:
            for (i, j), out in ex.map(job, tiles):
                place(i, j, out, 1.0 if pas == 0 else 4.0)
        print(f'pass {pas + 1} done, {time.time() - t0:.0f}s', flush=True)
    final = Image.fromarray((acc / np.maximum(wsum, 1e-6)).clip(0, 255).astype(np.uint8))
    final.save(dst); print(dst, final.size)

if __name__ == '__main__':
    main()
