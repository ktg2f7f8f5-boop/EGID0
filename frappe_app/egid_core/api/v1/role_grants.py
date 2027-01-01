"""An administrator of accounts asks, the owner decides."""
import frappe
from frappe import _
from frappe.utils import now_datetime

from egid_core import role_grants as grants
from egid_core.api.v1.contracting import _decision, _different, _load, _reason
from egid_core.api.v1.master_data import _save
from egid_core.security import _deny, _roles_for, has_conflicted_egid_roles, record_refusal, require_owner_approver


@frappe.whitelist(methods=["GET"])
def roles_of_account(account=None):
    """For the page of a user: which sensitive roles work, and which wait. Everybody sees the own ones."""
    account = account or frappe.session.user
    if account in ("Guest", "Administrator") or account != frappe.session.user and grants.ADMIN not in frappe.get_roles():
        _deny("role_grant_read", frappe.session.user, _roles_for(frappe.session.user), "not_the_own_account")
    works, held = grants.approved_now(account), grants.held(account)
    asked = set(frappe.get_all(grants.GRANT, {"account": account, "status": grants.WAITS}, pluck="role"))
    return {"approved": sorted(held & works), "waiting": sorted((held - works) & asked), "not_asked": sorted(held - works - asked)}


@frappe.whitelist(methods=["POST"])
def ask_for_roles(account, note):
    """For roles that stand in the account and were never asked for, were refused, or stopped."""
    user = frappe.session.user
    if grants.ADMIN not in frappe.get_roles() or not frappe.has_permission("User", "write", doc=account):
        _deny("role_grant_ask", user, _roles_for(user), "system_manager_missing")
    if account == user:
        record_refusal("role_grant", "asked for the own account", frappe._dict(doctype="User", name=account))
        frappe.throw(_("Nobody asks for the own account. Another administrator does it."), frappe.PermissionError)
    return {"asked": grants.reconcile(account, grants.held(account), asker=user, why=_reason(note)[:300])}


@frappe.whitelist(methods=["POST"])
def decide_role_grant(name, decision, note):
    user = require_owner_approver("role_grant_decision")
    doc = _load(grants.GRANT, name, grants.WAITS)
    _different(user, doc.account, doc.asked_by)
    if doc.asked_by == doc.account:
        record_refusal("role_grant", "asked for the own account", doc)
        frappe.throw(_("Nobody asks for the own account. Another administrator does it."), frappe.PermissionError)
    note, given = _reason(note), {}
    if _decision(decision, grants.CONFIRMED, grants.REFUSED) == grants.CONFIRMED:
        frappe.db.get_value("User", doc.account, "name", for_update=True)
        if doc.role not in grants.held(doc.account) or not frappe.db.get_value("User", doc.account, "enabled"):
            frappe.throw(_("This role is not in the account any more, or the account is stopped."))
        if has_conflicted_egid_roles({doc.role, *grants.approved_now(doc.account), *(role for role in grants.owner_identity.stored_roles(doc.account) if not grants.sensitive(role))}):
            frappe.throw(_("This role excludes another role of the account. Take one of them away first."))
        if not frappe.db.sql("select 1 from `__Auth` where doctype = 'User' and name = %s and fieldname = 'password'", doc.account):
            frappe.throw(_("The person has not chosen a password yet. Approve the role after that, because a new password would end the approval."))
    doc.update({"decided_by": user, "decided_on": now_datetime()})
    if decision == grants.CONFIRMED:
        given = grants.signed(doc)
    answer = _save(doc, status=decision, **given, decision_note=note)
    grants.forget(doc.account)
    return answer


@frappe.whitelist(methods=["POST"])
def withdraw_role_grant(name, note):
    """At once, with the open sessions. The role stays written in the account and does nothing."""
    from egid_core.account_sessions import end_sessions_after_commit

    require_owner_approver("role_grant_withdrawal")
    doc = _load(grants.GRANT, name, grants.WAITS, grants.CONFIRMED)
    note = _reason(note)
    grants.close(doc.account, doc.role, grants.WITHDRAWN, note)
    grants.forget(doc.account)
    end_sessions_after_commit(doc.account)
    return {"name": doc.name, "status": grants.WITHDRAWN}
