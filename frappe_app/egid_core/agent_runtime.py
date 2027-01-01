"""The agents: one switch for all their work, and who decides on what they made.

The switch is `egid_agent_runtime_enabled` of EGID Agent Runtime Switch, off by default. The owner opens it, and whoever may stop an assistant closes it. The agent service
works only while this site keeps saying that it is on (see agent-runtime/src/egid_agents/switch.py): the word is sent after each step and every five minutes, and it counts for
fifteen minutes. So the agents stop too when the service cannot be reached, when the scheduler stands still, or when this site is gone.

The tasks themselves stand in the agent service. A decision is checked here against the task as the service shows it in that moment, under the name of the person who decides, and the
service records it only for that state of the task. Without an answer of the service there is no decision.
"""
from urllib.parse import quote

import frappe
from frappe import _
from frappe.utils import cint, now_datetime

from egid_core.security import record_refusal
from egid_core.workflow_flags import preserve_workflow_flags

SWITCH, DECISION = "EGID Agent Runtime Switch", "EGID Agent Decision"
STATES = {"confirm": "confirmed", "return": "returned", "escalate": "escalated"}
WAITS_FOR = {"pending": set(STATES), "returned": {"escalate"}}  # an escalated task waits for the owner only
REPORTS = {"in_progress", "completed", "failed", "needs_human_review"}


# -- the switch ------------------------------------------------------------------------------------------------------
def is_enabled():
    """On only while the person who opened it is still the owner of this site."""
    from egid_core.owner_identity import owner

    row = frappe.get_doc(SWITCH)
    return cint(row.egid_agent_runtime_enabled) == 1 and bool(row.switch_id) and bool(owner()) and row.changed_by == owner()


def require_enabled(operation):
    if not is_enabled():
        said = _("The agents are switched off. Only the owner can switch them on.")
        record_refusal("agent_runtime_off", f"{operation}: {said}", frappe._dict(doctype=SWITCH, name=SWITCH))
        frappe.throw(said)


def turn(enabled, user, reason):
    """Each opening has a number of its own, so a message that arrives late cannot open what was closed after it."""
    row = frappe.get_doc(SWITCH, for_update=True)
    row.update({"egid_agent_runtime_enabled": int(enabled), "changed_by": user, "changed_on": now_datetime(), "reason": reason, "service_state": "Not Sent"})
    if enabled or not row.switch_id:
        row.switch_id = frappe.generate_hash(length=32)
    with preserve_workflow_flags("egid_contracting_action"):
        row.save(ignore_permissions=True)
    tell_service()
    return status()


def status():
    row = frappe.get_doc(SWITCH)
    return {"enabled": is_enabled(), "changed_by": row.changed_by, "changed_on": row.changed_on, "reason": row.reason, "service_state": row.service_state or "Not Sent"}


def tell_service():
    """After the step is stored: what the service answers never undoes that the agents were stopped."""
    frappe.db.after_commit.add(_tell_and_store)


def _tell_and_store():
    sync()
    frappe.db.commit()


def sync():
    """Every five minutes, and after each step. Nothing is sent before the first opening, and nothing more once the service has confirmed that it is closed."""
    from egid_core.ai_team import ASSISTANT
    from egid_core.api.v1.ai_operations import ServiceUnavailable, _signed_request

    row = frappe.get_doc(SWITCH)
    enabled = is_enabled()
    if not row.switch_id or (not enabled and row.service_state == "Confirmed" and not cint(row.egid_agent_runtime_enabled)):
        return
    agents = frappe.get_all(ASSISTANT, {"kind": "Agent", "status": "Enabled"}, pluck="runtime_agent_id", limit=0) if enabled else []
    said = len(frappe.local.message_log)
    try:
        answer = _signed_request("POST", "/v1/ops/runtime-switch", principal="human:" + row.changed_by,
                                 payload={"enabled": enabled, "switch_id": row.switch_id, "agents": sorted(filter(None, agents)), "reason": row.reason})
        state = "Confirmed" if answer.get("open") is enabled and answer.get("switch_id") == row.switch_id else "Refused"
    except ServiceUnavailable:
        state = "No Answer"
    except (frappe.ValidationError, frappe.PermissionError):
        state = "Refused"
    del frappe.local.message_log[said:]  # the state of the record says it, and not a message on somebody's page
    frappe.db.set_single_value(SWITCH, {"service_state": state, "service_checked_on": now_datetime()}, update_modified=False)


# -- decisions on a task ---------------------------------------------------------------------------------------------
def _refuse(rule, said, task_id, error=frappe.PermissionError):
    record_refusal(rule, said, frappe._dict(doctype=DECISION, name=task_id))
    frappe.throw(said, error)


def _path(task_id, rest=""):
    return "/v1/ops/tasks/" + quote(task_id, safe="") + rest


def read_task(task_id, ask):
    """The task as the service shows it now. An answer about anything else is no answer."""
    task = ask("GET", _path(task_id)).get("task")
    if not isinstance(task, dict) or task.get("task_id") != task_id or not isinstance(task.get("human_review"), dict) or not isinstance(task.get("events"), list):
        frappe.throw(_("The agent service did not show this task. No decision was recorded."), frappe.ValidationError)
    return task


def _last_decision(task):
    """The event in the service that stands for the present state of the review, if that state is a decision."""
    state = task["human_review"].get("review_status")
    if state not in STATES.values():
        return None
    return next((event for event in reversed(task["events"]) if event.get("event_type") == "human_review_" + state), None)


def _is_mine(task, decision, reason, principal):
    event, review = _last_decision(task), task["human_review"]
    return bool(event) and review["review_status"] == STATES[decision] and event.get("actor_id") == principal and event.get("reason") == reason


def _own_work(task, principal):
    """Who asked for the task, or reported its present result by hand, cannot approve it."""
    if task.get("requested_by") == principal:
        return True
    for event in reversed(task["events"]):
        if event.get("event_type") == "assigned":
            return False
        if event.get("event_type") in REPORTS and event.get("actor_id") == principal:
            return True
    return False


def _keep(task, decision, reason, user, acted_as, **values):
    """One line for one decision of the service. The same decision, sent again, finds its line."""
    event = _last_decision(task)
    if kept := frappe.db.get_value(DECISION, {"service_event": event["event_id"]}):
        return kept
    with preserve_workflow_flags("egid_contracting_action"):
        doc = frappe.get_doc({"doctype": DECISION, "task_id": task["task_id"], "agent_id": task.get("assigned_agent_id"), "decision": decision, "reason": reason, "decided_by": user,
                              "decided_on": now_datetime(), "acted_as": acted_as, "service_event": event["event_id"], **values}).insert(ignore_permissions=True)
    return doc.name


def _record(task, decision, reason, user, acted_as, ask, **values):
    principal = "human:" + user
    answer = {"external_actions_enabled": False, "human_decision_required_for_next_step": True}
    repeated = _is_mine(task, decision, reason, principal)
    if not repeated:
        answer = ask("POST", _path(task["task_id"], "/human-review"),
                     payload={"decision": decision, "reason": reason, "expected_updated_at": task["human_review"]["updated_at"]})
        task = answer.get("task")
        if not isinstance(task, dict) or not isinstance(task.get("human_review"), dict) or not isinstance(task.get("events"), list) or not _is_mine(task, decision, reason, principal):
            frappe.throw(_("The agent service did not confirm this decision. Send it again: it is never recorded twice."), frappe.ValidationError)
    name = _keep(task, decision, reason, user, acted_as, **values)
    return {**answer, "task": task, "decision": name, "decision_recorded": True, "already_recorded": repeated}


def review(task_id, decision, reason, user, ask):
    """The supervisor of the task confirms, returns or escalates. An operations manager who is not its supervisor may only hand it to the owner."""
    principal = "human:" + user
    task = read_task(task_id, ask)
    review_of = task["human_review"]
    place = {review_of.get("backup_manager_id"): "Backup Supervisor", review_of.get("manager_id"): "Supervisor"}.get(principal)
    if not place and decision == "escalate" and "EGID AI Operations Manager" in frappe.get_roles(user):
        place = "Operations Manager"
    if not place:
        _refuse("agent_task_supervisor", _("Only the supervisor of this task decides on it."), task_id)
    values = {}
    if not _is_mine(task, decision, reason, principal):
        if review_of.get("review_status") == "escalated":
            _refuse("agent_task_escalated", _("This task waits for the decision of the owner."), task_id)
        if decision not in WAITS_FOR.get(review_of.get("review_status"), ()):
            _refuse("agent_task_state", _("This task does not wait for this decision."), task_id, frappe.ValidationError)
        if decision == "confirm" and _own_work(task, principal):
            _refuse("agent_task_own_work", _("The person who prepared this record cannot approve it. Another authorized person must do it."), task_id)
    if decision == "escalate":
        values = {"escalated_to": _owner_to_ask()}
    result = _record(task, decision, reason, user, place, ask, **values)
    if decision == "escalate" and not result["already_recorded"]:
        from egid_core.notices import _send

        _send(frappe._dict(doctype=DECISION, name=result["decision"]), [values["escalated_to"]], "An agent task waits for your decision: {0}", result["decision"])
    return result


def _owner_to_ask():
    from egid_core.owner_identity import owner

    return owner() or frappe.throw(_("This site has no owner yet, so there is nobody to escalate to."))


def escalations(user):
    """What was handed to this owner and is not decided yet."""
    answered = frappe.get_all(DECISION, {"escalation": ["is", "set"]}, pluck="escalation", limit=0)
    return frappe.get_all(DECISION, {"decision": "escalate", "escalated_to": user, "name": ["not in", answered or [""]]},
                          ["name", "task_id", "agent_id", "reason", "decided_by", "decided_on"], order_by="decided_on asc", limit=200)


def escalated_task(task_id, user, ask):
    """The last escalation of this task, if it was handed to exactly this owner, and the task itself."""
    row = frappe.get_all(DECISION, {"task_id": task_id, "decision": "escalate"}, ["name", "service_event", "escalated_to", "decided_by", "reason"], order_by="decided_on desc, creation desc", limit=1)
    if not row or row[0].escalated_to != user:
        _refuse("agent_task_not_escalated", _("This task was not escalated to you."), task_id)
    return row[0], read_task(task_id, ask)


def decide_escalated(task_id, decision, reason, user, ask):
    """The narrow way of the owner: one task, handed over by name, one decision."""
    row, task = escalated_task(task_id, user, ask)
    principal = "human:" + user
    if not _is_mine(task, decision, reason, principal):
        event = _last_decision(task)
        if task["human_review"].get("review_status") != "escalated" or not event or event.get("event_id") != row.service_event:
            _refuse("agent_task_state", _("This task does not wait for this decision."), task_id, frappe.ValidationError)
        if row.decided_by == user or (decision == "confirm" and _own_work(task, principal)):
            _refuse("agent_task_own_work", _("The person who prepared this record cannot approve it. Another authorized person must do it."), task_id)
    return _record(task, decision, reason, user, "Owner", ask, escalation=row.name, escalated_by=row.decided_by, escalation_reason=row.reason)
