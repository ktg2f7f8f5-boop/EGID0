# EGID0 — Free Foundation Hosting Plan

**Cost target:** USD 0 during the foundation/pilot stage.
**Scope:** EGID0 only. EGID1 is excluded.
**Operating mode:** event-driven, not an always-on server.

## Free-tier architecture

| Layer | Initial free option | Purpose | Important limitation |
|---|---|---|---|
| Source and task control | GitHub Free | Private repository, issues, pull requests, version history | Included Actions minutes are quota-limited |
| CI / task runner | GitHub Actions | Run policy tests, frontend tests, builds, and explicitly triggered batch jobs | Ephemeral runner; no persistent process or always-on agent |
| Small edge control endpoint (optional later) | Cloudflare Workers Free | Lightweight webhook/trigger endpoint | Not suitable for long-running Python agents or heavy orchestration |
| Database (optional later) | Supabase Free, separate EGID0 project | Non-sensitive pilot metadata only | Free projects may pause; quotas and backup limits apply |
| Model calls | Gemini API free tier only where eligible, or deterministic mock providers | Initial experiments | Model availability, quotas, and data-use terms vary |

## What this does and does not provide

This setup gives EGID0 repeatable, event-driven automation at no hosting cost within free quotas. It is **not** a continuously running autonomous team. GitHub-hosted runners start for a workflow and stop when it finishes. The coordinator can resume on a later event using committed artifacts or a database, but no process remains online between runs.

GPT, Claude, Grok, and DeepSeek API usage must not be assumed free. Consumer subscriptions do not automatically provide API credits. Do not add billing details or enable paid usage for this pilot. Model connectors remain disabled until the owner separately chooses a permitted, cost-bounded path.

## Security baseline

- Keep the GitHub repository private.
- GitHub Actions permissions are read-only (`contents: read`).
- No provider secrets are required by the foundation CI.
- Never put API keys in source files, workflow YAML, issues, artifacts, frontend variables, or chat.
- No Supabase production credentials, customer data, real property data, or EGID1 access.
- No autonomous GitHub writes, merges, deployments, or customer contact.
- Use synthetic fixtures only.

## Free activation sequence

1. Commit the CI workflow and verify its first run.
2. Run policy tests and frontend tests/build.
3. Keep model calls disabled; validate orchestration with deterministic mock providers.
4. If a free Gemini API experiment is chosen, inspect the current model's free-tier terms and data-use policy first; use synthetic prompts only.
5. Add other providers only when official pricing and data handling have been checked and a zero-cost route is genuinely available.
6. Consider a persistent host only after the pilot proves value and the owner explicitly approves a budget.

## Exit criteria

- CI passes on the working branch.
- Policy tests prove EGID0-only scope and deny write/merge/deploy actions.
- Mock-provider orchestration preserves failures and disagreements.
- No secrets or real customer data appear in logs or artifacts.
- Costs remain zero; features that could incur charges stay disabled.
