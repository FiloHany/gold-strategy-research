"""
Phase 3 risk engine (capital-agnostic). The backtests use it as Engine.run's gate; the Phase 6
demo runner will call check() before every order and book() when a position closes.

  lot             balance x risk% / (SL pips x value per pip per lot), rounded DOWN to the lot step.
                  Below the broker minimum -> the trade is SKIPPED (never rounded up) and logged.
  daily loss cap  2% of the balance at the start of the server day
  weekly loss cap 4% of the balance at the start of the server week (Monday)
                  A cap is hard: a new trade is refused when the day's (week's) realised loss PLUS
                  the new trade's own planned risk would go past it, so a planned stop never breaks
                  a cap (only slippage beyond the stop can).
  drawdown kill   15% below the highest closed balance: no new trade until reset_kill() (by hand)
  max SL          optional: a stop wider than max_sl_pips is skipped
  spread guard    a fill whose quoted spread is above max_spread_pips is skipped
  news blackout   optional; off unless the strategy's news filter passed (for S1 H4 it did not help)

Balances are closed-trade balances (one position at a time per strategy, so at most one is open).
Day and week boundaries are the broker's (server clock, timeutil), where the daily swap rolls.
"""
from __future__ import annotations

import json
import math
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

import config
from timeutil import utc_to_server

RISK_LEVELS = (0.25, 0.5, 1.0)          # % of balance per trade (spec)
REASONS = ("ok", "dd_kill", "sl_too_wide", "spread", "news", "lot_below_min", "daily_cap", "weekly_cap")


@dataclass(frozen=True)
class SymbolSpec:
    contract_size: float = 100.0
    tick_size: float = 0.01
    tick_value: float = 1.0             # account currency per tick per 1.00 lot
    volume_min: float = 0.01
    volume_step: float = 0.01
    volume_max: float = 100.0
    pip: float = config.PIP

    @property
    def pip_value_per_lot(self) -> float:
        """Account currency per pip per 1.00 lot ($10 for XAUUSD, 100 oz, pip $0.10)."""
        return self.tick_value * self.pip / self.tick_size

    @classmethod
    def from_json(cls, path: Path) -> "SymbolSpec":
        s = json.loads(Path(path).read_text())
        return cls(contract_size=s["trade_contract_size"], tick_size=s["trade_tick_size"], tick_value=s["trade_tick_value"],
                   volume_min=s["volume_min"], volume_step=s["volume_step"], volume_max=s["volume_max"])


def metaquotes_spec() -> SymbolSpec:
    return SymbolSpec.from_json(config.DATA / "specs_MetaQuotes-Demo_XAUUSD.json")


def lot_size(balance: float, risk_pct: float, sl_pips: float, spec: SymbolSpec, continuous: bool = False) -> float:
    """Lots for `risk_pct` of `balance` at a stop `sl_pips` away; 0.0 means skip (below the minimum).
    continuous=True: no lot step and no minimum (capital-agnostic R backtests)."""
    if balance <= 0 or sl_pips <= 0 or not math.isfinite(sl_pips):
        return 0.0
    raw = balance * risk_pct / 100.0 / (sl_pips * spec.pip_value_per_lot)
    if continuous:
        return raw
    steps = math.floor(raw / spec.volume_step + 1e-9)           # 1e-9: float noise only, never a real round-up
    cap = math.floor(spec.volume_max / spec.volume_step + 1e-9)
    lot = round(min(steps, cap) * spec.volume_step, 8)
    return lot if lot >= spec.volume_min - 1e-12 else 0.0


@dataclass(frozen=True)
class RiskConfig:
    risk_pct: float = 0.5
    daily_cap_pct: float | None = 2.0
    weekly_cap_pct: float | None = 4.0
    dd_kill_pct: float | None = 15.0
    max_sl_pips: float | None = None
    max_spread_pips: float | None = 10.0
    news_blackout: bool = False
    continuous_lots: bool = False       # backtests in R: fractional sizing, no lot rounding/minimum

    def without_caps(self) -> "RiskConfig":
        return RiskConfig(risk_pct=self.risk_pct, daily_cap_pct=None, weekly_cap_pct=None, dd_kill_pct=None,
                          max_sl_pips=self.max_sl_pips, max_spread_pips=self.max_spread_pips,
                          news_blackout=self.news_blackout, continuous_lots=self.continuous_lots)


@dataclass
class Decision:
    ok: bool
    reason: str
    lot: float = 0.0
    risk_money: float = 0.0


def server_day(tu: int) -> int:
    return int(utc_to_server(int(tu))) // 86400


def server_week(tu: int) -> int:
    return (server_day(tu) + 3) // 7                            # epoch day 0 is a Thursday -> weeks start Monday


@dataclass
class RiskEngine:
    start_balance: float
    cfg: RiskConfig = field(default_factory=RiskConfig)
    spec: SymbolSpec = field(default_factory=SymbolSpec)

    def __post_init__(self) -> None:
        self.balance = self.peak = float(self.start_balance)
        self.killed_at: int | None = None
        self.ledger: list[tuple[int, float, float]] = []          # (exit_tu, pnl, balance after)
        self.log: list[dict] = []          # every decision (one per signal bar considered), admitted or refused
        self.counts: Counter = Counter()

    # ------------------------------------------------------------------ realised P&L so far
    def _realised_since(self, key_fn, key: int) -> float:
        s = 0.0
        for tu, pnl, _ in reversed(self.ledger):
            if key_fn(tu) != key:
                break
            s += pnl
        return s

    # ------------------------------------------------------------------ decisions
    def check(self, entry_tu: int, sl_pips: float, spread_pips: float | None = None, in_news: bool = False) -> Decision:
        c = self.cfg
        d = self._decide(entry_tu, sl_pips, spread_pips, in_news)
        self.counts[d.reason] += 1
        self.log.append({"entry_tu": int(entry_tu), "sl_pips": round(float(sl_pips), 1), "reason": d.reason,
                         "lot": d.lot, "balance": round(self.balance, 2), "risk_pct": c.risk_pct})
        return d

    def _decide(self, entry_tu, sl_pips, spread_pips, in_news) -> Decision:
        c = self.cfg
        if self.killed_at is not None:
            return Decision(False, "dd_kill")
        if c.max_sl_pips is not None and sl_pips > c.max_sl_pips:
            return Decision(False, "sl_too_wide")
        if c.max_spread_pips is not None and spread_pips is not None and spread_pips > c.max_spread_pips:
            return Decision(False, "spread")
        if c.news_blackout and in_news:
            return Decision(False, "news")
        lot = lot_size(self.balance, c.risk_pct, sl_pips, self.spec, continuous=c.continuous_lots)
        if lot <= 0:
            return Decision(False, "lot_below_min")
        risk_money = lot * sl_pips * self.spec.pip_value_per_lot
        if c.daily_cap_pct is not None:
            today = self._realised_since(server_day, server_day(entry_tu))
            day_start = self.balance - today
            if -today + risk_money > c.daily_cap_pct / 100.0 * day_start + 1e-9:
                return Decision(False, "daily_cap", lot, risk_money)
        if c.weekly_cap_pct is not None:
            week = self._realised_since(server_week, server_week(entry_tu))
            week_start = self.balance - week
            if -week + risk_money > c.weekly_cap_pct / 100.0 * week_start + 1e-9:
                return Decision(False, "weekly_cap", lot, risk_money)
        return Decision(True, "ok", lot, risk_money)

    def book(self, exit_tu: int, pnl: float) -> None:
        """A position closed with net P&L `pnl` (account currency)."""
        self.balance += pnl
        self.peak = max(self.peak, self.balance)
        self.ledger.append((int(exit_tu), float(pnl), self.balance))
        if (self.cfg.dd_kill_pct is not None and self.killed_at is None
                and self.balance <= self.peak * (1.0 - self.cfg.dd_kill_pct / 100.0) + 1e-9):
            self.killed_at = int(exit_tu)

    def reset_kill(self) -> None:
        """Manual reset after a drawdown kill (the user's decision): the peak restarts from here."""
        self.killed_at = None
        self.peak = self.balance

    # ------------------------------------------------------------------ backtest gate
    def gate(self, t: dict) -> bool:
        """Engine.run gate: decides from the fill-time fields, then books the trade's known result."""
        d = self.check(t["entry_tu"], t["sl_pips"], t.get("entry_spread_pips"), t.get("entry_news", False))
        if not d.ok:
            return False
        t["lot"], t["risk_money"] = d.lot, d.risk_money
        t["pnl"] = t["r_net"] * d.risk_money
        t["risk_used_pct"] = 100.0 * d.risk_money / self.balance
        self.book(t["exit_tu"], t["pnl"])
        return True

    # ------------------------------------------------------------------ results
    def max_dd_pct(self) -> float:
        bal = np.r_[self.start_balance, [x[2] for x in self.ledger]]
        peak = np.maximum.accumulate(bal)
        return float(100.0 * np.max(1.0 - bal / peak)) if len(bal) else 0.0

    def summary(self, years: float) -> dict:
        end = self.balance
        cagr = (end / self.start_balance) ** (1.0 / years) - 1.0 if end > 0 and years > 0 else -1.0
        taken = self.counts["ok"]
        considered = sum(self.counts.values())
        return {"start": self.start_balance, "end": round(end, 2), "multiple": round(end / self.start_balance, 3),
                "cagr_pct": round(100.0 * cagr, 2), "max_dd_pct": round(self.max_dd_pct(), 2),
                "taken": taken, "considered": considered,
                **{f"skip_{r}": self.counts[r] for r in REASONS[1:]},
                "killed_at": self.killed_at}
