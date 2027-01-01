import frappe
from frappe import _
from frappe.model.document import Document

PROVIDER_ACK = "إذا اخترت جهة خارجية: أفهم أنها لن تبدأ العمل قبل توقيع اتفاق مكتوب بيني وبينها."


class EGIDServiceRequest(Document):
    def validate(self):
        user = frappe.session.user
        roles = set(frappe.get_roles(user))
        if self.is_new():
            from egid_core.security import require_requester
            require_requester("service_request_document_create")
            if self.buyer_type == "Company" and not (self.company_name or "").strip():
                frappe.throw(_("Write the company name."))
        else:
            from egid_core.security import (
                require_brokerage_operator, require_finance_operator,
                require_owner_approver, require_project_manager, require_system_manager,
            )
            from egid_core.api.v1.requests import CLIENT_EDITABLE

            action_fields = {
                "egid_service_request_workflow_action": {
                    "status", "assigned_to", "follow_up_event",
                },
                "egid_service_request_agreement_action": {
                    "provider_agreement_file", "provider_agreement_reference",
                    "provider_agreement_signed_on", "external_provider_agreement_signed",
                },
                "egid_service_request_finance_action": {
                    "service_cost", "service_cost_confirmation_file",
                    "service_cost_confirmed", "service_cost_confirmed_on", "money_entered_by",
                },
                "egid_consultation_payment_action": {
                    "requested_consultation_datetime", "consultation_duration_minutes", "consultation_event", "money_entered_by",
                    "consultation_appointment_status", "consultation_payment_status",
                    "consultation_remaining_balance", "consultation_amount_paid",
                    "consultation_fee_amount", "consultation_fee_currency",
                    "consultation_due_date", "consultation_fee_rate",
                    "consultation_payment_reviewed_by", "consultation_payment_reviewed_on",
                    "consultation_payment_review_note",
                },
                "egid_consultation_appointment_action": {
                    "consultation_event", "consultation_appointment_status",
                    "consultation_duration_minutes",
                },
                "egid_finance_approval_action": {
                    "finance_review_status", "finance_reviewed_by", "finance_reviewed_on",
                    "finance_review_note", "owner_approval_status", "owner_approved_by",
                    "owner_approved_on", "owner_approval_note",
                    "consultation_payment_reviewed_by", "consultation_payment_reviewed_on",
                    "consultation_payment_review_note",
                },
                "egid_service_request_project_link_action": {"project_reference"},
                "egid_service_request_cancel_action": {"status"},
                "egid_service_request_client_edit_action": set(CLIENT_EDITABLE),
                "egid_service_request_private_upload_action": {
                    "provider_agreement_file", "service_cost_confirmation_file",
                },
            }
            active_actions = {
                name: fields for name, fields in action_fields.items()
                if getattr(frappe.flags, name, False)
            }
            if not active_actions:
                frappe.throw(_("تعديل طلب الخدمة متاح حصرياً عبر إجراءات EGID المعتمدة."), frappe.PermissionError)

            if "egid_service_request_workflow_action" in active_actions:
                if "EGID Project Manager" in roles:
                    require_project_manager("service_request_document_workflow")
                elif "EGID Brokerage Officer" in roles:
                    require_brokerage_operator("service_request_document_workflow")
                elif "System Manager" in roles:
                    require_system_manager("service_request_document_workflow")
                else:
                    frappe.throw(_("غير مصرح بتحديث دورة طلب الخدمة."), frappe.PermissionError)
            if "egid_service_request_agreement_action" in active_actions:
                if "EGID Project Manager" in roles:
                    require_project_manager("service_request_agreement_document")
                elif "System Manager" in roles:
                    require_system_manager("service_request_agreement_document")
                else:
                    frappe.throw(_("غير مصرح باعتماد اتفاق الجهة الخارجية."), frappe.PermissionError)
            if "egid_service_request_finance_action" in active_actions:
                require_finance_operator("service_request_cost_document")
            if "egid_consultation_payment_action" in active_actions:
                if "EGID Client" in roles:
                    from egid_core.security import require_egid_client
                    require_egid_client("consultation_request_document")
                elif "EGID Finance Officer" in roles:
                    require_finance_operator("consultation_payment_document")
                else:
                    frappe.throw(_("غير مصرح بتعديل سجل دفعات الاستشارة."), frappe.PermissionError)
            if "egid_consultation_appointment_action" in active_actions:
                if "EGID Project Manager" in roles:
                    require_project_manager("consultation_appointment_document")
                elif "System Manager" in roles:
                    require_system_manager("consultation_appointment_document")
                else:
                    frappe.throw(_("غير مصرح بتأكيد موعد الاستشارة."), frappe.PermissionError)
            if "egid_finance_approval_action" in active_actions:
                if "EGID Finance Officer" in roles:
                    require_finance_operator("service_request_finance_approval_document")
                elif "EGID Owner" in roles:
                    require_owner_approver("service_request_owner_approval_document")
                else:
                    frappe.throw(_("غير مصرح بمراجعة الإفصاح المالي."), frappe.PermissionError)
            if "egid_service_request_cancel_action" in active_actions:
                from egid_core.security import require_egid_client
                before = self.get_doc_before_save()
                if (require_egid_client("service_request_cancellation") != self.requested_by
                        or before.status != "Received" or self.status != "Cancelled"):
                    frappe.throw(_("You can cancel only your own request, before its review starts."), frappe.PermissionError)
            if "egid_service_request_client_edit_action" in active_actions:
                from egid_core.security import require_egid_client
                if require_egid_client("service_request_client_edit") != self.requested_by or self.get_doc_before_save().status != "Received":
                    frappe.throw(_("You can edit only your own request, before its review starts."), frappe.PermissionError)
            if "egid_service_request_project_link_action" in active_actions:
                require_project_manager("service_request_project_link_document")

            previous = self.get_doc_before_save()
            if previous:
                changed = {
                    field.fieldname for field in self.meta.fields
                    if field.fieldname and previous.get(field.fieldname) != self.get(field.fieldname)
                }
                allowed = set().union(*active_actions.values())
                if changed - allowed:
                    frappe.throw(
                        _("يتضمن التعديل حقولاً خارج نطاق الإجراء المخول: {0}").format(
                            ", ".join(sorted(changed - allowed))
                        ),
                        frappe.PermissionError,
                    )

                if "egid_service_request_private_upload_action" in active_actions:
                    from egid_core.security import has_conflicted_egid_roles
                    if has_conflicted_egid_roles(roles):
                        frappe.throw(
                            _("Conflicted roles cannot upload service-request files."),
                            frappe.PermissionError,
                        )
                    if "service_cost_confirmation_file" in changed:
                        require_finance_operator()
                    if "provider_agreement_file" in changed:
                        staff_roles = {
                            "System Manager", "EGID Owner",
                            "EGID Project Manager", "EGID Brokerage Officer",
                        }
                        if not roles.intersection(staff_roles):
                            frappe.throw(
                                _("Not permitted to change provider_agreement_file."),
                                frappe.PermissionError,
                            )

        if not self.contact_phone and not self.contact_email:
            frappe.throw(_("يرجى إدخال رقم هاتف أو بريد إلكتروني واحد على الأقل."))
        if not self.contact_data_consent:
            frappe.throw(_("يلزم تسجيل الموافقة الصريحة على حفظ بيانات التواصل للرد على الطلب."))
        if self.is_new():
            # Snapshot the customer's explicit opt-in before validating its immutable fields.
            # Never synthesize consent when the checkbox is absent or unchecked.
            from egid_core.privacy import build_contact_data_consent_snapshot
            self.update(build_contact_data_consent_snapshot())
            self.status = "Received"
            self.requested_by = user
            self.provider_agreement_acknowledgment = PROVIDER_ACK
            self.external_provider_agreement_signed = 0
        if not all((
            self.consent_text, self.consent_timestamp,
            self.privacy_policy_version, self.consent_purpose,
        )):
            frappe.throw(_("يلزم حفظ نسخة الموافقة وتوقيتها والغرض منها وإصدار سياسة الخصوصية."))
        if self.is_new():
            from egid_core.privacy import PRIVACY_POLICY_VERSION
            if self.privacy_policy_version != PRIVACY_POLICY_VERSION:
                frappe.throw(_("يجب استخدام إصدار سياسة الخصوصية الحالي عند إنشاء الطلب."))
        # Asked once, so a service that is stopped later does not block the work on the requests that are open.
        if self.service_catalog_item and (self.is_new() or self.has_value_changed("service_catalog_item")):
            service = frappe.get_doc("EGID Service Catalog Item", self.service_catalog_item)
            if service.publication_status != "Published":
                frappe.throw(_("لا يمكن طلب خدمة غير منشورة."))
            if service.availability_status not in ("متاحة", "متاحة بشروط", "إحالة إلى مقدم خارجي معتمد"):
                frappe.throw(_("الخدمة غير متاحة لاستقبال الطلبات حالياً."))
        if self.is_new():
            self._validate_product_quotation()
        if self.external_provider_selected and self.status == "In Progress":
            if not self.external_provider_agreement_signed or not self.provider_agreement_file:
                frappe.throw(_("لا يجوز بدء العمل لدى جهة خارجية قبل توقيع وإرفاق الاتفاق المكتوب."))
        if self.external_provider_agreement_signed and not self.provider_agreement_file:
            frappe.throw(_("يلزم إرفاق نسخة الاتفاق المكتوب قبل اعتماد توقيعه."))
        if self.service_cost_confirmed:
            if not self.service_cost or self.service_cost <= 0:
                frappe.throw(_("يجب تحديد تكلفة صحيحة قبل تأكيدها كتابياً."))
            if not self.service_cost_confirmation_file:
                frappe.throw(_("يلزم إرفاق مستند تأكيد التكلفة المكتوب."))
            if not self.service_cost_confirmed_on:
                self.service_cost_confirmed_on = frappe.utils.now_datetime()
        self.consultation_fee_rate = 15 if self.request_type == "Consultation" else 0
        previous = self.get_doc_before_save() if not self.is_new() else None
        if previous and not getattr(frappe.flags, "egid_consultation_payment_action", False):
            protected = (
                "consultation_amount_paid", "consultation_remaining_balance",
                "consultation_payment_status",
            )
            if any(getattr(previous, field) != getattr(self, field) for field in protected):
                frappe.throw(_("Consultation settlement summaries can only be changed by the finance workflow."), frappe.PermissionError)
        if previous and not (
            getattr(frappe.flags, "egid_consultation_payment_action", False)
            or getattr(frappe.flags, "egid_finance_approval_action", False)
        ):
            protected_payment_review = (
                "consultation_payment_reviewed_by",
                "consultation_payment_reviewed_on",
                "consultation_payment_review_note",
            )
            if any(getattr(previous, field) != getattr(self, field) for field in protected_payment_review):
                frappe.throw(_("Consultation payment review fields can only be changed by the finance workflow."), frappe.PermissionError)
        if previous and not getattr(frappe.flags, "egid_finance_approval_action", False):
            protected_approvals = (
                "finance_review_status", "finance_reviewed_by", "finance_reviewed_on",
                "finance_review_note", "owner_approval_status", "owner_approved_by",
                "owner_approved_on", "owner_approval_note",
            )
            if any(getattr(previous, field) != getattr(self, field) for field in protected_approvals):
                frappe.throw(_("Financial review and owner disclosure approvals can only be changed through the controlled EGID approval workflow."), frappe.PermissionError)
        if self.request_type == "Consultation":
            self.consultation_duration_minutes = 60
            if not self.consultation_fee_currency:
                self.consultation_fee_currency = "EGP"
            if self.consultation_fee_currency not in ("EGP", "USD", "EUR"):
                frappe.throw(_("Consultation fee currency is invalid."))
            if (self.consultation_amount_paid or 0) < 0 or (self.consultation_remaining_balance or 0) < 0:
                frappe.throw(_("Consultation payment summary cannot be negative."))
            if self.consultation_appointment_status in ("Requested", "Awaiting Payment Review", "Confirmed") and not self.requested_consultation_datetime:
                frappe.throw(_("يجب تحديد التاريخ والوقت المطلوبين للاستشارة."))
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
                    frappe.throw(_("لا يمكن تأكيد موعد الاستشارة قبل سداد كامل الرسوم واعتماد المطابقة المالية وإنشاء حدث التقويم."))
        elif self.consultation_appointment_status not in (None, "", "Not Requested"):
            frappe.throw(_("حقول حجز الاستشارة متاحة لطلبات الاستشارة فقط."))
        if self.is_new():
            self.consultation_amount_paid = 0
            self.consultation_remaining_balance = 0
            self.consultation_payment_status = "Not Required"
            self.consultation_payment_reviewed_by = None
            self.consultation_payment_reviewed_on = None
            self.status = "Received"
            self.requested_by = user

    def _validate_product_quotation(self):
        """Checked once, so a later withdrawal of the product does not block staff follow-up."""
        if self.request_type != "Product Quotation":
            if self.store_product or self.requested_quantity:
                frappe.throw(_("A store product can only be linked to a quotation request."))
            return
        from egid_core.api.v1.store import is_product_available
        if not self.store_product or not is_product_available(self.store_product):
            frappe.throw(_("This product is not available for quotation requests."))
        if frappe.utils.flt(self.requested_quantity) <= 0:
            frappe.throw(_("Enter a quantity greater than zero."))
        if frappe.db.get_value("EGID Store Product", self.store_product, "is_demo"):
            # Staff must not mistake a trial request for a real purchase enquiry.
            self.subject = ("تجريبي / Demo: " + (self.subject or ""))[:140]

    def before_insert(self):
        if frappe.session.user == "Guest":
            frappe.throw(_("يلزم تسجيل الدخول لإرسال الطلب في هذه المرحلة."), frappe.PermissionError)

    def on_trash(self):
        frappe.throw(_("Service request records are retained for financial and operational audit and cannot be deleted."), frappe.PermissionError)
