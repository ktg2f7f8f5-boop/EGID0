"""Centralized separation-of-duties guards and security-denial audit events."""
from functools import wraps

from contextlib import contextmanager

import frappe
from frappe import _

from egid_core.logs import security_log


FINANCE_CONFLICT_ROLES = {
    "EGID Owner", "System Manager", "EGID Project Manager",
    "EGID Verification Officer", "EGID Brokerage Officer", "EGID Read Only Auditor",
}
OWNER_CONFLICT_ROLES = {
    "EGID Finance Officer", "System Manager", "EGID Project Manager",
    "EGID Verification Officer", "EGID Brokerage Officer", "EGID Read Only Auditor",
}
FINANCE_READ_CONFLICT_ROLES = {
    "System Manager", "EGID Project Manager", "EGID Verification Officer",
    "EGID Brokerage Officer", "EGID Read Only Auditor",
}
UNCONFIRMED = "EGID Owner Unconfirmed"  # what EGID Owner turns into without a confirmed owner behind it, see egid_core.owner_identity
UNAPPROVED = " Unconfirmed"  # the end of the name of a sensitive role that the owner has not approved, see egid_core.role_grants
UNCONFIRMED_FINANCE, UNCONFIRMED_AUDITOR = "EGID Finance Officer Unconfirmed", "EGID Read Only Auditor Unconfirmed"  # the same, see egid_core.finance_readers
INTERNAL_ACTOR_ROLES = {
    UNCONFIRMED, UNCONFIRMED_FINANCE, UNCONFIRMED_AUDITOR,
    "System Manager", "EGID Owner", "EGID Finance Officer",
    "EGID Project Manager", "EGID Verification Officer",
    "EGID Brokerage Officer", "EGID Read Only Auditor",
    "EGID AI Operations Manager", "EGID AI Agent Supervisor",
}
EXTERNAL_ACTOR_ROLES = {"EGID Client", "EGID Expert", "EGID Consultant", "EGID Company"}


def has_conflicted_egid_roles(roles):
    """Return true when an identity combines incompatible EGID business domains."""
    roles = {role.removesuffix(UNAPPROVED) for role in roles or ()}  # a role that waits grants nothing and still excludes others
    internal = roles.intersection(INTERNAL_ACTOR_ROLES)
    external = roles.intersection(EXTERNAL_ACTOR_ROLES)
    if len(internal) > 1 and internal != {
        "EGID AI Operations Manager", "EGID AI Agent Supervisor",
    }:
        return True
    if internal and external:
        return True
    if external.intersection({"EGID Client", "EGID Company"}) and len(external) > 1:
        return True
    return False


def has_conflicted_finance_roles(roles):
    """Backward-compatible alias for the full EGID separation-of-duties policy."""
    return has_conflicted_egid_roles(roles)


def _roles_for(user):
    if not user or user == "Guest":
        return set()
    return set(frappe.get_roles(user))


@contextmanager
def as_they_are():
    """What other people are, to give them work or to tell them something. A question of somebody else is otherwise answered as if they had no seat."""
    before, frappe.local.egid_task = getattr(frappe.local, "egid_task", None), True
    try:
        yield
    finally:
        frappe.local.egid_task = before


CLIENT_CONFLICT_ROLES = {
    "System Manager", "EGID Owner", "EGID Verification Officer",
    "EGID Brokerage Officer", "EGID Finance Officer", "EGID Project Manager",
    "EGID Consultant", "EGID Expert", "EGID Read Only Auditor",
    "EGID AI Operations Manager", "EGID AI Agent Supervisor",
}


def require_egid_client(action="client_submission"):
    """Require a customer-only identity for customer-originated write workflows."""
    user = frappe.session.user
    roles = _roles_for(user)
    if (
        user in {"Guest", "Administrator"}
        or "EGID Client" not in roles
        or has_conflicted_egid_roles(roles)
    ):
        _deny(action, user, roles, "client_role_missing_or_conflicted")
    return user


def require_egid_company(action="company_portal"):
    """Require a company-only identity: it answers its own assignments and reaches nothing else."""
    user = frappe.session.user
    roles = _roles_for(user)
    if user in {"Guest", "Administrator"} or "EGID Company" not in roles or has_conflicted_egid_roles(roles):
        _deny(action, user, roles, "company_role_missing_or_conflicted")
    return user


def require_requester(action="service_request"):
    """A client account, or a partner company that asks for a product or a service for itself."""
    return require_egid_company(action) if "EGID Company" in _roles_for(frappe.session.user) else require_egid_client(action)


SYSTEM_MANAGER_CONFLICT_ROLES = {
    "EGID Owner", "EGID Finance Officer", "EGID Project Manager",
    "EGID Verification Officer", "EGID Brokerage Officer",
    "EGID Read Only Auditor", "EGID Client", "EGID Expert", "EGID Consultant",
}


def require_system_manager(action="system_manager_operation"):
    """Require a dedicated System Manager identity, not a mixed business actor."""
    user = frappe.session.user
    roles = _roles_for(user)
    if (
        user in {"Guest", "Administrator"}
        or "System Manager" not in roles
        or has_conflicted_egid_roles(roles)
    ):
        _deny(action, user, roles, "system_manager_role_missing_or_conflicted")
    return user


def recorded(guard):
    """A guard that refuses leaves a line in the security log: who, which record, which rule. It outlives the rollback. Never amounts or account numbers."""
    @wraps(guard)
    def runs(doc, *args, **kwargs):
        try:
            return guard(doc, *args, **kwargs)
        except frappe.PermissionError as error:
            record_refusal(guard.__name__, str(error), doc)
            raise
    return runs


def record_refusal(action, reason, doc=None, recipient=None):
    from egid_core import refusals

    user = frappe.session.user
    refusals.record(action, reason, doc, recipient=recipient)
    _record_denial(action, user, _roles_for(user), frappe.utils.strip_html(reason), f"{doc.doctype} {doc.name or '(new)'}" if doc else None)


def _record_denial(action, user, roles, reason, record=None):
    """Persist a minimal security event; never include financial payloads or secrets."""
    event = {
        "event": "authorization_denied",
        "action": str(action or "unspecified")[:160],
        "actor": str(user or "Guest")[:140],
        "roles": sorted(str(role) for role in roles),
        "reason": str(reason or "policy_denied")[:160],
        **({"record": str(record)[:280]} if record else {}),
        "occurred_at": str(frappe.utils.now_datetime()),
    }
    # Write to the application security log first: a database Error Log may be
    # rolled back with the denied request's transaction.
    try:
        security_log("egid_security").warning(frappe.as_json(event, indent=None))  # one event, one line
    except Exception:
        pass
    # Keep a searchable Desk Error Log copy as a secondary audit surface.
    # Failure to persist this copy never changes the authorization decision.
    try:
        frappe.log_error(
            title="EGID security: authorization denied",
            message=frappe.as_json(event),
        )
    except Exception:
        pass


def _deny(action, user, roles, reason):
    from egid_core import refusals

    refusals.record(action, reason, user=user, roles=roles)
    _record_denial(action, user, roles, reason)
    frappe.throw(
        _("غير مصرح بتنفيذ هذا الإجراء وفق ضوابط فصل المهام في EGID."),
        frappe.PermissionError,
    )


def _seated(action):
    """The steps of money also need an account that the owner confirmed. See egid_core.money_seats."""
    from egid_core.money_seats import STEPS, require_seat

    if str(action).startswith(STEPS):
        require_seat(action)


def require_finance_operator(action="finance_operation"):
    """Only a dedicated Finance Officer account may execute finance operations."""
    user = frappe.session.user
    roles = _roles_for(user)
    if UNCONFIRMED_FINANCE in roles and not has_conflicted_egid_roles(roles):
        _seated(action)  # says what is missing
    if (
        user in {"Guest", "Administrator"}
        or "EGID Finance Officer" not in roles
        or has_conflicted_egid_roles(roles)
    ):
        _deny(action, user, roles, "finance_role_missing_or_conflicted")
    _seated(action)
    return user


def require_owner_approver(action="owner_approval"):
    """Owner approval must come from an account independent of Finance and System Manager."""
    user = frappe.session.user
    roles = _roles_for(user)
    if UNCONFIRMED in roles and not has_conflicted_egid_roles(roles):
        from egid_core.money_seats import require_seat
        require_seat(action)  # says what is missing
    if (
        user in {"Guest", "Administrator"}
        or "EGID Owner" not in roles
        or has_conflicted_egid_roles(roles)
    ):
        _deny(action, user, roles, "owner_role_missing_or_conflicted")
    from egid_core.money_seats import require_seat
    require_seat(action)  # every decision of the owner, not only on money: a contract text or a published asset binds the company too
    return user

def require_project_manager(action="project_management"):
    """Project execution belongs to a dedicated Project Manager account."""
    user = frappe.session.user
    roles = _roles_for(user)
    conflicts = {
        "System Manager", "EGID Owner", "EGID Finance Officer",
        "EGID Verification Officer", "EGID Brokerage Officer", "EGID Read Only Auditor",
    }
    if (
        user in {"Guest", "Administrator"}
        or "EGID Project Manager" not in roles
        or roles.intersection(conflicts)
        or has_conflicted_egid_roles(roles)
    ):
        _deny(action, user, roles, "project_manager_role_missing_or_conflicted")
    return user


def require_verification_officer(action="independent_verification"):
    """Independent verification cannot be performed by managers, owners, or finance operators."""
    user = frappe.session.user
    roles = _roles_for(user)
    conflicts = {
        "System Manager", "EGID Owner", "EGID Finance Officer",
        "EGID Project Manager", "EGID Brokerage Officer", "EGID Read Only Auditor",
    }
    if (
        user in {"Guest", "Administrator"}
        or "EGID Verification Officer" not in roles
        or roles.intersection(conflicts)
        or has_conflicted_egid_roles(roles)
    ):
        _deny(action, user, roles, "verification_role_missing_or_conflicted")
    _seated(action)
    return user

def require_compliance_operator(action="license_compliance"):
    """Compliance preparation is limited to project or verification staff, never System Manager."""
    user = frappe.session.user
    roles = _roles_for(user)
    allowed = {"EGID Project Manager", "EGID Verification Officer"}
    conflicts = {"System Manager", "EGID Owner", "EGID Finance Officer", "EGID Read Only Auditor"}
    if (
        user in {"Guest", "Administrator"}
        or not roles.intersection(allowed)
        or roles.intersection(conflicts)
        or has_conflicted_egid_roles(roles)
        or {"EGID Project Manager", "EGID Verification Officer"}.issubset(roles)
    ):
        _deny(action, user, roles, "compliance_role_missing_or_conflicted")
    return user


def require_expert_operations_staff(action="expert_operations"):
    """Require one dedicated EGID expert-operations supervisor identity."""
    user = frappe.session.user
    roles = _roles_for(user)
    conflicts = {
        "EGID Client", "EGID Expert", "EGID Consultant", "EGID Finance Officer",
        "EGID Brokerage Officer", "EGID Read Only Auditor",
        "EGID AI Operations Manager", "EGID AI Agent Supervisor",
    }
    staff_roles = {
        "System Manager", "EGID Owner", "EGID Project Manager",
        "EGID Verification Officer",
    }
    if user in {"Guest", "Administrator"} or not roles.intersection(staff_roles):
        _deny(action, user, roles, "expert_staff_role_missing")
    if roles.intersection(conflicts) or has_conflicted_egid_roles(roles):
        _deny(action, user, roles, "expert_staff_role_conflicted")
    if len(roles.intersection(staff_roles)) != 1:
        _deny(action, user, roles, "expert_staff_multiple_supervisor_roles")
    return user


def require_brokerage_operator(action="brokerage_operation"):
    """Brokerage execution must be performed by a dedicated brokerage account."""
    user = frappe.session.user
    roles = _roles_for(user)
    conflicts = {
        "System Manager", "EGID Owner", "EGID Finance Officer",
        "EGID Project Manager", "EGID Verification Officer", "EGID Read Only Auditor",
    }
    if (
        user in {"Guest", "Administrator"}
        or "EGID Brokerage Officer" not in roles
        or roles.intersection(conflicts)
        or has_conflicted_egid_roles(roles)
    ):
        _deny(action, user, roles, "brokerage_operator_role_missing_or_conflicted")
    from egid_core.money_seats import BROKER_STEPS, require_seat
    if action in BROKER_STEPS:
        require_seat(action)
    return user


def require_brokerage_mandate_approver(action="brokerage_mandate_approval"):
    """Mandate activation is a separate governance gate from brokerage execution."""
    user = frappe.session.user
    roles = _roles_for(user)
    conflicts = {
        "EGID Brokerage Officer", "EGID Owner", "EGID Finance Officer",
        "EGID Project Manager", "EGID Verification Officer", "EGID Read Only Auditor",
    }
    if (
        user in {"Guest", "Administrator"}
        or "System Manager" not in roles
        or roles.intersection(conflicts)
        or has_conflicted_egid_roles(roles)
    ):
        _deny(action, user, roles, "brokerage_mandate_approver_missing_or_conflicted")
    return user


def validate_project_assignee(user, allowed_roles, action="project_assignment"):
    """Validate an enabled assignee with one non-conflicted EGID identity."""
    if not user:
        return None
    with as_they_are():
        roles = _roles_for(user)
    if (
        user in {"Guest", "Administrator"}
        or not frappe.db.exists("User", user)
        or not frappe.db.get_value("User", user, "enabled")
        or not roles.intersection(set(allowed_roles or ()))
        or has_conflicted_egid_roles(roles)
    ):
        _deny(action, user, roles, "project_assignee_role_missing_or_conflicted")
    return user


def validate_brokerage_operator_user(user, action="brokerage_assignment"):
    """Validate the target assignee, not only the current actor."""
    roles = _roles_for(user)
    conflicts = {
        "System Manager", "EGID Owner", "EGID Finance Officer",
        "EGID Project Manager", "EGID Verification Officer", "EGID Read Only Auditor",
    }
    if (
        user in {"Guest", "Administrator"}
        or "EGID Brokerage Officer" not in roles
        or roles.intersection(conflicts)
        or has_conflicted_egid_roles(roles)
    ):
        _deny(action, user, roles, "brokerage_assignee_role_missing_or_conflicted")
    return user


def restrict_file_upload(doc, method=None):
    """Only internal Desk accounts may add files, and the read-only auditor may not."""
    user = frappe.session.user
    if user == "Administrator":
        return
    roles = _roles_for(user)
    internal = frappe.get_cached_value("User", user, "user_type") == "System User"
    if not internal or roles.intersection(EXTERNAL_ACTOR_ROLES):
        _deny("file_upload", user, roles, "external_upload_disabled")
    if roles & {"EGID Read Only Auditor", UNCONFIRMED_AUDITOR}:
        _deny("file_upload", user, roles, "read_only_role")


SUBMISSION_LIMIT_PER_HOUR = 30


def limit_submissions(action, limit=SUBMISSION_LIMIT_PER_HOUR):
    """Stop one signed-in account from flooding staff queues; counted per account, never per address."""
    if not getattr(frappe.local, "request", None):
        return
    key = frappe.cache.make_key(f"egid:submissions:{action}:{frappe.session.user}")
    count = frappe.cache.incr(key)
    if count == 1:
        frappe.cache.expire(key, 3600)
    if count > limit:
        frappe.throw(_("أرسلت عددًا كبيرًا من الطلبات. حاول مرة أخرى بعد ساعة."), frappe.RateLimitExceededError)
