"""
Strategy candidates S1-S5 (Phase 2 spec). Every function looks only at bars up to and including
the signal bar i (closed); the engine fills at the open of bar i+1.

Fixed choices (not grid parameters, to keep the grid small):
  ATR = Wilder ATR(14); initial stop 2 x ATR for S1/S2/S4b; S3/S4a use v1's stop
  (|close - Kijun| clamped to 0.8..4 x ATR) and v1's 2R target.

S1 Donchian breakout      long: close > highest high of the previous N bars (short mirrored)
                          exit "chM": stop trails to the lowest low of the last M bars
                          exit "atr3": stop trails 3 x ATR below the best high since entry
S2 trend + pullback       trend = Range Filter (23, 2.5) state, or Supertrend (10, 3) for comparison
                          long: trend up, the bar's low touches the reference (EMA20 or Kijun 26)
                          and closes back above it and above the trend line; stop trails the trend line
S3 Ichimoku H-TF          fresh Tenkan/Kijun cross on this bar + close beyond the cloud that sits under
                          price on the chart (spans computed 26 bars earlier) + Chikou: close vs close 26 ago
S4a confluence            S3 signal only when the Range Filter state agrees; S3 exits
S4b confluence            S2 (Range Filter, EMA20) signal only when Ichimoku agrees (Tenkan vs Kijun, close
                          beyond the shifted cloud, Chikou); S2 exits
S5 session-open breakout  London 08:00 Europe/London, New York 09:30 America/New_York; range = first
                          30/60 min; first bar CLOSING beyond the range within 3 h; stop at the other side
                          of the range; target 1R/2R; flat 6 h after the open
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

import indicators as ind
from data import Bars
from engine import Signals

UTC = timezone.utc
ATR_LEN = 14
SL_ATR = 2.0
CHANDELIER = 3.0
ICHI = dict(tenkan=9, kijun=26, span_b=52, shift=26)


_CACHE: dict = {}        # (id(bars), key) -> value; bars come from data.load's cache, so ids are stable


def _cached(b: Bars, key, fn):
    k = (id(b), key)
    if k not in _CACHE:
        _CACHE[k] = fn()
    return _CACHE[k]


def rolling_max(x: np.ndarray, n: int) -> np.ndarray:
    out = np.full(len(x), np.nan)
    if len(x) >= n:
        out[n - 1:] = sliding_window_view(x, n).max(axis=1)
    return out


def rolling_min(x: np.ndarray, n: int) -> np.ndarray:
    out = np.full(len(x), np.nan)
    if len(x) >= n:
        out[n - 1:] = sliding_window_view(x, n).min(axis=1)
    return out


def shift(x: np.ndarray, k: int) -> np.ndarray:
    out = np.full(len(x), np.nan)
    out[k:] = x[:-k]
    return out


def atr(b: Bars) -> np.ndarray:
    return _cached(b, "atr", lambda: ind.atr(b.h, b.l, b.c, ATR_LEN))


def _side(long: np.ndarray, short: np.ndarray) -> np.ndarray:
    s = np.zeros(len(long), np.int8)
    s[np.nan_to_num(long, nan=0).astype(bool)] = 1
    s[np.nan_to_num(short, nan=0).astype(bool)] = -1
    s[np.nan_to_num(long, nan=0).astype(bool) & np.nan_to_num(short, nan=0).astype(bool)] = 0
    return s


# ---------------------------------------------------------------------- S1
def s1_donchian(b: Bars, n: int, exit_mode: str, sl_atr: float = SL_ATR, chandelier: float = CHANDELIER) -> Signals:
    """sl_atr / chandelier: Phase 2 used the defaults; Phase 4's neighbour test moves them one step."""
    a = atr(b)
    hi_prev, lo_prev = shift(rolling_max(b.h, n), 1), shift(rolling_min(b.l, n), 1)
    with np.errstate(invalid="ignore"):
        side = _side(b.c > hi_prev, b.c < lo_prev)
    kw = {}
    if exit_mode.startswith("ch"):
        m = int(exit_mode[2:])
        kw = dict(trail_long=rolling_min(b.l, m), trail_short=rolling_max(b.h, m))
    elif exit_mode == "atr3":                     # name kept from Phase 2: an ATR chandelier, k = `chandelier`
        kw = dict(chandelier_k=chandelier, atr=a)
    else:
        raise ValueError(exit_mode)
    return Signals(name="S1", side=side, sl_dist=sl_atr * a,
                   params={"N": n, "exit": exit_mode, "sl_atr": sl_atr, "chandelier": chandelier}, **kw)


# ---------------------------------------------------------------------- S2
def _trend(b: Bars, kind: str) -> tuple[np.ndarray, np.ndarray]:
    if kind == "RF":
        rf = ind.range_filter(b.c)
        d, line = rf.state.astype(float), rf.filt
        d[:ind.RF_WARMUP] = 0
    elif kind == "ST":
        st = ind.supertrend(b.h, b.l, b.c)
        d, line = st.direction.astype(float), st.line
        d[:ind.ST_WARMUP] = 0
    else:
        raise ValueError(kind)
    return d, line


def trend(b: Bars, kind: str):
    return _cached(b, ("trend", kind), lambda: _trend(b, kind))


def kijun(b: Bars, n: int = ICHI["kijun"]) -> np.ndarray:
    return (rolling_max(b.h, n) + rolling_min(b.l, n)) / 2.0


def reference(b: Bars, ref: str) -> np.ndarray:
    if ref == "EMA20":
        return ind.ema_pine(b.c, 20)
    if ref == "KIJUN":
        return kijun(b)
    raise ValueError(ref)


def s2_pullback(b: Bars, trend_kind: str, ref: str) -> Signals:
    d, line = trend(b, trend_kind)
    r = reference(b, ref)
    with np.errstate(invalid="ignore"):
        long = (d > 0) & (b.l <= r) & (b.c > r) & (b.c > line)
        short = (d < 0) & (b.h >= r) & (b.c < r) & (b.c < line)
    return Signals(name="S2", side=_side(long, short), sl_dist=SL_ATR * atr(b), trail_long=line, trail_short=line,
                   params={"trend": trend_kind, "ref": ref})


# ---------------------------------------------------------------------- S3 / S4
def _ichimoku(b: Bars) -> dict:
    t = (rolling_max(b.h, ICHI["tenkan"]) + rolling_min(b.l, ICHI["tenkan"])) / 2.0
    k = kijun(b)
    span_a = (t + k) / 2.0
    span_b = (rolling_max(b.h, ICHI["span_b"]) + rolling_min(b.l, ICHI["span_b"])) / 2.0
    cloud_a, cloud_b = shift(span_a, ICHI["shift"]), shift(span_b, ICHI["shift"])   # the cloud under price
    with np.errstate(invalid="ignore"):
        top, bot = np.fmax(cloud_a, cloud_b), np.fmin(cloud_a, cloud_b)
        c_back = shift(b.c, ICHI["shift"])
        return {"tenkan": t, "kijun": k, "top": top, "bottom": bot,
                "cross_up": (t > k) & (shift(t, 1) <= shift(k, 1)), "cross_dn": (t < k) & (shift(t, 1) >= shift(k, 1)),
                "bull": (t > k) & (b.c > top) & (b.c > c_back), "bear": (t < k) & (b.c < bot) & (b.c < c_back),
                "chikou_up": b.c > c_back, "chikou_dn": b.c < c_back}


def ichimoku(b: Bars) -> dict:
    return _cached(b, "ichimoku", lambda: _ichimoku(b))


def _v1_stop(b: Bars) -> np.ndarray:
    a, k = atr(b), ichimoku(b)["kijun"]
    return np.clip(np.abs(b.c - k), 0.8 * a, 4.0 * a)


def s3_ichimoku(b: Bars) -> Signals:
    ic = ichimoku(b)
    with np.errstate(invalid="ignore"):
        long = ic["cross_up"] & (b.c > ic["top"]) & ic["chikou_up"]
        short = ic["cross_dn"] & (b.c < ic["bottom"]) & ic["chikou_dn"]
    return Signals(name="S3", side=_side(long, short), sl_dist=_v1_stop(b), tp_r=2.0, params={})


def s4a_s3_with_rf(b: Bars) -> Signals:
    s3 = s3_ichimoku(b)
    d, _ = trend(b, "RF")
    side = np.where(np.sign(d) == s3.side, s3.side, 0).astype(np.int8)
    return Signals(name="S4a", side=side, sl_dist=s3.sl_dist, tp_r=2.0, params={})


def s4b_s2_with_ichimoku(b: Bars) -> Signals:
    s2 = s2_pullback(b, "RF", "EMA20")
    ic = ichimoku(b)
    ok = np.where(s2.side > 0, ic["bull"], np.where(s2.side < 0, ic["bear"], False))
    side = np.where(ok, s2.side, 0).astype(np.int8)
    return Signals(name="S4b", side=side, sl_dist=s2.sl_dist, trail_long=s2.trail_long, trail_short=s2.trail_short,
                   params={"trend": "RF", "ref": "EMA20"})


# ---------------------------------------------------------------------- S5
SESSIONS = {"LDN": ("Europe/London", 8, 0), "NY": ("America/New_York", 9, 30)}
ENTRY_WINDOW_MIN = 180
FLAT_AFTER_MIN = 360


def session_opens_utc(first_tu: int, last_tu: int, session: str) -> np.ndarray:
    zone, hh, mm = SESSIONS[session]
    tz = ZoneInfo(zone)
    d = datetime.fromtimestamp(first_tu, UTC).date()
    end = datetime.fromtimestamp(last_tu, UTC).date()
    out = []
    while d <= end:
        if d.weekday() < 5:
            out.append(int(datetime(d.year, d.month, d.day, hh, mm, tzinfo=tz).timestamp()))
        d += timedelta(days=1)
    return np.array(out, dtype=np.int64)


def s5_session_breakout(b: Bars, session: str, range_min: int, target_r: float) -> Signals:
    n = len(b)
    side = np.zeros(n, np.int8)
    sl_level = np.full(n, np.nan)
    exit_at = np.full(n, -1, dtype=np.int64)
    need = range_min * 60 // b.sec
    for op in session_opens_utc(int(b.tu[0]), int(b.tu[-1]), session):
        r0, r1 = np.searchsorted(b.tu, op), np.searchsorted(b.tu, op + range_min * 60)
        if r1 - r0 != need or b.tu[r0] != op:
            continue                                   # incomplete opening range (holiday / data hole)
        hi, lo = b.h[r0:r1].max(), b.l[r0:r1].min()
        w1 = np.searchsorted(b.tu, op + (range_min + ENTRY_WINDOW_MIN) * 60)
        flat = np.searchsorted(b.tu, op + FLAT_AFTER_MIN * 60)
        for i in range(r1, min(w1, n - 1)):
            if b.c[i] > hi or b.c[i] < lo:
                s = 1 if b.c[i] > hi else -1
                side[i] = s
                sl_level[i] = lo if s > 0 else hi
                exit_at[i] = flat if flat < n else n - 1
                break
    return Signals(name="S5", side=side, sl_level=sl_level, tp_r=target_r, exit_at=exit_at,
                   params={"session": session, "range_min": range_min, "target_R": target_r})
