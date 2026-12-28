"""
Phase 2: run every strategy candidate on development + validation (the holdout is never loaded),
at the three cost levels, with each optional filter ON vs OFF. Every combination tried is logged
and counted for the multiple-testing correction in Phase 4.

Stage 1: each base configuration with no filter and with each single filter.
Stage 2: per base configuration, the filters that each improved the VALIDATION expectancy at
         stressed costs (vs no filter) are combined, if there are two or more.

    python -B run_phase2.py      -> results/phase2_combos.csv, phase2_metrics.csv, phase2_summary.md,
                                    results/trades/phase2/*.npz (git-ignored)
"""
from __future__ import annotations

import csv
import json
import time

import numpy as np

import config
import data
import filters as F
import strategies as S
from costs import CostModel
from engine import Engine
from stats import summarize

OUT = config.RESULTS
TRADES = OUT / "trades" / "phase2"
LEVELS = ("base", "stressed", "severe")
TF_MAIN = ("M15", "H1", "H4")
TF_FAST = ("M5", "M15")


def base_configs() -> list[tuple[str, str, dict, callable]]:
    g = []
    for tf in TF_MAIN:
        for n in (20, 55):
            for ex in ("ch10", "ch20", "atr3"):
                g.append(("S1", tf, {"N": n, "exit": ex}, lambda b, n=n, ex=ex: S.s1_donchian(b, n, ex)))
        for tk in ("RF", "ST"):
            for ref in ("EMA20", "KIJUN"):
                g.append(("S2", tf, {"trend": tk, "ref": ref}, lambda b, tk=tk, ref=ref: S.s2_pullback(b, tk, ref)))
        g.append(("S3", tf, {}, S.s3_ichimoku))
        g.append(("S4a", tf, {}, S.s4a_s3_with_rf))
        g.append(("S4b", tf, {}, S.s4b_s2_with_ichimoku))
    for tf in TF_FAST:
        for ses in ("LDN", "NY"):
            for rm in (30, 60):
                for tr in (1.0, 2.0):
                    g.append(("S5", tf, {"session": ses, "range_min": rm, "target_R": tr},
                              lambda b, ses=ses, rm=rm, tr=tr: S.s5_session_breakout(b, ses, rm, tr)))
    return g


def filter_variants(strategy: str) -> list[tuple[str, ...]]:
    singles = [(f,) for f in F.FILTERS if not (strategy == "S5" and f == "session")]   # S5 is session-bound already
    return [()] + singles


def combo_id(strategy, tf, params, filt) -> str:
    p = "-".join(f"{k}{v}" for k, v in params.items())
    return f"{strategy}_{tf}" + (f"_{p}" if p else "") + "_" + ("+".join(filt) if filt else "none")


def save_trades(cid: str, level: str, trades: list[dict]) -> None:
    TRADES.mkdir(parents=True, exist_ok=True)
    keys = ["side", "entry_tu", "exit_tu", "entry", "exit", "risk", "sl_pips", "r_net", "r_gross", "r_slip", "r_swap",
            "news_exit", "ambiguous", "gap"]
    np.savez_compressed(TRADES / f"{cid}__{level}.npz", **{k: np.array([t[k] for t in trades]) for k in keys},
                        kind=np.array([t["kind"] for t in trades]))


def main() -> None:
    t_start = time.time()
    cm = CostModel(**json.loads((OUT / "cost_model.json").read_text()))
    m1 = data.m1_path()
    combos, metrics = [], []
    engines: dict = {}

    def run_combo(stage, strategy, tf, params, builder, filt):
        b = data.load(tf)
        cid = combo_id(strategy, tf, params, filt)
        sig = F.apply(builder(b), b, filt)
        combos.append({"combo": cid, "stage": stage, "strategy": strategy, "tf": tf, "params": json.dumps(params),
                       "filters": "+".join(filt) or "none", "signals": int((sig.side != 0).sum())})
        res = {}
        for lvl in LEVELS:
            key = (tf, lvl)
            if key not in engines:
                engines[key] = Engine(b, cm.with_level(lvl), m1)
            tr = engines[key].run(sig)
            save_trades(cid, lvl, tr)
            for split in ("development", "validation", "dev+val"):
                row = {"combo": cid, "level": lvl, **summarize(tr, split, ci=(split == "dev+val"))}
                metrics.append(row)
                res[(lvl, split)] = row
        return cid, res

    grid = base_configs()
    stage1 = {}
    for k, (strategy, tf, params, builder) in enumerate(grid):
        for filt in filter_variants(strategy):
            cid, res = run_combo(1, strategy, tf, params, builder, filt)
            stage1[(k, filt)] = res
        print(f"[{k + 1}/{len(grid)}] {strategy} {tf} {params}  ({time.time() - t_start:.0f}s)", flush=True)

    # stage 2: combine the filters that each helped on validation at stressed costs
    for k, (strategy, tf, params, builder) in enumerate(grid):
        base_val = stage1[(k, ())][("stressed", "validation")].get("exp_r")
        helped = [f[0] for f in filter_variants(strategy)[1:]
                  if base_val is not None and (stage1[(k, f)][("stressed", "validation")].get("exp_r") or -9) > base_val]
        if len(helped) >= 2:
            run_combo(2, strategy, tf, params, builder, tuple(helped))

    with open(OUT / "phase2_combos.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(combos[0]))
        w.writeheader()
        w.writerows(combos)
    fields = sorted({k for r in metrics for k in r}, key=lambda k: (k not in ("combo", "level", "split"), k))
    with open(OUT / "phase2_metrics.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(metrics)
    print(f"combinations tried: {len(combos)} (stage 1: {sum(c['stage'] == 1 for c in combos)}, "
          f"stage 2: {sum(c['stage'] == 2 for c in combos)}); {time.time() - t_start:.0f}s")


if __name__ == "__main__":
    main()
