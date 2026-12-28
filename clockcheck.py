"""
Minute-level check of the server clock (timeutil.py) with M1 bars.

For every NFP and CPI release (08:30 ET, from news_events.csv) take the M1 window of +-3 h around
the minute timeutil predicts, and score each candidate clock shift (-120, -60, 0, +60, +120 min):
  spike score = largest range of the 3 minutes starting at (predicted + shift) / median minute range.
The right clock puts the release spike at shift 0. Per year, the median score per shift is reported;
an hour error in timeutil would make +-60 the best shift.

    python -B clockcheck.py      -> results/clockcheck.csv (per year, per shift)
"""
from __future__ import annotations

import csv
from collections import defaultdict
from datetime import datetime, timezone

import numpy as np

import config
from timeutil import utc_to_server

UTC = timezone.utc
SHIFTS = (-120, -60, 0, 60, 120)


def main() -> None:
    z = np.load(config.DATA / "bars_M1.npz")
    t = z["time"].astype(np.int64)
    rng = z["high"] - z["low"]
    sc: dict[str, dict[int, list[float]]] = defaultdict(lambda: defaultdict(list))
    for e in csv.DictReader(open(config.DATA / "news_events.csv", encoding="utf-8")):
        if e["event"] not in ("NFP", "CPI"):
            continue
        u = int(datetime.fromisoformat(e["release_utc"].replace(" ", "T")).replace(tzinfo=UTC).timestamp())
        s = int(utc_to_server(u)) // 60 * 60
        i0, i1 = np.searchsorted(t, s - 180 * 60), np.searchsorted(t, s + 180 * 60)
        if i1 - i0 < 200:
            continue
        med = float(np.median(rng[i0:i1]))
        if med <= 0:
            continue
        for sh in SHIFTS:
            a, b = np.searchsorted(t, s + sh * 60), np.searchsorted(t, s + (sh + 3) * 60)
            if b > a:
                sc[e["release_utc"][:4]][sh].append(float(rng[a:b].max()) / med)
    rows = []
    for y in sorted(sc):
        r = {"year": y, "releases": len(sc[y][0])}
        r.update({f"shift_{sh:+d}min": round(float(np.median(sc[y][sh])), 1) for sh in SHIFTS})
        r["best_shift_min"] = max(SHIFTS, key=lambda sh: np.median(sc[y][sh]))
        rows.append(r)
        print(r)
    with open(config.RESULTS / "clockcheck.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    bad = [r["year"] for r in rows if r["best_shift_min"] != 0]
    print("clock OK in every year" if not bad else f"clock NOT confirmed in {bad}")


if __name__ == "__main__":
    main()
