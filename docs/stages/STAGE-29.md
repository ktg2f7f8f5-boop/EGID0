# Stage 29: the states of sections and services

**Date:** 1 January 2027 (UTC). **State:** IMPLEMENTED, tested by ourselves. No independent check. In review, not merged. Not ready for production.
**Base:** `4f7d3f5177b6bca708a895e74a67336b679d6820`. It holds stage 28. **Stage 8:** `OPEN`. **`production_ready`:** `false`.

All items are tested in `test_section_states`.

| Item | What it does now |
|---|---|
| 1. Four states | Open, In Preparation, Coming Soon, Under Maintenance. Rows that exist keep their state |
| 2. New work | The server refuses it in a section that does not work, also for a record that does not come through its own step. `site_sections.py` names the section of every step that writes, and a test fails when a new step is not named |
| 3. Supply | A supply request follows the section Supply |
| 4. Rights of the client | A complaint and a personal data request are always accepted |
| 5. Open work | The team completes it, and the client sees it and writes about it. During maintenance reminders are silent, dates move by the time of the maintenance, and the client is told at its start and its end |
| 6. Services | Each older word has one of the four states; none was removed. A published service that stops stays published. `get_stopped_services` returns it with its state and text. A service in the list of the site follows the same rules, and a new one starts as coming soon until the owner opens it |
| 7. Stop and open | Owner, project manager or system manager stop at once, with a reason. The owner opens, or the return time that was registered |
| 8. New and archived | A section that is added starts in preparation. It is archived, never deleted, and comes back whole |
| 9. Texts | The general text of each state is edited in the control center |
| 10. Trail | `EGID Availability Change`: who, when, from which state to which, and why. Nobody edits or deletes it |

## Good to know

- A request names its section with `site_section`; a catalog service can name one too. A request without either follows its kind, as before.
- The stored date of a step is never rewritten. The waiting time is added when the date is read.
- Only maintenance moves dates. The other two states do not.
- A section or a service that did not work before this update gets its first line in the trail during the update. The owner opens it, like any other.
- A request names a listed service with `site_item`. The present page sends only its title, so the server knows it by its title too.
- A listed service that is coming soon takes no request, also not a special one. The choice for that is On Special Request.
- A step without a date is no longer counted as late.
- The pages were not changed. Until their design is approved, the card of a closed section keeps its present heading in every state.

## Tests that changed

No check was taken out. `test_guards_in_place` has one more line, for the rule on records that do not come through their own step. One new file.

**Update:** one new record type and new fields. No value was removed.
