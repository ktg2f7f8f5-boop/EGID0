import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint


class EGIDSessionReview(Document):
    """A client's rating of one completed session. Staff decide whether it appears, but never change it."""

    def validate(self):
        if not frappe.flags.egid_session_review_action:
            frappe.throw(_("Ratings change only through their own actions."), frappe.PermissionError)
        previous = self.get_doc_before_save()
        if previous and any(previous.get(field) != self.get(field) for field in
                            ("expert_session", "expert_profile", "client_user", "rating", "comment")):
            frappe.throw(_("A client's rating cannot be changed."), frappe.PermissionError)
        if not 1 <= cint(self.rating) <= 5:
            frappe.throw(_("Choose a rating from 1 to 5."))

    def on_trash(self):
        frappe.throw(_("Ratings are kept. Hide a rating instead of deleting it."), frappe.PermissionError)
