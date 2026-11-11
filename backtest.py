"""Backtest the projection model on past NBA seasons.

Replays every player-game using only data from before that game, scores the model's
distribution against what actually happened, compares it with simple baselines, measures
what each factor adds, and tunes the model's knobs on one season while checking them on
later seasons they never saw.

    python backtest.py            # evaluate the current model settings
    python backtest.py --tune     # also search for better settings
    python backtest.py --fit      # print the fitted constants and recalibration to paste into model.py

Writes backtest_out/report.md. League game logs are cached in backtest_cache/.

If prop_lines_log.py has logged real sportsbook lines for games since played, the report also scores
the model against them.

What it can't replay: defender matchups (NBA.com only gives season totals) and injured
teammates (no historical injury reports). Those factors are held at 1 here.
There are no historical sportsbook lines either; "line" metrics use a stand-in line of
floor(last-10 average) + 0.5, roughly where a book would hang a number.
"""
import argparse
import math
import time
from pathlib import Path

import numpy as np
import pandas as pd
from nba_api.stats.endpoints import leaguegamelog
from scipy import stats as sps
from scipy.optimize import minimize
from scipy.special import expit, logit, logsumexp

import model as M

ROOT = Path(__file__).parent
CACHE, OUT = ROOT / "backtest_cache", ROOT / "backtest_out"
SEASONS = ["2022-23", "2023-24", "2024-25", "2025-26", "2026-27"]   # first two are history only
TUNE_SEASON = "2024-25"
TEST_SEASONS = ["2025-26", "2026-27"]
MIN_HISTORY = 10          # skip player-games with fewer prior games (books rarely post these)
BASE_STATS = ["PTS", "REB", "AST", "FG3M", "STL", "BLK", "TOV"]

CURRENT = {   # the settings model.py ships with
    "rate_hl": M.RATE_HALF_LIFE, "min_hl": M.MIN_HALF_LIFE, "season_decay": M.SEASON_DECAY,
    "def_shrink": M.TEAM_DEF_SHRINK, "use_return": M.RETURN_CUT_DEFAULT,
    "disp_scale": M.DISPERSION_SCALE,
    # Free game-context factors; neutral values reproduce the model without them.
    "pace_k": getattr(M, "PACE_WEIGHT", 0.0), "b2b_min": getattr(M, "B2B_MIN_FACTOR", 1.0),
    "opp_b2b": getattr(M, "OPP_B2B_FACTOR", 1.0), "home_adv": getattr(M, "HOME_EDGE", 0.0),
    # Ratings-based stand-in for the betting total and spread.
    "total_k": getattr(M, "TEAM_TOTAL_WEIGHT", 0.0), "blow_k": getattr(M, "BLOWOUT_MINUTES", 0.0),
    # Minutes: redistribute vacated minutes / shots, and ignore early-exit games in the minutes average.
    "vac_k": M.VACANCY_MINUTES, "use_k": getattr(M, "VACANCY_USAGE", 0.0),
    "min_out": getattr(M, "MIN_OUTLIER_FRAC", 0.0),
    "vac_mode": getattr(M, "VACANCY_MODE", "flat"),   # "flat": shared evenly; "prop": in proportion to his minutes
    # Thin-history rate prior (multiple of model.RATE_PRIOR_MIN), spread prior (games), and the share of
    # the spread left inside one minutes scenario (0 = no minutes scenarios).
    "rate_k": 1.0, "disp_k": M.DISPERSION_PRIOR_GAMES, "mix_s": M.SCENARIO_SPREAD,
}
NEUTRAL_CONTEXT = {"pace_k": 0.0, "b2b_min": 1.0, "opp_b2b": 1.0, "home_adv": 0.0, "total_k": 0.0, "blow_k": 0.0,
                   "vac_k": 0.0, "use_k": 0.0, "min_out": 0.0}
TEAM_FGA = 88.0           # league-typical team field-goal attempts per game
MAX_MINUTES = M.MAX_MINUTES
BLOWOUT_FREE_MARGIN = 5      # expected margins up to 5 points don't change minutes


# ---------------------------------------------------------------- data

GAME_DONE_HOURS = 3      # a game is treated as finished this long after tip-off


def _last_finished_logged_date():
    """US date of the latest logged prop-line game that has finished, or None. The current-season
    cache must reach this date or the real-lines section silently skips those games."""
    import sqlite3
    from db import DB_PATH
    try:
        with sqlite3.connect(DB_PATH) as c:
            tips = pd.read_sql("SELECT DISTINCT commence_time FROM prop_lines", c)["commence_time"]
    except Exception:   # no table yet
        return None
    tips = pd.to_datetime(tips, utc=True)
    done = tips[tips + pd.Timedelta(hours=GAME_DONE_HOURS) < pd.Timestamp.now(tz="UTC")]
    if done.empty:
        return None
    # Same rule as real_line_rows: shift UTC tip-off back 6h so late games land on their US date.
    return (done.max() - pd.Timedelta(hours=6)).tz_localize(None).normalize()


def load_logs():
    CACHE.mkdir(exist_ok=True)
    frames = {"P": [], "T": []}
    last_logged = _last_finished_logged_date()
    for si, season in enumerate(SEASONS):
        for kind in ("P", "T"):
            path = CACHE / f"{kind}_{season}.csv"
            current = season == SEASONS[-1]
            # Past seasons never change. The current one is refetched if older than 12 hours, or if it
            # doesn't yet reach the latest finished game with logged prop lines.
            df = None
            if path.exists() and (not current or time.time() - path.stat().st_mtime < 12 * 3600):
                df = pd.read_csv(path, dtype={"GAME_ID": str})
                if current and last_logged is not None and pd.to_datetime(df["GAME_DATE"]).max() < last_logged:
                    df = None
            if df is None:
                df = M._call(leaguegamelog.LeagueGameLog, season=season, player_or_team_abbreviation=kind)
                df.to_csv(path, index=False)
            df["SEASON_IDX"] = si
            frames[kind].append(df)
    P = pd.concat(frames["P"], ignore_index=True)
    T = pd.concat(frames["T"], ignore_index=True)
    for df in (P, T):
        df["GAME_DATE"] = pd.to_datetime(df["GAME_DATE"])
        df["MIN"] = df["MIN"].astype(float)
    P = P[P["MIN"] > 0].copy()
    P["OPP"] = P["MATCHUP"].str.split(" ").str[-1]
    return P.sort_values(["PLAYER_ID", "GAME_DATE"]).reset_index(drop=True), T


def team_defense_lookup(T) -> dict:
    """{(season_idx, team, date): {stat: ratio}}: what the team allowed per game before that date,
    over the league average at that date. Falls back to last season's full ratio for the first
    5 games, like model.team_defense_factors."""
    opp = T[["GAME_ID", "TEAM_ABBREVIATION"] + BASE_STATS].rename(
        columns={"TEAM_ABBREVIATION": "OPP_TEAM", **{s: f"A_{s}" for s in BASE_STATS}})
    allowed = T[["GAME_ID", "SEASON_IDX", "GAME_DATE", "TEAM_ABBREVIATION"]].merge(opp, on="GAME_ID")
    allowed = allowed[allowed["TEAM_ABBREVIATION"] != allowed["OPP_TEAM"]]
    lookup, full_season = {}, {}
    for si, g in allowed.groupby("SEASON_IDX"):
        tot = g.groupby("TEAM_ABBREVIATION")[[f"A_{s}" for s in BASE_STATS]].mean()
        full_season[si] = (tot / tot.mean()).to_dict("index")
        for d in sorted(g["GAME_DATE"].unique()):
            before = g[g["GAME_DATE"] < d]
            counts = before.groupby("TEAM_ABBREVIATION").size()
            means = before.groupby("TEAM_ABBREVIATION")[[f"A_{s}" for s in BASE_STATS]].mean()
            league = means.mean()
            for team in g["TEAM_ABBREVIATION"].unique():
                if counts.get(team, 0) >= 5:
                    r = (means.loc[team] / league).to_dict()
                    lookup[(si, team, d)] = {s: r[f"A_{s}"] for s in BASE_STATS}
                elif si - 1 in full_season and team in full_season[si - 1]:
                    r = full_season[si - 1][team]
                    lookup[(si, team, d)] = {s: r[f"A_{s}"] for s in BASE_STATS}
    return lookup


def context_lookup(T) -> tuple[dict, dict, dict]:
    """Point-in-time game context from team logs.
    pace[(season, team, date)] = (team possessions/game before date, league average at date);
      first 5 games fall back to last season's full average.
    rest[(season, team, date)] = days since the team's previous game (None for its first game)."""
    T = T.copy()
    T["POSS"] = T["FGA"] + 0.44 * T["FTA"] - T["OREB"] + T["TOV"]
    game_poss = T.groupby("GAME_ID")["POSS"].mean().rename("GAME_POSS")
    T = T.join(game_poss, on="GAME_ID")
    opp_pts = T[["GAME_ID", "TEAM_ABBREVIATION", "PTS"]].rename(columns={"TEAM_ABBREVIATION": "OT", "PTS": "OPP_PTS"})
    T = T.merge(opp_pts, on="GAME_ID")
    T = T[T["TEAM_ABBREVIATION"] != T["OT"]]
    pace, rest, full = {}, {}, {}
    ratings, full_r = {}, {}
    for si, g in T.groupby("SEASON_IDX"):
        full[si] = g.groupby("TEAM_ABBREVIATION")["GAME_POSS"].mean().to_dict()
        agg = g.groupby("TEAM_ABBREVIATION")[["PTS", "OPP_PTS", "GAME_POSS"]].sum()
        full_r[si] = {t: (100 * r.PTS / r.GAME_POSS, 100 * r.OPP_PTS / r.GAME_POSS, r.PTS / len(g[g.TEAM_ABBREVIATION == t]))
                      for t, r in agg.iterrows()}
        for team, tg in g.groupby("TEAM_ABBREVIATION"):
            d = np.sort(tg["GAME_DATE"].values)
            for i, day in enumerate(d):
                rest[(si, team, day)] = None if i == 0 else int((day - d[i - 1]) / np.timedelta64(1, "D"))
        for day in sorted(g["GAME_DATE"].unique()):
            before = g[g["GAME_DATE"] < day]
            counts = before.groupby("TEAM_ABBREVIATION").size()
            means = before.groupby("TEAM_ABBREVIATION")["GAME_POSS"].mean()
            sums = before.groupby("TEAM_ABBREVIATION")[["PTS", "OPP_PTS", "GAME_POSS"]].sum()
            prs = {}
            for team in g["TEAM_ABBREVIATION"].unique():
                if counts.get(team, 0) >= 5:
                    prs[team] = means[team]
                    r = sums.loc[team]
                    ratings[(si, team, day)] = (100 * r.PTS / r.GAME_POSS, 100 * r.OPP_PTS / r.GAME_POSS,
                                                r.PTS / counts[team])
                elif si - 1 in full and team in full[si - 1]:
                    prs[team] = full[si - 1][team]
                    ratings[(si, team, day)] = full_r[si - 1][team]
            if prs:
                league = float(np.mean(list(prs.values())))
                for team, v in prs.items():
                    pace[(si, team, day)] = (float(v), league)
    return pace, rest, ratings


def implied_game(ctx, si, team, opp, day):
    """Ratings-based stand-in for the betting line: (team implied points, opponent implied points,
    team's usual points per game), or None if ratings are missing."""
    pace, _, ratings = ctx
    tp, op, tr, orr = pace.get((si, team, day)), pace.get((si, opp, day)), ratings.get((si, team, day)), ratings.get((si, opp, day))
    if not (tp and op and tr and orr):
        return None
    poss = (tp[0] + op[0]) / 2
    return poss * (tr[0] + orr[1]) / 200, poss * (orr[0] + tr[1]) / 200, tr[2]


def context_multipliers(params: dict, ctx, si, team, opp, day, home: bool, proj_min: float) -> tuple[float, float]:
    """(minutes multiplier, per-minute rate multiplier) from pace, rest, venue and the implied game line."""
    pace, rest = ctx[0], ctx[1]
    min_f = params["b2b_min"] if rest.get((si, team, day)) == 1 else 1.0
    rate_f = (1 + params["home_adv"]) if home else (1 - params["home_adv"])
    if rest.get((si, opp, day)) == 1:
        rate_f *= params["opp_b2b"]
    tp, op = pace.get((si, team, day)), pace.get((si, opp, day))
    if tp and op:
        # His history was played at roughly (his team's pace + league pace) / 2; tonight's game
        # runs at (his team's pace + this opponent's pace) / 2.
        ratio = (tp[0] + op[0]) / (tp[0] + tp[1])
        rate_f *= 1 + params["pace_k"] * (ratio - 1)
    if params["total_k"] or params["blow_k"]:
        game = implied_game(ctx, si, team, opp, day)
        if game:
            team_pts, opp_pts, usual = game
            rate_f *= 1 + params["total_k"] * (team_pts / usual - 1)
            # Blowouts cut starters' minutes and hand them to the bench: scale by how far his
            # minutes sit from 24 (positive for starters, negative for reserves).
            excess = max(0.0, abs(team_pts - opp_pts) - BLOWOUT_FREE_MARGIN)
            min_f *= 1 - params["blow_k"] * excess * (proj_min - 24) / 12
    return min_f, rate_f


def team_dates(T) -> dict:
    return {k: np.sort(g["GAME_DATE"].values) for k, g in T.groupby(["SEASON_IDX", "TEAM_ABBREVIATION"])}


def add_vacancy(P) -> pd.DataFrame:
    """VAC_MIN / VAC_FGA on every player-game: the recent average minutes and shots of the team's
    regulars who did NOT play that night (known before tip from the injury report). Uses
    model.team_vacancies, the same code the app runs."""
    P = P.copy()
    vac = {}
    for (si, team), g in P.groupby(["SEASON_IDX", "TEAM_ABBREVIATION"]):
        for gid, v in M.team_vacancies(g)[0].items():
            vac[(si, team, gid)] = v
    keys = list(zip(P["SEASON_IDX"], P["TEAM_ABBREVIATION"], P["GAME_ID"]))
    P["VAC_MIN"] = [vac.get(k, (0.0, 0.0))[0] for k in keys]
    P["VAC_FGA"] = [vac.get(k, (0.0, 0.0))[1] for k in keys]
    return P


def return_factor(dates_played: np.ndarray, team_games: np.ndarray, d) -> float:
    """model.return_from_injury, point in time: the minutes cut for the game on date d."""
    before = team_games[team_games < d]
    played = np.isin(before, dates_played)
    games_back, i = 0, len(played) - 1
    while i >= 0 and played[i]:
        games_back += 1
        i -= 1
    streak = 0
    while i >= 0 and not played[i]:
        streak += 1
        i -= 1
    if streak >= M.RETURN_MIN_MISSED and games_back < len(M.RETURN_MIN_FACTORS):
        return M.RETURN_MIN_FACTORS[games_back]
    return 1.0


# ---------------------------------------------------------------- replay

def replay(P, defense, tdates, params: dict, seasons: list, ctx=({}, {}, {})) -> pd.DataFrame:
    """One row per (player-game in `seasons`, stat): actual, model mean, dispersion, baselines, line."""
    eval_idx = {SEASONS.index(s) for s in seasons}
    stat_cols = {k: v for k, v in M.STATS.items()}
    rows = []
    for pid, g in P.groupby("PLAYER_ID", sort=False):
        si_arr = g["SEASON_IDX"].to_numpy()
        if not eval_idx.intersection(si_arr):
            continue
        dates = g["GAME_DATE"].to_numpy()
        mins = g["MIN"].to_numpy()
        vals = {s: g[s].to_numpy(dtype=float) for s in BASE_STATS}
        opps, teams = g["OPP"].to_numpy(), g["TEAM_ABBREVIATION"].to_numpy()
        homes = g["MATCHUP"].str.contains("vs.", regex=False).to_numpy()
        vmin = g["VAC_MIN"].to_numpy() if "VAC_MIN" in g else np.zeros(len(g))
        vfga = g["VAC_FGA"].to_numpy() if "VAC_FGA" in g else np.zeros(len(g))
        for i in range(MIN_HISTORY, len(g)):
            si = si_arr[i]
            if si not in eval_idx:
                continue
            sb = si - si_arr[:i]
            keep = sb <= 2                           # the app uses the current + 2 prior seasons
            if keep.sum() < MIN_HISTORY:
                continue
            k = (i - 1 - np.arange(i))[keep]         # 0 = most recent prior game
            sbk = sb[keep]
            w_rate = 0.5 ** (k / params["rate_hl"]) * params["season_decay"] ** sbk
            w_min = 0.5 ** (k / params["min_hl"]) * params["season_decay"] ** sbk
            h_min = mins[:i][keep]
            w_m = w_min
            if params["min_out"]:
                # Drop early exits (injury, foul trouble) from the minutes average: games far below his norm.
                normal = np.median(h_min[-20:])
                ok = h_min >= params["min_out"] * normal
                if ok.any():
                    w_m = w_min * ok
            proj_min = float(np.sum(w_m * h_min) / np.sum(w_m))
            if params["vac_k"] or params["use_k"]:
                vh_min = float(np.sum(w_m * vmin[:i][keep]) / np.sum(w_m))
                vh_fga = float(np.sum(w_m * vfga[:i][keep]) / np.sum(w_m))
                # More minutes than his recent games when more regulars sit than usual, fewer when they return.
                delta = vmin[i] - vh_min
                if params["vac_mode"] == "prop":
                    proj_min *= 1 + params["vac_k"] * delta / max(240.0 - vmin[i], 120.0)
                else:  # even share among the ~8 players left in the rotation
                    proj_min = max(proj_min + params["vac_k"] * delta / M.ROTATION_SIZE, 0.0)
                proj_min = min(proj_min, MAX_MINUTES)
                usage_f = 1 + params["use_k"] * (vfga[i] - vh_fga) / TEAM_FGA
            else:
                usage_f = 1.0
            if params["use_return"]:
                tg = tdates.get((si, teams[i]))
                if tg is not None:
                    same = si_arr[:i] == si
                    proj_min *= return_factor(dates[:i][same], tg, dates[i])
            min_f, rate_f = context_multipliers(params, ctx, si, teams[i], opps[i], dates[i], homes[i], proj_min)
            proj_min *= min_f
            tdef = defense.get((si, opps[i], dates[i]), {})
            rate, tf = {}, {}
            w_minutes = float(np.sum(w_rate * h_min))
            n_eff = float(np.sum(w_rate) ** 2 / np.sum(w_rate ** 2))
            trust = n_eff / (n_eff + params["disp_k"]) if params["disp_k"] else 1.0
            for s in BASE_STATS:
                prior = params["rate_k"] * M.RATE_PRIOR_MIN[s]
                rate[s] = (float(np.sum(w_rate * vals[s][:i][keep])) + prior * M.LEAGUE_RATE[s]) / (w_minutes + prior)
                tf[s] = 1 + params["def_shrink"] * (tdef.get(s, 1.0) - 1)
            same_season = (si_arr[:i] == si)
            for stat, comps in stat_cols.items():
                hist_tot = sum(vals[c][:i][keep] for c in comps)
                actual = sum(vals[c][i] for c in comps)
                mean = sum(rate[c] * proj_min * tf[c] for c in comps) * rate_f * usage_f
                hm = float(np.average(hist_tot, weights=w_rate))
                hv = float(np.average((hist_tot - hm) ** 2, weights=w_rate))
                l10 = float(np.mean(sum(vals[c][:i][-10:] for c in comps)))
                ss = sum(vals[c][:i][same_season] for c in comps)
                season_avg = float(np.mean(ss)) if len(ss) >= 5 else l10
                own = (hv / hm if hm > 0 else 1.0) * params["disp_scale"]
                rows.append((pid, dates[i], SEASONS[si], stat, actual, mean, proj_min, mins[i], vmin[i],
                             trust * own + (1 - trust) * M.DISPERSION_NORM[stat], own, season_avg, l10,
                             math.floor(l10) + 0.5))
    df = pd.DataFrame(rows, columns=["player_id", "date", "season", "stat", "actual", "proj", "proj_min",
                                     "actual_min", "vac_min", "disp", "disp_raw",
                                     "base_season", "base_l10", "line"])
    df["mix_s"] = params["mix_s"]
    return df


# ---------------------------------------------------------------- scoring

def _dist_arrays(mean, disp):
    mean = np.maximum(np.asarray(mean, float), 1e-6)
    var = np.maximum(np.asarray(disp, float), 1.0) * mean
    nb = var > mean * 1.0001
    n = np.where(nb, mean ** 2 / np.where(nb, var - mean, 1), 1)
    return mean, nb, n, n / (n + mean)


def _scenario_arrays(mean, disp, pmin, s):
    """(rows x scenarios) means and within-scenario spread, as model.ScenarioMix builds them."""
    ratios = np.asarray(M.MINUTE_SCENARIOS)[np.digitize(np.asarray(pmin, float), M.MINUTE_BUCKETS)]
    mean = np.maximum(np.asarray(mean, float), 1e-6)[:, None] * ratios
    return _dist_arrays(mean, (np.asarray(disp, float) * s)[:, None] * np.ones_like(ratios))


def log_pmf(mean, disp, x, pmin=None, s=0.0):
    """Log probability of x. With s > 0, averaged over the minutes scenarios for projected minutes pmin."""
    if not s:
        mean, nb, n, p = _dist_arrays(mean, disp)
        return np.where(nb, sps.nbinom.logpmf(x, n, p), sps.poisson.logpmf(x, mean))
    mean, nb, n, p = _scenario_arrays(mean, disp, pmin, s)
    x = np.asarray(x, float)[:, None]
    lp = np.where(nb, sps.nbinom.logpmf(x, n, p), sps.poisson.logpmf(x, mean))
    return logsumexp(lp, axis=1) - np.log(lp.shape[1])


def p_over(mean, disp, line, pmin=None, s=0.0):
    if not s:
        mean, nb, n, p = _dist_arrays(mean, disp)
        k = np.floor(line)
        return np.where(nb, sps.nbinom.sf(k, n, p), sps.poisson.sf(k, mean))
    mean, nb, n, p = _scenario_arrays(mean, disp, pmin, s)
    k = np.floor(np.asarray(line, float))[:, None]
    return np.where(nb, sps.nbinom.sf(k, n, p), sps.poisson.sf(k, mean)).mean(axis=1)


def _mix(df: pd.DataFrame) -> dict:
    """The minutes-scenario arguments for log_pmf / p_over, from a replay() frame."""
    return {"pmin": df["proj_min"], "s": float(df["mix_s"].iloc[0]) if len(df) else 0.0}


def score(df: pd.DataFrame, col: str = "proj") -> dict:
    lp = np.maximum(log_pmf(df[col], df["disp"], df["actual"], **_mix(df)), np.log(1e-12))
    po = p_over(df[col], df["disp"], df["line"], **_mix(df))
    over = (df["actual"] > df["line"]).astype(float)
    return {"n": len(df), "mae": float(np.mean(np.abs(df["actual"] - df[col]))),
            "log": float(np.mean(lp)), "brier": float(np.mean((po - over) ** 2)),
            "bias": float(df["actual"].sum() / df[col].sum())}


def objective(df: pd.DataFrame) -> float:
    """Average log score across stats (each stat weighted equally). Higher is better."""
    return float(np.mean([score(g)["log"] for _, g in df.groupby("stat")]))


def recalibrated(df: pd.DataFrame, calib: dict | None) -> np.ndarray:
    """P(over) at the stand-in line, after the per-stat recalibration (raw if calib is None)."""
    p = np.clip(p_over(df["proj"], df["disp"], df["line"], **_mix(df)), 1e-6, 1 - 1e-6)
    if not calib:
        return p
    ab = np.array([calib.get(s, (0.0, 1.0)) for s in df["stat"]])
    return expit(ab[:, 0] + ab[:, 1] * logit(p))


def fit_calibration(df: pd.DataFrame) -> dict:
    """Per-stat logistic recalibration logit(p') = a + b * logit(p), fit by maximum likelihood."""
    out = {}
    for stat, g in df.groupby("stat"):
        x = logit(np.clip(p_over(g["proj"], g["disp"], g["line"], **_mix(g)), 1e-4, 1 - 1e-4))
        y = (g["actual"] > g["line"]).to_numpy(float)

        def nll(ab):
            q = np.clip(expit(ab[0] + ab[1] * x), 1e-9, 1 - 1e-9)
            return -np.mean(y * np.log(q) + (1 - y) * np.log(1 - q))
        a, b = minimize(nll, [0.0, 1.0], method="Nelder-Mead").x
        out[stat] = (round(float(a), 4), round(float(b), 4))
    return out


def fitted_constants(P, tune_df: pd.DataFrame) -> list:
    """The data-fitted constants in model.py, as lines to paste: league per-minute rates (history
    seasons), each stat's typical spread and the minutes scenarios (tuning season)."""
    hist = P[P["SEASON_IDX"] <= 1]
    league = {s: round(float(hist[s].sum() / hist["MIN"].sum()), 4) for s in BASE_STATS}
    norm = {s: round(float(v), 3) for s, v in tune_df.groupby("stat")["disp_raw"].median().items()}
    norm = {s: norm[s] for s in M.STATS}
    g = tune_df[tune_df["stat"] == "PTS"]
    ratio = (g["actual_min"] / g["proj_min"].clip(lower=1)).to_numpy()
    bucket = np.digitize(g["proj_min"], M.MINUTE_BUCKETS)
    lines = [f"LEAGUE_RATE = {league!r}", f"DISPERSION_NORM = {norm!r}", "MINUTE_SCENARIOS = ("]
    for b in range(len(M.MINUTE_BUCKETS) + 1):
        r = np.quantile(ratio[bucket == b], np.arange(0.05, 1.0, 0.10))
        lines.append("    (" + ", ".join(f"{v:.3f}" for v in r / r.mean()) + "),")
    return lines + [")"]


def calibration(df: pd.DataFrame, calib: dict | None = None) -> pd.DataFrame:
    po = recalibrated(df, calib)
    over = (df["actual"] > df["line"]).astype(float)
    b = pd.cut(po, [0, .2, .3, .4, .5, .6, .7, .8, 1], include_lowest=True)
    return pd.DataFrame({"pred": po, "over": over, "bucket": b}).groupby("bucket", observed=True).agg(
        props=("over", "size"), predicted=("pred", "mean"), actual=("over", "mean"))


# ---------------------------------------------------------------- real sportsbook lines

def real_line_rows(replayed: pd.DataFrame) -> pd.DataFrame:
    """Prop lines logged by prop_lines_log.py, joined to the replayed model: one row per
    (player-game, stat, book), using the last line logged before tip-off. Empty until games are played."""
    import sqlite3
    from db import DB_PATH
    try:
        with sqlite3.connect(DB_PATH) as c:
            lines = pd.read_sql("SELECT * FROM prop_lines WHERE player_id IS NOT NULL", c)
    except Exception:   # no table yet
        return pd.DataFrame()
    if lines.empty:
        return lines
    tip = pd.to_datetime(lines["commence_time"], utc=True)
    lines = lines[pd.to_datetime(lines["fetched_at"], utc=True) < tip].copy()
    # Same rule as odds._tip_us_date: shift UTC tip-off back 6h so late games land on their US date.
    lines["date"] = (tip[lines.index] - pd.Timedelta(hours=6)).dt.tz_localize(None).dt.normalize()
    lines = lines.sort_values("fetched_at").groupby(["player_id", "date", "stat", "book"], as_index=False).last()
    cols = ["player_id", "date", "stat", "actual", "proj", "disp", "proj_min", "mix_s"]
    return lines.merge(replayed[cols], on=["player_id", "date", "stat"])


def real_lines_section(m: pd.DataFrame) -> list:
    """Report section: the model's P(over) at each book's real line against the book's own price."""
    head = ["", "## Against real sportsbook lines", ""]
    if not m.empty:
        m = m[m["actual"] != m["line"]].copy()   # pushes pay nothing either way
    if m.empty:
        return head + ["No logged prop lines have been played yet. `prop_lines_log.py` logs them each night; "
                       "this section fills in as those games finish."]
    implied = lambda o: np.where(o < 0, -o, 100.0) / (np.abs(o) + 100.0)   # one denominator: never zero
    y = (m["actual"] > m["line"]).to_numpy(float)
    p = recalibrated(m, M.CALIBRATION)
    io, iu = implied(m["over_odds"].to_numpy(float)), implied(m["under_odds"].to_numpy(float))
    book = io / (io + iu)                        # the book's price with its margin removed
    brier = lambda q: float(np.mean((q - y) ** 2))
    props = m.groupby(["player_id", "date", "stat"]).ngroups
    out = head + [
        f"{len(m):,} lines at {m['book'].nunique()} books for {props:,} player props over {m['date'].nunique()} "
        f"night{'s' if m['date'].nunique() != 1 else ''}, each the last line logged before tip-off. "
        "The model is the replay above with the app's recalibration: it knows who actually sat out, which the "
        "pregame injury report only approximates, and it has no defender or teammate-rate factors.", "",
        "| Forecast of P(over) | Brier (lower is better) |", "|---|---:|",
        f"| Model | {brier(p):.4f} |", f"| Book's own price, margin removed | {brier(book):.4f} |",
        f"| Coin flip | {brier(np.full(len(y), 0.5)):.4f} |", "",
        "Beating the book's own price on Brier is the test of a real edge. "
        "Betting the model's biggest edge on each prop (one bet per player prop, at the best book):", "",
        "| Model edge at least | Bets | Won | Model expected | Profit per $100 bet |", "|---|---:|---:|---:|---:|"]
    over_edge, under_edge = p - io, (1 - p) - iu
    m["bet_over"] = over_edge >= under_edge
    m["edge"] = np.maximum(over_edge, under_edge)
    m["p_bet"] = np.where(m["bet_over"], p, 1 - p)
    m["won"] = np.where(m["bet_over"], y == 1, y == 0)
    odds = np.where(m["bet_over"], m["over_odds"], m["under_odds"]).astype(float)
    m["profit"] = np.where(m["won"], np.where(odds < 0, 10000.0 / -odds, odds), -100.0)
    best = m.loc[m.groupby(["player_id", "date", "stat"])["edge"].idxmax()]
    for cut in (0.0, 0.03, 0.05, 0.08):
        b = best[best["edge"] >= cut]
        out.append(f"| {cut:.0%} | {len(b):,} | " + (f"{b['won'].mean():.1%} | {b['p_bet'].mean():.1%} | {b['profit'].mean():+.1f} |"
                                                 if len(b) else "— | — | — |"))
    out += ["", "A few hundred bets cannot separate skill from luck; treat this as informative only after "
                "several thousand."]
    out += _blend_lines(p, book, y, m) + _breakdown_lines(m, p, book, y)
    return out


BLEND_WEIGHTS = (0.0, 0.25, 0.5, 0.75, 1.0)


def _blend_lines(p, book, y, m) -> list:
    """Brier of logit(p') = w * logit(model) + (1 - w) * logit(book) for a few fixed weights, overall and on
    each half of the nights. Fixed weights rather than a fitted one, so a small sample can't overfit; once the
    best weight holds steady across both halves and enough nights, put it in the app (see ROADMAP.md)."""
    lm = logit(np.clip(p, 1e-4, 1 - 1e-4))
    lb = logit(np.clip(book, 1e-4, 1 - 1e-4))
    nights = np.sort(m["date"].unique())
    first = m["date"].isin(nights[: (len(nights) + 1) // 2]).to_numpy()
    out = ["", "### Blending the model with the book's price", "",
           "P(over) = blend of model and book on the log-odds scale; weight 1 is the model alone, 0 the book alone. "
           "The halves split the nights in date order; a weight that wins in both halves is more trustworthy.", "",
           "| Model weight | Brier, all nights | First half | Second half |", "|---|---:|---:|---:|"]
    halves = (np.ones(len(y), bool), first, ~first)
    for w in BLEND_WEIGHTS:
        q = expit(w * lm + (1 - w) * lb)
        cells = [f"{np.mean((q[h] - y[h]) ** 2):.4f}" if h.any() else "—" for h in halves]
        out.append(f"| {w:.2f} | " + " | ".join(cells) + " |")
    return out


MINUTES_BINS = [0, 20, 28, 34, 60]           # projected minutes: bench, rotation, starter, heavy starter
PRICE_BINS = [-10000, -130, 100, 10000]      # price of the side bet: favorite, near even, plus money
EDGE_BINS = [0.0, 0.03, 0.05, 0.08, 1.0]


def _brier_table(d: pd.DataFrame, key: str, title: str, order=None) -> list:
    """Model vs book Brier on every line, grouped by d[key]."""
    out = ["", f"### By {title.lower()}", "",
           f"| {title} | Lines | Brier model | Brier book | Model better by |", "|---|---:|---:|---:|---:|"]
    groups = dict(list(d.groupby(key, observed=True)))
    for k in (order if order is not None else sorted(groups, key=lambda k: -len(groups[k]))):
        if k not in groups:
            continue
        g = groups[k]
        bm, bb = np.mean((g["_p"] - g["_y"]) ** 2), np.mean((g["_b"] - g["_y"]) ** 2)
        out.append(f"| {k} | {len(g):,} | {bm:.4f} | {bb:.4f} | {bb - bm:+.4f} |")
    return out


def _bet_table(bets: pd.DataFrame, key: str, title: str, order) -> list:
    """The model's bets (one per player prop, positive edge only), grouped by bets[key]."""
    out = ["", f"### Bets by {title.lower()}", "",
           f"| {title} | Bets | Won | Model expected | Profit per $100 bet |", "|---|---:|---:|---:|---:|"]
    groups = dict(list(bets.groupby(key, observed=True)))
    for k in order:
        g = groups.get(k)
        if g is not None and len(g):
            out.append(f"| {k} | {len(g):,} | {g['won'].mean():.1%} | {g['p_bet'].mean():.1%} | {g['profit'].mean():+.1f} |")
    return out


def _breakdown_lines(m, p, book, y) -> list:
    """Where any edge is concentrated. Brier on every line by stat, book, line size and projected minutes;
    the model's actual bets by side, price and edge size."""
    d = m.assign(_p=p, _b=book, _y=y)
    # Line size within each stat (a 0.5 steals line and a 25.5 points line aren't comparable): thirds by rank.
    d["line_size"] = d.groupby("stat")["line"].rank(pct=True, method="average").map(
        lambda r: "Low third" if r <= 1 / 3 else "Middle third" if r <= 2 / 3 else "High third")
    d["minutes"] = pd.cut(d["proj_min"], MINUTES_BINS, right=False,
                          labels=["Under 20", "20-28", "28-34", "34 and up"]).astype(str)
    out = _brier_table(d, "stat", "Stat") + _brier_table(d, "book", "Book")
    out += _brier_table(d, "line_size", "Line size (within its stat)", ["Low third", "Middle third", "High third"])
    out += _brier_table(d, "minutes", "Projected minutes", ["Under 20", "20-28", "28-34", "34 and up"])

    best = d.loc[d.groupby(["player_id", "date", "stat"])["edge"].idxmax()]
    bets = best[best["edge"] >= 0].copy()   # same rule as the "Model edge at least 0%" row
    if bets.empty:
        return out
    odds = np.where(bets["bet_over"], bets["over_odds"], bets["under_odds"]).astype(float)
    bets["side"] = np.where(bets["bet_over"], "Over", "Under")
    bets["price"] = pd.cut(odds, PRICE_BINS, right=False,
                           labels=["Favorite (-130 or shorter)", "Near even (-129 to -101)", "Plus money (+100 or longer)"]
                           ).astype(str)
    bets["edge_bin"] = pd.cut(bets["edge"], EDGE_BINS, right=False,
                              labels=["0-3%", "3-5%", "5-8%", "8% and up"]).astype(str)
    out += _bet_table(bets, "side", "Side", ["Over", "Under"])
    out += _bet_table(bets, "price", "Price", ["Favorite (-130 or shorter)", "Near even (-129 to -101)",
                                               "Plus money (+100 or longer)"])
    out += _bet_table(bets, "edge_bin", "Edge size", ["0-3%", "3-5%", "5-8%", "8% and up"])
    out += ["", "In the bet tables, a widening gap between \"Won\" and \"Model expected\" as the edge grows means "
                "the model is overconfident on the props it picks; blending with the book's price should shrink it."]
    return out


# ---------------------------------------------------------------- tuning

GRID = {
    "rate_hl": [8, 12, 20, 30, 45],
    "min_hl": [3, 5, 8, 12, 20],
    "season_decay": [0.4, 0.55, 0.7, 0.85, 1.0],
    "def_shrink": [0.0, 0.25, 0.5, 0.75, 1.0],
    "use_return": [False, True],
    "disp_scale": [1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.7, 2.0],
    "pace_k": [0.0, 0.25, 0.5, 0.75, 1.0],
    "b2b_min": [0.94, 0.96, 0.98, 1.0],
    "opp_b2b": [1.0, 1.01, 1.02, 1.03],
    "home_adv": [0.0, 0.01, 0.02, 0.03],
    "total_k": [0.0, 0.25, 0.5, 0.75, 1.0],
    "blow_k": [0.0, 0.005, 0.01, 0.015, 0.02, 0.03],
    "vac_k": [0.0, 0.5, 1.0, 1.5, 2.0, 2.5],
    "use_k": [0.0, 0.5, 1.0, 1.5, 2.0],
    "min_out": [0.0, 0.3, 0.45, 0.6],
    "vac_mode": ["flat", "prop"],
    "rate_k": [0.0, 0.5, 1.0, 2.0],
    "disp_k": [0, 20, 40, 80],
    "mix_s": [0.0, 0.6, 0.7, 0.8],
}


def tune(P, defense, tdates, start: dict, log, ctx, knobs=None) -> tuple[dict, list]:
    """Coordinate search on the tuning season: change one knob at a time, keep what helps,
    repeat until nothing improves."""
    best = dict(start)
    best_score = objective(replay(P, defense, tdates, best, [TUNE_SEASON], ctx))
    history = [("start", dict(best), best_score)]
    log(f"  start: {best_score:.4f}")
    for rnd in range(3):
        improved = False
        for knob, values in GRID.items():
            if knobs and knob not in knobs:
                continue
            for v in values:
                if v == best[knob]:
                    continue
                trial = {**best, knob: v}
                s = objective(replay(P, defense, tdates, trial, [TUNE_SEASON], ctx))
                if s > best_score + 1e-5:
                    best, best_score, improved = trial, s, True
                    history.append((f"round {rnd + 1}: {knob}={v}", dict(best), s))
                    log(f"  {knob}={v}: {s:.4f} (better)")
        if not improved:
            break
    return best, history


# ---------------------------------------------------------------- report

def fmt_params(p: dict) -> str:
    return (f"rate half-life {p['rate_hl']} games · minutes half-life {p['min_hl']} · season decay "
            f"{p['season_decay']} · team-defense shrink {p['def_shrink']} · return cut {'on' if p['use_return'] else 'off'}"
            f" · spread scale {p['disp_scale']} · pace weight {p['pace_k']} · back-to-back minutes "
            f"x{p['b2b_min']} · opponent back-to-back x{p['opp_b2b']} · home edge {p['home_adv']}"
            f" · implied-total weight {p['total_k']} · blowout minutes {p['blow_k']}"
            f" · vacated-minutes weight {p['vac_k']} ({p['vac_mode']}) · vacated-shots weight {p['use_k']}"
            f" · early-exit filter {p['min_out']} · thin-history rate prior x{p['rate_k']}"
            f" · spread prior {p['disp_k']} games · minutes scenarios "
            + (f"on (within-scenario spread x{p['mix_s']})" if p["mix_s"] else "off"))


def stat_table(df: pd.DataFrame) -> str:
    lines = ["| Stat | Games | MAE model | MAE season avg | MAE last 10 | Log score model | season avg | last 10 "
             "| Brier model | season avg | last 10 | Actual ÷ proj |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for stat in M.STATS:
        g = df[df["stat"] == stat]
        if g.empty:
            continue
        m, s, l = score(g), score(g, "base_season"), score(g, "base_l10")
        best_log = max(m["log"], s["log"], l["log"])
        mark = lambda x: f"**{x:.4f}**" if x == best_log else f"{x:.4f}"
        lines.append(f"| {stat} | {m['n']:,} | {m['mae']:.2f} | {s['mae']:.2f} | {l['mae']:.2f} | {mark(m['log'])} "
                     f"| {mark(s['log'])} | {mark(l['log'])} | {m['brier']:.4f} | {s['brier']:.4f} | {l['brier']:.4f} "
                     f"| {m['bias']:.3f} |")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tune", action="store_true", help="search for better settings (takes several minutes)")
    ap.add_argument("--knobs", help="comma-separated settings to tune (default: all), e.g. total_k,blow_k")
    ap.add_argument("--fit", action="store_true",
                    help="print the fitted constants and recalibration for model.py, then stop")
    args = ap.parse_args()
    t0 = time.time()
    log = lambda msg: print(f"[{time.time() - t0:5.0f}s] {msg}", flush=True)

    log("Loading league game logs…")
    P, T = load_logs()
    P = add_vacancy(P)
    log(f"{len(P):,} player-games, {T['GAME_ID'].nunique():,} games across {len(SEASONS)} seasons")
    defense, tdates, ctx = team_defense_lookup(T), team_dates(T), context_lookup(T)
    log("Point-in-time team defense built")

    log("Replaying current settings…")
    cur_tune = replay(P, defense, tdates, CURRENT, [TUNE_SEASON], ctx)
    if args.fit:
        print("\n# Paste into model.py. Paste the constants first and run --fit again before taking CALIBRATION,\n"
              "# because the recalibration depends on them.")
        print("\n".join(fitted_constants(P, cur_tune)))
        print("CALIBRATION = " + repr(fit_calibration(cur_tune)))
        print(f"\n# Tuning-season log score with the constants now in model.py: {objective(cur_tune):.4f}")
        return
    cur_test = replay(P, defense, tdates, CURRENT, TEST_SEASONS, ctx)
    log(f"{cur_test['player_id'].nunique():,} players, {len(cur_test) // len(M.STATS):,} player-games in test seasons")

    log("Ablations…")
    ablations = [("Current model", CURRENT), ("No team defense", {**CURRENT, "def_shrink": 0.0}),
                 ("Full team defense (no shrink)", {**CURRENT, "def_shrink": 1.0}),
                 ("Injury-return cut " + ("off" if CURRENT["use_return"] else "on"),
                  {**CURRENT, "use_return": not CURRENT["use_return"]}),
                 ("Spread scale 1.0 (unwidened)" if CURRENT["disp_scale"] != 1.0 else "Spread scale 1.3",
                  {**CURRENT, "disp_scale": 1.0 if CURRENT["disp_scale"] != 1.0 else 1.3}),
                 ("This season only (no prior seasons)", {**CURRENT, "season_decay": 1e-9}),
                 ("No thin-history rate prior", {**CURRENT, "rate_k": 0.0}),
                 ("No spread prior (each player's own spread)", {**CURRENT, "disp_k": 0}),
                 ("No minutes scenarios", {**CURRENT, "mix_s": 0.0})]
    abl_rows = [(name, objective(cur_tune if p is CURRENT else replay(P, defense, tdates, p, [TUNE_SEASON], ctx)))
                for name, p in ablations]

    tuned, history = None, []
    if args.tune:
        log("Tuning on " + TUNE_SEASON + "…")
        tuned, history = tune(P, defense, tdates, CURRENT, log, ctx, args.knobs.split(',') if args.knobs else None)
        tuned_test = replay(P, defense, tdates, tuned, TEST_SEASONS, ctx)
        log('Measuring each game-context factor on the test seasons')
        ctx_value = [(k, objective(tuned_test) - objective(replay(P, defense, tdates, {**tuned, k: v}, TEST_SEASONS, ctx)))
                     for k, v in NEUTRAL_CONTEXT.items() if tuned[k] != v]

    # ------------------------------------------------------------ write report
    OUT.mkdir(exist_ok=True)
    r = [f"# Backtest report", "",
         f"Generated {pd.Timestamp.now():%Y-%m-%d %H:%M}. Tuning season: {TUNE_SEASON}. "
         f"Test seasons (never used for tuning): {', '.join(TEST_SEASONS)} ({SEASONS[-1]} is the season so far).", "",
         "**How to read it.**",
         "- **MAE:** average miss in stat units. Lower is better.",
         "- **Log score:** how much probability the model put on what actually happened. Higher, meaning closer to 0, is better. This is the main measure of a probability model. **Bold** marks the best of the three.",
         "- **Brier:** the error of P(over) at a stand-in line of floor(last-10 average) + 0.5. Lower is better. Real book lines aren't available historically.",
         "- **Actual ÷ proj:** above 1 means the model projects too low; below 1, too high.",
         "- The baselines use the same spread as the model, so the comparison tests the projected mean.",
         "- Defender matchups and injured teammates can't be replayed and are held at 1.", "",
         f"## Current settings on the test seasons", "", fmt_params(CURRENT), "", stat_table(cur_test), "",
         f"## What each piece adds ({TUNE_SEASON}, average log score across stats, higher is better)", "",
         "| Variant | Log score | vs current |", "|---|---:|---:|"]
    base = abl_rows[0][1]
    r += [f"| {n} | {s:.4f} | {s - base:+.4f} |" for n, s in abl_rows]
    def cal_table(df, title, calib=None):
        out = ["", f"## {title}", "", "| Model said | Props | Predicted | Actual |", "|---|---:|---:|---:|"]
        for b, row in calibration(df, calib).iterrows():
            out.append(f"| {b} | {int(row['props']):,} | {row['predicted']:.1%} | {row['actual']:.1%} |")
        return out

    def brier_line(df, calib):
        y = (df["actual"] > df["line"]).to_numpy(float)
        return float(np.mean((recalibrated(df, None) - y) ** 2)), float(np.mean((recalibrated(df, calib) - y) ** 2))
    r += cal_table(cur_test, "Calibration on the test seasons, current settings, before recalibration "
                             "(all stats, P(over) at the stand-in line)")
    r += cal_table(cur_test, "Calibration on the test seasons, current settings, with the app's recalibration "
                             "(model.CALIBRATION)", M.CALIBRATION)
    r += real_lines_section(real_line_rows(cur_test))
    if tuned:
        r += ["", "## Tuning", "", f"Searched on {TUNE_SEASON}, one setting at a time.", "",
              "| Step | Log score |", "|---|---:|"]
        r += [f"| {name} | {s:.4f} |" for name, _, s in history]
        r += ["", f"**Best settings:** {fmt_params(tuned)}", "",
              f"### Tuned settings on the test seasons", "", stat_table(tuned_test), "",
              f"Average log score on the test seasons: current {objective(cur_test):.4f} → tuned "
              f"{objective(tuned_test):.4f} ({objective(tuned_test) - objective(cur_test):+.4f})."]
        r += cal_table(tuned_test, "Calibration on the test seasons, tuned settings, before recalibration")
        new_cal = fit_calibration(replay(P, defense, tdates, tuned, [TUNE_SEASON], ctx))
        before, after = brier_line(tuned_test, new_cal)
        r += cal_table(tuned_test, f"Calibration on the test seasons, tuned settings, recalibrated on {TUNE_SEASON}",
                       new_cal)
        r += ["", f"Brier at the stand-in line on the test seasons: {before:.5f} raw -> {after:.5f} recalibrated.",
              "", "To use these settings, copy them into model.py, including:", "", "```python",
              "CALIBRATION = " + repr(new_cal), "```"]
        names = {"pace_k": "Pace", "b2b_min": "Back-to-back minutes cut", "opp_b2b": "Opponent on a back-to-back",
                 "home_adv": "Home/away", "total_k": "Implied team total (ratings stand-in)",
                 "blow_k": "Blowout minutes (ratings stand-in)",
                 "vac_k": "Vacated minutes from absent regulars", "use_k": "Vacated shots from absent regulars",
                 "min_out": "Ignore early-exit games in minutes"}
        r += ["", "## Value of each game-context factor (test seasons)", "",
              "Average log score lost when the factor is switched back to neutral in the tuned model. "
              "Positive means the factor helps on seasons it was not tuned on.", "",
              "| Factor | Tuned value | Log score it adds |", "|---|---:|---:|"]
        r += [f"| {names[k]} | {tuned[k]} | {v:+.4f} |" for k, v in ctx_value] or ["| (none chosen by tuning) | | |"]
    (OUT / "report.md").write_text("\n".join(r), encoding="utf-8")
    log(f"Report written to {OUT / 'report.md'}")


if __name__ == "__main__":
    main()
