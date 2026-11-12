"""Streamlit UI. Run with:  streamlit run app.py"""
import json
import os
import re
from datetime import date, datetime, timedelta

import altair as alt
import pandas as pd
import streamlit as st

import auth
import db
import model as M
import odds as O
import ui

st.set_page_config(page_title="NBA Prop Calculator", layout="wide")
st.html(ui.CSS)


cached =lambda ttl: st.cache_data(ttl=ttl, show_spinner=False)
game_logs = cached(3600)(M.game_logs)
injuries = cached(600)(M.espn_injuries)
opponent = cached(3600)(M.espn_opponent)
team_def = cached(3600)(M.team_defense_factors)
matchups = cached(3600)(M.defender_matchups)
roster = cached(3600)(M.roster_ids)
team_dates = cached(3600)(M.team_game_dates)
active = cached(86400)(M.active_players)
live_game = cached(20)(M.live_game)
live_box = cached(20)(M.live_box)
league_logs = cached(3600)(M.league_logs)
book_lines = cached(300)(O.get_lines)


def odds_keys() -> dict:
    """API keys from .streamlit/secrets.toml, falling back to environment variables."""
    keys = {}
    for p in O.PROVIDERS:
        name = p["secret"]
        try:
            keys[name] = st.secrets.get(name)
        except Exception:  # no secrets.toml
            keys[name] = None
        keys[name] = keys[name] or os.environ.get(name)
    return {k: v for k, v in keys.items() if v}

SESSION_COOKIE = "nba_props_session"
OLD_UID_COOKIE = "nba_props_uid"  # the per-browser ID used before accounts; its props move to the account
OLD_UID_PATTERN = re.compile(r"[0-9a-f]{32}")


def set_cookie(value: str, max_age: int):
    secure = "; Secure" if (st.context.url or "").startswith("https://") else ""
    cookie = f"{SESSION_COOKIE}={value}; max-age={max_age}; path=/; SameSite=Lax{secure}"
    st.html(f"<script>document.cookie = {json.dumps(cookie)};</script>", unsafe_allow_javascript=True)


def current_user() -> dict | None:
    """The logged-in account, from this tab's log-in or the browser's session cookie. Also keeps the
    cookie in step: written after a log-in, removed after a log-out or once the session has expired."""
    cookie = st.context.cookies.get(SESSION_COOKIE, "")
    cookie = cookie if isinstance(cookie, str) else ""
    token = st.session_state.get("token", cookie)
    user = auth.session_user(token)
    if user:
        st.session_state.token = token
        if cookie != token:
            set_cookie(token, auth.SESSION_DAYS * 86400)
    else:
        st.session_state.pop("token", None)
        if cookie:
            set_cookie("", 0)
    st.session_state.user = user
    return user


def owner() -> str:
    """Who saved props belong to: the logged-in account."""
    return str(st.session_state.user["id"])


def bet_cell(row: dict, state) -> str:
    """Board cell with links that open this book: the pick in the bet slip, or the game page when
    the provider gives nothing closer."""
    if not row.get("over_link"):
        return "—"
    over, under = O.fill_link(row["over_link"], state), O.fill_link(row["under_link"], state)
    if not over or not under:
        return "Needs your state"
    if not row.get("direct"):
        return ui.link(over, "Game page")
    return f'{ui.link(over, "Over")} · {ui.link(under, "Under")}'


def client_ip() -> str:
    """The visitor's address, for attempt limits. ngrok appends the real address to X-Forwarded-For."""
    fwd = st.context.headers.get("X-Forwarded-For", "")
    return fwd.split(",")[-1].strip() or st.context.ip_address or "local"


# Per-account allowances, as (most allowed, within this many seconds).
LINE_LOOKUPS = ((15, 3600), (40, 86400))  # book-line lookups: each one can cost an odds-API credit
PLAYER_VIEWS = ((60, 3600),)              # new player/date projections: each one calls NBA.com
DAYS_AHEAD = 7                            # how far ahead the game date can be set

STAT_NAMES = {"PTS": "Points", "REB": "Rebounds", "AST": "Assists", "3PM": "Threes made", "STL": "Steals",
              "BLK": "Blocks", "TOV": "Turnovers", "PRA": "Pts + Reb + Ast", "P+R": "Pts + Reb",
              "P+A": "Pts + Ast", "R+A": "Reb + Ast"}


def fmt_date(d: date) -> str:
    return f"{d:%a %b} {d.day}"


def chart_theme(chart):
    return (chart.configure(background="transparent", font="Sofia Sans")
            .configure_axis(labelColor="#a3a7ad", titleColor="#a3a7ad", gridColor="#2a2d31", domainColor="#33373c",
                            tickColor="#33373c", labelFontSize=12, titleFontSize=12)
            .configure_legend(labelColor="#f4f4f0", titleColor="#a3a7ad", orient="top")
            .configure_view(stroke=None))


# ---------------------------------------------------------------- live panel

def render_live(game_id, player_id, pre_rates, proj_min, dispersion, line, stat):
    box = live_box(game_id, player_id)
    if box is None:
        st.html(ui.flag_note("info", "Not listed", "He isn't in the live box score yet: inactive or not checked in."))
        return
    lp = M.live_projection(box, pre_rates, proj_min, dispersion, line)
    secs = round(box["clock_min"] * 60)
    period = f"Q{box['period']}" if box["period"] <= 4 else f"OT{box['period'] - 4}"
    final = box["status"] == 3
    state = "Final" if final else f"{period} {secs // 60}:{secs % 60:02d}"
    meta = (f"{box['team_score']}–{box['opp_score']} · {'on court' if box['oncourt'] else 'on bench'} · "
            f"{box['min']:.1f} min · {box['fouls']} PF")

    st.html(ui.section("Live", "Final box score" if final else "Updates every 30 seconds"))
    st.html(ui.live_state(state, meta, live=not final))
    if final:
        cur = lp["current"]
        went = "Over" if cur > line else ("Push" if cur == line else "Under")
        st.html(ui.headline("", "", [("Final", f"{cur:.0f}", ""), ("Line", f"{line:g}", "")]))
        st.html(ui.odds_row([
            ("Result", f"Went {went.lower()}" if went != "Push" else "Push",
             f"final {cur:g} against {line:g}", ""),
            ("Margin", f"{cur - line:+g}", f"{stat} vs the line", ""),
        ]))
    else:
        st.html(ui.headline("", "", [("Now", f"{lp['current']:.0f}", ""), ("Line", f"{line:g}", ""),
                                     ("Projected final", f"{lp['final_mean']:.1f}", "amber")], vs=False))
        if lp["dist"] is not None:
            st.html(ui.line_strip(lp["dist"], line, lp["final_mean"], offset=lp["current"],
                                  marker_label="Projected final"))
        st.html(ui.odds_row([
            ("Live over", f"{lp['over']:.1%}", f"fair {M.american(lp['over'])}", "amber"),
            ("Live under", f"{lp['under']:.1%}", f"fair {M.american(lp['under'])}", ""),
            ("Still to come", f"+{lp['rem_mean']:.1f}", f"in about {lp['rem_min']:.1f} more minutes", ""),
            ("Game left", f"{lp['rem_game']:.1f}", "minutes of regulation", ""),
        ]))
        for n in lp["notes"]:
            st.html(ui.flag_note("warn", "Minutes cut", ui.esc(n)))
    with st.expander("Live breakdown"):
        st.dataframe(pd.DataFrame(lp["parts"]).rename(columns={
            "stat": "Stat", "now": "Now", "pregame_rate": "Pregame / min", "in_game_rate": "Tonight / min",
            "blended_rate": "Used / min", "remaining": "Expected rest of game"}).style.format(
            {"Pregame / min": "{:.3f}", "Tonight / min": "{:.3f}", "Used / min": "{:.3f}",
             "Expected rest of game": "{:.2f}"}), hide_index=True, width="stretch")
        st.caption(f"Remaining minutes = pregame {proj_min:.1f} min × {lp['rem_game']:.1f}/48 of the game left, "
                   f"then foul-trouble and blowout cuts. Tonight's pace counts half once he has played "
                   f"{M.LIVE_PRIOR_MIN} min.")
    st.session_state["live_snapshot"] = lp


live_fragment = st.fragment(run_every=30)(render_live)


# ---------------------------------------------------------------- prop page

@st.dialog("Already saved")
def already_saved(text: str):
    st.write(text)
    if st.button("OK", type="primary"):
        st.rerun()


def fetch_lines(want: tuple, keys: dict, *prop):
    """Button handler: pull book lines for one prop if the account still has lookups left."""
    if st.session_state.user.get("unlimited_lines") or auth.use_allowance(f"lines:{owner()}", LINE_LOOKUPS):
        st.session_state.lines = {"for": want, "res": book_lines(keys, *prop)}
        st.session_state.pop("lines_refused", None)
    else:
        st.session_state.lines_refused = want


def prop_page():
    with st.sidebar:
        st.header("Prop")
        plist = active()
        names = [p["full_name"] for p in plist]
        pname = st.selectbox("Player", names, index=None, placeholder="Search a player…")
        stat = st.selectbox("Stat", list(M.STATS), format_func=lambda s: f"{s} · {STAT_NAMES[s]}")
        today = date.today()
        game_date = st.date_input("Game date", value=today, min_value=today - timedelta(days=1),
                                  max_value=today + timedelta(days=DAYS_AHEAD))

    if not pname:
        st.html(ui.empty("Pick a player",
                         "Choose a player and stat in the side panel. On a phone, open the panel with "
                         "the arrow at the top left. Opponent, book lines, injuries and matchups fill in on their own."))
        st.stop()

    player = next(p for p in plist if p["full_name"] == pname)
    comps = M.STATS[stat]
    # Each new player and date pulls fresh data from NBA.com, which throttles heavy use from one address.
    viewed = st.session_state.setdefault("viewed", set())
    if (player["id"], game_date) not in viewed:
        if not auth.use_allowance(f"view:{owner()}", PLAYER_VIEWS):
            st.html(ui.flag_note("warn", "Slow down", f"You've looked up {PLAYER_VIEWS[0][0]} players in the last "
                                 "hour, which is the limit. Try again in a little while."))
            st.stop()
        viewed.add((player["id"], game_date))
    with st.spinner("Pulling stats from NBA.com and ESPN…"):
        logs = game_logs(player["id"], game_date)
        if logs.empty:
            st.html(ui.flag_note("out", "No games", "No games found for this player in the last three seasons."))
            st.stop()
        team = M.current_team(logs)
        inj = injuries()

    # ------------------------------------------------------------ player injury status
    status = inj.get(M.norm_name(pname))
    if status and status["status"] == "Out":
        st.html(ui.empty(pname, ""))
        st.html(ui.flag_note("out", "Out", f"{ui.esc(status['comment'])} No projection: the prop should be voided."))
        st.stop()

    # ------------------------------------------------------------ opponent
    detected = opponent(team["full_name"], game_date)
    team_names = sorted(t["full_name"] for t in M.TEAMS if t["id"] != team["id"])
    opp_name = st.sidebar.selectbox(
        "Opponent", team_names,
        index=team_names.index(detected["full_name"]) if detected else None,
        placeholder="Choose opponent")
    st.sidebar.caption("Opponent found on the ESPN schedule." if detected
                       else f"No {team['abbreviation']} game on {fmt_date(game_date)}; choose the opponent.")
    if not opp_name:
        st.html(ui.empty(pname, f"No {ui.esc(team['abbreviation'])} game found on {fmt_date(game_date)}. "
                                "Choose the opponent in the side panel."))
        st.stop()
    opp = M.TEAM_BY_NAME[opp_name]

    # ------------------------------------------------------------ line & odds (sportsbooks or manual)
    # Book lines cost API credits, so they are fetched only on request and each account has an allowance.
    book_rows, odds_msgs = [], []
    keys = odds_keys()
    with st.sidebar:
        st.subheader("Line & odds")
        if keys:
            want = (player["id"], stat, game_date)
            got = st.session_state.get("lines")
            have = bool(got and got["for"] == want)
            st.button("Refresh book lines" if have else "Get book lines", width="stretch", on_click=fetch_lines,
                      args=(want, keys, team["nickname"], game_date, stat, pname))
            if st.session_state.get("lines_refused") == want:
                odds_msgs.append(f"You've reached the limit of {LINE_LOOKUPS[0][0]} book-line lookups an hour "
                                 f"({LINE_LOOKUPS[1][0]} a day). Enter the line by hand or try again later.")
            if have:
                res = got["res"]
                book_rows = res["rows"]
                odds_msgs += res["notes"]
                if res["provider"] and res["no_game"]:
                    odds_msgs.append(f"{res['provider']}: no {team['abbreviation']} game listed for {fmt_date(game_date)}.")
                elif res["provider"]:
                    odds_msgs.append(f"From {res['provider']}: {len(book_rows)} book{'s' if len(book_rows) != 1 else ''} "
                                     "list this prop" + (f" · {res['left']} {res['unit']}" if res["left"] is not None else "")
                                     + ". Press Refresh book lines to update them.")
                else:
                    odds_msgs.append("No odds provider answered; enter the line by hand.")
            elif not odds_msgs:
                odds_msgs.append("Press Get book lines to pull this prop from DraftKings, FanDuel and other books.")
        else:
            odds_msgs.append("To pull lines from DraftKings, FanDuel and other books automatically, add ODDS_API_KEY "
                             "(The Odds API) and/or PROPLINE_API_KEY (PropLine) to .streamlit/secrets.toml.")
        sources = [r["book"] for r in book_rows] + ["Manual entry"]
        src = st.selectbox("Source", sources, index=0)
        if src == "Manual entry":
            book = None
            line = st.number_input("Line", min_value=0.0, value=20.5, step=0.5)
            oc1, oc2 = st.columns(2)
            over_odds = oc1.number_input("Over", value=-110, step=5)
            under_odds = oc2.number_input("Under", value=-110, step=5)
        else:
            sel = book_rows[sources.index(src)]
            book, line, over_odds, under_odds = sel["book"], sel["line"], sel["over"], sel["under"]
            st.caption(f"{book}: {line:g} · over {over_odds:+d} · under {under_odds:+d}")
        for msg in odds_msgs:
            st.caption(msg)
        st.subheader("Adjustments")
        use_return = st.toggle("Reduce minutes after injury return", value=M.RETURN_CUT_DEFAULT)
        use_mates = st.toggle("Adjust for injured teammates", value=True)
        use_corr = st.toggle("Apply learned correction (saved props)", value=True)

    with st.spinner("Pulling matchup and defense data…"):
        tdef = team_def(game_date)
        mu, baseline = matchups(player["id"], opp["id"], game_date)
        opp_roster = roster(opp["id"], game_date)
        tdates = team_dates(team["id"], game_date)

    # defenders who won't be on the floor: injured (Out/Doubtful) or no longer on the roster
    inj_out = {k for k, v in inj.items() if v["status"] in ("Out", "Doubtful")}
    def_status = {}
    for _, r in mu.iterrows():
        if r["DEF_PLAYER_ID"] not in opp_roster:
            def_status[r["DEF_PLAYER_ID"]] = "Not on team"
        elif M.norm_name(r["DEF_PLAYER_NAME"]) in inj_out:
            def_status[r["DEF_PLAYER_ID"]] = inj[M.norm_name(r["DEF_PLAYER_NAME"])]["status"]
        else:
            q = inj.get(M.norm_name(r["DEF_PLAYER_NAME"]))
            def_status[r["DEF_PLAYER_ID"]] = f"Playing ({q['status']})" if q else "Playing"
    excluded = {pid for pid, s in def_status.items() if not s.startswith("Playing")}

    def_factors, def_tables = {}, {}
    for c in comps:
        if c in ("PTS", "FG3M"):
            def_factors[c], def_tables[c] = M.defender_factor(mu, baseline, c, excluded)

    # ------------------------------------------------------------ injured teammates
    mate_rows, impacts = [], []
    with st.spinner("Checking injured teammates…"):
        for v in inj.values():
            if v["team"] != team["full_name"] or v["status"] not in ("Out", "Doubtful") \
                    or M.norm_name(v["name"]) == M.norm_name(pname):
                continue
            mid = M.player_id_by_name(v["name"])
            if mid is None:
                mate_rows.append({"Teammate": v["name"], "Status": v["status"], "Used": "No — not matched"})
                continue
            imp = M.teammate_impact(logs, team["abbreviation"], game_logs(mid, game_date, 2), comps)
            row = {"Teammate": v["name"], "Status": v["status"], "His MPG": imp["mate_mpg"],
                   "Games with / without": f"{imp['n_with']} / {imp['n_without']}"}
            if imp["mate_mpg"] < M.TEAMMATE_MIN_MPG:
                row["Used"] = "No — minor role"
            elif not imp["n_with"]:
                row["Used"] = "No — no games together on this team"
            elif not imp["n_without"]:
                row["Used"] = "No — no games without him"
            else:
                impacts.append(imp)
                row.update({"Used": "Yes", "MIN with → without": f"{imp['min_with']:.1f} → {imp['min_without']:.1f}",
                            "FGA/36 with → without": f"{imp['fga_with']:.1f} → {imp['fga_without']:.1f}",
                            "FG% with → without": f"{imp['fg_with']:.1%} → {imp['fg_without']:.1%}",
                            f"{stat} rate change": " · ".join(f"{c} {imp['raw_rates'][c] - 1:+.0%}" for c in comps),
                            "Applied to rate": ", ".join(f"{c} ×{imp['rate_factors'][c]:.3f}" for c in comps)})
            mate_rows.append(row)
    _, tm_rates = M.combine_teammates(impacts, comps) if use_mates else (1.0, {})

    # Vacated minutes: regulars on his team listed Out/Doubtful tonight vs. his recent games.
    vac = None
    if use_mates:
        with st.spinner("Checking who is out tonight…"):
            league = [league_logs(M.season_str(game_date)), league_logs(M.season_str(game_date, 1))]
            vac = M.vacancy_inputs(player["id"], logs, league, team["abbreviation"], inj_out)

    # ------------------------------------------------------------ projection
    ret = M.return_from_injury(logs, tdates)
    ret_factor = ret["factor"] if use_return else 1.0
    proj = M.project(logs, stat, tdef, opp["id"], def_factors, ret_factor, tm_rates, vacancy=vac)
    projection_raw = proj["mean"]
    corr = db.correction(stat, auth.trusted_owners())
    cf = corr["factor"] if use_corr else 1.0
    proj["mean"] *= cf
    proj["var"] *= cf
    pr = M.calibrate(M.prob_over_under(proj["mean"], proj["var"], line, proj["scenarios"]), stat)

    # ------------------------------------------------------------ headline
    deck = (f"<b>{ui.esc(STAT_NAMES[stat])}</b> · {ui.esc(team['abbreviation'])} vs {ui.esc(opp['abbreviation'])} · "
            f"{fmt_date(game_date)} · {proj['proj_min']:.1f} projected min"
            + (f" · {len(vac['out'])} teammate{'s' if len(vac['out']) != 1 else ''} out" if vac and vac["out"] else ""))
    st.html(ui.headline(pname, deck, [("Projection", f"{proj['mean']:.1f}", "amber"), ("Line", f"{line:g}", "")]))
    if status:
        tone = "warn" if status["status"] in ("Questionable", "Doubtful") else "info"
        st.html(ui.flag_note(tone, status["status"], ui.esc(status["comment"])))

    # ------------------------------------------------------------ live
    lg = live_game(team["abbreviation"]) if game_date == date.today() else None
    is_live = bool(lg and lg["gameStatus"] == 2)
    st.html(ui.header_when(f"{fmt_date(game_date)} · {team['abbreviation']} vs {opp['abbreviation']}"
                           + (f" · {lg['gameStatusText'].strip()}" if lg and lg.get("gameStatusText") else "")))
    if lg and lg["gameStatus"] in (2, 3):
        pre_rates = {p["stat"]: p["proj"] * cf / proj["proj_min"] for p in proj["parts"]}
        args = (lg["gameId"], player["id"], pre_rates, proj["proj_min"], proj["dispersion"], line, stat)
        (live_fragment if is_live else render_live)(*args)
        st.html(ui.section("Pregame", "The projection before tip-off"))
    else:
        st.session_state.pop("live_snapshot", None)

    # ------------------------------------------------------------ the line
    st.html(ui.line_strip(pr["dist"], line, proj["mean"]))
    cells, best = [], None
    for side, p, odds in [("Over", pr["over"], over_odds), ("Under", pr["under"], under_odds)]:
        imp = M.implied(int(odds))
        ev = p * (100 / imp - 100) - (1 - p - pr["push"]) * 100
        cells.append((f"{side} {line:g}", f"{p:.1%}",
                      f"fair {M.american(p)} · book {int(odds):+d} ({imp:.1%})", ""))
        if best is None or ev > best[2]:
            best = (side, p - imp, ev, int(odds))
    side, edge, ev, odds = best
    cells.append((f"Edge · {side}", f"{edge:+.1%}", f"EV {ev:+.2f} per $100 at {odds:+d}",
                  "win" if edge > 0 else "loss"))
    cells.append(("Minutes", f"{proj['proj_min']:.1f}", f"recent average {proj['hist_min']:.1f}", ""))
    st.html(ui.odds_row(cells))
    if pr["push"]:
        st.caption(f"Whole-number line: {pr['push']:.1%} chance of a push.")

    # ------------------------------------------------------------ every book's line, priced by the model
    if book_rows:
        st.html(ui.section("Book lines", "Model chance at each book's own line"))
        state = st.session_state.user.get("state")
        rows = []
        for r in book_rows:
            bp = M.calibrate(M.prob_over_under(proj["mean"], proj["var"], r["line"], proj["scenarios"]), stat)
            sides = [("Over", bp["over"], r["over"]), ("Under", bp["under"], r["under"])]
            side_b, p_b, odds_b = max(sides, key=lambda s: s[1] - M.implied(s[2]))
            edge_b = p_b - M.implied(odds_b)
            rows.append({"cls": "sel" if r["book"] == book else "", "book": ui.esc(r["book"]),
                         "line": f"{r['line']:g}", "over": f"{r['over']:+d}", "under": f"{r['under']:+d}",
                         "p_over": f"{bp['over']:.1%}", "p_under": f"{bp['under']:.1%}",
                         "best": f"{side_b} {edge_b:+.1%}", "cls_best": "res " + ("win" if edge_b > 0 else "mute"),
                         "bet": bet_cell(r, state)})
        st.html(ui.board(rows, [("book", "Book", "", ""), ("line", "Line", "r", ""), ("over", "Over", "r", ""),
                                ("under", "Under", "r", ""), ("p_over", "Model over", "r", ""),
                                ("p_under", "Model under", "r", ""), ("best", "Best edge", "r", "res"),
                                ("bet", "Bet at the book", "r", "")]))
        if any(r.get("over_link") for r in book_rows):
            st.caption("Over and Under open that sportsbook with the pick in its bet slip. Game page opens the game "
                       "when there is no bet-slip link. BetMGM and BetRivers need your state, set on the Profile "
                       "page. Check the line and odds on the slip before you bet; they move.")

    # ------------------------------------------------------------ save
    # A prop can't be saved once its outcome is known: it would count as a correct call in the record
    # and, for a trusted account, feed the learned correction everyone shares.
    save, side = False, "Over"
    if game_date < date.today() or (lg and lg["gameStatus"] == 3):
        st.caption("This game is over, so the prop can't be saved. Props can be saved until the final buzzer; "
                   "ones saved after tip-off are marked LIVE and aren't used for the learned correction.")
    else:
        with st.form("save", border=False):
            sc1, sc2 = st.columns([3, 1], vertical_alignment="bottom")
            side = sc1.radio("Save this prop", ["Over", "Under"], horizontal=True)
            save = sc2.form_submit_button("Save prop", type="primary", width="stretch")
    dup = db.find_duplicate(owner(), player["id"], game_date.isoformat(), stat, side, line, book) if save else None
    if dup:
        already_saved(f"You've already saved {pname} {side} {dup['line']:g} {stat}"
                      f" ({dup['book'] or 'manual entry'}) for {fmt_date(game_date)}. To save this pick again, "
                      "choose a different sportsbook that has a different line.")
    elif save:
        snap = st.session_state.get("live_snapshot") if is_live else None
        src = snap or pr
        k = side.lower()
        links = {r["book_key"]: {"book": r["book"], "line": r["line"], "odds": r[k], "link": r[k + "_link"],
                                 "direct": r["direct"]} for r in book_rows if r.get(k + "_link")}
        db.save_prop(player_id=player["id"], player_name=pname, team=team["abbreviation"],
                     opp=opp["abbreviation"], game_date=game_date.isoformat(), stat=stat, line=line,
                     side=side, odds=int(over_odds if side == "Over" else under_odds),
                     model_prob=src["over" if side == "Over" else "under"],
                     projection_raw=projection_raw,
                     projection=snap["final_mean"] if snap else proj["mean"], is_live=int(is_live),
                     book=book, owner=owner(), bet_links=json.dumps(links) if links else None)
        st.html(ui.flag_note("win", "Saved", f"{ui.esc(pname)} {side} {line:g} {stat}"
                             + (f" at {ui.esc(book)}" if book else "")
                             + (" (live numbers)" if snap else "")
                             + ". It's on your Profile page; grade it there after the game."))

    # ------------------------------------------------------------ the reasoning
    t1, t2, t3, t4 = st.tabs(["How it got there", "Matchup", "Injuries", "History"])
    with t1:
        parts = pd.DataFrame(proj["parts"]).rename(columns={
            "stat": "Stat", "per_min": "Per min (weighted)", "team_def": f"{opp['abbreviation']} team D",
            "defenders": "Defenders", "teammates": "Teammates out", "proj": "Projection"})
        num = [c for c in parts.columns if c != "Stat"]
        st.html(ui.board_df(parts, {c: (lambda v: f"{v:.2f}") if c == "Projection" else (lambda v: f"{v:.3f}")
                                    for c in num}, right=num))
        st.caption(f"Minutes: recency-weighted {proj['hist_min']:.1f} {proj['vac_add']:+.1f} from vacated minutes"
                   f" × return {ret_factor:.2f}. "
                   f"Learned correction ×{cf:.3f} from {corr['n']} settled {stat} props saved by trusted accounts. "
                   f"Spread: dispersion {proj['dispersion']:.2f}, averaged over ten minutes scenarios "
                   f"from {proj['proj_min'] * proj['scenarios'][0]:.0f} to "
                   f"{proj['proj_min'] * proj['scenarios'][-1]:.0f} minutes. "
                   "Factors above 1 favor the over.")
        if ret["missed"] >= M.RETURN_MIN_MISSED and ret["games_back"] < len(M.RETURN_MIN_FACTORS):
            st.html(ui.flag_note("warn", "Returning", f"Back from a {ret['missed']}-game absence; this is game "
                                 f"{ret['games_back'] + 1} back. Minutes × {ret['factor']:.2f}"
                                 + ("." if use_return else " (adjustment turned off).")))

    with t2:
        st.html(ui.section(f"Who guards him on {opp['abbreviation']}", "This season and last"))
        if mu.empty:
            st.caption("No matchup history against this team in the last two seasons; defender factor = 1.")
        else:
            d = mu.head(10).copy()
            d["Status"] = d["DEF_PLAYER_ID"].map(def_status)
            d["Pts / 100 poss"] = 100 * d["PLAYER_PTS"] / d["PARTIAL_POSS"]
            tbl = def_tables.get("PTS")
            if tbl is not None and not tbl.empty:
                d = d.merge(tbl[["DEF_PLAYER_ID", "effect"]], on="DEF_PLAYER_ID", how="left")
            d = d.rename(columns={"DEF_PLAYER_NAME": "Defender", "PARTIAL_POSS": "Poss", "PLAYER_PTS": "Pts",
                                  "effect": "PTS effect"})
            cols = [c for c in ["Defender", "Status", "Poss", "Pts", "Pts / 100 poss", "PTS effect"] if c in d]
            st.html(ui.board_df(
                d[cols], {"Poss": "{:.0f}".format, "Pts": "{:.0f}".format, "Pts / 100 poss": "{:.1f}".format,
                          "PTS effect": "{:.3f}".format},
                right=("Poss", "Pts", "Pts / 100 poss", "PTS effect"),
                cell_cls=lambda c, v: (("mute" if v == "Not on team" else "out") if c == "Status"
                                       and not str(v).startswith("Playing") else
                                       ("amber" if c == "Status" and "(" in str(v) else ""))))
            st.caption(f"Baseline: {100 * baseline['PTS']:.1f} pts / 100 matchup possessions vs all defenders. "
                       "Defenders who are Out, Doubtful or no longer on the team are excluded. "
                       "Defender effects apply to PTS and 3PM only.")

    with t3:
        st.html(ui.section(f"Injured {team['abbreviation']} teammates",
                           "Adjustment on" if use_mates else "Adjustment off"))
        if vac:
            if vac["out"]:
                names = ", ".join(f"{ui.esc(n)} ({a:.0f} min)" for n, a in vac["out"])
                st.html(ui.flag_note("info", "Minutes", f"Regulars out tonight: {names}. That vacates "
                                     f"{vac['tonight']:.0f} minutes; his recent games averaged "
                                     f"{proj['vac_hist'] or 0:.0f}. Net effect on his minutes: {proj['vac_add']:+.1f}."))
            else:
                st.caption(f"No regulars out tonight. His recent games averaged {proj['vac_hist'] or 0:.0f} vacated "
                           f"minutes, so his minutes move {proj['vac_add']:+.1f}.")
        if mate_rows:
            st.html(ui.board_df(pd.DataFrame(mate_rows), {"His MPG": "{:.1f}".format}, right=("His MPG",),
                                notes=("Applied to rate",),
                                cell_cls=lambda c, v: ("out" if v == "Out" else "amber") if c == "Status" else
                                ("win" if c == "Used" and v == "Yes" else ("mute" if c == "Used" else ""))))
            st.caption("Minutes come from vacated minutes (backtested: regulars who sit hand their minutes to the "
                       "rest of the rotation). The table compares his games with vs without each teammate; only its "
                       "per-minute rate changes are applied, shrunk toward no change for small samples. FGA and FG% "
                       "show whether he gets more shots and whether defenses squeeze him harder.")
        else:
            st.caption("No teammates listed Out or Doubtful.")
        ic = st.columns(2)
        for col, t in zip(ic, [team, opp]):
            lst = [v for v in inj.values() if v["team"] == t["full_name"]]
            with col:
                st.html(ui.section(t["full_name"], f"{len(lst)} listed"))
                if lst:
                    st.html(ui.board_df(pd.DataFrame(lst)[["name", "status", "comment"]].rename(
                        columns={"name": "Player", "status": "Status", "comment": "Note"}), notes=("Note",),
                        cell_cls=lambda c, v: ("out" if v == "Out" else "amber") if c == "Status" else ""))
                else:
                    st.caption("No injuries listed.")

    with t4:
        logs = logs.assign(VAL=proj["total"])
        cur = logs[logs["SEASONS_BACK"] == 0]
        h2h = logs[logs["MATCHUP"].str.contains(opp["abbreviation"])]
        windows = [("Last 5", logs.head(5)), ("Last 10", logs.head(10)), ("Last 20", logs.head(20)),
                   ("This season", cur), (f"vs {opp['abbreviation']} (3 seasons)", h2h)]
        st.html(ui.section("Hit rate vs this line", f"Over {line:g} {stat}"))
        st.html(ui.board_df(pd.DataFrame([{"Window": n, "Games": len(g),
                                           "Avg": round(g["VAL"].mean(), 1) if len(g) else None,
                                           "Over %": f"{(g['VAL'] > line).mean():.0%}" if len(g) else None}
                                          for n, g in windows]),
                            {"Avg": "{:.1f}".format}, right=("Games", "Avg", "Over %")))

        st.html(ui.section("Last 20 games", "Oldest to newest"))
        recent = logs.head(20).iloc[::-1].copy()
        recent["Game"] = recent["GAME_DATE"].dt.strftime("%m/%d/%y") + " " + recent["MATCHUP"].str[-3:]
        recent["Result"] = (recent["VAL"] > line).map({True: "Over", False: "Under"})
        bars = alt.Chart(recent).mark_bar(cornerRadiusTopLeft=2, cornerRadiusTopRight=2).encode(
            x=alt.X("Game:N", sort=None, title=None, axis=alt.Axis(labelAngle=-40)), y=alt.Y("VAL:Q", title=stat),
            color=alt.Color("Result:N", title=None,
                            scale=alt.Scale(domain=["Over", "Under"], range=["#e3a21a", "#5d6168"])),
            tooltip=["Game", "VAL", "MIN"])
        rule = alt.Chart(pd.DataFrame({"line": [line]})).mark_rule(color="#f4f4f0", strokeWidth=3).encode(y="line:Q")
        st.altair_chart(chart_theme(bars + rule), width="stretch")

        with st.expander("Game log"):
            cols = ["GAME_DATE", "MATCHUP", "WL", "MIN", "PTS", "REB", "AST", "FG3M", "STL", "BLK", "TOV"]
            show = logs[cols + ["VAL"]].rename(columns={"VAL": stat}) if len(comps) > 1 else logs[cols]
            st.dataframe(show, hide_index=True, width="stretch")


# ---------------------------------------------------------------- parlay page

def saved_links(value) -> dict:
    """A saved prop's sportsbook links: {book key: {book, line, odds, link, direct}}."""
    try:
        links = json.loads(value) if isinstance(value, str) else {}
        return {k: v for k, v in links.items() if isinstance(v, dict) and isinstance(v.get("link"), str)
                and isinstance(v.get("line"), (int, float)) and isinstance(v.get("odds"), (int, float))}
    except (ValueError, AttributeError):
        return {}


def parlay_page():
    uid = owner()
    df = db.all_props(uid)
    legs = df[df["outcome"].isna() & df["model_prob"].notna() & (df["game_date"] >= date.today().isoformat())]
    if len(legs) < 2:
        st.html(ui.empty("Parlay", "A parlay needs at least two saved props for games today or later. "
                                   "Save each leg from the Prop page, then combine them here."))
        return

    by_id = legs.set_index("id")
    picked = st.multiselect(
        "Legs", list(by_id.index), placeholder="Choose two or more saved props",
        format_func=lambda i: "{} · {} {:g} {} · {}".format(
            by_id.at[i, "player_name"], by_id.at[i, "side"], by_id.at[i, "line"], by_id.at[i, "stat"],
            by_id.at[i, "game_date"][5:].replace("-", "/")))
    if len(picked) < 2:
        st.html(ui.empty("Parlay", "Choose two or more of your saved props above. "
                                   "The chance that every leg hits appears here."))
        return

    sel = by_id.loc[picked]
    res = M.parlay(list(sel["model_prob"]), [int(o) if pd.notna(o) else None for o in sel["odds"]])
    st.html(ui.headline("Parlay", f"{len(sel)} legs · every leg must hit",
                        [("All legs hit", f"{res['prob']:.1%}", "amber")], vs=False))
    cells = [("Fair odds", M.american(res["prob"]), "what the model's chance is worth", "")]
    if res["decimal"] is None:
        cells.append(("Book parlay", "—", "a leg was saved without odds", ""))
    else:
        cells.append(("Book parlay", M.american(res["implied"]),
                      f"pays {(res['decimal'] - 1) * 100:,.0f} per $100 · implied {res['implied']:.1%}", ""))
        cells.append(("Edge", f"{res['edge']:+.1%}", f"EV {res['ev']:+.2f} per $100",
                      "win" if res["edge"] > 0 else "loss"))
    st.html(ui.odds_row(cells))

    games = sel.apply(lambda r: (r["game_date"], frozenset((r["team"], r["opp"]))), axis=1)
    if games.duplicated().any():
        st.html(ui.flag_note("warn", "Same game", "Some legs are from the same game, so they aren't independent "
                             "and the true chance differs from the number above. Books also price same-game "
                             "parlays below the multiplied odds."))

    # ------------------------------------------------------------ send the legs to a sportsbook
    state = st.session_state.user.get("state")
    leg_links = [saved_links(v) for v in sel["bet_links"]]
    books = [k for k in O.BOOK_NAMES if any(k in ll for ll in leg_links)]
    at, name = [None] * len(sel), ""
    st.html(ui.section("Send to a sportsbook", "Opens the book with the legs in its bet slip"))
    if not books:
        st.caption("These legs have no sportsbook links. Links are stored when a prop is saved while the "
                   "Book lines table is showing; props saved by manual entry, or before this feature, have none.")
    else:
        book_key = st.selectbox("Sportsbook", books, format_func=lambda k: "{} · {} of {} legs".format(
            O.BOOK_NAMES[k], sum(k in ll for ll in leg_links), len(sel)))
        name = O.BOOK_NAMES[book_key]
        at = [ll.get(book_key) for ll in leg_links]
        slips = [a["link"] for a in at if a and a.get("direct")]
        one = O.parlay_link(book_key, slips, state) if len(slips) == len(sel) else None
        if one:
            st.link_button(f"Open this parlay at {name}", one, type="primary")
            st.caption(f"Opens {name} with every leg in the bet slip. If the slip comes up empty or short, "
                       "use the links in the At the book column below: each one adds its leg to the slip.")
        elif not state and any(a and "{state}" in a["link"] for a in at):
            st.html(ui.flag_note("info", "State needed", f"{ui.esc(name)} runs a separate site for each state. "
                                 "Choose your state on the Profile page to get its links."))
        elif len(slips) == len(sel):
            st.caption(f"{name} has no single link for a whole parlay. Open each leg from the At the book column "
                       "below; each one adds its leg to the bet slip.")
        else:
            st.caption(f"{name} doesn't have a bet-slip link for every leg. Open the ones it has from the "
                       "At the book column below and add the rest by hand.")
        moved = sum(1 for a, r in zip(at, sel.itertuples()) if a and a["line"] != r.line)
        if moved:
            st.html(ui.flag_note("warn", "Different line", f"{ui.esc(name)} has a different line on {moved} "
                                 f"leg{'s' if moved != 1 else ''}, shown in amber below. The chance above was "
                                 "worked out at the lines you saved."))

    st.html(ui.section("Legs", "Model chance and odds from when each prop was saved"))
    rows = []
    for r, a in zip(sel.itertuples(), at):
        url = O.fill_link(a["link"], state) if a else None
        label = f"{r.side} {a['line']:g} {int(a['odds']):+d}" if a else ""
        rows.append({"player": ui.esc(r.player_name) + ('<span class="tag">LIVE</span>' if r.is_live else ""),
                     "pick": f"{r.side} {r.line:g} {ui.esc(r.stat)}", "date": ui.esc(r.game_date[5:].replace("-", "/")),
                     "game": f"{ui.esc(r.team)} v {ui.esc(r.opp)}",
                     "odds": (f"{int(r.odds):+d}" if pd.notna(r.odds) else "—")
                             + (f" {ui.esc(r.book)}" if isinstance(r.book, str) and r.book else ""),
                     "model": f"{r.model_prob:.1%}",
                     "at": "—" if not a else (ui.link(url, label if a.get("direct") else "Game page") if url
                                              else "Needs your state"),
                     "cls_at": "amber" if a and a["line"] != r.line else ""})
    cols = [("player", "Player", "", ""), ("pick", "Pick", "", ""), ("date", "Date", "", ""),
            ("game", "Game", "", ""), ("odds", "Odds", "r", ""), ("model", "Model", "r", "")]
    st.html(ui.board(rows, cols + ([("at", f"At {name}", "r", "")] if name else []), cls="lead2"))
    st.caption("The parlay chance multiplies the legs' model chances, which assumes each leg is independent of "
               "the others. The book price multiplies the saved odds. A push on any leg is counted as a loss "
               "here; most books drop the leg instead. To refresh a leg, save the prop again and pick the new one.")


# ---------------------------------------------------------------- accounts

def finish_login(user: dict):
    st.session_state.token = auth.start_session(user["id"])
    old = str(st.context.cookies.get(OLD_UID_COOKIE, ""))
    if OLD_UID_PATTERN.fullmatch(old):  # props this browser saved before accounts existed
        db.move_props(old, str(user["id"]))
    st.rerun()


def login_page():
    st.html(ui.empty("Log in", "Enter the email and password for your account."))
    with st.container(width=440):
        with st.form("login", border=False):
            email = st.text_input("Email", max_chars=auth.EMAIL_MAX, autocomplete="email")
            pw = st.text_input("Password", type="password", max_chars=auth.PW_MAX, autocomplete="current-password")
            go = st.form_submit_button("Log in", type="primary", width="stretch")
        if go:
            user, err = auth.log_in(email, pw, client_ip())
            if user:
                finish_login(user)
            st.html(ui.flag_note("out", "Not logged in", ui.esc(err)))
        st.page_link(SIGNUP, label="No account yet? Sign up")


def signup_page():
    st.html(ui.empty("Sign up", "Create an account to save props and see them on any device."))
    with st.container(width=440):
        with st.form("signup", border=False):
            email = st.text_input("Email", max_chars=auth.EMAIL_MAX, autocomplete="email")
            pw = st.text_input("Password", type="password", max_chars=auth.PW_MAX, autocomplete="new-password")
            again = st.text_input("Type the password again", type="password", max_chars=auth.PW_MAX,
                                  autocomplete="new-password")
            go = st.form_submit_button("Sign up", type="primary", width="stretch")
        st.caption(f"At least {auth.PW_MIN} characters. A forgotten password can't be reset by email, "
                   "so keep it somewhere safe.")
        if go:
            user, err = auth.sign_up(email, pw, again, client_ip())
            if user:
                finish_login(user)
            st.html(ui.flag_note("out", "Not signed up", ui.esc(err)))
        st.page_link(LOGIN, label="Already have an account? Log in")


# ---------------------------------------------------------------- profile page

RESULT_LABEL = {"hit": "Hit", "miss": "Miss", "push": "Push", "void": "Void · DNP"}


def profile_page():
    user, uid, token = st.session_state.user, owner(), st.session_state.token
    gone = st.query_params.get("del", "")  # the × beside a prop links to ?del=<id>&k=<key for this login>
    if gone:
        if gone.isdigit() and auth.action_ok(token, f"del:{gone}", st.query_params.get("k", "")):
            db.delete_prop(int(gone), uid)
        st.query_params.pop("del", None)
        st.query_params.pop("k", None)

    df = db.all_props(uid)
    done = df[df["outcome"].isin(["hit", "miss", "push"])]
    graded = done[done["outcome"] != "push"]
    wins, losses, pushes = ((done["outcome"] == o).sum() for o in ("hit", "miss", "push"))
    profit = sum(db.american_profit(r.odds) if r.outcome == "hit" else (-100 if r.outcome == "miss" else 0)
                 for r in done.itertuples())
    pending = int(df["outcome"].isna().sum())

    # ------------------------------------------------------------ who, and the record
    since = datetime.fromtimestamp(user["created_at"])
    deck = (f"<b>{ui.esc(user['email'])}</b> · Member since {since:%b} {since.day}, {since.year}"
            + (f" · {ui.esc(user['state'])}" if user["state"] else ""))
    st.html(ui.headline(user["email"].split("@")[0], deck, [("Record W-L-P", f"{wins}-{losses}-{pushes}", "")],
                        vs=False))
    st.html(ui.odds_row([
        ("Saved props", f"{len(df)}", f"{pending} pending", ""),
        ("Graded", f"{len(done)}", "hits, misses and pushes", ""),
        ("Hit rate", f"{wins / len(graded):.1%}" if len(graded) else "—", "pushes excluded", ""),
        ("Profit", f"{profit:+,.0f}", "$100 per bet at saved odds", "win" if profit > 0 else ("loss" if profit < 0 else "")),
    ]))

    # ------------------------------------------------------------ saved props
    st.html(ui.section("Saved props", "Newest game first"))
    if df.empty:
        st.caption("Nothing saved yet. Save a prop from the Prop page; after the game, grade it here.")
    else:
        b1, b2 = st.columns([1, 3], vertical_alignment="center")
        if b1.button("Check results", type="primary", width="stretch"):
            with st.spinner("Looking up finished games…"):
                st.session_state.graded_now = db.settle(lambda pid, today: M.game_logs(pid, today, 2), M.STATS,
                                                        date.today())
            st.rerun()  # redraw the record above with the new results
        b2.caption("Grades props from games that finished yesterday or earlier.")
        n = st.session_state.pop("graded_now", None)
        if n is not None:
            st.html(ui.flag_note("win" if n else "info", "Results",
                                 f"Graded {n} prop{'s' if n != 1 else ''}." if n else
                                 "Nothing new to grade. Games must have finished yesterday or earlier."))
        rows = []
        for r in df.itertuples():
            cls = r.outcome if isinstance(r.outcome, str) else "pending"
            what = ui.esc(f"{r.player_name} {r.side} {r.line:g} {r.stat}")
            rows.append({"cls": cls, "date": ui.esc(r.game_date[5:].replace("-", "/")),
                         "player": f'<a class="del" href="?del={int(r.id)}&amp;k={auth.action_key(token, f"del:{int(r.id)}")}" '
                                   f'target="_self" title="Delete this prop" aria-label="Delete {what}">×</a>'
                                   + ui.esc(r.player_name) + ('<span class="tag">LIVE</span>' if r.is_live else ""),
                         "game": f"{ui.esc(r.team)} v {ui.esc(r.opp)}", "pick": f"{r.side} {r.line:g} {ui.esc(r.stat)}",
                         "odds": (f"{int(r.odds):+d}" if pd.notna(r.odds) else "—")
                                 + (f" {ui.esc(r.book)}" if isinstance(r.book, str) and r.book else ""),
                         "model": f"{r.model_prob:.0%}" if pd.notna(r.model_prob) else "—",
                         "proj": f"{r.projection:.1f}" if pd.notna(r.projection) else "—",
                         "actual": f"{r.actual:g}" if pd.notna(r.actual) else "—",
                         "res": RESULT_LABEL.get(r.outcome, "Pending") if isinstance(r.outcome, str) else "Pending"})
        st.html(ui.board(rows, [("player", "Player", "", ""), ("pick", "Pick", "", ""), ("date", "Date", "", ""),
                                ("game", "Game", "", ""), ("odds", "Odds", "r", ""), ("model", "Model", "r", ""),
                                ("proj", "Proj", "r", ""), ("actual", "Actual", "r", ""), ("res", "Result", "", "res")],
                         cls="lead2"))

    if len(graded):
        st.html(ui.section("Is the model calibrated?", "Predicted vs actual hit rate on your props"))
        g = graded.assign(bucket=pd.cut(graded["model_prob"], [0, .5, .55, .6, .65, .7, 1],
                                         labels=["<50%", "50–55%", "55–60%", "60–65%", "65–70%", "70%+"]))
        cal = g.groupby("bucket", observed=True).agg(Props=("id", "size"), Predicted=("model_prob", "mean"),
                                                    Actual=("outcome", lambda s: (s == "hit").mean()))
        cal.index.name = "Model said"
        st.html(ui.board_df(cal.reset_index().astype({"Model said": str}),
                            {"Predicted": "{:.1%}".format, "Actual": "{:.1%}".format},
                            right=("Props", "Predicted", "Actual")))
        st.caption("If Actual runs well below Predicted across many props, the model is overconfident.")

    # ------------------------------------------------------------ account settings
    st.html(ui.section("Account", "Your saved props follow this account onto any device you log in from"))
    with st.container(width=440):
        state = st.selectbox("Your state", auth.STATES, placeholder="Choose a state",
                             index=auth.STATES.index(user["state"]) if user["state"] in auth.STATES else None)
        st.caption("Used only for sportsbook links: BetMGM and BetRivers run a separate site for each state.")
        if state != user["state"]:
            auth.set_state(user["id"], state)
            st.rerun()
        if st.button("Log out"):
            auth.end_session(token)
            st.rerun()


LOGIN = st.Page(login_page, title="Log in", default=True)
SIGNUP = st.Page(signup_page, title="Sign up")
if current_user():
    pages = [st.Page(prop_page, title="Prop", default=True), st.Page(parlay_page, title="Parlay"),
             st.Page(profile_page, title="Profile")]
else:
    pages = [LOGIN, SIGNUP]
st.navigation(pages, position="top").run()
