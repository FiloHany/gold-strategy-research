"""
Optional entry filters (Phase 2 spec), each tested ON vs OFF. A filter only removes signals; it
never changes a trade's exits. All are known at the signal bar's close (no look-ahead).

  news     no entry whose fill bar opens inside an NFP / CPI / FOMC +-30 min window
  session  entries only 07:00-17:00 UTC (London + New York; excludes 17-23 UTC and Asia)
  d1trend  longs only if the last CLOSED D1 bar closed above its EMA(200), shorts only below
  atrpct   no entry while ATR(14) is below its 25th percentile of the last 500 bars (quiet market)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import indicators as ind
from data import Bars, in_windows, load, news_windows
from engine import Signals
from strategies import atr

FILTERS = ("news", "session", "d1trend", "atrpct")
SESSION_UTC = (7, 17)
D1_EMA = 200
ATR_PCT = 0.25
ATR_WINDOW = 500


def _entry_tu(b: Bars) -> np.ndarray:
    """UTC open of the bar after each signal bar (the fill bar); the last bar has none."""
    return np.r_[b.tu[1:], b.tu[-1] + b.sec]


def allowed(b: Bars, name: str) -> tuple[np.ndarray, np.ndarray]:
    """(long_ok, short_ok) per signal bar."""
    n = len(b)
    if name == "news":
        ok = ~in_windows(_entry_tu(b), news_windows())
        return ok, ok
    if name == "session":
        h = (_entry_tu(b) % 86400) // 3600
        ok = (h >= SESSION_UTC[0]) & (h < SESSION_UTC[1])
        return ok, ok
    if name == "d1trend":
        d = load("D1")
        ema = ind.ema_pine(d.c, D1_EMA)
        closed = d.tu + d.sec                                   # D1 bar close (UTC)
        k = np.searchsorted(closed, b.tu + b.sec, side="right") - 1   # last D1 closed by the signal bar's close
        valid = k >= D1_EMA
        kk = np.clip(k, 0, len(d) - 1)
        up = valid & (d.c[kk] > ema[kk])
        dn = valid & (d.c[kk] < ema[kk])
        return up, dn
    if name == "atrpct":
        a = atr(b)
        q = pd.Series(a).rolling(ATR_WINDOW, min_periods=ATR_WINDOW).quantile(ATR_PCT).to_numpy()
        with np.errstate(invalid="ignore"):
            ok = a >= q
        return ok, ok
    raise ValueError(name)


def apply(sig: Signals, b: Bars, names: tuple[str, ...]) -> Signals:
    if not names:
        return sig
    side = sig.side.copy()
    for nm in names:
        lo, so = allowed(b, nm)
        side[(side > 0) & ~lo] = 0
        side[(side < 0) & ~so] = 0
    out = Signals(**{**sig.__dict__, "side": side})
    out.params = {**sig.params, "filters": "+".join(names)}
    return out
