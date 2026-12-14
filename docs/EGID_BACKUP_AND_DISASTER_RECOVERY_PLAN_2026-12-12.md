# EGID — Backup, Restore & Disaster Recovery Plan
**Version:** 1.0 · 12 December 2026 · Status: design and readiness policy; execution not yet proven

## 1. Current-state warning

No live production Frappe/MariaDB host, external backup destination, or successful production restore drill has been verified. This document defines the required target controls; it does not claim that backups are currently running. Do not enter real client data into the preview or unverified services.

## 2. Scope to protect

- Frappe/MariaDB database and site configuration (excluding recoverable secrets from the backup archive where possible).
- Private file attachments and evidence storage, with metadata and integrity checks.
- Agent-runtime SQLite audit database at `/data/egid0-agent-audit.sqlite3`.
- Approved application source, DocTypes, migrations, deployment configuration, and release manifests.
- Audit events, agreement versions/acceptance evidence, and operational configuration.
- Secret-manager configuration inventory (never export plaintext secrets into ordinary backups).

## 3. Provisional recovery objectives

| Service/data class | Target RPO | Target RTO | Notes |
|---|---:|---:|---|
| Core Frappe business database | ≤1 hour once point-in-time/WAL archiving is configured; otherwise ≤24 hours | ≤8 hours | Confirm actual MariaDB tooling and host support before committing SLA |
| Private evidence/files | ≤24 hours | ≤24 hours | Object versioning/replication required for stronger RPO |
| Agent audit SQLite | ≤24 hours | ≤8 hours | Consistent SQLite backup API or service quiesce; never naïvely copy a live DB file |
| Source code/config | Every accepted commit | ≤4 hours | Git remote plus protected branch and release artifact |
| Secrets | Provider-supported recovery/versioning | ≤8 hours | Recreate/rotate from secret manager; never restore plaintext from repo |

These are internal design targets, not customer SLAs. Validate them against infrastructure, cost, and business impact before production.

## 4. Backup schedule and retention proposal

- Database: automated daily full backup plus incremental/binlog or point-in-time recovery stream at a frequency supporting the approved RPO.
- Files: daily inventory/snapshot plus provider versioning; immutable/off-site copy where available.
- Agent SQLite: daily consistent online backup using SQLite backup API; preserve audit continuity and verify integrity.
- Configuration and release manifests: on every approved release.
- Retention proposal: 30 daily, 12 monthly, and 7 annual copies, subject to legal retention, privacy minimization, and storage-cost approval.
- Keep at least one encrypted copy in a separate account/project or failure domain from production.
- Use immutable/object-lock protection where supported and approved.

## 5. Security requirements

1. Encrypt in transit and at rest; use a managed key with restricted access and documented rotation.
2. Backup credentials are separate from application runtime credentials and cannot be used by ordinary agents.
3. Restrict restore privileges to named platform/security operators with MFA and approval.
4. Log backup creation, verification, access, deletion, and restore events.
5. Do not include plaintext API keys, passwords, signing keys, or unnecessary personal data.
6. Apply retention and legal holds consistently to primary data and backups; document the expiry/deletion process.
7. Alert on missing, late, corrupt, unexpectedly small, or inaccessible backups.
8. Backups are not considered valid until integrity verification succeeds.

## 6. Restore runbook

1. Declare incident and assign incident commander; record time, scope, and affected services.
2. Freeze destructive deployments and preserve available logs/evidence.
3. Select a clean recovery environment and a known-good backup point.
4. Verify backup checksum, manifest, encryption-key availability, and malware/security status.
5. Restore database to isolated staging; run DB integrity checks and application migrations only under approved procedure.
6. Restore files and verify counts, ownership, permissions, hashes, and links.
7. Restore agent audit DB consistently; verify SQLite integrity and latest audit event.
8. Run smoke tests: authentication, role boundaries, owner scoping, asset/inquiry reads, internal notes isolation, workflow transitions, files, and audit trail.
9. Obtain business owner and security approval before cutover.
10. Record actual RPO/RTO, missing data, decisions, and corrective actions; notify affected parties only under approved incident/legal policy.

## 7. Testing and ownership

- Daily: automated backup status and integrity signal.
- Monthly: sample restore of database and files to isolated environment.
- Quarterly: full disaster-recovery exercise covering database, files, secrets recovery, agent audit, access control, and measured RPO/RTO.
- After any major schema, storage, hosting, or encryption change: targeted restore rehearsal.
- Owners: Platform Operations executes; Security verifies access/integrity; Data Owner validates business records; management approves recovery and customer-impact decisions.

## 8. Exit criteria before production data

- Production infrastructure and backup destination provisioned.
- Automated schedule, encryption, access controls, alerting and retention configured.
- A successful restore drill with signed evidence and measured RPO/RTO.
- File and database recovery consistency demonstrated.
- Secret recovery/rotation tested without exposing credentials.
- Backup/restore runbook assigned to named on-call roles.
- Legal review of retention, deletion, privacy, and cross-border storage completed.


## Runtime SQLite snapshot implementation

The private agent runtime now includes `agent-runtime/src/egid_agents/backup.py`. It uses SQLite's online backup API, validates the snapshot with `PRAGMA integrity_check`, calculates SHA-256, writes an atomic JSON manifest, applies restrictive file permissions, and refuses a backup destination on the same filesystem as the live database unless an explicit development-only override is supplied. The container declares `/data` and `/backups` mount points; operators must attach separate private persistent volumes. The utility does not schedule backups, encrypt or replicate them off-site, delete old snapshots, or perform restore. Those remain hosting/operations controls. Every manifest sets `restore_tested=false` until a separate restore drill has been completed and recorded.
