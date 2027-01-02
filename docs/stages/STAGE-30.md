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

## 2. No return by time (V16-02)

This replaces the words "or the return time that was registered" of [stage 29](STAGE-29.md).

| Item | What it does now |
|---|---|
| Sections and services | The registered time opens nothing. The owner opens, with a new reason, also a service of the catalog |
| Reminder | When the time comes, the owner gets one notice for each section or service that is still stopped. Another time gives another notice. An archived section gives none |
| Visitors | They read a return time only while it lies ahead |
| Clients | They are told that it works again when the owner opens it, not when the time comes |
| Dates of open work | They wait until the real opening. A period that the time ended before this stage keeps its end: the trail has a line with that moment |
| Update | No row changes its state. What is stopped with a time that has passed stays stopped, and the owner gets the notice within five minutes. It counts as stopped until it is opened |

**The public page, not changed.** A page that is already open in the browser hides the card of a closed section by itself when the shown time passes. The server refuses new work all the same, and the card is back after the page is loaded again. This waits for the work on the interface.

The mark "By the Registered Time" stays in the trail for older lines. No new line gets it.

## Tests that changed

| Test | Before | Now |
|---|---|---|
| `test_closing_the_whole_site_keeps_complaints_and_personal_data_requests` | the project manager closes the whole site | the project manager and the system manager are refused, the owner closes it |
| `test_a_closed_section_refuses_new_work_until_it_reopens` | open after the time | refused after the time, open after the owner |
| `test_a_registered_time_opens_by_itself_but_never_a_section_that_did_not_work` | the time opens a section | now `test_a_registered_time_never_opens_a_section` |
| `test_a_service_returns_at_its_registered_time` | the time opens a service | now `test_a_service_stays_stopped_after_its_registered_time` |
| `test_an_older_service_returns_at_the_time_that_the_owner_registers` | the time opens an older service | now `test_an_older_service_stays_stopped_after_the_time_that_the_owner_registers` |

No check was taken out. These show the opposite of before, because the rule is the opposite.

A reminder whose text holds a translated name was not recognised as sent and could come again. It is recognised now, for every reminder (`reminders.py`).
