"""
Indicators on closed bars only: every value at index i uses bars 0..i and nothing later.

The Range Filter used by some S2/S4 variants is third-party code and is not included here.


Supertrend: Pine ta.supertrend(factor, atrPeriod) on hl2 with ta.atr (Wilder RMA,
SMA-seeded). Direction is returned as +1 up / -1 down (Pine uses the opposite sign).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

RF_WARMUP = 1000          # bars to discard before using Range Filter values
ST_PERIOD = 10
ST_FACTOR = 3.0
ST_WARMUP = 200


def ema_pine(x: np.ndarray, length: int) -> np.ndarray:
    """Pine ema: alpha = 2/(length+1); seeded with the first non-na input; na stays na."""
    x = np.asarray(x, dtype=float)
    out = np.full(len(x), np.nan)
    a = 2.0 / (length + 1.0)
    prev = np.nan
    for i, v in enumerate(x):
        # sum := na(sum[1]) ? src : alpha*src + (1-alpha)*nz(sum[1]); a na input gives na, then re-seeds
        prev = v if np.isnan(prev) else a * v + (1.0 - a) * prev
        out[i] = prev
    return out


def rma(x: np.ndarray, length: int) -> np.ndarray:
    """Pine ta.rma (Wilder): first value = SMA of the first `length` inputs, then alpha = 1/length."""
    x = np.asarray(x, dtype=float)
    out = np.full(len(x), np.nan)
    if len(x) < length:
        return out
    out[length - 1] = x[:length].mean()
    a = 1.0 / length
    for i in range(length, len(x)):
        out[i] = a * x[i] + (1.0 - a) * out[i - 1]
    return out


def true_range(h: np.ndarray, l: np.ndarray, c: np.ndarray) -> np.ndarray:
    pc = np.r_[np.nan, c[:-1]]
    tr = np.maximum(h - l, np.maximum(np.abs(h - pc), np.abs(l - pc)))
    tr[0] = h[0] - l[0]                       # Pine: na(close[1]) -> high - low
    return tr


def atr(h, l, c, length: int = 14) -> np.ndarray:
    return rma(true_range(np.asarray(h, float), np.asarray(l, float), np.asarray(c, float)), length)


@dataclass
class RangeFilter:
    filt: np.ndarray
    smrng: np.ndarray
    upward: np.ndarray
    downward: np.ndarray
    long_cond: np.ndarray
    short_cond: np.ndarray
    state: np.ndarray       # +1 after a long condition, -1 after a short one, 0 before either
    buy: np.ndarray
    sell: np.ndarray


def range_filter(close: np.ndarray, *args, **kwargs):
    raise NotImplementedError("The Range Filter is third-party code and is not part of this repo.")


@dataclass
class Supertrend:
    line: np.ndarray
    direction: np.ndarray    # +1 up (line below price), -1 down
    flip_up: np.ndarray
    flip_down: np.ndarray


def supertrend(h, l, c, factor: float = ST_FACTOR, period: int = ST_PERIOD) -> Supertrend:
    h, l, c = (np.asarray(v, dtype=float) for v in (h, l, c))
    n = len(c)
    a = atr(h, l, c, period)
    src = (h + l) / 2.0
    upper_raw, lower_raw = src + factor * a, src - factor * a
    upper = np.full(n, np.nan)
    lower = np.full(n, np.nan)
    line = np.full(n, np.nan)
    dirn = np.zeros(n, dtype=int)
    for i in range(n):
        plb = 0.0 if i == 0 or np.isnan(lower[i - 1]) else lower[i - 1]     # nz(lowerBand[1])
        pub = 0.0 if i == 0 or np.isnan(upper[i - 1]) else upper[i - 1]
        pc = c[i - 1] if i > 0 else np.nan
        lb, ub = lower_raw[i], upper_raw[i]
        if not np.isnan(lb):
            lower[i] = lb if (lb > plb or (not np.isnan(pc) and pc < plb)) else plb
        if not np.isnan(ub):
            upper[i] = ub if (ub < pub or (not np.isnan(pc) and pc > pub)) else pub
        if np.isnan(a[i]):
            continue
        if i == 0 or np.isnan(a[i - 1]):
            pine_dir = 1
        elif line[i - 1] == pub:
            pine_dir = -1 if c[i] > upper[i] else 1
        else:
            pine_dir = 1 if c[i] < lower[i] else -1
        line[i] = lower[i] if pine_dir == -1 else upper[i]
        dirn[i] = -pine_dir
    prev = np.r_[0, dirn[:-1]]
    return Supertrend(line, dirn, (dirn == 1) & (prev == -1), (dirn == -1) & (prev == 1))


def donchian(h, l, n: int) -> tuple[np.ndarray, np.ndarray]:
    """Highest high / lowest low of the n bars ENDING at i (inclusive). For a breakout test
    on bar i compare close[i] with the channel of bars ending at i-1."""
    h, l = np.asarray(h, float), np.asarray(l, float)
    hi = np.full(len(h), np.nan)
    lo = np.full(len(l), np.nan)
    for i in range(n - 1, len(h)):
        hi[i] = h[i - n + 1:i + 1].max()
        lo[i] = l[i - n + 1:i + 1].min()
    return hi, lo
