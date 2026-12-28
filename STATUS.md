# GoldCore — status

**Stopped on 2026-12-23. No strategy passed. Nothing goes to demo or live.**
The full report is in [REPORT.md](REPORT.md).

## What it was

A trading system for gold (XAUUSD) on M5–H4. It was built in gated phases, for demo only,
with hard stops and no grid, martingale or averaging down. The code is in this folder,
with its own local git repo (branch `main`, never pushed).

## What was tested

- **Data:** MetaQuotes-Demo gold from 2004-06-11 on every timeframe, pulled read-only from
  `C:\MT5_v2`. Backtests start in 2008.
  - The server clock is Eastern European time (UTC+2/+3) from 2011-05-28 and Central
    European time before that. It is not New York + 7 h.
- **Splits by date:**
  - development: 2008-01-02 → 2021-04-13;
  - validation: → 2024-02-16;
  - holdout: 2024-02-16 → 2026-12-22, **never opened**.
- **Costs, measured rather than assumed:**
  - entry cost by hour from v1's demo fills (128 buys, 153 sells, split into spread and
    price drift with tick data): a median 3.2 pips per buy, about 7 pips at 13–14 UTC;
  - stop slippage from 18 checked real-broker stops: median 1.8 pips, worst 66 pips;
  - swaps from the demo specs.
  - Passing needed a profit at 1.5× these costs.
- **Strategies:** 5 strategy families × M5/M15/H1/H4 × 4 filters, **289 combinations**,
  then 52 nearby-parameter variants of the two best: **341 trials in all**.
- **Risk engine:**
  - lot sized from risk % and stop distance, rounded down;
  - 2% daily and 4% weekly loss caps;
  - 15% drawdown kill.
- **Validation:** confidence interval, quarters, walk-forward, parameter cube, Monte Carlo,
  deflated Sharpe and White's Reality Check.

## Verdict

- **Below H4, costs win.** On M15 the edge before costs is +0.02–0.06 R per trade, and costs
  take 0.33–0.45 R. H1 loses everywhere.
- **Only H4 trend-following stayed positive.** The best was S1 H4 Donchian 55 with a
  3×ATR trailing stop and a D1 trend filter: +0.157 R per trade at 1.5× costs. But:
  - the 95% interval includes zero;
  - only 48% of quarters were positive;
  - the 10 best trades are worth more than the total;
  - after counting all 341 trials, White's Reality Check gives p = 0.89, so the result can't
    be told apart from luck.
- **Money needed** at today's gold volatility, for 95% of trades to be takeable: about
  $32,000 at 0.5% risk per trade, or $16,000 at 1%.

## How to reproduce

From `source/goldcore/` with the project venv (`../.venv/Scripts/python.exe -B`):
`run_phase2.py` (about 7 minutes) → `phase2_report.py` → `run_phase3.py` → `run_phase4.py`
→ `phase5_report.py`. Tests: `-m pytest -q` (64 tests).

The bars are in `data/`, which is not in git. Re-pulling them needs `C:\MT5_v2` running
(`fetch_data.py`, `coverage.py`).

## Still open

- **Holdout:** still clean, for one future idea. Every new idea adds to the 341 trials
  already counted.
- **JustMarkets demo:** not yet opened. It would give the exact XAUUSD.m specs and show
  whether stops slip there; MetaQuotes-Demo never slips stops.
- **CPI dates:** the BLS CPI schedule page is missing, so the Dec 10, 2026 CPI is not in the
  news calendar.
- **Account numbers:**
  - Since the Step 0 clean-up they are no longer in any committed or untracked file.
    Results label accounts by server, e.g. "MetaQuotes-Demo #1".
  - Commits before that clean-up still contain them. The repo has never been pushed.
  - The raw `data/fills.csv` keeps them, because it needs them to match positions; it is
    git-ignored.
  - The two Phase 1 console logs (`results/*_stdout.txt`) are git-ignored as well.
