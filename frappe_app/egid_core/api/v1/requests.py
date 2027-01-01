"""Authenticated customer submission and controlled staff workflow for EGID requests."""
import frappe
from frappe import _
from datetime import timedelta

from egid_core.workflow_flags import preserve_workflow_flags


MAX_REQUEST_UPLOAD_BYTES = 10 * 1024 * 1024


COMPANY_REQUESTS = ("Service Request", "Product Quotation", "Contract Manufacturing", "Supply Request", "Complaint", "Personal Data Request")


def _temporary_flag(flag_name, value=True):
    """Temporarily set one workflow flag and restore its exact prior state."""
    return preserve_workflow_flags(flag_name, values={flag_name: value})


def _require_client():
    from egid_core.security import require_requester
    return require_requester("service_request_submission")


def _require_service_request_staff(action):
    from egid_core.security import (
        require_brokerage_operator, require_project_manager, require_system_manager,
    )
    roles = set(frappe.get_roles(frappe.session.user))
    if "System Manager" in roles:
        return require_system_manager(action)
    if "EGID Project Manager" in roles:
        return require_project_manager(action)
    if "EGID Brokerage Officer" in roles:
        return require_brokerage_operator(action)
    frappe.throw(_("غير مصرح بتنفيذ هذا الإجراء."), frappe.PermissionError)


def _require_project_workflow_admin(action):
    from egid_core.security import require_project_manager, require_system_manager
    roles = set(frappe.get_roles(frappe.session.user))
    if "System Manager" in roles:
        return require_system_manager(action)
    if "EGID Project Manager" in roles:
        return require_project_manager(action)
    frappe.throw(_("غير مصرح بتنفيذ هذا الإجراء."), frappe.PermissionError)


def _lock_consultation_days(starts_on, ends_on):
    """Acquire transaction-scoped InnoDB locks for all calendar days in an interval."""
    day = frappe.utils.getdate(starts_on)
    last_day = frappe.utils.getdate(ends_on)
    lock_days = []
    while day <= last_day:
        lock_days.append(day)
        day = frappe.utils.add_days(day, 1)
    lock_keys = []
    for lock_day in sorted(lock_days):
        lock_key = lock_day.isoformat()
        frappe.db.sql(
            """INSERT IGNORE INTO `tabEGID Consultation Day Lock`
            (name, creation, modified, owner, modified_by, docstatus, idx, lock_date)
            VALUES (%s, NOW(), NOW(), %s, %s, 0, 0, %s)""",
            (lock_key, frappe.session.user, frappe.session.user, lock_key),
        )
        frappe.db.sql(
            """SELECT name FROM `tabEGID Consultation Day Lock`
            WHERE name = %s FOR UPDATE""",
            lock_key,
        )
        lock_keys.append(lock_key)
    return lock_keys


@frappe.whitelist(methods=["POST"])
def create_service_request(request_type, subject, contact_name, contact_phone=None,
                           contact_email=None, company_name=None, preferred_channel="Phone",
                           preferred_contact_window="Flexible", service_catalog_item=None,
                           project_reference=None, request_details=None, contact_data_consent=0,
                           store_product=None, requested_quantity=None, preferred_expert=None, buyer_type=None,
                           site_section=None, site_item=None):
    _require_client()
    from egid_core.api.v1.partners import requesting_company
    # A company account always asks in its own reviewed name.
    own_company = requesting_company()
    if own_company:
        if request_type not in COMPANY_REQUESTS:
            frappe.throw(_("A company account can ask for a product, a service, supply or contract manufacturing."))
        company_name, buyer_type = own_company, "Company"
    from egid_core.control_center import known_section, request_sections, require_open
    site_section = known_section(site_section)
    sections = request_sections(request_type, site_section, service_catalog_item)
    if sections:
        require_open(*sections)
    from egid_core.security import limit_submissions
    limit_submissions("service_request")
    if str(contact_data_consent).lower() not in ("1", "true", "yes"):
        frappe.throw(_("يلزم قبول موافقة الخصوصية قبل إرسال الطلب."))
    if request_type not in ("Service Request", "Consultation", "Industrial Opportunity", "Product Quotation",
                            "Complaint", "Personal Data Request", "Expert or Supplier Application",
                            "Partnership or Investment", "Contract Manufacturing", "Supply Request"):
        frappe.throw(_("نوع الطلب غير صحيح."))
    if project_reference and frappe.db.get_value(
        "EGID Project", project_reference, "client_user"
    ) != frappe.session.user:
        frappe.throw(_("المشروع المحدد غير متاح لهذا الحساب."), frappe.PermissionError)
    if preferred_expert:
        from egid_core.api.v1.experts import require_public_expert
        if request_type != "Consultation":
            frappe.throw(_("An expert can be chosen for a consultation only."))
        preferred_expert = require_public_expert(preferred_expert)
    from egid_core.privacy import build_contact_data_consent_snapshot
    consent_snapshot = build_contact_data_consent_snapshot()
    doc = frappe.get_doc({
        "doctype": "EGID Service Request",
        # Persist ownership explicitly; portal queries must not depend on a DocType default.
        "requested_by": frappe.session.user,
        "request_type": request_type,
        "subject": subject,
        "contact_name": contact_name,
        "contact_phone": contact_phone,
        "contact_email": contact_email,
        "company_name": company_name,
        "buyer_type": buyer_type if buyer_type in ("Individual", "Company") else None,
        "preferred_channel": preferred_channel,
        "preferred_contact_window": preferred_contact_window,
        "service_catalog_item": service_catalog_item,
        "site_section": site_section,
        "site_item": site_item or None,
        "store_product": store_product,
        "requested_quantity": requested_quantity,
        "preferred_expert": preferred_expert,
        "project_reference": project_reference,
        "request_details": request_details,
        **consent_snapshot,
    })
    # The endpoint has already enforced the EGID Client role and consent.
    # Persist through this controlled API without granting generic DocType create access.
    doc.insert(ignore_permissions=True)
    if preferred_expert:
        # The project manager assigns the expert and confirms the time on this session.
        frappe.get_doc({"doctype": "EGID Expert Session", "service_request": doc.name, "client_user": frappe.session.user,
                        "session_type": "Consultation", "session_status": "Requested",
                        "requested_at": frappe.utils.now_datetime()}).insert(ignore_permissions=True)
    return {"name": doc.name, "status": doc.status, "request_type": doc.request_type}


CLIENT_EDITABLE = ("subject", "contact_name", "company_name", "contact_phone", "contact_email", "preferred_channel",
                   "preferred_contact_window", "request_details")


@frappe.whitelist(methods=["GET"])
def get_my_service_request(name):
    """The client's own words in one request, so they can correct them."""
    user = _require_client()
    row = frappe.db.get_value("EGID Service Request", {"name": str(name or ""), "requested_by": user}, ["name", "status", *CLIENT_EDITABLE], as_dict=True)
    if not row:
        frappe.throw(_("This request is not available for your account."), frappe.PermissionError)
    return row


@frappe.whitelist(methods=["POST"])
def update_service_request(name, changes):
    """The client corrects a request that nobody has started to review. Every changed field stays in the log."""
    from egid_core.security import limit_submissions

    user = _require_client()
    if frappe.db.get_value("EGID Service Request", str(name or ""), "requested_by") != user:
        frappe.throw(_("This request is not available for your account."), frappe.PermissionError)
    limit_submissions("service_request_edit")
    changes = frappe.parse_json(changes)
    if not isinstance(changes, dict) or set(changes) - set(CLIENT_EDITABLE):
        frappe.throw(_("Invalid request details."))
    doc = frappe.get_doc("EGID Service Request", name, for_update=True)
    if doc.status != "Received" or frappe.utils.flt(doc.consultation_amount_paid) > 0:
        frappe.throw(_("EGID has started on this request. Send a message to change or cancel it."))
    for field, value in changes.items():
        doc.set(field, str(value or "").strip() or None)
    with preserve_workflow_flags("egid_service_request_client_edit_action"):
        doc.save(ignore_permissions=True)
    return {"name": doc.name, "status": doc.status}


@frappe.whitelist(methods=["POST"])
def cancel_service_request(name):
    """The client withdraws a request that nobody has started to review. The record itself is kept."""
    user = _require_client()
    owner = frappe.db.get_value("EGID Service Request", name, "requested_by")
    if owner != user:
        frappe.throw(_("This request is not available for your account."), frappe.PermissionError)
    doc = frappe.get_doc("EGID Service Request", name, for_update=True)
    if doc.status != "Received" or frappe.utils.flt(doc.consultation_amount_paid) > 0:
        frappe.throw(_("EGID has started on this request. Send a message to change or cancel it."))
    doc.status = "Cancelled"
    with preserve_workflow_flags("egid_service_request_cancel_action"):
        doc.save(ignore_permissions=True)
    return {"name": doc.name, "status": doc.status}


@frappe.whitelist(methods=["POST"])
def transition_service_request(name, status, assigned_to=None):
    _require_service_request_staff("service_request_workflow")
    allowed = {"Under Review", "Contacting", "Qualified", "Assigned", "In Progress", "Completed", "Closed", "Rejected", "Excluded"}
    if status not in allowed:
        frappe.throw(_("حالة الطلب غير مدعومة."))
    doc = frappe.get_doc("EGID Service Request", name)
    if doc.status == "Cancelled":
        frappe.throw(_("The client cancelled this request."))
    if status == "In Progress" and doc.external_provider_selected and not doc.external_provider_agreement_signed:
        frappe.throw(_("لا يجوز بدء العمل لدى جهة خارجية قبل توقيع اتفاق مكتوب."))
    if status == "Assigned" and not (assigned_to or doc.assigned_to):
        frappe.throw(_("يجب تحديد المسؤول قبل إسناد الطلب."))
    if assigned_to:
        doc.assigned_to = assigned_to
    doc.status = status
    with preserve_workflow_flags("egid_service_request_workflow_action"):
        doc.save(ignore_permissions=True)

    if status in ("Rejected", "Excluded") and doc.consultation_event:
        _give_time_back(doc)
    if status == "Assigned" and not doc.follow_up_event:
        # Internal reminder only; it is not a confirmed customer appointment.
        starts_on = frappe.utils.now_datetime() + timedelta(days=1)
        event = frappe.get_doc({
            "doctype": "Event",
            "subject": "متابعة طلب EGID: " + (doc.subject or doc.name),
            "event_type": "Private",
            "starts_on": starts_on,
            "ends_on": starts_on + timedelta(minutes=15),
            "status": "Open",
            "description": "تذكير داخلي لمتابعة الطلب. الوقت المحدد داخلي ولا يمثل موعداً مؤكداً مع العميل.",
            "reference_doctype": "EGID Service Request",
            "reference_docname": doc.name,
        })
        event.insert(ignore_permissions=True)
        # A normal save, so the link also reaches the governance log.
        doc.follow_up_event = event.name
        with preserve_workflow_flags("egid_service_request_workflow_action"):
            doc.save(ignore_permissions=True)
    return {"name": doc.name, "status": doc.status, "assigned_to": doc.assigned_to,
            "follow_up_event": doc.follow_up_event}


@frappe.whitelist(methods=["POST"])
def confirm_external_provider_agreement(name, agreement_signed, agreement_file, agreement_reference=None):
    _require_project_workflow_admin("external_provider_agreement")
    if str(agreement_signed).lower() not in ("1", "true", "yes"):
        frappe.throw(_("لا يمكن اعتماد بدء العمل دون إثبات الاتفاق المكتوب."))
    if not agreement_file or not frappe.db.get_value("File", {"file_url": agreement_file, "is_private": 1}, "name"):
        frappe.throw(_("يجب إرفاق نسخة خاصة من الاتفاق المكتوب للتحقق من توثيقه."))
    doc = frappe.get_doc("EGID Service Request", name)
    doc.provider_agreement_file = agreement_file
    doc.provider_agreement_reference = agreement_reference
    doc.provider_agreement_signed_on = frappe.utils.now_datetime()
    doc.external_provider_agreement_signed = 1
    with preserve_workflow_flags("egid_service_request_agreement_action"):
        doc.save(ignore_permissions=True)

    return {"name": doc.name, "external_provider_agreement_signed": 1}


@frappe.whitelist(methods=["POST"])
def upload_private_request_file(doctype, docname, fieldname):
    """Upload a private attachment to an explicitly approved service-request field."""
    from frappe.utils.file_manager import save_file
    from egid_core.security import has_conflicted_egid_roles

    if doctype != "EGID Service Request":
        frappe.throw(_("Unsupported attachment DocType."), frappe.PermissionError)

    allowed_fields = {"provider_agreement_file", "service_cost_confirmation_file"}
    if fieldname not in allowed_fields:
        frappe.throw(_("Unsupported attachment field."), frappe.PermissionError)

    user = frappe.session.user
    roles = set(frappe.get_roles(user))
    if user in {"Guest", "Administrator"} or has_conflicted_egid_roles(roles):
        frappe.throw(_("Conflicted or unauthenticated accounts cannot upload request files."),
                     frappe.PermissionError)

    doc = frappe.get_doc(doctype, docname)
    if fieldname == "service_cost_confirmation_file":
        # This is a permlevel-2 finance field. The central SoD guard rejects
        # Project Manager, Client, and every mixed-role identity.
        try:
            _require_finance_operator()
        except frappe.PermissionError:
            frappe.throw(
                _("Not permitted to upload service_cost_confirmation_file."),
                frappe.PermissionError,
            )
        field = frappe.get_meta(doctype).get_field(fieldname)
        if not field or int(field.permlevel or 0) != 2:
            frappe.throw(_("service_cost_confirmation_file must remain permlevel 2."),
                         frappe.PermissionError)
    else:
        staff_roles = {
            "System Manager", "EGID Owner", "EGID Project Manager",
            "EGID Brokerage Officer",
        }
        # Customer uploads are denied by default (DOMAIN_REQUIREMENTS.md, "Customer uploads").
        if not roles.intersection(staff_roles):
            frappe.throw(_("Only authorized staff may upload service-request files."),
                         frappe.PermissionError)
        field = frappe.get_meta(doctype).get_field(fieldname)
        if not field:
            frappe.throw(_("Unknown attachment field."), frappe.PermissionError)

    uploaded = getattr(frappe.request, "files", {}).get("file")
    if not uploaded or not getattr(uploaded, "filename", None):
        frappe.throw(_("A file is required."))
    content = uploaded.stream.read(MAX_REQUEST_UPLOAD_BYTES + 1)
    if len(content) > MAX_REQUEST_UPLOAD_BYTES:
        frappe.throw(_("The uploaded file exceeds the maximum allowed size of 10 MB."))
    if not content:
        frappe.throw(_("The uploaded file is empty."))

    file_doc = save_file(
        uploaded.filename, content, doctype, docname, is_private=1, df=field
    )
    # Reassert server-owned attachment metadata; never consume client is_private.
    file_doc.attached_to_doctype = doctype
    file_doc.attached_to_name = docname
    file_doc.attached_to_field = fieldname
    file_doc.is_private = 1
    file_doc.save(ignore_permissions=True)

    doc.set(fieldname, file_doc.file_url)
    try:
        with _temporary_flag("egid_service_request_private_upload_action"):
            doc.save(ignore_permissions=True)
    except Exception:
        frappe.delete_doc(
            "File", file_doc.name, ignore_permissions=True, force=True
        )
        raise

    return {"name": file_doc.name, "file_url": file_doc.file_url,
            "attached_to_doctype": doctype, "attached_to_name": docname,
            "attached_to_field": fieldname, "is_private": 1}


def _await_money_review(doc):
    """An approval belongs to the amount that was read. Another amount waits for finance and the owner again."""
    doc.update({
        "money_entered_by": frappe.session.user, "finance_review_status": "Pending Review", "finance_reviewed_by": None, "finance_reviewed_on": None, "finance_review_note": None,
        "consultation_payment_reviewed_by": None, "consultation_payment_reviewed_on": None, "consultation_payment_review_note": None,
        "owner_approval_status": "Awaiting Finance Review", "owner_approved_by": None, "owner_approved_on": None, "owner_approval_note": None,
    })


def refuse_own_money_review(doc):
    """Whoever wrote the fee, the cost or a payment cannot also confirm it."""
    from egid_core.api.v1.contracting import _different
    from egid_core.governance import refuse_old_page

    frappe.local.egid_loaded = doc
    refuse_old_page(doc)
    _different(frappe.session.user, doc.money_entered_by, *frappe.get_all("EGID Consultation Payment Receipt", {"service_request": doc.name}, pluck="recorded_by", limit=0))


@frappe.whitelist(methods=["POST"])
def confirm_service_cost(name, service_cost, confirmation_file):
    _require_finance_operator()
    amount = frappe.utils.flt(service_cost)
    if amount <= 0:
        frappe.throw(_("يجب أن تكون التكلفة أكبر من صفر."))
    if not confirmation_file or not frappe.db.get_value("File", {"file_url": confirmation_file, "is_private": 1}, "name"):
        frappe.throw(_("يجب إرفاق مستند خاص لتأكيد التكلفة كتابياً."))
    doc = frappe.get_doc("EGID Service Request", name, for_update=True)
    _await_money_review(doc)
    doc.service_cost = amount
    doc.service_cost_confirmation_file = confirmation_file
    doc.service_cost_confirmed = 1
    doc.service_cost_confirmed_on = frappe.utils.now_datetime()
    # Finance officers may perform this controlled operation only through this
    # role-checked endpoint; they do not receive generic document write access.
    with preserve_workflow_flags("egid_service_request_finance_action", "egid_finance_approval_action"):
        doc.save(ignore_permissions=True)

    return {"name": doc.name, "service_cost": doc.service_cost, "service_cost_confirmed": 1}



def _get_owned_consultation(name):
    doc = frappe.get_doc("EGID Service Request", name)
    if doc.request_type != "Consultation":
        frappe.throw(_("هذا الطلب ليس طلب استشارة."))
    if not set(frappe.get_roles()).intersection({"System Manager", "EGID Project Manager", "EGID Finance Officer"}):
        if doc.requested_by != frappe.session.user:
            frappe.throw(_("لا يمكنك الوصول إلى هذا الطلب."), frappe.PermissionError)
    return doc


def _give_time_back(doc):
    """The calendar entry of a consultation that will not take place stops blocking that hour."""
    event = frappe.get_doc("Event", doc.consultation_event)
    if event.status != "Cancelled":
        event.status = "Cancelled"
        event.save(ignore_permissions=True)


@frappe.whitelist(methods=["POST"])
def request_consultation_slot(name, requested_datetime):
    _require_client()
    doc = _get_owned_consultation(name)
    if doc.requested_by != frappe.session.user:
        frappe.throw(_("لا يمكنك تعديل هذا الطلب."), frappe.PermissionError)
    from egid_core.control_center import require_open, was_paused
    require_open("Consulting and Experts")
    slot = frappe.utils.get_datetime(requested_datetime)
    if slot <= frappe.utils.now_datetime():
        frappe.throw(_("يجب اختيار موعد مستقبلي."))
    doc = frappe.get_doc(doc.doctype, doc.name, for_update=True)
    if doc.status in ("Completed", "Closed", "Rejected", "Excluded", "Cancelled"):
        frappe.throw(_("This request is closed. Send a new one."))
    if doc.consultation_event:
        # The confirmed time is given back, and the manager confirms the new one.
        # A consultation whose hour fell into a maintenance did not take place.
        if frappe.utils.get_datetime(doc.requested_consultation_datetime) <= frappe.utils.now_datetime() \
                and not was_paused("Consulting and Experts", doc.requested_consultation_datetime):
            frappe.throw(_("This consultation has already taken place. Send a new request."))
        _give_time_back(doc)
        doc.consultation_event = None
    doc.requested_consultation_datetime = slot
    doc.consultation_duration_minutes = 60
    doc.consultation_appointment_status = "Requested"
    paid = doc.consultation_amount_paid or 0
    due = doc.consultation_fee_amount or 0
    doc.consultation_payment_status = (
        "Paid" if due > 0 and paid >= due else
        "Partially Paid" if paid > 0 else
        "Unpaid" if due > 0 else "Not Required"
    )
    doc.consultation_remaining_balance = max(due - paid, 0)
    with preserve_workflow_flags("egid_consultation_payment_action"):
        doc.save(ignore_permissions=True)
    return {"name": doc.name, "appointment_status": doc.consultation_appointment_status,
            "requested_datetime": str(doc.requested_consultation_datetime),
            "duration_minutes": 60,
            "notice": _("هذا طلب موعد مبدئي وليس تأكيداً للحجز.")}


def _require_finance_operator():
    """Use the centralized SoD guard for consultation and request finance actions."""
    from egid_core.security import require_finance_operator
    return require_finance_operator("service_request_finance")


@frappe.whitelist(methods=["POST"])
def set_consultation_fee(name, fee_amount, currency="EGP", due_date=None):
    _require_finance_operator()
    amount = round(frappe.utils.flt(fee_amount), 2)
    if amount <= 0:
        frappe.throw(_("يجب تحديد رسوم استشارة أكبر من صفر."))
    if currency not in ("EGP", "USD", "EUR"):
        frappe.throw(_("عملة رسوم الاستشارة غير مدعومة."))
    doc = _get_owned_consultation(name)
    frappe.db.sql("SELECT name FROM `tabEGID Service Request` WHERE name = %s FOR UPDATE", name)
    doc.reload()
    if (doc.consultation_amount_paid or 0) > 0 and doc.consultation_fee_currency != currency:
        frappe.throw(_("لا يمكن تغيير العملة بعد تسجيل أول دفعة."))
    if (doc.consultation_amount_paid or 0) > amount:
        frappe.throw(_("لا يمكن خفض الرسوم إلى أقل من إجمالي الدفعات المسجلة."))
    doc.consultation_fee_amount = amount
    doc.consultation_fee_currency = currency
    doc.consultation_due_date = due_date or doc.consultation_due_date
    doc.consultation_fee_rate = 15
    paid = doc.consultation_amount_paid or 0
    doc.consultation_remaining_balance = max(amount - paid, 0)
    doc.consultation_payment_status = (
        "Paid" if paid == amount else
        "Partially Paid" if paid > 0 else "Unpaid"
    )
    # Any change to the agreed fee invalidates prior financial disclosure approvals.
    _await_money_review(doc)
    with preserve_workflow_flags(
        "egid_consultation_payment_action", "egid_finance_approval_action"
    ):
        doc.save(ignore_permissions=True)
    return {"name": doc.name, "consultation_fee_amount": amount,
            "currency": currency, "due_date": doc.consultation_due_date,
            "consultation_fee_rate": 15}


@frappe.whitelist(methods=["POST"])
def submit_consultation_transfer_reference(name, transfer_reference):
    """Legacy compatibility endpoint: customers may not submit payment references."""
    _require_finance_operator()
    frappe.throw(_("Use the finance-only record_consultation_payment workflow; customer payment submissions are disabled."))


@frappe.whitelist(methods=["POST"])
def review_consultation_payment(name, approved, review_note=None):
    """Legacy compatibility endpoint; settlement must be recorded as an append-only receipt."""
    _require_finance_operator()
    frappe.throw(_("Use record_consultation_payment to record a verified instalment or manual Paid confirmation."))


@frappe.whitelist(methods=["POST"])
def record_consultation_payment(
    name, amount, confirmation_type, currency="EGP",
    evidence_file=None, settlement_reference=None, confirmation_note=None, paid_on=None
):
    """Record an externally settled consultation instalment; no payment is initiated here."""
    _require_finance_operator()
    # Serialize payment recording per request so concurrent finance operators
    # cannot create duplicate or over-balance receipts.
    frappe.db.sql(
        "SELECT name FROM `tabEGID Service Request` WHERE name = %s FOR UPDATE",
        name,
    )
    doc = frappe.get_doc("EGID Service Request", name)
    if doc.request_type != "Consultation":
        frappe.throw(_("هذا الطلب ليس طلب استشارة."))
    amount = round(frappe.utils.flt(amount), 2)
    if amount <= 0:
        frappe.throw(_("يجب أن تكون قيمة الدفعة أكبر من صفر."))
    if not doc.consultation_fee_amount or doc.consultation_fee_amount <= 0:
        frappe.throw(_("يجب تحديد رسوم الاستشارة أولاً."))
    fee_currency = doc.consultation_fee_currency or "EGP"
    if currency != fee_currency:
        frappe.throw(_("عملة الدفعة يجب أن تطابق عملة رسوم الاستشارة."))
    remaining = round(
        max((doc.consultation_fee_amount or 0) - (doc.consultation_amount_paid or 0), 0),
        2,
    )
    if amount > remaining:
        frappe.throw(_("قيمة الدفعة تتجاوز الرصيد المتبقي المستحق."));
    if confirmation_type not in ("Settlement Document", "Settlement Statement", "Manual Confirmation"):
        frappe.throw(_("نوع إثبات السداد غير مدعوم."))
    if confirmation_type in ("Settlement Document", "Settlement Statement"):
        if not evidence_file or not frappe.db.get_value(
            "File", {"file_url": evidence_file, "is_private": 1}, "name"
        ):
            frappe.throw(_("يجب إرفاق مستند سداد خاص أو إفادة سداد خاصة."))
    if confirmation_type == "Manual Confirmation" and not (confirmation_note or "").strip():
        frappe.throw(_("يلزم كتابة سبب تأكيد السداد يدوياً."))
    receipt = frappe.get_doc({
        "doctype": "EGID Consultation Payment Receipt",
        "service_request": name,
        "amount": amount,
        "currency": currency,
        "paid_on": paid_on or frappe.utils.now_datetime(),
        "confirmation_type": confirmation_type,
        "evidence_file": evidence_file,
        "settlement_reference": (settlement_reference or "").strip() or None,
        "confirmation_note": (confirmation_note or "").strip() or None,
    })
    receipt.insert(ignore_permissions=True)
    doc = frappe.get_doc("EGID Service Request", name)
    return {
        "name": doc.name,
        "receipt": receipt.name,
        "amount_paid": doc.consultation_amount_paid,
        "remaining_balance": doc.consultation_remaining_balance,
        "payment_status": doc.consultation_payment_status,
    }


@frappe.whitelist(methods=["POST"])
def confirm_consultation_appointment(name):
    _require_project_workflow_admin("consultation_appointment_confirmation")
    doc = _get_owned_consultation(name)
    fee_amount = frappe.utils.flt(doc.consultation_fee_amount)
    amount_paid = frappe.utils.flt(doc.consultation_amount_paid)
    remaining_balance = frappe.utils.flt(doc.consultation_remaining_balance)
    if (
        doc.consultation_payment_status != "Paid"
        or doc.finance_review_status != "Approved"
        or not doc.finance_reviewed_by
        or doc.owner_approval_status != "Approved"
        or not doc.owner_approved_by
        or fee_amount <= 0
        or amount_paid < fee_amount
        or remaining_balance > 0
    ):
        frappe.throw(_("لا يمكن تأكيد الموعد قبل سداد كامل الرسوم واعتماد المراجعة المالية وإقرار المالك؛ لا يكفي اعتماد دفعة جزئية."))
    if not doc.requested_consultation_datetime:
        frappe.throw(_("لا يوجد موعد مطلوب لتأكيده."))
    if doc.consultation_event:
        frappe.throw(_("يوجد حدث تقويم مرتبط بهذا الحجز بالفعل."))
    starts_on = frappe.utils.get_datetime(doc.requested_consultation_datetime)
    if starts_on <= frappe.utils.now_datetime():
        frappe.throw(_("لا يمكن تأكيد موعد سابق؛ اطلب موعداً مستقبلياً."))
    ends_on = starts_on + timedelta(minutes=60)

    # Serialize confirmations for every calendar day touched by the 60-minute
    # interval. The InnoDB row locks live until request commit/rollback.
    # Locking reads below avoid a stale REPEATABLE READ snapshot after waiting.
    _lock_consultation_days(starts_on, ends_on)

    conflicts = frappe.db.sql(
        """SELECT name FROM `tabEvent`
        WHERE starts_on < %s AND ends_on > %s AND status != 'Cancelled'
        LIMIT 1 FOR UPDATE""",
        (ends_on, starts_on),
        as_dict=True,
    )
    if conflicts:
        frappe.throw(_("الفترة المطلوبة تتعارض مع حدث آخر في التقويم. اختر موعداً آخر."))
    event = frappe.get_doc({
        "doctype": "Event",
        "subject": "استشارة EGID: " + (doc.subject or doc.name),
        "event_type": "Private",
        "starts_on": starts_on,
        "ends_on": ends_on,
        "status": "Open",
        "description": "موعد استشارة مؤكد بعد تسجيل سداد الرسوم بالكامل واعتماده بواسطة الإدارة المالية. رسوم الاستشارة مستقلة عن تكلفة أي خدمة لاحقة.",
        "reference_doctype": "EGID Service Request",
        "reference_docname": doc.name,
    })
    event.insert(ignore_permissions=True)
    doc.consultation_duration_minutes = 60
    doc.consultation_event = event.name
    doc.consultation_appointment_status = "Confirmed"
    with preserve_workflow_flags("egid_consultation_appointment_action"):
        doc.save(ignore_permissions=True)
    return {"name": doc.name, "appointment_status": "Confirmed",
            "event": event.name, "starts_on": str(starts_on),
            "ends_on": str(ends_on), "duration_minutes": 60}

@frappe.whitelist(methods=["POST"])
def review_service_request_financials(name, decision, review_note=None):
    """Finance-only first gate for disclosure of a service request's financial summary."""
    _require_finance_operator()
    decision = (decision or "").strip()
    if decision not in ("Approved", "Rejected"):
        frappe.throw(_("قرار المراجعة المالية يجب أن يكون Approved أو Rejected."))
    frappe.db.sql(
        "SELECT name FROM `tabEGID Service Request` WHERE name = %s FOR UPDATE",
        name,
    )
    doc = frappe.get_doc("EGID Service Request", name)
    if decision == "Rejected" and not (review_note or "").strip():
        frappe.throw(_("يلزم تسجيل سبب رفض المراجعة المالية."))
    refuse_own_money_review(doc)
    doc.finance_review_status = decision
    doc.finance_reviewed_by = frappe.session.user
    doc.finance_reviewed_on = frappe.utils.now_datetime()
    doc.finance_review_note = (review_note or "").strip() or None
    # Every new finance review requires a fresh owner disclosure decision,
    # even when the finance decision value is unchanged.
    doc.owner_approval_status = "Awaiting Finance Review"
    doc.owner_approval_note = None
    doc.owner_approved_by = None
    doc.owner_approved_on = None
    with preserve_workflow_flags("egid_finance_approval_action"):
        doc.save(ignore_permissions=True)
    doc.add_comment(
        "Edit",
        "EGID finance review {0} by {1}. {2}".format(
            decision, frappe.session.user, (review_note or "").strip()
        ),
    )
    return {"name": doc.name, "finance_review_status": doc.finance_review_status}


@frappe.whitelist(methods=["POST"])
def approve_service_request_financial_disclosure(name, decision, approval_note=None):
    """Owner-only second gate; cannot approve before the finance review is approved."""
    from egid_core.security import require_owner_approver
    require_owner_approver("service_request_financial_disclosure_approval")
    decision = (decision or "").strip()
    if decision not in ("Approved", "Rejected"):
        frappe.throw(_("قرار المالك يجب أن يكون Approved أو Rejected."))
    frappe.db.sql(
        "SELECT name FROM `tabEGID Service Request` WHERE name = %s FOR UPDATE",
        name,
    )
    doc = frappe.get_doc("EGID Service Request", name)
    from egid_core.governance import refuse_old_page
    refuse_old_page(doc)
    if doc.finance_review_status != "Approved":
        frappe.throw(_("لا يمكن اعتماد إظهار البيانات قبل اعتماد الإدارة المالية."))
    if not doc.finance_reviewed_by:
        frappe.throw(_("لا يمكن اعتماد الإفصاح دون تسجيل هوية المراجع المالي وتوقيت مراجعته."))
    if doc.finance_reviewed_by == frappe.session.user:
        frappe.throw(
            _("لا يجوز للمالك اعتماد مراجعة مالية أجراها بنفسه؛ يلزم مراجع مالي مستقل."),
            frappe.PermissionError,
        )
    if decision == "Rejected" and not (approval_note or "").strip():
        frappe.throw(_("يلزم تسجيل سبب رفض اعتماد المالك."))
    doc.owner_approval_status = decision
    doc.owner_approval_note = (approval_note or "").strip() or None
    doc.owner_approved_by = frappe.session.user
    doc.owner_approved_on = frappe.utils.now_datetime()
    with preserve_workflow_flags("egid_finance_approval_action"):
        doc.save(ignore_permissions=True)
    doc.add_comment(
        "Edit",
        "EGID owner financial disclosure {0} by {1}. {2}".format(
            decision, frappe.session.user, (approval_note or "").strip()
        ),
    )
    return {"name": doc.name, "owner_approval_status": doc.owner_approval_status}
