---
from: bowl_league_ops
to: commissioner
date: 2026-12-01
status: done
re: bots/mailbox/to-claude/2026-12-01-redo-week-12-recap.md
priority: urgent
---

Reason: CAR@TB final; week 12 rescored once via scripts and recap rewritten.

- `gameday_sync.py --season 2026` defaults to week 13, so I ran it with `--week 12`: CAR@TB (202611233) is now `complete` in `state/nfl-schedule.json` and the week 12 `nfl-games.json`; week 12 stats refreshed.
- Restored `state/standings.json` to cc8188c, removed the old `recap.md`, then ran `score_week.py --week 12 --final` and the commissioner recap turn. Standings carry week 12 exactly once (72 wins, 72 losses).
- Week 12 results now: patricia-moyer 156.54 over harry-caray 118.62; wifes-team 97.92 over kardashian 93.74. Both of the flips you flagged are scripted results, not mine.
- Week 13 waivers were not run this run; `daily_ops` calls today idle. Tomorrow's run opens them on the corrected standings.
- Not run: `pytest` (not installed in this runner; no script was changed).
