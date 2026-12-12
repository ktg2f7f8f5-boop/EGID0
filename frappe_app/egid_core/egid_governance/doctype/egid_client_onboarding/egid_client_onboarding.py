import frappe
from frappe.model.document import Document


class EGIDClientOnboarding(Document):
    def validate(self):
        self.email = (self.email or "").strip().lower()
        self.phone = (self.phone or "").strip()
        if not self.email and not self.phone:
            frappe.throw("يلزم إدخال بريد إلكتروني أو رقم هاتف واحد على الأقل.")
        if self.status == "Approved":
            if not self.identity_verified or not self.target_user:
                frappe.throw("لا يمكن اعتماد الحساب دون إثبات التحقق وربط مستخدم محدد.")
            if not self.approved_by or not self.approved_on:
                frappe.throw("بيانات اعتماد الحساب غير مكتملة.")
        if self.status in ("Rejected", "Suspended") and not self.review_note:
            frappe.throw("يجب تسجيل سبب الرفض أو التعليق.")
