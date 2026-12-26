import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import get_time, getdate


STAFF_ROLES = {"System Manager", "EGID Owner", "EGID Project Manager", "EGID Verification Officer"}


class EGIDExpertAvailability(Document):
    def validate(self):
        user = frappe.session.user
        roles = set(frappe.get_roles(user))
        staff = bool(roles & STAFF_ROLES)
        previous = self.get_doc_before_save() if not self.is_new() else None

        if staff:
            from egid_core.security import require_expert_operations_staff
            require_expert_operations_staff("expert_availability_document_workflow")
        elif "EGID Expert" in roles:
            if roles.intersection({
                "EGID Client", "EGID Consultant", "EGID Owner", "System Manager",
                "EGID Project Manager", "EGID Verification Officer", "EGID Brokerage Officer",
                "EGID Finance Officer", "EGID Read Only Auditor",
                "EGID AI Operations Manager", "EGID AI Agent Supervisor",
            }):
                frappe.throw(_("حساب الخبير يحمل أدواراً متعارضة ولا يمكنه إدارة التوافر."), frappe.PermissionError)
        else:
            frappe.throw(_("إدارة التوافر متاحة للخبير المعتمد أو فريق EGID فقط."), frappe.PermissionError)
        if not staff and self.expert_user != user:
            frappe.throw(_("يمكن للخبير إدارة توافره الشخصي فقط."), frappe.PermissionError)
        if previous and not staff and previous.expert_user != user:
            frappe.throw(_("سجل التوافر لا يخص حساب الخبير الحالي."), frappe.PermissionError)

        profile = frappe.db.get_value(
            "EGID Expert Profile",
            {"provider_user": self.expert_user, "approval_status": "Approved"},
            "name",
        )
        if not profile or "EGID Expert" not in set(frappe.get_roles(self.expert_user)):
            frappe.throw(_("لا يمكن تسجيل التوافر إلا لخبير معتمد ومربوط بحسابه."))

        if self.start_time and self.end_time and get_time(self.end_time) <= get_time(self.start_time):
            frappe.throw(_("وقت نهاية التوافر يجب أن يكون بعد وقت البداية. قسّم الفترات العابرة لمنتصف الليل."))
        if self.valid_from and self.valid_until and getdate(self.valid_until) < getdate(self.valid_from):
            frappe.throw(_("تاريخ نهاية التوافر لا يمكن أن يسبق تاريخ بدايته."))
        if self.availability_notes and len(self.availability_notes) > 1000:
            frappe.throw(_("ملاحظات التوافر تتجاوز الحد المسموح."))

    def on_trash(self):
        frappe.throw(_("Expert availability records are retained for scheduling audit and cannot be deleted."), frappe.PermissionError)
