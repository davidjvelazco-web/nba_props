# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

The owner plus a small, informal group of friends who bet NBA player props. Not a public or paid product.

They use it in three situations:
- **At a desk before games:** working through a slate of props on a laptop.
- **On a phone at the sportsbook:** a quick check right before placing a bet.
- **During games:** checking props while games are in progress.

## Product Purpose

NBA Prop Calculator estimates how likely a player is to go over or under a sportsbook stat line, and compares that against the book's odds. A good run gives both:
- **A fast verdict:** the over/under probability, fair odds, and whether the book's price has an edge.
- **The reasoning behind it:** recent form, projected minutes, opponent team defense, which defenders will likely guard him, and injuries. Users want to understand the number well enough to make their own call.

## Positioning

The projection uses data that simple averages ignore:
- recent games weighted more heavily than older ones, across three seasons;
- per-defender matchup history against the opponent's actual current roster, leaving out defenders who are injured or traded away;
- live injury status, which blocks props for players who are out;
- settings tuned on past seasons and probabilities recalibrated against real outcomes (`backtest.py`).

Every adjustment is shown in the interface, so nothing is a black box.

## Operating Context

- Runs locally as a Streamlit app (`app.py` UI, `model.py` data + model), launched with `run.bat`.
- Data comes from NBA.com through `nba_api` (game logs, team defense, matchups, rosters) and ESPN's public APIs (injuries, schedule). NBA.com throttles bursts, so the first load for a player takes about 10–20 seconds and results are cached for an hour.
- Stats: PTS, REB, AST, 3PM, STL, BLK, TOV, and the combos PRA, P+R, P+A, R+A.
- Input: player, stat, line, game date, opponent (auto-detected), and optional sportsbook over/under odds.
- Output: projection, P(over), P(under), P(push), fair American odds, edge and EV per $100, a breakdown of each adjustment, the defender table, injury reports, hit rates, and the recent game chart and log.

## Capabilities and Constraints

- **Live mode:** during a game, the app reads NBA.com's live box score every 30 seconds. The live estimate is current stats plus expected production over the remaining minutes, with cuts for foul trouble and blowouts.
- **Injured teammates:** for each teammate who is Out or Doubtful, the app compares the player's minutes, shot attempts, stat rate and FG% with and without him. Small samples are pulled toward no change.
- **Accounts:** users sign up and log in with an email and password (`auth.py`); the whole app is behind the log-in. Passwords are stored as salted scrypt hashes and login sessions last 30 days.
- **Saved props:** stored per account in a local SQLite file (`props.db`). "Check results" grades finished games as hit, miss, push or void. Settled pregame props produce a per-stat correction to future projections, which starts small until there is more history.
- **Sportsbook lines** (keys go in `.streamlit/secrets.toml`):
  - **Primary, The Odds API (`ODDS_API_KEY`):** DraftKings, FanDuel, BetMGM, ESPN BET, BetRivers, Bovada; Caesars and Fanatics on paid plans. 1 credit per lookup, 500 a month free.
  - **Fallback, PropLine (`PROPLINE_API_KEY`):** used when The Odds API is out of credits, rejects the key, or can't be reached. It's then skipped for an hour after a refusal. Covers DraftKings, FanDuel, BetMGM, BetRivers, Fanatics and Bovada, but not Caesars or ESPN BET. 1,000 requests a day free.
  - **Links into the books:** the Book lines table links each book's Over and Under straight into its bet slip, and the Parlay page can send all legs to one book. Bet-slip links come from The Odds API only; PropLine gives game-page links.
  - Lookups are cached for 5 minutes. A Book lines board prices every book's line with the model. Manual entry is always available.
- **Local only.** Friends can't use the app, or share the saved-props database, unless it's hosted somewhere. Hosting is undecided.
- **Defensive assignments are estimated** from past head-to-head matchups. They are not known in advance.
- **Backtested:** `python backtest.py [--tune] [--knobs a,b]` replays past seasons point-in-time and writes `backtest_out/report.md`. It covers recency weighting, minutes, vacated minutes, team defense and the outcome distribution, and it fits the per-stat recalibration in `model.CALIBRATION`. It beats season-average and last-10 baselines on every stat.
  - **Distribution (2026-11-10):** per-minute rates are pulled toward the league rate when a player has little history, each player's spread is blended with the stat's typical spread, and the outcome is averaged over ten minutes scenarios (short night to long night). Together these raised the test-season log score from -2.1783 to -2.1672 and removed most of the tilt toward unders.
  - **Biggest gain, vacated minutes:** when regulars are listed Out or Doubtful, their recent minutes are shared across the rotation, measured against how many minutes were vacated in his own recent games. This replaced the older with/without minutes guess; the with/without comparison now only adjusts per-minute rates.
  - **Tested and rejected:** the injury-return cut (now off by default), pace, back-to-backs, home/away, vacated shots, an early-exit minutes filter, and a ratings-based stand-in for the betting total and spread (real but too small to use).
- **Untested settings:** defender matchups, the per-minute rate part of the injured-teammate adjustment, and the live-game minute cuts can't be replayed from historical data. They remain judgment calls.
- **Game-line logging:** `lines_log.py` records every game's spread and total at each book into the `game_lines` table of `props.db`. It runs daily at 5:30 PM through the Windows scheduled task "NBA Props line log" (`run_lines_log.bat`, output in `lines_log.txt`), using PropLine first and The Odds API as fallback. Once enough nights are logged, real betting lines can be backtested as a model input.
- **Prop-line logging:** `prop_lines_log.py` runs in the same nightly task and records every player-prop line at each book before tip-off into the `prop_lines` table (PropLine only, one request per game). Once those games are played, `python backtest.py` adds an "Against real sportsbook lines" section: the model's Brier score against the books' own prices, what betting its edges would have returned, a model/book blend at fixed weights (split into first and second half of the nights), and model-vs-book Brier by stat and by book. The current season's game logs are refetched whenever they don't yet reach the latest finished game with logged prop lines.
- **Injury-report logging:** `injuries_log.py` runs in the same nightly task and records ESPN's injury report (player, NBA.com id, team, status, comment) into the `injury_reports` table. Once enough nights are logged, the backtest can replay vacated minutes from the pregame report instead of who actually sat.
- Must work at desk width and at phone width.

## Evidence on Hand

The saved-props database is the only track record. Until enough props are settled there, future work must not claim accuracy, win rates or ROI.

## Product Principles

1. **Verdict first, reasoning one glance below.** The probability and edge come first, and every factor behind them is visible without hunting.
2. **Show the work.** Every adjustment to the projection is named and shown as a number.
3. **Honest about uncertainty.** Estimates are labeled as estimates. Never present the model as more accurate than it has been shown to be.
4. **Fast enough to use at the counter.** The key answer must be readable on a phone in seconds.
5. **Injuries are first-class.** Never project a matchup that won't happen.
