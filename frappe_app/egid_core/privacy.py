"""Versioned consent snapshots for EGID customer contact workflows."""
import frappe


PRIVACY_POLICY_VERSION = "2026-12-14"
CONTACT_CONSENT_PURPOSE_AR = "الرد على الاستفسار أو الطلب ومتابعته والتنسيق بشأنه فقط، دون استخدام البيانات للتسويق."
CONTACT_CONSENT_TEXT = (
    "أوافق على جمع وحفظ بيانات التواصل التي أدخلتها (الاسم ورقم الهاتف والبريد الإلكتروني واسم المنشأة إن وجد) "
    "واستخدامها حصراً للرد على هذا الاستفسار أو الطلب ومتابعته والتنسيق بشأنه، وفق سياسة خصوصية EGID "
    "الإصدار 1.0 وأحكام قانون حماية البيانات الشخصية المصري رقم 151 لسنة 2020. "
    "لا تشمل هذه الموافقة الرسائل التسويقية.\n\n"
    "I consent to EGID collecting and storing the contact details I provide (name, phone, email and company, if any) "
    "solely to respond to and follow up on this inquiry or request, in accordance with EGID Privacy Policy version 2026-12-14 "
    "and Egypt's Personal Data Protection Law No. 151 of 2020. This consent does not cover marketing communications."
)


def build_contact_data_consent_snapshot():
    """Return an immutable, versioned snapshot after an explicit customer opt-in."""
    return {
        "contact_data_consent": 1,
        "consent_text": CONTACT_CONSENT_TEXT,
        "consent_timestamp": frappe.utils.now_datetime(),
        "privacy_policy_version": PRIVACY_POLICY_VERSION,
        "consent_purpose": CONTACT_CONSENT_PURPOSE_AR,
    }
