"""
Phase 4 checks for the two S1 H4 candidates (candidates.py), development + validation only.
The holdout stays CLOSED (user, 2026-12-23): rule R10 is not run, so the best verdict possible
here is "passes every dev+val rule; holdout pending".

PRE-REGISTERED (written and committed before the first run; not to be changed after seeing results):

R1  >= 200 trades in dev+val (stressed costs)
R2  net expectancy > 0 at stressed costs AND day-block bootstrap 95% CI lower bound > 0
R3  profit factor >= 1.2 net, stressed
R4  >= 70% of calendar quarters positive, stressed
R5  max drawdown at 0.5% risk <= 15%: the actual trade order, fixed-fractional compounding,
    caps OFF (the caps would only lower it), stressed
R6  walk-forward: rolling 4-year training window, 1-year test, rolled yearly; test years 2012..2023
    and 2024-01-01..2024-02-16. Re-optimised over the Phase 2 S1 H4 grid (N 20/55 x exit
    ch10/ch20/atr3) with the candidate's own filter. Pick = highest stressed total R in the
    training window (>= 20 trades; else the last pick stays). One position at a time across
    switches. Pass: out-of-sample total R > 0 at stressed costs (base reported with the same picks).
R7  parameter stability: cube N 45/55/65 x chandelier 2.5/3.0/3.5 x initial stop 1.5/2.0/2.5 ATR
    around the chosen N55 / 3.0 / 2.0 (26 new trials per candidate). Pass: all 6 one-step
    neighbours have stressed dev+val expectancy > 0. The share of the 27 points > 0 is reported.
R8  Monte Carlo (reported, the spec sets no threshold): 10,000 reshuffles of the stressed trade
    order, and 10,000 with a random 10% of trades removed, at 0.25 / 0.5 / 1% risk:
    max DD p50 / p95 / p99, P(DD > 15%), P(DD >= 30%), final multiple p5 / p50.
R9  multiple testing: trials = 289 (Phase 2) + 52 (R7 cubes) = 341. Deflated Sharpe ratio on
    monthly stressed R (2008-01..2024-02, 194 months, by exit month, empty months = 0),
    N = 341, cross-trial Sharpe variance from all 341. Pass: DSR >= 0.95.
    White's Reality Check over the same 341 monthly series (stationary bootstrap, mean block
    6 months, 5,000 draws, seed 7) is reported as the family-wide check.
R10 holdout, once, net expectancy > 0 at base: NOT RUN (closed by the user).

Also reported, not rules: base / severe costs, long / short, ranging regimes, the result without
the 10 best trades, and each year.

Added AFTER the first run (reporting only; the verdict still uses R9 exactly as registered): an R9
sensitivity section. As registered, the DSR's cross-trial Sharpe variance is dominated by the M15
trials that costs destroy (monthly SR around -1), which makes the noise benchmark huge; the section
repeats the DSR with the variance of the H4 trials only, and White's check on volatility-scaled
(studentized) series, so the reader can see whether R9 fails for that reason alone.

    python -B run_phase4.py   -> results/phase4_summary.md, phase4_result.json, phase4_walkforward.csv,
                                 phase4_neighbours.csv, phase4_montecarlo.csv, phase4_trials.csv
"""
from __future__ import annotations

import csv
import json
import time
from datetime import datetime, timezone

import numpy as np

import config
import data
import validate as V
from candidates import CANDIDATES, trades
from stats import summarize

OUT = config.RESULTS
TRADES4 = OUT / "trades" / "phase4"
UTC = timezone.utc

MIN_TRADES = 200
PF_MIN = 1.2
QUARTERS_MIN = 70.0
DD_MAX_PCT = 15.0
WF = dict(first_test_year=2012, last_test_year=2024, train_years=4, min_train_trades=20)
WF_GRID = [(n, ex) for n in (20, 55) for ex in ("ch10", "ch20", "atr3")]
CUBE_N, CUBE_K, CUBE_SL = (45, 55, 65), (2.5, 3.0, 3.5), (1.5, 2.0, 2.5)
CENTRE = (55, 3.0, 2.0)
MC_SIMS, MC_DROP = 10_000, 0.10
RISKS = (0.25, 0.5, 1.0)
DSR_MIN = 0.95
WRC = dict(draws=5000, mean_block=6.0, seed=7)
PHASE2_TRIALS = 289


def by_exit(tr: list[dict]) -> np.ndarray:
    return np.array([t["r_net"] for t in sorted(tr, key=lambda t: t["exit_tu"])])


def monthly(tr: list[dict]) -> np.ndarray:
    return V.monthly_series(np.array([t["exit_tu"] for t in tr]), np.array([t["r_net"] for t in tr]))


def save(name: str, tr: list[dict]) -> None:
    TRADES4.mkdir(parents=True, exist_ok=True)
    keys = ["side", "entry_tu", "exit_tu", "entry", "risk", "sl_pips", "r_net", "r_gross"]
    np.savez_compressed(TRADES4 / f"{name}.npz", **{k: np.array([t[k] for t in tr]) for k in keys})


def phase2_trials() -> tuple[list[str], list[np.ndarray]]:
    ids = [r["combo"] for r in csv.DictReader(open(OUT / "phase2_combos.csv", encoding="utf-8"))]
    series = []
    for cid in ids:
        z = np.load(OUT / "trades" / "phase2" / f"{cid}__stressed.npz")
        series.append(V.monthly_series(z["exit_tu"], z["r_net"]))
    return ids, series


def per_year(tr: list[dict]) -> dict[int, tuple[int, float]]:
    out = {}
    for t in tr:
        y = datetime.fromtimestamp(t["entry_tu"], UTC).year
        n, s = out.get(y, (0, 0.0))
        out[y] = (n + 1, s + t["r_net"])
    return dict(sorted(out.items()))


def check_candidate(key: str) -> dict:
    c = CANDIDATES[key]
    filt = "+".join(c["filters"]) or "none"
    lv = {lvl: trades(key, lvl) for lvl in ("base", "stressed", "severe")}
    st = summarize(lv["stressed"], "dev+val", ci=True)
    res = {"key": key, "combo": c["combo"], "stressed": st,
           "base": summarize(lv["base"], "dev+val", ci=True), "severe": summarize(lv["severe"], "dev+val", ci=True),
           "dev": summarize(lv["stressed"], "development"), "val": summarize(lv["stressed"], "validation")}

    # R5: actual order, 0.5% risk, compounding, no caps
    dd, fin = V.max_drawdowns(by_exit(lv["stressed"])[None, :], 0.5)
    res["dd05_pct"], res["final05"] = 100 * float(dd[0]), float(fin[0])

    # R6: walk-forward
    cfg_s = {f"N{n}-{ex}": trades(key, "stressed", n=n, exit_mode=ex) for n, ex in WF_GRID}
    cfg_b = {f"N{n}-{ex}": trades(key, "base", n=n, exit_mode=ex) for n, ex in WF_GRID}
    picks, oos = V.walk_forward(cfg_s, end_utc=data.HOLDOUT_UTC, **WF)
    picks_b = [dict(year=p["year"], pick=p["pick"], train_total_r=p["train_total_r"]) for p in picks]
    oos_b = V.oos_from_picks(picks_b, cfg_b, data.HOLDOUT_UTC)
    r_oos, r_oos_b = np.array([t["r_net"] for t in oos]), np.array([t["r_net"] for t in oos_b])
    res["wf"] = {"picks": picks, "picks_base": picks_b, "trades": len(oos), "total_r": float(r_oos.sum()),
                 "exp_r": float(r_oos.mean()) if len(oos) else None, "total_r_base": float(r_oos_b.sum()),
                 "exp_r_base": float(r_oos_b.mean()) if len(oos_b) else None,
                 "pf": float(r_oos[r_oos > 0].sum() / -r_oos[r_oos <= 0].sum()) if (r_oos <= 0).any() else None}

    # R7: parameter cube (stressed)
    cube, new_trials = [], {}
    for n in CUBE_N:
        for k in CUBE_K:
            for sl in CUBE_SL:
                tr = trades(key, "stressed", n=n, chandelier=k, sl_atr=sl)
                s = summarize(tr, "dev+val")
                steps = (n != CENTRE[0]) + (k != CENTRE[1]) + (sl != CENTRE[2])
                cube.append({"candidate": key, "N": n, "chandelier": k, "sl_atr": sl, "steps_from_centre": steps,
                             "trades": s["trades"], "exp_r": s.get("exp_r"), "pf": s.get("pf"),
                             "quarters_pos_pct": s.get("quarters_pos_pct"), "max_dd_r": s.get("max_dd_r")})
                if (n, k, sl) != CENTRE:
                    tid = f"S1_H4_N{n}-sl{sl}-ch{k}_{filt}"
                    save(f"{tid}__stressed", tr)
                    new_trials[tid] = monthly(tr)
    res["cube"] = cube
    one_step = [r for r in cube if r["steps_from_centre"] == 1]
    res["cube_one_step_pos"] = sum((r["exp_r"] or -1) > 0 for r in one_step)
    res["cube_pos_share"] = float(np.mean([(r["exp_r"] or -1) > 0 for r in cube]))

    # R8: Monte Carlo
    r = by_exit(lv["stressed"])
    res["mc"] = [{"candidate": key, **V.mc_drawdowns(r, risk, MC_SIMS, drop)} for risk in RISKS for drop in (0.0, MC_DROP)]

    # extras
    srt = np.sort(r)[::-1]
    res["top10_r"], res["without_top10_r"], res["sum_r"] = float(srt[:10].sum()), float(srt[10:].sum()), float(r.sum())
    res["years"] = per_year(lv["stressed"])
    res["monthly"] = monthly(lv["stressed"])
    res["new_trials"] = new_trials
    return res


def verdict(res: dict, dsr: dict) -> list[tuple[str, str, bool]]:
    st, wf = res["stressed"], res["wf"]
    return [
        ("R1 trades >= 200", f"{st['trades']}", st["trades"] >= MIN_TRADES),
        ("R2 exp > 0 and CI low > 0 (stressed)", f"exp {st['exp_r']:+.3f}, CI {st['ci_lo']:+.3f} .. {st['ci_hi']:+.3f}",
         st["exp_r"] > 0 and st["ci_lo"] > 0),
        ("R3 PF >= 1.2 (stressed)", f"{st['pf']:.2f}", st["pf"] >= PF_MIN),
        ("R4 quarters positive >= 70%", f"{st['quarters_pos_pct']:.1f}% of {st['quarters']}", st["quarters_pos_pct"] >= QUARTERS_MIN),
        ("R5 max DD at 0.5% <= 15%", f"{res['dd05_pct']:.1f}%", res["dd05_pct"] <= DD_MAX_PCT),
        ("R6 walk-forward OOS total R > 0 (stressed)", f"{wf['total_r']:+.1f} R over {wf['trades']} trades "
         f"(exp {wf['exp_r']:+.3f}); base {wf['total_r_base']:+.1f} R", wf["total_r"] > 0),
        ("R7 all 6 one-step neighbours exp > 0", f"{res['cube_one_step_pos']}/6; cube {100 * res['cube_pos_share']:.0f}% of 27 > 0",
         res["cube_one_step_pos"] == 6),
        ("R9 deflated Sharpe >= 0.95 (N = 341)", f"DSR {dsr['dsr']:.3f} (SR {dsr['sr_annual']:.2f}/yr; "
         f"noise max {dsr['sr0_month'] * np.sqrt(12):.2f}/yr; PSR(0) {dsr['psr0']:.3f})", dsr["dsr"] >= DSR_MIN),
    ]


def main() -> None:
    t0 = time.time()
    ids, series = phase2_trials()
    assert len(ids) == PHASE2_TRIALS, len(ids)
    results = {k: check_candidate(k) for k in CANDIDATES}
    for k in results:
        for tid, s in results[k]["new_trials"].items():
            ids.append(tid)
            series.append(s)
    x = np.vstack(series)
    n_trials = len(ids)
    srs = np.array([V.sharpe(s) for s in x])
    dsr = {k: V.deflated_sharpe(r["monthly"], srs, n_trials) for k, r in results.items()}
    wrc = V.whites_reality_check(x, **WRC)
    wrc["best_id"] = ids[wrc["best_trial"]]
    sens = r9_sensitivity(ids, x, srs, results)

    # ---------------------------------------------------------------- files
    with open(OUT / "phase4_trials.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["trial", "source", "months", "mean_r_month", "sr_month"])
        for i, (tid, s) in enumerate(zip(ids, x)):
            w.writerow([tid, "phase2" if i < PHASE2_TRIALS else "phase4 cube", len(s), round(float(s.mean()), 4),
                        round(float(srs[i]), 4)])
    for name, rows in (("walkforward", [{"candidate": k, **p} for k, r in results.items() for p in r["wf"]["picks"]]),
                       ("neighbours", [row for r in results.values() for row in r["cube"]]),
                       ("montecarlo", [row for r in results.values() for row in r["mc"]])):
        with open(OUT / f"phase4_{name}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    summary = {"n_trials": n_trials, "whites_reality_check": wrc, "holdout": "not run (closed by the user)",
               "candidates": {k: {"combo": r["combo"], "dsr": dsr[k],
                                  "rules": [{"rule": a, "value": b, "pass": c} for a, b, c in verdict(r, dsr[k])]}
                              for k, r in results.items()}}
    (OUT / "phase4_result.json").write_text(json.dumps(summary, indent=2, default=float), encoding="utf-8")
    write_md(results, dsr, wrc, n_trials, sens)
    print((OUT / "phase4_summary.md").read_text(encoding="utf-8"))
    print(f"[{time.time() - t0:.0f}s]")


def r9_sensitivity(ids: list[str], x: np.ndarray, srs: np.ndarray, results: dict) -> list[str]:
    """Reported only (added after the first run): R9 without the M15 distortion."""
    h4 = np.array(["_H4_" in i for i in ids])
    out = []
    for k, r in results.items():
        for label, v, n in (("H4-trial Sharpe variance, N = all trials", srs[h4], len(ids)),
                            ("H4-trial Sharpe variance, N = H4 trials", srs[h4], int(h4.sum()))):
            d = V.deflated_sharpe(r["monthly"], v, n)
            out.append(f"{k}: {label} ({n}): noise max {d['sr0_month'] * np.sqrt(12):.2f}/yr vs SR {d['sr_annual']:.2f}/yr "
                       f"-> DSR {d['dsr']:.3f}")
    xs = x / x.std(axis=1, ddof=1)[:, None]
    for label, m in (("all trials", np.ones(len(ids), bool)), ("H4 trials only", h4)):
        w = V.whites_reality_check(xs[m], **WRC)
        out.append(f"White's check on volatility-scaled series, {label} ({int(m.sum())}): p = {w['p_value']:.3f}")
    return out


def write_md(results: dict, dsr: dict, wrc: dict, n_trials: int, sens: list[str]) -> None:
    L = ["# Phase 4 - validation of the two S1 H4 candidates (development + validation; holdout CLOSED)", "",
         "Rules and settings were fixed in run_phase4.py and committed before the first run.", ""]
    for k, r in results.items():
        v = verdict(r, dsr[k])
        ok = all(p for _, _, p in v)
        L += [f"## {k}: {r['combo']}", "",
              f"**Verdict: {'passes every dev+val rule (holdout still to run)' if ok else 'FAILS'}** "
              f"({sum(p for _, _, p in v)} of {len(v)} rules pass; R8 is reported only, R10 the holdout is not run).", "",
              "| rule | value | pass |", "|---|---|---|"]
        L += [f"| {a} | {b} | {'yes' if p else '**no**'} |" for a, b, p in v]
        st, ba, se, dv, va = r["stressed"], r["base"], r["severe"], r["dev"], r["val"]
        L += ["", "Costs: " + "; ".join(f"{n} exp {s['exp_r']:+.3f} (CI {s['ci_lo']:+.3f} .. {s['ci_hi']:+.3f}, PF {s['pf']:.2f})"
                                       for n, s in (("base", ba), ("stressed", st), ("severe", se))) + ".",
              f"Development exp {dv['exp_r']:+.3f} ({dv['trades']} trades), validation {va['exp_r']:+.3f} ({va['trades']}). "
              f"Long {st['long_exp']:+.3f} ({st['long_n']}), short {st['short_exp']:+.3f} ({st['short_n']}). "
              f"Ranging quarters at base {ba['range_exp']:+.3f} ({ba['range_n']} trades).",
              f"Sum {r['sum_r']:+.1f} R; the 10 best trades {r['top10_r']:+.1f} R; without them {r['without_top10_r']:+.1f} R.",
              "Per year (stressed, trades / R): " + ", ".join(f"{y} {n}/{s:+.1f}" for y, (n, s) in r["years"].items()) + ".", "",
              "Walk-forward picks (train total R -> test trades / R, stressed): " +
              ", ".join(f"{p['year']} {p['pick']} ({p['train_total_r']:+.1f} -> {p['test_trades']}/{p['test_total_r']:+.1f})"
                        for p in r["wf"]["picks"]) + ".", "",
              "Parameter cube (stressed dev+val expectancy; rows N, columns chandelier x initial stop):", "",
              "| N | " + " | ".join(f"ch{kk} sl{sl}" for kk in CUBE_K for sl in CUBE_SL) + " |",
              "|---|" + "---|" * (len(CUBE_K) * len(CUBE_SL))]
        for n in CUBE_N:
            cells = []
            for kk in CUBE_K:
                for sl in CUBE_SL:
                    row = next(c for c in r["cube"] if c["N"] == n and c["chandelier"] == kk and c["sl_atr"] == sl)
                    mark = "**" if (n, kk, sl) == CENTRE else ""
                    cells.append(f"{mark}{row['exp_r']:+.3f}{mark}")
            L.append(f"| {n} | " + " | ".join(cells) + " |")
        L += ["", "Monte Carlo (stressed, fixed-fractional, no caps):", "",
              "| risk | trades removed | max DD p50 / p95 / p99 | P(DD > 15%) | P(DD >= 30%) | final x p5 / p50 | P(loss) |",
              "|---|---|---|---|---|---|---|"]
        for m in r["mc"]:
            L.append(f"| {m['risk_pct']}% | {int(100 * m['drop_frac'])}% | {100 * m['dd_p50']:.1f}% / {100 * m['dd_p95']:.1f}% / "
                     f"{100 * m['dd_p99']:.1f}% | {100 * m['p_dd_over_15']:.1f}% | {100 * m['p_dd_30']:.2f}% | "
                     f"{m['final_p5']:.2f} / {m['final_p50']:.2f} | {100 * m['p_loss']:.1f}% |")
        L.append("")
    L += ["## Multiple testing", "",
          f"Trials counted: {n_trials} ({PHASE2_TRIALS} in Phase 2, {n_trials - PHASE2_TRIALS} in the Phase 4 cubes; "
          "the walk-forward only re-uses Phase 2 configurations).",
          f"White's Reality Check over all {n_trials} monthly series: p = {wrc['p_value']:.3f} for the best trial "
          f"({wrc['best_id']}); stationary bootstrap, mean block {wrc['mean_block']:.0f} months, {wrc['draws']} draws. "
          "p < 0.05 would mean the best of everything tried beats zero after allowing for the search.", "",
          "",
          "R9 sensitivity (added after the first run; reported only, the verdict above is unchanged). "
          "As registered, the Sharpe spread across trials is dominated by the M15 trials that costs destroy, "
          "so the noise benchmark is unrealistically high. Without that effect:", ""] + [f"- {x}" for x in sens] + [
          "", "R10 holdout: not run (closed by the user)."]
    (OUT / "phase4_summary.md").write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    main()
