# EGID Operations

The assistants, agents and ready answers of EGID, and later daily operation work orders.

## Records

- **EGID AI Assistant**: one assistant or agent. Its engine, model, purpose, extra instructions, people, daily limit and human manager.
- **EGID AI Answer**: one ready answer in Arabic and English, its keywords and who sees it.
- **EGID Agent Runtime Switch** and **EGID Agent Decision**: [whether the agents may work, and who decided on what they made](../../../docs/security/AGENT_RUNTIME.md).

Contractors, bills of quantities, bids and handover certificates are in EGID Projects.

## Rules

- The AI operations manager adds, changes, replaces and deletes. The owner enables. Any of the owner, the manager and the supervisor stops a record at once, and `Stop All Outside Engines` stops every outside engine in one step.
- An enabled record is not edited in place. Disable it and change it, or use `Prepare a Replacement`: the old one keeps working until the owner enables the new one.
- An outside engine needs a named human manager. Its key stays in the server settings and is refused inside a record.
- The fixed safety rules in `api/v1/assistant.py` come first. A record adds to them. It gives no tool, no private data and no power to approve or publish.
- An agent with an `Agent Service ID` gets a new task on the separate agent service only while it is enabled here. That service keeps its own certification steps and its own manager assignment.
- The starting list is added once from `ai_team_seed.json`. What staff delete does not come back.
- Reserved for procurement, labour and logistics work orders. Add those records only after a decision in `DECISIONS.md`; reuse ERPNext for buying, stock and accounting.

## Tests

`tests/test_ai_team.py`, `tests/test_assistant.py`
