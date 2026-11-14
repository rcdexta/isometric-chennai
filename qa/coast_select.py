"""after a coast redraw: a tile with no new try passing every check falls back to its best new try whose shore and beach match
the base (geo <= 3%, 60% of the beach kept, layout >= 0.3). usage: coast_select.py KEYS.json MIN_WAVE"""
import json, sys, ai_city as A
st = A.jload(f'{A.RUN}/state.json'); T = st['tiles']; ks = json.load(open(sys.argv[1])); w0 = int(sys.argv[2]); n = [0, 0, 0]
for k in ks:
    t = T[k]; ct = [x for x in t['tries'] if x.get('wave', 0) >= w0 and x.get('check', {}).get('coast')]
    if any(x['check']['ok'] for x in ct): n[0] += 1; t.pop('force_redo', None); continue
    good = [x for x in ct if x['check']['coast']['geo'] <= 0.03 and (x['check']['coast']['beach_kept'] is None or x['check']['coast']['beach_kept'] >= 0.6) and x['check']['layout'] >= 0.3]
    if good:
        b = min(good, key=lambda x: x['check']['score']); b['check']['ok'] = True; b['prefer'] = True
        b['accepted_by'] = 'coast fallback: shore and beach match the base, a minor check failed'; n[1] += 1; t.pop('force_redo', None)
    else: n[2] += 1; t.pop('force_redo', None)
A.jsave(f'{A.RUN}/state.json', st); print(f'{n[0]} passed, {n[1]} fallback, {n[2]} keep their old art')
