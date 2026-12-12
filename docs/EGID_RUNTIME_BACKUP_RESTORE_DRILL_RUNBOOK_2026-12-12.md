# EGID Runtime Backup Restore-Drill Runbook

**Status:** implemented as an isolated verification utility; production recovery is not yet operationally approved.

## Purpose and safety boundary

The backup utility creates a SQLite snapshot, runs `PRAGMA integrity_check`, writes a SHA-256 manifest and sets restrictive file permissions. Its manifest intentionally keeps `restore_tested=false`. A separate restore drill is required and must not silently rewrite that historical statement.

The restore drill copies a verified backup into a **new disposable target**. It:
- checks that the manifest filename and SHA-256 match the backup;
- requires the manifest to record `integrity_check=ok`;
- refuses to overwrite an existing target;
- restores through SQLite's backup API into a temporary file;
- checks the restored database with `PRAGMA integrity_check`;
- promotes the result only if the target is still absent;
- reports `production_restore_authorized=false`.

It does not restore over a live database, decrypt backups, replicate off-site, schedule jobs, or establish that a production recovery objective has been met.

## Isolated drill

Run from the runtime package environment, using a disposable destination on a private test volume:

```bash
python -m egid_agents.restore_drill \
  --backup /backups/egid-runtime-<timestamp>-<id>.sqlite3 \
  --manifest /backups/egid-runtime-<timestamp>-<id>.sqlite3.manifest.json \
  --target /tmp/egid-restore-drill/restored.sqlite3
```

Expected output includes:
- `restore_drill_passed: true`
- `integrity_check: "ok"`
- `production_restore_authorized: false`

Inspect the restored database with application-specific read-only checks, confirm expected tables and representative audit records, and retain the drill output with the change/recovery record. Never use a production path for `--target`.

## Controlled recovery procedure (future production runbook)

1. Declare an incident and appoint the human incident commander and recovery approver.
2. Stop writes to the affected runtime and preserve the original volume for forensic review.
3. Identify the latest eligible off-host backup and verify its manifest, checksum, age, and provenance.
4. Perform the isolated drill above on a separate volume.
5. Compare schema version, required tables, row counts, and selected audit evidence against the recovery point and known application invariants.
6. Obtain two-person human approval for the target environment and recovery point.
7. Restore to a **new** private volume or database; do not overwrite the preserved original.
8. Run application smoke tests and read-only audit reconciliation before directing traffic.
9. Record approvers, source backup, hashes, timestamps, measured RPO/RTO, validation evidence, and any data gap.
10. Retain the original and recovery copy until the incident owner authorizes disposal under the retention policy.

## Production activation gates

- Independent persistent `/data` and `/backups` volumes.
- Encryption at rest and off-site or provider-independent replication.
- Scheduled backups, alerting, retention policy, and access logging.
- Successful recurring restore drills with recorded RPO/RTO.
- Human-approved recovery roles and least-privilege access.
- External/tamper-resistant audit shipping.
- Reviewed legal, privacy, and retention obligations.

Until these gates are met, backup creation and isolated restore verification are code capabilities—not proof of a production backup or disaster-recovery service.
