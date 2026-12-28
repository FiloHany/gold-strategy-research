# Capital table (Phase 3)

Neither candidate passed the Phase 2 screen: this table is for planning only.

Stops re-expressed at today's price level ($4,009, the cost model's reference). Lot step and minimum 0.01, $10 per pip per lot (MetaQuotes-Demo XAUUSD spec; recheck on the JustMarkets XAUUSD.m spec before Phase 6). Balances rounded up to $100.

## A: S1_H4_N55-exitatr3_none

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

## B: S1_H4_N55-exitatr3_d1trend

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
