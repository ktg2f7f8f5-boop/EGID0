# Frappe test instructions

These tests require a disposable Frappe Bench site with the `egid_core` app installed and MariaDB available.

From the bench directory, run:

```bash
bench --site <disposable-site> run-tests --app egid_core
```

The initial contract tests cover:
- Industrial property cannot be published without EGID verification identity and timestamp.
- Non-positive industrial property area is rejected.
- A closed service request must have a closure summary.

No test result is claimed until this command is executed against a real Frappe site. Do not run these tests against production data.
