# NBA Props: where things stand and what's next

Last updated 2026-11-10. To pick up again, start a session in this folder and say "read ROADMAP.md".
Product background is in `PRODUCT.md`; the design system is in `DESIGN.md`.

## Where things stand

- **App:** prop projections, live box-score mode, injured-teammate adjustments, book lines, and private
  saved props per browser. Launch with `run.bat` (this PC only) or `host.bat` (public link via ngrok).
- **Model:** backtested on past seasons. It beats season-average and last-10 baselines on every stat.
  The biggest recent gain was vacated minutes; see `backtest_out/report.md`.
- **Odds:** The Odds API first, PropLine as fallback. Keys are in `.streamlit/secrets.toml`.
- **Game-line logging:** a Windows scheduled task, "NBA Props line log", runs daily at 5:30 PM.
  The first run is 2026-11-10. Output goes to `lines_log.txt` and the `game_lines` table in `props.db`.
- **Hosting:** ngrok is set up and `NGROK_DOMAIN` is in secrets. No password, by choice.
- **Git:** the repo is initialized and files are staged, but nothing is committed yet.

## Next up, in priority order

1. **Lock down the public site** (from the 2026-11-09 security review):
   - [ ] Set `showErrorDetails = "none"` under `[client]` in `.streamlit/config.toml`. Crash pages
         currently show your Windows username and file paths.
   - [ ] Add `--server.address 127.0.0.1` to `run.bat`. It currently serves to anyone on the same Wi-Fi.
   - [ ] Rate-limit visitors. Fetch book lines only when someone clicks a button, cap lookups per
         browser per hour, and limit the game date to the next few days. Visitors can currently drain
         the 500/month Odds API credits and get the home IP throttled by NBA.com.
   - [ ] Block backdated saves: only allow today or later, and only before tip-off. Right now anyone
         can save past games and skew the shared learned correction for everyone.
2. **Finish git setup:**
   - [ ] Set your commit name and email. GitHub's no-reply address keeps your real email private.
   - [ ] Make the first commit.
   - [ ] Optionally, push to a **private** GitHub repo.
3. **Check line logging is working:** after the first run, `lines_log.txt` should exist and show
   games logged. If it's missing, check the task in Task Scheduler.
4. **Test real betting lines in the model:** once a few months of nights are logged, backtest
   using the real spread and total. The ratings-based stand-in was too weak to use.
5. **Smaller items:**
   - [ ] Add a "Reset my ID" option for saved props, and the `Secure` flag on the cookie.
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
