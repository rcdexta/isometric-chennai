"""The weather over a recorded day, for the flights replay: the airport's own half-hourly reports (METAR, station VOMM, Chennai
International) from aviationweather.gov, which keeps only the last few days, so run this soon after the day is recorded.
Writes out/flights/weather_DAY.json: {'src', 'obs': [[unix s, temperature C, dew point C, wind from (deg true, None when it
varies), wind kt, gust kt or None, visibility m, weather codes ('' or e.g. 'HZ', 'BR', '-RA', '+TSRA'), cloud in eighths of
the sky, the report as sent]]}, oldest first, from the last report before the replay starts to its end.
usage (repo root): python3 qa/flights/weather.py [DAY=2026-12-08]"""
import json, os, re, sys, time, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DAY = sys.argv[1] if len(sys.argv) > 1 else '2026-12-08'
EIGHTHS = {'FEW': 2, 'SCT': 4, 'BKN': 6, 'OVC': 8, 'OVX': 8}

def visibility(r):
    """Metres. The report itself says it in metres (a group of four digits after the wind); the decoded field is in miles."""
    raw = r.get('rawOb', '')
    if 'CAVOK' in raw: return 10000
    m = re.search(r'(?:KT|MPS)(?: \d{3}V\d{3})? (\d{4})\b', raw)
    if m: return min(10000, int(m.group(1)))
    v = r.get('visib')
    return 10000 if v in (None, '') else min(10000, round(float(str(v).rstrip('+')) * 1609.34))

def main():
    rep = json.load(open(f'{ROOT}/out/flights/replay_{DAY}.json'))
    t0, t1 = rep['t0'], rep['t1']
    hours = int((time.time() - t0) / 3600) + 3
    url = f'https://aviationweather.gov/api/data/metar?ids=VOMM&format=json&hours={hours}'
    rows = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'weather-fetch/1.0'}), timeout=40))
    rows = sorted(rows, key=lambda r: r['obsTime'])
    before = [r for r in rows if r['obsTime'] <= t0][-1:]
    keep = before + [r for r in rows if t0 < r['obsTime'] <= t1]
    assert before and len(keep) > 2, f'the reports do not reach back to the start of {DAY}: oldest {rows[0]["reportTime"] if rows else None}'
    obs = [[r['obsTime'], r.get('temp'), r.get('dewp'), r['wdir'] if isinstance(r.get('wdir'), (int, float)) else None, r.get('wspd') or 0, r.get('wgst'),
            visibility(r), r.get('wxString') or '', max([EIGHTHS.get(c.get('cover'), 0) for c in r.get('clouds', [])] or [0]), r.get('rawOb', '')] for r in keep]
    out = f'{ROOT}/out/flights/weather_{DAY}.json'
    json.dump({'src': 'METAR VOMM, aviationweather.gov', 'obs': obs}, open(out, 'w'), separators=(',', ':'))
    print(f'{len(obs)} reports -> {out}')
    for o in obs[::6]: print(' ', time.strftime('%d %H:%M', time.gmtime(o[0] + 19800)), 'IST', o[1:9])

main()
