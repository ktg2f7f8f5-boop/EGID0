"""Human-controlled review and publication actions for EGID service catalog content."""

import frappe
from frappe import _

from egid_core.workflow_flags import preserve_workflow_flags


def _require_role(*roles):
    from egid_core.security import require_project_manager, require_system_manager

    effective_roles = set(frappe.get_roles(frappe.session.user))
    if "EGID Project Manager" in roles and "EGID Project Manager" in effective_roles:
        return require_project_manager("service_catalog_content")
    if "System Manager" in roles and "System Manager" in effective_roles:
        return require_system_manager("service_catalog_governance")
    frappe.throw(_("You are not authorized to perform this EGID content action."), frappe.PermissionError)


def _save_content_action(doc):
    with preserve_workflow_flags("egid_service_catalog_workflow_action"):
        doc.save()

    return {
        "name": doc.name,
        "publication_status": doc.publication_status,
        "availability_status": doc.availability_status,
        "indexing_status": doc.indexing_status,
    }


@frappe.whitelist(methods=["POST"])
def submit_service_for_review(name):
    _require_role("EGID Project Manager", "System Manager")
    doc = frappe.get_doc("EGID Service Catalog Item", name)
    if doc.publication_status != "Draft":
        frappe.throw(_("Only draft service content can be submitted for review."))
    doc.publication_status = "In Review"
    return _save_content_action(doc)


@frappe.whitelist(methods=["POST"])
def review_service_catalog_item(name, technical_review_status, legal_review_status="Not Required", review_notes=None):
    _require_role("System Manager")
    allowed = {"Not Required", "Pending", "Approved", "Rejected"}
    if technical_review_status not in allowed or legal_review_status not in allowed:
        frappe.throw(_("Unsupported review status."))
    doc = frappe.get_doc("EGID Service Catalog Item", name)
    if doc.publication_status != "In Review":
        frappe.throw(_("Only service content in review can be reviewed."))
    from egid_core.governance import refuse_self_approval
    refuse_self_approval(doc)
    if doc.requires_technical_review and technical_review_status != "Approved":
        frappe.throw(_("Required technical review must be approved."))
    if doc.requires_legal_review and legal_review_status != "Approved":
        frappe.throw(_("Required legal review must be approved."))
    doc.technical_review_status = technical_review_status
    doc.legal_review_status = legal_review_status
    doc.review_notes = review_notes
    doc.reviewed_by = frappe.session.user
    doc.reviewed_on = frappe.utils.now_datetime()
    doc.publication_status = "Approved"
    return _save_content_action(doc)


@frappe.whitelist(methods=["POST"])
def publish_service_catalog_item(name, index_page=0):
    _require_role("System Manager")
    doc = frappe.get_doc("EGID Service Catalog Item", name)
    if doc.publication_status != "Approved":
        frappe.throw(_("Only approved service content can be published."))
    if doc.availability_status in ("قيد الإعداد", "غير متاحة حاليًا", "متوقفة مؤقتًا"):
        frappe.throw(_("Service availability must be confirmed before publication."))
    doc.publication_status = "Published"
    doc.indexing_status = "Index" if str(index_page).lower() in ("1", "true", "yes") else "Noindex"
    doc.published_by = frappe.session.user
    doc.published_on = frappe.utils.now_datetime()
    return _save_content_action(doc)


@frappe.whitelist(methods=["POST"])
def set_service_availability(name, availability_status, reason=None, returns_on=None):
    if "EGID Owner" in frappe.get_roles():
        from egid_core.security import require_owner_approver
        require_owner_approver("service_availability")
    else:
        _require_role("EGID Project Manager", "System Manager")
    allowed = {
        "قيد الإعداد", "متاحة", "متاحة بشروط",
        "إحالة إلى مقدم خارجي معتمد", "متوقفة مؤقتًا", "غير متاحة حاليًا",
    }
    if availability_status not in allowed:
        frappe.throw(_("Unsupported EGID service availability status."))
    doc = frappe.get_doc("EGID Service Catalog Item", name)
    doc.availability_status = availability_status
    if reason:
        doc.availability_reason = reason
    doc.returns_on = returns_on or None
    if availability_status in ("متوقفة مؤقتًا", "غير متاحة حاليًا", "قيد الإعداد"):
        if doc.publication_status == "Published":
            return _save_content_action(doc)  # visitors see the page with its state, and no new request is taken
        doc.publication_status = "Archived"
        doc.indexing_status = "Noindex"
    elif doc.publication_status == "Archived":
        doc.publication_status = "Draft"  # available again: it takes the usual way through the review
    return _save_content_action(doc)
