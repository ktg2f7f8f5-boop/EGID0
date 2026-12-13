"""Human-controlled review and publication actions for EGID service catalog content."""

import frappe
from frappe.utils import cint


PUBLIC_SERVICE_FIELDS = [
    "service_code", "title_ar", "title_en", "category_ar", "category_en",
    "description_ar", "description_en", "deliverables_ar", "deliverables_en",
    "limitations_ar", "limitations_en", "availability_status", "slug_ar", "slug_en", "seo_title_ar", "seo_title_en",
    "meta_description_ar", "meta_description_en", "canonical_path", "schema_type",
]
PUBLIC_SERVICE_AVAILABILITY = (
    "متاحة", "متاحة بشروط", "إحالة إلى مقدم خارجي معتمد",
)


def _require_role(*roles):
    if frappe.session.user == "Guest" or not any(role in frappe.get_roles() for role in roles):
        frappe.throw("You are not authorized to perform this EGID content action.", frappe.PermissionError)





@frappe.whitelist(allow_guest=True, methods=["GET"])
def list_published_service_catalog(start=0, page_length=50, category=None):
    """Return only approved, published, currently available public service content."""
    start = max(cint(start), 0)
    page_length = min(max(cint(page_length), 1), 50)
    filters = {
        "publication_status": "Published",
        "availability_status": ["in", list(PUBLIC_SERVICE_AVAILABILITY)],
    }
    if category:
        filters["category_ar"] = category

    rows = frappe.get_all(
        "EGID Service Catalog Item",
        filters=filters,
        fields=PUBLIC_SERVICE_FIELDS,
        order_by="category_ar asc, title_ar asc",
        start=start,
        page_length=page_length,
    )
    return {"items": rows, "start": start, "page_length": page_length}


def _save_content_action(doc):
    frappe.flags.egid_service_catalog_workflow_action = True
    try:
        doc.save()
    finally:
        frappe.flags.egid_service_catalog_workflow_action = False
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
        frappe.throw("Only draft service content can be submitted for review.")
    doc.publication_status = "In Review"
    return _save_content_action(doc)


@frappe.whitelist(methods=["POST"])
def review_service_catalog_item(name, technical_review_status, legal_review_status="Not Required", review_notes=None):
    _require_role("System Manager")
    allowed = {"Not Required", "Pending", "Approved", "Rejected"}
    if technical_review_status not in allowed or legal_review_status not in allowed:
        frappe.throw("Unsupported review status.")
    doc = frappe.get_doc("EGID Service Catalog Item", name)
    if doc.publication_status != "In Review":
        frappe.throw("Only service content in review can be reviewed.")
    if doc.requires_technical_review and technical_review_status != "Approved":
        frappe.throw("Required technical review must be approved.")
    if doc.requires_legal_review and legal_review_status != "Approved":
        frappe.throw("Required legal review must be approved.")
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
        frappe.throw("Only approved service content can be published.")
    if doc.availability_status in ("قيد الإعداد", "غير متاحة حاليًا", "متوقفة مؤقتًا"):
        frappe.throw("Service availability must be confirmed before publication.")
    doc.publication_status = "Published"
    doc.indexing_status = "Index" if str(index_page).lower() in ("1", "true", "yes") else "Noindex"
    doc.published_by = frappe.session.user
    doc.published_on = frappe.utils.now_datetime()
    return _save_content_action(doc)


@frappe.whitelist(methods=["POST"])
def set_service_availability(name, availability_status, reason=None):
    _require_role("EGID Project Manager", "System Manager")
    allowed = {
        "قيد الإعداد", "متاحة", "متاحة بشروط",
        "إحالة إلى مقدم خارجي معتمد", "متوقفة مؤقتًا", "غير متاحة حاليًا",
    }
    if availability_status not in allowed:
        frappe.throw("Unsupported EGID service availability status.")
    doc = frappe.get_doc("EGID Service Catalog Item", name)
    doc.availability_status = availability_status
    if reason:
        doc.availability_reason = reason
    if availability_status in ("متوقفة مؤقتًا", "غير متاحة حاليًا", "قيد الإعداد"):
        doc.publication_status = "Archived"
        doc.indexing_status = "Noindex"
    return _save_content_action(doc)
