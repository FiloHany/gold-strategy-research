"""
Phase 2 summary from results/phase2_metrics.csv -> results/phase2_summary.md

Screen (dev+val, a PRE-check of the simple Phase 4 rules only; walk-forward, parameter stability,
Monte Carlo, the multiple-testing correction and the holdout come in Phase 4):
  >= 200 trades; stressed expectancy > 0 with day-block bootstrap 95% CI low > 0; PF >= 1.2 (stressed);
  >= 70% of quarters positive (stressed); max DD <= 30 R (~15% at 0.5% risk);
  ranging-quarter expectancy >= 0 at base costs.
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict

import config

OUT = config.RESULTS


def f(x, nd=3):
    if x in (None, "", "None"):
        return "-"
    try:
        v = float(x)
    except ValueError:
        return str(x)
    return f"{v:+.{nd}f}" if nd and abs(v) < 100 else f"{v:.{max(nd - 2, 0)}f}"


def load():
    combos = {r["combo"]: r for r in csv.DictReader(open(OUT / "phase2_combos.csv", encoding="utf-8"))}
    m = {}
    for r in csv.DictReader(open(OUT / "phase2_metrics.csv", encoding="utf-8")):
        m[(r["combo"], r["level"], r["split"])] = r
    return combos, m


def num(r, k, default=None):
    v = r.get(k) if r else None
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def screen(m, cid) -> tuple[bool, list[str]]:
    s = m.get((cid, "stressed", "dev+val"))
    b = m.get((cid, "base", "dev+val"))
    why = []
    if num(s, "trades", 0) < 200:
        why.append(f"{int(num(s, 'trades', 0))} trades")
    if (num(s, "exp_r", -9) or -9) <= 0:
        why.append("exp<=0")
    if (num(s, "ci_lo", -9) or -9) <= 0:
        why.append("CI low<=0")
    if (num(s, "pf", 0) or 0) < 1.2:
        why.append("PF<1.2")
    if (num(s, "quarters_pos_pct", 0) or 0) < 70:
        why.append("quarters<70%")
    if (num(s, "max_dd_r", 99) or 99) > 30:
        why.append("DD>30R")
    if num(b, "range_exp", -9) is None or num(b, "range_exp", -9) < 0:
        why.append("ranging<0")
    return not why, why


def main() -> None:
    combos, m = load()
    n1 = sum(1 for c in combos.values() if c["stage"] == "1")
    n2 = sum(1 for c in combos.values() if c["stage"] == "2")
    L = ["# Phase 2 - strategy candidates (development + validation only; holdout untouched)", "",
         f"Development {config.DEV_START} -> {config.VAL_START}, validation -> {config.HOLDOUT_START}. "
         "Net R per trade after spread/drift, real-broker stop slippage, swap. Cost levels x1 / x1.5 / x2.", "",
         f"**Combinations tried: {len(combos)}** (stage 1: {n1} = base configurations x filter ON/OFF; stage 2: {n2} "
         "combined filters). Each run at 3 cost levels.", ""]

    # A: every base configuration without filters
    L += ["## A. Every configuration, no filter (stressed costs unless noted)", "",
          "| combo | dev n | dev exp | val n | val exp | dev+val exp | CI low | PF | quarters + | max DD R | "
          "ranging exp (base) | long / short exp | base / severe exp |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    base_ids = [c for c, r in combos.items() if r["filters"] == "none"]
    for cid in base_ids:
        d, v, s = (m.get((cid, "stressed", sp), {}) for sp in ("development", "validation", "dev+val"))
        b, sv = m.get((cid, "base", "dev+val"), {}), m.get((cid, "severe", "dev+val"), {})
        L.append(f"| {cid.replace('_none', '')} | {d.get('trades', 0)} | {f(d.get('exp_r'))} | {v.get('trades', 0)} | "
                 f"{f(v.get('exp_r'))} | {f(s.get('exp_r'))} | {f(s.get('ci_lo'))} | {f(s.get('pf'), 2)} | "
                 f"{s.get('quarters_pos_pct', '-')}% | {s.get('max_dd_r', '-')} | {f(b.get('range_exp'))} | "
                 f"{f(s.get('long_exp'))} / {f(s.get('short_exp'))} | {f(b.get('exp_r'))} / {f(sv.get('exp_r'))} |")

    # B: filter effects on validation (stressed)
    L += ["", "## B. Filters ON vs OFF: change in VALIDATION expectancy at stressed costs (R per trade)", "",
          "| configuration | news | session | d1trend | atrpct | kept (helped) |", "|---|---|---|---|---|---|"]
    helped_count = defaultdict(int)
    tested_count = defaultdict(int)
    for cid in base_ids:
        root = cid[: -len("_none")]
        v0 = num(m.get((cid, "stressed", "validation")), "exp_r")
        cells, kept = [], []
        for flt in ("news", "session", "d1trend", "atrpct"):
            r = m.get((f"{root}_{flt}", "stressed", "validation"))
            if r is None or v0 is None:
                cells.append("-")
                continue
            dv = (num(r, "exp_r") or 0) - v0
            tested_count[flt] += 1
            if dv > 0:
                helped_count[flt] += 1
                kept.append(flt)
            cells.append(f"{dv:+.3f}")
        L.append(f"| {root} | " + " | ".join(cells) + f" | {', '.join(kept) or '-'} |")
    L += ["", "Filter helped on validation in: " + ", ".join(f"{k} {helped_count[k]}/{tested_count[k]}" for k in tested_count), ""]

    # C: screen over every combination
    rows = []
    for cid in combos:
        ok, why = screen(m, cid)
        s = m.get((cid, "stressed", "dev+val"), {})
        rows.append((ok, num(s, "exp_r", -9), cid, why, s))
    rows.sort(key=lambda x: (not x[0], -(x[1] or -9)))
    passed = [r for r in rows if r[0]]
    L += ["## C. Screen (pre-check of the simple Phase 4 rules on dev+val)", "",
          f"**{len(passed)} of {len(rows)} combinations pass the screen.**", ""]
    L += ["| combo | trades | exp (stressed) | CI low | PF | quarters + | DD R | ranging (base) | fails |",
          "|---|---|---|---|---|---|---|---|---|"]
    for ok, e, cid, why, s in rows[:40]:
        b = m.get((cid, "base", "dev+val"), {})
        L.append(f"| {cid} | {s.get('trades', 0)} | {f(s.get('exp_r'))} | {f(s.get('ci_lo'))} | {f(s.get('pf'), 2)} | "
                 f"{s.get('quarters_pos_pct', '-')}% | {s.get('max_dd_r', '-')} | {f(b.get('range_exp'))} | "
                 f"{'PASS' if ok else ', '.join(why)} |")
    (OUT / "phase2_summary.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L[:8]))
    print(f"screen: {len(passed)} pass of {len(rows)}")
    for ok, e, cid, why, s in rows[:15]:
        print(("PASS " if ok else "     ") + cid, s.get("trades"), s.get("exp_r"), s.get("ci_lo"), s.get("pf"), why)


if __name__ == "__main__":
    main()
