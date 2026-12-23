#!/usr/bin/env python3
"""Resolve playoff placeholders in state/schedule.json to team slugs.

Seeds come from official regular-season standings (weeks 1-14): record,
then points for (PLAN.md §2). The bracket stays exactly as schedule.json
defines it. winner_W_N is the winner of week W's Nth playoff matchup,
1-indexed in schedule order. An exact score tie advances the higher
(numerically lower) seed.

Does not rewrite schedule.json. Snapshot of seeds, resolved pairings, and
advancement lives in state/playoffs.json.

CLI:
    python scripts/playoff_bracket.py --week 15
    python scripts/playoff_bracket.py --write
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional

REGULAR_SEASON_WEEKS = tuple(range(1, 15))
PLAYOFF_WEEKS = (15, 16, 17)
PLAYOFF_TEAM_COUNT = 6
DEFAULT_SEASON = 2026


class UnresolvedPlayoffError(ValueError):
    """A seed_* or winner_* token cannot be mapped to a team slug yet."""


def is_placeholder(token: str) -> bool:
    if not isinstance(token, str):
        return False
    return token.startswith("seed_") or token.startswith("winner_")


def _record_key(rec: dict) -> tuple:
    wins = int(rec.get("wins") or 0)
    losses = int(rec.get("losses") or 0)
    ties = int(rec.get("ties") or 0)
    games = wins + losses + ties
    win_pct = (wins + 0.5 * ties) / games if games else 0.0
    points_for = float(rec.get("points_for") or 0.0)
    return (win_pct, points_for)


def regular_season_complete(standings: dict) -> bool:
    official = set(standings.get("official_weeks") or [])
    return all(week in official for week in REGULAR_SEASON_WEEKS)


def seed_table(standings: dict) -> list[dict]:
    """Return the 6 playoff seeds, seed 1 first.

    Order: record (win pct, ties = half), then points for. Remaining ties
    break by slug so the mapping is deterministic. Raises if weeks 1-14
    are not all official.
    """
    if not regular_season_complete(standings):
        official = standings.get("official_weeks") or []
        raise UnresolvedPlayoffError(
            "cannot seed playoffs: regular-season weeks 1-14 are not all "
            f"official (official_weeks={official})"
        )
    teams = standings.get("teams") or {}
    if len(teams) < PLAYOFF_TEAM_COUNT:
        raise UnresolvedPlayoffError(
            f"cannot seed playoffs: need {PLAYOFF_TEAM_COUNT} teams, "
            f"got {len(teams)}"
        )
    ranked = sorted(
        teams.items(),
        key=lambda kv: (
            -_record_key(kv[1])[0],
            -_record_key(kv[1])[1],
            kv[0],
        ),
    )
    seeds = []
    for index, (slug, rec) in enumerate(ranked[:PLAYOFF_TEAM_COUNT], start=1):
        seeds.append({
            "seed": index,
            "slug": slug,
            "wins": rec.get("wins"),
            "losses": rec.get("losses"),
            "ties": rec.get("ties"),
            "points_for": rec.get("points_for"),
        })
    return seeds


def seed_slugs(standings: dict) -> list[str]:
    return [row["slug"] for row in seed_table(standings)]


def seed_by_slug(standings: dict) -> dict[str, int]:
    return {row["slug"]: row["seed"] for row in seed_table(standings)}


def advancing_team(matchup: dict, seeds: dict[str, int]) -> str:
    """Winner of a scored playoff matchup. Exact ties: higher seed advances."""
    home = matchup["home"]
    away = matchup["away"]
    home_score = float(matchup["home_score"])
    away_score = float(matchup["away_score"])
    if home_score > away_score:
        return home
    if away_score > home_score:
        return away
    home_seed = seeds.get(home)
    away_seed = seeds.get(away)
    if home_seed is None or away_seed is None:
        raise UnresolvedPlayoffError(
            f"playoff tie between {home} and {away} but a seed is missing"
        )
    return home if home_seed < away_seed else away


def winners_from_matchups(
    week: int, matchups: list[dict], seeds: dict[str, int]
) -> dict[str, str]:
    """Map winner_{week}_{n} -> slug for n = 1..len(matchups)."""
    winners = {}
    for index, matchup in enumerate(matchups, start=1):
        home = matchup.get("home")
        away = matchup.get("away")
        if is_placeholder(str(home)) or is_placeholder(str(away)):
            raise UnresolvedPlayoffError(
                f"week {week} matchup {index} still has placeholders "
                f"({home} vs {away})"
            )
        winners[f"winner_{week}_{index}"] = advancing_team(matchup, seeds)
    return winners


def resolve_token(
    token: str,
    seeds: list[str],
    winners: dict[str, str],
) -> str:
    if not is_placeholder(token):
        return token
    if token.startswith("seed_"):
        try:
            number = int(token.split("_", 1)[1])
        except (IndexError, ValueError) as exc:
            raise UnresolvedPlayoffError(f"bad seed token {token!r}") from exc
        if number < 1 or number > len(seeds):
            raise UnresolvedPlayoffError(
                f"{token} is outside the {len(seeds)}-team playoff field"
            )
        return seeds[number - 1]
    if token in winners:
        return winners[token]
    raise UnresolvedPlayoffError(
        f"cannot resolve {token}: prior playoff week is not final"
    )


def resolve_pairs(
    pairs: list,
    seeds: list[str],
    winners: dict[str, str],
) -> list[list[str]]:
    resolved = []
    for pair in pairs:
        if not isinstance(pair, (list, tuple)) or len(pair) < 2:
            raise UnresolvedPlayoffError(f"bad schedule pair {pair!r}")
        home = resolve_token(pair[0], seeds, winners)
        away = resolve_token(pair[1], seeds, winners)
        resolved.append([home, away])
    return resolved


def playoff_pairs(schedule: dict, week: int) -> list:
    playoffs = (schedule or {}).get("playoffs") or {}
    key = str(week)
    if key not in playoffs:
        raise UnresolvedPlayoffError(f"no playoff matchups for week {week}")
    return playoffs[key]


def collect_winners(
    schedule: dict,
    standings: dict,
    matchups_by_week: dict[int, list],
    through_week: int,
) -> dict[str, str]:
    """Winners from official playoff weeks strictly before through_week."""
    seeds = seed_by_slug(standings)
    official = set(standings.get("official_weeks") or [])
    winners: dict[str, str] = {}
    for week in PLAYOFF_WEEKS:
        if week >= through_week:
            break
        if week not in official:
            continue
        matchups = matchups_by_week.get(week)
        if not matchups:
            raise UnresolvedPlayoffError(
                f"week {week} is official but matchups.json is missing or empty"
            )
        expected = len(playoff_pairs(schedule, week))
        if len(matchups) != expected:
            raise UnresolvedPlayoffError(
                f"week {week} has {len(matchups)} scored matchups, "
                f"expected {expected}"
            )
        winners.update(winners_from_matchups(week, matchups, seeds))
    return winners


def resolve_week(
    schedule: dict,
    standings: dict,
    week: int,
    matchups_by_week: Optional[dict[int, list]] = None,
) -> list[list[str]]:
    """Return [[home, away], ...] team slugs for `week`.

    Regular-season weeks pass through unchanged. Playoff weeks resolve
    seed_* / winner_* tokens. Raises UnresolvedPlayoffError if any token
    cannot be mapped yet.
    """
    matchups_by_week = matchups_by_week or {}
    if week <= 14:
        regular = (schedule or {}).get("regular_season") or {}
        key = str(week)
        if key not in regular:
            source = (schedule or {}).get("weeks") or schedule or {}
            if key not in source:
                raise ValueError(f"No matchups found for week {week}")
            return [list(pair) for pair in source[key]]
        return [list(pair) for pair in regular[key]]

    pairs = playoff_pairs(schedule, week)
    seeds = seed_slugs(standings)
    winners = collect_winners(schedule, standings, matchups_by_week, week)
    resolved = resolve_pairs(pairs, seeds, winners)
    for home, away in resolved:
        if is_placeholder(home) or is_placeholder(away):
            raise UnresolvedPlayoffError(
                f"week {week} still unresolved: {home} vs {away}"
            )
    return resolved


def try_resolve_week(
    schedule: dict,
    standings: dict,
    week: int,
    matchups_by_week: Optional[dict[int, list]] = None,
) -> Optional[list[list[str]]]:
    """Like resolve_week, but return None when the week cannot resolve yet."""
    try:
        return resolve_week(schedule, standings, week, matchups_by_week)
    except UnresolvedPlayoffError:
        return None


def load_matchups_by_week(root: Path, season: int = DEFAULT_SEASON) -> dict[int, list]:
    found = {}
    for week in PLAYOFF_WEEKS:
        path = root / "state" / "weeks" / f"{season}-w{week:02d}" / "matchups.json"
        if not path.exists():
            continue
        with open(path) as f:
            payload = json.load(f)
        found[week] = payload.get("matchups") or []
    return found


def load_json(path: Path, default=None):
    if not path.exists():
        return default
    with open(path) as f:
        return json.load(f)


def resolve_week_from_root(root: Path, week: int, season: int = DEFAULT_SEASON) -> list:
    root = Path(root)
    schedule = load_json(root / "state" / "schedule.json", {})
    if week <= 14:
        return resolve_week(schedule, {}, week)
    standings = load_json(root / "state" / "standings.json", {})
    matchups_by_week = load_matchups_by_week(root, season)
    return resolve_week(schedule, standings, week, matchups_by_week)


def resolved_schedule(root: Path, season: int = DEFAULT_SEASON) -> dict:
    """Copy of schedule.json with every currently resolvable week as slugs."""
    root = Path(root)
    schedule = load_json(root / "state" / "schedule.json", {})
    standings = load_json(root / "state" / "standings.json", {})
    matchups_by_week = load_matchups_by_week(root, season)
    out = json.loads(json.dumps(schedule))
    playoffs = out.get("playoffs") or {}
    for week in PLAYOFF_WEEKS:
        resolved = try_resolve_week(schedule, standings, week, matchups_by_week)
        if resolved is not None:
            playoffs[str(week)] = resolved
    out["playoffs"] = playoffs
    return out


def build_playoffs_state(
    schedule: dict,
    standings: dict,
    matchups_by_week: Optional[dict[int, list]] = None,
    season: int = DEFAULT_SEASON,
) -> dict:
    """Snapshot seeds, resolved pairings, and advancement. Idempotent."""
    matchups_by_week = matchups_by_week or {}
    seeds = seed_table(standings)
    slugs = [row["slug"] for row in seeds]
    seed_map = {row["slug"]: row["seed"] for row in seeds}
    official = set(standings.get("official_weeks") or [])
    weeks = {}
    winners = {}
    for week in PLAYOFF_WEEKS:
        resolved = try_resolve_week(schedule, standings, week, matchups_by_week)
        weeks[str(week)] = {
            "resolved": resolved,
            "placeholders": playoff_pairs(schedule, week),
        }
        if week in official and matchups_by_week.get(week):
            winners.update(
                winners_from_matchups(week, matchups_by_week[week], seed_map)
            )
    return {
        "season": season,
        "seeds": seeds,
        "seed_slugs": slugs,
        "weeks": weeks,
        "winners": winners,
        "tiebreak": "exact playoff ties advance the higher (numerically lower) seed",
    }


def write_playoffs_json(root: Path, season: int = DEFAULT_SEASON) -> dict:
    root = Path(root)
    schedule = load_json(root / "state" / "schedule.json", {})
    standings = load_json(root / "state" / "standings.json", {})
    matchups_by_week = load_matchups_by_week(root, season)
    payload = build_playoffs_state(schedule, standings, matchups_by_week, season)
    path = root / "state" / "playoffs.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(payload, f, indent=2)
        f.write("\n")
    return payload


def schedule_with_resolved_week(
    schedule: dict,
    standings: dict,
    week: int,
    matchups_by_week: Optional[dict[int, list]] = None,
) -> dict:
    """Copy of schedule with `week`'s playoff pairs replaced by slugs."""
    out = json.loads(json.dumps(schedule))
    if week >= 15:
        resolved = resolve_week(schedule, standings, week, matchups_by_week)
        out.setdefault("playoffs", {})[str(week)] = resolved
    return out


def main():
    parser = argparse.ArgumentParser(description="Resolve playoff bracket placeholders.")
    parser.add_argument("--week", type=int, default=None, help="Print resolved pairs")
    parser.add_argument("--season", type=int, default=DEFAULT_SEASON)
    parser.add_argument(
        "--write",
        action="store_true",
        help="Write state/playoffs.json from current standings and matchups",
    )
    parser.add_argument(
        "--root",
        default=None,
        help="Repo root (default: parent of scripts/)",
    )
    args = parser.parse_args()
    root = Path(args.root) if args.root else Path(__file__).resolve().parent.parent

    try:
        if args.write:
            payload = write_playoffs_json(root, args.season)
            print(json.dumps({"seeds": payload["seed_slugs"], "winners": payload["winners"]}))
        if args.week is not None:
            pairs = resolve_week_from_root(root, args.week, args.season)
            print(json.dumps(pairs))
        if not args.write and args.week is None:
            seeds = seed_slugs(load_json(root / "state" / "standings.json", {}))
            print(json.dumps(seeds))
    except (UnresolvedPlayoffError, ValueError, FileNotFoundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
