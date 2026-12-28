"""
Data coverage report for data/bars_*.npz (pulled by fetch_data.py).

  - bars per year vs the expected count (gold: 23 h a day, Mon-Fri), weekend bars
  - gaps inside the trading week (M1: missing minutes outside the daily break)
  - server clock check (see timeutil.py: EET with EU daylight dates; CET before end-May 2011)
  - bad bars: high < max(open, close), low > min(open, close), zero range, price spikes
  - M1 rebuilt into H1/H4/D1 vs the terminal's own bars
  - the development / validation / holdout cut dates (70/15/15 of calendar time from 2008-01-01)
  - an objective regime map per calendar quarter, fixed here before any strategy is run

    python -B coverage.py         -> results/coverage.md, results/coverage.json, results/regimes.csv
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone

import numpy as np

import config
from timeutil import server_to_utc

UTC = timezone.utc
TF_SEC = {"M1": 60, "M5": 300, "M15": 900, "H1": 3600, "H4": 14400, "D1": 86400}


def load(tf: str) -> dict[str, np.ndarray]:
    z = np.load(config.DATA / f"bars_{tf}.npz")
    return {k: z[k] for k in z.files}


def dt(s) -> datetime:
    return datetime.fromtimestamp(int(s), UTC)


def year_of(t: np.ndarray) -> np.ndarray:
    return (t // 86400 * 86400).astype("datetime64[s]").astype("datetime64[Y]").astype(int) + 1970


def bad_bars(b: dict) -> dict:
    o, h, l, c = b["open"], b["high"], b["low"], b["close"]
    hl = (h < np.maximum(o, c) - 1e-9) | (l > np.minimum(o, c) + 1e-9)
    zero = h == l
    r = np.abs(np.diff(np.log(c)))
    med = np.median(r[r > 0]) if (r > 0).any() else 0
    spikes = int((r > 40 * med).sum()) if med else 0
    return {"high_low_inconsistent": int(hl.sum()), "zero_range": int(zero.sum()), "spikes_gt_40x_median_move": spikes}


def m1_report(b: dict) -> dict:
    t = b["time"].astype(np.int64)
    wd = ((t // 86400) + 3) % 7                       # 0 = Monday (1970-01-01 was a Thursday)
    minute_of_day = (t % 86400) // 60
    yrs = year_of(t)
    per_year = {}
    for y in np.unique(yrs):
        sel = yrs == y
        tt = t[sel]
        days = np.unique(tt // 86400)
        trading_days = int(len(days))
        expected = trading_days * 23 * 60                 # 23 trading hours per server day
        # gaps inside a session: consecutive bars on the same server day more than 1 min apart,
        # excluding the daily break (00:00-01:00 server)
        d = np.diff(tt)
        same_day = (tt[1:] // 86400) == (tt[:-1] // 86400)
        gap = same_day & (d > 60)
        miss = int(((d[gap] // 60) - 1).sum())
        big = int((same_day & (d > 15 * 60)).sum())
        per_year[int(y)] = {"bars": int(sel.sum()), "trading_days": trading_days, "expected_bars": expected,
                            "coverage_pct": round(100 * sel.sum() / expected, 1) if expected else None,
                            "missing_minutes_in_session": miss, "gaps_over_15min": big}
    # daily break: share of server days whose 00:00-00:59 minutes are empty, by year and season
    brk = {}
    for y in np.unique(yrs):
        sel = yrs == y
        mod = minute_of_day[sel]
        month = (t[sel] // 86400).astype("datetime64[D]").astype("datetime64[M]").astype(int) % 12 + 1
        for season, months in (("Jan-Feb", (1, 2)), ("Jul-Aug", (7, 8))):
            s = np.isin(month, months)
            if s.sum() == 0:
                continue
            hours = Counter((mod[s] // 60).tolist())
            total = sum(hours.values())
            brk[f"{int(y)} {season}"] = {"bars_in_server_hour_00": hours.get(0, 0),
                                         "bars_in_server_hour_23": hours.get(23, 0),
                                         "share_hour00": round(hours.get(0, 0) / total, 4)}
    # week open: first bar after each weekend gap
    wk = np.flatnonzero(np.diff(t) > 36 * 3600) + 1
    open_hm = Counter(((t[wk] % 86400) // 60).tolist())
    return {"per_year": per_year, "weekend_bars": int(np.isin(wd, (5, 6)).sum()),
            "daily_break_check": brk,
            "week_open_server_time": {f"{k // 60:02d}:{k % 60:02d}": v for k, v in open_hm.most_common(5)}}


def rebuild(m1: dict, sec: int) -> dict:
    t = m1["time"].astype(np.int64)
    key = t // sec * sec
    uk, idx = np.unique(key, return_index=True)
    last = np.r_[idx[1:] - 1, len(t) - 1]
    return {"time": uk, "open": m1["open"][idx], "close": m1["close"][last],
            "high": np.maximum.reduceat(m1["high"], idx), "low": np.minimum.reduceat(m1["low"], idx)}


def compare(native: dict, built: dict, start: int, sec: int, m1_first: int) -> dict:
    # the first bucket is partial when M1 starts mid-bar: compare only buckets M1 fully covers
    start = max(start, -(-m1_first // sec) * sec)
    a = native["time"] >= start
    built = {k: v[built["time"] >= start] for k, v in built.items()}
    nt = native["time"][a]
    common, ia, ib = np.intersect1d(nt, built["time"], return_indices=True)
    out = {"native_bars": int(len(nt)), "rebuilt_bars": int((built["time"] >= start).sum()), "common": int(len(common))}
    for f in ("open", "high", "low", "close"):
        d = np.abs(native[f][a][ia] - built[f][ib])
        out[f"{f}_identical_pct"] = round(100 * float((d < 1e-6).mean()), 2) if len(d) else None
        out[f"{f}_max_abs_diff"] = round(float(d.max()), 3) if len(d) else None
    return out


def gaps(b: dict, sec: int) -> dict:
    """Holes inside the trading week: consecutive bars more than one bar apart, not counting the
    daily break (server 23:00-01:00) or weekends/holidays (gaps of 20 h or more)."""
    t = b["time"].astype(np.int64)
    d = np.diff(t)
    hole = (d > sec) & (d < 20 * 3600)
    nxt = t[1:]
    # the daily break: last bar 22:00-23:59, next bar on the following server day by 01:30
    # (the first M5/M1 bar of the day is often 01:05 / 01:01, not 01:00)
    brk = ((t[:-1] % 86400) >= 22 * 3600) & ((nxt % 86400) <= 5400) & ((nxt // 86400) == (t[:-1] // 86400) + 1)
    hole &= ~brk
    missing = (d[hole] // sec) - 1
    miss_at = np.zeros(len(t))
    miss_at[1:][hole] = missing
    yr = year_of(t)
    per_year = {int(y): round(100 * float(miss_at[yr == y].sum()) / ((yr == y).sum() + float(miss_at[yr == y].sum())), 2)
                for y in np.unique(yr)}
    big = np.argsort(d * hole)[::-1][:5]
    return {"holes": int(hole.sum()), "missing_bars": int(missing.sum()),
            "missing_pct": round(100 * float(missing.sum()) / (len(t) + float(missing.sum())), 3),
            "largest": [[dt(t[i]).strftime("%Y-%m-%d %H:%M"), round(float(d[i]) / 3600, 2)] for i in big if hole[i]],
            "per_year_pct": per_year}


def session_check(h1: dict) -> dict:
    """Server clock check. MetaQuotes-Demo has no bars at server 00:00-01:00 (session template). With the
    EET clock of timeutil.py the CME break (17-18 New York) is server 00:00 in most weeks and server 23:00
    in the weeks where US and EU daylight time differ, so hour 23 empties and hour 00 trades there."""
    t = h1["time"].astype(np.int64)
    hod = (t % 86400) // 3600
    yr = year_of(t)
    mon = t.astype("datetime64[s]").astype("datetime64[M]").astype(int) % 12 + 1
    out = {}
    for y in np.unique(yr):
        row = {}
        for season, mm in (("Jan-Feb", (1, 2)), ("Jul-Aug", (7, 8))):
            s = (yr == y) & np.isin(mon, mm)
            if s.any():
                row[season] = {"days": int(len(np.unique(t[s] // 86400))), "bars_hour00": int((hod[s] == 0).sum()),
                               "bars_hour23": int((hod[s] == 23).sum()), "bars_hour01": int((hod[s] == 1).sum())}
        out[int(y)] = row
    days23 = np.unique(t[hod == 23] // 86400)
    return {"by_year": out, "last_day_with_server_hour23": str(np.datetime64(int(days23[-1]), "D")) if len(days23) else None}


def splits(t_first: int, t_last: int) -> dict:
    span = t_last - t_first
    a = t_first + int(span * config.SPLIT["development"])
    b = a + int(span * config.SPLIT["validation"])
    f = lambda s: dt(s).strftime("%Y-%m-%d")
    return {"development": [f(t_first), f(a)], "validation": [f(a), f(b)], "holdout": [f(b), f(t_last)]}


def regimes(d1: dict, start: int) -> list[dict]:
    """Per calendar quarter: z = ln(P_end/P_start) / (daily stdev * sqrt(days)).
    trend_up if z > 1, trend_down if z < -1, else range; plus Kaufman efficiency ratio."""
    sel = d1["time"] >= start
    t, c = d1["time"][sel].astype(np.int64), d1["close"][sel]
    q = [(dt(x).year, (dt(x).month - 1) // 3 + 1) for x in t]
    out = []
    for key in sorted(set(q)):
        idx = [i for i, k in enumerate(q) if k == key]
        if len(idx) < 20:
            continue
        i0 = idx[0] - 1 if idx[0] > 0 else idx[0]
        px = c[i0:idx[-1] + 1]
        r = np.diff(np.log(px))
        z = float(np.log(px[-1] / px[0]) / (r.std(ddof=1) * np.sqrt(len(r))))
        er = float(abs(px[-1] - px[0]) / np.abs(np.diff(px)).sum())
        reg = "trend_up" if z > 1 else ("trend_down" if z < -1 else "range")
        out.append({"quarter": f"{key[0]}Q{key[1]}", "start_px": round(float(px[0]), 2), "end_px": round(float(px[-1]), 2),
                    "ret_pct": round(100 * (px[-1] / px[0] - 1), 1), "z": round(z, 2), "efficiency": round(er, 3),
                    "regime": reg})
    return out


TARGET_YEARS = {"M5": 1.5, "M15": 1.5, "H1": 5, "H4": 5, "D1": 5}


def write_md(rep: dict) -> None:
    pf = rep["pulled_files"]
    spec = json.loads((config.DATA / "specs_MetaQuotes-Demo_XAUUSD.json").read_text())
    L = [f"# Data coverage (MetaQuotes-Demo XAUUSD via C:\\MT5_v2, MaxBars {spec['terminal']['maxbars']:,})", "",
         "| TF | bars | first bar (UTC) | last bar (UTC) | years | target | met | in-week holes (missing %) | bad H/L | zero-range |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for tf, v in pf.items():
        yrs = (datetime.fromisoformat(v["last_utc"]) - datetime.fromisoformat(v["first_utc"])).days / 365.25
        tgt = TARGET_YEARS.get(tf)
        L.append(f"| {tf} | {v['bars']:,} | {v['first_utc'][:16]} | {v['last_utc'][:16]} | {yrs:.1f} | "
                 f"{f'>= {tgt} y' if tgt else '-'} | {('yes' if yrs >= tgt else 'NO') if tgt else '-'} | "
                 f"{v['gaps']['holes']} ({v['gaps']['missing_pct']}%) | {v['bad_bars']['high_low_inconsistent']} | "
                 f"{v['bad_bars']['zero_range']} |")
    if "splits" in rep:
        s = rep["splits"]
        L += ["", "## Splits (calendar time from 2008-01-01)",
              f"- development {s['development'][0]} -> {s['development'][1]}",
              f"- validation {s['validation'][0]} -> {s['validation'][1]}",
              f"- holdout {s['holdout'][0]} -> {s['holdout'][1]} (run once)"]
    if "regime_counts" in rep:
        L += ["", f"## Regimes per quarter (D1, from 2008): {rep['regime_counts']} - results/regimes.csv"]
    if "m1_vs_native" in rep:
        L += ["", "## M1 rebuilt vs the terminal's own bars (full buckets only)"]
        for tf, v in rep["m1_vs_native"].items():
            L.append(f"- {tf}: {v['common']} bars, OHLC identical {v['open_identical_pct']}/{v['high_identical_pct']}/"
                     f"{v['low_identical_pct']}/{v['close_identical_pct']}%")
    if "session_check_H1" in rep:
        L += ["", "## Server clock", "EET (UTC+2/+3) on EU daylight dates since end-May 2011, CET before (timeutil.py). "
              f"Last day with a server-23h bar: {rep['session_check_H1']['last_day_with_server_hour23']} "
              "(since then MetaQuotes-Demo closes gold at server 23:00)."]
    L += ["", "## Missing bars inside the trading week, % per year (M1 / M5 / M15 / H1)"]
    for y in sorted({y for v in pf.values() for y in v["gaps_per_year"]}):
        L.append(f"- {y}: " + " / ".join(str(pf[tf]["gaps_per_year"].get(y, "-")) for tf in ("M1", "M5", "M15", "H1") if tf in pf))
    (config.RESULTS / "coverage.md").write_text("\n".join(L), encoding="utf-8")


def main() -> None:
    rep: dict = {"pulled_files": {}}
    bars = {}
    for tf in config.TIMEFRAMES:
        p = config.DATA / f"bars_{tf}.npz"
        if not p.exists():
            continue
        b = load(tf)
        bars[tf] = b
        t = b["time"].astype(np.int64)
        yrs = year_of(t)
        rep["pulled_files"][tf] = {
            "bars": int(len(t)), "first_server": dt(t[0]).isoformat(), "last_server": dt(t[-1]).isoformat(),
            "first_utc": dt(server_to_utc(t[0])).isoformat(), "last_utc": dt(server_to_utc(t[-1])).isoformat(),
            "bars_per_year": {int(y): int((yrs == y).sum()) for y in np.unique(yrs)},
            "bad_bars": bad_bars(b),
            "gaps": (g := gaps(b, TF_SEC[tf])),
            "gaps_per_year": g.pop("per_year_pct"),
            "spread_points": {int(y): {"median": float(np.median(b["spread"][yrs == y])),
                                       "zero_pct": round(100 * float((b["spread"][yrs == y] == 0).mean()), 1)}
                              for y in np.unique(yrs)},
        }
    if "H1" in bars:
        rep["session_check_H1"] = session_check(bars["H1"])
    if "M1" in bars:
        rep["m1"] = m1_report(bars["M1"])
        start = int(datetime.strptime(config.BACKTEST_FROM, "%Y-%m-%d").replace(tzinfo=UTC).timestamp())
        rep["m1_vs_native"] = {}
        for tf in ("H1", "H4", "D1"):
            if tf in bars:
                rep["m1_vs_native"][tf] = compare(bars[tf], rebuild(bars["M1"], TF_SEC[tf]), start, TF_SEC[tf], int(bars["M1"]["time"][0]))
    if "D1" in bars:
        start = int(datetime.strptime(config.BACKTEST_FROM, "%Y-%m-%d").replace(tzinfo=UTC).timestamp())
        t = bars["D1"]["time"].astype(np.int64)
        rep["splits"] = splits(int(t[t >= start][0]), int(t[-1]))
        rg = regimes(bars["D1"], start)
        rep["regime_counts"] = dict(Counter(r["regime"] for r in rg))
        with open(config.RESULTS / "regimes.csv", "w", encoding="utf-8") as f:
            f.write(",".join(rg[0]) + "\n")
            for r in rg:
                f.write(",".join(str(v) for v in r.values()) + "\n")
    config.RESULTS.mkdir(exist_ok=True)
    (config.RESULTS / "coverage.json").write_text(json.dumps(rep, indent=2, default=str))
    write_md(rep)
    print(json.dumps({k: v for k, v in rep.items() if k != "pulled_files"}, indent=1, default=str)[:6000])
    for tf, v in rep["pulled_files"].items():
        print(tf, v["bars"], v["first_server"], "->", v["last_server"], v["bad_bars"])


if __name__ == "__main__":
    main()
