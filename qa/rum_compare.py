"""Real visitors before and after the 16 Nov releases, from Cloudflare Web Analytics (read-only): python3 qa/rum_compare.py
Before = launch to 15 Nov 18:30 UTC (release v30). After = from 15 Nov 19:14 UTC (v34 live) to now."""
import json, subprocess
SITE, ACCOUNT = "cb0eed4400304db3b8e032cecc7cb44b", "9b3a4637d156db40bd85c878181819ec"
BEFORE, AFTER = ("2026-11-13T00:00:00Z", "2026-11-15T18:30:00Z"), ("2026-11-15T19:14:00Z", "2026-12-31T00:00:00Z")
def q(sql, win):
    r = subprocess.run(["cf", "sql", "query", sql + " FORMAT JSON", "--scope-account", ACCOUNT, "--time-since", win[0], "--time-until", win[1]], capture_output=True, text=True)
    try: return json.loads(r.stdout)["data"]
    except Exception: return []
W = f"siteTag = '{SITE}' AND bot = 0"
def vital(col, where, win, scale=1000):
    d = q(f"SELECT COUNT(*) AS n, quantileWeighted(0.5)({col}, sampleInterval) AS a, quantileWeighted(0.75)({col}, sampleInterval) AS b, quantileWeighted(0.9)({col}, sampleInterval) AS c "
          f"FROM events.rumWebvitalsEvents WHERE {W} AND {where} AND {col} > 0 AND {col} < 4000000000", win)
    return (int(d[0]["n"]), [round(float(d[0][k]) / scale) for k in "abc"]) if d and int(d[0]["n"]) else (0, None)
print("Real visitors, Cloudflare Web Analytics. Each cell: typical / slowest quarter / slowest tenth, in milliseconds (samples)\n")
for who, where in (("India", "clientCountryCode = 'IN'"), ("India, phones", "clientCountryCode = 'IN' AND deviceType = 'mobile'"), ("US", "clientCountryCode = 'US'"), ("Everyone", "1 = 1")):
    print(who)
    for name, col in (("first byte", "timeToFirstByteUs"), ("first paint", "firstContentfulPaintUs"), ("main content painted", "largestContentfulPaintUs"), ("tap to response", "interactionToNextPaintUs")):
        (n0, a), (n1, b) = vital(col, where, BEFORE), vital(col, where, AFTER)
        f = lambda v, n: f"{v[0]} / {v[1]} / {v[2]} ({n})" if v else "no data"
        change = f"  typical {'%+d' % (b[0] - a[0])} ms, slowest quarter {'%+d' % (b[1] - a[1])} ms" if a and b else ""
        print(f"  {name:22} before {f(a, n0):30} after {f(b, n1):30}{change}")
    print()
for label, win in (("before", BEFORE), ("after", AFTER)):
    d = q(f"SELECT COUNT(*) AS n FROM events.rumPageloadEvents WHERE {W} AND refererHost != 'pixelchennai.com'", win)
    print(f"arrivals recorded {label}: {d[0]['n'] if d else '?'}")
print("\nwhat the main painted element is, after (India):")
for r in q(f"SELECT largestContentfulPaintElement AS element, COUNT(*) AS n FROM events.rumWebvitalsEvents WHERE {W} AND clientCountryCode = 'IN' AND largestContentfulPaintUs > 0 AND largestContentfulPaintUs < 4000000000 GROUP BY element ORDER BY n DESC LIMIT 5", AFTER):
    print(f"  {r['n']:>6}  {r['element'][-90:]}")
