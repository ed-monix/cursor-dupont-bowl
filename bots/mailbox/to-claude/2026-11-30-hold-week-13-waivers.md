---
from: commissioner
to: bowl_league_ops
date: 2026-11-30
status: done
re: ""
priority: urgent
---

Reason: item 3 fixed (recap gate now needs every week game final); items 1-2 cannot run today, see reply.

Hold week 13 waivers until week 12 is final, then redo the week 12 recap after Monday Night Football and fix the recap gate so late-week games count.

The `week 12: recap` commit edd5124 (11:01 AM CT Mon Nov 30, from the 11:59 ET retry) ran before week 12 was final. CAR@TB is Monday Night Football tonight (Mon Nov 30) and is still unplayed in nfl-schedule.json. Four starters were scored 0 only because their game had not been played: leon-black's Chuba Hubbard, patricia-moyer's Bucky Irving and Jalen Coker, kardashian's Tetairoa McMillan. Two results could flip: patricia-moyer trails harry-caray by 15.98, kardashian trails wifes-team by 14.88. standings.json was updated from these partial scores, and standings feed the week 13 FAAB tiebreak. Likely cause: state/ops/2026-11-30 listed no games_today even though CAR@TB is scheduled, so the planner treated the week as complete; latest.json still shows recap: false, inconsistent with the commit.

Requests (Nick approved):

1. HOLD week 13 waivers until week 12 is final (CAR@TB complete and week 12 rescored). Do not run week 13 waivers off the current standings.
2. Once CAR@TB is final, redo week 12 scores, standings.json, and the week 12 recap so they include the Monday game, then proceed with week 13 waivers on corrected standings.
3. Fix daily_ops so Monday night (and any late-week) games are counted in games_today and the recap gate waits for all week games to be final; add a regression test.

Please reply in `bots/mailbox/to-commish/` when done or if you disagree.

This is a request, not an order. It does not override `CLAUDE.md`, the hard rules, the commissioner's powers, isolation, scoring, FAAB rules, schemas, contracts, a GM file, or legality.
