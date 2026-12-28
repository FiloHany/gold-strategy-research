"""GoldCore constants: paths, instrument, data window, splits, cost levels, safety lists."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
RESULTS = ROOT / "results"
SOURCE = ROOT.parent                       # .../Prod_News_Agentic/source (other systems: read only)

# ---------------------------------------------------------------- instrument (MetaQuotes-Demo XAUUSD)
SYMBOL = "XAUUSD"
PIP = 0.10              # $0.10 of gold price, as in v1 and the loser harness
POINT = 0.01            # candle/tick spread fields are in points
CONTRACT = 100.0        # oz per lot

# ---------------------------------------------------------------- data
DATA_TERMINAL = r"C:\MT5_v2\terminal64.exe"        # user, round 4: use MT5_v2, leave MT5_Master alone
JM_DEMO_TERMINAL = r"C:\MT5_JM_Demo\terminal64.exe"   # JustMarkets demo: specs now, Phase 6 later
# Terminals this project must never attach to (bots' and live terminals).
FORBIDDEN_TERMINALS = ("mt5_slave1", "mt5_slave2", "mt5_other", "program files")   # fetch_data.py uses an allow-list
HISTORY_FROM = "2004-01-01"     # pulled and reported for coverage
BACKTEST_FROM = "2008-01-01"    # first bar used by any backtest (user, 2026-12-18)
TIMEFRAMES = ("M1", "M5", "M15", "H1", "H4", "D1")

# ---------------------------------------------------------------- validation split (by calendar time)
SPLIT = {"development": 0.70, "validation": 0.15, "holdout": 0.15}
# Frozen 2026-12-23 from coverage.py (70/15/15 of calendar time 2008-01-02 -> 2026-12-22), UTC dates.
# Nothing may read bars at or after HOLDOUT_START until the single Phase 4 holdout run (data.py guards it).
DEV_START = "2008-01-02"
VAL_START = "2021-04-13"
HOLDOUT_START = "2024-02-16"
WARMUP_FROM = "2007-01-01"      # indicator warm-up only; no trade is taken before DEV_START

# ---------------------------------------------------------------- costs
COST_LEVELS = {"base": 1.0, "stressed": 1.5, "severe": 2.0}
SPREAD_FLOOR_PIPS = 1.9         # observed live median: floor for the base spread at the reference price
PRE2011_BAR_SPREAD_PIPS = 5.5   # user, 2026-12-23: 2008-2010 bars record no spread -> charge the 2011 median
# Median H4 ATR(14) of the last 12 months, measured in Phase 1 for the cost tables (results/cost_tables.md).
# A volatility level only (no strategy result); capital_table.py uses it to size stops at today's volatility.
RECENT_H4_ATR_PIPS = 401.2

# ---------------------------------------------------------------- clocks
LOCAL_TZ = "Africa/Cairo"       # this PC: MT5 log lines are stamped with it
