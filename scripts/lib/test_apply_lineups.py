"""Tests for scripts/lib/apply_lineups.py — freeze vs fallback."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from lib.apply_lineups import apply_lineup_window, reconciled_bench
import lineups as lineups_cli

SIMPLE_SCORING = {"pass_yd": 0.04, "pass_td": 4, "rush_yd": 0.1, "rec": 0.5, "rec_yd": 0.1}

GAMES = [
    {"date": "2026-09-10", "home": "KC", "away": "LAC", "status": "pre_game", "week": 1},
    {"date": "2026-09-13", "home": "CHI", "away": "DET", "status": "pre_game", "week": 1},
]


def _players():
    return {
        "kelce": {"name": "Kelce", "pos": "TE", "team": "KC"},
        "otherte": {"name": "Other", "pos": "TE", "team": "CHI"},
        "qb": {"name": "QB", "pos": "QB", "team": "CHI"},
        "rb1": {"name": "RB1", "pos": "RB", "team": "CHI"},
        "rb2": {"name": "RB2", "pos": "RB", "team": "CHI"},
        "wr1": {"name": "WR1", "pos": "WR", "team": "CHI"},
        "wr2": {"name": "WR2", "pos": "WR", "team": "CHI"},
        "flex": {"name": "FLEX", "pos": "WR", "team": "CHI"},
        "k": {"name": "K", "pos": "K", "team": "CHI"},
        "dst": {"name": "DEF", "pos": "DEF", "team": "CHI"},
    }


def _starters(te="kelce"):
    return {
        "QB": "qb", "RB1": "rb1", "RB2": "rb2",
        "WR1": "wr1", "WR2": "wr2", "TE": te,
        "FLEX": "flex", "K": "k", "DEF": "dst",
    }


def _roster():
    return {
        "team": "t", "faab_remaining": 100,
        "starters": _starters(),
        "bench": ["otherte"], "ir": [],
    }


def test_illegal_lineup_falls_back_but_keeps_frozen_thursday_te():
    players = _players()
    roster = _roster()
    projections = {pid: {} for pid in players}
    legal = {"starters": _starters(), "justification": "lock TNF"}
    early = apply_lineup_window(
        {"t": roster}, players, projections, SIMPLE_SCORING,
        {"t": legal}, "early", GAMES, existing_lineups={},
    )
    assert early["lineups"]["t"]["locked_slots"]["TE"]["player_id"] == "kelce"
    # Illegal: TE and FLEX both kelce. Fallback must keep frozen Kelce.
    illegal = {
        "starters": {**_starters(), "FLEX": "kelce"},
        "justification": "oops",
    }
    main = apply_lineup_window(
        early["rosters"], players, projections, SIMPLE_SCORING,
        {"t": illegal}, "main", GAMES, existing_lineups=early["lineups"],
    )
    assert main["lineups"]["t"]["fallback"] is True
    assert main["lineups"]["t"]["starters"]["TE"] == "kelce"
    assert main["lineups"]["t"]["starters"]["FLEX"] != "kelce"


def test_cut_kicker_plays_the_slot_empty_instead_of_crashing():
    # Week 6: a team's only K was released and dropped out of the pool, so
    # no legal fallback can fill K. The slot plays empty; the run goes on.
    players = _players()
    del players["k"]
    projections = {pid: {} for pid in players}
    out = apply_lineup_window(
        {"t": _roster()}, players, projections, SIMPLE_SCORING,
        {"t": {"starters": _starters(), "justification": "dance with who brung us"}},
        "main", GAMES, existing_lineups={},
    )
    assert out["lineups"]["t"]["fallback"] is True
    assert out["lineups"]["t"]["starters"]["K"] is None
    errs = out["report"]["teams"][0]["validation_errors"]
    assert any("slot K is empty" in e and "plays empty" in e for e in errs)


def test_still_illegal_fallback_for_another_reason_still_raises(monkeypatch):
    import lib.apply_lineups as al
    monkeypatch.setattr(al, "validate_lineup", lambda r, p: (False, ["slot QB: bad"]))
    players = _players()
    with pytest.raises(ValueError, match="still illegal"):
        apply_lineup_window(
            {"t": _roster()}, players, {}, SIMPLE_SCORING,
            {"t": {"starters": _starters()}}, "main", GAMES, existing_lineups={},
        )


def test_skipped_early_window_still_freezes_a_kicked_game():
    # Week 6: no early run, then main ran with a game already under way.
    # The standing roster starter in that game must stay put.
    players = _players()
    kicked = [dict(GAMES[0], status="in_game"), GAMES[1]]
    swap = {"starters": _starters(te="otherte"), "justification": "late news"}
    out = apply_lineup_window(
        {"t": _roster()}, players, {pid: {} for pid in players}, SIMPLE_SCORING,
        {"t": swap}, "main", kicked, existing_lineups={},
    )
    assert out["lineups"]["t"]["starters"]["TE"] == "kelce"
    assert out["report"]["teams"][0]["freeze_violations"]


def test_legal_frozen_swap_is_not_fallback():
    players = _players()
    roster = _roster()
    projections = {pid: {} for pid in players}
    early = apply_lineup_window(
        {"t": roster}, players, projections, SIMPLE_SCORING,
        {"t": {"starters": _starters(), "justification": "early"}},
        "early", GAMES, existing_lineups={},
    )
    swapped = {
        "starters": _starters(te="otherte"),
        "justification": "bench the locked TE",
    }
    main = apply_lineup_window(
        early["rosters"], players, projections, SIMPLE_SCORING,
        {"t": swapped}, "main", GAMES, existing_lineups=early["lineups"],
    )
    report = main["report"]["teams"][0]
    assert report["freeze_violations"]
    assert report["fallback"] is False
    assert main["lineups"]["t"]["starters"]["TE"] == "kelce"


def test_lineups_cli_help():
    with pytest.raises(SystemExit) as exc:
        lineups_cli.main(["--help"])
    assert exc.value.code == 0


def test_lineups_cli_dry_run(tmp_path: Path):
    root = tmp_path
    week = root / "state" / "weeks" / "2026-w01"
    week.mkdir(parents=True)
    (root / "config").mkdir()
    (root / "config" / "scoring.json").write_text(json.dumps(SIMPLE_SCORING))
    (root / "teams" / "t").mkdir(parents=True)
    (root / "teams" / "t" / "roster.json").write_text(json.dumps(_roster()))
    (root / "state" / "players.json").write_text(json.dumps(_players()))
    (week / "projections.json").write_text(json.dumps({}))
    (week / "nfl-games.json").write_text(json.dumps(GAMES))
    decisions = {"t": {"starters": _starters(), "justification": "ok"}}
    dec_path = week / "canned.json"
    dec_path.write_text(json.dumps(decisions))
    rc = lineups_cli.main([
        "--root", str(root), "--week", "1", "--window", "early",
        "--decisions", str(dec_path), "--dry-run",
    ])
    assert rc == 0
    assert not (week / "lineups.json").exists()
    assert (week / "lineups-early-report.json").exists()


# --- bench reconciliation -------------------------------------------------
#
# `week 01: apply lineups-main` wrote starters and left bench alone, so five of
# twelve rosters ended up holding a promoted player twice and a demoted player
# not at all. These pin the invariant that actually matters: a lineup change
# moves players between starters and bench, it never creates or destroys one.

def test_promoted_player_leaves_the_bench():
    """The bug: starting a bench player left him on the bench as a duplicate."""
    roster = _roster()                      # TE kelce starting, otherte benched
    new_starters = _starters(te="otherte")
    bench = reconciled_bench(roster, new_starters)
    assert "otherte" not in bench           # promoted, so no longer benched
    assert bench.count("otherte") == 0


def test_demoted_starter_lands_on_the_bench_not_in_the_bin():
    """The costly half: a benched starter used to vanish off the roster."""
    roster = _roster()
    new_starters = _starters(te="otherte")
    bench = reconciled_bench(roster, new_starters)
    assert "kelce" in bench                 # demoted, not destroyed


def test_a_lineup_change_conserves_the_rostered_set():
    roster = _roster()
    before = set(roster["starters"].values()) | set(roster["bench"])
    new_starters = _starters(te="otherte")
    after = set(new_starters.values()) | set(reconciled_bench(roster, new_starters))
    assert before == after


def test_no_op_lineup_leaves_the_bench_untouched():
    roster = _roster()
    assert reconciled_bench(roster, _starters()) == roster["bench"]


def test_reconciled_bench_never_duplicates():
    roster = _roster()
    bench = reconciled_bench(roster, _starters(te="otherte"))
    assert len(bench) == len(set(bench))


def test_apply_window_writes_a_bench_that_matches_its_starters(tmp_path):
    """End to end: the roster apply_lineup_window hands back must validate."""
    roster = _roster()
    out = apply_lineup_window(
        {"t": roster}, _players(), {}, SIMPLE_SCORING,
        {"t": {"starters": _starters(te="otherte"), "justification": "x"}},
        "main", GAMES, existing_lineups={},
    )
    new = out["rosters"]["t"]
    overlap = set(new["starters"].values()) & set(new["bench"])
    assert not overlap, f"player in two places at once: {overlap}"
    assert (set(roster["starters"].values()) | set(roster["bench"])) == (
        set(new["starters"].values()) | set(new["bench"])
    )


def test_frozen_out_starter_with_healthy_bench_does_not_crash_fallback():
    """Week 12: a locked (kicked) Out starter must not make fallback raise."""
    players = _players()
    players["kelce"]["injury"] = "Out"
    players["kelce"]["status"] = "Out"
    roster = _roster()  # bench has a healthy TE (otherte)
    projections = {pid: {} for pid in players}
    games = [dict(GAMES[0], status="complete"), GAMES[1]]
    bad = {"starters": {**_starters(), "QB": None}, "justification": "oops"}
    out = apply_lineup_window(
        {"t": roster}, players, projections, SIMPLE_SCORING,
        {"t": bad}, "main", games, existing_lineups={},
    )
    assert out["lineups"]["t"]["starters"]["TE"] == "kelce"
    legal = {"starters": _starters(), "justification": "ride it"}
    out = apply_lineup_window(
        {"t": roster}, players, projections, SIMPLE_SCORING,
        {"t": legal}, "main", games, existing_lineups={},
    )
    assert out["lineups"]["t"]["fallback"] is False
