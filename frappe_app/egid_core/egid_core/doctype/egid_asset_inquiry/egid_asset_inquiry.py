import frappe
from frappe.model.document import Document


class EGIDAssetInquiry(Document):
    def validate(self):
        if not self.asset:
            frappe.throw("An industrial asset is required.")
        asset = frappe.get_doc("EGID Industrial Asset", self.asset)
        if asset.publication_status != "Published" or asset.verification_status != "Verified":
            frappe.throw("Inquiries can only be linked to verified, published assets.")

        if self.is_new():
            from egid_core.security import require_egid_client, require_system_manager
            roles = set(frappe.get_roles(frappe.session.user))
            if "System Manager" in roles:
                require_system_manager("asset_inquiry_document_create")
            else:
                require_egid_client("asset_inquiry_document_create")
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
                frappe.throw("تعديل الاستفسارات متاح لفريق الوساطة أو مدير نظام مستقل فقط.", frappe.PermissionError)
            previous = self.get_doc_before_save()
            protected_fields = ("asset", "requested_by", "status", "assigned_to")
            if previous and not getattr(frappe.flags, "egid_inquiry_workflow_action", False):
                changed = [field for field in protected_fields if self.get(field) != previous.get(field)]
                if changed:
                    frappe.throw(
                        "Inquiry ownership and workflow fields can only be changed through EGID workflow actions."
                    )

    def on_trash(self):
        frappe.throw("Industrial asset inquiry records are retained for audit and cannot be deleted.", frappe.PermissionError)
