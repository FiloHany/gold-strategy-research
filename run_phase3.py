"""
Phase 3: the risk engine on the two S1 H4 candidates (dev+val only; the holdout stays closed).

  1. Capital-agnostic: fractional lots (no rounding, no minimum) at 0.25 / 0.5 / 1% risk,
     with the caps (daily 2%, weekly 4%, 15% drawdown kill) ON and OFF, at base and stressed costs.
  2. Real lots (step and minimum 0.01, rounded down, skip below the minimum) at 0.5% risk, caps ON,
     stressed costs, with every stop re-sized to today's price and volatility (capital_table.py's
     "volatility now"), at a few starting balances: what a real account would have taken and earned.

A refused trade is never opened: the strategy stays flat and the next signal bar is considered
(Engine.run's gate), so refusal counts are per signal bar, not per distinct breakout.

    python -B run_phase3.py     -> results/phase3_summary.md, results/phase3_risk.csv
"""
from __future__ import annotations

import csv

import numpy as np

import capital_table
import config
from candidates import CANDIDATES, YEARS_DEV_VAL, cost_model, trades
from risk import RISK_LEVELS, RiskConfig, RiskEngine, metaquotes_spec

OUT = config.RESULTS
START = 100_000.0
REAL_BALANCES = (10_000, 25_000, 50_000)


def agnostic_rows() -> list[dict]:
    rows = []
    for key, c in CANDIDATES.items():
        for level in ("base", "stressed"):
            for r in RISK_LEVELS:
                for caps in (True, False):
                    cfg = RiskConfig(risk_pct=r, continuous_lots=True)
                    cfg = cfg if caps else cfg.without_caps()
                    eng = RiskEngine(START, cfg)
                    tr = trades(key, level, gate=eng.gate)
                    rows.append({"candidate": key, "combo": c["combo"], "level": level, "risk_pct": r,
                                 "caps": "on" if caps else "off", "lots": "fractional", **eng.summary(YEARS_DEV_VAL),
                                 "trades": len(tr)})
    return rows


def real_lot_rows(b95_now: dict) -> list[dict]:
    spec = metaquotes_spec()
    ref = cost_model().ref_price
    rows = []
    for key, c in CANDIDATES.items():
        frac_med = np.median([t["sl_pips"] * config.PIP / t["entry"] for t in trades(key, "stressed")])
        k_now = 2 * config.RECENT_H4_ATR_PIPS / (frac_med * ref / config.PIP)
        for bal in sorted({b95_now[key], *REAL_BALANCES}):
            eng = RiskEngine(float(bal), RiskConfig(risk_pct=0.5), spec)
            used = []

            def gate(t, eng=eng):
                t2 = dict(t, sl_pips=t["sl_pips"] * config.PIP / t["entry"] * ref / config.PIP * k_now)
                if not eng.gate(t2):
                    return False
                used.append(t2["risk_used_pct"])
                return True

            tr = trades(key, "stressed", gate=gate)
            rows.append({"candidate": key, "combo": c["combo"], "level": "stressed", "risk_pct": 0.5, "caps": "on",
                         "lots": "0.01 steps, today's stops", **eng.summary(YEARS_DEV_VAL), "trades": len(tr),
                         "avg_risk_used_pct": round(float(np.mean(used)), 3) if used else None,
                         "is_capital_table_95": bal == b95_now[key]})
    return rows


def write(agn: list[dict], real: list[dict], cap_md: str) -> None:
    fields = sorted({k for r in agn + real for k in r}, key=lambda k: list((agn + real)[0]).index(k) if k in (agn + real)[0] else 99)
    with open(OUT / "phase3_risk.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(agn + real)
    L = ["# Phase 3 - risk engine and capital table (development + validation; holdout closed)", "",
         "Candidates (user, 2026-12-23; neither passed the Phase 2 screen): " +
         "; ".join(f"**{k}** {c['combo']}" for k, c in CANDIDATES.items()) + ".", "",
         "Risk engine (risk.py): lot = balance x risk% / (stop pips x $10 per lot), rounded down to 0.01; below "
         "0.01 the trade is skipped and logged. Daily loss cap 2% and weekly 4% (hard: realised loss + the new "
         "trade's risk must stay inside), 15% drawdown kill until a manual reset, optional max stop, spread guard "
         "10 pips on the modelled quoted spread at each cost level (it refuses a few 2011 entries at stressed costs), news blackout off (the news filter did not help S1 H4 in Phase 2). Closed-trade balances; "
         "day and week on the broker's clock.", "",
         f"## 1. Capital-agnostic (fractional lots), {YEARS_DEV_VAL:.1f} years 2008-01-02 to 2024-02-16", "",
         "| cand. | costs | risk | caps | trades | CAGR | max DD | end x start | refused: spread / daily / weekly / kill (signal bars) | killed on |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    from timeutil import iso
    for r in agn:
        L.append(f"| {r['candidate']} | {r['level']} | {r['risk_pct']}% | {r['caps']} | {r['trades']} | {r['cagr_pct']:+.2f}% | "
                 f"{r['max_dd_pct']:.1f}% | {r['multiple']:.2f} | {r['skip_spread']} / {r['skip_daily_cap']} / {r['skip_weekly_cap']} / {r['skip_dd_kill']} | "
                 f"{iso(r['killed_at'])[:10] if r['killed_at'] else '-'} |")
    L += ["", "## 2. Real lots at 0.5% risk, caps on, stressed costs, every stop re-sized to today's price and volatility", "",
          "| cand. | start balance | trades taken | refused: lot below 0.01 (signal bars) | avg risk really used | CAGR | max DD | end balance |",
          "|---|---|---|---|---|---|---|---|"]
    for r in real:
        tag = " (95% takeable)" if r["is_capital_table_95"] else ""
        L.append(f"| {r['candidate']} | ${r['start']:,.0f}{tag} | {r['trades']} | {r['skip_lot_below_min']} | "
                 f"{r['avg_risk_used_pct']}% | {r['cagr_pct']:+.2f}% | {r['max_dd_pct']:.1f}% | ${r['end']:,.0f} |")
    L += ["", cap_md.replace("# Capital table (Phase 3)", "## 3. Capital table").replace("\n## ", "\n### ")
          .replace("### 3. Capital table", "## 3. Capital table")]
    (OUT / "phase3_summary.md").write_text("\n".join(L), encoding="utf-8")


def main() -> None:
    rows, info = capital_table.build()
    cap_md = capital_table.write(rows, info)
    ref = cost_model().ref_price
    b95_now = {r["candidate"]: r["balance_95"] for r in rows
               if r["sample"] == "volatility now" and r["risk_pct"] == 0.5 and abs(r["price"] - ref) < 0.01}
    agn = agnostic_rows()
    real = real_lot_rows(b95_now)
    write(agn, real, cap_md)
    print((OUT / "phase3_summary.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
