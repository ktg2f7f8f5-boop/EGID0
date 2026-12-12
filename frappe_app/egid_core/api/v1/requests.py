"""Authenticated customer submission and controlled staff workflow for EGID requests."""
import frappe
from datetime import timedelta


CLIENT_ROLES = {"EGID Client"}
STAFF_ROLES = {"System Manager", "EGID Project Manager", "EGID Brokerage Officer"}


def _require_any_role(roles):
    if frappe.session.user == "Guest" or not set(frappe.get_roles()).intersection(roles):
        frappe.throw("غير مصرح بتنفيذ هذا الإجراء.", frappe.PermissionError)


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
    doc.insert()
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
    doc.save()
    return {"name": doc.name, "service_cost": doc.service_cost, "service_cost_confirmed": 1}
