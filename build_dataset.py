"""Download nflverse play-by-play and build the two local CSVs the notebook reads.

    python build_dataset.py             # download anything missing, then rebuild
    python build_dataset.py --refresh   # also re-download the two newest seasons

Outputs
  data/two_point_attempts.csv  one row per 2-point snap, incl. nullified snaps and broken kicks (flagged)
  data/overtime_games.csv      two rows per overtime game (one per team), with how the game got tied
  data/late_states.csv         one row per Q4 try: the margin it left, and what happened next
  data/short_yardage.csv       one row per run/pass needing 3 yards or less (3rd/4th down or goal line)
  data/all_tries.csv           one row per try (after penalties resolved): kicks + 2-point attempts
"""
import argparse
import datetime as dt
from pathlib import Path

import numpy as np
import pandas as pd
import requests

DATA = Path(__file__).resolve().parent / "data"
RAW = DATA / "raw"
URL = "https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_{}.csv.gz"
FIRST = 1999
USE = """play_id game_id season season_type week game_date home_team away_team posteam defteam
qtr quarter_seconds_remaining game_seconds_remaining yardline_100 desc play_type
total_home_score total_away_score score_differential posteam_score posteam_score_post
extra_point_attempt extra_point_result two_point_attempt two_point_conv_result
penalty penalty_team penalty_type
passer_player_id passer_player_name rusher_player_id rusher_player_name receiver_player_name
punter_player_id kicker_player_id spread_line total_line roof surface
home_coach away_coach home_score away_score location wp""".split()

COLS = """season season_type week game_date game_id play_id try_id attempt_no team opponent coach opp_coach home_away
qtr quarter_seconds_remaining minutes_left_game margin_before team_spread total_line roof surface yard_line
play_call passer_player_name rusher_player_name receiver_player_name success clean nullified broken_or_fake_kick kneel
prior_penalty_in_try penalty penalty_team penalty_type wp final_margin won_game desc""".split()

TRY_COLS = """season season_type week game_date game_id play_id team opponent coach opp_coach home_away qtr
quarter_seconds_remaining minutes_left_game margin_before team_spread total_line roof surface wp
final_margin won_game""".split()


def download(refresh):
    RAW.mkdir(parents=True, exist_ok=True)
    today = dt.date.today()
    last = today.year if today.month >= 9 else today.year - 1
    for y in range(FIRST, last + 1):
        p = RAW / f"pbp_{y}.csv.gz"
        if p.exists() and not (refresh and y >= last - 1):
            continue
        r = requests.get(URL.format(y), timeout=300)
        if r.status_code == 404:
            print(y, "not published yet")
            continue
        r.raise_for_status()
        p.write_bytes(r.content)
        print("downloaded", y)


def load():
    keep, specialists, qbs = [], set(), set()
    for p in sorted(RAW.glob("pbp_*.csv.gz")):
        d = pd.read_csv(p, usecols=lambda c: c in USE, low_memory=False).reset_index(names="row")
        # 10+ punts or kicks in a season marks a specialist (used to spot broken/fake kicks)
        for c in ("punter_player_id", "kicker_player_id"):
            n = d[c].value_counts()
            specialists |= set(n[n >= 10].index)
        n = d.loc[d.two_point_attempt != 1, "passer_player_id"].value_counts()
        qbs |= set(n[n >= 10].index)  # 10+ passes in a season: quarterback
        two_text = d.desc.str.contains("TWO-POINT CONVERSION ATTEMPT", na=False)
        xp_text = d.desc.str.contains("extra point", case=False, na=False)
        is_try = (
            (d.two_point_attempt == 1) | (d.extra_point_attempt == 1) | two_text
            | (xp_text & (d.play_type == "no_play"))
        )
        d["snap_is_two"] = (d.two_point_attempt == 1) | two_text
        # A try = consecutive try rows with no real play in between (so penalty re-tries stay together)
        real = ["run", "pass", "kickoff", "punt", "field_goal", "qb_kneel", "qb_spike"]
        d["block"] = (~is_try & d.play_type.isin(real)).cumsum()
        keep.append(d[is_try])
    return pd.concat(keep, ignore_index=True), specialists, qbs


def enrich(d, specialists, qbs):
    d = d.sort_values(["season", "game_id", "row"]).reset_index(drop=True)
    home = d.posteam == d.home_team
    d["team"], d["opponent"] = d.posteam, d.defteam
    d["coach"] = np.where(home, d.home_coach, d.away_coach)
    d["opp_coach"] = np.where(home, d.away_coach, d.home_coach)
    d["home_away"] = np.select([d.location == "Neutral", home], ["neutral", "home"], "away")
    d["team_spread"] = np.where(home, d.spread_line, -d.spread_line)  # > 0: favoured by that many
    d["final_margin"] = (d.home_score - d.away_score) * np.where(home, 1, -1)
    d["won_game"] = np.select([d.final_margin > 0, d.final_margin == 0], [1.0, 0.5], 0.0)
    d["margin_before"] = d.score_differential  # after the TD, before the try
    d["try_id"] = d.game_id + "_" + d.block.astype(str)
    d["yard_line"] = d.yardline_100
    # play_type is unreliable for extra points (all "no_play" in 2003-04; wiped-out kicks stay "extra_point"),
    # so kicks use the play text instead
    d["nullified"] = np.where(
        d.snap_is_two, d.play_type.eq("no_play"), d.desc.str.contains("No Play", na=False))
    d["kick_formation"] = d.desc.str.contains("Kick formation", case=False, na=False)
    spec = d.passer_player_id.isin(specialists) | d.rusher_player_id.isin(specialists)
    # The tag is sometimes missing, so also use: specialist threw/ran, 15-yard-line snap since 2015
    d["broken_or_fake_kick"] = d.snap_is_two & (
        d.kick_formation | spec | ((d.season >= 2015) & (d.yard_line == 15))
        | d.desc.str.contains("Pass after bad snap", na=False)
    )
    # Victory-formation kneels on the try are not real attempts
    d["kneel"] = d.snap_is_two & d.desc.str.contains(" kneels", na=False)
    d["attempt_no"] = d.groupby("try_id").cumcount() + 1
    d["prior_penalty_in_try"] = d.groupby("try_id").nullified.cumsum() - d.nullified.astype(int) > 0
    d["success"] = np.where(
        d.snap_is_two & ~d.nullified, d.two_point_conv_result.eq("success").astype(float), np.nan
    )
    d["clean"] = d.snap_is_two & ~d.nullified & d.yard_line.eq(2) & ~d.broken_or_fake_kick & ~d.kneel
    d["play_call"] = np.where(d.desc.str.contains(r"ATTEMPT\..* pass |sacked", na=False), "pass", "run")
    # The source never tags scrambles on tries, so QB runs (designed or scramble) get their own label
    d.loc[(d.play_call == "run") & d.rusher_player_id.isin(qbs), "play_call"] = "QB run"
    d["minutes_left_game"] = (d.game_seconds_remaining / 60).round(2)
    return d


def build_tries(d):
    """Collapse each try to its final outcome; the first snap defines what the team *chose*."""
    live = d[~d.nullified]
    last = live.groupby("try_id").tail(1).set_index("try_id").copy()
    first = d.groupby("try_id").head(1).set_index("try_id").loc[last.index]

    def kind(x):
        return np.select([x.kneel, x.snap_is_two & ~x.broken_or_fake_kick], ["kneel", "two"], "kick")

    last["chose"], last["final_type"] = kind(first), kind(last)
    last["points"] = np.select(
        [last.snap_is_two & last.two_point_conv_result.eq("success"),
         ~last.snap_is_two & last.extra_point_result.eq("good")], [2, 1], 0)
    last["first_yard_line"] = first.yard_line
    last["n_snaps"] = d.groupby("try_id").size()
    last = last.reset_index()
    return last[["try_id"] + TRY_COLS
                + ["chose", "final_type", "first_yard_line", "yard_line", "n_snaps", "points"]]


def ot_rules(season, season_type):
    """Overtime format. Playoffs changed in 2010 and 2022, the regular season in 2012 and 2025."""
    modified, both = (2012, 2025) if season_type == "REG" else (2010, 2022)
    if season >= both:
        return "both teams possess"
    return "first-drive FG doesn't end it" if season >= modified else "sudden death"


def build_overtime():
    rows = []
    for p in sorted(RAW.glob("pbp_*.csv.gz")):
        d = pd.read_csv(p, usecols=lambda c: c in USE, low_memory=False)
        for gid, g in d[d.game_id.isin(d.loc[d.qtr >= 5, "game_id"])].groupby("game_id", sort=False):
            reg, ot, h, a = g[g.qtr <= 4], g[g.qtr >= 5], g.home_team.iloc[0], g.away_team.iloc[0]
            hs, as_ = reg.total_home_score.ffill().fillna(0), reg.total_away_score.ffill().fillna(0)
            assert hs.iloc[-1] == as_.iloc[-1], gid
            # scoring events in regulation, with each try folded into its touchdown
            events, ph, pa = [], 0, 0
            for hh, aa, two, xp, left in zip(hs, as_, reg.two_point_attempt, reg.extra_point_attempt, reg.game_seconds_remaining):
                for team, pts in ((h, hh - ph), (a, aa - pa)):
                    if pts > 0:
                        if (two == 1 or xp == 1) and events and events[-1][0] == team:
                            events[-1][1] += pts
                        else:
                            events.append([team, pts, left])
                ph, pa = hh, aa
            last_team = events[-1][0] if events else None
            streak = 0
            for team, pts, _ in reversed(events):
                if team != last_team:
                    break
                streak += pts
            q4 = reg.qtr == 4
            kick = ot[ot.play_type == "kickoff"]
            first = kick.posteam.iloc[0] if len(kick) else None
            # Deficit the home team faced at any point from the end of Q3 on
            tail = (hs - as_)[q4]
            q3 = reg[reg.qtr == 3].index
            start = (hs - as_).loc[q3[-1]] if len(q3) else 0
            f = g.iloc[0]
            margin = f.home_score - f.away_score
            for team, opp, sign in ((h, a, 1), (a, h, -1)):
                m = margin * sign
                rows.append(dict(
                    season=f.season, season_type=f.season_type, week=f.week, game_id=gid, team=team, opponent=opp,
                    home_away="neutral" if f.location == "Neutral" else ("home" if sign == 1 else "away"),
                    team_spread=f.spread_line * sign, rules=ot_rules(f.season, f.season_type),
                    scored_last=team == last_team,
                    unanswered_points=streak if team == last_team else 0,
                    tying_score_points=events[-1][1] if events else np.nan,
                    tying_score_seconds_left=events[-1][2] if events else np.nan,
                    biggest_q4_deficit=max(0, -min(sign * start, (sign * tail).min())),
                    received_ot_kick=team == first,
                    result="win" if m > 0 else "loss" if m < 0 else "tie",
                    won=1.0 if m > 0 else 0.0 if m < 0 else 0.5))
    return pd.DataFrame(rows)


def build_late_states(tries):
    """What happened in the rest of regulation after each 4th-quarter try."""
    t4 = tries[tries.qtr == 4]
    rows = []
    for season, ts in t4.groupby("season"):
        d = pd.read_csv(RAW / f"pbp_{season}.csv.gz", usecols=lambda c: c in USE, low_memory=False)
        games = dict(tuple(d[d.game_id.isin(ts.game_id)].groupby("game_id", sort=False)))
        for t in ts.itertuples():
            g = games[t.game_id].reset_index(drop=True)
            i = g.index[g.play_id == t.play_id][0]
            own, opp = ("home", "away") if t.team == g.home_team.iloc[0] else ("away", "home")
            o0, d0 = g.at[i, f"total_{own}_score"], g.at[i, f"total_{opp}_score"]
            rest = g.iloc[i + 1:]
            rest = rest[rest.qtr == 4]
            own_s, opp_s = rest[f"total_{own}_score"].ffill(), rest[f"total_{opp}_score"].ffill()
            changed = rest.index[(own_s > o0) | (opp_s > d0)]
            nxt = "none"
            if len(changed):
                j = changed[0]
                who, pts = ("own", own_s[j] - o0) if own_s[j] > o0 else ("opp", opp_s[j] - d0)
                nxt = who + (" TD" if pts >= 6 else " FG" if pts == 3 else " other")
            before = rest if not len(changed) else rest.loc[:changed[0]]
            scrim = before[before.play_type.isin(["run", "pass", "punt", "field_goal", "qb_kneel", "qb_spike"])]
            rows.append(dict(
                season=t.season, season_type=t.season_type, game_id=t.game_id, play_id=t.play_id, team=t.team,
                seconds_left=t.quarter_seconds_remaining, team_spread=t.team_spread, margin_before=t.margin_before,
                margin_after=o0 - d0, chose=t.chose, final_type=t.final_type, first_yard_line=t.first_yard_line,
                got_ball_back=bool((scrim.posteam == t.team).any()), next_score=nxt, won_game=t.won_game))
    return pd.DataFrame(rows)


SY_COLS = ["play_id", "game_id", "season", "season_type", "week", "posteam", "defteam", "qtr", "game_seconds_remaining",
           "down", "ydstogo", "yardline_100", "goal_to_go", "play_type", "first_down_rush", "first_down_pass",
           "touchdown", "td_team", "two_point_attempt"]


def build_short_yardage():
    """Every run or pass from scrimmage needing 3 yards or less: 3rd/4th down, or any down at the 3 or closer."""
    out = []
    for p in sorted(RAW.glob("pbp_*.csv.gz")):
        d = pd.read_csv(p, usecols=SY_COLS, low_memory=False)
        d = d[d.play_type.isin(["run", "pass"]) & (d.two_point_attempt != 1) & d.down.notna()]
        third_fourth = d.down.isin([3, 4]) & (d.ydstogo <= 3)
        goal_line = (d.goal_to_go == 1) & (d.yardline_100 <= 3)
        d = d[third_fourth | goal_line].copy()
        d["kind"] = np.where(goal_line.loc[d.index], "goal line", "3rd/4th & short")
        d["yards_needed"] = np.where(d.kind == "goal line", d.yardline_100, d.ydstogo).astype(int)
        own_td = (d.touchdown == 1) & (d.td_team == d.posteam)
        d["success"] = np.where(d.kind == "goal line", own_td, own_td | (d.first_down_rush == 1) | (d.first_down_pass == 1)).astype(int)
        out.append(d[["season", "season_type", "week", "game_id", "play_id", "posteam", "defteam", "qtr", "game_seconds_remaining",
                      "down", "kind", "yards_needed", "play_type", "success"]])
    return pd.concat(out, ignore_index=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    download(ap.parse_args().refresh)
    d, spec, qbs = load()
    d = enrich(d, spec, qbs)
    two = d[d.snap_is_two]
    two[COLS].to_csv(DATA / "two_point_attempts.csv", index=False)
    tries = build_tries(d)
    tries.to_csv(DATA / "all_tries.csv", index=False)
    build_short_yardage().to_csv(DATA / "short_yardage.csv", index=False)
    build_late_states(tries).to_csv(DATA / "late_states.csv", index=False)
    ot = build_overtime()
    ot.to_csv(DATA / "overtime_games.csv", index=False)
    print(f"{ot.game_id.nunique():,} overtime games")
    print(f"{len(two):,} two-point snaps, {int(two.clean.sum()):,} clean; {len(tries):,} tries")


if __name__ == "__main__":
    main()
