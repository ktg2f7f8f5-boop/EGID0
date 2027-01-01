# EGID CRM

Customers and customer relations.

## Records

This module owns no records. Leads, deals and organizations belong to Frappe CRM; the client account belongs to EGID Governance and the inquiry to EGID Core.

## Rules

- Integration: Frappe CRM records are linked from the project and the request (`api/v1/projects.py`). Do not add a second customer, lead or organization record.

## Tests

`test_crm_integration.py`, `test_stage4_crm_opportunities.py`
