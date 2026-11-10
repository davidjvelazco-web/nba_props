"""Log tonight's NBA spreads and totals at each sportsbook into props.db (table game_lines).

Run once a day, about an hour before the first tip-off (Windows Task Scheduler runs it at 5:30 PM;
see run_lines_log.bat). After enough nights, the backtest can test real betting lines as a model input.

    python lines_log.py
"""
import os
import sqlite3
import sys
import tomllib
from datetime import datetime, timezone
from pathlib import Path

import odds as O
from db import DB_PATH

SECRETS = Path(__file__).with_name(".streamlit") / "secrets.toml"

SCHEMA = """
CREATE TABLE IF NOT EXISTS game_lines (
    fetched_at TEXT NOT NULL,        -- UTC, ISO
    provider TEXT NOT NULL,
    event_id TEXT,
    commence_time TEXT,              -- UTC tip-off from the provider
    home_team TEXT, away_team TEXT,
    book TEXT,
    home_spread REAL,                -- e.g. -6.5 = home team favored by 6.5
    total REAL
)"""


def load_keys() -> dict:
    keys = {}
    if SECRETS.exists():
        with open(SECRETS, "rb") as f:
            keys.update({k: v for k, v in tomllib.load(f).items() if isinstance(v, str)})
    for p in O.PROVIDERS:
        keys[p["secret"]] = keys.get(p["secret"]) or os.environ.get(p["secret"])
    return {k: v for k, v in keys.items() if v}


def upcoming(rows: list, now: datetime) -> list:
    """Only games that haven't started: lines after tip-off are live lines, not closing lines."""
    out = []
    for r in rows:
        try:
            tip = datetime.fromisoformat(str(r["commence_time"]).replace("Z", "+00:00"))
            if tip.tzinfo is None:
                tip = tip.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
        if tip > now:
            out.append(r)
    return out


def main() -> int:
    keys = load_keys()
    if not keys:
        print("No ODDS_API_KEY or PROPLINE_API_KEY in .streamlit/secrets.toml; nothing logged.")
        return 1
    now = datetime.now(timezone.utc)
    res = O.get_game_lines(keys)
    for n in res["notes"]:
        print(n)
    if not res["provider"]:
        print("No provider answered; nothing logged.")
        return 1
    rows = upcoming(res["rows"], now)
    with sqlite3.connect(DB_PATH) as c:
        c.execute(SCHEMA)
        c.executemany(
            "INSERT INTO game_lines (fetched_at, provider, event_id, commence_time, home_team, away_team, book, "
            "home_spread, total) VALUES (?,?,?,?,?,?,?,?,?)",
            [(now.isoformat(timespec="seconds"), res["provider"], r["event_id"], r["commence_time"], r["home_team"],
              r["away_team"], r["book"], r["home_spread"], r["total"]) for r in rows])
    games = len({r["event_id"] for r in rows})
    left = f" · {res['left']} {res['unit']}" if res["left"] is not None else ""
    print(f"{now:%Y-%m-%d %H:%M} UTC: logged {len(rows)} lines for {games} upcoming games from {res['provider']}{left}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
