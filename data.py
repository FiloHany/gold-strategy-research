"""
Backtest inputs: bars per timeframe with UTC times and per-bar spread floors, the M1 path for
intrabar order, news windows and the quarter regime map.

Holdout guard: load() cuts every series at config.HOLDOUT_START. There is no switch to include
the holdout here; the single Phase 4 holdout run gets its own loader with a one-shot lock.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache

import numpy as np

import config
from costs import backtest_bar_spread_pips
from timeutil import server_to_utc

UTC = timezone.utc
TF_SEC = {"M1": 60, "M5": 300, "M15": 900, "H1": 3600, "H4": 14400, "D1": 86400}


def utc_epoch(date: str) -> int:
    return int(datetime.strptime(date, "%Y-%m-%d").replace(tzinfo=UTC).timestamp())


HOLDOUT_UTC = utc_epoch(config.HOLDOUT_START)
DEV_UTC = utc_epoch(config.DEV_START)
VAL_UTC = utc_epoch(config.VAL_START)


@dataclass
class Bars:
    tf: str
    sec: int
    t: np.ndarray          # bar open, server epoch s
    tu: np.ndarray         # bar open, UTC epoch s
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray
    c: np.ndarray
    spread: np.ndarray     # per-bar spread floor, pips (backtest_bar_spread_pips)
    hour: np.ndarray       # UTC hour of the bar open

    def __len__(self) -> int:
        return len(self.t)

    @property
    def first_trade_index(self) -> int:
        return int(np.searchsorted(self.tu, DEV_UTC))


@lru_cache(maxsize=None)
def load(tf: str, warmup_from: str = config.WARMUP_FROM) -> Bars:
    """Bars of `tf` from warmup_from up to (not including) any bar that ends after HOLDOUT_START."""
    z = np.load(config.DATA / f"bars_{tf}.npz")
    t = z["time"].astype(np.int64)
    tu = np.asarray(server_to_utc(t), dtype=np.int64)
    sec = TF_SEC[tf]
    keep = (tu >= utc_epoch(warmup_from)) & (tu + sec <= HOLDOUT_UTC)
    t, tu = t[keep], tu[keep]
    return Bars(tf=tf, sec=sec, t=t, tu=tu, o=z["open"][keep].astype(float), h=z["high"][keep].astype(float),
                l=z["low"][keep].astype(float), c=z["close"][keep].astype(float),
                spread=backtest_bar_spread_pips(t, z["spread"][keep]), hour=((tu % 86400) // 3600).astype(np.int64))


class M1Path:
    """M1 bars (server time, high/low) for resolving which level a bar touched first."""

    def __init__(self) -> None:
        z = np.load(config.DATA / "bars_M1.npz")
        t = z["time"].astype(np.int64)
        tu = np.asarray(server_to_utc(t), dtype=np.int64)
        keep = (tu >= utc_epoch(config.WARMUP_FROM)) & (tu + 60 <= HOLDOUT_UTC)
        self.t = t[keep]
        self.o = z["open"][keep].astype(float)
        self.h = z["high"][keep].astype(float)
        self.l = z["low"][keep].astype(float)

    def between(self, s0: int, s1: int) -> slice:
        """M1 bars with server open time in [s0, s1)."""
        return slice(int(np.searchsorted(self.t, s0)), int(np.searchsorted(self.t, s1)))


@lru_cache(maxsize=1)
def m1_path() -> M1Path:
    return M1Path()


@lru_cache(maxsize=1)
def news_windows() -> np.ndarray:
    """[start, end) UTC epochs of every NFP / CPI / FOMC +-30 min window (unscheduled: whole day)."""
    out = []
    for r in csv.DictReader(open(config.DATA / "news_events.csv", encoding="utf-8")):
        a = datetime.fromisoformat(r["window_start_utc"].replace(" ", "T")).replace(tzinfo=UTC).timestamp()
        b = datetime.fromisoformat(r["window_end_utc"].replace(" ", "T")).replace(tzinfo=UTC).timestamp()
        out.append((int(a), int(b)))
    return np.array(sorted(out), dtype=np.int64).reshape(-1, 2)


def in_windows(tu: np.ndarray, wins: np.ndarray) -> np.ndarray:
    """Boolean per UTC epoch: inside any [start, end) window."""
    tu = np.asarray(tu, dtype=np.int64)
    if not len(wins):
        return np.zeros(len(tu), bool)
    i = np.searchsorted(wins[:, 0], tu, side="right") - 1
    ok = i >= 0
    out = np.zeros(len(tu), bool)
    out[ok] = tu[ok] < wins[i[ok], 1]
    return out


@lru_cache(maxsize=1)
def regime_by_quarter() -> dict[str, str]:
    return {r["quarter"]: r["regime"] for r in csv.DictReader(open(config.RESULTS / "regimes.csv", encoding="utf-8"))}


def quarter_of(tu: int) -> str:
    d = datetime.fromtimestamp(int(tu), UTC)
    return f"{d.year}Q{(d.month - 1) // 3 + 1}"


def split_of(tu: int) -> str:
    if tu < DEV_UTC:
        return "warmup"
    if tu < VAL_UTC:
        return "development"
    if tu < HOLDOUT_UTC:
        return "validation"
    raise RuntimeError("a trade inside the holdout: data.py must never let this happen")
