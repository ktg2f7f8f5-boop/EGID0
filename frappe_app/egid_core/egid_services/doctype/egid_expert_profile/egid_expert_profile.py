import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime


REVIEW_ROLES = {"System Manager", "EGID Owner", "EGID Project Manager", "EGID Verification Officer"}


class EGIDExpertProfile(Document):
    def validate(self):
        roles = set(frappe.get_roles(frappe.session.user))
        previous = self.get_doc_before_save() if not self.is_new() else None

        if previous and previous.approval_status != self.approval_status:
            if not roles.intersection(REVIEW_ROLES):
                frappe.throw(_("Only authorized EGID reviewers may change provider approval status."), frappe.PermissionError)

        if self.approval_status == "Approved":
            if not roles.intersection(REVIEW_ROLES):
                if not previous or previous.approval_status != "Approved":
                    frappe.throw(_("Provider approval requires an authorized EGID reviewer."), frappe.PermissionError)
            if not self.reviewed_by:
                self.reviewed_by = frappe.session.user
            if not self.reviewed_on:
                self.reviewed_on = now_datetime()

        if self.public_listing_enabled:
            if self.approval_status != "Approved":
                frappe.throw(_("A provider must be approved before public listing can be enabled."))
            if not roles.intersection(REVIEW_ROLES):
                frappe.throw(_("Only authorized EGID reviewers may enable public provider listing."), frappe.PermissionError)

        if self.email and "@" not in self.email:
            frappe.throw(_("Enter a valid provider email address."))
        if self.phone and len(self.phone.strip()) < 6:
            frappe.throw(_("Enter a valid provider phone number."))
