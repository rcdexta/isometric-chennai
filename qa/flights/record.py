"""Record the air traffic around Chennai airport (MAA) for a day, to design and test the flights layer on real motion.

Every 5 s: adsb.fi's open data (every aircraft within 40 nm of the airport, whole records, as the feed gives them).
Every 3 min: adsb.lol for the same circle, to compare coverage. Every 10 min: the airport's weather report (METAR).
Lines go to data/flights/<UTC date>/{adsbfi,adsblol,metar}.jsonl as {"t": unix ms, "d": the answer}; errors to record.log.
adsb.fi asks for at most one request a second and for personal, non-commercial use: this is a private test recording.
usage (repo root): nohup python3 qa/flights/record.py [HOURS] > /dev/null 2>&1 &     (default 24 hours; pid in data/flights/record.pid)
"""
import json, os, sys, time, urllib.request
from datetime import datetime, timezone

LAT, LON, NM = 12.99, 80.17, 40
SRC = {
    "adsbfi": (5, f"https://opendata.adsb.fi/api/v2/lat/{LAT}/lon/{LON}/dist/{NM}"),
    "adsblol": (180, f"https://api.adsb.lol/v2/point/{LAT}/{LON}/{NM}"),
    "metar": (600, "https://aviationweather.gov/api/data/metar?ids=VOMM&format=json"),
}
UA = {"User-Agent": "pixel-map-research/0.1"}
ROOT = "data/flights"


def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=15) as r:
        return json.loads(r.read())


def main(hours):
    os.makedirs(ROOT, exist_ok=True)
    open(f"{ROOT}/record.pid", "w").write(str(os.getpid()))
    end, due = time.time() + hours * 3600, {k: 0.0 for k in SRC}
    log = open(f"{ROOT}/record.log", "a", buffering=1)
    log.write(f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S}Z start, {hours} h\n")
    while time.time() < end:
        now = time.time()
        for name, (every, url) in SRC.items():
            if now < due[name]: continue
            due[name] = now + every
            day = datetime.now(timezone.utc).strftime("%Y-%m-%d"); os.makedirs(f"{ROOT}/{day}", exist_ok=True)
            try:
                d = fetch(url)
                with open(f"{ROOT}/{day}/{name}.jsonl", "a") as f: f.write(json.dumps({"t": int(now * 1000), "d": d}, separators=(",", ":")) + "\n")
            except Exception as e:
                log.write(f"{datetime.now(timezone.utc):%H:%M:%S}Z {name}: {e!r}"[:300] + "\n")
        time.sleep(max(0.2, min(due.values()) - time.time()))
    log.write(f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S}Z done\n")


if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 24)
