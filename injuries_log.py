"""Log the current ESPN NBA injury report into props.db (table injury_reports).

Past injury reports can't be fetched later, so this collects them night by night, like the line logs.
Once enough nights are logged, the backtest can replay the model with what was known before tip-off
(who was listed Out or Doubtful) instead of who actually sat. That measures the real-world value of the
vacated-minutes and injured-teammate adjustments, and how much late scratches cost.

Run before tip-off (run_lines_log.bat runs it with the line logs). Free: one ESPN request per run.

    python injuries_log.py
"""
import sqlite3
import sys
from datetime import datetime, timezone

from nba_api.stats.static import players

import model as M
from db import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS injury_reports (
    fetched_at TEXT NOT NULL,        -- UTC, ISO
    player_name TEXT NOT NULL,
    player_id INTEGER,               -- NBA.com player id, matched by name (NULL if no match)
    team TEXT,                       -- NBA.com full team name
    status TEXT,                     -- ESPN status: Out, Doubtful, Questionable, Day-To-Day, ...
    comment TEXT
)"""
INDEX = "CREATE INDEX IF NOT EXISTS injury_reports_player ON injury_reports (player_id, fetched_at)"


def main() -> int:
    now = datetime.now(timezone.utc)
    try:
        report = M.espn_injuries()
    except Exception as e:   # network or ESPN format change
        print(f"{now:%Y-%m-%d %H:%M} UTC: ESPN injury report failed ({e}); nothing logged.")
        return 1
    ids = {M.norm_name(p["full_name"]): p["id"] for p in players.get_active_players()}
    rows = [(now.isoformat(timespec="seconds"), v["name"], ids.get(key), v["team"], v["status"], v["comment"])
            for key, v in report.items()]
    with sqlite3.connect(DB_PATH) as c:
        c.execute(SCHEMA)
        c.execute(INDEX)
        c.executemany("INSERT INTO injury_reports (fetched_at, player_name, player_id, team, status, comment) "
                      "VALUES (?,?,?,?,?,?)", rows)
    unmatched = sum(r[2] is None for r in rows)
    out = sum(r[4] in ("Out", "Doubtful") for r in rows)
    print(f"{now:%Y-%m-%d %H:%M} UTC: logged {len(rows)} injury-report entries ({out} Out/Doubtful) from ESPN"
          + (f"; {unmatched} not matched to an NBA.com id" if unmatched else "") + ".")
    return 0


if __name__ == "__main__":
    sys.exit(main())
