"""Server-side bridge from authenticated Frappe Desk users to the private agent runtime.

The browser never receives the runtime admin token or proxy signing secret.
"""
import hashlib
import hmac
import json
import secrets
import time
from urllib.parse import quote

import frappe
import requests
from frappe import _

from egid_core import agent_runtime


ALLOWED_ROLES = {"System Manager", "EGID AI Operations Manager", "EGID AI Agent Supervisor"}
REASON_LIMIT = 2000
MANAGER_ADMIN_ROLES = {"System Manager", "EGID AI Operations Manager"}


AI_OPERATIONS_CONFLICT_ROLES = {
    "EGID Owner", "EGID Finance Officer", "EGID Project Manager",
    "EGID Verification Officer", "EGID Brokerage Officer",
    "EGID Read Only Auditor", "EGID Client", "EGID Expert", "EGID Consultant",
}


class ServiceUnavailable(frappe.ValidationError):
    """The agent service gave no usable answer. Whatever was asked is not done, as far as this site knows."""

    http_status_code = 503


def _require_operations_access():
    user = frappe.session.user
    roles = set(frappe.get_roles(user)) if user and user != "Guest" else set()
    from egid_core.security import has_conflicted_egid_roles
    if roles.intersection(AI_OPERATIONS_CONFLICT_ROLES) or has_conflicted_egid_roles(roles):
        frappe.throw(_("Mixed business and AI-operations roles are not permitted."), frappe.PermissionError)
    if "System Manager" in roles:
        from egid_core.security import require_system_manager
        return require_system_manager("ai_operations_access")
    if not roles.intersection(ALLOWED_ROLES - {"System Manager"}):
        frappe.throw(_("You are not authorized to manage EGID AI operations."), frappe.PermissionError)
    return user


def _require_manager_admin():
    user = frappe.session.user
    roles = set(frappe.get_roles(user)) if user and user != "Guest" else set()
    from egid_core.security import has_conflicted_egid_roles
    if roles.intersection(AI_OPERATIONS_CONFLICT_ROLES) or has_conflicted_egid_roles(roles):
        frappe.throw(_("Mixed business and AI-operations roles are not permitted."), frappe.PermissionError)
    if "System Manager" in roles:
        from egid_core.security import require_system_manager
        return require_system_manager("ai_operations_manager_administration")
    if "EGID AI Operations Manager" not in roles:
        frappe.throw(_("Only EGID AI Operations Managers may assign or change agent managers."),
                     frappe.PermissionError)
    return user


def _runtime_config():
    config = frappe.conf
    base = (config.get("egid_agent_runtime_url") or "").rstrip("/")
    token = config.get("egid_agent_admin_token") or ""
    secret = config.get("egid_agent_proxy_secret") or ""
    if not (base.startswith("https://") and token and secret):
        frappe.throw(_("The private EGID agent runtime connection is not configured."), frappe.ValidationError)
    return base, token, secret


def _runtime_request(method, path, payload=None, params=None):
    """For the AI operations staff. The owner has a way of its own below, for escalated tasks only."""
    _require_operations_access()
    return _signed_request(method, path, payload, params)


def _signed_request(method, path, payload=None, params=None, principal=None):
    """Call the private runtime without forwarding credentials across redirects. Whoever calls this has checked who may.

    Only GET requests are retried. Mutating POST requests are never replayed automatically
    because the downstream operation may already have committed.
    """
    base, token, secret = _runtime_config()
    method = method.upper()
    principal = principal or "human:" + frappe.session.user
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8") if payload is not None else b""
    prepared = requests.Request(
        method, base + path, params=params,
        data=body if payload is not None else None,
    ).prepare()
    request_target = prepared.path_url
    body_digest = hashlib.sha256(body).hexdigest()
    headers = {
        "Authorization": "Bearer " + token,
        "X-EGID-Principal": principal,
        "Accept": "application/json",
    }
    if payload is not None:
        headers["Content-Type"] = "application/json"

    attempts = 2 if method == "GET" else 1
    response = None
    for attempt in range(attempts):
        timestamp = str(int(time.time()))
        nonce = secrets.token_urlsafe(24)
        message = f"{timestamp}:{nonce}:{principal}:{method}:{request_target}:{body_digest}"
        headers.update({
            "X-EGID-Timestamp": timestamp,
            "X-EGID-Signature": hmac.new(secret.encode(), message.encode(), hashlib.sha256).hexdigest(),
            "X-EGID-Nonce": nonce,
        })
        try:
            response = requests.request(
                method, prepared.url, headers=headers,
                data=body if payload is not None else None,
                timeout=(3.05, 15), allow_redirects=False,
            )
            break
        except requests.RequestException:
            if attempt + 1 >= attempts:
                frappe.log_error(title="EGID agent runtime unavailable", message=f"{method} {path}")
                frappe.throw(_("The private EGID agent runtime is temporarily unavailable."),
                             ServiceUnavailable)
            time.sleep(0.25 * (attempt + 1))

    if response is None:
        frappe.throw(_("The private EGID agent runtime is temporarily unavailable."),
                     ServiceUnavailable)
    if 300 <= response.status_code < 400:
        frappe.log_error(title="EGID agent runtime redirect blocked", message=f"{method} {path}")
        frappe.throw(_("The private EGID agent runtime returned an unexpected redirect."),
                     ServiceUnavailable)
    try:
        data = response.json()
    except ValueError:
        frappe.log_error(title="EGID agent runtime returned non-JSON content", message=f"{method} {path}")
        frappe.throw(_("The private EGID agent runtime returned an invalid response."),
                     ServiceUnavailable)
    if not isinstance(data, dict):
        frappe.log_error(title="EGID agent runtime returned an unexpected JSON shape", message=f"{method} {path}")
        frappe.throw(_("The private EGID agent runtime returned an invalid response."),
                     ServiceUnavailable)
    if not response.ok:
        status = response.status_code
        detail = data.get("detail") or data.get("message") or _("Runtime request failed.")
        message = _("EGID runtime request failed ({0}): {1}").format(status, str(detail)[:300])
        if status in (401, 403):
            frappe.throw(message, frappe.PermissionError)
        if status == 429 or status >= 500:
            frappe.throw(message, ServiceUnavailable)
        frappe.throw(message, frappe.ValidationError)
    return data

@frappe.whitelist(methods=["GET"])
def list_agent_supervision():
    return _runtime_request("GET", "/v1/ops/agents/supervision")


@frappe.whitelist(methods=["GET"])
def get_agent_supervision_history(agent_id):
    agent_id = str(agent_id or "").strip()
    if not agent_id:
        frappe.throw(_("Agent ID is required."))
    return _runtime_request(
        "GET",
        "/v1/ops/agents/" + quote(agent_id, safe="") + "/supervision/history",
    )


@frappe.whitelist(methods=["GET"])
def list_human_review_queue(limit=100):
    try:
        limit = max(1, min(int(limit), 200))
    except (TypeError, ValueError):
        frappe.throw(_("Invalid review queue limit."))
    return _runtime_request("GET", "/v1/ops/reviews/human-queue", params={"limit": limit})


@frappe.whitelist(methods=["POST"])
def assign_agent_manager(agent_id, manager_user, backup_manager_user=None, scope="full_agent_workflow_review", reason=None):
    agent_id = str(agent_id or "").strip()
    manager_user = str(manager_user or "").strip()
    backup_manager_user = str(backup_manager_user or "").strip()
    scope = str(scope or "").strip()
    reason = str(reason or "").strip()
    _require_manager_admin()
    if not all((agent_id, manager_user, scope, reason)):
        frappe.throw(_("Agent, direct manager, review scope and reason are required."))
    for user in (manager_user, backup_manager_user):
        if user and not frappe.db.get_value("User", user, "enabled"):
            frappe.throw(_("The selected manager is not an enabled Frappe user."))
        manager_roles = set(frappe.get_roles(user)) if user else set()
        from egid_core.security import has_conflicted_egid_roles
        if user and (
            not manager_roles.intersection(
                {"System Manager", "EGID AI Operations Manager", "EGID AI Agent Supervisor"}
            )
            or manager_roles.intersection(AI_OPERATIONS_CONFLICT_ROLES)
            or has_conflicted_egid_roles(manager_roles)
        ):
            frappe.throw(_("Each assigned manager must hold a dedicated EGID human-supervisor role."))
    payload = {
        "manager_id": "human:" + manager_user,
        "backup_manager_id": ("human:" + backup_manager_user) if backup_manager_user else "",
        "scope": scope,
        "reason": reason,
    }
    return _runtime_request("POST", "/v1/ops/agents/" + quote(agent_id, safe="") + "/supervision",
                            payload=payload)


@frappe.whitelist(methods=["GET"])
def get_agent_task_execution_results(task_id):
    task_id = str(task_id or "").strip()
    if not task_id:
        frappe.throw(_("Task ID is required."))
    return _runtime_request(
        "GET", "/v1/ops/tasks/" + quote(task_id, safe="") + "/execution-results",
    )


@frappe.whitelist(methods=["POST"])
def review_agent_task(task_id, decision, reason):
    task_id = str(task_id or "").strip()
    decision = str(decision or "").strip()
    reason = str(reason or "").strip()
    user = _require_operations_access()
    if not task_id or decision not in {"confirm", "return", "escalate"} or not 3 <= len(reason) <= REASON_LIMIT:
        frappe.throw(_("A valid task, review decision and reason are required."))
    return agent_runtime.review(task_id, decision, reason, user, _runtime_request)


@frappe.whitelist(methods=["GET"])
def list_escalated_agent_tasks():
    """The tasks that were handed to this owner and wait for a decision."""
    from egid_core.security import require_owner_approver

    return {"items": agent_runtime.escalations(require_owner_approver("agent_escalation_read"))}


@frappe.whitelist(methods=["GET"])
def get_escalated_agent_task(task_id):
    """One task that was handed to this owner, with what the agent made."""
    from egid_core.security import require_owner_approver

    task_id = str(task_id or "").strip()
    row, task = agent_runtime.escalated_task(task_id, require_owner_approver("agent_escalation_read"), _signed_request)
    return {"task": task, "escalation": row, "execution": _signed_request("GET", "/v1/ops/tasks/" + quote(task_id, safe="") + "/execution-results")}


@frappe.whitelist(methods=["POST"])
def review_escalated_agent_task(task_id, decision, reason):
    """The owner confirms or returns one task that was escalated to them. This opens nothing else of the agents."""
    from egid_core.security import require_owner_approver

    user = require_owner_approver("agent_escalation_decision")
    task_id, decision, reason = (str(value or "").strip() for value in (task_id, decision, reason))
    if not task_id or decision not in {"confirm", "return"} or not 3 <= len(reason) <= REASON_LIMIT:
        frappe.throw(_("A valid task, review decision and reason are required."))
    return agent_runtime.decide_escalated(task_id, decision, reason, user, _signed_request)


@frappe.whitelist(methods=["GET"])
def worker_operations_status():
    return _runtime_request("GET", "/v1/ops/workers")


@frappe.whitelist(methods=["GET"])
def eligible_agents_for_task(task_type, exclude_agent_id=None):
    task_type = str(task_type or "").strip()
    if not task_type:
        frappe.throw(_("Task type is required."))
    return _runtime_request(
        "GET", "/v1/ops/tasks/eligible-agents",
        params={"task_type": task_type, "exclude_agent_id": str(exclude_agent_id or "")},
    )


@frappe.whitelist(methods=["POST"])
def assign_agent_task(task_id, agent_id, reason, substitute_for_agent_id=None):
    task_id = str(task_id or "").strip()
    agent_id = str(agent_id or "").strip()
    reason = str(reason or "").strip()
    if not task_id or not agent_id or len(reason) < 3:
        frappe.throw(_("Task, eligible agent and assignment reason are required."))
    _require_operations_access()
    agent_runtime.require_enabled("assign_agent_task")
    from egid_core.ai_team import agent_is_enabled

    # The list in Desk is the switch: a stopped agent gets no new work, and its open work can still be reviewed.
    if not agent_is_enabled(agent_id):
        frappe.throw(_("This agent is not enabled in the assistants list."))
    return _runtime_request(
        "POST", "/v1/ops/tasks/" + quote(task_id, safe="") + "/assign",
        payload={
            "agent_id": agent_id,
            "reason": reason,
            "substitute_for_agent_id": str(substitute_for_agent_id or ""),
        },
    )
