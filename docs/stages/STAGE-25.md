# Stage 25: a role is a request

**Date:** 1 January 2027 (UTC). **State:** IMPLEMENTED, tested by ourselves. No independent check. Merged as `775560b74ede7f520ef434c7cbd9a23d5afb0d57` (PR #174). Not ready for production.
**Base:** `74db67d0bb51fecfb9c3fa5395dbc98cacc20184`. **Stage 8:** `OPEN`. **`production_ready`:** `false`.

| Part | What it does | Where it is tested |
|---|---|---|
| 1. [Sensitive roles](../security/ROLE_GRANTS.md) | A role that an administrator of accounts gives works only after the owner approved it for this account | `test_role_grants`, `role_grant_acceptance` |
| 2. Lists | Whoever holds `System Manager` takes no list of clients, assets, projects, service requests or brokerage out as a file | `test_export_rights`, `export_acceptance` (`lists`) |
| 3. The dates of the owner's suite | follow the day of the run, so that it also runs in a new year | `owner_identity_acceptance` |

Part 2 is about files. Reading these records on the screen or over the interface, record by record, is not stopped by it.

## Before and after

Parts 1 and 2 have tests that fail on the version before this one and pass now. Each of the two places that ask for an approval was also taken out alone: the other one still refuses.

## Tests that changed

No check was taken out. The rule is stricter, so people in older scenes need an approval, which `owners.approved` writes.

- `asset_approval`, `browser_setup`, `test_report_mail`, `test_owner_recovery`, `test_finance_readers`, `test_stage6_p1_atomicity`, `tenant_acceptance`, `rights_acceptance`, `other_name_acceptance`: the synthetic staff is approved.
- `tenant_acceptance`: a program with a key is approved with that key.
- `deal_attack_acceptance`: two checks more. A broker whom nobody approved writes no mandate, also not under the name of another. The older attacks then go on as if the owner had been deceived.
- `test_finance_readers`: the first person of a new site has `System Manager` as the only sensitive role. Before, the test asked for a role of ERPNext as well. **Stricter.**
- `site_code_acceptance`: an administrator who gives the own account a role is refused. Before, this was allowed and led to nothing. A second administrator gives it, the owner approves it, and the older check goes on. **Stricter.**
- `test_guards_in_place`, `test_replaced_functions`: more rows, for the places and functions that are new.
- `test_owner_recovery`: the stand-in for storing passes on what Frappe says when it ends a session. The check is the same.
- `owner_role_acceptance`: who could sign for a recovery is counted among the approved administrators, not among all who hold the role. **Stricter.**
- `test_governance`: two places more that sign and unsign an approval, with their reason.

**Update:** `bench migrate` adds one kind of record. Administrators of accounts who exist go on, all other sensitive roles wait for the owner, and the names are printed. Read [the page](../security/ROLE_GRANTS.md#the-update-and-a-new-site) before the update.

## Not tested

- A real mail server, a second server, Datadog: as in [stage 24](STAGE-24.md#not-tested).
