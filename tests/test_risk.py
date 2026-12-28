"""Risk engine rules (risk.py): lot rounding, skips, caps, drawdown kill, and the engine gate."""
import random
from datetime import datetime, timezone

import numpy as np
import pytest

from risk import RiskConfig, RiskEngine, SymbolSpec, lot_size, metaquotes_spec, server_day, server_week

SPEC = SymbolSpec()
UTC = timezone.utc


def tu(y, m, d, h=12, mi=0) -> int:
    return int(datetime(y, m, d, h, mi, tzinfo=UTC).timestamp())


def test_pip_value_matches_the_broker_spec():
    assert SPEC.pip_value_per_lot == pytest.approx(10.0)
    assert metaquotes_spec().pip_value_per_lot == pytest.approx(10.0)


def test_lot_rounds_down_never_up():
    assert lot_size(10_000, 0.5, 300, SPEC) == 0.01        # 0.0167 -> 0.01
    assert lot_size(10_000, 1.0, 300, SPEC) == 0.03        # 0.0333 -> 0.03
    assert lot_size(14_000, 0.5, 100, SPEC) == 0.07        # exactly 0.07: float noise must not drop it to 0.06
    assert lot_size(6_000, 0.5, 300, SPEC) == 0.01         # exactly the minimum


def test_lot_below_minimum_is_zero_meaning_skip():
    assert lot_size(1_000, 0.5, 300, SPEC) == 0.0          # 0.0017 lots: skipped, never rounded up to 0.01
    assert lot_size(5_999, 0.5, 300, SPEC) == 0.0


def test_lot_never_risks_more_than_the_target():
    rng = random.Random(3)
    for _ in range(5000):
        bal, r, sl = rng.uniform(100, 1e6), rng.choice((0.25, 0.5, 1.0)), rng.uniform(5, 3000)
        lot = lot_size(bal, r, sl, SPEC)
        assert lot * sl * 10.0 <= bal * r / 100 * (1 + 1e-9)


def test_lot_is_capped_at_the_volume_max():
    assert lot_size(1e9, 1.0, 10, SPEC) == 100.0


def test_continuous_lots_have_no_step_and_no_minimum():
    assert lot_size(1_000, 0.5, 300, SPEC, continuous=True) == pytest.approx(5 / 3000)


def test_server_day_and_week_follow_the_broker_clock():
    # winter: server = UTC+2. 21:30 UTC is 23:30 server; 22:30 UTC is 00:30 next server day
    assert server_day(tu(2025, 1, 14, 22, 30)) == server_day(tu(2025, 1, 14, 21, 30)) + 1
    # Monday 00:30 server (Sunday 22:30 UTC) starts a new week; Friday is the same week as Monday
    mon, fri = tu(2025, 1, 12, 22, 30), tu(2025, 1, 17, 12)
    assert server_week(mon) == server_week(fri) == server_week(tu(2025, 1, 12, 21, 30)) + 1


def test_daily_cap_is_hard_including_the_next_trades_risk():
    e = RiskEngine(10_000, RiskConfig(risk_pct=1.0, weekly_cap_pct=None, continuous_lots=True))
    e.book(tu(2025, 1, 14, 9), -100.0)                    # -1% today
    assert e.check(tu(2025, 1, 14, 10), 200).ok            # 1% realised + 0.99% planned <= 2%
    e.book(tu(2025, 1, 14, 11), -99.0)                     # -1.99% today
    d = e.check(tu(2025, 1, 14, 12), 200)
    assert not d.ok and d.reason == "daily_cap"
    assert e.check(tu(2025, 1, 15, 10), 200).ok            # next server day: open again


def test_a_profitable_day_counts_against_its_losses():
    e = RiskEngine(10_000, RiskConfig(risk_pct=1.0, weekly_cap_pct=None, continuous_lots=True))
    e.book(tu(2025, 1, 14, 9), +150.0)
    e.book(tu(2025, 1, 14, 10), -200.0)                    # net -50 today
    assert e.check(tu(2025, 1, 14, 11), 200).ok


def test_weekly_cap_spans_days_and_resets_on_monday():
    e = RiskEngine(10_000, RiskConfig(risk_pct=1.0, daily_cap_pct=None, continuous_lots=True))
    for day in (13, 14, 15):                               # Mon-Wed: -1% each (compounding ignored: fixed $)
        e.book(tu(2025, 1, day, 12), -100.0)
    d = e.check(tu(2025, 1, 16, 12), 200)                  # 3% + 0.97% planned <= 4%? yes
    assert d.ok
    e.book(tu(2025, 1, 16, 13), -100.0)
    d = e.check(tu(2025, 1, 17, 12), 200)
    assert not d.ok and d.reason == "weekly_cap"
    assert e.check(tu(2025, 1, 20, 12), 200).ok            # next Monday


def test_drawdown_kill_stops_until_manual_reset():
    e = RiskEngine(10_000, RiskConfig(daily_cap_pct=None, weekly_cap_pct=None, continuous_lots=True))
    e.book(tu(2025, 1, 6), +1_000.0)                       # peak 11,000
    e.book(tu(2025, 1, 7), -1_600.0)                       # 9,400: -14.5%
    assert e.killed_at is None and e.check(tu(2025, 1, 8), 200).ok
    e.book(tu(2025, 1, 8, 13), -50.0)                      # 9,350 = -15.0% -> kill
    assert e.killed_at is not None
    d = e.check(tu(2025, 2, 3), 200)
    assert not d.ok and d.reason == "dd_kill"
    e.reset_kill()
    assert e.check(tu(2025, 2, 3), 200).ok


def test_max_sl_and_spread_guard_and_news():
    e = RiskEngine(10_000, RiskConfig(max_sl_pips=400, max_spread_pips=8, news_blackout=True))
    assert e.check(tu(2025, 1, 6), 450).reason == "sl_too_wide"
    assert e.check(tu(2025, 1, 6), 300, spread_pips=9).reason == "spread"
    assert e.check(tu(2025, 1, 6), 300, spread_pips=3, in_news=True).reason == "news"
    assert e.check(tu(2025, 1, 6), 300, spread_pips=3).ok
    assert e.counts["ok"] == 1 and len(e.log) == 4


def test_skipped_trade_logged_and_balance_untouched():
    e = RiskEngine(1_000, RiskConfig(risk_pct=0.5))
    t = {"entry_tu": tu(2025, 1, 6), "exit_tu": tu(2025, 1, 7), "sl_pips": 300.0, "r_net": -1.0}
    assert not e.gate(t) and e.balance == 1_000 and e.log[-1]["reason"] == "lot_below_min"


def test_gate_books_pnl_in_money():
    e = RiskEngine(10_000, RiskConfig(risk_pct=1.0))
    t = {"entry_tu": tu(2025, 1, 6), "exit_tu": tu(2025, 1, 7), "sl_pips": 300.0, "r_net": 2.0}
    assert e.gate(t)
    assert t["lot"] == 0.03 and t["risk_money"] == pytest.approx(90.0) and e.balance == pytest.approx(10_180.0)


def test_engine_considers_the_next_signal_after_a_refused_trade():
    from test_engine import bars, cm
    from engine import Engine, Signals
    # signals on bars 0 and 1; trade from bar 0 would be open over bar 2 (no exit until the end)
    b = bars([100] * 6, [100.5] * 6, [99.5] * 6, [100] * 6)
    side = np.zeros(6, np.int8)
    side[[0, 1]] = 1
    s = Signals(name="t", side=side, sl_dist=np.full(6, 5.0))
    calls = []
    gate = lambda t: (calls.append(t["sig_i"]) or len(calls) > 1)        # refuse the first, admit the rest
    trades = Engine(b, cm(), None).run(s, start=0, gate=gate)
    assert calls == [0, 1] and [t["sig_i"] for t in trades] == [1]
    assert Engine(b, cm(), None).run(s, start=0)[0]["sig_i"] == 0        # no gate: the first is taken
