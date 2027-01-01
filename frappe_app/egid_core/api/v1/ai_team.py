"""Steps for the assistants, agents and ready answers: prepare, enable, stop, and what visitors may read."""
import frappe
from frappe import _
from frappe.utils import now_datetime

from egid_core import agent_runtime
from egid_core.ai_team import ANSWER, ASSISTANT, OUTSIDE, ready_answers
from egid_core.api.v1.contracting import _decision, _different, _load, _reason, _save

STOPPERS = {"EGID Owner", "EGID AI Operations Manager", "EGID AI Agent Supervisor"}


def _doctype(value):
    if value not in (ASSISTANT, ANSWER):
        frappe.throw(_("This action is not available in the current status."), frappe.PermissionError)
    return value


def _check_manager(user):
    """An outside engine needs a named person from the AI operations staff who answers for it."""
    from egid_core.security import has_conflicted_egid_roles

    if not user:
        frappe.throw(_("Choose the human manager first."))
    roles = set(frappe.get_roles(user))
    if not frappe.db.get_value("User", user, "enabled") or not roles & {"EGID AI Operations Manager", "EGID AI Agent Supervisor"} \
            or has_conflicted_egid_roles(roles):
        frappe.throw(_("The human manager must be an active account with an AI operations role only."))


def _require_stopper():
    from egid_core.security import has_conflicted_egid_roles

    roles = set(frappe.get_roles())
    if frappe.session.user in ("Guest", "Administrator") or not roles & STOPPERS or has_conflicted_egid_roles(roles):
        frappe.throw(_("You are not permitted to perform this operation."), frappe.PermissionError)
    return frappe.session.user


def _stop(doc, user, note):
    if doc.doctype == ASSISTANT and doc.kind == "Agent":
        agent_runtime.tell_service()  # its tasks wait in the service too
    return _save(doc, status="Disabled", decided_by=user, decided_on=now_datetime(), decision_note=note)


@frappe.whitelist(methods=["POST"])
def submit_record(doctype, name):
    from egid_core.api.v1.ai_operations import _require_manager_admin

    user = _require_manager_admin()
    doc = _load(_doctype(doctype), name, "Draft", "Returned", "Disabled")
    doc.check()
    if doctype == ASSISTANT and doc.provider in OUTSIDE:
        _check_manager(doc.human_manager)
    return _save(doc, status="Awaiting Approval", submitted_by=user, decided_by=None, decided_on=None, decision_note=None)


@frappe.whitelist(methods=["POST"])
def decide_record(doctype, name, decision, note=None):
    """The owner enables a record or returns it. The record that it replaces stops in the same step."""
    from egid_core.security import require_owner_approver

    user = require_owner_approver("ai_team_decision")
    doc = _load(_doctype(doctype), name, "Awaiting Approval")
    _different(user, doc.owner, doc.submitted_by)
    if _decision(decision, "Enabled", "Returned") == "Returned":
        return _save(doc, status="Returned", decided_by=user, decided_on=now_datetime(), decision_note=_reason(note))
    if doctype == ASSISTANT and doc.provider in OUTSIDE:
        _check_manager(doc.human_manager)
    if doc.replaces:
        old = frappe.get_doc(doctype, doc.replaces, for_update=True)
        if old.status in ("Enabled", "Awaiting Approval"):
            _stop(old, user, _("Replaced by {0}.").format(doc.name))
    if doctype == ASSISTANT and doc.kind == "Agent":
        agent_runtime.tell_service()
    # The link is released, so the replaced record can be deleted. The log keeps the step.
    return _save(doc, status="Enabled", decided_by=user, decided_on=now_datetime(), decision_note=(note or "").strip() or None, replaces=None)


@frappe.whitelist(methods=["POST"])
def disable_record(doctype, name, note):
    """Stopping needs no approval: it takes effect on the next question."""
    user = _require_stopper()
    return _stop(_load(_doctype(doctype), name, "Enabled", "Awaiting Approval"), user, _reason(note))


@frappe.whitelist(methods=["POST"])
def stop_outside_engines(note):
    """One step that stops every assistant and agent that sends questions outside EGID, and the switch of the agents with it: also what runs, what is planned and what would be repeated."""
    user, note = _require_stopper(), _reason(note)
    names = frappe.get_all(ASSISTANT, {"status": ["in", ["Enabled", "Awaiting Approval"]], "provider": ["in", OUTSIDE]}, pluck="name", limit=0)
    for name in names:
        _stop(_load(ASSISTANT, name, "Enabled", "Awaiting Approval"), user, note)
    agent_runtime.turn(False, user, note)
    return {"stopped": len(names), "agents_enabled": False}


@frappe.whitelist(methods=["POST"])
def open_agent_runtime(note):
    """The owner switches the agents on. Each agent still needs its own approval in the list."""
    from egid_core.security import require_owner_approver

    return agent_runtime.turn(True, require_owner_approver("agent_runtime_open"), _reason(note))


@frappe.whitelist(methods=["POST"])
def close_agent_runtime(note):
    """Stops all work of the agents at once and leaves the records of the assistants as they are."""
    return agent_runtime.turn(False, _require_stopper(), _reason(note))


@frappe.whitelist(methods=["GET"])
def agent_runtime_status():
    _require_stopper()
    return agent_runtime.status()


@frappe.whitelist(allow_guest=True, methods=["GET"])
def get_visitor_guide():
    """The guide that visitors see and its ready answers. Drafts and staff answers never leave the server here."""
    rows = frappe.get_all(ASSISTANT, {"kind": "Visitor Guide", "status": "Enabled"}, ["title_ar", "title_en"], order_by="sort_order asc, creation asc", limit=1)
    return {"enabled": bool(rows), "answers": ready_answers("Visitors", "Visitors and Staff") if rows else [], **(rows[0] if rows else {})}
