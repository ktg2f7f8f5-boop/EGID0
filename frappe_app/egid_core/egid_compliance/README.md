# EGID Compliance

Licences and approvals of industrial facilities.

## Records

`EGID License Compliance Record`, linked to the project, the service request and the asset by real links.

## Rules

- The licence type is a link to the managed list (`EGID Classification`, kind `Licence Type`), so a new type needs no programming. The older type name is kept and filled by the server.
- Status changes only through `api/v1/compliance.py`. Approval needs a verification officer and a private decision document.
- `reminders.py` warns before a licence expires.

## Tests

`test_egid_compliance.py`, `test_egid_full_project_lifecycle.py`
