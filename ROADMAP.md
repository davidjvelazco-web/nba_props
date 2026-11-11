# NBA Props: where things stand and what's next

Last updated 2026-11-11. To pick up again, start a session in this folder and say "read ROADMAP.md".
Product background is in `PRODUCT.md`; the design system is in `DESIGN.md`.

## Where things stand

- **App:** prop projections, live box-score mode, injured-teammate adjustments, book lines, and private
  saved props per account (email + password log-in, `auth.py`). Launch with `run.bat` (this PC only) or `host.bat` (public link via ngrok).
- **Model:** backtested on past seasons. It beats season-average and last-10 baselines on every stat.
  The biggest recent gain was vacated minutes; see `backtest_out/report.md`.
- **Odds:** The Odds API first, PropLine as fallback. Keys are in `.streamlit/secrets.toml`.
- **Nightly logging:** a Windows scheduled task, "NBA Props line log", runs `run_lines_log.bat` daily at
  5:30 PM. It logs game spreads/totals (`game_lines`), every player-prop line at each book (`prop_lines`,
  since 2026-11-10) and ESPN's injury report (`injury_reports`, since 2026-11-11), all in `props.db`;
  progress goes to `lines_log.txt`.
- **Real-lines test:** working. `python backtest.py` scores the model against the logged book lines.
  First night (2026-11-10, 6 games, 2,782 lines): model Brier 0.2451 vs book 0.2466; betting every
  positive edge went 55.7% on 492 bets (+$5.6 per $100). One night proves nothing.
- **Hosting:** ngrok is set up and `NGROK_DOMAIN` is in secrets. No password, by choice.
- **Git:** committed and pushed to a private GitHub repo (`davidjvelazco-web/nba_props`, branch `main`).

## Next up, in priority order

1. **Lock down the public site** (from the 2026-11-09 security review):
   - [x] Set `showErrorDetails = "none"` under `[client]` in `.streamlit/config.toml`. Crash pages
         currently show your Windows username and file paths.
   - [x] Add `--server.address 127.0.0.1` to `run.bat`. It currently serves to anyone on the same Wi-Fi.
   - [x] Rate-limit visitors. Book lines are fetched only on a button press, capped at 15 an hour
         and 40 a day per account; new player look-ups are capped at 60 an hour; the game date is
         limited to yesterday through 7 days ahead. Sign-up is still open to anyone with the link.
   - [x] Block backdated saves: a prop cannot be saved once its game is over. Saves after tip-off
         are still allowed but marked LIVE, which keeps them out of the shared learned correction.
2. **Finish git setup:**
   - [x] Set your commit name and email. GitHub's no-reply address keeps your real email private.
   - [x] Make the first commit.
   - [x] Push to a **private** GitHub repo.
3. **Add a second nightly logging run at 6:45 PM** (needs an admin PowerShell; Task Scheduler refused
   it without one). Catches late injury news and lines closer to closing; the backtest already uses the
   last line logged before tip-off. Run in an **admin** PowerShell:
   `$t = Get-ScheduledTask "NBA Props line log"; Set-ScheduledTask "NBA Props line log" -Trigger @($t.Triggers[0], (New-ScheduledTaskTrigger -Daily -At 6:45PM))`
4. **Model accuracy, once enough data is logged** (in order; check `backtest_out/report.md` first):
   - [ ] **~2-3 weeks (several thousand bets): read the real-lines verdict.** Does the model beat the
         book's Brier overall, and on which stats and books ("By stat" / "By book" tables)? Is the gap
         between "Won" and "Model expected" persistent (overconfidence on picked edges)?
   - [ ] **~3-4 weeks: blend the model with the book's price in the app.** Use the "Blending" table: if
         one model weight is best (or tied) in both halves of the nights, add `MARKET_BLEND = {w}` to
         `model.py` and apply `expit(w*logit(model) + (1-w)*logit(book no-vig))` in `app.py` wherever book
         lines are shown (`app.py` ~line 423). Expect this to fix the picked-edge overconfidence. Later,
         a per-stat weight if the "By stat" table shows big differences.
   - [ ] **~4-6 weeks: refit `CALIBRATION` on real lines.** The current fit uses a stand-in line
         (last-10 average). Add a `--fit-real` option to `backtest.py` that fits the per-stat
         logit(p') = a + b*logit(p) on `real_line_rows`, check it on the later half of the nights,
         and only adopt it if it improves Brier there. Needs a few thousand lines per stat.
   - [ ] **~4-6 weeks: replay vacated minutes from the logged injury report.** In `backtest.py`, for
         nights covered by `injury_reports`, build `out_names` from the last report before tip-off
         (status Out/Doubtful) instead of who actually sat. Compare log score and real-lines Brier
         with both versions: that measures what late scratches cost, and finally tests the
         injured-teammate rate factors (`model.teammate_impact`), which are currently held at 1.
   - [ ] **~1-2 months: real spreads and totals as inputs.** Join `game_lines` (last line before tip)
         into the replay and retune `total_k` and `blow_k` (team total -> pace/usage, spread ->
         blowout minutes) with `--tune --knobs total_k,blow_k` on the logged nights only. The
         ratings-based stand-in tuned to 0; real lines carry far more information. Hold out the
         latest nights to check.
   - [ ] **Focus betting where the edge is.** Once the by-stat/by-book tables are stable, consider
         flagging only those stats/books in the app (e.g. a "trusted" badge) instead of every edge.
   - [ ] **Starting lineups (no free source found yet).** Confirmed starters ~30 min before tip would
         sharpen minutes more than anything else. Look for an API; if found, log them like injuries.
   - [ ] **Last: ML correction layer.** Gradient-boosted model (e.g. LightGBM) on actual/projection
         residuals with features like spread, total, rest, opponent, vacated minutes. Expect ~1-3%;
         add as a multiplier on top of the current model and keep it only if the test-season log score
         and real-lines Brier both improve.
5. **Smaller items:**
   - [ ] Accounts: add a way to reset a forgotten password (there is no email sending yet), and
         consider an invite code so strangers who find the link cannot sign up.
   - [ ] Pin versions in `requirements.txt` and run `pip-audit` now and then.
   - [ ] Log lookups, saves and remaining credits so abuse would be visible.
   - [ ] Consider moving the project out of OneDrive. API keys and `props.db` currently sync to the
         cloud, along with `.git`.

## Open decisions

- **Learned correction:** should it use everyone's graded props (current) or each person's own?
  Shared gives more data; per-person can't be skewed by others. This ties into the backdated-saves fix.
- **Custom domain:** dropped for now. If revisited, the plan was a ~$10/yr domain on Cloudflare with
  a Cloudflare Tunnel replacing ngrok. That gives a real custom address with no ngrok warning page.

## Known limits

- The site is only up while this PC is on and `host.bat` is running.
- **Factors that can't be backtested:** defender matchups, the per-minute part of the
  injured-teammate adjustment, and live-game minute cuts are judgment calls.
- **Backtest vs real use:** the backtest assumes the injury report is always right, so real-world
  gains from vacated minutes will be somewhat smaller (late scratches).
- **Biggest remaining error:** minutes surprises nobody announces ahead of time, like in-game
  injuries, foul trouble and coaching decisions.



- Add multiple legs into one prop and calculate total probability
- Export legs to sportsbook sites to automatically put prop in