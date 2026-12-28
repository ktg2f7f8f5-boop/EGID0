import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime


class EGIDExpertProfile(Document):
    def validate(self):
        from egid_core.security import require_verification_officer

        previous = self.get_doc_before_save() if not self.is_new() else None

        if previous and previous.approval_status != self.approval_status:
            require_verification_officer("expert_profile_approval")

        if self.approval_status == "Approved":
            if not previous or previous.approval_status != "Approved":
                require_verification_officer("expert_profile_approval")
                self.reviewed_by, self.reviewed_on = frappe.session.user, now_datetime()
            else:  # who reviewed it is not for typing
                self.reviewed_by, self.reviewed_on = previous.reviewed_by, previous.reviewed_on

        if self.public_listing_enabled:
            if self.approval_status != "Approved":
                frappe.throw(_("A provider must be approved before public listing can be enabled."))
            require_verification_officer("expert_profile_public_listing")

        if self.provider_user:
            require_verification_officer("expert_profile_login_link")
            if "EGID Expert" not in set(frappe.get_roles(self.provider_user)):
                frappe.throw(_("The linked account must have the EGID Expert role."))
            existing = frappe.db.get_value(
                "EGID Expert Profile",
                {"provider_user": self.provider_user, "name": ["!=", self.name or ""]},
                "name",
            )
            if existing:
                frappe.throw(_("This login account is already linked to another expert profile."))

        if self.photo and not self.photo.startswith("/files/"):
            frappe.throw(_("The photo must be a public file, so visitors can see it."))
        if (self.hourly_rate or 0) < 0 or (self.years_of_experience or 0) < 0:
            frappe.throw(_("Years and prices cannot be negative."))
        if self.email and "@" not in self.email:
            frappe.throw(_("Enter a valid provider email address."))
        if self.phone and len(self.phone.strip()) < 6:
            frappe.throw(_("Enter a valid provider phone number."))

    def on_trash(self):
        frappe.throw(_("Expert verification profiles are retained for audit and cannot be deleted."), frappe.PermissionError)
