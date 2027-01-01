import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, get_datetime, now_datetime


class EGIDDealRule(Document):
    """What the owner decided about the check of deals: a limit, or a substitute. A new decision is a new record, so the old ones stay readable."""

    def validate(self):
        from egid_core.security import require_owner_approver

        require_owner_approver("deal_rule")
        if not getattr(frappe.flags, "egid_deal_rule_action", False):
            frappe.throw(_("The owner decides this with the buttons, not in the form."), frappe.PermissionError)
        if not (self.reason or "").strip():
            frappe.throw(_("Write the reason."))
        if not self.is_new():
            if self.kind != "Substitute" or any(self.has_value_changed(field.fieldname) for field in self.meta.fields if field.fieldname not in ("ended_on", "end_reason")):
                frappe.throw(_("A decision stays as it was made. Make a new one."))
            return
        self.set_by, self.ended_on = frappe.session.user, None
        if get_datetime(self.effective_from) < frappe.utils.add_to_date(now_datetime(), minutes=-1):
            frappe.throw(_("A decision does not count for the past."))
        if self.kind == "Limit":
            self.person = None
            if flt(self.amount) <= 0 or not self.currency:
                frappe.throw(_("Write an amount above zero and its currency."))
        else:
            self.amount, self.currency = 0, None
            from egid_core.money_seats import confirmed
            from egid_core.role_grants import approved_now, held

            if self.person == frappe.session.user or "EGID Verification Officer" not in held(self.person) & approved_now(self.person) or not confirmed(self.person):
                frappe.throw(_("The substitute is another person: a verification officer whom you confirmed for money."))
            if frappe.db.sql("select name from `tabEGID Deal Rule` where kind = 'Substitute' and person = %s and set_by = %s and ended_on is null for update", (self.person, self.set_by)):
                frappe.throw(_("This person is named already. End that first, if it is to begin anew."))

    def on_trash(self):
        frappe.throw(_("Decisions of the owner are kept and cannot be deleted."), frappe.PermissionError)
