"""Authenticated customer submission and controlled staff workflow for EGID requests."""
import frappe
from datetime import timedelta


CLIENT_ROLES = {"EGID Client"}
STAFF_ROLES = {"System Manager", "EGID Project Manager", "EGID Brokerage Officer"}


def _require_any_role(roles):
    if frappe.session.user == "Guest" or not set(frappe.get_roles()).intersection(roles):
        frappe.throw("غير مصرح بتنفيذ هذا الإجراء.", frappe.PermissionError)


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
                           project_reference=None, request_details=None, contact_data_consent=0):
    _require_any_role(CLIENT_ROLES)
    if str(contact_data_consent).lower() not in ("1", "true", "yes"):
        frappe.throw("يلزم قبول موافقة الخصوصية قبل إرسال الطلب.")
    if request_type not in ("Service Request", "Consultation", "Industrial Opportunity"):
        frappe.throw("نوع الطلب غير صحيح.")
    doc = frappe.get_doc({
        "doctype": "EGID Service Request",
        "request_type": request_type,
        "subject": subject,
        "contact_name": contact_name,
        "contact_phone": contact_phone,
        "contact_email": contact_email,
        "company_name": company_name,
        "preferred_channel": preferred_channel,
        "preferred_contact_window": preferred_contact_window,
        "service_catalog_item": service_catalog_item,
        "project_reference": project_reference,
        "request_details": request_details,
        "contact_data_consent": 1,
    })
    # The endpoint has already enforced the EGID Client role and consent.
    # Persist through this controlled API without granting generic DocType create access.
    doc.insert(ignore_permissions=True)
    return {"name": doc.name, "status": doc.status, "request_type": doc.request_type}


@frappe.whitelist(methods=["POST"])
def transition_service_request(name, status, assigned_to=None):
    _require_any_role(STAFF_ROLES)
    allowed = {"Under Review", "Contacting", "Qualified", "Assigned", "In Progress", "Completed", "Closed", "Rejected"}
    if status not in allowed:
        frappe.throw("حالة الطلب غير مدعومة.")
    doc = frappe.get_doc("EGID Service Request", name)
    if status == "In Progress" and doc.external_provider_selected and not doc.external_provider_agreement_signed:
        frappe.throw("لا يجوز بدء العمل لدى جهة خارجية قبل توقيع اتفاق مكتوب.")
    if status == "Assigned" and not (assigned_to or doc.assigned_to):
        frappe.throw("يجب تحديد المسؤول قبل إسناد الطلب.")
    if assigned_to:
        doc.assigned_to = assigned_to
    doc.status = status
    doc.save()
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
        doc.db_set("follow_up_event", event.name)
    return {"name": doc.name, "status": doc.status, "assigned_to": doc.assigned_to,
            "follow_up_event": doc.follow_up_event}


@frappe.whitelist(methods=["POST"])
def confirm_external_provider_agreement(name, agreement_signed, agreement_file, agreement_reference=None):
    _require_any_role({"System Manager", "EGID Project Manager"})
    if str(agreement_signed).lower() not in ("1", "true", "yes"):
        frappe.throw("لا يمكن اعتماد بدء العمل دون إثبات الاتفاق المكتوب.")
    if not agreement_file or not frappe.db.get_value("File", {"file_url": agreement_file, "is_private": 1}, "name"):
        frappe.throw("يجب إرفاق نسخة خاصة من الاتفاق المكتوب للتحقق من توثيقه.")
    doc = frappe.get_doc("EGID Service Request", name)
    doc.provider_agreement_file = agreement_file
    doc.provider_agreement_reference = agreement_reference
    doc.provider_agreement_signed_on = frappe.utils.now_datetime()
    doc.external_provider_agreement_signed = 1
    doc.save()
    return {"name": doc.name, "external_provider_agreement_signed": 1}


@frappe.whitelist(methods=["POST"])
def confirm_service_cost(name, service_cost, confirmation_file):
    _require_any_role({"System Manager", "EGID Project Manager", "EGID Finance Officer"})
    amount = frappe.utils.flt(service_cost)
    if amount <= 0:
        frappe.throw("يجب أن تكون التكلفة أكبر من صفر.")
    if not confirmation_file or not frappe.db.get_value("File", {"file_url": confirmation_file, "is_private": 1}, "name"):
        frappe.throw("يجب إرفاق مستند خاص لتأكيد التكلفة كتابياً.")
    doc = frappe.get_doc("EGID Service Request", name)
    doc.service_cost = amount
    doc.service_cost_confirmation_file = confirmation_file
    doc.service_cost_confirmed = 1
    doc.service_cost_confirmed_on = frappe.utils.now_datetime()
    # Finance officers may perform this controlled operation only through this
    # role-checked endpoint; they do not receive generic document write access.
    doc.save(ignore_permissions=True)
    return {"name": doc.name, "service_cost": doc.service_cost, "service_cost_confirmed": 1}



def _get_owned_consultation(name):
    doc = frappe.get_doc("EGID Service Request", name)
    if doc.request_type != "Consultation":
        frappe.throw("هذا الطلب ليس طلب استشارة.")
    if not set(frappe.get_roles()).intersection({"System Manager", "EGID Project Manager", "EGID Finance Officer"}):
        if doc.requested_by != frappe.session.user:
            frappe.throw("لا يمكنك الوصول إلى هذا الطلب.", frappe.PermissionError)
    return doc


@frappe.whitelist(methods=["POST"])
def request_consultation_slot(name, requested_datetime):
    _require_any_role(CLIENT_ROLES)
    doc = _get_owned_consultation(name)
    if doc.requested_by != frappe.session.user:
        frappe.throw("لا يمكنك تعديل هذا الطلب.", frappe.PermissionError)
    slot = frappe.utils.get_datetime(requested_datetime)
    if slot <= frappe.utils.now_datetime():
        frappe.throw("يجب اختيار موعد مستقبلي.")
    doc.requested_consultation_datetime = slot
    doc.consultation_duration_minutes = 60
    doc.consultation_appointment_status = "Requested"
    doc.consultation_payment_status = "Unpaid" if doc.consultation_fee_amount else "Not Required"
    doc.consultation_remaining_balance = max(
        (doc.consultation_fee_amount or 0) - (doc.consultation_amount_paid or 0), 0
    )
    frappe.flags.egid_consultation_payment_action = True
    try:
        doc.save(ignore_permissions=True)
    finally:
        frappe.flags.egid_consultation_payment_action = False
    return {"name": doc.name, "appointment_status": doc.consultation_appointment_status,
            "requested_datetime": str(doc.requested_consultation_datetime),
            "duration_minutes": 60,
            "notice": "هذا طلب موعد مبدئي وليس تأكيداً للحجز."}


@frappe.whitelist(methods=["POST"])
def set_consultation_fee(name, fee_amount, currency="EGP", due_date=None):
    _require_any_role({"System Manager", "EGID Project Manager", "EGID Finance Officer"})
    amount = frappe.utils.flt(fee_amount)
    if amount <= 0:
        frappe.throw("يجب تحديد رسوم استشارة أكبر من صفر.")
    if currency not in ("EGP", "USD", "EUR"):
        frappe.throw("عملة رسوم الاستشارة غير مدعومة.")
    doc = _get_owned_consultation(name)
    if (doc.consultation_amount_paid or 0) > 0 and doc.consultation_fee_currency != currency:
        frappe.throw("لا يمكن تغيير العملة بعد تسجيل أول دفعة.")
    if (doc.consultation_amount_paid or 0) > amount:
        frappe.throw("لا يمكن خفض الرسوم إلى أقل من إجمالي الدفعات المسجلة.")
    doc.consultation_fee_amount = amount
    doc.consultation_fee_currency = currency
    doc.consultation_due_date = due_date or doc.consultation_due_date
    doc.consultation_fee_rate = 15
    doc.consultation_remaining_balance = max(amount - (doc.consultation_amount_paid or 0), 0)
    if not (doc.consultation_amount_paid or 0):
        doc.consultation_payment_status = "Unpaid"
    frappe.flags.egid_consultation_payment_action = True
    try:
        doc.save(ignore_permissions=True)
    finally:
        frappe.flags.egid_consultation_payment_action = False
    return {"name": doc.name, "consultation_fee_amount": amount,
            "currency": currency, "due_date": doc.consultation_due_date,
            "consultation_fee_rate": 15}


@frappe.whitelist(methods=["POST"])
def submit_consultation_transfer_reference(name, transfer_reference):
    """Legacy compatibility endpoint: customers may not submit payment references."""
    _require_any_role({"System Manager", "EGID Finance Officer"})
    frappe.throw("Use the finance-only record_consultation_payment workflow; customer payment submissions are disabled.")


@frappe.whitelist(methods=["POST"])
def review_consultation_payment(name, approved, review_note=None):
    """Legacy compatibility endpoint; settlement must be recorded as an append-only receipt."""
    _require_any_role({"System Manager", "EGID Finance Officer"})
    frappe.throw("Use record_consultation_payment to record a verified instalment or manual Paid confirmation.")


@frappe.whitelist(methods=["POST"])
def record_consultation_payment(
    name, amount, confirmation_type, currency="EGP",
    evidence_file=None, settlement_reference=None, confirmation_note=None, paid_on=None
):
    """Record an externally settled consultation instalment; no payment is initiated here."""
    _require_any_role({"System Manager", "EGID Finance Officer"})
    doc = frappe.get_doc("EGID Service Request", name)
    if doc.request_type != "Consultation":
        frappe.throw("هذا الطلب ليس طلب استشارة.")
    amount = round(frappe.utils.flt(amount), 2)
    if amount <= 0:
        frappe.throw("يجب أن تكون قيمة الدفعة أكبر من صفر.")
    if not doc.consultation_fee_amount or doc.consultation_fee_amount <= 0:
        frappe.throw("يجب تحديد رسوم الاستشارة أولاً.")
    fee_currency = doc.consultation_fee_currency or "EGP"
    if currency != fee_currency:
        frappe.throw("عملة الدفعة يجب أن تطابق عملة رسوم الاستشارة.")
    if confirmation_type not in ("Settlement Document", "Settlement Statement", "Manual Confirmation"):
        frappe.throw("نوع إثبات السداد غير مدعوم.")
    if confirmation_type in ("Settlement Document", "Settlement Statement"):
        if not evidence_file or not frappe.db.get_value(
            "File", {"file_url": evidence_file, "is_private": 1}, "name"
        ):
            frappe.throw("يجب إرفاق مستند سداد خاص أو إفادة سداد خاصة.")
    if confirmation_type == "Manual Confirmation" and not (confirmation_note or "").strip():
        frappe.throw("يلزم كتابة سبب تأكيد السداد يدوياً.")
    frappe.db.sql(
        "SELECT name FROM `tabEGID Service Request` WHERE name = %s FOR UPDATE",
        name,
    )
    doc.reload()
    existing = frappe.get_all(
        "EGID Consultation Payment Receipt",
        filters={"service_request": name},
        fields=["amount", "currency"],
    )
    if any(row.currency != currency for row in existing):
        frappe.throw("سجلات الدفعات السابقة تحتوي على عملة غير مطابقة.")
    total = round(sum((row.amount or 0) for row in existing) + amount, 2)
    if total > round(float(doc.consultation_fee_amount), 2):
        frappe.throw("إجمالي الدفعات سيتجاوز رسوم الاستشارة.")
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
    doc.consultation_amount_paid = total
    doc.consultation_remaining_balance = round(float(doc.consultation_fee_amount) - total, 2)
    doc.consultation_payment_status = "Paid" if total == round(float(doc.consultation_fee_amount), 2) else "Partially Paid"
    doc.consultation_payment_reviewed_by = frappe.session.user
    doc.consultation_payment_reviewed_on = frappe.utils.now_datetime()
    frappe.flags.egid_consultation_payment_action = True
    try:
        doc.save(ignore_permissions=True)
    finally:
        frappe.flags.egid_consultation_payment_action = False
    return {
        "name": doc.name,
        "receipt": receipt.name,
        "amount_paid": doc.consultation_amount_paid,
        "remaining_balance": doc.consultation_remaining_balance,
        "payment_status": doc.consultation_payment_status,
    }


@frappe.whitelist(methods=["POST"])
def confirm_consultation_appointment(name):
    _require_any_role({"System Manager", "EGID Project Manager"})
    doc = _get_owned_consultation(name)
    if doc.consultation_payment_status != "Paid":
        frappe.throw("لا يمكن تأكيد الموعد قبل تسجيل سداد الرسوم بالكامل بواسطة الإدارة المالية.")
    if not doc.requested_consultation_datetime:
        frappe.throw("لا يوجد موعد مطلوب لتأكيده.")
    if doc.consultation_event:
        frappe.throw("يوجد حدث تقويم مرتبط بهذا الحجز بالفعل.")
    starts_on = frappe.utils.get_datetime(doc.requested_consultation_datetime)
    if starts_on <= frappe.utils.now_datetime():
        frappe.throw("لا يمكن تأكيد موعد سابق؛ اطلب موعداً مستقبلياً.")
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
        frappe.throw("الفترة المطلوبة تتعارض مع حدث آخر في التقويم. اختر موعداً آخر.")
    event = frappe.get_doc({
        "doctype": "Event",
        "subject": "استشارة EGID: " + (doc.subject or doc.name),
        "event_type": "Private",
        "starts_on": starts_on,
        "ends_on": ends_on,
        "status": "Open",
        "description": "موعد استشارة مؤكد بعد مراجعة مرجع التحويل واعتماده يدوياً. رسوم الاستشارة مستقلة عن تكلفة أي خدمة لاحقة.",
        "reference_doctype": "EGID Service Request",
        "reference_docname": doc.name,
    })
    event.insert(ignore_permissions=True)
    doc.consultation_duration_minutes = 60
    doc.consultation_event = event.name
    doc.consultation_appointment_status = "Confirmed"
    doc.save(ignore_permissions=True)
    return {"name": doc.name, "appointment_status": "Confirmed",
            "event": event.name, "starts_on": str(starts_on),
            "ends_on": str(ends_on), "duration_minutes": 60}
