"""Controlled licensing and compliance workflow for EGID industrial projects."""
import frappe
from frappe import _

from egid_core.workflow_flags import preserve_workflow_flags


def _require_compliance_staff():
    from egid_core.security import require_compliance_operator
    return require_compliance_operator("license_compliance_workflow")


@frappe.whitelist(methods=["POST"])
def create_license_compliance_record(
    license_subject, license_type, authority, responsibility="EGID",
    requirement_status="Required", service_request=None, industrial_asset=None,
    project_reference=None, jurisdiction=None, facility_activity=None,
    stage=None, target_submission_date=None, estimated_cost=None, currency="EGP",
):
    _require_compliance_staff()
    doc = frappe.get_doc({
        "doctype": "EGID License Compliance Record",
        "license_subject": license_subject,
        "license_type": license_type,
        "authority": authority,
        "responsibility": responsibility,
        "requirement_status": requirement_status,
        "service_request": service_request,
        "industrial_asset": industrial_asset,
        "project_reference": project_reference,
        "jurisdiction": jurisdiction,
        "facility_activity": facility_activity,
        "stage": stage,
        "target_submission_date": target_submission_date,
        "estimated_cost": frappe.utils.flt(estimated_cost),
        "currency": currency,
    })
    doc.insert()
    return {"name": doc.name, "status": doc.status, "requirement_status": doc.requirement_status}


@frappe.whitelist(methods=["POST"])
def transition_license_compliance_record(name, status, note=None, application_reference=None):
    if status == "Approved":
        from egid_core.security import require_verification_officer
        require_verification_officer("license_approval")
    else:
        _require_compliance_staff()
    allowed = {
        "Identified": {"Preparing", "On Hold", "Not Required"},
        "Preparing": {"Submitted", "On Hold", "Not Required"},
        "Submitted": {"Under Review", "Additional Information Required", "Approved", "Rejected", "On Hold"},
        "Under Review": {"Additional Information Required", "Approved", "Rejected", "On Hold"},
        "Additional Information Required": {"Preparing", "Submitted", "On Hold"},
        "Approved": {"Expired", "On Hold"},
        "Rejected": {"Preparing", "On Hold"},
        "Expired": {"Preparing", "On Hold"},
        "On Hold": {"Preparing", "Submitted", "Not Required"},
        "Not Required": {"Identified"},
    }
    doc = frappe.get_doc("EGID License Compliance Record", name)
    if status not in allowed.get(doc.status, set()):
        frappe.throw(_("الانتقال المطلوب غير مسموح به من الحالة الحالية."))
    if status == "Approved":
        from egid_core.governance import refuse_self_approval
        refuse_self_approval(doc, last_step=False)
    if status == "Submitted" and not application_reference and not doc.application_reference:
        frappe.throw(_("يلزم تسجيل رقم أو مرجع تقديم الطلب لدى الجهة المختصة."))
    if application_reference:
        doc.application_reference = application_reference
    doc.status = status
    doc.last_reviewed_by = frappe.session.user
    doc.last_reviewed_on = frappe.utils.now_datetime()
    if note:
        doc.evidence_notes = (doc.evidence_notes or "") + "\n" + note
    with preserve_workflow_flags(
        "egid_license_workflow_action", "egid_license_approval_action",
        values={"egid_license_approval_action": status == "Approved"},
    ):
        doc.save()

    return {"name": doc.name, "status": doc.status, "application_reference": doc.application_reference}


@frappe.whitelist(methods=["POST"])
def assign_compliance_responsibility(name, responsibility, responsible_user=None,
                                     external_agreement_signed=0, external_agreement_file=None,
                                     external_agreement_reference=None):
    _require_compliance_staff()
    allowed = {"EGID", "Client Internal Team", "External Approved Party", "Deferred / Not Required"}
    if responsibility not in allowed:
        frappe.throw(_("جهة المسؤولية غير معتمدة."))
    if responsibility == "EGID" and not responsible_user:
        frappe.throw(_("يجب تحديد المسؤول الداخلي عند إسناد المهمة إلى EGID."))
    doc = frappe.get_doc("EGID License Compliance Record", name)
    if responsibility == "External Approved Party":
        if str(external_agreement_signed).lower() not in ("1", "true", "yes"):
            frappe.throw(_("يلزم تأكيد توقيع الاتفاق المكتوب قبل الإسناد الخارجي."))
        if not external_agreement_file or not frappe.db.exists(
            "File", {"file_url": external_agreement_file, "is_private": 1}
        ):
            frappe.throw(_("يلزم إرفاق نسخة خاصة من الاتفاق المكتوب."))
    doc.responsibility = responsibility
    doc.responsible_user = responsible_user
    if responsibility == "External Approved Party":
        doc.external_agreement_signed = 1
        doc.external_agreement_file = external_agreement_file
        doc.external_agreement_reference = external_agreement_reference
        doc.external_agreement_signed_on = frappe.utils.now_datetime()
    else:
        doc.external_agreement_signed = 0
        doc.external_agreement_file = None
        doc.external_agreement_reference = None
        doc.external_agreement_signed_on = None
    doc.last_reviewed_by = frappe.session.user
    doc.last_reviewed_on = frappe.utils.now_datetime()
    with preserve_workflow_flags("egid_license_workflow_action"):
        doc.save()
    return {"name": doc.name, "responsibility": doc.responsibility, "responsible_user": doc.responsible_user}
