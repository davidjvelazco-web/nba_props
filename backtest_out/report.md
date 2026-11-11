# Backtest report

Generated 2026-11-11 01:35. Tuning season: 2024-25. Test seasons (never used for tuning): 2025-26, 2026-27 (2026-27 is the season so far).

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
| PTS | 28,765 | 4.55 | 4.76 | 4.75 | **-3.0251** | -3.0834 | -3.0753 | 0.2342 | 0.2504 | 0.2489 | 1.000 |
| REB | 28,765 | 1.86 | 1.94 | 1.95 | **-2.1532** | -2.2062 | -2.2065 | 0.2302 | 0.2430 | 0.2440 | 0.992 |
| AST | 28,765 | 1.34 | 1.38 | 1.39 | **-1.7596** | -1.8189 | -1.8240 | 0.2290 | 0.2407 | 0.2414 | 1.007 |
| 3PM | 28,765 | 0.90 | 0.91 | 0.91 | **-1.3160** | -1.3776 | -1.4016 | 0.2046 | 0.2122 | 0.2138 | 1.001 |
| STL | 28,765 | 0.72 | 0.73 | 0.74 | **-1.1408** | -1.2070 | -1.2483 | 0.2169 | 0.2258 | 0.2318 | 1.028 |
| BLK | 28,765 | 0.51 | 0.51 | 0.52 | **-0.8086** | -0.9221 | -1.0217 | 0.1806 | 0.1868 | 0.1918 | 0.987 |
| TOV | 28,765 | 0.89 | 0.92 | 0.93 | **-1.3722** | -1.4319 | -1.4489 | 0.2227 | 0.2350 | 0.2384 | 1.008 |
| PRA | 28,765 | 5.93 | 6.32 | 6.27 | **-3.3555** | -3.4231 | -3.4091 | 0.2324 | 0.2515 | 0.2490 | 0.999 |
| P+R | 28,765 | 5.45 | 5.76 | 5.74 | **-3.2555** | -3.3192 | -3.3077 | 0.2325 | 0.2504 | 0.2488 | 0.998 |
| P+A | 28,765 | 5.01 | 5.28 | 5.25 | **-3.1479** | -3.2117 | -3.1997 | 0.2337 | 0.2511 | 0.2491 | 1.001 |
| R+A | 28,765 | 2.57 | 2.71 | 2.71 | **-2.5020** | -2.5633 | -2.5571 | 0.2311 | 0.2473 | 0.2464 | 0.998 |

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
| (-0.001, 0.2] | 25,571 | 14.0% | 14.1% |
| (0.2, 0.3] | 47,148 | 25.6% | 26.6% |
| (0.3, 0.4] | 75,489 | 35.2% | 36.0% |
| (0.4, 0.5] | 81,079 | 44.9% | 45.3% |
| (0.5, 0.6] | 56,393 | 54.5% | 54.5% |
| (0.6, 0.7] | 23,906 | 64.1% | 62.6% |
| (0.7, 0.8] | 6,002 | 73.6% | 72.1% |
| (0.8, 1.0] | 827 | 83.3% | 84.4% |

## Calibration on the test seasons, current settings, with the app's recalibration (model.CALIBRATION)

| Model said | Props | Predicted | Actual |
|---|---:|---:|---:|
| (-0.001, 0.2] | 24,456 | 13.9% | 13.9% |
| (0.2, 0.3] | 44,266 | 25.6% | 25.8% |
| (0.3, 0.4] | 72,195 | 35.3% | 35.3% |
| (0.4, 0.5] | 82,068 | 44.9% | 44.6% |
| (0.5, 0.6] | 59,720 | 54.5% | 53.7% |
| (0.6, 0.7] | 26,078 | 64.1% | 62.0% |
| (0.7, 0.8] | 6,649 | 73.6% | 71.7% |
| (0.8, 1.0] | 983 | 83.2% | 83.7% |

## Against real sportsbook lines

2,782 lines at 6 books for 633 player props over 1 night, each the last line logged before tip-off. The model is the replay above with the app's recalibration: it knows who actually sat out, which the pregame injury report only approximates, and it has no defender or teammate-rate factors.

| Forecast of P(over) | Brier (lower is better) |
|---|---:|
| Model | 0.2451 |
| Book's own price, margin removed | 0.2466 |
| Coin flip | 0.2500 |

Beating the book's own price on Brier is the test of a real edge. Betting the model's biggest edge on each prop (one bet per player prop, at the best book):

| Model edge at least | Bets | Won | Model expected | Profit per $100 bet |
|---|---:|---:|---:|---:|
| 0% | 492 | 55.7% | 58.5% | +5.6 |
| 3% | 338 | 56.2% | 60.6% | +6.9 |
| 5% | 253 | 56.9% | 61.8% | +8.4 |
| 8% | 139 | 59.0% | 63.2% | +13.8 |

A few hundred bets cannot separate skill from luck; treat this as informative only after several thousand.

### Blending the model with the book's price

P(over) = blend of model and book on the log-odds scale; weight 1 is the model alone, 0 the book alone. The halves split the nights in date order; a weight that wins in both halves is more trustworthy.

| Model weight | Brier, all nights | First half | Second half |
|---|---:|---:|---:|
| 0.00 | 0.2466 | 0.2466 | — |
| 0.25 | 0.2450 | 0.2450 | — |
| 0.50 | 0.2443 | 0.2443 | — |
| 0.75 | 0.2443 | 0.2443 | — |
| 1.00 | 0.2451 | 0.2451 | — |

### By stat

| Stat | Lines | Brier model | Brier book | Model better by |
|---|---:|---:|---:|---:|
| PTS | 465 | 0.2514 | 0.2507 | -0.0006 |
| REB | 438 | 0.2444 | 0.2503 | +0.0059 |
| 3PM | 390 | 0.2539 | 0.2454 | -0.0085 |
| AST | 324 | 0.2269 | 0.2333 | +0.0063 |
| PRA | 316 | 0.2491 | 0.2469 | -0.0021 |
| P+R | 296 | 0.2492 | 0.2511 | +0.0020 |
| P+A | 250 | 0.2503 | 0.2499 | -0.0004 |
| R+A | 245 | 0.2385 | 0.2486 | +0.0100 |
| STL | 42 | 0.1889 | 0.2144 | +0.0254 |
| BLK | 16 | 0.2493 | 0.2387 | -0.0106 |

### By book

| Book | Lines | Brier model | Brier book | Model better by |
|---|---:|---:|---:|---:|
| draftkings | 582 | 0.2440 | 0.2468 | +0.0027 |
| fanduel | 573 | 0.2439 | 0.2459 | +0.0020 |
| fanatics | 563 | 0.2468 | 0.2478 | +0.0010 |
| bovada | 516 | 0.2465 | 0.2482 | +0.0016 |
| betrivers | 330 | 0.2434 | 0.2442 | +0.0009 |
| betmgm | 218 | 0.2459 | 0.2447 | -0.0011 |

### By line size (within its stat)

| Line size (within its stat) | Lines | Brier model | Brier book | Model better by |
|---|---:|---:|---:|---:|
| Low third | 891 | 0.2520 | 0.2525 | +0.0004 |
| Middle third | 978 | 0.2406 | 0.2430 | +0.0025 |
| High third | 913 | 0.2432 | 0.2448 | +0.0015 |

### By projected minutes

| Projected minutes | Lines | Brier model | Brier book | Model better by |
|---|---:|---:|---:|---:|
| Under 20 | 265 | 0.2700 | 0.2502 | -0.0199 |
| 20-28 | 996 | 0.2316 | 0.2443 | +0.0127 |
| 28-34 | 1,076 | 0.2394 | 0.2471 | +0.0077 |
| 34 and up | 445 | 0.2742 | 0.2484 | -0.0258 |

### Bets by side

| Side | Bets | Won | Model expected | Profit per $100 bet |
|---|---:|---:|---:|---:|
| Over | 218 | 39.0% | 56.4% | -22.9 |
| Under | 274 | 69.0% | 60.2% | +28.3 |

### Bets by price

| Price | Bets | Won | Model expected | Profit per $100 bet |
|---|---:|---:|---:|---:|
| Favorite (-130 or shorter) | 74 | 66.2% | 66.9% | +7.8 |
| Near even (-129 to -101) | 280 | 55.7% | 59.1% | +4.3 |
| Plus money (+100 or longer) | 138 | 50.0% | 52.9% | +7.3 |

### Bets by edge size

| Edge size | Bets | Won | Model expected | Profit per $100 bet |
|---|---:|---:|---:|---:|
| 0-3% | 154 | 54.5% | 54.0% | +2.8 |
| 3-5% | 85 | 54.1% | 56.9% | +2.4 |
| 5-8% | 114 | 54.4% | 60.2% | +1.9 |
| 8% and up | 139 | 59.0% | 63.2% | +13.8 |

In the bet tables, a widening gap between "Won" and "Model expected" as the edge grows means the model is overconfident on the props it picks; blending with the book's price should shrink it.