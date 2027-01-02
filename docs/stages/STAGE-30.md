# Stage 30: the whole site, and no return by time

**Date:** 2 January 2027 (UTC). **State:** IMPLEMENTED, tested by ourselves. No independent check. In review, not merged. Not ready for production.
**Base:** `e63a0aa75219b8553cc2742295ad4a027ec6c7ad`. It holds stage 29. **Stage 8:** `OPEN`. **`production_ready`:** `false`.

## 1. The whole site belongs to the owner (V16-01)

The state, the archive mark and the return time of the row `Whole Site` change by the word of the owner alone. The server refuses everybody else in the form, in a direct save and over the interface, and each refusal is in the record of refused attempts. The whole site is never archived, also not by the owner. Tested in `test_section_states` and `test_control_center`.

A new section cannot take the name of one that exists, also not in other letters.

**What each role may do.** Only the lines about the whole site changed in this stage. Who stops a section is a decision that is still open (V16-13).

| Role | Whole site | A section | A service of the catalog, a listed service |
|---|---|---|---|
| Owner | stops, opens, sets the time | stops, opens, sets any time | stops, opens. In the catalog also any time |
| Project manager | nothing but its texts | stops with a reason, sets the time while it stops, moves it later, archives. Does not open, and sets no first or sooner time afterwards | the same. The catalog has the time, the list has none |
| System manager | nothing but its texts | as the project manager | as the project manager |
| Auditor | reads | reads | reads the catalog |
| Every other role | nothing | nothing | nothing. The consultant reads the catalog |

## Tests that changed

| Test | Before | Now |
|---|---|---|
| `test_closing_the_whole_site_keeps_complaints_and_personal_data_requests` | the project manager closes the whole site | the project manager and the system manager are refused, the owner closes it |

No check was taken out.
