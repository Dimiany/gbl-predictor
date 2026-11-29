"""Regression tests for the bug hunt of 13/10/2026 (items 14-28): data and logging safety."""

from __future__ import annotations

import pandas as pd

from src import config as cfg
from src import predict, prediction_log
from src.api_client import RawGame
from src.predict import Prediction
from src.sync import SyncResult, _keep_unresolved_ties
from src.web import build

D = pd.Timestamp


def _pred(date: str, home="PAOK", away="AEK", hs=80, as_=70) -> Prediction:
    return Prediction(
        date=date,
        matchday="",
        home=home,
        away=away,
        predicted_home_score=hs,
        predicted_away_score=as_,
        predicted_margin=hs - as_,
        predicted_total=hs + as_,
        home_win_probability=0.7,
        home_win_probability_raw=0.7,
        home_win_probability_elo=0.65,
        score_uncertainty_pts=12.0,
        winner=home if hs > as_ else away,
        model_version="test",
    )


def test_15_a_past_game_keeps_its_pre_game_prediction(tmp_path, monkeypatch):
    log_path = tmp_path / "log.csv"
    prediction_log.append_predictions([_pred("10/10/2026", hs=80)], path=log_path)
    # A later run after a failed sync: the played game is still "upcoming".
    stale = [_pred("10/10/2026", hs=99)]
    monkeypatch.setattr(
        build,
        "append_predictions",
        lambda preds, overwrite=True: prediction_log.append_predictions(
            preds, path=log_path, overwrite=overwrite
        ),
    )
    today = D("2026-10-12")
    is_past = [pd.to_datetime(p.date, dayfirst=True) < today for p in stale]
    build.append_predictions([p for p, past in zip(stale, is_past, strict=True) if not past])
    build.append_predictions([p for p, past in zip(stale, is_past, strict=True) if past], False)
    assert prediction_log.load_log(log_path)["predicted_home_score"].tolist() == [80]


def test_17_a_moved_game_logged_twice_is_graded_once(tmp_path):
    log_path, games = tmp_path / "log.csv", tmp_path / "games.csv"
    prediction_log.append_predictions(
        [_pred("17/10/2026"), _pred("19/10/2026")], path=log_path
    )  # logged for 17/10, moved to 19/10 and logged again
    games.write_text(
        "game_date,home_team,away_team,home_score,away_score\n19/10/2026,PAOK,AEK,85,80\n",
        encoding="utf-8",
    )
    view = prediction_log.build_accuracy_view(log_path, games)
    assert view["fixture_date"].tolist() == ["19/10/2026"]
    assert view["winner_correct"].tolist() == [True]


def test_18_19_sync_summary_names_unmapped_teams_and_the_real_latest_date():
    result = SyncResult(
        new_result_rows=[{cfg.COL_DATE: "31/10/2026"}, {cfg.COL_DATE: "01/11/2026"}],
        unmapped_team_names={"Kavala"},
    )
    line = result.summary_line()
    assert "most recent 01/11/2026" in line
    assert "1 unmapped team name(s): Kavala" in line


def test_20_a_named_player_without_a_tier_gets_the_default(tmp_path):
    path = tmp_path / "rosters.csv"
    path.write_text("team,player,tier,note\nPAOK,Someone,,\n", encoding="utf-8")
    assert predict.load_rosters(path)["tier"].tolist() == [cfg.DEFAULT_PLAYER_TIER]


def test_21_blank_start_date_applies_and_unknown_teams_are_reported(tmp_path, monkeypatch):
    adj = tmp_path / "adjustments.csv"
    adj.write_text(
        "team,effective_date,expires_date,margin_adjustment,note\n"
        "PAOK,,,-2,coach\nPaok,01/10/2026,,-3,typo\n",
        encoding="utf-8",
    )
    frame = predict.load_adjustments(adj)
    shift, notes = predict._team_adjustment_on(D("2026-12-05"), "PAOK", frame)
    assert shift == -2 and notes
    history = pd.DataFrame({cfg.COL_HOME: ["PAOK"], cfg.COL_AWAY: ["AEK"]})
    monkeypatch.setattr(predict, "load_adjustments", lambda path=adj: frame)
    monkeypatch.setattr(predict, "load_absences", lambda path=None: pd.DataFrame())
    problems = predict.override_problems(history)
    assert len(problems) == 1 and "'Paok'" in problems[0]


def test_23_25_only_skipped_pulls_and_syncs_count_as_failures():
    assert build.failed(["Pull: skipped — offline"])
    assert build.failed(["Sync: skipped — API rejected the key"])
    assert not build.failed(["Sync: 3 new result(s); 1 tied game(s) skipped (retry next sync)"])
    assert not build.failed(["Pull: up to date with GitHub."])


def test_26_an_unresolved_overtime_game_stays_on_file():
    raw = [RawGame("2026-11-22", "20:00", "Panathinaikos", "Olympiacos", 80, 80, "x")]
    mapping = {"Panathinaikos": "Panathinaikos", "Olympiacos": "Olympiacos"}
    later = {
        "fixture_date": "05/12/2026",
        "fixture_time": "17:00",
        "matchday": "",
        "home_team": "PAOK",
        "away_team": "AEK",
    }
    rows = _keep_unresolved_ties(raw, ["2026-11-22 Panathinaikos - Olympiacos"], [later], mapping)
    assert [(r["fixture_date"], r["home_team"]) for r in rows] == [
        ("22/11/2026", "Panathinaikos"),
        ("05/12/2026", "PAOK"),
    ]


def test_28_with_no_fixture_known_the_check_runs_every_other_day():
    days = [D("2027-04-20") + pd.Timedelta(days=i) for i in range(6)]  # Tue-Sun, no Monday
    reasons = [build.sync_due(d, [], []) for d in days]
    assert sum(r == "no fixture known for the coming week" for r in reasons) == 3
    # A known fixture next week: back to the normal schedule.
    assert build.sync_due(D("2026-10-14"), [D("2026-10-17")], []) is None


# ---------------------------------------------------------------- 31-35


def _games_csv(path, rows):
    path.write_text(
        "game_date,home_team,away_team,home_score,away_score\n"
        + "".join(f"{d},{h},{a},{hs},{as_}\n" for d, h, a, hs, as_ in rows),
        encoding="utf-8",
    )


def test_31_a_game_postponed_by_weeks_is_graded_and_shown_once(tmp_path):
    log_path, games = tmp_path / "log.csv", tmp_path / "games.csv"
    prediction_log.append_predictions([_pred("17/10/2026")], path=log_path)
    _games_csv(games, [("04/11/2026", "PAOK", "AEK", 85, 80)])
    view = prediction_log.build_accuracy_view(log_path, games)
    assert view["winner_correct"].tolist() == [True]  # no «εκκρεμεί» for ever
    # Re-logged under the new date before it was played: one pending row, not two.
    prediction_log.append_predictions([_pred("04/11/2026")], path=log_path)
    _games_csv(games, [("01/10/2026", "AEK", "PAOK", 70, 60)])
    view = prediction_log.build_accuracy_view(log_path, games)
    assert view["fixture_date"].tolist() == ["04/11/2026"]


def _season_history(rows):
    frame = pd.DataFrame(
        rows,
        columns=[cfg.COL_DATE, cfg.COL_HOME, cfg.COL_AWAY, cfg.COL_HOME_SCORE, cfg.COL_AWAY_SCORE],
    )
    frame[cfg.COL_DATE] = pd.to_datetime(frame[cfg.COL_DATE])
    frame["_season"] = 2026
    return frame


def test_32_33_standings_skip_playoffs_and_break_ties_head_to_head():
    from src.web.data import _standings

    # Three teams, double round-robin = 6 games. A and B both 2-2; B beat A twice
    # but A has the better overall point difference.
    regular = [
        ("2026-10-01", "A", "C", 120, 60),
        ("2026-10-02", "B", "A", 80, 79),
        ("2026-10-03", "C", "B", 70, 60),
        ("2026-10-04", "A", "B", 79, 80),
        ("2026-10-05", "C", "A", 50, 90),
        ("2026-10-06", "B", "C", 75, 70),
    ]
    playoff = [("2027-05-01", "A", "B", 100, 50)]
    table = _standings(_season_history(regular + playoff), 2026, {})
    assert [r["team"] for r in table] == ["B", "A", "C"]
    assert {r["team"]: r["gp"] for r in table} == {"A": 4, "B": 4, "C": 4}


def test_34_a_game_counts_as_started_only_from_tip_off():
    now = D("2026-12-05 16:30")
    assert build.has_started("05/12/2026", "16:00", now)
    assert not build.has_started("05/12/2026", "17:30", now)
    assert not build.has_started("05/12/2026", "", now)  # game day, time unknown
    assert build.has_started("04/12/2026", "", now)


def test_35_a_pull_that_changes_src_triggers_a_fresh_build(monkeypatch):
    from types import SimpleNamespace

    monkeypatch.setattr(build, "_head", lambda: "after")
    monkeypatch.setattr(
        build, "_git", lambda *a: SimpleNamespace(returncode=0, stdout="src/web/data.py\n")
    )
    monkeypatch.setitem(build._code_marker, "stale", False)
    assert build._code_changed("before")
    monkeypatch.setitem(build._code_marker, "stale", False)
    assert not build._code_changed("after")  # nothing pulled


def test_an_unchanged_prediction_keeps_its_original_timestamp(tmp_path):
    log_path = tmp_path / "log.csv"
    prediction_log.append_predictions([_pred("05/12/2026")], path=log_path)
    first = prediction_log.load_log(log_path)["prediction_made_at"].tolist()
    log_path.write_text(
        log_path.read_text(encoding="utf-8").replace(first[0], "2026-11-23 03:00:59"),
        encoding="utf-8",
    )
    prediction_log.append_predictions([_pred("05/12/2026")], path=log_path)  # same numbers
    assert prediction_log.load_log(log_path)["prediction_made_at"].tolist() == [
        "2026-11-23 03:00:59"
    ]
    prediction_log.append_predictions([_pred("05/12/2026", hs=90)], path=log_path)  # changed
    assert prediction_log.load_log(log_path)["predicted_home_score"].tolist() == [90]


def test_31_a_playoff_series_never_borrows_another_games_prediction():
    from src.web.data import _games

    history = _season_history(
        [
            ("2026-05-24", "AEK", "Olympiacos", 70, 80),  # game 1, logged
            ("2026-05-30", "AEK", "Olympiacos", 75, 85),  # game 3, not logged
        ]
    )
    log = [
        {
            "d": "2026-05-24",
            "home": "AEK",
            "away": "Olympiacos",
            "phs": 70,
            "pas": 81,
            "p": 0.3,
            "w": "Olympiacos",
            "v": "t",
            "retro": False,
        }
    ]
    games = {g["d"]: g["pick"] for g in _games(history, log, None)}
    assert games["2026-05-24"]["phs"] == 70
    assert games["2026-05-30"] is None


def test_31_a_postponed_logged_game_keeps_its_prediction_on_the_page():
    from src.web.data import _games

    history = _season_history([("2026-11-04", "PAOK", "AEK", 85, 80)])
    log = [
        {
            "d": "2026-10-17",
            "home": "PAOK",
            "away": "AEK",
            "phs": 82,
            "pas": 75,
            "p": 0.7,
            "w": "PAOK",
            "v": "t",
            "retro": False,
        }
    ]
    assert _games(history, log, None)[0]["pick"]["phs"] == 82
