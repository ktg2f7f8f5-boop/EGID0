import frappe
from frappe import _
from frappe.model.document import Document


class EGIDFinancePolicy(Document):
    def validate(self):
        from egid_core.security import require_system_manager
        require_system_manager("finance_policy_document_governance")
        previous = self.get_doc_before_save() if not self.is_new() else None
        if not frappe.flags.egid_finance_policy_action:
            decided = {"status": previous.status if previous else "Draft", "approved_by": previous.approved_by if previous else None, "approved_on": previous.approved_on if previous else None}
            if any(self.has_value_changed(field) if previous else self.get(field) for field in ("approved_by", "approved_on")) or self.status != decided["status"]:
                frappe.throw(_("A policy is approved or retired only by its own step, and by another administrator."), frappe.PermissionError)
        if previous and previous.status == "Retired":
            frappe.throw(_("A retired policy cannot change. Write a new version."))
        if not self.policy_code or not self.policy_name:
            frappe.throw(_("يلزم تحديد رمز السياسة واسمها."))
        if not self.policy_version or self.policy_version < 1:
            frappe.throw(_("رقم إصدار السياسة يجب أن يكون 1 أو أكثر."))
        duplicate_version = frappe.db.exists("EGID Finance Policy", {
            "policy_code": self.policy_code,
            "policy_version": self.policy_version,
            "name": ["!=", self.name or ""],
        })
        if duplicate_version:
            frappe.throw(_("رقم الإصدار مستخدم بالفعل لهذا الرمز؛ استخدم إصداراً جديداً."))
        if self.policy_basis not in ("Percentage", "Fixed Amount", "Rent Months"):
            frappe.throw(_("أساس قيمة السياسة غير معتمد."))
        if self.policy_value is None or self.policy_value < 0:
            frappe.throw(_("قيمة السياسة لا يمكن أن تكون سالبة أو فارغة."))
        if self.policy_basis == "Percentage" and self.policy_value > 100:
            frappe.throw(_("قيمة النسبة لا يمكن أن تتجاوز 100%."))
        if self.policy_basis == "Fixed Amount" and not self.currency:
            frappe.throw(_("يلزم تحديد العملة للسياسة ذات القيمة الثابتة."))
        if self.effective_to and self.effective_to < self.effective_from:
            frappe.throw(_("تاريخ نهاية السريان لا يمكن أن يسبق تاريخ بدايته."))
        if self.status == "Approved":
            if not self.approved_by or not self.approved_on:
                frappe.throw(_("اعتماد السياسة يتم حصرياً من إجراء الاعتماد المعتمد."))
            self._validate_no_approved_overlap()

        if previous and previous.status == "Approved":
            immutable_fields = (
                "policy_code", "policy_name", "policy_version", "policy_basis",
                "policy_value", "currency", "effective_from", "effective_to",
                "approved_by", "approved_on",
            )
            changed = [field for field in immutable_fields if previous.get(field) != self.get(field)]
            if changed:
                frappe.throw(_("السياسة المعتمدة غير قابلة للتعديل؛ أنشئ إصداراً جديداً بدلاً منها."))
            if self.status not in ("Approved", "Retired"):
                frappe.throw(_("لا يمكن إعادة السياسة المعتمدة إلى مسودة."))

    def _validate_no_approved_overlap(self):
        candidates = frappe.get_all(
            "EGID Finance Policy",
            filters={"policy_code": self.policy_code, "status": "Approved", "name": ["!=", self.name or ""]},
            fields=["name", "effective_from", "effective_to"],
        )
        current_start = frappe.utils.getdate(self.effective_from)
        current_end = frappe.utils.getdate(self.effective_to) if self.effective_to else None
        for candidate in candidates:
            other_start = frappe.utils.getdate(candidate.effective_from)
            other_end = frappe.utils.getdate(candidate.effective_to) if candidate.effective_to else None
            ends_before = current_end and current_end < other_start
            starts_after = other_end and current_start > other_end
            if not ends_before and not starts_after:
                frappe.throw(
                    _("توجد سياسة معتمدة أخرى برمز السياسة نفسه تتداخل فترة سريانها: {0}").format(candidate.name)
                )
