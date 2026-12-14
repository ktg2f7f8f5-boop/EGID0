import re

import frappe
from frappe.model.document import Document


EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
PHONE_PATTERN = re.compile(r"^\+?[0-9][0-9\s().-]{7,18}$")

PROTECTED_FIELDS = (
    "applicant_name",
    "company_name",
    "email",
    "phone",
    "preferred_channel",
    "privacy_consent",
    "consent_text",
    "consent_timestamp",
    "policy_version",
    "status_token_hash",
    "status",
    "identity_verified",
    "verification_method",
    "verification_reference",
    "target_user",
    "review_note",
    "reviewed_by",
    "reviewed_on",
    "approved_by",
    "approved_on",
    "suspended_by",
    "suspended_on",
)


class EGIDClientOnboarding(Document):
    def validate(self):
        self.applicant_name = (self.applicant_name or "").strip()
        self.company_name = (self.company_name or "").strip()
        self.email = (self.email or "").strip().lower()
        self.phone = (self.phone or "").strip()

        if len(self.applicant_name) < 2 or len(self.applicant_name) > 140:
            frappe.throw("يرجى إدخال اسم صحيح لا يتجاوز 140 حرفاً.")
        if len(self.company_name) > 140:
            frappe.throw("اسم الشركة لا يجب أن يتجاوز 140 حرفاً.")
        if not self.email and not self.phone:
            frappe.throw("يلزم إدخال بريد إلكتروني أو رقم هاتف واحد على الأقل.")
        if self.email and (len(self.email) > 140 or not EMAIL_PATTERN.fullmatch(self.email)):
            frappe.throw("صيغة البريد الإلكتروني غير صحيحة.")
        if self.phone and (len(self.phone) > 40 or not PHONE_PATTERN.fullmatch(self.phone)):
            frappe.throw("صيغة رقم الهاتف غير صحيحة.")
        if self.preferred_channel == "Email" and not self.email:
            frappe.throw("البريد الإلكتروني مطلوب لوسيلة التواصل المختارة.")
        if self.preferred_channel in ("Phone", "WhatsApp") and not self.phone:
            frappe.throw("رقم الهاتف مطلوب لوسيلة التواصل المختارة.")
        if not self.privacy_consent or not self.consent_text or not self.consent_timestamp or not self.policy_version:
            frappe.throw("يجب حفظ موافقة الخصوصية ونسختها وتوقيتها.")
        if not self.status_token_hash:
            frappe.throw("رمز متابعة الطلب غير موجود.")

        if self.is_new():
            if self.status not in (None, "", "Pending Review"):
                frappe.throw("يجب أن يبدأ طلب التسجيل بحالة Pending Review.")
            if self.identity_verified or self.target_user or self.approved_by or self.approved_on:
                frappe.throw("لا يمكن إدخال بيانات اعتماد أو حساب قبل المراجعة.")
            self.status = "Pending Review"
            self.identity_verified = 0
            return

        previous = self.get_doc_before_save()
        if previous and not getattr(frappe.flags, "egid_client_onboarding_workflow", False):
            changed = [
                fieldname for fieldname in PROTECTED_FIELDS
                if self.get(fieldname) != previous.get(fieldname)
            ]
            if changed:
                frappe.throw(
                    "بيانات التسجيل وقرارات التحقق والاعتماد لا تتغير إلا عبر إجراءات EGID المعتمدة."
                )

        if self.status == "Under Verification" and (not self.reviewed_by or not self.reviewed_on):
            frappe.throw("مرحلة التحقق تتطلب تسجيل المسؤول والتوقيت.")
        if self.status == "Approved":
            if not self.identity_verified or not self.target_user:
                frappe.throw("لا يمكن اعتماد الحساب دون إثبات التحقق وربط مستخدم محدد.")
            if not self.approved_by or not self.approved_on:
                frappe.throw("بيانات اعتماد الحساب غير مكتملة.")
        if self.status == "Rejected" and not (self.review_note or "").strip():
            frappe.throw("يجب تسجيل سبب رفض الطلب.")
        if self.status == "Suspended":
            if not (self.review_note or "").strip() or not self.suspended_by or not self.suspended_on:
                frappe.throw("تعليق الحساب يتطلب سبباً ومسؤولاً وتوقيتاً.")
