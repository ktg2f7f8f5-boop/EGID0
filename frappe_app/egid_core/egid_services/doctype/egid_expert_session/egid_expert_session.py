import frappe
from frappe import _
from frappe.model.document import Document


STAFF_ROLES = {"System Manager", "EGID Owner", "EGID Project Manager", "EGID Verification Officer"}
TRANSITIONS = {
    "Requested": {"Proposed", "Confirmed", "Cancelled"},
    "Proposed": {"Confirmed", "Rescheduled", "Cancelled"},
    "Confirmed": {"Rescheduled", "Cancelled", "Completed"},
    "Rescheduled": {"Confirmed", "Cancelled", "Completed"},
    "Cancelled": set(),
    "Completed": set(),
}


class EGIDExpertSession(Document):
    def validate(self):
        user = frappe.session.user
        roles = set(frappe.get_roles(user))
        staff = bool(roles & STAFF_ROLES)
        if staff:
            from egid_core.security import require_expert_operations_staff
            require_expert_operations_staff("expert_session_document_workflow")
        elif "EGID Client" in roles:
            from egid_core.security import require_egid_client
            require_egid_client("expert_session_document_request")
        elif "EGID Expert" in roles:
            if roles.intersection({
                "EGID Owner", "System Manager", "EGID Project Manager",
                "EGID Verification Officer", "EGID Brokerage Officer",
                "EGID Finance Officer", "EGID Read Only Auditor",
                "EGID Consultant", "EGID AI Operations Manager", "EGID AI Agent Supervisor",
            }):
                frappe.throw(_("حساب الخبير يحمل أدواراً متعارضة ولا يمكنه إدارة الجلسات."), frappe.PermissionError)
        previous = self.get_doc_before_save() if not self.is_new() else None

        if not self.service_request or not self.client_user:
            frappe.throw(_("يجب ربط الجلسة بطلب خدمة وعميل."))
        owner = frappe.db.get_value("EGID Service Request", self.service_request, "requested_by")
        if owner != self.client_user:
            frappe.throw(_("العميل المرتبط بالجلسة لا يطابق مالك طلب الخدمة."), frappe.PermissionError)

        if self.expert_user:
            if "EGID Expert" not in set(frappe.get_roles(self.expert_user)):
                frappe.throw(_("الحساب المسند إليه لا يحمل دور EGID Expert."))
            profile = frappe.db.get_value(
                "EGID Expert Profile",
                {"provider_user": self.expert_user, "approval_status": "Approved"},
                "name",
            )
            if not profile or self.expert_profile != profile:
                frappe.throw(_("لا يجوز إسناد الجلسة إلا إلى خبير معتمد ومربوط بحسابه."))

        if self.is_new():
            if "EGID Client" in roles:
                if self.client_user != user or self.expert_user or self.expert_profile:
                    frappe.throw(_("لا يمكن للعميل إسناد خبير أو إنشاء جلسة لعميل آخر."), frappe.PermissionError)
                if self.session_status != "Requested":
                    frappe.throw(_("تبدأ جلسة العميل بحالة Requested فقط."))
            elif not staff:
                frappe.throw(_("إنشاء جلسات الخبراء متاح للعميل المالك أو فريق EGID فقط."), frappe.PermissionError)
            return

        if staff:
            staff_immutable = ("service_request", "client_user")
            if any(previous.get(field) != self.get(field) for field in staff_immutable):
                frappe.throw(_("لا يمكن تغيير طلب الخدمة أو العميل المرتبط بالجلسة بعد إنشائها."), frappe.PermissionError)
        else:
            if "EGID Expert" not in roles or previous.expert_user != user or self.expert_user != user:
                frappe.throw(_("يمكن للخبير المعين فقط إدارة جلسته، ولا يمكنه تغيير الإسناد."), frappe.PermissionError)

            immutable = ("service_request", "client_user", "expert_profile")
            if any(previous.get(field) != self.get(field) for field in immutable):
                frappe.throw(_("لا يحق للخبير تغيير ارتباط الجلسة أو العميل أو ملف الاعتماد."), frappe.PermissionError)

        if previous.session_status != self.session_status:
            if self.session_status not in TRANSITIONS.get(previous.session_status, set()):
                frappe.throw(_("انتقال حالة الجلسة غير مسموح."))

    def on_trash(self):
        frappe.throw(_("Expert session records are retained for consultation and service audit and cannot be deleted."), frappe.PermissionError)
