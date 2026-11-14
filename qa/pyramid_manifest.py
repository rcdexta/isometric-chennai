"""md5 of every tile in a pyramid, to find what a rebuild changed. usage: pyramid_manifest.py NAME OUT.json"""
import hashlib, json, os, sys
from concurrent.futures import ThreadPoolExecutor
root = f'out/tiles/{sys.argv[1]}_files'
files = [os.path.join(d, f)[len(root) + 1:] for d, _, fs in os.walk(root) for f in fs]
def h(f): return f, hashlib.md5(open(f'{root}/{f}', 'rb').read()).hexdigest()
with ThreadPoolExecutor(12) as ex: m = dict(ex.map(h, files))
json.dump(m, open(sys.argv[2], 'w')); print(len(m), 'tiles hashed')
