# EGID Governance

Client accounts, company members, shared access and the governance log.

## Records

`EGID Client Onboarding`, `EGID Client Company`, `EGID Company Member`, `EGID Shared Access`, `EGID Governance Log`, `EGID Log Seal`.

## Rules

- `governance.py` records every change on the governed records. The log cannot be edited or deleted, and `log_seal.py` seals it daily.
- `security.py` refuses accounts that combine conflicting duties.

## Tests

`test_governance.py`, `test_shared_access.py`, `test_company_members.py`, `test_egid_client_onboarding.py`, `test_egid_security_controls.py`
