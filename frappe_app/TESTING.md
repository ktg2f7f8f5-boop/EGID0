# EGID Core — runtime acceptance tests

Run these tests only on a disposable Frappe Bench site with MariaDB available and the generated app installed.

```bash
bench --site <disposable-site> run-tests --app egid_core
```

Before enabling the browser integration, verify all of the following manually or through an automated browser/API test suite:

- Guest requests can read only published, owner-verified properties and approved experts.
- Guest users cannot create service requests or read customer requests.
- Authenticated customers can create a request; its owner is the authenticated Frappe user, not a request parameter.
- A customer cannot read another customer's request by guessing its document name.
- Internal notes, private contacts, and audit records are not exposed by public methods.
- EGID roles can access only the records and actions permitted by their role.
- The API rejects invalid request types, empty subjects, and oversized details.
- Session cookies and CSRF protection work through the actual deployment origin.

No runtime test is considered passed until it runs against a real disposable Frappe site backed by MariaDB.
