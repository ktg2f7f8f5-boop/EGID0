import hashlib

import frappe
from frappe import _
from frappe.utils import flt, now_datetime


class PaymentReference(frappe.model.document.Document):
    def validate(self):
        if not self.booking:
            frappe.throw(_("A consultation booking is required."))
        booking = frappe.get_doc("Consultation Booking", self.booking)
        if self.payer_user != booking.client_user:
            frappe.throw(_("The payer must be the owner of the consultation booking."))
        if flt(booking.session_amount) <= 0:
            frappe.throw(_("The booking amount must be set before a transfer reference is submitted."))
        if flt(self.amount) != flt(booking.session_amount) or self.currency != booking.currency:
            frappe.throw(_("Payment amount and currency must match the server-set booking amount."))
        if self.is_new():
            if booking.booking_status != "Requested" or booking.payment_status != "Awaiting Transfer":
                frappe.throw(_("A transfer reference can only be submitted for a requested booking awaiting transfer."))
            active_reference = frappe.db.exists("Payment Reference", {
                "booking": self.booking,
                "status": ["in", ["Submitted", "Verified"]],
            })
            if active_reference:
                frappe.throw(_("An active payment reference already exists for this booking."))
            normalized = " ".join((self.reference_text or "").split()).casefold()
            self.reference_fingerprint = hashlib.sha256(
                f"{self.booking}\x1f{normalized}".encode("utf-8")
            ).hexdigest()
            existing = frappe.db.exists("Payment Reference", {
                "reference_fingerprint": self.reference_fingerprint,
            })
            if existing:
                frappe.throw(_("This transfer reference has already been submitted for this booking, including a rejected submission."))
            # Check legacy history too, including rejected rows without a
            # fingerprint from before this field was introduced.
            history = frappe.get_all(
                "Payment Reference",
                filters={"booking": self.booking},
                fields=["name", "reference_text"],
                limit_page_length=0,
            )
            if any(
                " ".join((row.reference_text or "").split()).casefold() == normalized
                for row in history
            ):
                frappe.throw(_("This transfer reference has already been submitted for this booking, including a rejected submission."))
        if not (self.reference_text or "").strip() or len(self.reference_text.strip()) > 160:
            frappe.throw(_("A transfer reference of 1 to 160 characters is required."))
        if self.status not in {"Submitted", "Verified", "Rejected"}:
            frappe.throw(_("Unsupported payment reference status."))
        if not self.is_new():
            previous = self.get_doc_before_save()
            if previous and previous.status != self.status:
                allowed = previous.status == "Submitted" and self.status in {"Verified", "Rejected"}
                roles = set(frappe.get_roles(frappe.session.user))
                if not allowed or not roles & {"System Manager", "EGID Operations", "EGID Finance"}:
                    frappe.throw(_("Only authorized finance or operations staff may review a submitted payment reference."), frappe.PermissionError)
        if self.status == "Verified":
            if not self.verified_by:
                self.verified_by = frappe.session.user
            if not self.verified_at:
                self.verified_at = now_datetime()
