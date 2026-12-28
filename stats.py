"""
Trade-list metrics in R. The day-block bootstrap is the experiments/loser harness method
(resample whole trading days, since trades cluster within a day), adapted to R arrays.
"""
from __future__ import annotations

import math

import numpy as np

from data import DEV_UTC, HOLDOUT_UTC, VAL_UTC, quarter_of, regime_by_quarter

SEED = 7
SPLITS = {"development": (DEV_UTC, VAL_UTC), "validation": (VAL_UTC, HOLDOUT_UTC), "dev+val": (DEV_UTC, HOLDOUT_UTC)}


def day_bootstrap_ci(day: np.ndarray, r: np.ndarray, draws: int = 2000, seed: int = SEED) -> tuple[float, float]:
    """95% CI of the mean R per trade, resampling whole days."""
    if len(r) < 2:
        return (math.nan, math.nan)
    _, inv = np.unique(day, return_inverse=True)
    sums = np.bincount(inv, weights=r)
    counts = np.bincount(inv).astype(float)
    idx = np.random.default_rng(seed).integers(0, len(sums), size=(draws, len(sums)))
    means = sums[idx].sum(axis=1) / counts[idx].sum(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return float(lo), float(hi)


def max_dd_r(r: np.ndarray) -> float:
    """Largest peak-to-trough fall of the cumulative R curve (trades in exit order)."""
    if not len(r):
        return 0.0
    eq = np.cumsum(r)
    return float(np.max(np.maximum.accumulate(np.r_[0.0, eq])[1:] - eq))


def summarize(trades: list[dict], split: str, ci: bool = False) -> dict:
    a, b = SPLITS[split]
    tr = [t for t in trades if a <= t["entry_tu"] < b]
    years = (b - a) / (365.25 * 86400)
    out = {"split": split, "trades": len(tr), "per_year": round(len(tr) / years, 1)}
    if not tr:
        return out
    tr.sort(key=lambda t: t["exit_tu"])
    r = np.array([t["r_net"] for t in tr])
    g = np.array([t["r_gross"] for t in tr])
    side = np.array([t["side"] for t in tr])
    win, loss = r[r > 0], r[r <= 0]
    q = np.array([quarter_of(t["entry_tu"]) for t in tr])
    uq = np.unique(q)
    qsum = np.array([r[q == x].sum() for x in uq])
    reg = regime_by_quarter()
    rg = np.array([reg.get(x, "?") for x in q])
    out.update({
        "win_pct": round(100 * len(win) / len(r), 1),
        "avg_win_r": round(float(win.mean()), 3) if len(win) else None,
        "avg_loss_r": round(float(loss.mean()), 3) if len(loss) else None,
        "exp_r": round(float(r.mean()), 4), "gross_r": round(float(g.mean()), 4), "cost_r": round(float((g - r).mean()), 4),
        "sum_r": round(float(r.sum()), 1),
        "pf": round(float(win.sum() / -loss.sum()), 3) if loss.sum() < 0 else math.inf,
        "quarters": len(uq), "quarters_pos_pct": round(100 * float((qsum > 0).mean()), 1),
        "max_dd_r": round(max_dd_r(r), 1),
        "long_n": int((side > 0).sum()), "long_exp": round(float(r[side > 0].mean()), 4) if (side > 0).any() else None,
        "short_n": int((side < 0).sum()), "short_exp": round(float(r[side < 0].mean()), 4) if (side < 0).any() else None,
        "range_n": int((rg == "range").sum()), "range_exp": round(float(r[rg == "range"].mean()), 4) if (rg == "range").any() else None,
        "trend_n": int((rg != "range").sum()), "trend_exp": round(float(r[rg != "range"].mean()), 4) if (rg != "range").any() else None,
        "median_sl_pips": round(float(np.median([t["sl_pips"] for t in tr])), 1),
    })
    if ci:
        lo, hi = day_bootstrap_ci(np.array([t["entry_tu"] // 86400 for t in tr]), r)
        out["ci_lo"], out["ci_hi"] = round(lo, 4), round(hi, 4)
    return out
