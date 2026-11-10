"""Sportsbook prop lines. Primary: The Odds API (https://the-odds-api.com). Fallback: PropLine
(https://prop-line.com), used when The Odds API is out of credits, rejects the key, or is unreachable.

Both serve the same response shape: bookmakers -> markets -> outcomes {name Over/Under,
description = player, point = line, price = American odds}, with the same NBA market keys.

Cost per prop lookup: The Odds API 1 credit (500/month free; finding the game is free).
PropLine 1 request to find the game (cached 10 min) + 1 per lookup (1,000/day free).

The Odds API also returns, per pick, a link that opens the book with that pick in the bet slip
(DraftKings, FanDuel, BetMGM, BetRivers, ESPN BET). PropLine only gives a link to the game page.
"""
import re
import time
from datetime import date, datetime, timedelta, timezone
from urllib.parse import parse_qs, quote, urlsplit

import requests

from model import norm_name

MARKETS = {
    "PTS": "player_points", "REB": "player_rebounds", "AST": "player_assists", "3PM": "player_threes",
    "STL": "player_steals", "BLK": "player_blocks", "TOV": "player_turnovers",
    "PRA": "player_points_rebounds_assists", "P+R": "player_points_rebounds",
    "P+A": "player_points_assists", "R+A": "player_rebounds_assists",
}

# Display names, most popular US books first (this order sorts the results).
BOOK_NAMES = {
    "draftkings": "DraftKings", "fanduel": "FanDuel", "betmgm": "BetMGM", "williamhill_us": "Caesars",
    "espnbet": "ESPN BET", "fanatics": "Fanatics", "betrivers": "BetRivers", "bovada": "Bovada",
}

PROVIDERS = [
    {   # Caesars and Fanatics only return data on The Odds API's paid plans.
        "name": "The Odds API", "secret": "ODDS_API_KEY",
        "base": "https://api.the-odds-api.com/v4/sports/basketball_nba", "auth": "query",
        "books": ["draftkings", "fanduel", "betmgm", "williamhill_us", "espnbet", "fanatics", "betrivers", "bovada"],
        "left_header": "x-requests-remaining", "left_unit": "credits left this month",
    },
    {   # PropLine does not carry Caesars or ESPN BET.
        "name": "PropLine", "secret": "PROPLINE_API_KEY",
        "base": "https://api.prop-line.com/v1/sports/basketball_nba", "auth": "header",
        "books": ["draftkings", "fanduel", "betmgm", "fanatics", "betrivers", "bovada"],
        "left_header": "x-daily-remaining", "left_unit": "requests left today",
    },
]

SKIP_AFTER_REFUSAL = 3600     # seconds to stop trying a provider that is out of quota or rejects the key
EVENTS_TTL = 600              # seconds to reuse a provider's event list
_skip_until: dict = {}        # provider name -> unix time
_events_cache: dict = {}      # provider name -> (fetched at, events)


class OddsError(Exception):
    def __init__(self, msg: str, refused: bool = False):
        super().__init__(msg)
        self.refused = refused  # out of quota / bad key: stop trying this provider for a while


def _get(prov: dict, key: str, path: str, **params) -> tuple[object, int | None]:
    headers = {}
    if prov["auth"] == "header":
        headers["X-API-Key"] = key
    else:
        params["apiKey"] = key
    try:
        r = requests.get(prov["base"] + path, params=params, headers=headers, timeout=20)
    except requests.RequestException:
        raise OddsError(f"Couldn't reach {prov['name']}.")
    if r.status_code in (401, 403):
        raise OddsError(f"{prov['name']} refused the request (bad key or out of credits).", refused=True)
    if r.status_code == 429:
        raise OddsError(f"{prov['name']} is out of requests for now.", refused=True)
    if not r.ok:
        raise OddsError(f"{prov['name']} returned {r.status_code}.")
    left = r.headers.get(prov["left_header"])
    return r.json(), int(float(left)) if left else None


def _tip_us_date(commence: str) -> date:
    t = datetime.fromisoformat(str(commence).replace("Z", "+00:00"))
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    # Shift UTC tip-off back 6h so evening ET/PT games land on their US calendar date.
    return (t.astimezone(timezone.utc) - timedelta(hours=6)).date()


def find_event(prov: dict, key: str, team_nickname: str, game_date: date):
    cached = _events_cache.get(prov["name"])
    if cached and time.time() - cached[0] < EVENTS_TTL:
        events = cached[1]
    else:
        events, _ = _get(prov, key, "/events")
        _events_cache[prov["name"]] = (time.time(), events)
    for ev in events:
        teams = f"{ev['home_team']} {ev['away_team']}"
        if _tip_us_date(ev["commence_time"]) == game_date and team_nickname.lower() in teams.lower():
            return ev
    return None


def parse_lines(payload: dict, market: str, player_name: str) -> list[dict]:
    """One row per book: its main line for this player with over/under prices."""
    target = norm_name(player_name)
    rows = []
    for bk in payload.get("bookmakers", []):
        for m in bk.get("markets", []):
            if m.get("key") != market:
                continue
            by_point = {}
            for o in m.get("outcomes", []):
                if norm_name(o.get("description") or "") != target or o.get("point") is None:
                    continue
                by_point.setdefault(float(o["point"]), {})[str(o["name"]).lower()] = (int(o["price"]), o.get("link"))
            # Main line: the point priced on both sides, closest to even money.
            both = [(pt, p) for pt, p in by_point.items() if "over" in p and "under" in p]
            if both:
                pt, p = min(both, key=lambda x: abs(x[1]["over"][0] - x[1]["under"][0]))
                game = bk.get("link")  # the book's page for the game, used when a pick has no bet-slip link
                rows.append({"book_key": bk["key"], "book": BOOK_NAMES.get(bk["key"], bk.get("title", bk["key"])),
                             "line": pt, "over": p["over"][0], "under": p["under"][0],
                             "over_link": p["over"][1] or game, "under_link": p["under"][1] or game,
                             "direct": bool(p["over"][1] and p["under"][1])})
    order = list(BOOK_NAMES)
    return sorted(rows, key=lambda r: order.index(r["book_key"]) if r["book_key"] in order else 99)


def get_lines(keys: dict, team_nickname: str, game_date: date, stat: str, player_name: str) -> dict:
    """Try each provider with a key, in order, until one answers.
    keys: {secret name: api key}. Returns {rows, provider, left, unit, notes, no_game}."""
    notes, market = [], MARKETS[stat]
    for prov in PROVIDERS:
        key = keys.get(prov["secret"])
        if not key:
            continue
        if time.time() < _skip_until.get(prov["name"], 0):
            notes.append(f"{prov['name']} skipped: it refused the last request (out of credits or bad key).")
            continue
        try:
            ev = find_event(prov, key, team_nickname, game_date)
            if ev is None:
                return {"rows": [], "provider": prov["name"], "left": None, "unit": prov["left_unit"],
                        "notes": notes, "no_game": True}
            payload, left = _get(prov, key, f"/events/{ev['id']}/odds", markets=market,
                                 bookmakers=",".join(prov["books"]), oddsFormat="american",
                                 includeLinks="true", includeSids="true")
            return {"rows": parse_lines(payload, market, player_name), "provider": prov["name"], "left": left,
                    "unit": prov["left_unit"], "notes": notes, "no_game": False}
        except OddsError as e:
            if e.refused:
                _skip_until[prov["name"]] = time.time() + SKIP_AFTER_REFUSAL
            notes.append(str(e))
    return {"rows": [], "provider": None, "left": None, "unit": "", "notes": notes, "no_game": False}


STAT_BY_MARKET = {market: stat for stat, market in MARKETS.items()}


def parse_all_props(payload: dict) -> list[dict]:
    """Every player's main over/under line in every prop market of one game: one row per
    (book, stat, player). Skips alternate, milestone ("20+ points") and period markets."""
    rows = []
    for bk in payload.get("bookmakers", []):
        props = {}
        for m in bk.get("markets", []):
            stat = STAT_BY_MARKET.get(m.get("key"))
            if stat is None or m.get("line_type", "main") != "main" or m.get("period"):
                continue
            for o in m.get("outcomes", []):
                side = str(o.get("name")).lower()
                if side not in ("over", "under") or o.get("point") is None or not o.get("description"):
                    continue
                pid = str(o.get("player_id") or "")   # PropLine: "nba:<NBA.com player id>"
                pid = int(pid[4:]) if pid.startswith("nba:") and pid[4:].isdigit() else None
                d = props.setdefault((stat, norm_name(o["description"])),
                                     {"name": o["description"], "pid": pid, "points": {}})
                d["pid"] = d["pid"] or pid
                d["points"].setdefault(float(o["point"]), {})[side] = int(o["price"])
        for (stat, _), d in props.items():
            # Main line: the point priced on both sides, closest to even money.
            both = [(pt, p) for pt, p in d["points"].items() if "over" in p and "under" in p]
            if both:
                pt, p = min(both, key=lambda x: abs(x[1]["over"] - x[1]["under"]))
                rows.append({"book": bk["key"], "stat": stat, "player_name": d["name"], "player_id": d["pid"],
                             "line": pt, "over": p["over"], "under": p["under"]})
    return rows


# ---------------------------------------------------------------- links into a sportsbook

def fill_link(url, state: str | None = None) -> str | None:
    """A provider link made ready to open. BetMGM and BetRivers run one site per state, so their
    links carry a {state} placeholder; returns None when that can't be filled or the link isn't https."""
    if not isinstance(url, str) or not url.startswith("https://"):
        return None
    url = (url.replace("{state}", (state or "{state}").lower())
           .replace("{pickType}", "single").replace("{wagerAmount}", ""))
    return None if "{" in url else url


def parlay_link(book_key: str, links: list, state: str | None = None) -> str | None:
    """One link that puts every leg in the book's bet slip, built from each leg's single-pick link.
    None for books whose multi-pick format isn't known (BetMGM) or when a link doesn't fit the pattern."""
    try:
        qs = [parse_qs(urlsplit(u).query) for u in links]
        if book_key == "fanduel":
            return "https://sportsbook.fanduel.com/addToBetslip?" + "&".join(
                f"marketId[{i}]={quote(q['marketId'][0])}&selectionId[{i}]={quote(q['selectionId'][0])}"
                for i, q in enumerate(qs))
        if book_key == "draftkings":
            return "https://sportsbook.draftkings.com/?outcomes=" + "+".join(
                quote(q["outcomes"][0], safe="") for q in qs)
        if book_key == "espnbet":
            fields = ("market_selection_id", "odds_numerator", "odds_denominator")
            return "https://sportsbook.thescore.bet/?" + "&".join(
                f"{f}[{i}]={quote(q[f + '[0]'][0])}" for i, q in enumerate(qs) for f in fields)
        if book_key == "betrivers":
            ids = [re.search(r"coupon=[^|]*\|(\d+)\|", u).group(1) for u in links]
            return fill_link(f"{links[0].split('?coupon=')[0]}?coupon=combination|{','.join(ids)}|", state)
    except (KeyError, IndexError, AttributeError):
        return None
    return None


# ---------------------------------------------------------------- game lines (spreads + totals)

def parse_game_lines(events: list) -> list[dict]:
    """One row per (game, book): the home team's spread and the game total."""
    rows = []
    for ev in events:
        home, away = ev.get("home_team"), ev.get("away_team")
        for bk in ev.get("bookmakers", []):
            spread = total = None
            for m in bk.get("markets", []):
                # PropLine files alternate lines, team totals and period lines under the same market keys.
                if m.get("line_type", "main") != "main" or m.get("team") or m.get("period"):
                    continue
                for o in m.get("outcomes", []):
                    # Books shorten team names ("NY Knicks"), so match the home team on its last word.
                    is_home = str(home).split()[-1].lower() in str(o.get("name")).lower()
                    if m.get("key") == "spreads" and is_home and o.get("point") is not None:
                        spread = float(o["point"])
                    if m.get("key") == "totals" and str(o.get("name")).lower() == "over" and o.get("point") is not None:
                        total = float(o["point"])
            if spread is not None or total is not None:
                rows.append({"event_id": str(ev.get("id")), "commence_time": ev.get("commence_time"),
                             "home_team": home, "away_team": away, "book": bk.get("key"),
                             "home_spread": spread, "total": total})
    return rows


def get_game_lines(keys: dict) -> dict:
    """Spreads and totals for every listed NBA game, in one request.
    PropLine is tried first (1 request, 1,000/day free) to save The Odds API's monthly credits
    for player props; The Odds API (2 credits) is the fallback."""
    notes = []
    for prov in sorted(PROVIDERS, key=lambda p: p["name"] != "PropLine"):
        key = keys.get(prov["secret"])
        if not key:
            continue
        try:
            events, left = _get(prov, key, "/odds", markets="spreads,totals", bookmakers=",".join(prov["books"]),
                                oddsFormat="american")
            return {"rows": parse_game_lines(events), "provider": prov["name"], "left": left,
                    "unit": prov["left_unit"], "notes": notes}
        except OddsError as e:
            notes.append(str(e))
    return {"rows": [], "provider": None, "left": None, "unit": "", "notes": notes}
