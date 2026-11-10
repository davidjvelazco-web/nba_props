# Backtest report

Generated 2026-11-09 20:13. Tuning season: 2024-25. Test seasons (never used for tuning): 2025-26, 2026-27 (2026-27 is the season so far).

**How to read it.**
- **MAE:** average miss in stat units. Lower is better.
- **Log score:** how much probability the model put on what actually happened. Higher, meaning closer to 0, is better. This is the main measure of a probability model. **Bold** marks the best of the three.
- **Brier:** the error of P(over) at a stand-in line of floor(last-10 average) + 0.5. Lower is better. Real book lines aren't available historically.
- **Actual ÷ proj:** above 1 means the model projects too low; below 1, too high.
- The baselines use the same spread as the model, so the comparison tests the projected mean.
- Defender matchups and injured teammates can't be replayed and are held at 1.

## Current settings on the test seasons

rate half-life 45 games · minutes half-life 5 · season decay 0.4 · team-defense shrink 0.75 · return cut off · spread scale 1.1 · pace weight 0.0 · back-to-back minutes x1.0 · opponent back-to-back x1.0 · home edge 0.0 · implied-total weight 0.0 · blowout minutes 0.0 · vacated-minutes weight 0.5 (flat) · vacated-shots weight 0.0 · early-exit filter 0.0

| Stat | Games | MAE model | MAE season avg | MAE last 10 | Log score model | season avg | last 10 | Brier model | season avg | last 10 | Actual ÷ proj |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| PTS | 28,470 | 4.54 | 4.76 | 4.75 | **-3.0403** | -3.0981 | -3.0907 | 0.2355 | 0.2511 | 0.2507 | 1.006 |
| REB | 28,470 | 1.86 | 1.94 | 1.96 | **-2.1605** | -2.2098 | -2.2100 | 0.2303 | 0.2438 | 0.2455 | 0.991 |
| AST | 28,470 | 1.34 | 1.38 | 1.39 | **-1.7679** | -1.8171 | -1.8223 | 0.2298 | 0.2417 | 0.2432 | 1.012 |
| 3PM | 28,470 | 0.89 | 0.91 | 0.91 | **-1.3227** | -1.3735 | -1.3934 | 0.2042 | 0.2128 | 0.2148 | 1.001 |
| STL | 28,470 | 0.72 | 0.74 | 0.74 | **-1.1538** | -1.2051 | -1.2443 | 0.2181 | 0.2270 | 0.2335 | 0.999 |
| BLK | 28,470 | 0.51 | 0.51 | 0.52 | **-0.8208** | -0.9178 | -1.0061 | 0.1813 | 0.1875 | 0.1923 | 0.984 |
| TOV | 28,470 | 0.89 | 0.92 | 0.93 | **-1.3826** | -1.4356 | -1.4504 | 0.2240 | 0.2362 | 0.2400 | 1.008 |
| PRA | 28,470 | 5.92 | 6.32 | 6.27 | **-3.3702** | -3.4397 | -3.4263 | 0.2336 | 0.2524 | 0.2504 | 1.003 |
| P+R | 28,470 | 5.44 | 5.77 | 5.74 | **-3.2710** | -3.3362 | -3.3253 | 0.2336 | 0.2511 | 0.2502 | 1.001 |
| P+A | 28,470 | 4.99 | 5.28 | 5.26 | **-3.1640** | -3.2275 | -3.2166 | 0.2351 | 0.2518 | 0.2507 | 1.007 |
| R+A | 28,470 | 2.57 | 2.71 | 2.71 | **-2.5104** | -2.5691 | -2.5636 | 0.2317 | 0.2482 | 0.2478 | 0.999 |

## What each piece adds (2024-25, average log score across stats, higher is better)

| Variant | Log score | vs current |
|---|---:|---:|
| Current model | -2.1768 | +0.0000 |
| No team defense | -2.1786 | -0.0017 |
| Full team defense (no shrink) | -2.1772 | -0.0004 |
| Injury-return cut on | -2.1768 | +0.0000 |
| Spread scale 1.0 (unwidened) | -2.1769 | -0.0001 |
| This season only (no prior seasons) | -2.2852 | -0.1084 |

## Calibration on the test seasons, current settings, before recalibration (all stats, P(over) at the stand-in line)

| Model said | Props | Predicted | Actual |
|---|---:|---:|---:|
| (-0.001, 0.2] | 28,921 | 12.6% | 15.1% |
| (0.2, 0.3] | 51,009 | 25.6% | 27.7% |
| (0.3, 0.4] | 79,391 | 35.2% | 37.4% |
| (0.4, 0.5] | 79,378 | 44.8% | 47.2% |
| (0.5, 0.6] | 50,166 | 54.4% | 55.6% |
| (0.6, 0.7] | 19,574 | 64.0% | 64.1% |
| (0.7, 0.8] | 4,230 | 73.5% | 72.7% |
| (0.8, 1.0] | 501 | 83.5% | 81.8% |

## Calibration on the test seasons, current settings, with the app's recalibration (model.CALIBRATION)

| Model said | Props | Predicted | Actual |
|---|---:|---:|---:|
| (-0.001, 0.2] | 20,744 | 12.8% | 13.6% |
| (0.2, 0.3] | 41,459 | 25.7% | 24.4% |
| (0.3, 0.4] | 74,619 | 35.3% | 34.8% |
| (0.4, 0.5] | 86,311 | 44.9% | 44.8% |
| (0.5, 0.6] | 60,103 | 54.5% | 54.2% |
| (0.6, 0.7] | 24,213 | 64.0% | 62.9% |
| (0.7, 0.8] | 5,117 | 73.5% | 71.7% |
| (0.8, 1.0] | 604 | 83.4% | 81.3% |