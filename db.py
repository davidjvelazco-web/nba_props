"""SQLite store for saved props, their results, and the per-stat correction learned from them."""
import sqlite3
from datetime import date, datetime
from pathlib import Path

import pandas as pd

DB_PATH = Path(__file__).with_name("props.db")
CORRECTION_PRIOR = 30  # settled props needed before half the measured bias is applied

SCHEMA = """
CREATE TABLE IF NOT EXISTS props (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    player_id INTEGER NOT NULL,
    player_name TEXT NOT NULL,
    team TEXT, opp TEXT,
    game_date TEXT NOT NULL,
    stat TEXT NOT NULL,
    line REAL NOT NULL,
    side TEXT NOT NULL,              -- 'Over' / 'Under'
    odds INTEGER,
    model_prob REAL,                 -- model probability for the chosen side when saved
    projection_raw REAL,             -- pregame projection before the learned correction
    projection REAL,                 -- projection shown when saved
    is_live INTEGER NOT NULL DEFAULT 0,
    actual REAL,
    outcome TEXT                     -- 'hit' / 'miss' / 'push' / 'void' (did not play)
)"""


def _conn():
    c = sqlite3.connect(DB_PATH)
    c.execute(SCHEMA)
    cols = {r[1] for r in c.execute("PRAGMA table_info(props)")}
    if "book" not in cols:  # added with sportsbook line pulling; older databases lack it
        c.execute("ALTER TABLE props ADD COLUMN book TEXT")
    if "owner" not in cols:  # account id (as text); rows saved before accounts hold a per-browser ID
        c.execute("ALTER TABLE props ADD COLUMN owner TEXT")
    if "bet_links" not in cols:  # JSON {book key: {book, line, odds, link, direct}} for the saved side
        c.execute("ALTER TABLE props ADD COLUMN bet_links TEXT")
    return c


def save_prop(**f) -> int:
    f.setdefault("created_at", datetime.now().isoformat(timespec="seconds"))
    cols = ", ".join(f)
    with _conn() as c:
        cur = c.execute(f"INSERT INTO props ({cols}) VALUES ({', '.join('?' * len(f))})", list(f.values()))
        return cur.lastrowid


def find_duplicate(owner: str, player_id: int, game_date: str, stat: str, side: str, line: float, book) -> dict | None:
    """A prop this owner already saved for the same player, game date, stat and side. Saving it again
    counts as new only when it is at a different sportsbook with a different line (book None = manual entry)."""
    with _conn() as c:
        row = c.execute(
            "SELECT line, book FROM props WHERE owner = ? AND player_id = ? AND game_date = ? AND stat = ? "
            "AND side = ? AND (line = ? OR COALESCE(book, '') = COALESCE(?, '')) ORDER BY line = ? DESC LIMIT 1",
            (owner, player_id, game_date, stat, side, line, book, line)).fetchone()
    return {"line": row[0], "book": row[1]} if row else None


def delete_prop(prop_id: int, owner: str):
    with _conn() as c:
        c.execute("DELETE FROM props WHERE id = ? AND owner = ?", (prop_id, owner))


def all_props(owner: str | None = None) -> pd.DataFrame:
    """Everyone's props, or only one account's when owner is given."""
    with _conn() as c:
        if owner is None:
            return pd.read_sql("SELECT * FROM props ORDER BY game_date DESC, id DESC", c)
        return pd.read_sql("SELECT * FROM props WHERE owner = ? ORDER BY game_date DESC, id DESC", c,
                           params=(owner,))


def move_props(old_owner: str, new_owner: str) -> int:
    """Hand one owner's props to another (a browser's pre-account list to its account). Returns how many."""
    with _conn() as c:
        return c.execute("UPDATE props SET owner = ? WHERE owner = ?", (new_owner, old_owner)).rowcount


def settle(fetch_logs, stat_cols: dict, today: date) -> int:
    """Fill in actual/outcome for unsettled props whose game is over.
    fetch_logs(player_id, game_date) -> player game log DataFrame. Returns number settled."""
    df = all_props()
    pending = df[df["outcome"].isna() & (pd.to_datetime(df["game_date"]).dt.date < today)]
    n = 0
    with _conn() as c:
        for pid, grp in pending.groupby("player_id"):
            logs = fetch_logs(int(pid), today)
            for _, p in grp.iterrows():
                g = logs[logs["GAME_DATE"].dt.date == date.fromisoformat(p["game_date"])] if not logs.empty else logs
                if g.empty:
                    actual, outcome = None, "void"
                else:
                    actual = float(g.iloc[0][stat_cols[p["stat"]]].sum())
                    if actual == p["line"]:
                        outcome = "push"
                    else:
                        went_over = actual > p["line"]
                        outcome = "hit" if went_over == (p["side"] == "Over") else "miss"
                c.execute("UPDATE props SET actual = ?, outcome = ? WHERE id = ?", (actual, outcome, int(p["id"])))
                n += 1
    return n


def correction(stat: str, owners: list[str]) -> dict:
    """Multiplicative fix for the model's pregame projection on this stat, learned from the settled
    props of the given owners (the trusted accounts): actual total / projected total, shrunk toward 1
    until there is enough history."""
    df = all_props()
    s = df[(df["stat"] == stat) & (df["is_live"] == 0) & df["actual"].notna() & (df["projection_raw"] > 0)
           & df["owner"].isin(owners)]
    n = len(s)
    if n == 0:
        return {"n": 0, "raw": 1.0, "factor": 1.0}
    raw = s["actual"].sum() / s["projection_raw"].sum()
    return {"n": n, "raw": raw, "factor": 1 + (raw - 1) * n / (n + CORRECTION_PRIOR)}


def american_profit(odds) -> float:
    if odds is None or pd.isna(odds):
        odds = -110
    return 100 * 100 / -odds if odds < 0 else float(odds)
