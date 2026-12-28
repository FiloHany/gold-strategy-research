"""
Phase 3 capital table: for each candidate, from the real distribution of its stop distances, the
minimum balance at which >= 95% of its trades are takeable (lot >= 0.01 after rounding DOWN) at
0.25 / 0.5 / 1% risk.

Stops are measured as a fraction of the entry price and re-expressed at today's price level: the
cost model's reference price ($4,009, the 2026 fills). No holdout bar is read. Gold's swings scale
with its price, so a 2010 stop of 120 pips at $1,200 is a 400-pip stop at $4,009. Sensitivity at
$3,000 and $5,000; the 2021-24 validation years alone as a second sample.

Gold is about twice as volatile now as on average in 2008-24 (relative to its price): the Phase 1
cost table measured a median H4 ATR(14) of 401 pips over the last 12 months (config.RECENT_H4_ATR_PIPS),
so a 2 x ATR stop is ~800 pips today against ~414 for the 2008-24 median re-priced. The row
"volatility now" scales the whole 2008-24 stop distribution so that its median is 2 x that ATR.
That is the row to plan money with.

A trade with a stop of S pips is takeable at balance B and risk r% if
    floor(B x r% / (S x $10 per lot) / 0.01) >= 1,  i.e.  B >= S x $0.10 / r%
Because lots are rounded down, a small account also risks LESS than r% on most trades; the table
shows how much of the target the average trade really uses, and from which balance that is >= 90%.

    python -B capital_table.py     -> results/capital_table.md, results/capital_table.csv
"""
from __future__ import annotations

import csv
import math

import numpy as np

import config
import data
from candidates import CANDIDATES, cost_model, trades
from risk import RISK_LEVELS, SymbolSpec, lot_size, metaquotes_spec

OUT = config.RESULTS
TAKEABLE = 0.95
PRICES = (None, 3000.0, 5000.0)          # None = the cost model's reference price


def _ceil100(x: float) -> int:
    return int(math.ceil(x / 100.0) * 100)


def risk_used(balance: float, risk_pct: float, sl_pips: np.ndarray, spec: SymbolSpec) -> np.ndarray:
    """Per trade: money really at risk after rounding the lot down, as a fraction of the target (0 = skipped)."""
    target = balance * risk_pct / 100.0
    raw = target / (sl_pips * spec.pip_value_per_lot)
    lots = np.floor(raw / spec.volume_step + 1e-9) * spec.volume_step
    lots[lots < spec.volume_min - 1e-12] = 0.0
    return lots * sl_pips * spec.pip_value_per_lot / target


def rows_for(sl_pips: np.ndarray, risk_pct: float, spec: SymbolSpec) -> dict:
    need = np.sort(sl_pips * spec.pip_value_per_lot * spec.volume_min / (risk_pct / 100.0))   # balance per trade
    k = int(math.ceil(TAKEABLE * len(need)))
    b95 = _ceil100(need[k - 1])
    takeable = float(np.mean([lot_size(b95, risk_pct, s, spec) > 0 for s in sl_pips]))
    grid = np.arange(b95, 60 * b95 + 100, 100.0)
    use = np.array([risk_used(b, risk_pct, sl_pips, spec).mean() for b in grid])
    b90 = int(grid[np.argmax(use >= 0.90)]) if (use >= 0.90).any() else None
    return {"risk_pct": risk_pct, "balance_95": b95, "takeable_pct": round(100 * takeable, 1),
            "risk_used_pct_at_b95": round(100 * float(use[0]), 1), "balance_90use": b90,
            "balance_50": _ceil100(float(np.median(need))), "balance_100": _ceil100(float(need[-1])),
            "sl_pips_median": round(float(np.median(sl_pips)), 1),
            "sl_pips_p95": round(float(np.percentile(sl_pips, 95)), 1), "sl_pips_max": round(float(sl_pips.max()), 1)}


def build() -> tuple[list[dict], dict]:
    spec = metaquotes_spec()
    ref = cost_model().ref_price
    rows, info = [], {}
    for key, c in CANDIDATES.items():
        tr = trades(key, "stressed")                      # stop distances do not depend on the cost level
        frac = np.array([t["sl_pips"] * config.PIP / t["entry"] for t in tr])
        hist = np.array([t["sl_pips"] for t in tr])
        val = np.array([t["entry_tu"] >= data.VAL_UTC for t in tr])
        info[key] = {"trades": len(tr), "hist_sl_pips_median": round(float(np.median(hist)), 1),
                     "sl_pct_median_devval": round(100 * float(np.median(frac)), 3),
                     "sl_pct_median_val": round(100 * float(np.median(frac[val])), 3), "val_trades": int(val.sum())}
        now_k = 2 * config.RECENT_H4_ATR_PIPS / float(np.median(frac * ref / config.PIP))
        info[key]["now_factor"] = round(now_k, 2)
        for sample, m in (("volatility now", np.ones(len(tr), bool)), ("dev+val", np.ones(len(tr), bool)), ("validation", val)):
            for price in PRICES:
                p = ref if price is None else price
                sl_today = frac[m] * p / config.PIP * (now_k if sample == "volatility now" else 1.0)
                for r in RISK_LEVELS:
                    if price is not None and (sample != "volatility now" or r != 0.5):
                        continue                              # sensitivity rows: 0.5% on dev+val only
                    rows.append({"candidate": key, "combo": c["combo"], "sample": sample, "price": round(p, 2),
                                 "trades": int(m.sum()), **rows_for(sl_today, r, spec)})
    return rows, info


def write(rows: list[dict], info: dict) -> str:
    with open(OUT / "capital_table.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    ref = cost_model().ref_price
    L = ["# Capital table (Phase 3)", "",
         "Neither candidate passed the Phase 2 screen: this table is for planning only.", "",
         f"Stops re-expressed at today's price level (${ref:,.0f}, the cost model's reference). "
         "Lot step and minimum 0.01, $10 per pip per lot (MetaQuotes-Demo XAUUSD spec; recheck on the "
         "JustMarkets XAUUSD.m spec before Phase 6). Balances rounded up to $100.", ""]
    for key, c in CANDIDATES.items():
        i = info[key]
        L += [f"## {key}: {c['combo']}", "",
              f"{i['trades']} dev+val trades. Stop = 2 x ATR(14, H4): median {i['sl_pct_median_devval']}% of price "
              f"over 2008-24, {i['sl_pct_median_val']}% in 2021-24 ({i['val_trades']} trades). "
              f"Median stop in the pips of its own time: {i['hist_sl_pips_median']}. "
              f"\"Volatility now\" = the 2008-24 stops x {i['now_factor']} (median = 2 x {config.RECENT_H4_ATR_PIPS} pips, "
              "the last 12 months' H4 ATR from the Phase 1 cost table).", "",
              "| sample | risk | 95% takeable from | trades takeable there | risk really used there | avg risk used >= 90% from | half takeable from | every trade from | stop pips median / p95 / max |",
              "|---|---|---|---|---|---|---|---|---|"]
        for r in rows:
            if r["candidate"] != key or abs(r["price"] - ref) > 0.01:
                continue
            L.append(f"| {r['sample']} | {r['risk_pct']}% | **${r['balance_95']:,}** | {r['takeable_pct']}% | "
                     f"{r['risk_used_pct_at_b95']}% | " + (f"${r['balance_90use']:,}" if r['balance_90use'] else "-") +
                     f" | ${r['balance_50']:,} | ${r['balance_100']:,} | {r['sl_pips_median']:.0f} / {r['sl_pips_p95']:.0f} / {r['sl_pips_max']:.0f} |")
        sens = [r for r in rows if r["candidate"] == key and abs(r["price"] - ref) > 0.01]
        L += ["", "Price sensitivity (0.5% risk, volatility now): " +
              ", ".join(f"gold at ${r['price']:,.0f} -> ${r['balance_95']:,}" for r in sens), ""]
    L += ["Margin is not the limit at these sizes: 0.01 lot is 1 oz (about $4,000 notional), "
          "about $40 of margin at 1:100.", ""]
    md = "\n".join(L)
    (OUT / "capital_table.md").write_text(md, encoding="utf-8")
    return md


def main() -> None:
    rows, info = build()
    print(write(rows, info))


if __name__ == "__main__":
    main()
