import frappe
from frappe.model.document import Document

CONSENT_TEXT = "أوافق على حفظ رقم الهاتف وموعد التواصل للرد على طلبي، وفق سياسة الخصوصية وقانون حماية البيانات رقم 151 لسنة 2020."
PROVIDER_ACK = "إذا اخترت جهة خارجية: أفهم أنها لن تبدأ العمل قبل توقيع اتفاق مكتوب بيني وبينها."
PRIVACY_POLICY_VERSION = "2026-12-12"


class EGIDServiceRequest(Document):
    def validate(self):
        if not self.contact_phone and not self.contact_email:
            frappe.throw("يرجى إدخال رقم هاتف أو بريد إلكتروني واحد على الأقل.")
        if not self.contact_data_consent:
            frappe.throw("يلزم تسجيل الموافقة الصريحة على حفظ بيانات التواصل للرد على الطلب.")
        if self.service_catalog_item:
            service = frappe.get_doc("EGID Service Catalog Item", self.service_catalog_item)
            if service.publication_status != "Published":
                frappe.throw("لا يمكن طلب خدمة غير منشورة.")
            if service.availability_status not in ("متاحة", "متاحة بشروط", "إحالة إلى مقدم خارجي معتمد"):
                frappe.throw("الخدمة غير متاحة لاستقبال الطلبات حالياً.")
        if self.external_provider_selected and self.status == "In Progress":
            if not self.external_provider_agreement_signed or not self.provider_agreement_file:
                frappe.throw("لا يجوز بدء العمل لدى جهة خارجية قبل توقيع وإرفاق الاتفاق المكتوب.")
        if self.external_provider_agreement_signed and not self.provider_agreement_file:
            frappe.throw("يلزم إرفاق نسخة الاتفاق المكتوب قبل اعتماد توقيعه.")
        if self.service_cost_confirmed:
            if not self.service_cost or self.service_cost <= 0:
                frappe.throw("يجب تحديد تكلفة صحيحة قبل تأكيدها كتابياً.")
            if not self.service_cost_confirmation_file:
                frappe.throw("يلزم إرفاق مستند تأكيد التكلفة المكتوب.")
            if not self.service_cost_confirmed_on:
                self.service_cost_confirmed_on = frappe.utils.now_datetime()
        self.consultation_fee_rate = 15 if self.request_type == "Consultation" else 0
        previous = self.get_doc_before_save() if not self.is_new() else None
        if previous and not getattr(frappe.flags, "egid_consultation_payment_action", False):
            protected = (
                "consultation_amount_paid", "consultation_remaining_balance",
                "consultation_payment_status", "consultation_payment_reviewed_by",
                "consultation_payment_reviewed_on", "consultation_payment_review_note",
            )
            if any(getattr(previous, field) != getattr(self, field) for field in protected):
                frappe.throw("Consultation settlement summaries can only be changed by the finance workflow.", frappe.PermissionError)
        if previous and not getattr(frappe.flags, "egid_finance_approval_action", False):
            protected_approvals = (
                "finance_review_status", "finance_reviewed_by", "finance_reviewed_on",
                "finance_review_note", "owner_approval_status", "owner_approved_by",
                "owner_approved_on", "owner_approval_note",
            )
            if any(getattr(previous, field) != getattr(self, field) for field in protected_approvals):
                frappe.throw("Financial review and owner disclosure approvals can only be changed through the controlled EGID approval workflow.", frappe.PermissionError)
        if self.request_type == "Consultation":
            self.consultation_duration_minutes = 60
            if not self.consultation_fee_currency:
                self.consultation_fee_currency = "EGP"
            if self.consultation_fee_currency not in ("EGP", "USD", "EUR"):
                frappe.throw("Consultation fee currency is invalid.")
            if (self.consultation_amount_paid or 0) < 0 or (self.consultation_remaining_balance or 0) < 0:
                frappe.throw("Consultation payment summary cannot be negative.")
            if self.consultation_appointment_status in ("Requested", "Awaiting Payment Review", "Confirmed") and not self.requested_consultation_datetime:
                frappe.throw("يجب تحديد التاريخ والوقت المطلوبين للاستشارة.")
            if self.consultation_appointment_status == "Confirmed":
                fee_amount = frappe.utils.flt(self.consultation_fee_amount)
                amount_paid = frappe.utils.flt(self.consultation_amount_paid)
                remaining_balance = frappe.utils.flt(self.consultation_remaining_balance)
                if (
                    self.consultation_payment_status != "Paid"
                    or self.finance_review_status != "Approved"
                    or not self.finance_reviewed_by
                    or fee_amount <= 0
                    or amount_paid < fee_amount
                    or remaining_balance > 0
                    or not self.consultation_event
                ):
                    frappe.throw("لا يمكن تأكيد موعد الاستشارة قبل سداد كامل الرسوم واعتماد المطابقة المالية وإنشاء حدث التقويم.")
        elif self.consultation_appointment_status not in (None, "", "Not Requested"):
            frappe.throw("حقول حجز الاستشارة متاحة لطلبات الاستشارة فقط.")
        if self.is_new():
            self.consultation_amount_paid = 0
            self.consultation_remaining_balance = 0
            self.consultation_payment_status = "Not Required"
            self.consultation_payment_reviewed_by = None
            self.consultation_payment_reviewed_on = None
            self.status = "Received"
            self.requested_by = frappe.session.user
            self.consent_text = CONSENT_TEXT
            self.consent_timestamp = frappe.utils.now_datetime()
            self.privacy_policy_version = PRIVACY_POLICY_VERSION
            self.consent_purpose = "الرد على الطلب والتواصل بشأنه فقط"
            self.provider_agreement_acknowledgment = PROVIDER_ACK
            self.external_provider_agreement_signed = 0

    def before_insert(self):
        if frappe.session.user == "Guest":
            frappe.throw("يلزم تسجيل الدخول لإرسال الطلب في هذه المرحلة.", frappe.PermissionError)

    def on_trash(self):
        frappe.throw("Service request records are retained for financial and operational audit and cannot be deleted.", frappe.PermissionError)
