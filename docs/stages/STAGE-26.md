# Stage 26: notes of the review of stage 25

**Date:** 1 January 2027 (UTC). **State:** IMPLEMENTED, tested by ourselves. No independent check. Merged as `3ab1cfd9ca1ca990472f00011e0e64b33301d26e` (PR #175). Not ready for production.
**Base:** `775560b74ede7f520ef434c7cbd9a23d5afb0d57`. **Stage 8:** `OPEN`. **`production_ready`:** `false`.

| Note | What it does now | Where it is tested |
|---|---|---|
| 1. Printed files | The rule of stage 25 about lists also holds for files that are made by printing, at once and in the background. One record is printed as before | `test_export_rights`, `export_acceptance` (`printed`) |
| 2. The own password in the form | No change of the rule. Without it, the test now fails at its own check. Before, the run broke | `role_grant_acceptance` (`kept`) |
| 3. The owner and the update | No change. A test shows that the update of stage 25 leaves the same owner | `test_role_grants` |
| 4. The second sign-in step | When somebody else takes it away with EGID's own button, the sensitive roles wait for the owner again, as with Frappe's button | `role_grant_acceptance` (`sign_in`) |
| 5. [The seal of an approval](../security/ROLE_GRANTS.md#what-ends-an-approval) | It holds everything about how a person signs in: also the name, the telephones, and the hours and places that are allowed | `test_role_grants` |
| 6. A change past every page | The daily look also ends the open sessions | `test_role_grants`, `role_grant_acceptance` (`sign_in`) |
| 6a. What could not be read | Since stage 27 there are three states: sound, ended, and not readable for now. In the third no role works, no approval and no session ends, and the holder cannot change the own sign-in until it can be read | `test_role_grants` |
| 7. Other files with many records | The rule also holds for the answer of a record as a file and for many files in one | `test_export_rights`, `export_acceptance` (`printed`) |

Found on the way: work in the background that prints records of several kinds ended with an error after it was done. It ends well now.

For everybody else printing is as before. An administrator of accounts still prints one record, tasks, reports about neither clients nor projects, and packs public pictures.

## Tests that changed

No check was taken out. `role_grant_acceptance`: one check signs in with whichever password stands. What it asks is the same. `test_replaced_functions`: rows for the new functions, and one test more. `test_role_grants`: the check of the daily look asks one thing more, whether the sessions end. **Stricter.**

**Update:** `bench migrate` seals the approvals that still hold anew, once. Any other approval waits for the owner. Read [the page](../security/ROLE_GRANTS.md#the-update-and-a-new-site) before the update.

## Not tested

- As in [stage 25](STAGE-25.md#not-tested).
