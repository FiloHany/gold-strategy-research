# GoldCore — final report (Phase 5)

XAUUSD on M5 to H4, tested 2008-01-02 to 2024-02-16. Report date: 2026-12-23.

**Result: no strategy passed. Nothing goes to a demo forward test.** The holdout period
(2024-02-16 to 2026-12-22) was never opened, so it is still clean for testing a future idea.

---

## 1. The verdict in plain words

We tested 6 trading ideas for gold, in 341 versions in all, on 16 years of prices. Every
backtest paid realistic trading costs, measured from real fills.

- **None of them is good enough to trade.** That includes the best ones.
- **On fast charts (M5, M15 and H1), every idea loses money.** Spreads and slippage cost
  more than the ideas earn.
- **On the 4-hour chart, a simple breakout idea did make a little money.** It buys when the
  price closes above its highest point of the last 55 bars, sells on the mirror signal, and
  follows the trend with a trailing stop. At 0.5% risk per trade, it earned about 1.5% a
  year, with drops of up to 8%.
- **That profit isn't reliable:**
  - **A few trades made all of it.** The 10 best trades out of about 500 brought more than
    the whole profit. Without them, the result is negative.
  - **It loses as often as it wins over three-month periods.** Fewer than half of all
    quarters were profitable.
  - **Luck could produce it.** After trying 341 versions, a result this good is what we
    would expect from luck alone.
  - **The recent years were weaker.** In 2021–24 it earned much less than in 2008–21.
- **Even if it is real, it pays too little.** About 1.5% a year, at today's volatility,
  needs about $32,000 to place the trades properly at 0.5% risk. A bank deposit pays more,
  with no risk.

The recommendation is to **trade none of these, demo included.** Keep the money, and keep
the unopened holdout for a better idea.

> **R** below means "the amount risked on one trade". A trade that hits its stop loses about
> 1 R; +0.10 R per trade means the average trade earned a tenth of what it risked.

![The two nearest candidates](results/figures/equity_candidates.png)

---

## 2. What was built

All code is in `source/goldcore/`, in a local git repo on branch `main` that was never
pushed. 64 automated tests pass.

| Phase | What | Files |
|---|---|---|
| 1 | Full price history; the broker's clock; the real cost of trading measured from fills, ticks and real-broker stop fills | `fetch_data.py`, `coverage.py`, `timeutil.py`, `costs.py`, `ticksplit.py`, `clockcheck.py`, `news.py` |
| 2 | Bar-replay backtest engine and 5 strategy families with 4 optional filters: 289 combinations | `engine.py`, `strategies.py`, `filters.py`, `indicators.py`, `run_phase2.py` |
| 3 | Risk engine and the capital table | `risk.py`, `capital_table.py`, `run_phase3.py` |
| 4 | Validation of the two nearest candidates, rules fixed in advance | `validate.py`, `run_phase4.py` |
| 5 | This report and its figures | `phase5_report.py`, `REPORT.md`, `results/figures/` |

The project rules were kept throughout:

- Demo data only, and no running bot or live account was touched.
- No grid, martingale or averaging down.
- Every trade has a stop from the moment it is filled, with one position at a time.
- The Range Filter used in some S2/S4 variants is third-party code. Its results are listed,
  but the code is not included in this repo.

---

## 3. Data and costs (Phase 1)

### Prices

- **Source:** MetaQuotes-Demo XAUUSD, read from `C:\MT5_v2`, every timeframe from 2004-06.
- **Gaps:** 0.4–0.9% of bars are missing per year from 2013, and 4–6% of M5/M15 bars in
  2010–12. Bars rebuilt from M1 match the terminal's own H1/H4/D1 bars 100%.
- **Server clock:** Eastern European time (UTC+2/+3) since late May 2011, and Central
  European time before that. It is **not** New York + 7 h, which is wrong for about four
  weeks every year. This was proven in every year 2008–2026 from news-release spikes.
- **Splits** by calendar time:

| Split | Dates | Use |
|---|---|---|
| Development | 2008-01-02 → 2021-04-13 | Building and choosing |
| Validation | 2021-04-13 → 2024-02-16 | Checking |
| Holdout | 2024-02-16 → 2026-12-22 | Never opened |

### Costs

Every trade pays three cost levels: **base** (as measured), **stressed** (×1.5) and
**severe** (×2). Passing required profit at stressed costs.

| Cost | Value (pips of $0.10, at a gold price of $4,009) | Measured from |
|---|---|---|
| Market buy | median 3.2, most hours 2.2–5.5; **6.9–7.5 at 13–14 UTC** (US data) | 128 demo buy fills, split with tick data into spread (3.3) and price drift |
| Market sell | at the bid, except a 4.0–4.6 drift at 13–14 UTC | 153 demo sell fills |
| Quoted spread | median 1.8; floor 1.9 in the model | 11 months of ticks |
| Before 2011 | at least 5.5 (no spread recorded then) | 2011 bar median (your decision) |
| Stop slippage | median 1.8, mean 8.6, worst 66.4; mean 28 in news windows | 18 checked real-broker stop fills (JustMarkets, Equiti, OneRoyal) |
| Swap | long −12.6, short −4.6 points per lot per night, Wednesday ×3 | MetaQuotes-Demo spec |
| Commission | 0 | demo deal history |

Older years have costs scaled to the price of the time. A cost is never below the spread
the broker recorded on that bar.

---

## 4. Strategy results (Phase 2)

There were 289 combinations, all on development + validation:

- **S1 Donchian breakout:** N 20/55; exit on a 10/20-bar channel or a 3×ATR trailing stop.
- **S2 trend + pullback:** Range Filter or Supertrend direction, with an EMA20 or Kijun
  pullback.
- **S3 Ichimoku (v1's rules on higher timeframes)** and **S4 confluence** (S3 + Range
  Filter, or S2 + Ichimoku).
- **S5 session-open breakout** (London or New York; 30 or 60 min range; 1R or 2R target).

S1–S4 ran on M15, H1 and H4; S5 ran on M5 and M15. Each ran with no filter and with each
filter (news blackout, session 07–17 UTC, D1 trend, ATR percentile). Filters that helped
were then combined. A setup had to show at least 200 trades and, at stressed costs: a
positive result with a confidence interval above zero, PF ≥ 1.2 and ≥ 70% of quarters
positive. It also needed a drawdown ≤ 15% at 0.5% risk and no loss in ranging markets at
base costs.

**0 of 289 combinations met those conditions.** The best no-filter setup of each strategy
on each timeframe, at stressed costs:

<!-- gen:best_by_tf -->
| strategy | timeframe | best setup (no filter) | trades | R per trade before costs | R per trade after costs | CI 95% | PF | CAGR at 0.5% | max DD at 0.5% |
|---|---|---|---|---|---|---|---|---|---|
| S1 | M15 | N55-exitch20 | 7353 | +0.044 | **-0.287** | -0.333 .. -0.237 | 0.64 | -49.2% | 100.0% |
| S1 | H1 | N55-exitch20 | 1654 | +0.127 | **-0.047** | -0.134 .. +0.050 | 0.93 | -2.8% | 50.7% |
| S1 | H4 | N55-exitatr3 | 495 | +0.213 | **+0.099** | -0.033 .. +0.244 | 1.21 | +1.4% | 8.3% |
| S2 | M15 | trendST-refKIJUN | 13315 | +0.059 | **-0.285** | -0.313 .. -0.256 | 0.61 | -70.1% | 100.0% |
| S2 | H1 | trendST-refKIJUN | 3098 | +0.092 | **-0.079** | -0.137 .. -0.020 | 0.86 | -7.9% | 75.1% |
| S2 | H4 | trendST-refKIJUN | 800 | +0.116 | **+0.001** | -0.098 .. +0.100 | 1.00 | -0.1% | 19.1% |
| S3 | M15 | none | 5431 | +0.020 | **-0.427** | -0.465 .. -0.387 | 0.54 | -51.7% | 100.0% |
| S3 | H1 | none | 1411 | +0.108 | **-0.093** | -0.172 .. -0.018 | 0.88 | -4.2% | 56.7% |
| S3 | H4 | none | 341 | +0.210 | **+0.091** | -0.068 .. +0.241 | 1.14 | +0.9% | 9.7% |
| S4a | M15 | none | 4716 | +0.016 | **-0.409** | -0.451 .. -0.368 | 0.56 | -45.5% | 100.0% |
| S4a | H1 | none | 1255 | +0.111 | **-0.081** | -0.162 .. +0.000 | 0.89 | -3.3% | 52.1% |
| S4a | H4 | none | 303 | +0.211 | **+0.100** | -0.067 .. +0.261 | 1.15 | +0.9% | 9.2% |
| S4b | M15 | none | 12588 | +0.055 | **-0.295** | -0.308 .. -0.281 | 0.35 | -68.6% | 100.0% |
| S4b | H1 | none | 3222 | +0.046 | **-0.110** | -0.138 .. -0.083 | 0.67 | -10.6% | 83.7% |
| S4b | H4 | none | 847 | +0.065 | **-0.020** | -0.071 .. +0.034 | 0.93 | -0.6% | 18.3% |
| S5 | M5 | sessionNY-range_min60-target_R2.0 | 3313 | +0.012 | **-0.096** | -0.122 .. -0.071 | 0.72 | -9.5% | 81.6% |
| S5 | M15 | sessionNY-range_min60-target_R2.0 | 3091 | +0.013 | **-0.083** | -0.110 .. -0.057 | 0.74 | -7.8% | 74.8% |
<!-- /gen:best_by_tf -->

![Edge before and after costs](results/figures/edge_vs_costs.png)

### What the grid showed

- **Costs decide everything below H4.**
  - On M15, the best setups earn only +0.02 to +0.06 R per trade before costs, and costs
    take 0.33–0.45 R.
  - On H1, every setup is negative after costs.
  - The S5 session breakout, the most active idea, earns about +0.01 R before costs. No
    fast strategy beats the costs.
- **Only H4 trend-following stays positive after costs.** All 42 combinations that are
  positive at stressed costs are on H4. S1, S3 and S4a all make about
  +0.10 R per trade, but S3 and S4a turn negative in 2021–24.
- **Supertrend beat the Range Filter** as the trend direction in S2 on every timeframe.
- **Filters:**
  - The ATR-percentile filter helped in 34 of 55 setups.
  - The news blackout made almost no difference.
  - The D1 trend filter hurt M15 and H1 but helped S1 on H4.
  - The 07–17 UTC session filter hurt H4 badly. v1's weak 17–23 UTC hours do not carry
    over to higher timeframes.
- **Long vs short:** S1 is about even. S3 and S4a make nearly all their profit on shorts.

![H4 strategies](results/figures/equity_h4.png)

---

## 5. The two nearest candidates (Phase 4)

On 2026-12-23 you chose to test the two best S1 H4 setups in full, with the holdout kept
closed:

- **A:** Donchian 55, 2×ATR stop, 3×ATR trailing stop.
- **B:** the same, with longs only above the daily EMA200 and shorts only below it.

The rules and every setting were committed before the first run, in commit `203b9ea`.

<!-- gen:candidates -->
| rule | A: S1_H4_N55-exitatr3_none | B: S1_H4_N55-exitatr3_d1trend |
|---|---|---|
| R1 trades >= 200 | pass: 495 | pass: 335 |
| R2 exp > 0 and CI low > 0 (stressed) | **FAIL**: exp +0.099, CI -0.033 .. +0.244 | **FAIL**: exp +0.157, CI -0.025 .. +0.355 |
| R3 PF >= 1.2 (stressed) | pass: 1.21 | pass: 1.32 |
| R4 quarters positive >= 70% | **FAIL**: 49.2% of 65 | **FAIL**: 47.7% of 65 |
| R5 max DD at 0.5% <= 15% | pass: 8.3% | pass: 6.8% |
| R6 walk-forward OOS total R > 0 (stressed) | pass: +13.7 R over 460 trades (exp +0.030); base +29.8 R | pass: +31.5 R over 290 trades (exp +0.108); base +40.0 R |
| R7 all 6 one-step neighbours exp > 0 | pass: 6/6; cube 100% of 27 > 0 | pass: 6/6; cube 100% of 27 > 0 |
| R9 deflated Sharpe >= 0.95 (N = 341) | **FAIL**: DSR 0.000 (SR 0.36/yr; noise max 5.74/yr; PSR(0) 0.938) | **FAIL**: DSR 0.000 (SR 0.43/yr; noise max 5.74/yr; PSR(0) 0.973) |
| R10 holdout, once, net > 0 at base | not run (closed) | not run (closed) |
<!-- /gen:candidates -->

### What passed

- **The walk-forward was positive.** Re-choosing the S1 setup each year from the previous 4
  years still made money out of sample, at stressed costs.
- **Nearby settings work too.** All 27 nearby settings are positive: N 45/55/65, trailing
  stop 2.5/3/3.5×ATR and initial stop 1.5/2/2.5×ATR. The edge is not one lucky setting.
  This, with the walk-forward, is the main hint that H4 gold really trends a little.
- **Drawdown, PF and trade count were within limits.**

### What failed, and why it decides the verdict

- **It isn't statistically significant.** At stressed costs the 95% confidence interval of
  the average trade includes zero. At base costs, only B's interval stays (just) above zero.
- **It is too lumpy.** Only 48–49% of quarters were positive, against the 70% required.
  The profit comes from a few big trends: 2013, 2019–20 and 2023.
- **It doesn't survive the multiple-testing correction.**
  - **Deflated Sharpe ratio: 0.000 for both, against 0.95 needed.** As written, this test is
    distorted: the M15 setups that costs wreck make luck's benchmark look far too high.
  - **The fail holds without that distortion.** Comparing only with the 124 H4 trials, the
    deflated Sharpe is still just 0.05–0.15.
  - **White's Reality Check over all 341 trials gives p = 0.89, against 0.05 needed.** The
    same check on volatility-scaled series gives p = 0.60, and p = 0.25 for H4 only. The best
    of everything tried is not distinguishable from luck.
- **R10, the holdout,** was not run, at your choice. With R2, R4 and R9 failed, opening it
  could not change the verdict.

### Monte Carlo

10,000 reshuffles of the trade order, with and without a random 10% of trades removed:

| Risk per trade | A: worst-5% drawdown | B: worst-5% drawdown | Chance of a 30% drawdown |
|---|---|---|---|
| 0.5% | 16.5% | 13.2% | about 0% |
| 1% | 31% | 25% | 6% (A), 0.6% (B) |

Details: [results/phase4_summary.md](results/phase4_summary.md).

---

## 6. Risk engine and the money needed (Phase 3)

**Risk engine (`risk.py`):**

- **Lot size:** balance × risk% ÷ (stop pips × $10 per lot), rounded **down** to 0.01.
  Below 0.01 lot the trade is skipped and logged, never rounded up.
- **Loss caps:** daily 2%, weekly 4%. They are hard: today's loss plus the new trade's risk
  must fit inside the cap.
- **Drawdown kill:** at 15%, trading stops until a manual reset.
- **Guards:** an optional maximum stop, a spread guard and an optional news blackout.
- **Clock:** days and weeks follow the broker's.
- A refused trade leaves the strategy flat, so its next signal can still be taken.

**What the candidates would have earned** (stressed costs, caps on, lots not rounded):

<!-- gen:risk -->
| candidate | risk per trade | trades | CAGR | max drawdown | money after 16 years | drawdown kill |
|---|---|---|---|---|---|---|
| A | 0.25% | 492 | +0.75% | 4.2% | x 1.13 | not hit |
| A | 0.5% | 492 | +1.47% | 8.3% | x 1.26 | not hit |
| A | 1.0% | 438 | +1.88% | 15.2% | x 1.35 | hit 2022-06-15, trading stopped |
| B | 0.25% | 333 | +0.81% | 3.5% | x 1.14 | not hit |
| B | 0.5% | 333 | +1.59% | 6.8% | x 1.29 | not hit |
| B | 1.0% | 333 | +3.05% | 13.3% | x 1.62 | not hit |
<!-- /gen:risk -->

At 1% risk, A hit the 15% drawdown kill in June 2022 and stopped trading. The daily and
weekly caps almost never bind on H4.

### Capital table

Gold is now about **twice as volatile** as its 2008–24 average, relative to its price. The
median H4 ATR over the last 12 months is 401 pips, about 1% of price. So a 2×ATR stop is
about 800 pips today. The table sizes every past stop to today's price and volatility.
Lots: minimum and step 0.01, at $10 per pip per lot.

<!-- gen:capital -->
| candidate | risk per trade | 95% of trades takeable from | half of trades takeable from | every trade takeable from | lots use >= 90% of the target risk from | typical stop (median / 95th pct) |
|---|---|---|---|---|---|---|
| A | 0.25% | **$64,800** | $32,100 | $128,900 | $170,800 | 802 / 1583 pips |
| A | 0.5% | **$32,400** | $16,100 | $64,500 | $85,400 | 802 / 1583 pips |
| A | 1.0% | **$16,200** | $8,100 | $32,300 | $42,700 | 802 / 1583 pips |
| B | 0.25% | **$63,500** | $32,100 | $133,300 | $175,600 | 802 / 1549 pips |
| B | 0.5% | **$31,800** | $16,100 | $66,700 | $87,800 | 802 / 1549 pips |
| B | 1.0% | **$15,900** | $8,100 | $33,400 | $43,900 | 802 / 1549 pips |
<!-- /gen:capital -->

Rounding lots down also means a small account risks **less** than it means to. At the 95%
balance, the average trade uses only about 72% of the target risk. Full tables:
[results/capital_table.md](results/capital_table.md).

---

## 7. Limits of this study

- **One price feed:** MetaQuotes-Demo. Other brokers' prices differ slightly. The JustMarkets
  XAUUSD.m contract and swaps have not been checked (Phase 6 would have done that).
- **Costs come from 2026 fills,** scaled to older prices. Spreads before 2011 are estimated
  at 5.5 pips.
- **Stop slippage rests on only 18 checked real-broker stops.** Its heavy tail (the three
  largest are 84% of the total) is uncertain.
- **Drawdowns use closed trades.** Dips while a trade is open are not counted, so real
  drawdowns would be somewhat deeper.
- **The news calendar lacks the Dec 10, 2026 CPI.** That date is in the holdout, so it
  doesn't affect these results.
- **None of these limits could turn the verdict into a pass.** Most of them would make
  results worse, not better.

---

## 8. Reproducing it

From `source/goldcore/` with the project venv:

```
../.venv/Scripts/python.exe -B run_phase2.py      # about 7 minutes; trades go to results/trades/ (not in git)
../.venv/Scripts/python.exe -B phase2_report.py
../.venv/Scripts/python.exe -B run_phase3.py
../.venv/Scripts/python.exe -B run_phase4.py
../.venv/Scripts/python.exe -B phase5_report.py   # figures + the tables in this file
../.venv/Scripts/python.exe -B -m pytest -q
```

Phase 1's data scripts need the `C:\MT5_v2` terminal running; the bars they wrote are in
`data/`, which is not in git.

---

## Appendix — every combination tried in Phase 2

All 289 combinations of strategy × timeframe × filter, on development + validation at
stressed costs:

- **CI:** day-block bootstrap.
- **CAGR and max DD at 0.5%:** fixed 0.5% risk per trade, compounded, closed trades.
- **net R base:** the same combination at base costs.
- **fails:** the rules missed. "CI low<=0" means the 95% interval of the average trade
  includes zero; "ranging<0" means it lost in ranging quarters at base costs.

The 52 extra Phase 4 trials (the parameter cubes) are in
[results/phase4_neighbours.csv](results/phase4_neighbours.csv).

<!-- gen:all -->
| combination | trades | win % | avg win / loss R | net R per trade | PF | CI 95% (net) | CAGR at 0.5% | max DD at 0.5% | net R base | fails |
|---|---|---|---|---|---|---|---|---|---|---|
| S1_M15_N20-exitatr3_atrpct | 11365 | 24.8 | +1.48 / -0.90 | -0.311 | 0.54 | -0.335 .. -0.285 | -67.1% | 100.0% | -0.208 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N20-exitatr3_d1trend | 7198 | 24.4 | +1.56 / -0.93 | -0.324 | 0.54 | -0.356 .. -0.289 | -52.1% | 100.0% | -0.208 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N20-exitatr3_news | 14095 | 23.9 | +1.48 / -0.92 | -0.348 | 0.50 | -0.370 .. -0.324 | -78.6% | 100.0% | -0.230 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N20-exitatr3_none | 14281 | 23.9 | +1.50 / -0.92 | -0.343 | 0.51 | -0.365 .. -0.320 | -78.6% | 100.0% | -0.225 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N20-exitatr3_session | 8998 | 24.1 | +1.61 / -0.93 | -0.320 | 0.55 | -0.350 .. -0.287 | -59.6% | 100.0% | -0.207 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N20-exitatr3_session+atrpct | 7846 | 24.8 | +1.59 / -0.92 | -0.298 | 0.57 | -0.328 .. -0.263 | -52.2% | 100.0% | -0.197 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N20-exitch10_atrpct | 11634 | 23.9 | +1.52 / -0.89 | -0.315 | 0.54 | -0.340 .. -0.289 | -68.5% | 100.0% | -0.213 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N20-exitch10_d1trend | 7522 | 23.2 | +1.58 / -0.92 | -0.340 | 0.52 | -0.373 .. -0.306 | -55.3% | 100.0% | -0.220 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N20-exitch10_news | 14613 | 22.9 | +1.54 / -0.91 | -0.351 | 0.50 | -0.374 .. -0.328 | -80.1% | 100.0% | -0.234 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N20-exitch10_none | 14793 | 22.9 | +1.57 / -0.92 | -0.346 | 0.51 | -0.369 .. -0.323 | -80.1% | 100.0% | -0.229 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N20-exitch10_session | 8929 | 23.3 | +1.75 / -0.95 | -0.323 | 0.56 | -0.357 .. -0.289 | -59.8% | 100.0% | -0.214 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N20-exitch10_session+atrpct | 7783 | 24.1 | +1.70 / -0.94 | -0.301 | 0.58 | -0.335 .. -0.267 | -52.4% | 100.0% | -0.203 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N20-exitch20_atrpct | 10141 | 22.3 | +2.06 / -1.00 | -0.313 | 0.60 | -0.349 .. -0.277 | -63.6% | 100.0% | -0.207 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N20-exitch20_d1trend | 6317 | 21.5 | +2.28 / -1.02 | -0.311 | 0.61 | -0.360 .. -0.255 | -46.8% | 100.0% | -0.185 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N20-exitch20_news | 12406 | 21.0 | +2.19 / -1.01 | -0.342 | 0.57 | -0.375 .. -0.308 | -74.1% | 100.0% | -0.221 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N20-exitch20_none | 12549 | 21.0 | +2.22 / -1.02 | -0.337 | 0.58 | -0.370 .. -0.304 | -74.0% | 100.0% | -0.216 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N20-exitch20_session | 8320 | 20.9 | +2.42 / -1.05 | -0.324 | 0.61 | -0.367 .. -0.282 | -57.8% | 100.0% | -0.211 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N20-exitch20_session+atrpct | 7337 | 21.9 | +2.25 / -1.03 | -0.316 | 0.61 | -0.360 .. -0.269 | -52.3% | 100.0% | -0.214 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N55-exitatr3_atrpct | 7139 | 25.8 | +1.51 / -0.90 | -0.280 | 0.58 | -0.312 .. -0.246 | -46.8% | 100.0% | -0.179 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N55-exitatr3_d1trend | 4246 | 25.6 | +1.59 / -0.93 | -0.284 | 0.59 | -0.325 .. -0.238 | -31.8% | 99.8% | -0.170 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N55-exitatr3_news | 8076 | 25.1 | +1.53 / -0.92 | -0.302 | 0.56 | -0.334 .. -0.272 | -53.7% | 100.0% | -0.193 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N55-exitatr3_none | 8210 | 25.2 | +1.56 / -0.92 | -0.298 | 0.57 | -0.329 .. -0.267 | -53.8% | 100.0% | -0.188 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N55-exitatr3_session | 6081 | 24.7 | +1.62 / -0.93 | -0.299 | 0.57 | -0.336 .. -0.261 | -43.7% | 100.0% | -0.190 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N55-exitch10_atrpct | 7241 | 25.0 | +1.58 / -0.90 | -0.283 | 0.58 | -0.317 .. -0.248 | -47.7% | 100.0% | -0.185 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N55-exitch10_d1trend | 4387 | 24.0 | +1.68 / -0.93 | -0.303 | 0.57 | -0.347 .. -0.256 | -34.3% | 99.9% | -0.193 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N55-exitch10_news | 8253 | 24.1 | +1.62 / -0.92 | -0.309 | 0.56 | -0.341 .. -0.276 | -55.4% | 100.0% | -0.202 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N55-exitch10_none | 8383 | 24.2 | +1.65 / -0.93 | -0.304 | 0.57 | -0.336 .. -0.272 | -55.4% | 100.0% | -0.196 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N55-exitch10_session | 6030 | 24.0 | +1.75 / -0.95 | -0.301 | 0.58 | -0.339 .. -0.260 | -43.7% | 100.0% | -0.197 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N55-exitch20_atrpct | 6461 | 23.4 | +2.07 / -1.00 | -0.283 | 0.63 | -0.329 .. -0.231 | -44.3% | 100.0% | -0.180 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N55-exitch20_d1trend | 3786 | 23.0 | +2.31 / -1.03 | -0.260 | 0.67 | -0.327 .. -0.184 | -27.4% | 99.4% | -0.141 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N55-exitch20_news | 7236 | 22.4 | +2.23 / -1.02 | -0.290 | 0.63 | -0.335 .. -0.242 | -49.0% | 100.0% | -0.183 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N55-exitch20_none | 7353 | 22.4 | +2.25 / -1.02 | -0.287 | 0.64 | -0.333 .. -0.237 | -49.2% | 100.0% | -0.179 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_M15_N55-exitch20_session | 5678 | 21.7 | +2.36 / -1.04 | -0.302 | 0.63 | -0.356 .. -0.246 | -42.3% | 100.0% | -0.199 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_H1_N20-exitatr3_atrpct | 2783 | 32.3 | +1.35 / -0.81 | -0.110 | 0.80 | -0.157 .. -0.062 | -9.4% | 81.2% | -0.056 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_H1_N20-exitatr3_d1trend | 1729 | 31.9 | +1.54 / -0.82 | -0.064 | 0.89 | -0.131 .. +0.009 | -3.6% | 56.9% | -0.004 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_H1_N20-exitatr3_news | 3269 | 32.3 | +1.46 / -0.81 | -0.080 | 0.85 | -0.131 .. -0.030 | -8.3% | 81.0% | -0.021 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_H1_N20-exitatr3_none | 3285 | 32.3 | +1.47 / -0.82 | -0.078 | 0.86 | -0.124 .. -0.028 | -8.1% | 80.1% | -0.018 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_H1_N20-exitatr3_session | 2676 | 32.0 | +1.50 / -0.83 | -0.086 | 0.85 | -0.139 .. -0.031 | -7.3% | 77.9% | -0.025 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_H1_N20-exitch10_atrpct | 2929 | 32.0 | +1.27 / -0.76 | -0.110 | 0.79 | -0.157 .. -0.058 | -9.8% | 81.9% | -0.062 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_H1_N20-exitch10_d1trend | 1841 | 31.6 | +1.48 / -0.80 | -0.079 | 0.86 | -0.147 .. -0.004 | -4.7% | 58.5% | -0.023 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_H1_N20-exitch10_news | 3485 | 31.4 | +1.41 / -0.79 | -0.097 | 0.82 | -0.142 .. -0.047 | -10.5% | 85.3% | -0.045 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_H1_N20-exitch10_news+session | 2795 | 31.8 | +1.46 / -0.83 | -0.104 | 0.82 | -0.161 .. -0.048 | -9.1% | 82.7% | -0.053 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_H1_N20-exitch10_none | 3502 | 31.4 | +1.42 / -0.79 | -0.095 | 0.82 | -0.141 .. -0.047 | -10.3% | 85.0% | -0.043 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_H1_N20-exitch10_session | 2808 | 31.9 | +1.47 / -0.84 | -0.102 | 0.82 | -0.155 .. -0.044 | -8.9% | 82.3% | -0.049 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_H1_N20-exitch20_atrpct | 2451 | 29.3 | +1.82 / -0.89 | -0.094 | 0.85 | -0.160 .. -0.028 | -7.4% | 73.5% | -0.041 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_H1_N20-exitch20_d1trend | 1506 | 28.6 | +2.11 / -0.92 | -0.051 | 0.92 | -0.153 .. +0.050 | -2.8% | 51.2% | +0.005 | exp<=0, CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S1_H1_N20-exitch20_news | 2858 | 29.1 | +1.99 / -0.91 | -0.067 | 0.90 | -0.133 .. +0.007 | -6.4% | 72.7% | -0.009 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_H1_N20-exitch20_news+session | 2401 | 29.0 | +1.98 / -0.91 | -0.073 | 0.89 | -0.148 .. +0.003 | -5.9% | 71.7% | -0.014 | exp<=0, CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S1_H1_N20-exitch20_none | 2871 | 29.1 | +2.00 / -0.91 | -0.064 | 0.90 | -0.132 .. +0.006 | -6.3% | 71.9% | -0.007 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_H1_N20-exitch20_session | 2411 | 29.0 | +1.99 / -0.91 | -0.071 | 0.89 | -0.145 .. -0.000 | -5.8% | 71.3% | -0.012 | exp<=0, CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S1_H1_N55-exitatr3_atrpct | 1659 | 32.2 | +1.34 / -0.78 | -0.099 | 0.81 | -0.161 .. -0.037 | -5.1% | 61.9% | -0.043 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_H1_N55-exitatr3_d1trend | 1066 | 32.3 | +1.58 / -0.79 | -0.028 | 0.95 | -0.112 .. +0.064 | -1.1% | 29.4% | +0.036 | exp<=0, CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S1_H1_N55-exitatr3_news | 1878 | 32.4 | +1.45 / -0.79 | -0.064 | 0.88 | -0.125 .. +0.000 | -3.9% | 57.7% | -0.004 | exp<=0, CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S1_H1_N55-exitatr3_news+atrpct | 1651 | 32.2 | +1.34 / -0.78 | -0.098 | 0.81 | -0.157 .. -0.034 | -5.1% | 61.9% | -0.043 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_H1_N55-exitatr3_none | 1888 | 32.3 | +1.45 / -0.79 | -0.067 | 0.88 | -0.128 .. +0.001 | -4.1% | 58.6% | -0.006 | exp<=0, CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S1_H1_N55-exitatr3_session | 1524 | 32.1 | +1.48 / -0.80 | -0.066 | 0.88 | -0.138 .. +0.009 | -3.3% | 48.2% | -0.003 | exp<=0, CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S1_H1_N55-exitch10_atrpct | 1740 | 32.0 | +1.28 / -0.75 | -0.099 | 0.80 | -0.164 .. -0.033 | -5.5% | 62.5% | -0.049 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_H1_N55-exitch10_d1trend | 1130 | 32.4 | +1.51 / -0.79 | -0.047 | 0.91 | -0.135 .. +0.054 | -1.8% | 31.2% | +0.013 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_H1_N55-exitch10_news | 1997 | 31.7 | +1.39 / -0.77 | -0.086 | 0.84 | -0.148 .. -0.023 | -5.5% | 65.1% | -0.033 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_H1_N55-exitch10_news+atrpct | 1733 | 32.0 | +1.27 / -0.75 | -0.099 | 0.81 | -0.160 .. -0.034 | -5.4% | 62.2% | -0.049 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_H1_N55-exitch10_none | 2006 | 31.6 | +1.39 / -0.77 | -0.089 | 0.83 | -0.150 .. -0.020 | -5.7% | 66.0% | -0.035 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_H1_N55-exitch10_session | 1596 | 32.8 | +1.41 / -0.82 | -0.089 | 0.84 | -0.162 .. -0.013 | -4.6% | 58.0% | -0.035 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_H1_N55-exitch20_atrpct | 1465 | 30.6 | +1.74 / -0.88 | -0.075 | 0.88 | -0.160 .. +0.017 | -3.7% | 53.5% | -0.021 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_H1_N55-exitch20_d1trend | 933 | 29.8 | +2.11 / -0.92 | -0.013 | 0.98 | -0.145 .. +0.126 | -0.7% | 29.8% | +0.049 | exp<=0, CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S1_H1_N55-exitch20_news | 1645 | 30.6 | +1.90 / -0.90 | -0.043 | 0.93 | -0.134 .. +0.053 | -2.6% | 50.1% | +0.014 | exp<=0, CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S1_H1_N55-exitch20_news+atrpct | 1458 | 30.8 | +1.74 / -0.88 | -0.073 | 0.88 | -0.161 .. +0.018 | -3.6% | 52.8% | -0.019 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_H1_N55-exitch20_none | 1654 | 30.4 | +1.91 / -0.90 | -0.047 | 0.93 | -0.134 .. +0.050 | -2.8% | 50.7% | +0.011 | exp<=0, CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S1_H1_N55-exitch20_session | 1376 | 30.5 | +1.91 / -0.90 | -0.046 | 0.93 | -0.147 .. +0.055 | -2.3% | 42.5% | +0.013 | exp<=0, CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S1_H4_N20-exitatr3_atrpct | 663 | 35.0 | +1.43 / -0.75 | +0.013 | 1.03 | -0.088 .. +0.118 | +0.2% | 14.3% | +0.050 | CI low<=0, PF<1.2, quarters<70% |
| S1_H4_N20-exitatr3_d1trend | 487 | 36.3 | +1.60 / -0.80 | +0.073 | 1.14 | -0.063 .. +0.231 | +1.0% | 8.5% | +0.109 | CI low<=0, PF<1.2, quarters<70% |
| S1_H4_N20-exitatr3_d1trend+atrpct | 381 | 36.0 | +1.47 / -0.77 | +0.036 | 1.07 | -0.105 .. +0.180 | +0.4% | 12.0% | +0.071 | CI low<=0, PF<1.2, quarters<70% |
| S1_H4_N20-exitatr3_news | 811 | 34.8 | +1.55 / -0.76 | +0.046 | 1.09 | -0.057 .. +0.151 | +1.0% | 11.0% | +0.086 | CI low<=0, PF<1.2, quarters<70% |
| S1_H4_N20-exitatr3_none | 813 | 34.7 | +1.55 / -0.76 | +0.044 | 1.09 | -0.059 .. +0.146 | +1.0% | 11.0% | +0.084 | CI low<=0, PF<1.2, quarters<70% |
| S1_H4_N20-exitatr3_session | 630 | 33.7 | +1.59 / -0.79 | +0.011 | 1.02 | -0.106 .. +0.135 | +0.1% | 15.0% | +0.060 | CI low<=0, PF<1.2, quarters<70% |
| S1_H4_N20-exitch10_atrpct | 707 | 35.8 | +1.20 / -0.71 | -0.024 | 0.95 | -0.112 .. +0.063 | -0.6% | 18.3% | +0.006 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_H4_N20-exitch10_d1trend | 517 | 36.6 | +1.39 / -0.75 | +0.034 | 1.07 | -0.087 .. +0.167 | +0.5% | 12.9% | +0.070 | CI low<=0, PF<1.2, quarters<70% |
| S1_H4_N20-exitch10_news | 871 | 35.7 | +1.34 / -0.71 | +0.020 | 1.04 | -0.069 .. +0.117 | +0.4% | 17.5% | +0.055 | CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S1_H4_N20-exitch10_none | 873 | 35.6 | +1.34 / -0.71 | +0.018 | 1.04 | -0.069 .. +0.111 | +0.4% | 17.5% | +0.054 | CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S1_H4_N20-exitch10_session | 664 | 32.7 | +1.44 / -0.74 | -0.029 | 0.94 | -0.128 .. +0.081 | -0.7% | 19.4% | +0.009 | exp<=0, CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S1_H4_N20-exitch20_atrpct | 581 | 29.9 | +1.88 / -0.87 | -0.046 | 0.93 | -0.181 .. +0.097 | -0.9% | 22.8% | -0.005 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S1_H4_N20-exitch20_d1trend | 413 | 30.8 | +2.13 / -0.90 | +0.029 | 1.05 | -0.158 .. +0.227 | +0.3% | 14.0% | +0.070 | CI low<=0, PF<1.2, quarters<70% |
| S1_H4_N20-exitch20_d1trend+atrpct | 325 | 30.2 | +1.96 / -0.88 | -0.024 | 0.96 | -0.211 .. +0.173 | -0.3% | 18.6% | +0.015 | exp<=0, CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S1_H4_N20-exitch20_news | 694 | 30.3 | +2.08 / -0.89 | +0.011 | 1.02 | -0.117 .. +0.153 | +0.0% | 15.3% | +0.055 | CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S1_H4_N20-exitch20_none | 696 | 30.2 | +2.08 / -0.89 | +0.008 | 1.01 | -0.123 .. +0.145 | -0.0% | 15.3% | +0.052 | CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S1_H4_N20-exitch20_session | 577 | 29.1 | +2.02 / -0.93 | -0.072 | 0.89 | -0.216 .. +0.078 | -1.4% | 27.8% | -0.014 | exp<=0, CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S1_H4_N55-exitatr3_atrpct | 405 | 38.3 | +1.42 / -0.76 | +0.072 | 1.15 | -0.067 .. +0.227 | +0.8% | 10.4% | +0.108 | CI low<=0, PF<1.2, quarters<70% |
| S1_H4_N55-exitatr3_d1trend | 335 | 40.3 | +1.60 / -0.82 | +0.157 | 1.32 | -0.025 .. +0.355 | +1.6% | 6.8% | +0.191 | CI low<=0, quarters<70% |
| S1_H4_N55-exitatr3_d1trend+atrpct | 264 | 40.2 | +1.51 / -0.79 | +0.134 | 1.28 | -0.051 .. +0.325 | +1.0% | 10.7% | +0.164 | CI low<=0, quarters<70% |
| S1_H4_N55-exitatr3_news | 495 | 38.4 | +1.50 / -0.77 | +0.099 | 1.21 | -0.033 .. +0.244 | +1.4% | 8.3% | +0.137 | CI low<=0, quarters<70% |
| S1_H4_N55-exitatr3_none | 495 | 38.4 | +1.50 / -0.77 | +0.099 | 1.21 | -0.033 .. +0.244 | +1.4% | 8.3% | +0.137 | CI low<=0, quarters<70% |
| S1_H4_N55-exitatr3_session | 355 | 36.1 | +1.71 / -0.78 | +0.114 | 1.23 | -0.053 .. +0.297 | +1.2% | 11.7% | +0.164 | CI low<=0, quarters<70% |
| S1_H4_N55-exitch10_atrpct | 433 | 37.0 | +1.27 / -0.73 | +0.010 | 1.02 | -0.113 .. +0.137 | +0.1% | 15.7% | +0.045 | CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S1_H4_N55-exitch10_d1trend | 354 | 38.1 | +1.52 / -0.76 | +0.110 | 1.23 | -0.045 .. +0.276 | +1.1% | 9.1% | +0.142 | CI low<=0, quarters<70% |
| S1_H4_N55-exitch10_d1trend+atrpct | 276 | 39.5 | +1.37 / -0.75 | +0.086 | 1.19 | -0.083 .. +0.259 | +0.7% | 14.6% | +0.116 | CI low<=0, PF<1.2, quarters<70% |
| S1_H4_N55-exitch10_news | 534 | 36.7 | +1.38 / -0.73 | +0.045 | 1.10 | -0.073 .. +0.174 | +0.7% | 12.5% | +0.078 | CI low<=0, PF<1.2, quarters<70% |
| S1_H4_N55-exitch10_none | 534 | 36.7 | +1.38 / -0.73 | +0.045 | 1.10 | -0.073 .. +0.174 | +0.7% | 12.5% | +0.078 | CI low<=0, PF<1.2, quarters<70% |
| S1_H4_N55-exitch10_session | 378 | 33.6 | +1.54 / -0.74 | +0.027 | 1.05 | -0.122 .. +0.176 | +0.2% | 15.0% | +0.060 | CI low<=0, PF<1.2, quarters<70% |
| S1_H4_N55-exitch20_atrpct | 357 | 31.7 | +1.92 / -0.86 | +0.018 | 1.03 | -0.157 .. +0.198 | +0.1% | 12.9% | +0.061 | CI low<=0, PF<1.2, quarters<70% |
| S1_H4_N55-exitch20_d1trend | 290 | 33.1 | +2.14 / -0.91 | +0.102 | 1.17 | -0.122 .. +0.342 | +0.8% | 11.6% | +0.142 | CI low<=0, PF<1.2, quarters<70% |
| S1_H4_N55-exitch20_d1trend+atrpct | 230 | 33.0 | +2.04 / -0.90 | +0.073 | 1.12 | -0.157 .. +0.312 | +0.5% | 15.5% | +0.111 | CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S1_H4_N55-exitch20_news | 429 | 31.9 | +2.02 / -0.88 | +0.050 | 1.08 | -0.125 .. +0.240 | +0.6% | 12.1% | +0.092 | CI low<=0, PF<1.2, quarters<70% |
| S1_H4_N55-exitch20_none | 429 | 31.9 | +2.02 / -0.88 | +0.050 | 1.08 | -0.125 .. +0.240 | +0.6% | 12.1% | +0.092 | CI low<=0, PF<1.2, quarters<70% |
| S1_H4_N55-exitch20_session | 328 | 29.6 | +2.15 / -0.91 | -0.005 | 0.99 | -0.200 .. +0.208 | -0.1% | 19.8% | +0.047 | exp<=0, CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S2_M15_trendRF-refEMA20_atrpct | 24329 | 18.2 | +0.83 / -0.52 | -0.272 | 0.36 | -0.281 .. -0.263 | -87.3% | 100.0% | -0.183 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_M15_trendRF-refEMA20_d1trend | 17046 | 17.4 | +0.86 / -0.55 | -0.305 | 0.33 | -0.316 .. -0.294 | -80.2% | 100.0% | -0.200 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_M15_trendRF-refEMA20_news | 32751 | 17.1 | +0.84 / -0.54 | -0.302 | 0.32 | -0.311 .. -0.294 | -95.4% | 100.0% | -0.201 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_M15_trendRF-refEMA20_none | 33292 | 17.2 | +0.85 / -0.54 | -0.302 | 0.33 | -0.311 .. -0.294 | -95.7% | 100.0% | -0.200 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_M15_trendRF-refEMA20_session | 18362 | 19.6 | +0.87 / -0.55 | -0.275 | 0.38 | -0.286 .. -0.263 | -79.3% | 100.0% | -0.177 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_M15_trendRF-refEMA20_session+atrpct | 15091 | 20.2 | +0.85 / -0.54 | -0.254 | 0.40 | -0.267 .. -0.243 | -69.8% | 100.0% | -0.166 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_M15_trendRF-refKIJUN_atrpct | 18864 | 19.8 | +0.83 / -0.54 | -0.267 | 0.38 | -0.277 .. -0.257 | -79.2% | 100.0% | -0.180 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_M15_trendRF-refKIJUN_d1trend | 12668 | 18.7 | +0.87 / -0.57 | -0.300 | 0.35 | -0.313 .. -0.287 | -69.4% | 100.0% | -0.198 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_M15_trendRF-refKIJUN_news | 24715 | 18.3 | +0.85 / -0.56 | -0.299 | 0.34 | -0.308 .. -0.290 | -90.0% | 100.0% | -0.200 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_M15_trendRF-refKIJUN_none | 25187 | 18.5 | +0.86 / -0.56 | -0.299 | 0.35 | -0.308 .. -0.289 | -90.4% | 100.0% | -0.198 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_M15_trendRF-refKIJUN_session | 15206 | 20.2 | +0.86 / -0.57 | -0.278 | 0.39 | -0.290 .. -0.265 | -73.2% | 100.0% | -0.181 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_M15_trendRF-refKIJUN_session+atrpct | 12817 | 21.0 | +0.85 / -0.55 | -0.256 | 0.41 | -0.269 .. -0.243 | -64.1% | 100.0% | -0.169 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_M15_trendST-refEMA20_atrpct | 11505 | 23.2 | +1.87 / -0.92 | -0.271 | 0.61 | -0.299 .. -0.239 | -62.9% | 100.0% | -0.166 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_M15_trendST-refEMA20_d1trend | 6883 | 22.5 | +2.06 / -0.94 | -0.266 | 0.64 | -0.309 .. -0.224 | -44.3% | 100.0% | -0.145 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_M15_trendST-refEMA20_news | 13779 | 22.0 | +1.94 / -0.93 | -0.296 | 0.59 | -0.324 .. -0.269 | -72.6% | 100.0% | -0.175 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_M15_trendST-refEMA20_none | 13993 | 22.1 | +1.97 / -0.93 | -0.293 | 0.60 | -0.322 .. -0.265 | -72.9% | 100.0% | -0.173 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_M15_trendST-refEMA20_session | 10342 | 21.7 | +2.12 / -0.96 | -0.291 | 0.61 | -0.324 .. -0.256 | -61.6% | 100.0% | -0.175 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_M15_trendST-refKIJUN_atrpct | 10977 | 22.8 | +1.95 / -0.92 | -0.263 | 0.63 | -0.294 .. -0.232 | -60.0% | 100.0% | -0.155 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_M15_trendST-refKIJUN_d1trend | 6535 | 22.1 | +2.13 / -0.93 | -0.256 | 0.65 | -0.297 .. -0.212 | -41.5% | 100.0% | -0.133 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_M15_trendST-refKIJUN_news | 13082 | 21.6 | +2.03 / -0.92 | -0.285 | 0.61 | -0.315 .. -0.257 | -69.5% | 100.0% | -0.164 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_M15_trendST-refKIJUN_none | 13315 | 21.7 | +2.05 / -0.93 | -0.285 | 0.61 | -0.313 .. -0.256 | -70.1% | 100.0% | -0.163 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_M15_trendST-refKIJUN_session | 9854 | 21.7 | +2.15 / -0.95 | -0.278 | 0.63 | -0.312 .. -0.241 | -58.2% | 100.0% | -0.163 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H1_trendRF-refEMA20_atrpct | 5652 | 22.7 | +0.88 / -0.43 | -0.133 | 0.60 | -0.153 .. -0.114 | -21.0% | 97.8% | -0.088 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H1_trendRF-refEMA20_d1trend | 4024 | 23.0 | +0.95 / -0.43 | -0.114 | 0.66 | -0.138 .. -0.090 | -13.5% | 90.8% | -0.064 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H1_trendRF-refEMA20_news | 7849 | 22.3 | +0.94 / -0.43 | -0.124 | 0.63 | -0.141 .. -0.107 | -26.3% | 99.3% | -0.076 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H1_trendRF-refEMA20_news+atrpct | 5624 | 22.8 | +0.87 / -0.43 | -0.132 | 0.60 | -0.149 .. -0.112 | -20.7% | 97.6% | -0.086 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H1_trendRF-refEMA20_none | 7892 | 22.3 | +0.94 / -0.43 | -0.126 | 0.62 | -0.143 .. -0.109 | -26.8% | 99.3% | -0.077 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H1_trendRF-refEMA20_session | 5232 | 23.1 | +0.99 / -0.48 | -0.138 | 0.62 | -0.159 .. -0.114 | -20.2% | 97.4% | -0.088 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H1_trendRF-refKIJUN_atrpct | 4335 | 24.7 | +0.86 / -0.44 | -0.122 | 0.64 | -0.143 .. -0.100 | -15.2% | 93.1% | -0.077 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H1_trendRF-refKIJUN_d1trend | 2781 | 24.5 | +0.95 / -0.44 | -0.102 | 0.70 | -0.133 .. -0.071 | -8.5% | 77.8% | -0.049 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H1_trendRF-refKIJUN_news | 5706 | 23.8 | +0.92 / -0.44 | -0.118 | 0.65 | -0.139 .. -0.099 | -19.1% | 96.7% | -0.070 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H1_trendRF-refKIJUN_none | 5734 | 23.8 | +0.92 / -0.44 | -0.117 | 0.65 | -0.138 .. -0.097 | -19.1% | 96.7% | -0.069 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H1_trendRF-refKIJUN_session | 3632 | 25.4 | +0.94 / -0.49 | -0.128 | 0.65 | -0.154 .. -0.101 | -13.6% | 90.6% | -0.080 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H1_trendST-refEMA20_atrpct | 2778 | 27.6 | +1.73 / -0.83 | -0.126 | 0.79 | -0.182 .. -0.071 | -10.7% | 84.0% | -0.075 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H1_trendST-refEMA20_d1trend | 1721 | 27.4 | +1.87 / -0.85 | -0.109 | 0.82 | -0.190 .. -0.029 | -6.0% | 64.4% | -0.052 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H1_trendST-refEMA20_news | 3242 | 26.9 | +1.88 / -0.84 | -0.112 | 0.82 | -0.167 .. -0.054 | -11.2% | 85.4% | -0.056 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H1_trendST-refEMA20_none | 3254 | 26.9 | +1.88 / -0.84 | -0.112 | 0.82 | -0.166 .. -0.054 | -11.3% | 85.7% | -0.057 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H1_trendST-refEMA20_session | 2815 | 26.6 | +1.91 / -0.88 | -0.134 | 0.79 | -0.198 .. -0.069 | -11.6% | 86.7% | -0.074 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H1_trendST-refKIJUN_atrpct | 2652 | 27.6 | +1.71 / -0.79 | -0.101 | 0.82 | -0.158 .. -0.044 | -8.4% | 76.9% | -0.050 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H1_trendST-refKIJUN_d1trend | 1607 | 27.1 | +1.94 / -0.79 | -0.051 | 0.91 | -0.134 .. +0.039 | -2.9% | 47.0% | +0.003 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H1_trendST-refKIJUN_news | 3086 | 26.9 | +1.87 / -0.80 | -0.078 | 0.87 | -0.133 .. -0.018 | -7.8% | 75.4% | -0.027 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H1_trendST-refKIJUN_news+session | 2611 | 26.0 | +1.93 / -0.81 | -0.099 | 0.84 | -0.165 .. -0.031 | -8.2% | 79.8% | -0.041 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H1_trendST-refKIJUN_none | 3098 | 26.9 | +1.88 / -0.80 | -0.079 | 0.86 | -0.137 .. -0.020 | -7.9% | 75.1% | -0.028 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H1_trendST-refKIJUN_session | 2621 | 26.0 | +1.92 / -0.81 | -0.102 | 0.83 | -0.164 .. -0.038 | -8.5% | 80.1% | -0.043 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H4_trendRF-refEMA20_atrpct | 1459 | 27.0 | +0.82 / -0.37 | -0.048 | 0.82 | -0.083 .. -0.010 | -2.2% | 33.5% | -0.025 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H4_trendRF-refEMA20_d1trend | 1053 | 26.0 | +0.94 / -0.39 | -0.041 | 0.86 | -0.087 .. +0.008 | -1.4% | 26.8% | -0.014 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H4_trendRF-refEMA20_news | 2060 | 26.5 | +0.92 / -0.37 | -0.026 | 0.90 | -0.058 .. +0.008 | -1.7% | 31.4% | -0.002 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H4_trendRF-refEMA20_none | 2066 | 26.5 | +0.92 / -0.37 | -0.028 | 0.90 | -0.059 .. +0.006 | -1.8% | 32.4% | -0.004 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H4_trendRF-refEMA20_session | 1058 | 28.0 | +0.93 / -0.43 | -0.048 | 0.84 | -0.097 .. +0.000 | -1.6% | 28.0% | -0.025 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H4_trendRF-refKIJUN_atrpct | 1066 | 28.5 | +0.79 / -0.40 | -0.062 | 0.78 | -0.104 .. -0.018 | -2.1% | 29.1% | -0.040 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H4_trendRF-refKIJUN_d1trend | 713 | 28.1 | +0.89 / -0.40 | -0.036 | 0.88 | -0.093 .. +0.023 | -0.8% | 13.9% | -0.010 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0 |
| S2_H4_trendRF-refKIJUN_news | 1435 | 29.3 | +0.83 / -0.39 | -0.030 | 0.89 | -0.068 .. +0.009 | -1.4% | 21.4% | -0.007 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H4_trendRF-refKIJUN_none | 1443 | 29.2 | +0.83 / -0.39 | -0.033 | 0.88 | -0.071 .. +0.006 | -1.5% | 22.9% | -0.010 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H4_trendRF-refKIJUN_session | 678 | 31.7 | +0.87 / -0.45 | -0.028 | 0.91 | -0.085 .. +0.032 | -0.6% | 14.2% | -0.003 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0 |
| S2_H4_trendST-refEMA20_atrpct | 689 | 30.6 | +1.74 / -0.80 | -0.019 | 0.97 | -0.129 .. +0.103 | -0.5% | 18.1% | +0.023 | exp<=0, CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S2_H4_trendST-refEMA20_d1trend | 499 | 30.1 | +1.75 / -0.78 | -0.022 | 0.96 | -0.154 .. +0.117 | -0.4% | 20.2% | +0.026 | exp<=0, CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S2_H4_trendST-refEMA20_news | 849 | 31.0 | +1.75 / -0.81 | -0.016 | 0.97 | -0.117 .. +0.087 | -0.6% | 25.9% | +0.029 | exp<=0, CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S2_H4_trendST-refEMA20_news+session+atrpct | 488 | 29.9 | +1.72 / -0.81 | -0.055 | 0.90 | -0.184 .. +0.083 | -0.9% | 23.5% | -0.015 | exp<=0, CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S2_H4_trendST-refEMA20_none | 852 | 30.9 | +1.75 / -0.81 | -0.020 | 0.96 | -0.117 .. +0.081 | -0.7% | 26.6% | +0.025 | exp<=0, CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S2_H4_trendST-refEMA20_session | 680 | 29.9 | +1.76 / -0.85 | -0.069 | 0.88 | -0.181 .. +0.048 | -1.6% | 30.3% | -0.028 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S2_H4_trendST-refKIJUN_atrpct | 637 | 30.6 | +1.82 / -0.76 | +0.030 | 1.06 | -0.090 .. +0.149 | +0.5% | 9.3% | +0.066 | CI low<=0, PF<1.2, quarters<70% |
| S2_H4_trendST-refKIJUN_d1trend | 441 | 29.7 | +1.83 / -0.73 | +0.031 | 1.06 | -0.116 .. +0.164 | +0.3% | 13.8% | +0.083 | CI low<=0, PF<1.2, quarters<70% |
| S2_H4_trendST-refKIJUN_news | 798 | 29.4 | +1.82 / -0.76 | +0.003 | 1.01 | -0.096 .. +0.105 | -0.1% | 18.7% | +0.048 | CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S2_H4_trendST-refKIJUN_none | 800 | 29.4 | +1.82 / -0.76 | +0.001 | 1.00 | -0.098 .. +0.100 | -0.1% | 19.1% | +0.046 | CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S2_H4_trendST-refKIJUN_session | 539 | 29.7 | +1.82 / -0.80 | -0.025 | 0.95 | -0.147 .. +0.103 | -0.5% | 15.9% | +0.025 | exp<=0, CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S2_H4_trendST-refKIJUN_session+d1trend+atrpct | 201 | 32.8 | +1.83 / -0.79 | +0.071 | 1.13 | -0.140 .. +0.300 | +0.4% | 8.2% | +0.109 | CI low<=0, PF<1.2, quarters<70% |
| S3_M15_atrpct | 4253 | 26.2 | +1.99 / -1.22 | -0.379 | 0.58 | -0.421 .. -0.332 | -39.8% | 100.0% | -0.246 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S3_M15_d1trend | 2962 | 25.4 | +1.99 / -1.26 | -0.436 | 0.54 | -0.490 .. -0.383 | -33.3% | 99.9% | -0.269 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S3_M15_news | 5405 | 25.4 | +2.00 / -1.25 | -0.425 | 0.54 | -0.465 .. -0.385 | -51.4% | 100.0% | -0.270 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S3_M15_news+session+atrpct | 2830 | 26.7 | +1.99 / -1.20 | -0.349 | 0.60 | -0.403 .. -0.297 | -26.7% | 99.3% | -0.225 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S3_M15_none | 5431 | 25.4 | +2.00 / -1.25 | -0.427 | 0.54 | -0.465 .. -0.387 | -51.7% | 100.0% | -0.271 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S3_M15_session | 3266 | 25.9 | +1.99 / -1.23 | -0.394 | 0.57 | -0.442 .. -0.345 | -33.2% | 99.9% | -0.246 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S3_H1_atrpct | 1072 | 34.2 | +1.98 / -1.12 | -0.059 | 0.92 | -0.147 .. +0.029 | -2.1% | 41.3% | -0.017 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S3_H1_d1trend | 823 | 33.7 | +1.98 / -1.13 | -0.084 | 0.89 | -0.191 .. +0.021 | -2.3% | 34.5% | -0.039 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S3_H1_news | 1407 | 33.2 | +1.98 / -1.13 | -0.097 | 0.87 | -0.170 .. -0.019 | -4.3% | 57.7% | -0.046 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S3_H1_none | 1411 | 33.3 | +1.98 / -1.13 | -0.093 | 0.88 | -0.172 .. -0.018 | -4.2% | 56.7% | -0.044 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S3_H1_session | 559 | 34.0 | +1.98 / -1.14 | -0.077 | 0.90 | -0.196 .. +0.053 | -1.4% | 23.4% | -0.006 | exp<=0, CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S3_H4_atrpct | 249 | 36.5 | +1.98 / -1.08 | +0.039 | 1.06 | -0.140 .. +0.214 | +0.3% | 10.8% | +0.075 | CI low<=0, PF<1.2, quarters<70% |
| S3_H4_d1trend | 221 | 35.7 | +1.97 / -1.09 | +0.005 | 1.01 | -0.192 .. +0.210 | -0.0% | 10.2% | +0.055 | CI low<=0, PF<1.2, quarters<70% |
| S3_H4_news | 340 | 38.5 | +1.97 / -1.08 | +0.094 | 1.14 | -0.060 .. +0.249 | +0.9% | 9.7% | +0.127 | CI low<=0, PF<1.2, quarters<70% |
| S3_H4_none | 341 | 38.4 | +1.97 / -1.08 | +0.091 | 1.14 | -0.068 .. +0.241 | +0.9% | 9.7% | +0.123 | CI low<=0, PF<1.2, quarters<70% |
| S3_H4_session | 119 | 34.5 | +1.95 / -1.09 | -0.042 | 0.94 | -0.307 .. +0.225 | -0.2% | 9.0% | -0.017 | 119 trades, exp<=0, CI low<=0, PF<1.2, quarters<70% |
| S4a_M15_atrpct | 3732 | 26.8 | +1.99 / -1.21 | -0.352 | 0.60 | -0.400 .. -0.306 | -33.9% | 99.9% | -0.223 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S4a_M15_d1trend | 2578 | 25.6 | +2.00 / -1.25 | -0.419 | 0.55 | -0.474 .. -0.360 | -28.8% | 99.6% | -0.252 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S4a_M15_news | 4693 | 25.7 | +1.99 / -1.24 | -0.409 | 0.56 | -0.451 .. -0.366 | -45.3% | 100.0% | -0.255 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S4a_M15_news+session+atrpct | 2554 | 26.9 | +1.99 / -1.20 | -0.342 | 0.61 | -0.392 .. -0.286 | -24.1% | 98.8% | -0.216 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S4a_M15_none | 4716 | 25.8 | +1.99 / -1.24 | -0.409 | 0.56 | -0.451 .. -0.368 | -45.5% | 100.0% | -0.255 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S4a_M15_session | 2940 | 26.0 | +1.99 / -1.22 | -0.386 | 0.57 | -0.438 .. -0.337 | -30.0% | 99.7% | -0.237 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S4a_H1_atrpct | 972 | 34.4 | +1.98 / -1.12 | -0.053 | 0.93 | -0.143 .. +0.039 | -1.7% | 37.3% | -0.014 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S4a_H1_d1trend | 728 | 34.1 | +1.98 / -1.13 | -0.070 | 0.91 | -0.177 .. +0.035 | -1.7% | 33.0% | -0.029 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S4a_H1_news | 1252 | 33.5 | +1.98 / -1.12 | -0.086 | 0.89 | -0.171 .. -0.007 | -3.5% | 53.2% | -0.045 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S4a_H1_none | 1255 | 33.6 | +1.98 / -1.12 | -0.081 | 0.89 | -0.162 .. +0.000 | -3.3% | 52.1% | -0.043 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S4a_H1_session | 475 | 34.5 | +1.98 / -1.14 | -0.062 | 0.92 | -0.196 .. +0.077 | -1.0% | 21.6% | +0.006 | exp<=0, CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S4a_H1_session+atrpct | 324 | 33.6 | +1.98 / -1.12 | -0.075 | 0.90 | -0.232 .. +0.079 | -0.8% | 18.2% | -0.001 | exp<=0, CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S4a_H4_atrpct | 223 | 36.8 | +1.97 / -1.07 | +0.049 | 1.07 | -0.138 .. +0.251 | +0.3% | 7.6% | +0.086 | CI low<=0, PF<1.2, quarters<70% |
| S4a_H4_d1trend | 198 | 36.9 | +1.97 / -1.08 | +0.044 | 1.06 | -0.157 .. +0.247 | +0.2% | 7.3% | +0.095 | 198 trades, CI low<=0, PF<1.2, quarters<70% |
| S4a_H4_news | 302 | 38.7 | +1.97 / -1.08 | +0.104 | 1.16 | -0.068 .. +0.264 | +0.9% | 9.2% | +0.143 | CI low<=0, PF<1.2, quarters<70% |
| S4a_H4_none | 303 | 38.6 | +1.97 / -1.08 | +0.100 | 1.15 | -0.067 .. +0.261 | +0.9% | 9.2% | +0.139 | CI low<=0, PF<1.2, quarters<70% |
| S4a_H4_session | 109 | 33.9 | +1.95 / -1.08 | -0.054 | 0.92 | -0.307 .. +0.214 | -0.2% | 8.9% | -0.030 | 109 trades, exp<=0, CI low<=0, PF<1.2, quarters<70% |
| S4b_M15_atrpct | 8584 | 17.7 | +0.90 / -0.51 | -0.263 | 0.38 | -0.278 .. -0.247 | -50.6% | 100.0% | -0.171 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S4b_M15_d1trend | 6834 | 17.0 | +0.95 / -0.56 | -0.306 | 0.34 | -0.324 .. -0.287 | -48.0% | 100.0% | -0.197 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S4b_M15_news | 12343 | 17.0 | +0.92 / -0.55 | -0.296 | 0.35 | -0.310 .. -0.283 | -68.0% | 100.0% | -0.189 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S4b_M15_none | 12588 | 17.2 | +0.94 / -0.55 | -0.295 | 0.35 | -0.308 .. -0.281 | -68.6% | 100.0% | -0.187 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S4b_M15_session | 6322 | 19.3 | +0.95 / -0.57 | -0.276 | 0.40 | -0.297 .. -0.256 | -42.0% | 100.0% | -0.170 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S4b_M15_session+atrpct | 4897 | 20.1 | +0.92 / -0.54 | -0.250 | 0.42 | -0.272 .. -0.227 | -31.7% | 99.8% | -0.156 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S4b_H1_atrpct | 2138 | 23.4 | +0.90 / -0.43 | -0.115 | 0.65 | -0.146 .. -0.082 | -7.4% | 71.2% | -0.066 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S4b_H1_d1trend | 1907 | 22.9 | +1.00 / -0.43 | -0.102 | 0.69 | -0.137 .. -0.065 | -5.9% | 63.3% | -0.049 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S4b_H1_news | 3205 | 22.7 | +0.97 / -0.42 | -0.109 | 0.67 | -0.137 .. -0.080 | -10.4% | 83.2% | -0.058 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S4b_H1_news+atrpct | 2129 | 23.4 | +0.90 / -0.42 | -0.113 | 0.65 | -0.145 .. -0.081 | -7.3% | 70.6% | -0.065 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S4b_H1_none | 3222 | 22.6 | +0.98 / -0.43 | -0.110 | 0.67 | -0.138 .. -0.083 | -10.6% | 83.7% | -0.059 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S4b_H1_session | 2308 | 23.5 | +1.02 / -0.47 | -0.116 | 0.68 | -0.151 .. -0.081 | -8.1% | 74.5% | -0.066 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S4b_H4_atrpct | 553 | 27.5 | +0.90 / -0.37 | -0.021 | 0.92 | -0.080 .. +0.043 | -0.4% | 15.3% | +0.003 | exp<=0, CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S4b_H4_d1trend | 531 | 24.5 | +1.00 / -0.38 | -0.045 | 0.85 | -0.107 .. +0.023 | -0.8% | 20.5% | -0.017 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S4b_H4_news | 845 | 25.3 | +1.01 / -0.37 | -0.019 | 0.93 | -0.072 .. +0.038 | -0.5% | 17.6% | +0.007 | exp<=0, CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S4b_H4_none | 847 | 25.4 | +1.01 / -0.37 | -0.020 | 0.93 | -0.071 .. +0.034 | -0.6% | 18.3% | +0.006 | exp<=0, CI low<=0, PF<1.2, quarters<70%, DD>15% |
| S4b_H4_session | 414 | 26.1 | +1.08 / -0.44 | -0.041 | 0.87 | -0.124 .. +0.042 | -0.6% | 14.0% | -0.014 | exp<=0, CI low<=0, PF<1.2, quarters<70% |
| S5_M5_sessionLDN-range_min30-target_R1.0_atrpct | 3656 | 43.2 | +0.92 / -1.07 | -0.209 | 0.66 | -0.241 .. -0.175 | -21.3% | 97.9% | -0.126 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionLDN-range_min30-target_R1.0_d1trend | 2071 | 45.7 | +0.92 / -1.08 | -0.166 | 0.72 | -0.212 .. -0.122 | -10.3% | 82.8% | -0.093 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionLDN-range_min30-target_R1.0_news | 3937 | 43.3 | +0.93 / -1.08 | -0.212 | 0.65 | -0.246 .. -0.181 | -23.0% | 98.6% | -0.126 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionLDN-range_min30-target_R1.0_none | 3937 | 43.3 | +0.93 / -1.08 | -0.212 | 0.65 | -0.246 .. -0.181 | -23.0% | 98.6% | -0.126 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionLDN-range_min30-target_R2.0_atrpct | 3656 | 34.5 | +1.36 / -1.05 | -0.220 | 0.68 | -0.259 .. -0.175 | -22.4% | 98.4% | -0.132 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionLDN-range_min30-target_R2.0_d1trend | 2071 | 36.5 | +1.32 / -1.07 | -0.195 | 0.71 | -0.251 .. -0.142 | -12.0% | 87.4% | -0.094 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionLDN-range_min30-target_R2.0_news | 3937 | 34.6 | +1.37 / -1.06 | -0.219 | 0.69 | -0.259 .. -0.180 | -23.8% | 98.8% | -0.125 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionLDN-range_min30-target_R2.0_none | 3937 | 34.6 | +1.37 / -1.06 | -0.219 | 0.69 | -0.259 .. -0.180 | -23.8% | 98.8% | -0.125 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionLDN-range_min60-target_R1.0_atrpct | 3379 | 43.5 | +0.84 / -0.94 | -0.168 | 0.69 | -0.198 .. -0.135 | -16.3% | 94.4% | -0.109 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionLDN-range_min60-target_R1.0_d1trend | 1944 | 45.3 | +0.82 / -0.95 | -0.147 | 0.72 | -0.190 .. -0.105 | -8.6% | 77.0% | -0.089 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionLDN-range_min60-target_R1.0_news | 3648 | 43.6 | +0.85 / -0.95 | -0.167 | 0.69 | -0.200 .. -0.136 | -17.5% | 95.5% | -0.105 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionLDN-range_min60-target_R1.0_none | 3649 | 43.6 | +0.85 / -0.95 | -0.167 | 0.69 | -0.200 .. -0.137 | -17.5% | 95.5% | -0.105 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionLDN-range_min60-target_R2.0_atrpct | 3379 | 37.3 | +1.06 / -0.94 | -0.192 | 0.67 | -0.228 .. -0.153 | -18.5% | 96.3% | -0.130 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionLDN-range_min60-target_R2.0_d1trend | 1944 | 39.1 | +1.02 / -0.95 | -0.183 | 0.68 | -0.232 .. -0.134 | -10.6% | 83.8% | -0.117 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionLDN-range_min60-target_R2.0_news | 3648 | 37.4 | +1.07 / -0.94 | -0.189 | 0.68 | -0.226 .. -0.151 | -19.5% | 97.0% | -0.124 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionLDN-range_min60-target_R2.0_none | 3649 | 37.4 | +1.08 / -0.94 | -0.188 | 0.68 | -0.225 .. -0.152 | -19.5% | 97.0% | -0.123 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionNY-range_min30-target_R1.0_atrpct | 3811 | 42.3 | +0.74 / -0.78 | -0.139 | 0.69 | -0.165 .. -0.112 | -15.3% | 93.3% | -0.092 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionNY-range_min30-target_R1.0_d1trend | 1934 | 43.0 | +0.71 / -0.76 | -0.125 | 0.71 | -0.163 .. -0.087 | -7.3% | 71.8% | -0.080 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionNY-range_min30-target_R1.0_news | 3821 | 42.2 | +0.74 / -0.78 | -0.140 | 0.69 | -0.168 .. -0.113 | -15.4% | 93.4% | -0.093 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionNY-range_min30-target_R1.0_none | 3829 | 42.2 | +0.74 / -0.78 | -0.140 | 0.69 | -0.166 .. -0.112 | -15.5% | 93.5% | -0.093 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionNY-range_min30-target_R2.0_atrpct | 3811 | 38.9 | +0.87 / -0.78 | -0.138 | 0.71 | -0.167 .. -0.106 | -15.3% | 93.5% | -0.089 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionNY-range_min30-target_R2.0_d1trend | 1934 | 40.3 | +0.84 / -0.76 | -0.113 | 0.75 | -0.156 .. -0.069 | -6.7% | 69.8% | -0.066 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionNY-range_min30-target_R2.0_news | 3821 | 38.8 | +0.87 / -0.78 | -0.140 | 0.71 | -0.170 .. -0.110 | -15.5% | 93.7% | -0.090 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionNY-range_min30-target_R2.0_none | 3829 | 38.8 | +0.87 / -0.78 | -0.139 | 0.71 | -0.170 .. -0.109 | -15.5% | 93.7% | -0.090 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionNY-range_min60-target_R1.0_atrpct | 3284 | 41.0 | +0.56 / -0.56 | -0.102 | 0.69 | -0.125 .. -0.078 | -10.0% | 82.6% | -0.068 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionNY-range_min60-target_R1.0_d1trend | 1746 | 41.2 | +0.55 / -0.55 | -0.096 | 0.70 | -0.128 .. -0.064 | -5.1% | 60.2% | -0.059 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionNY-range_min60-target_R1.0_news | 3305 | 40.8 | +0.56 / -0.56 | -0.104 | 0.69 | -0.127 .. -0.081 | -10.3% | 83.5% | -0.070 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionNY-range_min60-target_R1.0_none | 3313 | 40.9 | +0.56 / -0.56 | -0.103 | 0.69 | -0.127 .. -0.081 | -10.2% | 83.2% | -0.069 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionNY-range_min60-target_R2.0_atrpct | 3284 | 39.7 | +0.62 / -0.57 | -0.094 | 0.72 | -0.120 .. -0.069 | -9.3% | 81.0% | -0.057 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionNY-range_min60-target_R2.0_d1trend | 1746 | 40.3 | +0.62 / -0.55 | -0.082 | 0.75 | -0.117 .. -0.048 | -4.4% | 56.2% | -0.041 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionNY-range_min60-target_R2.0_news | 3305 | 39.6 | +0.62 / -0.57 | -0.096 | 0.72 | -0.123 .. -0.072 | -9.5% | 81.8% | -0.059 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionNY-range_min60-target_R2.0_news+d1trend | 1741 | 40.2 | +0.62 / -0.55 | -0.083 | 0.75 | -0.118 .. -0.047 | -4.5% | 56.5% | -0.042 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M5_sessionNY-range_min60-target_R2.0_none | 3313 | 39.6 | +0.62 / -0.57 | -0.096 | 0.72 | -0.122 .. -0.071 | -9.5% | 81.6% | -0.058 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionLDN-range_min30-target_R1.0_atrpct | 2784 | 43.8 | +0.89 / -1.00 | -0.173 | 0.69 | -0.211 .. -0.136 | -14.1% | 91.5% | -0.106 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionLDN-range_min30-target_R1.0_d1trend | 2029 | 45.0 | +0.89 / -1.04 | -0.172 | 0.70 | -0.215 .. -0.127 | -10.4% | 83.2% | -0.095 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionLDN-range_min30-target_R1.0_d1trend+atrpct | 1463 | 46.1 | +0.88 / -1.00 | -0.136 | 0.75 | -0.188 .. -0.086 | -6.1% | 64.1% | -0.079 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionLDN-range_min30-target_R1.0_news | 3832 | 43.3 | +0.90 / -1.04 | -0.200 | 0.66 | -0.234 .. -0.168 | -21.4% | 98.0% | -0.117 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionLDN-range_min30-target_R1.0_none | 3832 | 43.3 | +0.90 / -1.04 | -0.200 | 0.66 | -0.234 .. -0.168 | -21.4% | 98.0% | -0.117 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionLDN-range_min30-target_R2.0_atrpct | 2784 | 35.8 | +1.22 / -0.99 | -0.200 | 0.69 | -0.245 .. -0.155 | -16.1% | 94.2% | -0.132 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionLDN-range_min30-target_R2.0_d1trend | 2029 | 36.9 | +1.22 / -1.03 | -0.201 | 0.69 | -0.253 .. -0.145 | -12.1% | 87.7% | -0.123 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionLDN-range_min30-target_R2.0_d1trend+atrpct | 1463 | 37.9 | +1.17 / -1.00 | -0.180 | 0.71 | -0.239 .. -0.119 | -8.0% | 74.1% | -0.117 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionLDN-range_min30-target_R2.0_news | 3832 | 35.3 | +1.28 / -1.03 | -0.215 | 0.68 | -0.255 .. -0.176 | -22.9% | 98.5% | -0.134 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionLDN-range_min30-target_R2.0_none | 3832 | 35.3 | +1.28 / -1.03 | -0.215 | 0.68 | -0.255 .. -0.176 | -22.9% | 98.5% | -0.134 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionLDN-range_min60-target_R1.0_atrpct | 2642 | 43.3 | +0.79 / -0.88 | -0.160 | 0.68 | -0.195 .. -0.126 | -12.4% | 88.4% | -0.108 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionLDN-range_min60-target_R1.0_d1trend | 1861 | 44.9 | +0.79 / -0.91 | -0.146 | 0.71 | -0.188 .. -0.105 | -8.2% | 75.1% | -0.093 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionLDN-range_min60-target_R1.0_d1trend+atrpct | 1393 | 45.2 | +0.76 / -0.88 | -0.138 | 0.71 | -0.184 .. -0.090 | -5.9% | 62.6% | -0.093 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionLDN-range_min60-target_R1.0_news | 3470 | 43.4 | +0.81 / -0.91 | -0.164 | 0.68 | -0.195 .. -0.132 | -16.4% | 94.5% | -0.105 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionLDN-range_min60-target_R1.0_none | 3471 | 43.4 | +0.81 / -0.91 | -0.164 | 0.68 | -0.193 .. -0.135 | -16.4% | 94.5% | -0.105 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionLDN-range_min60-target_R2.0_atrpct | 2642 | 38.2 | +0.93 / -0.88 | -0.190 | 0.65 | -0.227 .. -0.148 | -14.6% | 92.2% | -0.137 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionLDN-range_min60-target_R2.0_d1trend | 1861 | 39.1 | +0.95 / -0.92 | -0.187 | 0.67 | -0.236 .. -0.137 | -10.4% | 83.0% | -0.129 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionLDN-range_min60-target_R2.0_news | 3470 | 38.0 | +1.00 / -0.91 | -0.187 | 0.67 | -0.223 .. -0.151 | -18.5% | 96.3% | -0.126 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionLDN-range_min60-target_R2.0_none | 3471 | 38.0 | +1.00 / -0.91 | -0.186 | 0.67 | -0.220 .. -0.149 | -18.4% | 96.3% | -0.126 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionNY-range_min30-target_R1.0_atrpct | 3632 | 42.6 | +0.69 / -0.71 | -0.117 | 0.71 | -0.143 .. -0.091 | -12.5% | 88.6% | -0.076 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionNY-range_min30-target_R1.0_d1trend | 1892 | 42.8 | +0.66 / -0.69 | -0.114 | 0.71 | -0.149 .. -0.078 | -6.5% | 67.7% | -0.074 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionNY-range_min30-target_R1.0_news | 3685 | 42.3 | +0.69 / -0.71 | -0.123 | 0.70 | -0.148 .. -0.097 | -13.2% | 90.0% | -0.081 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionNY-range_min30-target_R1.0_none | 3693 | 42.4 | +0.69 / -0.72 | -0.122 | 0.70 | -0.147 .. -0.097 | -13.2% | 90.0% | -0.080 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionNY-range_min30-target_R2.0_atrpct | 3632 | 39.8 | +0.79 / -0.71 | -0.117 | 0.73 | -0.146 .. -0.087 | -12.5% | 89.3% | -0.075 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionNY-range_min30-target_R2.0_d1trend | 1892 | 40.4 | +0.77 / -0.70 | -0.105 | 0.75 | -0.145 .. -0.064 | -6.1% | 66.5% | -0.067 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionNY-range_min30-target_R2.0_news | 3685 | 39.5 | +0.79 / -0.72 | -0.123 | 0.71 | -0.152 .. -0.093 | -13.4% | 90.7% | -0.081 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionNY-range_min30-target_R2.0_none | 3693 | 39.5 | +0.79 / -0.72 | -0.122 | 0.72 | -0.153 .. -0.094 | -13.3% | 90.7% | -0.080 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionNY-range_min60-target_R1.0_atrpct | 3041 | 41.1 | +0.54 / -0.52 | -0.085 | 0.72 | -0.108 .. -0.063 | -7.8% | 74.6% | -0.058 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionNY-range_min60-target_R1.0_d1trend | 1646 | 40.6 | +0.52 / -0.51 | -0.090 | 0.70 | -0.120 .. -0.061 | -4.6% | 55.7% | -0.062 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionNY-range_min60-target_R1.0_d1trend+atrpct | 1613 | 40.9 | +0.52 / -0.51 | -0.088 | 0.71 | -0.118 .. -0.057 | -4.3% | 54.2% | -0.061 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionNY-range_min60-target_R1.0_news | 3083 | 40.8 | +0.54 / -0.52 | -0.089 | 0.71 | -0.112 .. -0.067 | -8.3% | 76.6% | -0.061 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionNY-range_min60-target_R1.0_none | 3091 | 40.9 | +0.54 / -0.52 | -0.088 | 0.71 | -0.110 .. -0.065 | -8.2% | 76.2% | -0.060 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionNY-range_min60-target_R2.0_atrpct | 3041 | 39.9 | +0.59 / -0.52 | -0.080 | 0.74 | -0.105 .. -0.054 | -7.4% | 72.9% | -0.050 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionNY-range_min60-target_R2.0_d1trend | 1646 | 39.5 | +0.57 / -0.51 | -0.084 | 0.73 | -0.118 .. -0.051 | -4.3% | 54.1% | -0.053 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionNY-range_min60-target_R2.0_news | 3083 | 39.6 | +0.58 / -0.52 | -0.085 | 0.73 | -0.108 .. -0.059 | -7.9% | 75.2% | -0.054 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionNY-range_min60-target_R2.0_news+d1trend | 1641 | 39.5 | +0.57 / -0.51 | -0.086 | 0.72 | -0.119 .. -0.052 | -4.3% | 54.5% | -0.055 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
| S5_M15_sessionNY-range_min60-target_R2.0_none | 3091 | 39.6 | +0.59 / -0.52 | -0.083 | 0.74 | -0.110 .. -0.057 | -7.8% | 74.8% | -0.053 | exp<=0, CI low<=0, PF<1.2, quarters<70%, ranging<0, DD>15% |
<!-- /gen:all -->
