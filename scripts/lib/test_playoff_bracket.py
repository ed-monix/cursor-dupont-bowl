"""Tests for playoff seeding, bracket resolution, and standings isolation."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from playoff_bracket import (  # noqa: E402
    UnresolvedPlayoffError,
    advancing_team,
    resolve_week,
    seed_slugs,
    seed_table,
    try_resolve_week,
    write_playoffs_json,
)
from score_week import fold_if_not_official  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def _standings_from_repo() -> dict:
    return json.loads((ROOT / "state" / "standings.json").read_text())


def _schedule_from_repo() -> dict:
    return json.loads((ROOT / "state" / "schedule.json").read_text())


def _fixture_standings() -> dict:
    """Minimal 12-team standings matching the 2026 week-14 PF tiebreaks."""
    teams = {
        "costanza": {"wins": 11, "losses": 3, "ties": 0, "points_for": 1226.04, "points_against": 0},
        "patricia-moyer": {"wins": 10, "losses": 4, "ties": 0, "points_for": 1651.38, "points_against": 0},
        "maura-higgins": {"wins": 10, "losses": 4, "ties": 0, "points_for": 1601.16, "points_against": 0},
        "leon-black": {"wins": 9, "losses": 5, "ties": 0, "points_for": 1516.96, "points_against": 0},
        "harry-caray": {"wins": 8, "losses": 6, "ties": 0, "points_for": 1421.68, "points_against": 0},
        "meyer-walsh": {"wins": 8, "losses": 6, "ties": 0, "points_for": 1394.80, "points_against": 0},
        "dumbledore": {"wins": 6, "losses": 8, "ties": 0, "points_for": 1360.46, "points_against": 0},
        "rinna": {"wins": 6, "losses": 8, "ties": 0, "points_for": 1230.96, "points_against": 0},
        "wifes-team": {"wins": 5, "losses": 9, "ties": 0, "points_for": 1090.52, "points_against": 0},
        "your-team": {"wins": 4, "losses": 10, "ties": 0, "points_for": 1214.44, "points_against": 0},
        "coach-taylor": {"wins": 4, "losses": 10, "ties": 0, "points_for": 1097.78, "points_against": 0},
        "kardashian": {"wins": 3, "losses": 11, "ties": 0, "points_for": 1279.60, "points_against": 0},
    }
    return {
        "season": 2026,
        "official_weeks": list(range(1, 15)),
        "teams": teams,
    }


PLAYOFF_SCHEDULE = {
    "regular_season": {},
    "playoffs": {
        "15": [["seed_3", "seed_6"], ["seed_4", "seed_5"]],
        "16": [["seed_1", "winner_15_2"], ["seed_2", "winner_15_1"]],
        "17": [["winner_16_1", "winner_16_2"]],
    },
}


def test_seeding_order_including_points_for_tiebreaks():
    seeds = seed_slugs(_fixture_standings())
    assert seeds == [
        "costanza",
        "patricia-moyer",
        "maura-higgins",
        "leon-black",
        "harry-caray",
        "meyer-walsh",
    ]
    table = seed_table(_fixture_standings())
    assert table[0]["seed"] == 1 and table[0]["slug"] == "costanza"
    assert table[1]["points_for"] == 1651.38
    assert table[2]["points_for"] == 1601.16
    assert table[4]["points_for"] == 1421.68
    assert table[5]["points_for"] == 1394.80


def test_repo_standings_match_expected_seeds():
    standings = _standings_from_repo()
    official = set(standings.get("official_weeks") or [])
    if not set(range(1, 15)).issubset(official):
        pytest.skip("regular season is not fully official in this checkout")
    assert seed_slugs(standings) == [
        "costanza",
        "patricia-moyer",
        "maura-higgins",
        "leon-black",
        "harry-caray",
        "meyer-walsh",
    ]


def test_week_15_resolution():
    pairs = resolve_week(PLAYOFF_SCHEDULE, _fixture_standings(), 15)
    assert pairs == [
        ["maura-higgins", "meyer-walsh"],
        ["leon-black", "harry-caray"],
    ]


def test_repo_week_15_pairings():
    schedule = _schedule_from_repo()
    standings = _standings_from_repo()
    official = set(standings.get("official_weeks") or [])
    if not set(range(1, 15)).issubset(official):
        pytest.skip("regular season is not fully official in this checkout")
    pairs = resolve_week(schedule, standings, 15)
    assert pairs == [
        ["maura-higgins", "meyer-walsh"],
        ["leon-black", "harry-caray"],
    ]


def test_week_16_winner_resolution_and_exact_tie_advances_higher_seed():
    standings = _fixture_standings()
    standings["official_weeks"] = list(range(1, 16))
    # Week 15 game 1: 3 vs 6, exact tie -> seed 3 (maura-higgins) advances.
    # Week 15 game 2: 4 vs 5, harry-caray wins outright.
    matchups_by_week = {
        15: [
            {
                "home": "maura-higgins",
                "away": "meyer-walsh",
                "home_score": 100.0,
                "away_score": 100.0,
                "winner": "tie",
            },
            {
                "home": "leon-black",
                "away": "harry-caray",
                "home_score": 90.0,
                "away_score": 110.0,
                "winner": "harry-caray",
            },
        ]
    }
    pairs = resolve_week(PLAYOFF_SCHEDULE, standings, 16, matchups_by_week)
    # winner_15_2 is harry-caray (game 2); winner_15_1 is maura-higgins (tie, higher seed)
    assert pairs == [
        ["costanza", "harry-caray"],
        ["patricia-moyer", "maura-higgins"],
    ]
    seeds = {row["slug"]: row["seed"] for row in seed_table(standings)}
    assert advancing_team(matchups_by_week[15][0], seeds) == "maura-higgins"


def test_unresolved_placeholder_raises():
    standings = _fixture_standings()
    with pytest.raises(UnresolvedPlayoffError, match="winner_15_"):
        resolve_week(PLAYOFF_SCHEDULE, standings, 16, {})
    assert try_resolve_week(PLAYOFF_SCHEDULE, standings, 16, {}) is None

    incomplete = _fixture_standings()
    incomplete["official_weeks"] = list(range(1, 14))
    with pytest.raises(UnresolvedPlayoffError, match="weeks 1-14"):
        resolve_week(PLAYOFF_SCHEDULE, incomplete, 15)


def test_playoff_week_does_not_change_regular_season_standings():
    standings = _fixture_standings()
    before = json.loads(json.dumps(standings["teams"]))
    matchups = [
        {
            "home": "maura-higgins",
            "away": "meyer-walsh",
            "home_score": 120.5,
            "away_score": 99.0,
            "winner": "maura-higgins",
        },
        {
            "home": "leon-black",
            "away": "harry-caray",
            "home_score": 101.0,
            "away_score": 101.0,
            "winner": "tie",
        },
    ]
    updated = fold_if_not_official(standings, matchups, week=15, season=2026)
    assert updated["teams"] == before
    assert 15 in updated["official_weeks"]
    # Idempotent: a second fold does not add a second copy of the week.
    again = fold_if_not_official(updated, matchups, week=15, season=2026)
    assert again["teams"] == before
    assert again["official_weeks"].count(15) == 1


def test_write_playoffs_json_is_idempotent(tmp_path):
    root = tmp_path
    (root / "state" / "weeks").mkdir(parents=True)
    (root / "state" / "schedule.json").write_text(json.dumps(PLAYOFF_SCHEDULE))
    (root / "state" / "standings.json").write_text(json.dumps(_fixture_standings()))
    first = write_playoffs_json(root, 2026)
    second = write_playoffs_json(root, 2026)
    assert first == second
    assert first["seed_slugs"][0] == "costanza"
    assert first["weeks"]["15"]["resolved"] == [
        ["maura-higgins", "meyer-walsh"],
        ["leon-black", "harry-caray"],
    ]
    assert first["weeks"]["16"]["resolved"] is None
    on_disk = json.loads((root / "state" / "playoffs.json").read_text())
    assert on_disk["seed_slugs"] == first["seed_slugs"]
