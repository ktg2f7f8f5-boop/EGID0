# Stage 28: one switch for the agents, and decisions on their work

**Date:** 1 January 2027 (UTC). **State:** IMPLEMENTED, tested by ourselves. No independent check. In review, not merged. Not ready for production.
**Base:** `3ab1cfd9ca1ca990472f00011e0e64b33301d26e`. It does not hold stage 27. **Stage 8:** `OPEN`. **`production_ready`:** `false`.

| Item | What it does now | Where it is tested |
|---|---|---|
| 1. The switch | Off by default. It stops what runs, what is assigned and what would be repeated, in the site and in the service | `test_agent_runtime`, `agent-runtime/tests/test_switch.py` |
| 2. The supervisor's decision | Checked in the site: the person, the task, its supervisor, its state, no second and no contrary decision, nobody approves own work | `test_agent_runtime` |
| 3. The owner's decision | Only on a task that was escalated to this owner, with the whole story in one line | `test_agent_runtime` |
| 4. The service cannot be reached | The step is refused with a clear message, and nothing is recorded as done. Before, the message itself failed | `test_agent_runtime` |

How it works and what it cannot do: [The switch of the agents](../security/AGENT_RUNTIME.md).

## Tests that changed

No check was taken out.

- `test_assistant`: the stand-in of the service now shows the task, because the site reads it before a decision. What is asked is the same.
- `test_ai_team`: the switch is on while the rule about one stopped agent is tested. What is asked is the same.
- `agent-runtime/tests/test_worker.py`: the switch is opened before the tests of the worker.

**Update:** two new record types. The agents are off after it until the owner opens them.

## Not tested

- Real answers of the four providers. No key was used.
- The service on a real server. Site, service and worker were run together on one machine, with a stand-in for the question to the models.
