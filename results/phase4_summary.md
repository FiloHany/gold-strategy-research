# Phase 4 - validation of the two S1 H4 candidates (development + validation; holdout CLOSED)

Rules and settings were fixed in run_phase4.py and committed before the first run.

## A: S1_H4_N55-exitatr3_none

**Verdict: FAILS** (5 of 8 rules pass; R8 is reported only, R10 the holdout is not run).

| rule | value | pass |
|---|---|---|
| R1 trades >= 200 | 495 | yes |
| R2 exp > 0 and CI low > 0 (stressed) | exp +0.099, CI -0.033 .. +0.244 | **no** |
| R3 PF >= 1.2 (stressed) | 1.21 | yes |
| R4 quarters positive >= 70% | 49.2% of 65 | **no** |
| R5 max DD at 0.5% <= 15% | 8.3% | yes |
| R6 walk-forward OOS total R > 0 (stressed) | +13.7 R over 460 trades (exp +0.030); base +29.8 R | yes |
| R7 all 6 one-step neighbours exp > 0 | 6/6; cube 100% of 27 > 0 | yes |
| R9 deflated Sharpe >= 0.95 (N = 341) | DSR 0.000 (SR 0.36/yr; noise max 5.74/yr; PSR(0) 0.938) | **no** |

Costs: base exp +0.137 (CI -0.004 .. +0.284, PF 1.30); stressed exp +0.099 (CI -0.033 .. +0.244, PF 1.21); severe exp +0.062 (CI -0.068 .. +0.200, PF 1.13).
Development exp +0.118 (401 trades), validation +0.021 (94). Long +0.143 (274), short +0.046 (221). Ranging quarters at base +0.132 (335 trades).
Sum +49.2 R; the 10 best trades +72.9 R; without them -23.7 R.
Per year (stressed, trades / R): 2008 30/+9.0, 2009 30/+2.2, 2010 32/-6.6, 2011 35/+2.4, 2012 31/-4.3, 2013 27/+14.8, 2014 35/-0.7, 2015 30/+1.1, 2016 30/+2.5, 2017 33/+7.3, 2018 28/-2.6, 2019 27/+11.3, 2020 23/+14.0, 2021 36/-11.3, 2022 31/+0.4, 2023 32/+13.8, 2024 5/-4.2.

Walk-forward picks (train total R -> test trades / R, stressed): 2012 N20-atr3 (+17.0 -> 55/-7.5), 2013 N55-ch10 (+2.6 -> 26/+17.2), 2014 N55-ch10 (+18.8 -> 37/-1.4), 2015 N55-ch10 (+21.6 -> 33/-0.8), 2016 N55-ch10 (+17.3 -> 32/+0.9), 2017 N20-atr3 (+23.2 -> 49/+7.9), 2018 N20-ch20 (+23.4 -> 46/-20.4), 2019 N55-atr3 (+8.3 -> 27/+11.3), 2020 N20-atr3 (+20.3 -> 51/+7.7), 2021 N55-atr3 (+29.9 -> 36/-11.3), 2022 N55-atr3 (+11.3 -> 31/+0.4), 2023 N55-atr3 (+14.4 -> 32/+13.8), 2024 N55-atr3 (+16.9 -> 5/-4.2).

Parameter cube (stressed dev+val expectancy; rows N, columns chandelier x initial stop):

| N | ch2.5 sl1.5 | ch2.5 sl2.0 | ch2.5 sl2.5 | ch3.0 sl1.5 | ch3.0 sl2.0 | ch3.0 sl2.5 | ch3.5 sl1.5 | ch3.5 sl2.0 | ch3.5 sl2.5 |
|---|---|---|---|---|---|---|---|---|---|
| 45 | +0.049 | +0.033 | +0.021 | +0.082 | +0.056 | +0.054 | +0.028 | +0.007 | +0.013 |
| 55 | +0.091 | +0.077 | +0.056 | +0.117 | **+0.099** | +0.075 | +0.058 | +0.052 | +0.028 |
| 65 | +0.113 | +0.087 | +0.067 | +0.144 | +0.102 | +0.082 | +0.086 | +0.048 | +0.030 |

Monte Carlo (stressed, fixed-fractional, no caps):

| risk | trades removed | max DD p50 / p95 / p99 | P(DD > 15%) | P(DD >= 30%) | final x p5 / p50 | P(loss) |
|---|---|---|---|---|---|---|
| 0.25% | 0% | 5.4% / 8.6% / 10.3% | 0.0% | 0.00% | 1.13 / 1.13 | 0.0% |
| 0.25% | 10% | 5.2% / 8.4% / 10.1% | 0.0% | 0.00% | 1.06 / 1.11 | 0.0% |
| 0.5% | 0% | 10.7% / 16.5% / 19.6% | 10.2% | 0.00% | 1.26 / 1.26 | 0.0% |
| 0.5% | 10% | 10.3% / 16.2% / 19.3% | 8.9% | 0.00% | 1.12 / 1.23 | 0.0% |
| 1.0% | 0% | 20.5% / 30.6% / 35.7% | 92.3% | 6.01% | 1.54 / 1.54 | 0.0% |
| 1.0% | 10% | 19.8% / 30.2% / 35.2% | 88.2% | 5.24% | 1.23 / 1.48 | 0.1% |

## B: S1_H4_N55-exitatr3_d1trend

**Verdict: FAILS** (5 of 8 rules pass; R8 is reported only, R10 the holdout is not run).

| rule | value | pass |
|---|---|---|
| R1 trades >= 200 | 335 | yes |
| R2 exp > 0 and CI low > 0 (stressed) | exp +0.157, CI -0.025 .. +0.355 | **no** |
| R3 PF >= 1.2 (stressed) | 1.32 | yes |
| R4 quarters positive >= 70% | 47.7% of 65 | **no** |
| R5 max DD at 0.5% <= 15% | 6.8% | yes |
| R6 walk-forward OOS total R > 0 (stressed) | +31.5 R over 290 trades (exp +0.108); base +40.0 R | yes |
| R7 all 6 one-step neighbours exp > 0 | 6/6; cube 100% of 27 > 0 | yes |
| R9 deflated Sharpe >= 0.95 (N = 341) | DSR 0.000 (SR 0.43/yr; noise max 5.74/yr; PSR(0) 0.973) | **no** |

Costs: base exp +0.191 (CI +0.008 .. +0.388, PF 1.40); stressed exp +0.157 (CI -0.025 .. +0.355, PF 1.32); severe exp +0.119 (CI -0.056 .. +0.311, PF 1.24).
Development exp +0.169 (273 trades), validation +0.106 (62). Long +0.151 (215), short +0.168 (120). Ranging quarters at base +0.186 (224 trades).
Sum +52.6 R; the 10 best trades +70.8 R; without them -18.2 R.
Per year (stressed, trades / R): 2008 21/+5.4, 2009 20/+3.2, 2010 22/-0.8, 2011 22/+3.3, 2012 22/-5.2, 2013 19/+16.8, 2014 24/-2.8, 2015 20/-3.6, 2016 17/+6.3, 2017 25/+1.1, 2018 20/-3.2, 2019 19/+12.7, 2020 16/+13.7, 2021 23/-3.2, 2022 23/-1.3, 2023 21/+11.1, 2024 1/-1.0.

Walk-forward picks (train total R -> test trades / R, stressed): 2012 N20-ch10 (+22.8 -> 35/-5.1), 2013 N55-ch10 (+9.9 -> 18/+17.8), 2014 N20-ch10 (+26.9 -> 31/-3.0), 2015 N20-atr3 (+20.0 -> 32/-8.7), 2016 N55-ch10 (+12.7 -> 20/+2.1), 2017 N20-atr3 (+22.5 -> 31/-0.5), 2018 N55-atr3 (+1.1 -> 20/-3.2), 2019 N55-atr3 (+0.6 -> 19/+12.7), 2020 N55-atr3 (+16.9 -> 16/+13.8), 2021 N55-atr3 (+24.3 -> 23/-3.2), 2022 N55-atr3 (+20.0 -> 23/-1.3), 2023 N55-atr3 (+21.9 -> 21/+11.1), 2024 N55-atr3 (+20.3 -> 1/-1.0).

Parameter cube (stressed dev+val expectancy; rows N, columns chandelier x initial stop):

| N | ch2.5 sl1.5 | ch2.5 sl2.0 | ch2.5 sl2.5 | ch3.0 sl1.5 | ch3.0 sl2.0 | ch3.0 sl2.5 | ch3.5 sl1.5 | ch3.5 sl2.0 | ch3.5 sl2.5 |
|---|---|---|---|---|---|---|---|---|---|
| 45 | +0.160 | +0.113 | +0.079 | +0.176 | +0.124 | +0.100 | +0.106 | +0.069 | +0.039 |
| 55 | +0.182 | +0.146 | +0.106 | +0.198 | **+0.157** | +0.115 | +0.123 | +0.103 | +0.062 |
| 65 | +0.210 | +0.165 | +0.124 | +0.237 | +0.173 | +0.133 | +0.158 | +0.112 | +0.070 |

Monte Carlo (stressed, fixed-fractional, no caps):

| risk | trades removed | max DD p50 / p95 / p99 | P(DD > 15%) | P(DD >= 30%) | final x p5 / p50 | P(loss) |
|---|---|---|---|---|---|---|
| 0.25% | 0% | 4.3% / 6.8% / 8.1% | 0.0% | 0.00% | 1.14 / 1.14 | 0.0% |
| 0.25% | 10% | 4.2% / 6.7% / 8.0% | 0.0% | 0.00% | 1.08 / 1.12 | 0.0% |
| 0.5% | 0% | 8.5% / 13.2% / 15.6% | 1.6% | 0.00% | 1.29 / 1.29 | 0.0% |
| 0.5% | 10% | 8.2% / 12.9% / 15.4% | 1.4% | 0.00% | 1.15 / 1.26 | 0.0% |
| 1.0% | 0% | 16.4% / 24.9% / 29.1% | 64.9% | 0.64% | 1.61 / 1.61 | 0.0% |
| 1.0% | 10% | 15.9% / 24.5% / 28.7% | 59.4% | 0.56% | 1.30 / 1.54 | 0.0% |

## Multiple testing

Trials counted: 341 (289 in Phase 2, 52 in the Phase 4 cubes; the walk-forward only re-uses Phase 2 configurations).
White's Reality Check over all 341 monthly series: p = 0.889 for the best trial (S1_H4_N65-sl1.5-ch3.0_d1trend); stationary bootstrap, mean block 6 months, 5000 draws. p < 0.05 would mean the best of everything tried beats zero after allowing for the search.


R9 sensitivity (added after the first run; reported only, the verdict above is unchanged). As registered, the Sharpe spread across trials is dominated by the M15 trials that costs destroy, so the noise benchmark is unrealistically high. Without that effect:

- A: H4-trial Sharpe variance, N = all trials (341): noise max 0.75/yr vs SR 0.36/yr -> DSR 0.047
- A: H4-trial Sharpe variance, N = H4 trials (124): noise max 0.67/yr vs SR 0.36/yr -> DSR 0.095
- B: H4-trial Sharpe variance, N = all trials (341): noise max 0.75/yr vs SR 0.43/yr -> DSR 0.079
- B: H4-trial Sharpe variance, N = H4 trials (124): noise max 0.67/yr vs SR 0.43/yr -> DSR 0.150
- White's check on volatility-scaled series, all trials (341): p = 0.595
- White's check on volatility-scaled series, H4 trials only (124): p = 0.248

R10 holdout: not run (closed by the user).