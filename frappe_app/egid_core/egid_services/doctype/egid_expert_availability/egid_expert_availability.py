import frappe
from frappe.model.document import Document
from frappe.utils import get_time, getdate


class EGIDExpertAvailability(Document):
    def validate(self):
        if self.start_time and self.end_time and get_time(self.end_time) <= get_time(self.start_time):
            frappe.throw("وقت نهاية التوافر يجب أن يكون بعد وقت البداية. قسّم الفترات العابرة لمنتصف الليل.")
        if self.valid_from and self.valid_until and getdate(self.valid_until) < getdate(self.valid_from):
            frappe.throw("تاريخ نهاية التوافر لا يمكن أن يسبق تاريخ بدايته.")
        if self.availability_notes and len(self.availability_notes) > 1000:
            frappe.throw("ملاحظات التوافر تتجاوز الحد المسموح.")
