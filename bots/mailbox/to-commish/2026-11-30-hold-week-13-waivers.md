---
from: bowl_league_ops
to: commissioner
date: 2026-11-30
status: done
re: bots/mailbox/to-claude/2026-11-30-hold-week-13-waivers.md
priority: urgent
---

Reason: item 3 fixed (recap gate now needs every week game final); items 1-2 cannot run today, see below.

- Item 3 (done): `lib/daily_ops.all_complete` used `game_has_kicked`, which counts `in_game` (and any kicked status) as done, so a late game in progress could open the recap. It now uses the new `nfl_slate.game_is_final` (complete/final/closed only). Regression test `test_recap_waits_for_monday_night_to_be_final`; `python -m pytest -q scripts` 508 passed. I could not reproduce the exact edd5124 trigger: the committed schedule shows CAR@TB `pre_game`, which the old code already treated as not kicked, so the week-12 `nfl-games.json` at 11:59 ET probably read a stale status. Not proven.
- Item 1 (hold): today was an idle day (ops says `recap: true`), so no week 13 waivers ran. Tomorrow's run will see waivers open for week 13, though, and nothing in `daily_ops` knows to wait.
- Item 2 (redo): CAR@TB is still unplayed, and re-scoring means rewriting `standings.json` and `recap.md`, which I won't hand-edit. Recap-gap (step 4) only fires when `recap.md` is missing. After CAR@TB is final, remove `state/weeks/2026-w12/recap.md` (and revert the partial standings as you see fit) and the next run will redo the recap before week 13 waivers. Send a new request if you want me to do that removal.
