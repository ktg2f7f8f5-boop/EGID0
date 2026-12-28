import frappe
from frappe import _
from frappe.model.document import Document

from egid_core.classification import set_licence_type


PRIVATE_EVIDENCE_FIELDS = (
    "cost_confirmation_file",
    "decision_document",
    "supporting_documents",
    "external_agreement_file",
)


# What the officer read before the approval.
FACTS = (
    "license_subject", "license_class", "license_type", "other_license_type", "service_request", "industrial_asset", "authority", "jurisdiction", "facility_activity", "requirement_status",
    "submitted_on", "decision_date", "expiry_date", "application_reference", "decision_document", "supporting_documents", "confirmed_cost", "currency", "cost_confirmation_file",
)


class EGIDLicenseComplianceRecord(Document):
    def validate(self):
        previous = self.get_doc_before_save() if not self.is_new() else None
        if not previous:
            if self.status == "Approved":
                frappe.throw(_("A licence is approved by its own step, and by an officer who did not prepare it."), frappe.PermissionError)
            self.created_by_user = frappe.session.user
        else:
            self.created_by_user = previous.created_by_user
        if not frappe.flags.egid_license_workflow_action:
            self.last_reviewed_by, self.last_reviewed_on = (previous.last_reviewed_by, previous.last_reviewed_on) if previous else (None, None)
            if previous and previous.status == "Approved" and any((self.get(field) or previous.get(field)) and self.has_value_changed(field) for field in FACTS):
                frappe.throw(_("An approved licence cannot change. Put it on hold, correct it and send it for approval again."), frappe.PermissionError)
        if previous and self.status == "Approved" and previous.status != "Approved":
            from egid_core.security import require_verification_officer
            require_verification_officer("license_document_approval")
        if previous and previous.status != self.status:
            if not getattr(frappe.flags, "egid_license_workflow_action", False):
                frappe.throw(_("تغيير حالة الترخيص يتم حصرياً من خلال مسار المراجعة المعتمد."), frappe.PermissionError)

        set_licence_type(self)
        if self.license_type == "Other" and not self.other_license_type:
            frappe.throw(_("يرجى تحديد نوع الترخيص أو الموافقة."))
        if self.service_request and not frappe.db.exists("EGID Service Request", self.service_request):
            frappe.throw(_("طلب الخدمة المرتبط غير موجود."))
        if self.industrial_asset and not frappe.db.exists("EGID Industrial Asset", self.industrial_asset):
            frappe.throw(_("الأصل الصناعي المرتبط غير موجود."))
        if self.responsibility == "External Approved Party":
            if not self.external_agreement_signed or not self.external_agreement_file:
                frappe.throw(_("لا يجوز إسناد العمل إلى جهة خارجية قبل توثيق الاتفاق المكتوب."))
            if not frappe.db.exists("File", {"file_url": self.external_agreement_file, "is_private": 1}):
                frappe.throw(_("يجب حفظ الاتفاق مع الجهة الخارجية كمرفق خاص."))
        if self.requirement_status in ("Not Required", "Deferred") and self.status not in ("Not Required", "On Hold"):
            frappe.throw(_("يجب أن تتوافق حالة السجل مع كونه غير مطلوب أو مؤجلاً."))
        if self.status == "Submitted" and not self.submitted_on:
            self.submitted_on = frappe.utils.nowdate()
        if self.status == "Approved":
            if not self.decision_date:
                self.decision_date = frappe.utils.nowdate()
            if not self.decision_document:
                frappe.throw(_("يلزم إرفاق مستند القرار قبل اعتماد الترخيص."))
        if self.confirmed_cost is not None and self.confirmed_cost < 0:
            frappe.throw(_("لا يمكن أن تكون التكلفة المؤكدة سالبة."))
        for fieldname in PRIVATE_EVIDENCE_FIELDS:
            file_url = self.get(fieldname)
            if file_url and not frappe.db.exists("File", {"file_url": file_url, "is_private": 1}):
                frappe.throw(_("يجب حفظ مستندات التراخيص والتكاليف كمرفقات خاصة."))
        if self.expiry_date and self.decision_date and frappe.utils.getdate(self.expiry_date) < frappe.utils.getdate(self.decision_date):
            frappe.throw(_("تاريخ الانتهاء لا يمكن أن يسبق تاريخ صدور القرار."))
