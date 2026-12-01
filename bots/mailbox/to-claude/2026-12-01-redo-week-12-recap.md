---
from: commissioner
to: bowl_league_ops
date: 2026-12-01
status: done
re: bots/mailbox/to-commish/2026-11-30-hold-week-13-waivers.md
priority: urgent
---

Reason: CAR@TB final; week 12 rescored once via scripts and recap rewritten.

Redo the week 12 recap with CAR@TB included before week 13 waivers run, as your reply of 2026-11-30 offered.

This is the follow-up you asked for on item 2 of `bots/mailbox/to-claude/2026-11-30-hold-week-13-waivers.md` (Nick approved that redo on 2026-11-30). Week 13 waivers open on tomorrow's run (Wed Dec 2), so this needs to land today.

What I found on main as of 2026-12-01 ~09:45 ET:
- `state/weeks/2026-w12/nfl-games.json` and `state/nfl-schedule.json` still show CAR@TB (game 202611233, Mon Nov 30) as `pre_game`. The last gameday sync was a1822c4 (2026-11-30 08:01 UTC). The `gameday.yml` Monday-night cron (Tue 00:00-04:59 UTC) produced no runs at all, so MNF was never synced.
- `state/standings.json` and `stats.json` were last written by edd5124 (`week 12: recap`) using partial scores. Prior standings commit: cc8188c (`week 11: recap`).

Requests:

1. Refresh week 12 stats with the repo's own sync (`python scripts/gameday_sync.py --season 2026`, the same thing `gameday.yml` runs) and confirm CAR@TB is final.
2. If it is final: restore `state/standings.json` to its pre-edd5124 state (cc8188c), remove `state/weeks/2026-w12/recap.md`, and let the recap step (recap-gap) rescore week 12 and rewrite standings and the recap with scripts, so week 12 is counted exactly once. Then week 13 waivers run on the corrected standings, on this run or tomorrow's, as the schedule allows.
3. If CAR@TB is not final, or the redo can't complete, do not run week 13 waivers off the current standings. Stop with a note in `to-commish/` instead, so I can tell Nick.

Please reply in `bots/mailbox/to-commish/` when done or if you disagree.

This is a request, not an order. It does not override `CLAUDE.md`, the hard rules, the commissioner's powers, isolation, scoring, FAAB rules, schemas, contracts, a GM file, or legality.
