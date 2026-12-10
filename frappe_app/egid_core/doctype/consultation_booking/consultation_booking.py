import frappe
from frappe import _
from frappe.utils import flt, get_datetime, now_datetime


class ConsultationBooking(frappe.model.document.Document):
    def validate(self):
        if not self.client_user:
            frappe.throw(_("A client user is required."))
        if self.is_new() and get_datetime(self.starts_at) <= now_datetime():
            frappe.throw(_("The consultation start time must be in the future."))
        if self.duration_minutes and (self.duration_minutes < 15 or self.duration_minutes > 240):
            frappe.throw(_("Consultation duration must be between 15 and 240 minutes."))
        if flt(self.session_amount) < 0:
            frappe.throw(_("Session amount cannot be negative."))
        if self.currency not in {"EGP", "USD", "EUR"}:
            frappe.throw(_("Unsupported booking currency."))
        verified = frappe.db.exists("Payment Reference", {
            "booking": self.name,
            "status": "Verified",
        })
        if self.booking_status == "Confirmed":
            if self.payment_status != "Verified" or not verified:
                frappe.throw(_("A booking can only be confirmed after a payment reference is verified."))
        if self.payment_status == "Verified" and self.booking_status == "Requested":
            frappe.throw(_("Payment verification and booking confirmation must be completed as separate audited actions."))

        if not self.is_new():
            previous = self.get_doc_before_save()
            if previous and previous.booking_status != self.booking_status:
                allowed = {
                    "Requested": {"Confirmed", "Cancelled"},
                    "Confirmed": {"Cancelled", "Completed"},
                    "Cancelled": set(),
                    "Completed": set(),
                }
                if self.booking_status not in allowed.get(previous.booking_status, set()):
                    frappe.throw(_("Invalid consultation booking status transition."))
