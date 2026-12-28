"""
The two S1 H4 setups the user chose on 2026-12-23 for Phase 3 and the Phase 4 checks. Neither passed
the Phase 2 screen; they are the nearest candidates. The holdout stays closed (data.load cuts it).

  A  S1_H4_N55-exitatr3_none      Donchian 55 breakout, 2 x ATR stop, 3 x ATR chandelier trail
  B  S1_H4_N55-exitatr3_d1trend   the same, longs only above / shorts only below the D1 EMA(200)
"""
from __future__ import annotations

import json

import config
import data
import filters as F
import strategies as S
from costs import CostModel
from engine import Engine

CANDIDATES = {
    "A": {"combo": "S1_H4_N55-exitatr3_none", "tf": "H4", "n": 55, "exit_mode": "atr3", "filters": ()},
    "B": {"combo": "S1_H4_N55-exitatr3_d1trend", "tf": "H4", "n": 55, "exit_mode": "atr3", "filters": ("d1trend",)},
}
YEARS_DEV_VAL = (data.HOLDOUT_UTC - data.DEV_UTC) / (365.25 * 86400)

_ENGINES: dict = {}


def cost_model(level: str = "base") -> CostModel:
    return CostModel(**json.loads((config.RESULTS / "cost_model.json").read_text())).with_level(level)


def engine(tf: str, level: str) -> Engine:
    if (tf, level) not in _ENGINES:
        _ENGINES[(tf, level)] = Engine(data.load(tf), cost_model(level), data.m1_path())
    return _ENGINES[(tf, level)]


def signals(key: str, n: int | None = None, exit_mode: str | None = None, sl_atr: float = S.SL_ATR,
            chandelier: float = S.CHANDELIER):
    c = CANDIDATES[key]
    b = data.load(c["tf"])
    sig = S.s1_donchian(b, n or c["n"], exit_mode or c["exit_mode"], sl_atr=sl_atr, chandelier=chandelier)
    return F.apply(sig, b, c["filters"])


def trades(key: str, level: str, gate=None, **params) -> list[dict]:
    """All dev+val trades of candidate `key` (optionally with changed S1 parameters) at a cost level."""
    return engine(CANDIDATES[key]["tf"], level).run(signals(key, **params), gate=gate)
