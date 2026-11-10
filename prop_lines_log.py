"""Log tonight's player-prop lines at each sportsbook into props.db (table prop_lines).

Past prop lines can't be bought back, so this collects them night by night. Once enough nights are
logged, `python backtest.py` scores the model against the real lines: whether it forecasts better than
the books' own prices, and what betting its edges would have returned.

Run once a day before the first tip-off (run_lines_log.bat runs it after lines_log.py). Uses PropLine
only: one request per game covers every prop market (1,000 requests a day free). The Odds API would
cost about 11 credits a game, so it is not used here.

    python prop_lines_log.py
"""
import sqlite3
import sys
from datetime import datetime, timedelta, timezone

import odds as O
from db import DB_PATH
from lines_log import load_keys

HOURS_AHEAD = 12   # only games tipping off within this many hours: tonight's slate, not tomorrow's

SCHEMA = """
CREATE TABLE IF NOT EXISTS prop_lines (
    fetched_at TEXT NOT NULL,        -- UTC, ISO
    provider TEXT NOT NULL,
    event_id TEXT,
    commence_time TEXT,              -- UTC tip-off from the provider
    home_team TEXT, away_team TEXT,
    book TEXT,
    stat TEXT NOT NULL,              -- the app's stat code: PTS, REB, PRA, ...
    player_name TEXT NOT NULL,
    player_id INTEGER,               -- NBA.com player id when the provider gives it
    line REAL NOT NULL,              -- the book's main line
    over_odds INTEGER, under_odds INTEGER
)"""
INDEX = "CREATE INDEX IF NOT EXISTS prop_lines_game ON prop_lines (commence_time, player_id, stat)"


def tip_time(ev: dict):
    try:
        t = datetime.fromisoformat(str(ev["commence_time"]).replace("Z", "+00:00"))
    except (KeyError, ValueError):
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def main() -> int:
    prov = next(p for p in O.PROVIDERS if p["name"] == "PropLine")
    key = load_keys().get(prov["secret"])
    if not key:
        print("No PROPLINE_API_KEY in .streamlit/secrets.toml; no prop lines logged.")
        return 1
    now = datetime.now(timezone.utc)
    try:
        events, _ = O._get(prov, key, "/events")
    except O.OddsError as e:
        print(f"{e} No prop lines logged.")
        return 1
    tonight = [ev for ev in events if (t := tip_time(ev)) and now < t <= now + timedelta(hours=HOURS_AHEAD)]

    rows, left, failed = [], None, 0
    for ev in tonight:
        try:
            payload, left = O._get(prov, key, f"/events/{ev['id']}/odds", markets=",".join(O.MARKETS.values()),
                                   bookmakers=",".join(prov["books"]), oddsFormat="american")
        except O.OddsError as e:
            failed += 1
            print(e)
            if e.refused:   # out of requests or bad key: the remaining games would fail the same way
                break
            continue
        rows += [(now.isoformat(timespec="seconds"), prov["name"], str(ev["id"]), ev["commence_time"],
                  ev.get("home_team"), ev.get("away_team"), r["book"], r["stat"], r["player_name"], r["player_id"],
                  r["line"], r["over"], r["under"]) for r in O.parse_all_props(payload)]

    with sqlite3.connect(DB_PATH) as c:
        c.execute(SCHEMA)
        c.execute(INDEX)
        c.executemany("INSERT INTO prop_lines (fetched_at, provider, event_id, commence_time, home_team, away_team, "
                      "book, stat, player_name, player_id, line, over_odds, under_odds) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      rows)
    players = len({r[9] or r[8] for r in rows})
    print(f"{now:%Y-%m-%d %H:%M} UTC: logged {len(rows)} prop lines for {players} players in "
          f"{len(tonight) - failed} of {len(tonight)} games tipping in the next {HOURS_AHEAD} hours from {prov['name']}"
          + (f" · {left} {prov['left_unit']}" if left is not None else "") + ".")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
