# The switch of the agents and decisions on their work

## The switch

`egid_agent_runtime_enabled` in **EGID Agent Runtime Switch**. Off by default. Nobody edits it as a form.

| Step | Who | What happens |
|---|---|---|
| `ai_team.open_agent_runtime(note)` | the owner | The agents may work. Each agent still needs its own approval in the list of assistants |
| `ai_team.close_agent_runtime(note)` | the owner, the AI operations manager, a supervisor | All work of the agents stops. The records of the assistants stay as they are |
| `ai_team.stop_outside_engines(note)` (the button in the list) | the same | As before it stops every assistant and agent with an outside engine, and now the switch too |

The site tells the agent service after each step and every five minutes, with the list of enabled agents. That word counts for fifteen minutes. No word, an old word or an unreadable one means: off. So the agents also stop when the scheduler of the site stands still. Another owner has to open them again.

| While it is off | |
|---|---|
| A new assignment | refused by the site and by the service, and written down without any key |
| An assigned task | waits, and is not taken |
| A waiting retry | keeps its turn and loses no try |
| A task that runs | no further question is sent. An answer that was already on its way is kept. The task waits with it, and finishes from it after the next opening, without asking again |
| One agent that is disabled | its tasks wait in the same way. The others work |
| Reading, and deciding on finished work | stays open: it starts nothing, and work that is done should not wait for an opening |

**What cannot be taken back:** a question that a provider has already received. It may be charged, and its text has left. The word reaches the service a moment after the step. When the service cannot be reached it stops by itself after at most fifteen minutes: to stop it sooner, stop the service.
A service that is killed in the middle of a question cannot know the answer. After the next opening that question is asked again.

The personal assistants (OpenAI, Gemini) are not agents and do not use this switch. Their own approval, their key and `stop_outside_engines` hold them.

## Decisions

The tasks, their supervisors and their states stand in the agent service, not in this site. For each decision the site reads the task from the service at that moment, signed with the name of the person, and checks here:

1. The account: its role, and no business role beside it.
2. The answer is about this task.
3. The person is the supervisor or the backup supervisor of this task. An AI operations manager who is neither may only escalate it to the owner.
4. The task waits for this decision.
5. Whoever asked for the task, or reported its result by hand, does not approve it.

The service records it only if the review is still in the state that was read. The same decision, sent again, gives the same line. Without an answer of the service nothing is recorded as done.

**The owner** has no general access to the AI operations. `list_escalated_agent_tasks`, `get_escalated_agent_task` and `review_escalated_agent_task` work only for a task whose last escalation names this owner. The owner confirms or returns it. Until then nobody else decides on it or reassigns it.

**EGID Agent Decision** holds one line for each decision: who, as what, when, why, and for the owner also who escalated it and why. Nobody changes or deletes a line.

## Setting it up

The owner's account has to stand in `EGID_AGENT_OWNER_PRINCIPALS` of the service as `human:<account>`. Otherwise the service refuses the opening and the owner's decisions. The scheduler of the site has to run. There is no button for opening or for the owner's decisions yet: that waits for the approval of the interface.
