"""
Phase 4 statistics (numpy only; no scipy in this venv):

  monthly_series        R per calendar month (by exit), dev+val months, flat months = 0
  deflated_sharpe       Bailey & Lopez de Prado (2014): probability that the Sharpe ratio is above
                        the best one expected from N trials of pure noise, given the spread of the
                        trials' Sharpe ratios, the sample length and the returns' skew and kurtosis
  whites_reality_check  White (2000) with the Politis-Romano stationary bootstrap: p-value that the
                        best of all trials has no edge, after accounting for having picked the best
  mc_drawdowns          trade-order reshuffles (optionally dropping a random share of trades) with
                        fixed-fractional compounding: max drawdown and final multiple per simulation
  walk_forward          rolling re-optimisation: pick the config with the best training-window total R,
                        trade it out of sample for the next window, one position at a time
"""
from __future__ import annotations

import math
from datetime import datetime, timezone
from statistics import NormalDist

import numpy as np

import data

UTC = timezone.utc
EULER_GAMMA = 0.5772156649015329
_N = NormalDist()


# ------------------------------------------------------------------ monthly returns
def month_index(tu) -> np.ndarray:
    """Months since 2008-01 (the first dev month) for UTC epochs."""
    out = []
    for t in np.atleast_1d(tu):
        d = datetime.fromtimestamp(int(t), UTC)
        out.append((d.year - 2008) * 12 + d.month - 1)
    return np.array(out, dtype=np.int64)


N_MONTHS = int(month_index([data.HOLDOUT_UTC - 1])[0]) + 1          # 2008-01 .. 2024-02 -> 194


def monthly_series(exit_tu, r) -> np.ndarray:
    m = month_index(exit_tu) if len(exit_tu) else np.zeros(0, np.int64)
    out = np.zeros(N_MONTHS)
    ok = (m >= 0) & (m < N_MONTHS)
    np.add.at(out, m[ok], np.asarray(r, float)[ok])
    return out


# ------------------------------------------------------------------ Sharpe ratio tests
def sharpe(x: np.ndarray) -> float:
    s = float(np.std(x, ddof=1))
    return float(np.mean(x)) / s if s > 0 else math.nan


def skew_kurt(x: np.ndarray) -> tuple[float, float]:
    """Sample skewness and (non-excess, normal = 3) kurtosis."""
    d = x - x.mean()
    m2 = float(np.mean(d ** 2))
    return float(np.mean(d ** 3)) / m2 ** 1.5, float(np.mean(d ** 4)) / m2 ** 2


def psr(sr_hat: float, sr0: float, t: int, skew: float, kurt: float) -> float:
    """Probabilistic Sharpe ratio: P(true SR > sr0) for a per-period SR estimated from t periods."""
    den = 1.0 - skew * sr_hat + (kurt - 1.0) / 4.0 * sr_hat ** 2
    return _N.cdf((sr_hat - sr0) * math.sqrt(t - 1) / math.sqrt(den))


def expected_max_sr(sr_var: float, n_trials: int) -> float:
    """Expected maximum Sharpe ratio of n_trials with zero true SR and cross-trial variance sr_var."""
    if n_trials < 2:
        return 0.0
    g = EULER_GAMMA
    z = (1 - g) * _N.inv_cdf(1 - 1.0 / n_trials) + g * _N.inv_cdf(1 - 1.0 / (n_trials * math.e))
    return math.sqrt(sr_var) * z


def deflated_sharpe(x: np.ndarray, trial_srs: np.ndarray, n_trials: int) -> dict:
    sr_hat = sharpe(x)
    sk, ku = skew_kurt(x)
    trial_srs = trial_srs[np.isfinite(trial_srs)]
    sr0 = expected_max_sr(float(np.var(trial_srs, ddof=1)), n_trials)
    return {"sr_month": sr_hat, "sr_annual": sr_hat * math.sqrt(12), "skew": sk, "kurt": ku, "t": len(x),
            "sr0_month": sr0, "dsr": psr(sr_hat, sr0, len(x), sk, ku), "psr0": psr(sr_hat, 0.0, len(x), sk, ku)}


# ------------------------------------------------------------------ White's Reality Check
def stationary_bootstrap_counts(t: int, draws: int, mean_block: float, rng: np.random.Generator) -> np.ndarray:
    """(draws, t) counts of how often each period appears in each stationary-bootstrap resample."""
    p = 1.0 / mean_block
    idx = np.empty((draws, t), dtype=np.int64)
    idx[:, 0] = rng.integers(0, t, draws)
    jump = rng.random((draws, t)) < p
    fresh = rng.integers(0, t, (draws, t))
    for k in range(1, t):
        idx[:, k] = np.where(jump[:, k], fresh[:, k], (idx[:, k - 1] + 1) % t)
    counts = np.zeros((draws, t))
    np.add.at(counts, (np.repeat(np.arange(draws), t), idx.ravel()), 1.0)
    return counts


def whites_reality_check(x: np.ndarray, draws: int = 5000, mean_block: float = 6.0, seed: int = 7) -> dict:
    """x: (trials, periods). H0: no trial beats zero. Returns the p-value and the best trial."""
    k, t = x.shape
    mu = x.mean(axis=1)
    v = math.sqrt(t) * float(mu.max())
    c = stationary_bootstrap_counts(t, draws, mean_block, np.random.default_rng(seed))
    mu_star = x @ c.T / t                                       # (trials, draws)
    v_star = math.sqrt(t) * (mu_star - mu[:, None]).max(axis=0)
    return {"p_value": float(np.mean(v_star >= v)), "best_trial": int(np.argmax(mu)), "stat": v,
            "draws": draws, "mean_block": mean_block}


# ------------------------------------------------------------------ Monte Carlo
def max_drawdowns(r: np.ndarray, risk_pct: float) -> tuple[np.ndarray, np.ndarray]:
    """r: (sims, trades) R; fixed-fractional compounding. Returns (max DD fraction, final multiple)."""
    g = np.log1p(np.clip(risk_pct / 100.0 * r, -0.999999, None))
    eq = np.cumsum(g, axis=1)
    peak = np.maximum.accumulate(np.concatenate([np.zeros((len(r), 1)), eq], axis=1), axis=1)[:, 1:]
    dd = 1.0 - np.exp(eq - peak)
    return dd.max(axis=1), np.exp(eq[:, -1])


def mc_drawdowns(r: np.ndarray, risk_pct: float, sims: int = 10_000, drop_frac: float = 0.0, seed: int = 7) -> dict:
    rng = np.random.default_rng(seed)
    n = len(r)
    keep = n - int(round(drop_frac * n))
    order = np.argsort(rng.random((sims, n)), axis=1)[:, :keep]          # random order; the first `keep` survive
    dd, fin = max_drawdowns(np.asarray(r, float)[order], risk_pct)
    return {"risk_pct": risk_pct, "drop_frac": drop_frac, "sims": sims,
            "dd_p50": float(np.percentile(dd, 50)), "dd_p95": float(np.percentile(dd, 95)),
            "dd_p99": float(np.percentile(dd, 99)), "p_dd_over_15": float(np.mean(dd > 0.15)),
            "p_dd_30": float(np.mean(dd >= 0.30)), "final_p5": float(np.percentile(fin, 5)),
            "final_p50": float(np.percentile(fin, 50)), "p_loss": float(np.mean(fin < 1.0))}


# ------------------------------------------------------------------ walk-forward
def year_utc(y: int) -> int:
    return int(datetime(y, 1, 1, tzinfo=UTC).timestamp())


def walk_forward(trades_by_cfg: dict[str, list[dict]], first_test_year: int, last_test_year: int,
                 train_years: int, min_train_trades: int, end_utc: int) -> tuple[list[dict], list[dict]]:
    """Each test year: the config with the highest total R (r_net) over the previous `train_years`
    (with at least `min_train_trades`; else last year's pick stays) trades that year. A trade
    belongs to the year it enters in; one position at a time across switches (an overlapping
    entry is dropped). Returns (picks per year, out-of-sample trades)."""
    picks, prev = [], None
    for y in range(first_test_year, last_test_year + 1):
        a, b = year_utc(y - train_years), year_utc(y)
        score = {}
        for cfg, tr in trades_by_cfg.items():
            r = [t["r_net"] for t in tr if a <= t["entry_tu"] < b]
            if len(r) >= min_train_trades:
                score[cfg] = float(np.sum(r))
        pick = max(score, key=score.get) if score else prev
        if pick is None:
            continue
        picks.append({"year": y, "pick": pick, "train_total_r": round(score.get(pick, math.nan), 2)})
        prev = pick
    return picks, oos_from_picks(picks, trades_by_cfg, end_utc)


def oos_from_picks(picks: list[dict], trades_by_cfg: dict[str, list[dict]], end_utc: int) -> list[dict]:
    """Out-of-sample trades of the yearly picks (also used to re-price the same picks at another cost level).
    Adds test_trades / test_total_r to each pick."""
    oos, last_exit = [], -1
    for p in picks:
        lo, hi = year_utc(p["year"]), min(year_utc(p["year"] + 1), end_utc)
        test = sorted((t for t in trades_by_cfg[p["pick"]] if lo <= t["entry_tu"] < hi), key=lambda t: t["entry_tu"])
        taken = []
        for t in test:
            if t["entry_tu"] <= last_exit:
                continue
            taken.append(t)
            last_exit = t["exit_tu"]
        p["test_trades"], p["test_total_r"] = len(taken), round(float(sum(t["r_net"] for t in taken)), 2)
        oos += taken
    return oos
