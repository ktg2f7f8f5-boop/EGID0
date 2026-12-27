import frappe
from frappe import _
from frappe.model.document import Document


class EGIDAssetInquiry(Document):
    def validate(self):
        if not self.asset:
            frappe.throw(_("An industrial asset is required."))
        asset = frappe.get_doc("EGID Industrial Asset", self.asset)
        if asset.publication_status != "Published" or asset.verification_status != "Verified":
            frappe.throw(_("Inquiries can only be linked to verified, published assets."))

        if not self.contact_data_consent or not all((
            self.consent_text, self.consent_timestamp,
            self.privacy_policy_version, self.consent_purpose,
        )):
            frappe.throw(_("يلزم حفظ الموافقة الصريحة ونسختها وتوقيتها والغرض منها."))
        if self.is_new():
            from egid_core.privacy import PRIVACY_POLICY_VERSION
            if self.privacy_policy_version != PRIVACY_POLICY_VERSION:
                frappe.throw(_("يجب استخدام إصدار سياسة الخصوصية الحالي عند إنشاء الاستفسار."))
            from egid_core.security import require_egid_client, require_system_manager
            roles = set(frappe.get_roles(frappe.session.user))
            if "System Manager" in roles:
                require_system_manager("asset_inquiry_document_create")
            else:
                require_egid_client("asset_inquiry_document_create")
            if self.preferred_date and frappe.utils.getdate(self.preferred_date) < frappe.utils.getdate():
                frappe.throw(_("The preferred date cannot be in the past."))
            self.requested_by = frappe.session.user
            self.status = "New"
            self.assigned_to = None
        else:
            from egid_core.security import require_brokerage_operator, require_system_manager
            roles = set(frappe.get_roles(frappe.session.user))
            if "EGID Brokerage Officer" in roles:
                require_brokerage_operator("asset_inquiry_document_update")
            elif "System Manager" in roles:
                require_system_manager("asset_inquiry_document_update")
            else:
                frappe.throw(_("تعديل الاستفسارات متاح لفريق الوساطة أو مدير نظام مستقل فقط."), frappe.PermissionError)
            previous = self.get_doc_before_save()
            if previous:
                consent_fields = (
                    "contact_data_consent", "consent_text", "consent_timestamp",
                    "privacy_policy_version", "consent_purpose",
                )
                if any(self.get(field) != previous.get(field) for field in consent_fields):
                    frappe.throw(_("لا يمكن تعديل سجل الموافقة الأصلي بعد إرسال الاستفسار."), frappe.PermissionError)
            written = ("subject", "message", "preferred_date", "preferred_contact_window", "contact_name", "contact_email", "contact_phone")
            if previous and any(self.has_value_changed(field) for field in written):
                frappe.throw(_("This is what the client wrote. Write your own words in a comment."), frappe.PermissionError)
            protected_fields = ("asset", "inquiry_kind", "requested_by", "status", "assigned_to")
            if previous and not getattr(frappe.flags, "egid_inquiry_workflow_action", False):
                changed = [field for field in protected_fields if self.get(field) != previous.get(field)]
                if changed:
                    frappe.throw(
                        _("Inquiry ownership and workflow fields can only be changed through EGID workflow actions.")
                    )

    def on_trash(self):
        frappe.throw(_("Industrial asset inquiry records are retained for audit and cannot be deleted."), frappe.PermissionError)
