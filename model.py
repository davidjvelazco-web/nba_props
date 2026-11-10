"""Data fetching and probability model for NBA player props.

Projection = per-minute rate (recency weighted, pulled toward the league rate when history is thin)
             x projected minutes x opponent team-defense factor x defender factor x return-from-injury factor
Probability comes from a negative binomial (or Poisson) averaged over ten minutes scenarios, from a
short night to a long one, with a spread that blends the player's own history with the stat's norm.
"""
import re
import time
import unicodedata
from datetime import date

import numpy as np
import pandas as pd
import requests
from nba_api.stats.endpoints import (commonteamroster, leaguedashteamstats, leaguegamelog,
                                     leagueseasonmatchups, playergamelog, teamgamelog)
from nba_api.stats.static import players, teams
from scipy import stats as sps

STATS = {
    "PTS": ["PTS"], "REB": ["REB"], "AST": ["AST"], "3PM": ["FG3M"],
    "STL": ["STL"], "BLK": ["BLK"], "TOV": ["TOV"],
    "PRA": ["PTS", "REB", "AST"], "P+R": ["PTS", "REB"],
    "P+A": ["PTS", "AST"], "R+A": ["REB", "AST"],
}

# Tunable model knobs
RATE_HALF_LIFE = 45      # games: per-minute production decays by half every 45 games back (backtest-tuned)
MIN_HALF_LIFE = 5        # games: minutes react fast to role changes (backtest-tuned)
SEASON_DECAY = 0.4       # extra weight multiplier per season back (last season x0.4, two back x0.16; backtest-tuned)
TEAM_DEF_SHRINK = 0.75   # keep 75% of the opponent's deviation from league average (backtest-tuned)
DEFENDER_PRIOR_POSS = 100  # possessions of "league-average" prior blended into each defender
RETURN_MIN_FACTORS = [0.85, 0.90, 0.95]  # minutes multiplier for games 1-3 back from a 3+ game absence
RETURN_MIN_MISSED = 3
RETURN_CUT_DEFAULT = False  # backtest showed no benefit; the app's toggle starts off
DISPERSION_SCALE = 1.1      # widens the outcome spread a little (backtest-tuned)
# Per-stat recalibration of P(over): logit(p') = a + b * logit(p). Fit by `python backtest.py --tune` on
# 2024-25 and checked on 2025-26 and 2026-27. Corrects the model's tilt toward unders and its
# overconfidence at the extremes. Refit whenever the settings above change.
CALIBRATION = {
    'PTS': (0.0535, 0.9424), 'REB': (-0.001, 0.9479), 'AST': (-0.0005, 0.9883), '3PM': (0.0421, 1.0931),
    'STL': (0.0328, 0.9428), 'BLK': (-0.1281, 0.9247), 'TOV': (0.0304, 1.0468), 'PRA': (0.0841, 1.0428),
    'P+R': (0.0623, 1.0019), 'P+A': (0.0576, 0.9753), 'R+A': (0.0289, 0.9466),
}
# Vacated minutes (backtest-tuned, the largest single gain): when regulars sit, the remaining players
# share their minutes evenly; when regulars return, minutes come back down. Measured against how many
# minutes were vacated in his own recent games, so absences already in his recent average aren't double counted.
VACANCY_MINUTES = 0.5    # share of the vacated-minutes difference that shows up in his minutes
ROTATION_SIZE = 8        # vacated minutes are split across ~8 remaining rotation players
REGULAR_MIN = 15         # a regular averages 15+ minutes over his last 10 games...
REGULAR_RECENT = 10      # ...and has played for the team within its last 10 games
MAX_MINUTES = 44.0
# Thin histories (backtest-tuned): each per-minute rate is blended with the league rate, as if the player
# had this many extra recency-weighted minutes at the league rate. Matters for players with few games.
RATE_PRIOR_MIN = {"PTS": 50, "REB": 50, "AST": 50, "FG3M": 50, "STL": 200, "BLK": 50, "TOV": 100}
LEAGUE_RATE = {'PTS': 0.4736, 'REB': 0.18, 'AST': 0.1076, 'FG3M': 0.0521, 'STL': 0.0305, 'BLK': 0.0203, 'TOV': 0.0545}
# Spread (backtest-tuned): a player's own variance-to-mean ratio is noisy, so it is blended with the
# stat's typical ratio; his own history gets half the weight at 40 effective games.
DISPERSION_PRIOR_GAMES = 40
DISPERSION_NORM = {'PTS': 3.69, 'REB': 1.523, 'AST': 1.362, '3PM': 1.238, 'STL': 1.148, 'BLK': 1.135, 'TOV': 1.134,
                   'PRA': 3.954, 'P+R': 3.857, 'P+A': 3.672, 'R+A': 1.843}
# Minutes scenarios (backtest-tuned): actual minutes divided by projected minutes at the 5th, 15th, ...
# 95th percentile, by projected-minutes bucket, scaled to average 1. The outcome distribution is the
# average over these ten equally likely nights, which captures early exits and extended runs.
MINUTE_BUCKETS = (12, 20, 28)   # projected minutes: under 12, 12-20, 20-28, 28+
MINUTE_SCENARIOS = (
    (0.170, 0.298, 0.433, 0.577, 0.731, 0.921, 1.142, 1.412, 1.784, 2.533),
    (0.292, 0.554, 0.725, 0.841, 0.940, 1.033, 1.134, 1.261, 1.442, 1.778),
    (0.578, 0.747, 0.840, 0.910, 0.970, 1.034, 1.096, 1.163, 1.253, 1.408),
    (0.702, 0.833, 0.901, 0.954, 0.996, 1.032, 1.069, 1.109, 1.159, 1.246),
)
SCENARIO_SPREAD = 0.7           # share of the spread left inside one scenario; the rest is minutes

ESPN = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba"
TEAMS = teams.get_teams()
TEAM_BY_ABBR = {t["abbreviation"]: t for t in TEAMS}
TEAM_BY_NAME = {t["full_name"]: t for t in TEAMS}
ESPN_NAMES = {"LA Clippers": "Los Angeles Clippers"}  # ESPN team names that differ from NBA.com's


def season_str(d: date, back: int = 0) -> str:
    y = (d.year if d.month >= 10 else d.year - 1) - back
    return f"{y}-{(y + 1) % 100:02d}"


def norm_name(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", "", s)
    return re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s).strip().replace("  ", " ")


def _call(endpoint, **kw):
    """nba_api call, paced and retried (stats.nba.com throttles bursts and occasionally times out)."""
    for attempt in range(3):
        try:
            time.sleep(0.6)
            return endpoint(timeout=30, **kw).get_data_frames()[0]
        except Exception:
            if attempt == 2:
                raise
            time.sleep(5 * (attempt + 1))


# ---------------------------------------------------------------- data

def active_players():
    return sorted(players.get_active_players(), key=lambda p: p["full_name"])


def game_logs(player_id: int, today: date, n_seasons: int = 3) -> pd.DataFrame:
    frames = []
    for back in range(n_seasons):
        df = _call(playergamelog.PlayerGameLog, player_id=player_id, season=season_str(today, back))
        if not df.empty:
            df["SEASONS_BACK"] = back
            frames.append(df)
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    df["GAME_DATE"] = pd.to_datetime(df["GAME_DATE"], format="%b %d, %Y")
    df = df.sort_values("GAME_DATE", ascending=False).reset_index(drop=True)
    df["MIN"] = df["MIN"].astype(float)
    return df[df["MIN"] > 0].reset_index(drop=True)


def current_team(logs: pd.DataFrame) -> dict:
    abbr = logs.iloc[0]["MATCHUP"].split(" ")[0]
    return TEAM_BY_ABBR[abbr]


def espn_injuries() -> dict:
    """{normalized player name: {name, team, status, comment}}"""
    data = requests.get(f"{ESPN}/injuries", timeout=20).json()
    out = {}
    for team in data.get("injuries", []):
        for inj in team.get("injuries", []):
            name = inj["athlete"]["displayName"]
            out[norm_name(name)] = {"name": name, "team": ESPN_NAMES.get(team.get("displayName"), team.get("displayName")),
                                    "status": inj.get("status"), "comment": inj.get("shortComment", "")}
    return out


def espn_opponent(team_full_name: str, d: date):
    """Opponent's NBA team dict if the team plays on date d, else None."""
    data = requests.get(f"{ESPN}/scoreboard", params={"dates": d.strftime("%Y%m%d")}, timeout=20).json()
    for ev in data.get("events", []):
        names = [ESPN_NAMES.get(n, n) for n in (c["team"]["displayName"] for c in ev["competitions"][0]["competitors"])]
        if team_full_name in names:
            other = [n for n in names if n != team_full_name][0]
            return TEAM_BY_NAME.get(other)
    return None


def team_defense_factors(today: date) -> pd.DataFrame:
    """Opponent stats allowed per game, as a ratio to league average, per team."""
    df = _call(leaguedashteamstats.LeagueDashTeamStats, measure_type_detailed_defense="Opponent",
               per_mode_detailed="PerGame", season=season_str(today))
    if df.empty or df["GP"].min() < 5:  # too early in the season: use last season
        df = _call(leaguedashteamstats.LeagueDashTeamStats, measure_type_detailed_defense="Opponent",
                   per_mode_detailed="PerGame", season=season_str(today, 1))
    cols = {c: f"OPP_{c}" for c in ["PTS", "REB", "AST", "FG3M", "STL", "BLK", "TOV"]}
    out = pd.DataFrame({"TEAM_ID": df["TEAM_ID"]})
    for c, oc in cols.items():
        out[c] = df[oc] / df[oc].mean()
    return out.set_index("TEAM_ID")


def defender_matchups(player_id: int, opp_team_id: int, today: date) -> tuple[pd.DataFrame, float]:
    """Possessions this player was guarded by each opponent defender (this + last season),
    plus the player's baseline points per possession against everyone."""
    vs_opp, vs_all = [], []
    for back in range(2):
        s = season_str(today, back)
        vs_opp.append(_call(leagueseasonmatchups.LeagueSeasonMatchups, off_player_id_nullable=player_id,
                            def_team_id_nullable=opp_team_id, season=s))
        vs_all.append(_call(leagueseasonmatchups.LeagueSeasonMatchups, off_player_id_nullable=player_id, season=s))
    allm = pd.concat(vs_all)
    baseline = {k: allm[col].sum() / allm["PARTIAL_POSS"].sum() if allm["PARTIAL_POSS"].sum() else np.nan
                for k, col in [("PTS", "PLAYER_PTS"), ("FG3M", "MATCHUP_FG3M")]}
    m = pd.concat(vs_opp)
    if m.empty:
        return m, baseline
    m = (m.groupby(["DEF_PLAYER_ID", "DEF_PLAYER_NAME"], as_index=False)
          [["PARTIAL_POSS", "PLAYER_PTS", "MATCHUP_FG3M", "MATCHUP_FGA"]].sum())
    return m.sort_values("PARTIAL_POSS", ascending=False), baseline


def roster_ids(team_id: int, today: date) -> set:
    df = _call(commonteamroster.CommonTeamRoster, team_id=team_id, season=season_str(today))
    return set(df["PLAYER_ID"])


def team_game_dates(team_id: int, today: date) -> list:
    df = _call(teamgamelog.TeamGameLog, team_id=team_id, season=season_str(today))
    return sorted(pd.to_datetime(df["GAME_DATE"], format="%b %d, %Y"))


# ---------------------------------------------------------------- model

def recency_weights(logs: pd.DataFrame, half_life: float) -> np.ndarray:
    idx = np.arange(len(logs))
    return 0.5 ** (idx / half_life) * SEASON_DECAY ** logs["SEASONS_BACK"].to_numpy()


def return_from_injury(logs: pd.DataFrame, team_dates: list) -> dict:
    """Detect a recent absence of RETURN_MIN_MISSED+ straight team games and how many games
    the player has played since. The upcoming game is game (games_back + 1) after returning."""
    played = set(logs["GAME_DATE"])
    flags = [d in played for d in team_dates]  # chronological
    streak, games_back, i = 0, 0, len(flags) - 1
    while i >= 0 and flags[i]:
        games_back += 1
        i -= 1
    while i >= 0 and not flags[i]:
        streak += 1
        i -= 1
    hit = streak >= RETURN_MIN_MISSED and games_back < len(RETURN_MIN_FACTORS)
    return {"missed": streak, "games_back": games_back,
            "factor": RETURN_MIN_FACTORS[games_back] if hit else 1.0}


def defender_factor(matchups: pd.DataFrame, baseline: dict, stat: str, excluded_ids: set):
    """Possession-weighted effect of the opponent defenders who will actually play, shrunk toward 1."""
    if stat not in baseline or matchups.empty or not baseline[stat] > 0:
        return 1.0, pd.DataFrame()
    col = "PLAYER_PTS" if stat == "PTS" else "MATCHUP_FG3M"
    m = matchups[~matchups["DEF_PLAYER_ID"].isin(excluded_ids)].copy()
    if m.empty:
        return 1.0, m
    b = baseline[stat]
    m["effect"] = ((m[col] + DEFENDER_PRIOR_POSS * b) / (m["PARTIAL_POSS"] + DEFENDER_PRIOR_POSS)) / b
    f = float(np.average(m["effect"], weights=m["PARTIAL_POSS"]))
    return f, m


def minute_scenarios(proj_min: float) -> tuple:
    return MINUTE_SCENARIOS[int(np.digitize(proj_min, MINUTE_BUCKETS))]


def _count_dist(mean: float, var: float):
    mean = max(mean, 1e-9)
    if var <= mean * 1.0001:
        return sps.poisson(mean)
    n = mean ** 2 / (var - mean)
    return sps.nbinom(n, n / (n + mean))


class ScenarioMix:
    """A count distribution averaged over equally likely minutes scenarios; each scenario scales the
    mean (and the variance with it). Offers the parts of the scipy interface the app uses."""

    def __init__(self, mean: float, var: float, ratios):
        self.parts = [_count_dist(mean * r, var * r) for r in ratios]

    def pmf(self, x):
        return np.mean([d.pmf(x) for d in self.parts], axis=0)

    def cdf(self, x):
        return np.mean([d.cdf(x) for d in self.parts], axis=0)

    def ppf(self, q: float) -> int:
        return int(np.searchsorted(self.cdf(np.arange(0, 400)), q))


def prob_over_under(mean: float, var: float, line: float, scenarios=None) -> dict:
    """P(over), P(under), P(push) for an integer-valued stat. With scenarios (project()["scenarios"]),
    var is the variance inside one minutes scenario and the result averages over them."""
    dist = ScenarioMix(mean, var, scenarios) if scenarios is not None else _count_dist(mean, var)
    if float(line).is_integer():
        push = float(dist.pmf(line))
        under = float(dist.cdf(line - 1))
    else:
        push = 0.0
        under = float(dist.cdf(np.floor(line)))
    return {"over": 1 - under - push, "under": under, "push": push, "dist": dist}


def calibrate(pr: dict, stat: str) -> dict:
    """Apply the backtest-fitted recalibration to a pregame prob_over_under result.
    Not for live games: it was fit on pregame projections."""
    a, b = CALIBRATION.get(stat, (0.0, 1.0))
    p = min(max(pr["over"], 1e-6), 1 - 1e-6)
    over = 1 / (1 + np.exp(-(a + b * np.log(p / (1 - p)))))
    over = min(over, 1 - pr["push"])
    return {**pr, "over": float(over), "under": float(1 - pr["push"] - over), "raw_over": pr["over"]}


def american(p: float) -> str:
    if p <= 0 or p >= 1:
        return "n/a"
    return f"{-round(100 * p / (1 - p)):+d}" if p >= 0.5 else f"+{round(100 * (1 - p) / p)}"


def implied(odds: int) -> float:
    return -odds / (-odds + 100) if odds < 0 else 100 / (odds + 100)


def parlay(probs: list, odds: list) -> dict:
    """Chance that every leg hits, treating the legs as independent, against the book's parlay price
    (each leg's decimal odds multiplied). odds: American price per leg, None where unknown; the price,
    edge and EV per $100 are None unless every leg has one."""
    p = float(np.prod(probs))
    if any(o is None for o in odds):
        return {"prob": p, "decimal": None, "implied": None, "edge": None, "ev": None}
    dec = float(np.prod([1 / implied(int(o)) for o in odds]))
    return {"prob": p, "decimal": dec, "implied": 1 / dec, "edge": p - 1 / dec,
            "ev": p * (dec - 1) * 100 - (1 - p) * 100}


def project(logs: pd.DataFrame, stat: str, team_def: pd.DataFrame, opp_id, def_factors: dict,
            min_factor: float, rate_adj: dict | None = None, vacancy: dict | None = None) -> dict:
    """def_factors: {component stat: defender factor}; rate_adj: {component stat: teammate-absence
    multiplier on the per-minute rate}; vacancy: {"tonight": vacated minutes tonight,
    "by_game": {Game_ID: vacated minutes in that game}} from vacancy_inputs(). Returns projection details."""
    rate_adj = rate_adj or {}
    comps = STATS[stat]
    w_rate = recency_weights(logs, RATE_HALF_LIFE)
    w_min = recency_weights(logs, MIN_HALF_LIFE)
    hist_min = float(np.average(logs["MIN"], weights=w_min))
    vac_add, vac_hist = 0.0, None
    if vacancy is not None:
        past = logs["Game_ID"].map(vacancy["by_game"]).to_numpy(dtype=float)
        known = ~np.isnan(past)
        if known.any():
            vac_hist = float(np.average(past[known], weights=w_min[known]))
            vac_add = VACANCY_MINUTES * (vacancy["tonight"] - vac_hist) / ROTATION_SIZE
    proj_min = min(max(hist_min + vac_add, 0.0), MAX_MINUTES) * min_factor

    parts, mean = [], 0.0
    w_minutes = float((w_rate * logs["MIN"]).sum())
    for c in comps:
        prior = RATE_PRIOR_MIN[c]
        rate = (float((w_rate * logs[c]).sum()) + prior * LEAGUE_RATE[c]) / (w_minutes + prior)
        tf = 1.0
        if opp_id is not None and opp_id in team_def.index:
            tf = 1 + TEAM_DEF_SHRINK * (team_def.loc[opp_id, c] - 1)
        df_ = def_factors.get(c, 1.0)
        tm = rate_adj.get(c, 1.0)
        val = rate * proj_min * tf * df_ * tm
        parts.append({"stat": c, "per_min": rate, "team_def": tf, "defenders": df_, "teammates": tm, "proj": val})
        mean += val

    total = logs[comps].sum(axis=1)
    hist_mean = float(np.average(total, weights=w_rate))
    hist_var = float(np.average((total - hist_mean) ** 2, weights=w_rate))
    own = (hist_var / hist_mean if hist_mean > 0 else 1.0) * DISPERSION_SCALE
    n_eff = float(w_rate.sum() ** 2 / (w_rate ** 2).sum())   # effective number of games behind the estimate
    trust = n_eff / (n_eff + DISPERSION_PRIOR_GAMES)
    dispersion = trust * own + (1 - trust) * DISPERSION_NORM[stat]
    # "var" is the variance inside one minutes scenario; prob_over_under averages over "scenarios".
    return {"mean": mean, "var": max(dispersion * SCENARIO_SPREAD, 1.0) * mean, "dispersion": dispersion,
            "scenarios": minute_scenarios(proj_min),
            "hist_min": hist_min, "proj_min": proj_min, "parts": parts, "total": total,
            "vac_add": vac_add, "vac_hist": vac_hist}


# ---------------------------------------------------------------- vacated minutes

def league_logs(season: str) -> pd.DataFrame:
    """Every player-game of a season (one request)."""
    df = _call(leaguegamelog.LeagueGameLog, season=season, player_or_team_abbreviation="P")
    df["GAME_DATE"] = pd.to_datetime(df["GAME_DATE"])
    df["MIN"] = df["MIN"].astype(float)
    return df[df["MIN"] > 0]


def team_vacancies(team_logs: pd.DataFrame) -> tuple[dict, dict]:
    """One team's player-games for one season -> ({GAME_ID: (vacated minutes, vacated FGA)},
    {PLAYER_ID: (name, recent avg minutes)} for the players who count as regulars going into its next game).
    Vacated = the recent averages of regulars who did not play that game. Shared with backtest.py."""
    hist, last_seen, names, vac = {}, {}, {}, {}
    gi = -1
    for gi, (gid, game) in enumerate(team_logs.sort_values("GAME_DATE").groupby("GAME_ID", sort=False)):
        tonight = set(game["PLAYER_ID"])
        m_min = m_fga = 0.0
        for pid, h in hist.items():
            if pid in tonight or len(h) < 3 or gi - last_seen[pid] > REGULAR_RECENT:
                continue
            recent = h[-10:]
            avg_min = float(np.mean([x[0] for x in recent]))
            if avg_min >= REGULAR_MIN:
                m_min += avg_min
                m_fga += float(np.mean([x[1] for x in recent]))
        vac[gid] = (m_min, m_fga)
        for r in game.itertuples():
            hist.setdefault(r.PLAYER_ID, []).append((r.MIN, r.FGA))
            last_seen[r.PLAYER_ID] = gi
            names[r.PLAYER_ID] = r.PLAYER_NAME
    nxt = gi + 1
    regulars = {}
    for pid, h in hist.items():
        avg_min = float(np.mean([x[0] for x in h[-10:]]))
        if len(h) >= 3 and nxt - last_seen[pid] <= REGULAR_RECENT and avg_min >= REGULAR_MIN:
            regulars[pid] = (names[pid], avg_min)
    return vac, regulars


def vacancy_inputs(player_id: int, logs: pd.DataFrame, league: list, team_abbr: str, out_names: set) -> dict:
    """Inputs for project(vacancy=...).
    league: league_logs() frames, current season first. out_names: normalized names listed Out/Doubtful.
    by_game covers every past game of his in those seasons; tonight sums the regulars on his current
    team who are listed out (not counting him)."""
    teams_played = set(logs["MATCHUP"].str.split(" ").str[0])
    by_game, regulars_now = {}, {}
    for i, lg in enumerate(league):
        for team in teams_played:
            vac, regs = team_vacancies(lg[lg["TEAM_ABBREVIATION"] == team])
            by_game.update({gid: v[0] for gid, v in vac.items()})
            if i == 0 and team == team_abbr:
                regulars_now = regs
    out = [(name, avg) for pid, (name, avg) in regulars_now.items()
           if pid != player_id and norm_name(name) in out_names]
    return {"tonight": sum(a for _, a in out), "by_game": by_game, "out": sorted(out, key=lambda x: -x[1])}


# ---------------------------------------------------------------- injured teammates

TEAMMATE_PRIOR_GAMES = 5    # effective games (limited by the smaller of with/without) for half trust
TEAMMATE_MIN_MPG = 15       # teammates averaging fewer minutes are treated as not mattering
TEAMMATE_CAP = (0.75, 1.35)  # bounds on the combined effect of all missing teammates


def player_id_by_name(name: str):
    target = norm_name(name)
    for p in players.get_active_players():
        if norm_name(p["full_name"]) == target:
            return p["id"]
    return None


def teammate_impact(logs: pd.DataFrame, team_abbr: str, mate_logs: pd.DataFrame, comps: list) -> dict:
    """How the player's minutes and per-minute production change when this teammate sits.
    Uses only games for the current team, in seasons the teammate also played for it."""
    mate = mate_logs[mate_logs["MATCHUP"].str.startswith(team_abbr)] if not mate_logs.empty else mate_logs
    res = {"n_with": 0, "n_without": 0, "mate_mpg": float(mate["MIN"].mean()) if len(mate) else 0.0,
           "min_factor": 1.0, "rate_factors": {c: 1.0 for c in comps}}
    if mate.empty:
        return res
    mate_dates = set(mate["GAME_DATE"])
    mine = logs[logs["MATCHUP"].str.startswith(team_abbr) & logs["SEASONS_BACK"].isin(set(mate["SEASONS_BACK"]))]
    w, wo = mine[mine["GAME_DATE"].isin(mate_dates)], mine[~mine["GAME_DATE"].isin(mate_dates)]
    res.update(n_with=len(w), n_without=len(wo))
    if w.empty or wo.empty:
        return res

    def per_min(df, col):
        return df[col].sum() / df["MIN"].sum()

    def ratio(a, b):
        return a / b if b > 0 else 1.0

    # The recent games that already happened without him are baked into the recency-weighted
    # baseline; only apply the share of the effect the baseline hasn't seen yet.
    wts = recency_weights(logs, RATE_HALF_LIFE)
    share = float(wts[logs["GAME_DATE"].isin(mate_dates).to_numpy()].sum() / wts.sum())
    n_eff = 1 / (1 / len(w) + 1 / len(wo))  # a 1-game "with" sample is as weak as a 1-game "without" one
    shrink = n_eff / (n_eff + TEAMMATE_PRIOR_GAMES)
    k = shrink * share

    raw_min = ratio(wo["MIN"].mean(), w["MIN"].mean())
    raw_rates = {c: ratio(per_min(wo, c), per_min(w, c)) for c in comps}
    res.update(
        share=share, shrink=shrink,
        min_with=w["MIN"].mean(), min_without=wo["MIN"].mean(),
        fga_with=per_min(w, "FGA") * 36, fga_without=per_min(wo, "FGA") * 36,
        fg_with=w["FGM"].sum() / max(w["FGA"].sum(), 1), fg_without=wo["FGM"].sum() / max(wo["FGA"].sum(), 1),
        raw_min=raw_min, raw_rates=raw_rates,
        min_factor=1 + (raw_min - 1) * k,
        rate_factors={c: 1 + (r - 1) * k for c, r in raw_rates.items()},
    )
    return res


def combine_teammates(impacts: list, comps: list) -> tuple[float, dict]:
    lo, hi = TEAMMATE_CAP
    m = float(np.clip(np.prod([i["min_factor"] for i in impacts]) if impacts else 1.0, lo, hi))
    r = {c: float(np.clip(np.prod([i["rate_factors"][c] for i in impacts]) if impacts else 1.0, lo, hi))
         for c in comps}
    return m, r


# ---------------------------------------------------------------- live games

LIVE_KEYS = {"PTS": "points", "REB": "reboundsTotal", "AST": "assists", "FG3M": "threePointersMade",
             "STL": "steals", "BLK": "blocks", "TOV": "turnovers"}
LIVE_PRIOR_MIN = 24  # in-game pace gets half the weight once he has played 24 minutes


def _iso_minutes(s: str) -> float:
    m = re.match(r"PT(\d+)M([\d.]+)S", s or "")
    return int(m.group(1)) + float(m.group(2)) / 60 if m else 0.0


def live_game(team_abbr: str):
    """Today's NBA.com scoreboard entry for this team, or None."""
    from nba_api.live.nba.endpoints import scoreboard
    for g in scoreboard.ScoreBoard().get_dict()["scoreboard"]["games"]:
        if team_abbr in (g["homeTeam"]["teamTricode"], g["awayTeam"]["teamTricode"]):
            return g
    return None


def live_box(game_id: str, player_id: int):
    """Game state plus the player's current line, or None if he isn't in the box score."""
    from nba_api.live.nba.endpoints import boxscore
    g = boxscore.BoxScore(game_id).get_dict()["game"]
    for side, other in [("homeTeam", "awayTeam"), ("awayTeam", "homeTeam")]:
        for p in g[side]["players"]:
            if p["personId"] == player_id:
                s = p["statistics"]
                return {
                    "status": g["gameStatus"], "status_text": g.get("gameStatusText", ""),
                    "period": g["period"], "clock_min": _iso_minutes(g["gameClock"]),
                    "team_score": g[side]["score"], "opp_score": g[other]["score"],
                    "min": _iso_minutes(s["minutes"]), "fouls": s["foulsPersonal"],
                    "oncourt": p.get("oncourt") == "1", "played": p.get("played") == "1",
                    "stats": {c: s[k] for c, k in LIVE_KEYS.items()},
                    "fga": s["fieldGoalsAttempted"], "fgm": s["fieldGoalsMade"],
                }
    return None


def remaining_game_minutes(period: int, clock_min: float) -> float:
    if period <= 4:
        return (4 - period) * 12 + clock_min
    return clock_min  # overtime


def live_projection(box: dict, pre_rates: dict, proj_min: float, dispersion: float, line: float) -> dict:
    """pre_rates: pregame per-minute rate per component (all adjustments applied).
    Final = current + remaining, remaining ~ NB(rate x remaining minutes)."""
    comps = list(pre_rates)
    current = sum(box["stats"][c] for c in comps)
    margin = box["team_score"] - box["opp_score"]
    rem_game = remaining_game_minutes(box["period"], box["clock_min"])

    notes = []
    foul_f = 1.0
    if box["fouls"] >= 6:
        foul_f = 0.0
        notes.append("Fouled out")
    elif box["fouls"] == 5:
        foul_f = 0.7
        notes.append("5 fouls: minutes x0.70")
    elif box["fouls"] == 4 and box["period"] <= 3:
        foul_f = 0.85
        notes.append("4 fouls before the 4th: minutes x0.85")
    blow_f = 1.0
    if box["period"] >= 4 and abs(margin) >= 20:
        blow_f = 0.5
        notes.append(f"Blowout ({margin:+d}) in the 4th: minutes x0.50")
    elif box["period"] >= 4 and abs(margin) >= 15:
        blow_f = 0.8
        notes.append(f"Lopsided ({margin:+d}) in the 4th: minutes x0.80")
    elif box["period"] == 3 and abs(margin) >= 25:
        blow_f = 0.8
        notes.append(f"Blowout ({margin:+d}) in the 3rd: minutes x0.80")

    rem_min = proj_min * rem_game / 48 * foul_f * blow_f
    if box["status"] == 3:
        rem_min = 0.0

    parts, rem_mean = [], 0.0
    for c, r0 in pre_rates.items():
        cur = box["stats"][c]
        rg = cur / box["min"] if box["min"] > 0 else r0
        r = (box["min"] * rg + LIVE_PRIOR_MIN * r0) / (box["min"] + LIVE_PRIOR_MIN)
        rem_mean += r * rem_min
        parts.append({"stat": c, "now": cur, "pregame_rate": r0, "in_game_rate": rg, "blended_rate": r,
                      "remaining": r * rem_min})

    need = line - current
    if rem_mean <= 1e-9 or need < 0:
        over = float(current > line)
        push = float(current == line)
        pr = {"over": over, "under": 1 - over - push, "push": push}
    else:
        pr = prob_over_under(rem_mean, max(dispersion, 1.0) * rem_mean, need)
    return {"current": current, "rem_min": rem_min, "rem_game": rem_game, "rem_mean": rem_mean,
            "final_mean": current + rem_mean, "margin": margin, "notes": notes, "parts": parts,
            "over": pr["over"], "under": pr["under"], "push": pr["push"], "dist": pr.get("dist")}
