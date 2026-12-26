import frappe
from frappe import _
from frappe.model.document import Document


class EGIDProjectResponsibility(Document):
    def validate(self):
        if self.service_area == "Other" and not self.other_service_area:
            frappe.throw(_("حدد مجال الخدمة المخصص عند اختيار Other."))
        if self.other_service_area and self.service_area != "Other":
            frappe.throw(_("حدد مجال الخدمة Other قبل إدخال مجال مخصص."))

        for field in ("estimated_cost", "approved_cost"):
            value = self.get(field)
            if value is not None and value < 0:
                frappe.throw(_("لا يمكن تسجيل تكلفة سالبة."))

        if self.status == "Completed" and not self.completed_on:
            frappe.throw(_("يلزم تسجيل تاريخ الإتمام عند إغلاق بند المسؤولية كمكتمل."))
        if self.status == "Completed" and not self.completed_by:
            frappe.throw(_("يلزم تسجيل مسؤول التحقق الذي اعتمد إتمام بند المسؤولية."))
        if self.status != "Completed" and (self.completed_on or self.completed_by):
            frappe.throw(_("بيانات الاعتماد لا تستخدم إلا للبند المكتمل."))

        if self.responsibility == "External Approved Party":
            if not self.external_provider_name:
                frappe.throw(_("حدد اسم مقدم الخدمة الخارجي."))
            if not self.external_provider_verified:
                frappe.throw(_("لا يمكن إسناد العمل إلى جهة خارجية قبل اعتمادها والتحقق منها بواسطة EGID."))
            if not self.external_agreement_signed or not self.external_agreement_file:
                frappe.throw(_("يلزم وجود اتفاق مكتوب موقّع ومرفق قبل اعتماد الإسناد الخارجي."))

        if self.responsibility == "EGID" and self.status in ("In Progress", "Under Review", "Completed") and not self.assigned_user:
            frappe.throw(_("حدد الموظف المسؤول من EGID قبل بدء التنفيذ أو اعتماده."))

        if self.responsibility == "Client Internal Team" and self.status in ("In Progress", "Under Review", "Completed") and not self.client_responsible_name:
            frappe.throw(_("حدد مسؤول العميل الداخلي قبل بدء التنفيذ أو اعتماده."))

        if self.responsibility == "Deferred / Not Required":
            if self.status not in ("Not Started", "Deferred"):
                frappe.throw(_("البند المؤجل أو غير المطلوب لا يمكن تسجيله قيد التنفيذ أو مكتملاً."))
