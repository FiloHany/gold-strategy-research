"""Fill rules of engine.py on hand-built bars (costs fixed in pips, no price scaling)."""
from datetime import datetime, timezone

import numpy as np
import pytest

import config
from costs import CostModel
from data import Bars, HOLDOUT_UTC, load
from engine import Engine, Signals, cost_arrays, swap_nights

PIP = config.PIP
T0 = int(datetime(2015, 1, 5, 1, 0, tzinfo=timezone.utc).timestamp())    # Monday 01:00 server


def cm(entry=2.0, slip_frac=0.0, swap=(0.0, 0.0), drift=None) -> CostModel:
    return CostModel(ref_price=1000.0, entry_pips_by_hour=[entry] * 24, stop_slip_frac_all=[slip_frac],
                     stop_slip_frac_news=[slip_frac], swap_long_points=swap[0], swap_short_points=swap[1],
                     triple_swap_weekday=2, sell_entry_drift_pips_by_hour=drift or [0.0] * 24, fixed_pips=True)


def bars(o, h, l, c, sec=3600, t0=T0) -> Bars:
    n = len(o)
    t = t0 + np.arange(n, dtype=np.int64) * sec
    tu = t - 7200
    b = Bars(tf="H1", sec=sec, t=t, tu=tu, o=np.array(o, float), h=np.array(h, float), l=np.array(l, float),
             c=np.array(c, float), spread=np.zeros(n), hour=((tu % 86400) // 3600).astype(np.int64))
    return b


def sig(n, at, side, risk=1.0, **kw) -> Signals:
    s = np.zeros(n, np.int8)
    s[at] = side
    return Signals(name="t", side=s, sl_dist=np.full(n, risk), **kw)


def run(b, s, model=None, m1=None):
    return Engine(b, model or cm(), m1).run(s, start=0)


def test_long_stop_fill_and_r():
    # entry at bar1 open 100 + 0.2 spread = 100.2; SL 99.2; bar2 low 99.0 -> stop at 99.2
    b = bars([100, 100, 100, 99.5], [100.1, 100.3, 100.1, 99.6], [99.9, 99.9, 99.0, 99.4], [100, 100, 99.5, 99.5])
    t = run(b, sig(4, 0, +1))
    assert len(t) == 1 and t[0]["kind"] == "sl" and t[0]["entry_i"] == 1
    assert t[0]["entry"] == pytest.approx(100.2) and t[0]["exit"] == pytest.approx(99.2)
    assert t[0]["r_net"] == pytest.approx(-1.0) and t[0]["r_gross"] == pytest.approx(-0.8)


def test_slippage_is_added_to_stop_fills():
    b = bars([100, 100, 100], [100.1, 100.3, 100.1], [99.9, 99.9, 98.0], [100, 100, 99.0])
    t = run(b, sig(3, 0, +1), cm(slip_frac=0.001))          # 0.1% of the 1000 reference = 1.0 price
    assert t[0]["exit"] == pytest.approx(99.2 - 1.0) and t[0]["r_net"] == pytest.approx(-2.0)


def test_gap_through_stop_fills_at_the_open():
    b = bars([100, 100, 97.0], [100.1, 100.3, 97.5], [99.9, 99.9, 96.5], [100, 100, 97.0])
    t = run(b, sig(3, 0, +1))
    assert t[0]["kind"] == "sl_gap" and t[0]["exit"] == pytest.approx(97.0) and t[0]["gap"]


def test_short_levels_trigger_on_the_ask():
    # short entry at the bid 100; SL 101 on the ask: bid high 100.85 + 0.2 spread = 101.05 -> stopped
    b = bars([100, 100, 100.5], [100.1, 100.3, 100.85], [99.9, 99.9, 100.4], [100, 100, 100.8])
    t = run(b, sig(3, 0, -1))
    assert t[0]["kind"] == "sl" and t[0]["exit"] == pytest.approx(101.0) and t[0]["r_net"] == pytest.approx(-1.0)
    # bid high 100.75 + 0.2 = 100.95 < 101: not stopped, closes at the end by buying at the ask
    b2 = bars([100, 100, 100.5], [100.1, 100.3, 100.75], [99.9, 99.9, 100.4], [100, 100, 100.6])
    t2 = run(b2, sig(3, 0, -1))
    assert t2[0]["kind"] == "end" and t2[0]["exit"] == pytest.approx(100.8)


def test_take_profit_is_a_limit_and_short_tp_needs_the_ask():
    b = bars([100, 100, 100], [100.1, 100.3, 102.5], [99.9, 99.9, 99.9], [100, 100, 102.0])
    t = run(b, sig(3, 0, +1, tp_r=2.0))                      # TP = 100.2 + 2 = 102.2
    assert t[0]["kind"] == "tp" and t[0]["exit"] == pytest.approx(102.2) and t[0]["r_net"] == pytest.approx(2.0)
    # short: entry 100, TP 98 on the ask -> bid must reach 97.8
    b2 = bars([100, 100, 99], [100.1, 100.3, 99.2], [99.9, 99.9, 97.9], [100, 100, 98.0])
    assert run(b2, sig(3, 0, -1, tp_r=2.0))[0]["kind"] == "end"
    b3 = bars([100, 100, 99], [100.1, 100.3, 99.2], [99.9, 99.9, 97.8], [100, 100, 98.0])
    assert run(b3, sig(3, 0, -1, tp_r=2.0))[0]["kind"] == "tp"


class FakeM1:
    def __init__(self, t, h, l):
        self.t, self.h, self.l = np.array(t, np.int64), np.array(h, float), np.array(l, float)

    def between(self, s0, s1):
        return slice(int(np.searchsorted(self.t, s0)), int(np.searchsorted(self.t, s1)))


def test_bar_touching_both_levels_uses_m1_order_else_stop_first():
    b = bars([100, 100, 100], [100.1, 100.3, 102.5], [99.9, 99.9, 99.0], [100, 100, 100])
    s = sig(3, 0, +1, tp_r=2.0)
    assert run(b, s)[0]["kind"] == "sl" and run(b, s)[0]["ambiguous"]
    m0 = int(b.t[2])
    tp_first = FakeM1([m0, m0 + 60], [102.5, 100.5], [100.1, 99.0])
    assert run(b, s, m1=tp_first)[0]["kind"] == "tp"
    sl_first = FakeM1([m0, m0 + 60], [100.5, 102.5], [99.0, 100.1])
    assert run(b, s, m1=sl_first)[0]["kind"] == "sl"


def test_trailing_stop_moves_only_up_and_works_from_the_next_bar():
    n = 6
    b = bars([100, 100, 101, 102, 102, 101.8], [100.1, 101, 102, 103, 102.5, 101.9], [99.9, 99.9, 100.9, 101.9, 101.6, 100.9],
             [100, 101, 102, 102.5, 101.8, 101])
    trail = np.array([np.nan, 99.0, 101.0, 100.0, 101.7, 101.7])   # bar 3's 100.0 must not lower the stop
    t = run(b, sig(n, 0, +1, risk=3.0, trail_long=trail))
    # stop 97.2 -> 99.0 (from bar 2) -> 101.0 (from bar 3) -> stays 101.0 at bar 4 -> 101.7 from bar 5: bar 5 low 100.9
    assert t[0]["kind"] == "trail" and t[0]["exit_i"] == 5 and t[0]["exit"] == pytest.approx(101.7)


def test_chandelier_trail_from_best_high_since_entry():
    b = bars([100, 100, 101, 103, 103], [100.1, 101, 103, 104, 103.2], [99.9, 99.9, 100.9, 102.9, 101.0],
             [100, 101, 103, 103.5, 101.5])
    atr = np.full(5, 1.0)
    t = run(b, sig(5, 0, +1, risk=5.0, chandelier_k=2.0, atr=atr))
    # best high through bar 3 = 104 -> stop 102 from bar 4; bar 4 low 101.0 -> exit 102.0
    assert t[0]["kind"] == "trail" and t[0]["exit_i"] == 4 and t[0]["exit"] == pytest.approx(102.0)


def test_time_exit_at_the_bar_open_and_one_position_at_a_time():
    n = 6
    b = bars([100] * n, [100.1] * n, [99.9] * n, [100] * n)
    s = np.zeros(n, np.int8)
    s[0] = s[1] = s[2] = 1                                  # bars 1-2 signal while the first trade is open
    ex = np.full(n, -1)
    ex[0] = 3
    t = Engine(b, cm(), None).run(Signals(name="t", side=s, sl_dist=np.full(n, 1.0), exit_at=ex), start=0)
    assert t[0]["kind"] == "time" and t[0]["exit_i"] == 3
    assert len(t) == 1 or t[1]["entry_i"] > 3


def test_swap_nights_and_wednesday_triple():
    mon = T0 // 86400
    assert swap_nights(mon, mon + 1) == 1          # Mon night
    assert swap_nights(mon, mon + 3) == 1 + 1 + 3  # Mon, Tue, Wed(x3)
    assert swap_nights(mon, mon + 7) == 7          # a full week
    n = 30
    b = bars([100] * n, [100.1] * n, [99.9] * n, [100] * n, sec=86400)
    t = run(b, sig(n, 0, +1, risk=10.0), cm(swap=(-10.0, -4.0)))   # -0.10 price per night long
    assert t[0]["nights"] > 0 and t[0]["r_swap"] == pytest.approx(0.01 * t[0]["nights"])


def test_cost_arrays_match_the_cost_model():
    import json
    m = CostModel(**json.loads((config.RESULTS / "cost_model.json").read_text())).with_level("stressed")
    b = load("H4")
    buy, drift, spr = cost_arrays(b, m)
    for k in (0, len(b) // 3, len(b) - 1):
        h, p, s = int(b.hour[k]), float(b.o[k]), float(b.spread[k])
        assert buy[k] == pytest.approx(m.market_cost_pips(h, p, s) * PIP)
        assert drift[k] == pytest.approx(m.sell_entry_drift_pips(h, p) * PIP)
        assert spr[k] == pytest.approx(m.spread_pips(h, p, s) * PIP)


def test_loader_never_reaches_the_holdout():
    for tf in ("M15", "H1", "H4"):
        b = load(tf)
        assert int(b.tu[-1]) + b.sec <= HOLDOUT_UTC
    assert load("H1").spread[load("H1").tu < int(datetime(2011, 1, 1, tzinfo=timezone.utc).timestamp())].min() >= 5.5
