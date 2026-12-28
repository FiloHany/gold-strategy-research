# GoldCore

A research engine that tests gold (XAUUSD) strategies against measured trading costs: spread, slippage and swap.

**Outcome: 341 strategy variants tested on 2008–2024 data, and none passed.** The final holdout period was never opened. Below H4, costs were larger than the edge. The best H4 trend system could not be told apart from luck (White's Reality Check, p = 0.89).

- [STATUS.md](STATUS.md): summary, and how to reproduce the runs
- [REPORT.md](REPORT.md): full report
- `engine.py`, `costs.py`, `risk.py`, `stats.py`: backtester, cost model, risk engine, validation

Price data and the third-party Range Filter behind some S2/S4 variants are not included. This is research code, not financial advice.
