# EGID0 CrewAI Multi-Model Review Runtime

Private server-side advisory runtime for EGID0. Gemini, Claude, Grok, and DeepSeek independently review bounded requests. The runtime writes only its internal task, lease, result and audit records; it has no business-system write tools. CrewAI coordinates; it does not vote away disagreement or authorize execution.

## Roles
- Gemini: repository and architecture analysis.
- Claude: code quality and architecture review.
- Grok: independent critical review and contradiction finding.
- DeepSeek: technical analysis and remediation proposals.
- CrewAI Flow: request validation and orchestration.
- Owner: approves, requests modification, or rejects each proposal.
- Codex: downstream implementation only after individually approved scope.
- ChatGPT: independent review of model reports and Codex diffs.

There is no majority vote or automatic consensus. No agent has write-capable GitHub, Frappe business-record, storage, financial, publishing, or deployment tools.

## GitHub discovery
`POST /v1/agent/reviews/github` performs read-only source discovery from the fixed repository `ktg2f7f8f5-boop/EGID0`. It defaults to `EGID-UNIFIED-FRAPPE-CORE` and accepts only that canonical branch or the current cleanup branch `chore/frappe-only-repository-cleanup`; it does not read `main` or the archived React/Supabase branch. It excludes environment files, credentials, keys, build output, dependencies, legacy `.tsx`/`.jsx`/`.sql` files and oversized files; it also skips content matching conservative secret patterns. Limits are 35 files, 12 KB per file, and 30,000 total context characters. The response lists included and skipped files. A GitHub fine-grained token must be supplied as `EGID_GITHUB_READ_TOKEN` with read-only Contents and Metadata access to EGID0 only.

## Telegram transport
The webhook endpoint is `POST /v1/channels/telegram/webhook`. It:
- validates Telegram's `X-Telegram-Bot-Api-Secret-Token` header;
- accepts private chats only;
- pairs exactly one admin account using the one-time `EGID_TELEGRAM_PAIRING_CODE`;
- stores the paired Telegram user ID in the private audit SQLite database;
- does not forward messages to model providers or execute tasks.

Set `EGID_TELEGRAM_BOT_TOKEN`, `EGID_TELEGRAM_WEBHOOK_SECRET`, and `EGID_TELEGRAM_PAIRING_CODE` in the server's private secret manager. Never put these values in GitHub, browser variables, or chat. Use a long random pairing code and remove the pairing-code setting after the first successful pairing. Configure the webhook only after deploying this API behind HTTPS:

```bash
curl -X POST "https://api.telegram.org/bot${EGID_TELEGRAM_BOT_TOKEN}/setWebhook" \
  -H "Content-Type: application/json" \
  -d '{"url":"https://YOUR-API-HOST/v1/channels/telegram/webhook","secret_token":"YOUR_EGID_TELEGRAM_WEBHOOK_SECRET","allowed_updates":["message"]}'
```

After deployment and webhook registration, send `/pair YOUR_ONE_TIME_PAIRING_CODE` to the bot from the intended admin account. The first successful pairing is permanent in the audit database; do not share the pairing code. The bot currently returns setup/status messages only. It is not yet connected to the executive task engine.

## Trusted proxy nonce storage and deployment topology

The signed Frappe identity replay guard stores consumed nonces in the runtime audit SQLite database. The database must therefore be on a persistent volume and shared by every API instance that can receive signed proxy requests. The current SQLite-backed deployment is supported as a **single active API instance** with persistent `/data` storage. Do not horizontally scale the API across replicas with independent local disks: each replica would have a separate nonce registry and could accept a replay sent to a different replica. Before enabling multiple API replicas, migrate nonce consumption to a shared transactional store with a unique nonce constraint and verify concurrent replay rejection across instances. Keep the audit database and its backups private; never expose the volume through a public static path.
## Setup
Python 3.11+ is required.

```bash
cd agent-runtime
python -m venv .venv
source .venv/bin/activate
pip install -e .
cp .env.example .env
uvicorn egid_agents.api:app --host 127.0.0.1 --port 8080
```

## Internal agent operations registry

The internal agent registry and lifecycle metadata API is available to the separate admin bearer credential:
- `GET /v1/ops/agents`: list the seeded internal agent roles and lifecycle states.
- `POST /v1/ops/agents/{agent_id}/lifecycle`: record a validated human lifecycle transition. Body fields: `status`, `reason`, and optional `evidence_ref`. Moving to `active` requires an evidence reference.
- `GET /v1/ops/agents/{agent_id}/history`: read lifecycle audit events.
- `GET /v1/ops/agents/supervision`: list the human supervision route for every registered agent.
- `GET /v1/ops/agents/{agent_id}/supervision`: read direct manager, backup manager and escalation authority.
- `POST /v1/ops/agents/{agent_id}/supervision`: assign or change the direct human manager. Body fields: `manager_id` (`human:<id>`), optional `backup_manager_id` (`human:<id>`), `scope`, and `reason`.
- `GET /v1/ops/agents/{agent_id}/supervision/history`: read append-only manager assignment history.

An unassigned agent defaults to escalation to the EGID owner and senior management, but that default is not a replacement for a direct manager. Transition to `active` is blocked until a direct human manager is assigned. Privileged writes require the admin bearer token plus a short-lived HMAC-signed human principal from the trusted Frappe server-side proxy. Configure EGID_TRUSTED_PROXY_SECRET in the runtime secret manager and the identical secret as egid_agent_proxy_secret in the private Frappe site's site_config.json. The proxy signs the Frappe session user, timestamp, HTTP method and route; the browser never receives either secret. Direct calls without a valid signed identity are rejected. Supervision audit events are protected from ordinary application-level UPDATE/DELETE operations, not claimed to be cryptographically tamper-proof.

These endpoints manage metadata only. They do not provision, start, stop, or delete worker processes and do not grant tools. All seeded agents start in Draft, have no direct customer-contact authority, and have no decision authority. Retired entries are archived logically and cannot be reactivated. Human actor attribution is accepted only from the HMAC-authenticated Frappe proxy. The runtime still requires a private persistent volume and external tamper-resistant audit shipping before production.

Run registry tests with:

```bash
python -m unittest discover -s tests -v
```

## API
- `GET /health`: provider readiness booleans only.
- `POST /v1/agent/reviews`: review a supplied sanitized context; requires `EGID_AGENT_API_TOKEN`.
- `POST /v1/agent/reviews/github`: read-only EGID0 discovery and four-provider review; requires `EGID_AGENT_API_TOKEN`.
- `GET /v1/agent/reviews/{review_id}/audit`: audit metadata; requires separate `EGID_AGENT_ADMIN_TOKEN`.
- `POST /v1/agent/reviews/{review_id}/decision`: records `approve`, `modify`, or `reject`; requires the admin token.

A recorded approval is not execution authorization. No endpoint merges code, changes GitHub, writes EGID business records, or triggers Codex.

## Provider secrets
Configure `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `XAI_API_KEY`, and `DEEPSEEK_API_KEY` in the host's server-side secret manager. Configure `EGID_AGENT_API_TOKEN`, `EGID_AGENT_ADMIN_TOKEN`, and `EGID_GITHUB_READ_TOKEN` separately. Never commit real values or expose them to browser variables. Verify provider model access in staging.

## Data and audit
Only source code needed for the review is sent to model providers. Never send customer personal data, bank details, private voice recordings, production credentials, or service-role keys. Secret-pattern filtering is defense-in-depth, not a guarantee; review provider retention and source-code handling terms before sending non-public code.

SQLite stores review ID, timestamp, report digest, status, and human decision/reason. It does not store prompts or full reports. Telegram pairing adds only the admin's numeric Telegram user ID and pairing timestamp. Mount a persistent private volume for audit continuity. Restrict and back up that volume.

Deploy privately behind a trusted backend/proxy. Add TLS, rate limits, request logging redaction, monitoring, and a persistent private audit volume before production.

## Remaining gates
1. Supply server-side credentials for all four model providers and test live calls.
2. Supply a fine-grained, read-only GitHub token scoped only to EGID0.
3. Test GitHub source discovery against the live repository and inspect included paths.
4. Test partial provider failure and dissent preservation.
5. Test separate API/admin authentication and audit persistence.
6. Review provider data-processing and retention terms.
7. Keep Codex execution separate; inspect its diff and tests before owner approval.
8. Deploy the Telegram webhook behind HTTPS, set secrets, and verify admin pairing.
9. Connect Telegram messages to the executive task engine only after authorization policies and approval gates are implemented.
10. Keep EGID1 untouched.


## Railway deployment preparation
The service is containerized for Railway. Configure the Railway service with:
- Repository: `ktg2f7f8f5-boop/EGID0`
- Branch: `EGID-UNIFIED-FRAPPE-CORE` after final deployment review; do not use the legacy bootstrap branch for the current runtime
- Root directory: `/agent-runtime`
- Config file: `railway.toml` (inside the root directory)
- Persistent volume: mount at `/data` (required while SQLite is used)
- Health check: `/health`

Set the following variables in Railway's private service Variables panel; do not add them to GitHub:
- `EGID_TELEGRAM_BOT_TOKEN`
- `EGID_TELEGRAM_WEBHOOK_SECRET`
- `EGID_TELEGRAM_PAIRING_CODE` (one-time pairing; remove after successful pairing)
- `EGID_AGENT_API_TOKEN` and `EGID_AGENT_ADMIN_TOKEN`
- `EGID_GITHUB_READ_TOKEN` (read-only, scoped to EGID0 only)
- Provider API keys only if and when the four-model review feature is enabled.

The container runs as a non-root user. The audit database is stored at `/data/egid0-agent-audit.sqlite3`; do not omit the persistent volume. Do not enable production traffic or configure a public Telegram webhook until secrets, HTTPS domain, volume persistence, and the admin pairing process have been reviewed and tested.

Railway account/project creation and deployment are intentionally not performed by this repository change. Hosting may have usage charges; review the account's plan and limits before creating resources.

## Agent resilience and replaceability

The binding design target for independent agent versions, staged replacement, failover, rollback, supervisor independence and failure-injection acceptance tests is documented in [EGID Agent Resilience, Replacement and Oversight Standard](../docs/EGID_AGENT_RESILIENCE_REPLACEMENT_AND_OVERSIGHT_2026-12-12.md). The registry remains metadata-only: lifecycle state changes do not directly start or stop workers. A separate colocated worker process now consumes only explicitly assigned tasks from the durable lease queue when EGID_WORKER_ENABLED=true.

## Reporting cadence (design baseline)

The proposed fixed reporting schedule and safeguards are defined in `policies/reporting-cadence.yaml`, with full metric, audience, privacy, integrity and activation requirements in [the reporting specification](../docs/EGID_DATA_INTELLIGENCE_MONITORING_AND_FIXED_REPORTING_2026-12-12.md). This file is not an active scheduler; source adapters, durable scheduling, report storage/versioning, role access and human review must be implemented and tested before live reporting.

## Cross-agent learning and task substitution

The curated team capability catalogue and admin-only task ledger are documented in [the team learning and substitution policy](../docs/EGID_AGENT_TEAM_LEARNING_AND_TASK_SUBSTITUTION_2026-12-12.md) and `policies/agent-capabilities.yaml`. The runtime exposes:
- `GET /v1/ops/agents/role-catalog`: team roles and reviewed capabilities.
- `GET /v1/ops/tasks/eligible-agents?task_type=...`: Active, capability-matched candidates.
- `POST /v1/ops/tasks`: create a durable task record.
- `POST /v1/ops/tasks/{task_id}/assign`: assignment or substitution restricted to the task's direct manager, backup manager, or configured owner principal. Operations administrators cannot reassign another manager's task.
- `POST /v1/ops/tasks/{task_id}/status`: record task progress/outcome.
- `GET /v1/ops/tasks` and `GET /v1/ops/tasks/{task_id}`: retrieve task history and attribution.

The assignment ledger remains the control plane. The colocated worker process now polls assigned tasks through a durable SQLite lease table, executes the bounded four-provider advisory review, records a result digest, and hands every output to the assigned human manager. This worker is not a general autonomous agent runtime: it does not invoke write tools, contact customers, publish, spend, or make business decisions. Only Active agents with a direct human manager and an exact capability match can be assigned. Every assignment and status update is timestamped in UTC and retains the actual actor. Task creation supports a caller-supplied `idempotency_key` (8-128 characters) so API retries do not create duplicate task records. No agent can self-grant skills or permissions.

### Task execution quality report

- `GET /v1/ops/reports/task-performance`: aggregate assignments, completed/failed outcomes, substitutions, completion rate, and measured processing duration by actual assigned agent.
- `GET /v1/ops/workers`: authenticated worker heartbeat, lease counts, retry settings, and process health.
- Optional `start_utc` and `end_utc` filter immutable UTC audit-event timestamps.
- The report separates the original/preferred agent from the substitute that actually executed the task. It reports sample sizes and does not infer missing telemetry.
- These are operational quality indicators, not automated personnel rankings or agent lifecycle decisions. Consequential decisions require human review.


### The central switch

- No task is assigned, claimed, repeated or finished, and no model is asked, until EGID's site says that the agents are on: `POST /v1/ops/runtime-switch`, signed. Only a principal in `EGID_AGENT_OWNER_PRINCIPALS` opens. The word counts for 15 minutes and the site repeats it. See [the switch of the agents](../docs/security/AGENT_RUNTIME.md).
- `EGID_WORKER_ENABLED=true` only starts the worker process. It does not open the switch.

### Manager-owned human review queue

- `GET /v1/ops/reviews/human-queue`: lists completed outputs awaiting a manager decision, returned work, and escalations.
- `POST /v1/ops/tasks/{task_id}/human-review`: records `confirm`, `return`, or `escalate`. The reviewer must be the task's recorded direct manager, recorded backup manager, or an explicitly configured owner principal.
- Every assignment snapshots the assigned agent's manager and backup manager into the task review record and assignment audit metadata.
- Agent-reported completion creates a pending human review; it is not treated as human approval. Confirmation, return, and escalation are separate audit events.
- A returned task moves to `needs_human_review` and may be corrected or reassigned only through the controlled assignment path.
- Configure `EGID_AGENT_ADMIN_ACTOR=human:<authenticated-principal>` only after trusted SSO/JWT middleware populates the principal. Configure `EGID_AGENT_OWNER_PRINCIPALS` as a comma-separated allowlist of actual owner/senior-management human principal IDs. Do not populate these variables with display names or guessed identifiers.
- This queue and worker implementation are committed and tested in CI; they are not yet deployed to a production Frappe site or private runtime, and the worker remains disabled by default.

### Signed Frappe human identity for privileged operations

Privileged lifecycle, manager-assignment, task-management and human-review writes require:
- EGID_AGENT_ADMIN_TOKEN: private service bearer credential.
- EGID_TRUSTED_PROXY_SECRET: high-entropy shared secret stored only in the runtime host secret manager and Frappe site's private site_config.json.
- A signed X-EGID-Principal, X-EGID-Timestamp, and X-EGID-Signature assertion. The HMAC binds timestamp, human principal, HTTP method and request path and expires after 60 seconds.
- Frappe role checks on every bridge call. The browser never sees the service token or signing secret.

Set egid_agent_runtime_url, egid_agent_admin_token, and egid_agent_proxy_secret in Frappe site_config.json; do not commit these settings. Restrict runtime network access so only the trusted Frappe service can reach the privileged API. Configure EGID_AGENT_OWNER_PRINCIPALS as an explicit comma-separated list of owner/senior-management principals in human:<Frappe User> form. No default or guessed human identities are seeded.

### Manager-owned review queue

The Frappe Desk page EGID AI Operations is registered under EGID Core and is visible to System Manager and EGID AI Operations Manager. It displays all 17 registered agent supervision records, direct and backup manager assignments, escalation route, and the manager-owned task review queue. Managers can confirm, return or escalate task outputs. The same-origin browser adapter exposes only Frappe session-authenticated methods; all privileged service credentials remain server-side.

The page and bridge require a deployed Frappe site plus a privately deployed runtime with matching secrets. GitHub Pages remains a static preview and cannot execute these authenticated operations.

### Scope, transfer and audit safeguards

- The supervision registry read endpoint and human-review queue require the signed Frappe human assertion. A direct/backup manager sees only their own assigned agents and tasks.
- Only explicitly configured owner/senior-management principals and operations-administrator principals can view the full supervision registry and review queue. Configure these separately with EGID_AGENT_OWNER_PRINCIPALS and EGID_AGENT_SUPERVISION_ADMIN_PRINCIPALS.
- Changing an agent's manager transfers all open review assignments for that agent to the new manager/backup and records a corresponding task audit event. Closed review decisions remain attributed to the reviewer who made them.
- A task's manager and backup are snapshotted when the task is assigned. Agent completion moves the review state to pending; it does not equal manager confirmation.
- The model-review decision endpoint also requires the signed human assertion and records decided_by. Legacy review databases are migrated to add that attribution column.
- HMAC assertions include a one-time nonce, timestamp, human principal, HTTP method and route. The runtime consumes each nonce once in the persistent audit database and rejects expired or replayed assertions.


## Durable advisory worker — implemented, deployment-gated

The runtime now includes:
- Idempotent task creation with caller-supplied request keys; reusing a key with a different payload is rejected.
- `egid_agents.worker`: dedicated polling loop with durable SQLite leases, atomic task claims, lease renewal, stale-worker fencing, bounded exponential retry, retry exhaustion/dead-letter state, and human-review handoff.
- `egid_agents.supervisor`: runs the API and optional worker in the same container and persistent volume. It restarts a crashed worker with bounded backoff; API failure terminates the container so the host restart policy can recover it.
- `worker_task_leases`: lease owner/token, expiry, heartbeat, attempt count, retry time and terminal state.
- `worker_execution_results`: per-attempt advisory report JSON and SHA-256 digest, protected by SQLite application-level update/delete triggers (not cryptographic tamper-proofing).
- `worker_heartbeats`: process health and task counters.
- `worker_circuit_breakers`: provider-pool circuit with closed/open/half-open states, bounded cooldown and a single recovery probe.
- `GET /v1/ops/workers`: private admin-only worker/lease status.

The execution adapter is intentionally the existing four-provider advisory review engine, not a claim that each of the 17 role definitions has an independent specialist implementation. A task is processed only after a human explicitly assigns an Active, capability-matched agent with a direct human manager. Provider partial failure is preserved in the output. A completed worker run creates a pending manager review; it never confirms itself.

### Enablement and hosting

- The worker is **off by default**. Keep `EGID_WORKER_ENABLED=false` until all four provider credentials, data handling rules, runtime secrets and persistent storage are verified.
- To enable in the private runtime host, set `EGID_WORKER_ENABLED=true` in the same service that runs the API. Do not deploy API and worker as separate services while using SQLite: they must share the same database file and persistent `/data` volume.
- Use one Railway service rooted at `/agent-runtime`, the existing `railway.toml`, and a persistent volume mounted at `/data`. The container supervisor starts the API and, when enabled, the worker.
- Configure `EGID_WORKER_LEASE_SECONDS`, `EGID_WORKER_HEARTBEAT_SECONDS`, `EGID_WORKER_POLL_SECONDS`, `EGID_WORKER_MAX_ATTEMPTS`, `EGID_WORKER_CIRCUIT_FAILURE_THRESHOLD`, and `EGID_WORKER_CIRCUIT_COOLDOWN_SECONDS` only in the private host variable panel. Defaults are conservative and bounded.
- The runtime uses four model providers and may incur API usage charges. Review provider budgets and rate limits before enabling. Do not enable a public Telegram webhook as a task trigger.
- A dead-letter task is surfaced as a failed task requiring human review. The manager/owner decides whether to correct, reassign, or close it. The worker never autonomously approves or reassigns a task.

### Remaining production gates

The worker code and isolated tests are in the repository, but no Railway service, volume, provider key, private Frappe bridge, or production traffic has been provisioned by these commits. The worker remains disabled until those external resources are configured. SQLite audit triggers provide application-level append-only controls, not cryptographic tamper-proofing; production requires external audit shipping and tested backups.


### Worker execution hardening — latest

- Each of the 17 registered role IDs now contributes its reviewed mission, required deliverables and boundaries to the task prompt. This shapes advisory output only; it does not create independent model identities or grant tools.
- Completion is fenced and atomic: the worker validates its current lease token, owner, expiry, assigned agent, task state and human-review assignment, then commits task completion, the pending manager-review event and lease completion in one SQLite transaction. A stale worker cannot mark a task complete after a lease transfer.
- `/health` now checks that the runtime storage schema can be initialized and accessed. It returns HTTP 503 if storage is unavailable, and reports a degraded worker readiness state if the worker is enabled but no model provider is configured. It continues to report that human review is mandatory and external actions are disabled.
- The container declares `/data` as its persistent data mount. The hosting platform must still attach a durable private volume at `/data`; a Docker VOLUME declaration alone does not provision persistence.
- Added isolated tests for stale-worker completion fencing, role-specific prompt constraints, storage-aware health, and worker readiness gating.

The runtime remains deployment-gated. Do not set EGID_WORKER_ENABLED=true until a private persistent volume, provider credentials, trusted Frappe identity bridge, backups and monitoring have been verified. A green CI run is not evidence that these external production dependencies exist.

### Render preview boundary

`render.yaml` is explicitly a free-tier preview definition named `egid0-agent-runtime-preview`. It uses ephemeral `/tmp` storage and pins `EGID_WORKER_ENABLED=false`; it is not suitable for persistent task execution, audit continuity, or production traffic. Use the private Railway service with a persistent `/data` volume only after deployment approval and secret/backup verification.


### Verified runtime database backups

- `python -m egid_agents.backup` creates an online SQLite snapshot using SQLite's backup API, so committed WAL content is included consistently.
- Set `EGID_AUDIT_BACKUP_DIR=/backups` and mount `/backups` to a separate private backup volume, distinct from the live `/data` database volume. The utility refuses same-filesystem backups by default; `--allow-same-device` is for isolated development tests only.
- Each snapshot is integrity-checked, written atomically with restrictive file permissions, SHA-256 checksummed, and accompanied by a JSON manifest. Older snapshots are not automatically deleted.
- Example: `EGID_AUDIT_BACKUP_DIR=/backups python -m egid_agents.backup`.
- `restore_tested` remains false in each manifest until an operator performs a separate restore drill into an isolated database and verifies the restored application state. The utility does not upload, schedule, encrypt, or restore backups; the hosting platform must provide encrypted storage, access controls, off-site replication, scheduling and alerting.


## Backup restore drill

Create snapshots with `python -m egid_agents.backup` only when `EGID_AUDIT_BACKUP_DIR` points to a separate private persistent volume. Verify a snapshot in an isolated disposable target with:

```bash
python -m egid_agents.restore_drill \
  --backup /backups/<snapshot>.sqlite3 \
  --manifest /backups/<snapshot>.sqlite3.manifest.json \
  --target /tmp/egid-restore-drill/restored.sqlite3
```

The drill validates the manifest SHA-256, restores without overwriting an existing target, and checks the restored SQLite integrity. It does not authorize production restore and does not modify the original manifest's `restore_tested=false` field. Follow [the restore-drill runbook](../docs/EGID_RUNTIME_BACKUP_RESTORE_DRILL_RUNBOOK_2026-12-12.md) for evidence checks and controlled recovery gates.
