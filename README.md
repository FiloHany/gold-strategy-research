<img src=".github/banner.svg" width="100%" alt="Gold Strategy Research: 341 gold strategies, tested against real trading costs. None passed. The report shows why.">

# Gold Strategy Research

GoldCore is a research engine for gold (XAUUSD). It asks one question: does this strategy still make money after spread, slippage and swap? Every number below comes from 16 years of data, 2008 to 2024.

## Result

| Question | Answer |
| :-- | :-- |
| Strategies tested | **341 variants** from 5 idea families |
| Passed | **0** |
| Below H4 | Costs were larger than the edge |
| Best candidate | H4 breakout, +0.157 R per trade at 1.5× costs |
| Is it real? | Could be luck: White's Reality Check p = 0.89 |
| Final holdout data | Never opened, still clean for a future idea |

![Equity of the two nearest candidates](results/figures/equity_candidates.png)

## How it works

```mermaid
flowchart LR
  A[Price history] --> B[Bar-replay engine]
  C[Measured costs<br/>spread, slippage, swap] --> B
  B --> D[289 combinations]
  D --> E[Risk engine]
  E --> F[52 neighbour tests<br/>on the two best]
  F --> G{{Validation gates}}
  G -->|none passed| H[Report]
```

- **Costs are measured**, not assumed: taken from real fills and tick data.
- **Rules were fixed before validation**, so the bar could not move afterwards.
- **Validation** covers confidence intervals, walk-forward, parameter neighbours, Monte Carlo, deflated Sharpe and White's Reality Check.

## Project layout

| Path | What it does |
| :-- | :-- |
| `engine.py`, `costs.py` | Backtest engine and cost model |
| `strategies.py`, `filters.py`, `indicators.py` | Strategy families and filters |
| `risk.py`, `capital_table.py` | Lot sizing, loss caps, capital needed |
| `validate.py`, `stats.py` | Statistical validation |
| `results/` | Tables and figures behind the report |

Read [REPORT.md](REPORT.md) for the full study or [STATUS.md](STATUS.md) for the summary.

## Run the tests

```bash
pip install numpy pandas scipy matplotlib pytest
python -m pytest -q
```

43 tests run as they are. 14 more need the price data.

## Not included

- Price data. `fetch_data.py` pulls it from a MetaTrader 5 terminal.
- The Range Filter used by some S2 and S4 variants. It is third-party code, so those variants cannot be re-run here. Their results are listed.

## Disclaimer

Research and educational code, not financial advice. Trading can lose money. Use a demo account.

---

Built by [Filopater Hany](https://github.com/FiloHany) · [LinkedIn](https://linkedin.com/in/filo-hany)
