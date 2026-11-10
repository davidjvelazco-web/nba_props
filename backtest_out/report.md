# Backtest report

Generated 2026-11-10 18:23. Tuning season: 2024-25. Test seasons (never used for tuning): 2025-26, 2026-27 (2026-27 is the season so far).

**How to read it.**
- **MAE:** average miss in stat units. Lower is better.
- **Log score:** how much probability the model put on what actually happened. Higher, meaning closer to 0, is better. This is the main measure of a probability model. **Bold** marks the best of the three.
- **Brier:** the error of P(over) at a stand-in line of floor(last-10 average) + 0.5. Lower is better. Real book lines aren't available historically.
- **Actual ÷ proj:** above 1 means the model projects too low; below 1, too high.
- The baselines use the same spread as the model, so the comparison tests the projected mean.
- Defender matchups and injured teammates can't be replayed and are held at 1.

## Current settings on the test seasons

rate half-life 45 games · minutes half-life 5 · season decay 0.4 · team-defense shrink 0.75 · return cut off · spread scale 1.1 · pace weight 0.0 · back-to-back minutes x1.0 · opponent back-to-back x1.0 · home edge 0.0 · implied-total weight 0.0 · blowout minutes 0.0 · vacated-minutes weight 0.5 (flat) · vacated-shots weight 0.0 · early-exit filter 0.0 · thin-history rate prior x1.0 · spread prior 40 games · minutes scenarios on (within-scenario spread x0.7)

| Stat | Games | MAE model | MAE season avg | MAE last 10 | Log score model | season avg | last 10 | Brier model | season avg | last 10 | Actual ÷ proj |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| PTS | 28,635 | 4.55 | 4.76 | 4.75 | **-3.0251** | -3.0836 | -3.0755 | 0.2342 | 0.2504 | 0.2490 | 1.000 |
| REB | 28,635 | 1.86 | 1.94 | 1.96 | **-2.1535** | -2.2064 | -2.2067 | 0.2302 | 0.2430 | 0.2440 | 0.992 |
| AST | 28,635 | 1.34 | 1.38 | 1.39 | **-1.7601** | -1.8195 | -1.8246 | 0.2290 | 0.2407 | 0.2414 | 1.008 |
| 3PM | 28,635 | 0.90 | 0.91 | 0.91 | **-1.3159** | -1.3766 | -1.4006 | 0.2046 | 0.2121 | 0.2137 | 1.001 |
| STL | 28,635 | 0.72 | 0.74 | 0.74 | **-1.1417** | -1.2077 | -1.2492 | 0.2170 | 0.2259 | 0.2319 | 1.029 |
| BLK | 28,635 | 0.52 | 0.51 | 0.52 | **-0.8094** | -0.9226 | -1.0226 | 0.1808 | 0.1870 | 0.1920 | 0.988 |
| TOV | 28,635 | 0.89 | 0.92 | 0.93 | **-1.3725** | -1.4318 | -1.4490 | 0.2228 | 0.2349 | 0.2384 | 1.008 |
| PRA | 28,635 | 5.93 | 6.32 | 6.27 | **-3.3555** | -3.4234 | -3.4092 | 0.2324 | 0.2515 | 0.2490 | 1.000 |
| P+R | 28,635 | 5.45 | 5.76 | 5.74 | **-3.2553** | -3.3192 | -3.3077 | 0.2326 | 0.2504 | 0.2488 | 0.998 |
| P+A | 28,635 | 5.01 | 5.28 | 5.26 | **-3.1481** | -3.2122 | -3.2001 | 0.2337 | 0.2511 | 0.2492 | 1.002 |
| R+A | 28,635 | 2.57 | 2.71 | 2.71 | **-2.5024** | -2.5637 | -2.5575 | 0.2312 | 0.2473 | 0.2465 | 0.998 |

## What each piece adds (2024-25, average log score across stats, higher is better)

| Variant | Log score | vs current |
|---|---:|---:|
| Current model | -2.1642 | +0.0000 |
| No team defense | -2.1660 | -0.0018 |
| Full team defense (no shrink) | -2.1646 | -0.0004 |
| Injury-return cut on | -2.1638 | +0.0004 |
| Spread scale 1.0 (unwidened) | -2.1646 | -0.0004 |
| This season only (no prior seasons) | -2.1764 | -0.0122 |
| No thin-history rate prior | -2.1679 | -0.0037 |
| No spread prior (each player's own spread) | -2.1668 | -0.0025 |
| No minutes scenarios | -2.1687 | -0.0045 |

## Calibration on the test seasons, current settings, before recalibration (all stats, P(over) at the stand-in line)

| Model said | Props | Predicted | Actual |
|---|---:|---:|---:|
| (-0.001, 0.2] | 25,434 | 14.0% | 14.1% |
| (0.2, 0.3] | 46,966 | 25.6% | 26.6% |
| (0.3, 0.4] | 75,151 | 35.2% | 36.0% |
| (0.4, 0.5] | 80,728 | 44.9% | 45.3% |
| (0.5, 0.6] | 56,136 | 54.5% | 54.6% |
| (0.6, 0.7] | 23,780 | 64.1% | 62.6% |
| (0.7, 0.8] | 5,968 | 73.6% | 72.1% |
| (0.8, 1.0] | 822 | 83.3% | 84.3% |

## Calibration on the test seasons, current settings, with the app's recalibration (model.CALIBRATION)

| Model said | Props | Predicted | Actual |
|---|---:|---:|---:|
| (-0.001, 0.2] | 24,324 | 13.9% | 13.9% |
| (0.2, 0.3] | 44,098 | 25.6% | 25.8% |
| (0.3, 0.4] | 71,877 | 35.3% | 35.3% |
| (0.4, 0.5] | 81,715 | 44.9% | 44.6% |
| (0.5, 0.6] | 59,438 | 54.5% | 53.8% |
| (0.6, 0.7] | 25,948 | 64.1% | 62.1% |
| (0.7, 0.8] | 6,607 | 73.6% | 71.7% |
| (0.8, 1.0] | 978 | 83.2% | 83.6% |