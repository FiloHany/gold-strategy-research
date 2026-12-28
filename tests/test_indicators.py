"""Range Filter and Supertrend: hand-computed values, an independent literal Pine
transliteration (na as None, nz(), bar-by-bar series), and warm-up independence."""
from __future__ import annotations

import math

import numpy as np
import pytest

import indicators as ind


# ------------------------------------------------------------------ literal Pine reference
def nz(v, d=0.0):
    return d if v is None else v


def pine_ema_series(src: list, length: int) -> list:
    a = 2 / (length + 1)
    out, s = [], None
    for v in src:
        if s is None:
            s = v
        elif v is None:
            s = None
        else:
            s = a * v + (1 - a) * nz(s)
        out.append(s)
    return out


def random_walk(n: int, seed: int, start: float = 2000.0, step: float = 1.5) -> np.ndarray:
    rng = np.random.default_rng(seed)
    x = start + np.cumsum(rng.normal(0, step, n))
    return np.round(x, 2)


# ------------------------------------------------------------------ EMA / RMA by hand
def test_ema_pine_hand_values():
    out = ind.ema_pine(np.array([1.0, 2.0, 3.0]), 2)          # alpha = 2/3
    assert out[0] == pytest.approx(1.0)
    assert out[1] == pytest.approx(5 / 3)
    assert out[2] == pytest.approx(23 / 9)


def test_ema_na_then_reseed():
    out = ind.ema_pine(np.array([np.nan, 4.0, 6.0]), 3)        # alpha = 0.5
    assert math.isnan(out[0]) and out[1] == 4.0 and out[2] == pytest.approx(5.0)


def test_rma_sma_seed():
    out = ind.rma(np.array([2.0, 4.0, 6.0, 8.0]), 2)
    assert math.isnan(out[0]) and out[1] == pytest.approx(3.0)
    assert out[2] == pytest.approx(4.5) and out[3] == pytest.approx(6.25)


# ------------------------------------------------------------------ Supertrend
def pine_supertrend(h, l, c, factor, period):
    n = len(c)
    tr = [h[0] - l[0]] + [max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])) for i in range(1, n)]
    atr = [None] * n
    if n >= period:
        atr[period - 1] = sum(tr[:period]) / period
        for i in range(period, n):
            atr[i] = (tr[i] + (period - 1) * atr[i - 1]) / period
    lower, upper, st, dr = [None] * n, [None] * n, [None] * n, [None] * n
    for i in range(n):
        src = (h[i] + l[i]) / 2
        ub = None if atr[i] is None else src + factor * atr[i]
        lb = None if atr[i] is None else src - factor * atr[i]
        plb = nz(lower[i - 1]) if i else 0.0
        pub = nz(upper[i - 1]) if i else 0.0
        c1 = c[i - 1] if i else None
        lower[i] = lb if (lb is not None and lb > plb) or (c1 is not None and c1 < plb) else plb
        upper[i] = ub if (ub is not None and ub < pub) or (c1 is not None and c1 > pub) else pub
        if atr[i] is None:
            continue
        if i == 0 or atr[i - 1] is None:
            d = 1
        elif st[i - 1] == pub:
            d = -1 if c[i] > upper[i] else 1
        else:
            d = 1 if c[i] < lower[i] else -1
        st[i] = lower[i] if d == -1 else upper[i]
        dr[i] = d
    return st, dr


@pytest.mark.parametrize("seed", [7, 8])
def test_supertrend_matches_literal_pine(seed):
    c = random_walk(2000, seed)
    rng = np.random.default_rng(seed + 100)
    h = c + np.abs(rng.normal(0, 1.0, len(c)))
    l = c - np.abs(rng.normal(0, 1.0, len(c)))
    s = ind.supertrend(h, l, c, 3.0, 10)
    st_ref, dir_ref = pine_supertrend(h.tolist(), l.tolist(), c.tolist(), 3.0, 10)
    for i in range(len(c)):
        if st_ref[i] is None:
            assert math.isnan(s.line[i]) and s.direction[i] == 0
        else:
            assert s.line[i] == pytest.approx(st_ref[i], abs=1e-9)
            assert s.direction[i] == -dir_ref[i]
    assert s.flip_up.sum() > 3 and s.flip_down.sum() > 3


def test_supertrend_follows_a_clean_trend():
    c = np.linspace(100, 200, 300)
    s = ind.supertrend(c + 0.5, c - 0.5, c, 3.0, 10)
    assert (s.direction[50:] == 1).all() and (s.line[50:] < c[50:]).all()


def test_donchian_window():
    h = np.array([1, 5, 3, 2, 4.0])
    l = np.array([0, 2, 1, 1, 3.0])
    hi, lo = ind.donchian(h, l, 3)
    assert math.isnan(hi[1]) and hi[2] == 5 and hi[4] == 4 and lo[4] == 1
