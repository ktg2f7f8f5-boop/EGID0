import frappe
from frappe import _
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
        user = frappe.session.user
        roles = set(frappe.get_roles(user))
        if self.is_new():
            from egid_core.security import require_project_manager
            require_project_manager("project_document_create")
        elif "EGID Project Manager" in roles:
            from egid_core.security import require_project_manager
            require_project_manager("project_document_update")
        elif frappe.flags.egid_project_client_action:
            from egid_core.security import require_owner_approver
            require_owner_approver("project_client_change")
            if any(self.has_value_changed(field.fieldname) for field in self.meta.fields if field.fieldtype not in frappe.model.table_fields and field.fieldname not in ("client_user", "last_status_note")):
                frappe.throw(_("This step changes the client account only."), frappe.PermissionError)
        elif getattr(frappe.flags, "egid_project_reference_action", False):
            from egid_core.security import (
                require_brokerage_operator, require_finance_operator,
                require_system_manager, require_verification_officer,
            )
            if "EGID Project Manager" in roles:
                require_project_manager("project_reference_update")
            elif "EGID Verification Officer" in roles:
                require_verification_officer("project_reference_update")
            elif "EGID Brokerage Officer" in roles:
                require_brokerage_operator("project_reference_update")
            elif "EGID Finance Officer" in roles:
                require_finance_operator("project_reference_update")
            elif "System Manager" in roles:
                require_system_manager("project_reference_update")
            else:
                frappe.throw(_("غير مصرح بتعديل روابط المشروع."), frappe.PermissionError)
        elif getattr(frappe.flags, "egid_project_workflow_action", False):
            from egid_core.security import require_verification_officer, require_project_manager
            if "EGID Verification Officer" in roles:
                require_verification_officer("project_workflow_update")
            else:
                require_project_manager("project_workflow_update")
        elif getattr(frappe.flags, "egid_project_responsibility_action", False):
            from egid_core.security import require_verification_officer, require_project_manager
            if "EGID Verification Officer" in roles:
                require_verification_officer("project_responsibility_update")
            else:
                require_project_manager("project_responsibility_update")
        elif getattr(frappe.flags, "egid_project_milestone_action", False):
            from egid_core.security import require_verification_officer, require_project_manager
            if "EGID Verification Officer" in roles:
                require_verification_officer("project_milestone_update")
            else:
                require_project_manager("project_milestone_update")
        elif getattr(frappe.flags, "egid_project_domain_owner_action", False):
            from egid_core.security import require_project_manager
            require_project_manager("project_domain_assignment")
        else:
            frappe.throw(_("تعديل المشروع متاح لمدير المشروع أو من خلال إجراء مراجعة مخول."), frappe.PermissionError)

        from egid_core.security import validate_project_assignee
        if self.is_new() and self.project_manager:
            validate_project_assignee(
                self.project_manager, {"EGID Project Manager"}, "project_manager_initial_assignment"
            )
        if self.estimated_investment is not None and self.estimated_investment < 0:
            frappe.throw(_("لا يمكن أن تكون قيمة الاستثمار التقديرية سالبة."))

        if self.target_completion_date and self.target_start_date:
            if frappe.utils.getdate(self.target_completion_date) < frappe.utils.getdate(self.target_start_date):
                frappe.throw(_("تاريخ الإنجاز المستهدف لا يمكن أن يسبق تاريخ البدء المستهدف."))

        if self.actual_completion_date and self.actual_start_date:
            if frappe.utils.getdate(self.actual_completion_date) < frappe.utils.getdate(self.actual_start_date):
                frappe.throw(_("تاريخ الإنجاز الفعلي لا يمكن أن يسبق تاريخ البدء الفعلي."))

        if self.project_status == "Completed" and not self.actual_completion_date:
            frappe.throw(_("يلزم تسجيل تاريخ الإنجاز الفعلي قبل إغلاق المشروع كمكتمل."))

        if self.project_status in ("Cancelled", "Archived") and not self.last_status_note:
            frappe.throw(_("يلزم تسجيل مبرر قبل إلغاء المشروع أو أرشفته."))

        seen = set()
        for row in self.references or []:
            doctype = REFERENCE_DOCTYPES.get(row.reference_type)
            if not doctype:
                frappe.throw(_("نوع السجل المرتبط غير معتمد ضمن مراجع المشروع."))
            if not row.reference_name or not frappe.db.exists(doctype, row.reference_name):
                frappe.throw(_("السجل المرتبط غير موجود: {0}").format(row.reference_name or ""))
            key = (doctype, row.reference_name)
            if key in seen:
                frappe.throw(_("لا يمكن ربط السجل نفسه بالمشروع أكثر من مرة."))
            seen.add(key)

        previous = self.get_doc_before_save() if not self.is_new() else None
        if self.is_new():
            # Set before the flow checks: a new project is always a draft.
            self.project_owner = frappe.session.user
            self.project_status = "Draft"
        from egid_core.classification import normalize_location
        normalize_location(self)
        from egid_core.api.v1.projects import STAGE_ORDER
        from egid_core.egid_projects import project_flow
        project_flow.validate(self, previous, STAGE_ORDER)
        previous_milestones = {
            row.name: row for row in (previous.milestones or [])
        } if previous else {}
        previous_responsibilities = {
            row.name: row for row in (previous.responsibilities or [])
        } if previous else {}
        from egid_core.security import validate_project_assignee
        for responsibility in self.responsibilities or []:
            for field in ("external_agreement_file", "supporting_document"):
                file_url = responsibility.get(field)
                if file_url and not frappe.db.exists("File", {"file_url": file_url, "is_private": 1}):
                    frappe.throw(_("Project documents must be private files."))
            if responsibility.responsibility == "EGID":
                validate_project_assignee(
                    responsibility.assigned_user,
                    {"EGID Project Manager", "EGID Verification Officer", "EGID Brokerage Officer", "EGID Finance Officer"},
                    "project_responsibility_assignee",
                )
            elif responsibility.assigned_user:
                frappe.throw(_("لا يجوز إسناد مستخدم داخلي عندما تكون المسؤولية على العميل أو جهة خارجية أو مؤجلة."))
            if (
                responsibility.responsibility == "Client Internal Team"
                and responsibility.status in ("In Progress", "Under Review", "Completed")
                and not responsibility.client_responsible_name
            ):
                frappe.throw(_("يرجى تحديد مسؤول فريق العميل الداخلي قبل بدء التنفيذ."))
            if responsibility.responsibility == "External Approved Party":
                if not responsibility.external_provider_verified or not responsibility.external_agreement_signed or not responsibility.external_agreement_file:
                    frappe.throw(_("لا يجوز بدء الجهة الخارجية قبل التحقق وتوقيع الاتفاق المكتوب."))
                if not frappe.db.exists("File", {"file_url": responsibility.external_agreement_file, "is_private": 1}):
                    frappe.throw(_("يجب حفظ اتفاق الجهة الخارجية كمرفق خاص."))
            if responsibility.requirement_status in ("Not Required", "Deferred") and responsibility.responsibility != "Deferred / Not Required":
                frappe.throw(_("يجب أن تتوافق حالة المتطلب مع جهة المسؤولية المؤجلة أو غير المطلوبة."))
            if responsibility.responsibility == "Deferred / Not Required" and responsibility.requirement_status not in ("Not Required", "Deferred"):
                frappe.throw(_("لا يمكن تأجيل مسؤولية لمتطلب مطلوب أو اختياري."))
            old_responsibility = previous_responsibilities.get(responsibility.name)
            status_changed = not old_responsibility or old_responsibility.status != responsibility.status
            if status_changed and responsibility.status == "Completed":
                if not getattr(frappe.flags, "egid_project_responsibility_action", False):
                    frappe.throw(_("اعتماد إتمام بند المسؤولية يتم حصرياً من خلال إجراء المراجعة المعتمد."), frappe.PermissionError)
                from egid_core.security import require_verification_officer
                require_verification_officer("project_responsibility_completion")
                if not responsibility.completed_by:
                    responsibility.completed_by = frappe.session.user
            elif status_changed and (
                old_responsibility or responsibility.status not in ("Not Started", "Deferred")
            ):
                if not getattr(frappe.flags, "egid_project_responsibility_action", False):
                    frappe.throw(_("تغيير حالة بند المسؤولية يتم حصرياً من خلال إجراء دورة العمل المعتمد."), frappe.PermissionError)
                from egid_core.security import require_project_manager
                require_project_manager("project_responsibility_workflow")
                responsibility.completed_by = None

        for milestone in self.milestones or []:
            if milestone.responsible_user:
                validate_project_assignee(
                    milestone.responsible_user,
                    {"System Manager", "EGID Project Manager", "EGID Verification Officer", "EGID Brokerage Officer", "EGID Finance Officer"},
                    "project_milestone_assignee",
                )
            if milestone.status == "Completed" and not milestone.completed_on:
                frappe.throw(_("يلزم تسجيل تاريخ إتمام كل مرحلة مكتملة."))
            if milestone.status != "Completed" and milestone.completed_on:
                frappe.throw(_("تاريخ الإتمام لا يستخدم إلا للمرحلة المكتملة."))
            old_milestone = previous_milestones.get(milestone.name)
            if old_milestone and old_milestone.status != milestone.status:
                if not getattr(frappe.flags, "egid_project_milestone_action", False):
                    frappe.throw(_("تغيير حالة المعلم يتم حصرياً من خلال إجراء دورة العمل المعتمد."), frappe.PermissionError)
                if milestone.status == "Completed":
                    from egid_core.security import require_verification_officer
                    require_verification_officer("project_milestone_document_completion")
                    if not milestone.completed_by:
                        milestone.completed_by = frappe.session.user
                else:
                    from egid_core.security import require_project_manager
                    require_project_manager("project_milestone_document_workflow")
                    milestone.completed_by = None

        if not self.is_new():
            if previous and (
                self.project_status != previous.project_status
                or self.project_stage != previous.project_stage
            ):
                if not getattr(frappe.flags, "egid_project_workflow_action", False):
                    frappe.throw(_("تغيير حالة المشروع أو مرحلته يتم حصرياً من خلال إجراءات دورة العمل المعتمدة."))
                delivery_approval = (
                    self.project_status == "Completed" and previous.project_status != "Completed"
                ) or (
                    self.project_stage == "Closed" and previous.project_stage != "Closed"
                )
                if delivery_approval:
                    from egid_core.security import require_verification_officer
                    require_verification_officer("project_document_delivery_approval")
                else:
                    from egid_core.security import require_project_manager
                    require_project_manager("project_document_workflow_change")
            if previous and self.project_manager != previous.project_manager:
                if not getattr(frappe.flags, "egid_project_manager_assignment_action", False):
                    frappe.throw(_("تغيير مدير المشروع يتم حصرياً من خلال إجراء الإسناد المعتمد."), frappe.PermissionError)
                validate_project_assignee(
                    self.project_manager, {"EGID Project Manager"}, "project_manager_assignment"
                )
            if previous and (
                self.brokerage_officer != previous.brokerage_officer
                or self.finance_officer != previous.finance_officer
            ):
                if not getattr(frappe.flags, "egid_project_domain_owner_action", False):
                    frappe.throw(_("تغيير مسؤولي الوساطة والمالية يتم حصرياً من خلال إجراء الإسناد المعتمد."))
