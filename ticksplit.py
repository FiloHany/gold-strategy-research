"""
Split the real market-fill cost with tick data (MetaQuotes-Demo, same feed as the fills).

  BUY : fill - signal_bid = drift (bid at fill - signal bid)
                          + quoted spread at the fill moment (ask - bid)
                          + fill vs quote (fill - ask at the fill moment)
  SELL: signal_bid - fill = drift (signal bid - bid at fill) + (bid at fill - fill)
The PC clock that stamps the MT5 logs is aligned to the server's tick clock first: each fill
price is matched to the tick it traded at (ask for buys, bid for sells) within +-5 s.

Also: quoted spread by UTC hour x weekday from per-minute tick statistics, whole minute and
seconds 0-2 (when bar-close orders fire).

    python -B ticksplit.py      -> results/entry_split.json, results/spread_hour_weekday.csv
"""
from __future__ import annotations

import csv
import json
import statistics as st

import numpy as np

import config
from costs import parse_utc, read_fills
from timeutil import server_to_utc, utc_to_server

PIP_PTS = config.PIP / config.POINT          # 10 points per pip


def make_windows(path=config.DATA / "tick_windows.npy") -> np.ndarray:
    """Server-epoch ms windows for the raw-tick pull: each demo market fill since 2026-01-26 from
    90 s before the request to 10 s after the fill, and each market exit the same way; merged.
    Uses timeutil's server clock (the Dec 18 windows used New York + 7 h and missed the
    US/EU daylight mismatch weeks)."""
    w = []
    for r in read_fills():
        if r["kind"] != "demo" or r["fill_utc"] < "2026-01-26":
            continue
        pairs = [(r["req_utc"] or r["fill_utc"], r["fill_utc"])]
        if r["exit_how"] == "request" and r["exit_utc"]:
            pairs.append((r["exit_req_utc"] or r["exit_utc"], r["exit_utc"]))
        for a, b in pairs:
            a, b = parse_utc(a.replace("T", " ")), parse_utc(b.replace("T", " "))
            w.append((int(utc_to_server(int(a))) * 1000 - 90_000, int(utc_to_server(int(b))) * 1000 + 11_000))
    w.sort()
    merged = []
    for a, b in w:
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    arr = np.array(merged, dtype=np.int64)
    np.save(path, arr)
    return arr


def load_ticks():
    z = np.load(config.DATA / "ticks_near_fills.npz")
    o = np.argsort(z["msc"], kind="stable")
    return z["msc"][o], z["bid"][o], z["ask"][o]


def quote_at(msc, bid, ask, t_ms):
    i = np.searchsorted(msc, t_ms, side="right") - 1
    return (int(bid[i]), int(ask[i]), int(t_ms - msc[i])) if i >= 0 else (None, None, None)


def clock_offset_ms(fills, msc, bid, ask) -> tuple[int, int]:
    """Median (tick time - log time) over fills whose price matches a tick within +-5 s."""
    offs = []
    for r in fills:
        t_ms = int(utc_to_server(int(parse_utc(r["fill_utc"])))) * 1000 + int(round(parse_utc(r["fill_utc"]) % 1 * 1000))
        px = int(round(float(r["entry"]) / config.POINT))
        i, j = np.searchsorted(msc, t_ms - 5000), np.searchsorted(msc, t_ms + 5000)
        side = ask if r["side"] == "buy" else bid
        hit = np.flatnonzero(side[i:j] == px)
        if len(hit):
            k = i + hit[np.argmin(np.abs(msc[i + hit] - t_ms))]
            offs.append(int(msc[k] - t_ms))
    return (int(np.median(offs)) if offs else 0), len(offs)


def main() -> None:
    msc, bid, ask = load_ticks()
    fills = [r for r in read_fills() if r["kind"] == "demo" and r["entry_kind"] == "market" and r["fill_utc"] >= "2026-01-26"]
    off, n_matched = clock_offset_ms(fills, msc, bid, ask)
    rows = []
    for r in fills:
        f = parse_utc(r["fill_utc"])
        t_ms = int(utc_to_server(int(f))) * 1000 + int(round(f % 1 * 1000)) + off
        b, a, age = quote_at(msc, bid, ask, t_ms)
        if b is None or age > 5000:
            continue
        px = int(round(float(r["entry"]) / config.POINT))
        sig = float(r["signal_price"]) if r["signal_price"] else None
        row = {"side": r["side"], "hour_utc": int(r["fill_utc"][11:13]), "system": r["system"],
               "spread_at_fill": (a - b) / PIP_PTS, "quote_age_ms": age}
        if r["side"] == "buy":
            row["fill_vs_quote"] = (px - a) / PIP_PTS
            if sig:
                s = int(round(sig / config.POINT))
                row["drift"] = (b - s) / PIP_PTS
                row["total"] = (px - s) / PIP_PTS
        else:
            row["fill_vs_quote"] = (b - px) / PIP_PTS
            if sig:
                s = int(round(sig / config.POINT))
                row["drift"] = (s - b) / PIP_PTS
                row["total"] = (s - px) / PIP_PTS
        rows.append(row)

    def stats(xs):
        xs = [x for x in xs if x is not None]
        return {"n": len(xs), "median": round(st.median(xs), 2), "mean": round(st.mean(xs), 2)} if xs else {"n": 0}

    out = {"clock_offset_ms": off, "fills_matched_for_offset": n_matched, "fills_with_quote": len(rows)}
    for side in ("buy", "sell"):
        rs = [x for x in rows if x["side"] == side]
        sg = [x for x in rs if "total" in x]
        out[side] = {"all_fills": {"spread_at_fill": stats([x["spread_at_fill"] for x in rs]),
                                   "fill_vs_quote": stats([x["fill_vs_quote"] for x in rs])},
                     "with_signal_price": {"total": stats([x["total"] for x in sg]), "drift": stats([x["drift"] for x in sg]),
                                           "spread_at_fill": stats([x["spread_at_fill"] for x in sg]),
                                           "fill_vs_quote": stats([x["fill_vs_quote"] for x in sg])}}
    by_h = {}
    for h in range(24):
        xs = [x["spread_at_fill"] for x in rows if x["hour_utc"] == h]
        by_h[h] = stats(xs)
    out["spread_at_fill_by_hour"] = by_h
    # drift (adverse = +) for both sides together: 13-14 UTC (US data releases in winter) vs the rest
    sg = [x for x in rows if "drift" in x]
    for name, hs in (("13-14 UTC", (13, 14)), ("other hours", tuple(h for h in range(24) if h not in (13, 14)))):
        d = [x["drift"] for x in sg if x["hour_utc"] in hs]
        out[f"drift_both_sides_{name}"] = {**stats(d), "p90": round(float(np.percentile(d, 90)), 1) if d else None,
                                           "by_side": {s: stats([x["drift"] for x in sg if x["hour_utc"] in hs and x["side"] == s])
                                                       for s in ("buy", "sell")}}
    out["excluded_note"] = (f"{len(fills) - len(rows)} of {len(fills)} demo market fills since 2026-01-26 had no tick "
                            "within 5 s of the fill and are left out")

    # quoted spread by UTC hour x weekday (per-minute tick stats)
    z = np.load(config.DATA / "spread_minutes.npz")
    utc = server_to_utc(z["minute"].astype(np.int64))
    hour = (utc % 86400) // 3600
    wd = ((utc // 86400) + 3) % 7
    mean, early, ne = z["mean"] / PIP_PTS, z["mean_early"] / PIP_PTS, z["n_early"]
    lines = ["weekday,hour_utc,minutes,median_spread_pips,mean_spread_pips,median_spread_sec0_2_pips"]
    for d in range(5):
        for h in range(24):
            m = (wd == d) & (hour == h)
            e = m & (ne > 0)
            if m.sum():
                lines.append(f"{d},{h},{int(m.sum())},{np.median(mean[m]):.2f},{np.mean(mean[m]):.2f},"
                             f"{(np.median(early[e]) if e.sum() else float('nan')):.2f}")
    (config.RESULTS / "spread_hour_weekday.csv").write_text("\n".join(lines))
    out["quoted_spread_overall"] = {"median_pips": round(float(np.median(mean)), 2), "mean_pips": round(float(np.mean(mean)), 2),
                                    "median_sec0_2_pips": round(float(np.median(early[ne > 0])), 2),
                                    "minutes": int(len(mean)), "first_day_utc": str(np.datetime64(int(utc.min()), 's')),
                                    "last_day_utc": str(np.datetime64(int(utc.max()), 's'))}
    (config.RESULTS / "entry_split.json").write_text(json.dumps(out, indent=2))
    print(json.dumps({k: v for k, v in out.items() if k != "spread_at_fill_by_hour"}, indent=1))


if __name__ == "__main__":
    main()
