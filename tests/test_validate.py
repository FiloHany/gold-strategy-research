"""Phase 4 statistics (validate.py) on synthetic data with known answers."""
import math
from datetime import datetime, timezone

import numpy as np
import pytest

import validate as V

UTC = timezone.utc


def tu(y, m=6, d=15):
    return int(datetime(y, m, d, tzinfo=UTC).timestamp())


def test_monthly_series_covers_dev_and_val_months():
    assert V.N_MONTHS == 194                               # 2008-01 .. 2024-02
    s = V.monthly_series([tu(2008, 1, 3), tu(2008, 1, 20), tu(2024, 2, 10)], [1.0, -0.5, 2.0])
    assert s[0] == pytest.approx(0.5) and s[193] == pytest.approx(2.0) and s[1:193].sum() == 0


def test_psr_is_one_half_at_the_threshold_and_dsr_falls_with_more_trials():
    assert V.psr(0.2, 0.2, 100, 0.0, 3.0) == pytest.approx(0.5)
    rng = np.random.default_rng(1)
    x = rng.normal(0.3, 1.0, 194)
    srs = rng.normal(0.0, 0.1, 300)
    d10, d300 = V.deflated_sharpe(x, srs, 10)["dsr"], V.deflated_sharpe(x, srs, 300)["dsr"]
    assert d300 < d10 < V.deflated_sharpe(x, srs, 10)["psr0"]


def test_expected_max_sr_grows_with_trials_and_spread():
    assert V.expected_max_sr(0.01, 300) > V.expected_max_sr(0.01, 10) > 0
    assert V.expected_max_sr(0.04, 100) == pytest.approx(2 * V.expected_max_sr(0.01, 100))


def test_stationary_bootstrap_counts_sum_to_the_sample_length():
    c = V.stationary_bootstrap_counts(50, 200, 5.0, np.random.default_rng(0))
    assert c.shape == (200, 50) and np.all(c.sum(axis=1) == 50)


def test_reality_check_rejects_a_real_edge_and_not_noise():
    rng = np.random.default_rng(2)
    noise = rng.normal(0, 1, (100, 194))
    assert V.whites_reality_check(noise, draws=1000)["p_value"] > 0.05
    edge = noise.copy()
    edge[7] += 0.6
    r = V.whites_reality_check(edge, draws=1000)
    assert r["p_value"] < 0.01 and r["best_trial"] == 7


def test_drawdown_and_final_multiple():
    dd, fin = V.max_drawdowns(np.array([[2.0, -1.0, -1.0, 3.0]]), 10.0)
    assert fin[0] == pytest.approx(1.2 * 0.9 * 0.9 * 1.3)
    assert dd[0] == pytest.approx(1 - 0.81)


def test_reshuffles_keep_the_final_multiple_unless_trades_are_dropped():
    r = np.random.default_rng(3).normal(0.1, 1.0, 300)
    m = V.mc_drawdowns(r, 0.5, sims=500)
    assert m["final_p5"] == pytest.approx(m["final_p50"]) and m["p_loss"] in (0.0, 1.0)
    m2 = V.mc_drawdowns(r, 0.5, sims=500, drop_frac=0.1)
    assert m2["final_p5"] < m2["final_p50"]


def _t(entry, exit_, r):
    return {"entry_tu": entry, "exit_tu": exit_, "r_net": r}


def test_walk_forward_picks_the_best_training_config_and_keeps_one_position():
    by = {"a": [_t(tu(y, mth), tu(y, mth) + 86400, 1.0) for y in range(2008, 2014) for mth in (2, 6, 10)],   # +3R a year
          "b": [_t(tu(y, mth), tu(y, mth) + 86400, -1.0) for y in range(2008, 2014) for mth in (2, 6, 10)]}
    picks, oos = V.walk_forward(by, 2012, 2013, train_years=4, min_train_trades=5, end_utc=tu(2014, 1, 1))
    assert [p["pick"] for p in picks] == ["a", "a"] and len(oos) == 6
    # overlap: a trade entering before the previous exit is dropped
    by2 = {"x": [_t(tu(2012, 3), tu(2012, 5), 1.0), _t(tu(2012, 4), tu(2012, 6), 1.0)] +
                [_t(tu(y, 3), tu(y, 3) + 86400, 1.0) for y in range(2008, 2012) for _ in range(2)]}
    picks, oos = V.walk_forward(by2, 2012, 2012, 4, 1, tu(2013, 1, 1))
    assert len(oos) == 1 and picks[0]["test_trades"] == 1
