# Stage 04: live connections while a part is really down

**Goal:** prove what happens to an open live connection when the web server or Redis stops, and never call it immediate.
**Date:** 27 December 2026 (UTC). **State:** TESTED. Not VERIFIED by anyone independent, not ACCEPTED_BY_OWNER.
**Base:** stage 03.

## Fault found, cause, repair

| Fault | Cause | Repair | Proof |
|---|---|---|---|
| With Redis frozen, no connection ever closed, also not one of a stopped account | the live-updates server waited for Redis without an end, and the 60 seconds were looked at only after an answer | the clock closes by itself, and the wait for Redis ends after 10 seconds | `egid-live-updates.test.mjs`, "hangs without a word": 3 cases fail on the code before; the outage test below |

The documents said until now that this case closes after 60 seconds. For a frozen Redis that was wrong.

## The outage test

Real containers. The web server's process is ended, and the Redis container is paused, so its line stays open and nothing answers. The account is stopped in the database during the outage.

| Case | Before | Now |
|---|---|---|
| Web server away for 15 s, then back: the stopped account | closed 0.5 s after it came back | the same |
| The same: another account | stays connected | the same |
| Web server stays away | all close after about a minute | the same |
| Redis frozen | **nothing closed in 90 s** | all close after about a minute |

**Also in this stage:** [what needs somebody outside](../EXTERNAL_DEPENDENCIES.md), so that it holds up nothing here.

**What stays:** 10 seconds into an outage a stopped account still got a live message. Closing is at once in the ordinary case, within seconds after a stop in the database, and after about a
minute when a part is down.
