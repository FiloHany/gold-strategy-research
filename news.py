"""
High-impact US news calendar (FOMC, NFP, CPI), 2008 -> now, from official sources only
(approved 2026-12-18): federalreserve.gov for FOMC, bls.gov for NFP and CPI.

    python -B news.py --fetch-fed               # download the Fed calendar pages -> data/raw_web/fed/
    python -B news.py --bls-dir PATH            # parse BLS archive pages saved by hand (empsit.htm, cpi.htm)
    python -B news.py                           # build data/news_events.csv from whatever is present

FOMC statement time (US Eastern):
  scheduled meetings 2008-2010: 14:15; 2011-2012: 12:30 when the meeting had a press
  conference, else 14:15; 2013 on: 14:00. Conference calls, unscheduled meetings and
  notation votes that produced a statement have no fixed time: they get a whole-day
  window (07:00-18:00 ET) and time_certain=0.
NFP (Employment Situation) and CPI: 08:30 ET on the release date taken from the BLS
archive file name (empsit_MMDDYYYY / cpi_MMDDYYYY): actual dates, shutdown delays included.
Nothing is guessed: a source that is missing leaves its events out, and the report says so.
"""
from __future__ import annotations

import argparse
import csv
import re
import subprocess
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import config

ET = ZoneInfo("America/New_York")
UTC = ZoneInfo("UTC")
RAW = config.DATA / "raw_web"
FED_DIR = RAW / "fed"
BLS_DIR = RAW / "bls"
OUT = config.DATA / "news_events.csv"
UA = "goldcore-research/0.1 (generic client)"
FED_PAGES = {"cal": "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm",
             **{str(y): f"https://www.federalreserve.gov/monetarypolicy/fomchistorical{y}.htm" for y in range(2008, 2021)}}
WINDOW_MIN = 30                       # +-30 min blackout around a timed release

STATEMENT = re.compile(r'href="[^"]*monetary/?(\d{8})[a-z]\.htm"')   # /pressreleases/monetaryYYYYMMDDa.htm or /press/monetary/YYYYMMDDa.htm
HIST_PANEL = re.compile(r'<h5[^>]*>([^<]*(?:Meeting|Conference Call|unscheduled|notation vote)[^<]*)</h5>', re.I)
CUR_BLOCK = re.compile(r'<div class="[^"]*fomc-meeting__month[^"]*"><strong>([^<]+)</strong></div>\s*'
                       r'<div class="[^"]*fomc-meeting__date[^"]*">([^<]+)</div>')
CUR_YEAR = re.compile(r'<h4><a id="\d+">(\d{4}) FOMC Meetings</a></h4>')


def fetch_fed() -> None:
    FED_DIR.mkdir(parents=True, exist_ok=True)
    for key, url in FED_PAGES.items():
        out = FED_DIR / f"fomc_{key}.html"
        r = subprocess.run(["curl", "-s", "-A", UA, "--max-time", "30", "-o", str(out), "-w", "%{http_code}", url],
                           capture_output=True, text=True)
        print(r.stdout, url)
        time.sleep(1)


def _blocks_hist(html: str):
    """(title, block_html) per meeting panel of a historical year page."""
    heads = list(HIST_PANEL.finditer(html))
    for i, m in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(html)
        yield m.group(1).strip(), html[m.end():end]


def _blocks_cur(html: str):
    """(title, block_html) per meeting row of the current calendar page (2021 on)."""
    years = [(m.start(), m.group(1)) for m in CUR_YEAR.finditer(html)]
    rows = list(CUR_BLOCK.finditer(html))
    for i, m in enumerate(rows):
        end = rows[i + 1].start() if i + 1 < len(rows) else len(html)
        year = max((y for pos, y in years if pos < m.start()), default="?")
        yield f"{m.group(1)} {m.group(2)} Meeting - {year}", html[m.end():end]


def fomc_events() -> list[dict]:
    out, seen = [], set()
    for f in sorted(FED_DIR.glob("fomc_*.html")):
        html = f.read_text(encoding="utf-8", errors="ignore")
        blocks = _blocks_cur(html) if f.stem == "fomc_cal" else _blocks_hist(html)
        for title, body in blocks:
            for d in sorted(set(STATEMENT.findall(body))):
                if d in seen:
                    continue
                seen.add(d)
                day = datetime.strptime(d, "%Y%m%d")
                low = title.lower()
                scheduled = "meeting" in low and "unscheduled" not in low
                presser = "pressconf" in body or "presconf" in body
                if scheduled:
                    if day.year <= 2010:
                        hm = (14, 15)
                    elif day.year <= 2012:
                        hm = (12, 30) if presser else (14, 15)
                    else:
                        hm = (14, 0)
                    out.append(_timed("FOMC", day, hm, title, certain=1))
                else:
                    out.append(_whole_day("FOMC (unscheduled)", day, title))
    return out


def _timed(kind: str, day: datetime, hm: tuple[int, int], note: str, certain: int) -> dict:
    t = day.replace(hour=hm[0], minute=hm[1], tzinfo=ET)
    a, b = t - timedelta(minutes=WINDOW_MIN), t + timedelta(minutes=WINDOW_MIN)
    return {"event": kind, "date_et": day.strftime("%Y-%m-%d"), "time_et": f"{hm[0]:02d}:{hm[1]:02d}",
            "release_utc": t.astimezone(UTC).strftime("%Y-%m-%d %H:%M"),
            "window_start_utc": a.astimezone(UTC).strftime("%Y-%m-%d %H:%M"),
            "window_end_utc": b.astimezone(UTC).strftime("%Y-%m-%d %H:%M"), "time_certain": certain, "note": note}


def _whole_day(kind: str, day: datetime, note: str) -> dict:
    a = day.replace(hour=7, tzinfo=ET)
    b = day.replace(hour=18, tzinfo=ET)
    return {"event": kind, "date_et": day.strftime("%Y-%m-%d"), "time_et": "",
            "release_utc": "", "window_start_utc": a.astimezone(UTC).strftime("%Y-%m-%d %H:%M"),
            "window_end_utc": b.astimezone(UTC).strftime("%Y-%m-%d %H:%M"), "time_certain": 0, "note": note}


def bls_events(folder: Path) -> list[dict]:
    out = []
    for stem, kind in (("empsit", "NFP"), ("cpi", "CPI")):
        dates = set()
        for f in folder.glob(f"{stem}*.htm*"):
            dates |= set(re.findall(rf"{stem}_(\d{{8}})\.(?:htm|pdf)", f.read_text(encoding="utf-8", errors="ignore")))
        for d in sorted(dates, key=lambda s: (s[4:], s[:4])):
            day = datetime.strptime(d, "%m%d%Y")
            if day.year >= 2008:
                out.append(_timed(kind, day, (8, 30), f"bls archive {stem}_{d}", certain=1))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fetch-fed", action="store_true")
    ap.add_argument("--bls-dir", type=Path, default=BLS_DIR)
    args = ap.parse_args()
    if args.fetch_fed:
        fetch_fed()
    ev = fomc_events() + (bls_events(args.bls_dir) if args.bls_dir.exists() else [])
    ev.sort(key=lambda e: e["window_start_utc"])
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(ev[0]))
        w.writeheader()
        w.writerows(ev)
    by = {}
    for e in ev:
        by.setdefault(e["event"], []).append(e["date_et"])
    for k, v in by.items():
        print(f"{k:<20} {len(v):>4} events  {min(v)} .. {max(v)}")
    if not any(e["event"] in ("NFP", "CPI") for e in ev):
        print("NFP/CPI: no BLS archive pages found in", args.bls_dir)


if __name__ == "__main__":
    main()
