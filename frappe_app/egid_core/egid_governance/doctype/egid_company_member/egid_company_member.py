import frappe
from frappe import _
from frappe.utils import getdate, nowdate

from egid_core.egid_governance.doctype.egid_shared_access.egid_shared_access import EGIDSharedAccess, is_client


class EGIDCompanyMember(EGIDSharedAccess):
    """One employee account of a client company, with its own access level, after the manager and the owner agree."""

    ACCOUNT_FIELDS = ("account",)

    def check_accounts(self):
        if not is_client(self.account):
            frappe.throw(_("The employee account must be an active EGID customer account."))
        if frappe.db.get_value("EGID Client Company", self.company, "status") != "Active":
            frappe.throw(_("The company is suspended."))
        if frappe.db.exists("EGID Company Member", {
                "company": self.company, "account": self.account, "name": ["!=", self.name or ""], "status": ["not in", ["Rejected", "Revoked"]]}):
            frappe.throw(_("This account already has a record in the company. Revoke it first to change its access."))
        if self.expires_on and getdate(self.expires_on) < getdate(nowdate()):
            frappe.throw(_("The end date has already passed."))
