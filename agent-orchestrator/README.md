# EGID0 Agent Orchestrator — Foundation Package

This directory contains a secret-free registry, provider routing template, finding contract, and dependency-free policy guardrails.

**It is not a running orchestrator.** No LangGraph service, LiteLLM proxy, model credentials, GitHub App, database, dashboard, or persistent runner is provisioned by committing these files.

## Package map

- `config/agent-registry.yaml`: logical agent roles, scope allowlist, and least-privilege policy.
- `config/litellm.models.example.yaml`: secret-reference-only provider aliases. Exact model IDs and current LiteLLM syntax must be validated before deployment.
- `schemas/finding.schema.json`: evidence-backed finding contract.
- `policy/guardrails.py`: fail-closed foundation scope/action checks.
- `tests/test_guardrails.py`: standard-library regression tests.

## Local policy test

From repository root:

```bash
python -m unittest discover -s agent-orchestrator/tests -v
```

The Python test is independent from the existing Node/Vite application tests.

## Required runtime services — not yet provisioned

1. LangGraph coordinator + durable checkpoint store.
2. LiteLLM gateway with per-provider budgets, timeouts, and server-side secret injection.
3. Private workflow database and encrypted report store.
4. EGID0-only GitHub App with read-only permissions.
5. Disposable test runner with no production credentials or host Docker socket.
6. Private owner dashboard with MFA, approval records, audit logs, and monitoring.
7. Backup/restore and incident response.

## Environment variable names (names only; never commit values)

- `OPENAI_API_KEY`, `OPENAI_MODEL_ID`
- `GEMINI_API_KEY`, `GEMINI_MODEL_ID`
- `XAI_API_KEY`, `GROK_MODEL_ID`
- `ANTHROPIC_API_KEY`, `CLAUDE_MODEL_ID`
- `DEEPSEEK_API_KEY`, `DEEPSEEK_MODEL_ID`
- `LITELLM_MASTER_KEY`

Enter secrets only in the selected server-side secret manager. Do not send them in chat, place them in GitHub issues, or use browser-visible `VITE_*` variables.

## Activation gates

Do not enable a live provider or implementation worker until:
- provider terms, retention/training controls, region, and billing are reviewed;
- exact model IDs are benchmarked and recorded;
- GitHub scope tests prove EGID0-only read access;
- runner isolation and output redaction are tested;
- all agent roles pass the synthetic benchmark and hard-fail suite;
- the owner approves the specific capability and expiry/retest date.

Codex and Claude Code are marked disabled in the registry. Their later integration starts with isolated patch output only. Neither tool may push, merge, deploy, or access production.
