import frappe
from frappe.model.document import Document


# Dynamic Link fields store canonical Frappe DocType names. Keep legacy
# short labels accepted at API boundaries, but validate both representations.
REFERENCE_DOCTYPES = {
    "Service Request": "EGID Service Request",
    "Industrial Asset": "EGID Industrial Asset",
    "License Compliance Record": "EGID License Compliance Record",
    "Brokerage Case": "EGID Brokerage Case",
    "Brokerage Mandate": "EGID Brokerage Mandate",
    "Brokerage Deal": "EGID Brokerage Deal",
    "Asset Inquiry": "EGID Asset Inquiry",
    "EGID Service Request": "EGID Service Request",
    "EGID Industrial Asset": "EGID Industrial Asset",
    "EGID License Compliance Record": "EGID License Compliance Record",
    "EGID Brokerage Case": "EGID Brokerage Case",
    "EGID Brokerage Mandate": "EGID Brokerage Mandate",
    "EGID Brokerage Deal": "EGID Brokerage Deal",
    "EGID Asset Inquiry": "EGID Asset Inquiry",
    "CRM Lead": "CRM Lead",
    "CRM Deal": "CRM Deal",
    "CRM Organization": "CRM Organization",
    "Sales Invoice": "Sales Invoice",
    "Purchase Invoice": "Purchase Invoice",
    "Payment Entry": "Payment Entry",
    "Task": "Task",
    "Event": "Event",
}


class EGIDProject(Document):
    def validate(self):
        if self.estimated_investment is not None and self.estimated_investment < 0:
            frappe.throw("لا يمكن أن تكون قيمة الاستثمار التقديرية سالبة.")

        if self.target_completion_date and self.target_start_date:
            if self.target_completion_date < self.target_start_date:
                frappe.throw("تاريخ الإنجاز المستهدف لا يمكن أن يسبق تاريخ البدء المستهدف.")

        if self.actual_completion_date and self.actual_start_date:
            if self.actual_completion_date < self.actual_start_date:
                frappe.throw("تاريخ الإنجاز الفعلي لا يمكن أن يسبق تاريخ البدء الفعلي.")

        if self.project_status == "Completed" and not self.actual_completion_date:
            frappe.throw("يلزم تسجيل تاريخ الإنجاز الفعلي قبل إغلاق المشروع كمكتمل.")

        if self.project_status in ("Cancelled", "Archived") and not self.last_status_note:
            frappe.throw("يلزم تسجيل مبرر قبل إلغاء المشروع أو أرشفته.")

        seen = set()
        for row in self.references or []:
            doctype = REFERENCE_DOCTYPES.get(row.reference_type)
            if not doctype:
                frappe.throw("نوع السجل المرتبط غير معتمد ضمن مراجع المشروع.")
            if not row.reference_name or not frappe.db.exists(doctype, row.reference_name):
                frappe.throw("السجل المرتبط غير موجود: {0}".format(row.reference_name or ""))
            key = (doctype, row.reference_name)
            if key in seen:
                frappe.throw("لا يمكن ربط السجل نفسه بالمشروع أكثر من مرة.")
            seen.add(key)

        for milestone in self.milestones or []:
            if milestone.status == "Completed" and not milestone.completed_on:
                frappe.throw("يلزم تسجيل تاريخ إتمام كل مرحلة مكتملة.")
            if milestone.status != "Completed" and milestone.completed_on:
                frappe.throw("تاريخ الإتمام لا يستخدم إلا للمرحلة المكتملة.")

        if self.is_new():
            self.project_owner = frappe.session.user
            self.project_status = "Draft"
        else:
            previous = self.get_doc_before_save()
            if previous and (
                self.project_status != previous.project_status
                or self.project_stage != previous.project_stage
            ):
                if not getattr(frappe.flags, "egid_project_workflow_action", False):
                    frappe.throw("تغيير حالة المشروع أو مرحلته يتم حصرياً من خلال إجراءات دورة العمل المعتمدة.")
            if previous and (
                self.brokerage_officer != previous.brokerage_officer
                or self.finance_officer != previous.finance_officer
            ):
                if not getattr(frappe.flags, "egid_project_domain_owner_action", False):
                    frappe.throw("تغيير مسؤولي الوساطة والمالية يتم حصرياً من خلال إجراء الإسناد المعتمد.")
