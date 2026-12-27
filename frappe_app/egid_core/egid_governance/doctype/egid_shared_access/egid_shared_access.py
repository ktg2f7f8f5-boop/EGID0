import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, nowdate

WORKFLOW_FIELDS = ("status", "manager_approved_by", "manager_approved_on", "owner_approved_by",
                   "owner_approved_on", "closed_by", "closed_reason", "employment_verified", "records_owner_agreed",
                   "conditions_confirmed")


class EGIDSharedAccess(Document):
    """One colleague may view another's requests and projects, once the manager and the owner both agree."""

    ACCOUNT_FIELDS = ("records_account", "viewer_account")

    def validate(self):
        if getattr(frappe.flags, "egid_shared_access_action", False):
            return
        from egid_core.security import require_project_manager

        require_project_manager("shared_access_document_write")
        previous = self.get_doc_before_save()
        if previous is None:
            self.status = "Draft"
            for field in WORKFLOW_FIELDS[1:]:
                self.set(field, None)
        elif previous.status != "Draft" or any((self.get(field) or None) != (previous.get(field) or None) and self.has_value_changed(field) for field in WORKFLOW_FIELDS):
            frappe.throw(_("Shared access can only change through its approval actions."), frappe.PermissionError)
        for field in self.ACCOUNT_FIELDS:
            self.set(field, (self.get(field) or "").strip().lower())
        self.check_accounts()

    def check_accounts(self):
        if self.records_account == self.viewer_account:
            frappe.throw(_("Choose two different accounts."))
        for account in (self.records_account, self.viewer_account):
            if not is_client(account):
                frappe.throw(_("Both accounts must be active EGID customer accounts."))
        if self.expires_on and getdate(self.expires_on) < getdate(nowdate()):
            frappe.throw(_("The end date has already passed."))

    def on_trash(self):
        from egid_core.security import require_project_manager

        require_project_manager("shared_access_delete")
        if self.status != "Draft":
            frappe.throw(_("Only a draft can be deleted. Revoke the access instead."))


def is_client(account):
    from egid_core.security import has_conflicted_egid_roles

    roles = set(frappe.get_roles(account)) if frappe.db.get_value("User", account, "enabled") else set()
    return "EGID Client" in roles and not has_conflicted_egid_roles(roles)
