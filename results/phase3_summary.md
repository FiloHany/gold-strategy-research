# Phase 3 - risk engine and capital table (development + validation; holdout closed)

Candidates (user, 2026-12-23; neither passed the Phase 2 screen): **A** S1_H4_N55-exitatr3_none; **B** S1_H4_N55-exitatr3_d1trend.

Risk engine (risk.py): lot = balance x risk% / (stop pips x $10 per lot), rounded down to 0.01; below 0.01 the trade is skipped and logged. Daily loss cap 2% and weekly 4% (hard: realised loss + the new trade's risk must stay inside), 15% drawdown kill until a manual reset, optional max stop, spread guard 10 pips on the modelled quoted spread at each cost level (it refuses a few 2011 entries at stressed costs), news blackout off (the news filter did not help S1 H4 in Phase 2). Closed-trade balances; day and week on the broker's clock.

## 1. Capital-agnostic (fractional lots), 16.1 years 2008-01-02 to 2024-02-16

| cand. | costs | risk | caps | trades | CAGR | max DD | end x start | refused: spread / daily / weekly / kill (signal bars) | killed on |
|---|---|---|---|---|---|---|---|---|---|
| A | base | 0.25% | on | 493 | +1.03% | 4.0% | 1.18 | 0 / 0 / 0 / 0 | - |
| A | base | 0.25% | off | 493 | +1.03% | 4.0% | 1.18 | 0 / 0 / 0 / 0 | - |
| A | base | 0.5% | on | 493 | +2.01% | 7.8% | 1.38 | 0 / 0 / 0 / 0 | - |
| A | base | 0.5% | off | 493 | +2.01% | 7.8% | 1.38 | 0 / 0 / 0 / 0 | - |
| A | base | 1.0% | on | 440 | +2.82% | 15.1% | 1.57 | 0 / 5 / 0 / 185 | 2022-07-03 |
| A | base | 1.0% | off | 493 | +3.87% | 15.1% | 1.85 | 0 / 0 / 0 / 0 | - |
| A | stressed | 0.25% | on | 492 | +0.75% | 4.2% | 1.13 | 10 / 0 / 0 / 0 | - |
| A | stressed | 0.25% | off | 492 | +0.75% | 4.2% | 1.13 | 10 / 0 / 0 / 0 | - |
| A | stressed | 0.5% | on | 492 | +1.47% | 8.3% | 1.26 | 10 / 0 / 0 / 0 | - |
| A | stressed | 0.5% | off | 492 | +1.47% | 8.3% | 1.26 | 10 / 0 / 0 / 0 | - |
| A | stressed | 1.0% | on | 438 | +1.88% | 15.2% | 1.35 | 10 / 5 / 0 / 187 | 2022-06-15 |
| A | stressed | 1.0% | off | 492 | +2.77% | 16.1% | 1.55 | 10 / 0 / 0 / 0 | - |
| B | base | 0.25% | on | 335 | +0.98% | 3.2% | 1.17 | 0 / 0 / 0 / 0 | - |
| B | base | 0.25% | off | 335 | +0.98% | 3.2% | 1.17 | 0 / 0 / 0 / 0 | - |
| B | base | 0.5% | on | 335 | +1.92% | 6.4% | 1.36 | 0 / 0 / 0 / 0 | - |
| B | base | 0.5% | off | 335 | +1.92% | 6.4% | 1.36 | 0 / 0 / 0 / 0 | - |
| B | base | 1.0% | on | 335 | +3.72% | 12.5% | 1.80 | 0 / 0 / 0 / 0 | - |
| B | base | 1.0% | off | 335 | +3.72% | 12.5% | 1.80 | 0 / 0 / 0 / 0 | - |
| B | stressed | 0.25% | on | 333 | +0.81% | 3.5% | 1.14 | 7 / 0 / 0 / 0 | - |
| B | stressed | 0.25% | off | 333 | +0.81% | 3.5% | 1.14 | 7 / 0 / 0 / 0 | - |
| B | stressed | 0.5% | on | 333 | +1.59% | 6.8% | 1.29 | 7 / 0 / 0 / 0 | - |
| B | stressed | 0.5% | off | 333 | +1.59% | 6.8% | 1.29 | 7 / 0 / 0 / 0 | - |
| B | stressed | 1.0% | on | 333 | +3.05% | 13.3% | 1.62 | 7 / 0 / 0 / 0 | - |
| B | stressed | 1.0% | off | 333 | +3.05% | 13.3% | 1.62 | 7 / 0 / 0 / 0 | - |

## 2. Real lots at 0.5% risk, caps on, stressed costs, every stop re-sized to today's price and volatility

| cand. | start balance | trades taken | refused: lot below 0.01 (signal bars) | avg risk really used | CAGR | max DD | end balance |
|---|---|---|---|---|---|---|---|
| A | $10,000 | 46 | 1424 | 0.452% | +1.27% | 2.3% | $12,261 |
| A | $25,000 | 453 | 112 | 0.367% | +1.34% | 6.3% | $30,974 |
| A | $32,400 (95% takeable) | 473 | 59 | 0.386% | +1.03% | 6.4% | $38,205 |
| A | $50,000 | 489 | 13 | 0.418% | +1.31% | 7.5% | $61,711 |
| B | $10,000 | 28 | 1014 | 0.462% | +0.83% | 2.5% | $11,419 |
| B | $25,000 | 312 | 60 | 0.371% | +1.20% | 5.3% | $30,318 |
| B | $31,800 (95% takeable) | 319 | 37 | 0.383% | +1.35% | 5.3% | $39,486 |
| B | $50,000 | 330 | 12 | 0.421% | +1.24% | 6.0% | $61,006 |

## 3. Capital table

Neither candidate passed the Phase 2 screen: this table is for planning only.

Stops re-expressed at today's price level ($4,009, the cost model's reference). Lot step and minimum 0.01, $10 per pip per lot (MetaQuotes-Demo XAUUSD spec; recheck on the JustMarkets XAUUSD.m spec before Phase 6). Balances rounded up to $100.

### A: S1_H4_N55-exitatr3_none

495 dev+val trades. Stop = 2 x ATR(14, H4): median 1.034% of price over 2008-24, 0.977% in 2021-24 (94 trades). Median stop in the pips of its own time: 147.0. "Volatility now" = the 2008-24 stops x 1.94 (median = 2 x 401.2 pips, the last 12 months' H4 ATR from the Phase 1 cost table).

| sample | risk | 95% takeable from | trades takeable there | risk really used there | avg risk used >= 90% from | half takeable from | every trade from | stop pips median / p95 / max |
|---|---|---|---|---|---|---|---|---|
| volatility now | 0.25% | **$64,800** | 95.2% | 71.8% | $170,800 | $32,100 | $128,900 | 802 / 1583 / 3220 |
| volatility now | 0.5% | **$32,400** | 95.2% | 71.8% | $85,400 | $16,100 | $64,500 | 802 / 1583 / 3220 |
| volatility now | 1.0% | **$16,200** | 95.2% | 71.8% | $42,700 | $8,100 | $32,300 | 802 / 1583 / 3220 |
| dev+val | 0.25% | **$33,500** | 95.2% | 71.8% | $88,300 | $16,600 | $66,600 | 414 / 818 / 1664 |
| dev+val | 0.5% | **$16,800** | 95.2% | 71.9% | $44,200 | $8,300 | $33,300 | 414 / 818 / 1664 |
| dev+val | 1.0% | **$8,400** | 95.2% | 71.9% | $22,100 | $4,200 | $16,700 | 414 / 818 / 1664 |
| validation | 0.25% | **$21,100** | 95.7% | 72.4% | $79,500 | $15,700 | $29,200 | 392 / 526 / 728 |
| validation | 0.5% | **$10,600** | 95.7% | 72.1% | $40,600 | $7,900 | $14,600 | 392 / 526 / 728 |
| validation | 1.0% | **$5,300** | 95.7% | 72.1% | $20,300 | $4,000 | $7,300 | 392 / 526 / 728 |

Price sensitivity (0.5% risk, volatility now): gold at $3,000 -> $24,300, gold at $5,000 -> $40,400

### B: S1_H4_N55-exitatr3_d1trend

335 dev+val trades. Stop = 2 x ATR(14, H4): median 1.0% of price over 2008-24, 0.962% in 2021-24 (62 trades). Median stop in the pips of its own time: 141.7. "Volatility now" = the 2008-24 stops x 2.0 (median = 2 x 401.2 pips, the last 12 months' H4 ATR from the Phase 1 cost table).

| sample | risk | 95% takeable from | trades takeable there | risk really used there | avg risk used >= 90% from | half takeable from | every trade from | stop pips median / p95 / max |
|---|---|---|---|---|---|---|---|---|
| volatility now | 0.25% | **$63,500** | 95.2% | 71.8% | $175,600 | $32,100 | $133,300 | 802 / 1549 / 3330 |
| volatility now | 0.5% | **$31,800** | 95.2% | 72.0% | $87,800 | $16,100 | $66,700 | 802 / 1549 / 3330 |
| volatility now | 1.0% | **$15,900** | 95.2% | 72.0% | $43,900 | $8,100 | $33,400 | 802 / 1549 / 3330 |
| dev+val | 0.25% | **$31,700** | 95.2% | 71.9% | $87,800 | $16,100 | $66,600 | 401 / 774 / 1664 |
| dev+val | 0.5% | **$15,900** | 95.2% | 71.9% | $43,900 | $8,100 | $33,300 | 401 / 774 / 1664 |
| dev+val | 1.0% | **$8,000** | 95.2% | 71.6% | $22,100 | $4,100 | $16,700 | 401 / 774 / 1664 |
| validation | 0.25% | **$21,600** | 95.2% | 71.7% | $64,900 | $15,500 | $29,200 | 386 / 538 / 728 |
| validation | 0.5% | **$10,800** | 95.2% | 71.7% | $32,500 | $7,800 | $14,600 | 386 / 538 / 728 |
| validation | 1.0% | **$5,400** | 95.2% | 71.7% | $16,300 | $3,900 | $7,300 | 386 / 538 / 728 |

Price sensitivity (0.5% risk, volatility now): gold at $3,000 -> $23,800, gold at $5,000 -> $39,600

Margin is not the limit at these sizes: 0.01 lot is 1 oz (about $4,000 notional), about $40 of margin at 1:100.
