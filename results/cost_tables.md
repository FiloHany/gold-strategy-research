# GoldCore cost tables (Phase 1)

Reference price 4008.77 (median fill price). Pips = $0.10. Base x1, stressed x1.5, severe x2.

## Entry / market-exit cost by UTC hour (market BUY fill minus signal bid, pips at the reference price)
Buys n=128: median 3.2, mean 5.11. Sells n=153: median -0.2 (filled at the bid: no extra cost).

| UTC hour | fills | median | shrunk | base | stressed | severe | sell-entry drift (base) |
|---|---|---|---|---|---|---|---|
| 00 | 7 | 5.5 | 4.15 | 5.5 | 8.25 | 11.0 | 0.0 |
| 01 | 8 | 4.05 | 3.58 | 4.05 | 6.07 | 8.1 | 0.0 |
| 02 | 4 | 4.0 | 3.43 | 3.43 | 5.15 | 6.86 | 0.0 |
| 03 | 2 | 2.9 | 3.15 | 3.15 | 4.72 | 6.3 | 0.0 |
| 04 | 4 | 4.75 | 3.64 | 3.64 | 5.46 | 7.28 | 0.0 |
| 05 | 6 | 3.65 | 3.37 | 3.65 | 5.47 | 7.3 | 0.0 |
| 06 | 4 | 2.0 | 2.86 | 2.86 | 4.29 | 5.72 | 0.0 |
| 07 | 5 | 2.4 | 2.93 | 2.93 | 4.4 | 5.86 | 0.0 |
| 08 | 5 | 3.1 | 3.17 | 3.17 | 4.75 | 6.34 | 0.0 |
| 09 | 3 | 2.2 | 2.97 | 2.97 | 4.46 | 5.94 | 0.0 |
| 10 | 6 | 3.6 | 3.35 | 3.6 | 5.4 | 7.2 | 0.0 |
| 11 | 6 | 4.5 | 3.69 | 4.5 | 6.75 | 9.0 | 0.0 |
| 12 | 13 | 1.8 | 2.41 | 2.41 | 3.62 | 4.82 | 0.0 |
| 13 **US data** | 10 | 6.9 | 5.05 | 6.9 | 10.35 | 13.8 | 4.0 |
| 14 **US data** | 6 | 7.5 | 4.81 | 7.5 | 11.25 | 15.0 | 4.6 |
| 15 | 3 | 3.5 | 3.27 | 3.27 | 4.91 | 6.54 | 0.0 |
| 16 | 2 | -2.05 | 2.32 | 2.32 | 3.48 | 4.64 | 0.0 |
| 17 | 5 | 2.2 | 2.87 | 2.87 | 4.3 | 5.74 | 0.0 |
| 18 | 5 | 0.1 | 2.17 | 2.17 | 3.25 | 4.34 | 0.0 |
| 19 | 7 | 3.0 | 3.12 | 3.12 | 4.68 | 6.24 | 0.0 |
| 20 | 4 | 2.95 | 3.13 | 3.13 | 4.7 | 6.26 | 0.0 |
| 21 | 0 | - | 3.2 | 3.2 | 4.8 | 6.4 | 0.0 |
| 22 | 4 | 3.7 | 3.34 | 3.34 | 5.01 | 6.68 | 0.0 |
| 23 | 9 | 2.4 | 2.82 | 2.82 | 4.23 | 5.64 | 0.0 |

### Buy cost split with MetaQuotes-Demo ticks (pips, fills with a journal signal price)
- total n=128: median 3.2, mean 5.11
- spread at the fill moment: median 3.3, mean 3.25
- drift signal -> fill: median -0.05, mean 1.79
- fill vs quote (broker): median 0.0, mean 0.07
- drift, both sides, 13-14 UTC: {'n': 35, 'median': -0.7, 'mean': 5.34, 'p90': 12.8, 'by_side': {'buy': {'n': 16, 'median': 3.5, 'mean': 15.88}, 'sell': {'n': 19, 'median': -2.1, 'mean': -3.54}}}
- drift, both sides, other hours: {'n': 246, 'median': -0.1, 'mean': -0.24, 'p90': 5.4, 'by_side': {'buy': {'n': 112, 'median': -0.25, 'mean': -0.22}, 'sell': {'n': 134, 'median': -0.1, 'mean': -0.25}}}
- quoted spread (11 months of ticks): {'median_pips': 1.78, 'mean_pips': 2.32, 'median_sec0_2_pips': 1.78, 'minutes': 314695, 'first_day_utc': '2026-01-25T23:00:00', 'last_day_utc': '2026-12-23T19:43:00'}
- 1 of 900 demo market fills since 2026-01-26 had no tick within 5 s of the fill and are left out

## Real-broker stop fills checked against MetaQuotes-Demo M1
| broker | side | exit UTC | level | fill | slip pips | news | check |
|---|---|---|---|---|---|---|---|
| EquitiBrokerageSC-Live | sell | 2025-02-13 05:10:01 | 2920.0 | 2920.0 | 0.0 | - | verified (ask traded 2917.84-2919.97 over 5 M1 bars (21 pips)) |
| EquitiBrokerageSC-Live | buy | 2025-02-19 12:00:46 | 2933.0 | 2933.0 | 0.0 | - | verified (bid traded 2931.45-2937.03 over 5 M1 bars (56 pips)) |
| EquitiBrokerageSC-Live | buy | 2025-02-25 17:48:32 | 2907.0 | 2904.51 | 24.9 | - | REJECTED: level not traded then (bid traded 2902.28-2905.19 over 5 M1 bars (29 pips)) |
| EquitiBrokerageSC-Live | sell | 2025-02-26 01:24:56 | 2930.0 | 2930.03 | 0.3 | - | verified (ask traded 2925.11-2930.00 over 5 M1 bars (49 pips)) |
| OneRoyal-Server | buy | 2025-12-29 13:28:22 | 4454.0 | 4446.62 | 73.8 | - | verified (bid traded 4445.21-4453.89 over 5 M1 bars (87 pips)) |
| OneRoyal-Server | buy | 2025-12-29 13:28:22 | 4454.0 | 4446.62 | 73.8 | - | verified (bid traded 4445.21-4453.89 over 5 M1 bars (87 pips)) |
| OneRoyal-Server | buy | 2025-12-29 11:36:36 | 4460.0 | 4459.6 | 4.0 | - | verified (bid traded 4459.21-4464.81 over 5 M1 bars (56 pips)) |
| JustMarkets-Live7 | buy | 2026-10-13 08:45:06 | 4185.92 | 4185.8 | 1.2 | - | verified (bid traded 4185.44-4189.11 over 5 M1 bars (37 pips)) |
| JustMarkets-Live7 | buy | 2026-10-13 13:44:42 | 4176.5 | 4176.41 | 0.9 | - | verified (bid traded 4175.91-4185.65 over 5 M1 bars (97 pips)) |
| JustMarkets-Live7 | buy | 2026-12-10 08:08:46 | 3760.55 | 3760.28 | 2.7 | - | verified (bid traded 3760.17-3767.79 over 5 M1 bars (76 pips)) |
| JustMarkets-Live7 | sell | 2026-12-10 12:26:40 | 3790.36 | 3790.53 | 1.7 | - | verified (ask traded 3784.56-3791.07 over 5 M1 bars (65 pips)) |
| JustMarkets-Live7 | sell | 2026-12-10 13:30:01 | 3810.41 | 3815.5 | 50.9 | - | verified (ask traded 3797.21-3831.16 over 5 M1 bars (339 pips)) |
| JustMarkets-Live7 | buy | 2026-12-14 16:59:58 | 3682.44 | 3662.93 | 195.1 | - | REJECTED: level not traded then (bid traded 3661.49-3664.68 over 5 M1 bars (32 pips)) |
| JustMarkets-Live7 | buy | 2026-12-14 08:06:17 | 3696.41 | 3696.39 | 0.2 | - | verified (bid traded 3695.62-3702.56 over 5 M1 bars (69 pips)) |
| JustMarkets-Live7 | buy | 2026-12-14 10:22:50 | 3682.81 | 3682.77 | 0.4 | - | verified (bid traded 3682.81-3687.19 over 5 M1 bars (44 pips)) |
| JustMarkets-Live7 | sell | 2026-12-14 12:12:37 | 3695.68 | 3695.89 | 2.1 | - | verified (ask traded 3690.33-3696.07 over 5 M1 bars (57 pips)) |
| JustMarkets-Live7 | sell | 2026-12-14 12:52:14 | 3716.54 | 3717.03 | 4.9 | - | verified (ask traded 3707.16-3718.25 over 5 M1 bars (111 pips)) |
| JustMarkets-Live7 | sell | 2026-12-15 17:54:33 | 3712.99 | 3713.99 | 10.0 | - | verified (ask traded 3707.41-3716.66 over 5 M1 bars (92 pips)) |
| JustMarkets-Live7 | buy | 2026-12-15 23:00:51 | 3701.83 | 3701.8 | 0.3 | - | verified (bid traded 3684.59-3704.52 over 2 M1 bars (199 pips)) |
| JustMarkets-Live7 | buy | 2026-12-16 00:08:38 | 3688.24 | 3688.08 | 1.6 | - | verified (bid traded 3687.81-3693.56 over 5 M1 bars (58 pips)) |
| JustMarkets-Live7 | buy | 2026-12-16 02:09:01 | 3675.83 | 3675.49 | 3.4 | - | verified (bid traded 3675.11-3682.42 over 5 M1 bars (73 pips)) |

Stop-slippage events used (verified, one per event): 18
- all events (every stop, base level): mean 8.6 pips, median 1.8 pips, max 66.4 pips at the reference price
- news windows (top quartile): mean 28.0 pips

## Swap and commission
- long -12.6 / short -4.6 points per lot per night, triple on python weekday 2 (2 = Wednesday)
- swap: symbol spec specs_MetaQuotes-Demo_XAUUSD.json
- commission 0 on MetaQuotes-Demo (deal history of v1's demo account)

## Costs in R at typical stop sizes (ATR(14) median, last 12 months of M1 rebuilt to H1/H4)
| TF | ATR14 pips | stop | stop pips | stop slip R per losing trade (base / stressed / severe) | entry cost R per trade (base / stressed / severe) |
|---|---|---|---|---|---|
| H1 | 196.5 | 1x ATR | 196.5 | 0.048 / 0.0721 / 0.0961 | 0.02 / 0.0301 / 0.0401 |
| H1 | 196.5 | 2x ATR | 393.0 | 0.024 / 0.036 / 0.048 | 0.01 / 0.015 / 0.02 |
| H1 | 196.5 | 3x ATR | 589.5 | 0.016 / 0.024 / 0.032 | 0.0067 / 0.01 / 0.0134 |
| H4 | 401.2 | 1x ATR | 401.2 | 0.0235 / 0.0353 / 0.047 | 0.0098 / 0.0147 / 0.0196 |
| H4 | 401.2 | 2x ATR | 802.4 | 0.0118 / 0.0176 / 0.0235 | 0.0049 / 0.0074 / 0.0098 |
| H4 | 401.2 | 3x ATR | 1203.5 | 0.0078 / 0.0118 / 0.0157 | 0.0033 / 0.0049 / 0.0065 |