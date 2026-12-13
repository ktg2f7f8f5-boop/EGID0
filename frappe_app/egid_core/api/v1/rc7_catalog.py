"""Frappe endpoints for the RC7 content reference and curated service catalog."""
import frappe
from frappe import _
from frappe.utils import cint, strip_html

from egid_core.api.v1.rc7_content import (
    CONTENT_STATUS,
    CONTENT_VERSION,
    DEMO_CONTENT_EXCLUDED,
    OPERATING_WORKFLOWS,
    OPTIONAL_STAGES,
    PROJECT_STAGES,
    SERVICE_CATEGORIES,
    SOURCE_CAPTURED_ON,
    SOURCE_NAME,
)


STAFF_ROLES = {
    "System Manager", "EGID Project Manager", "EGID Verification Officer",
    "EGID Brokerage Officer", "EGID Finance Officer", "EGID Read Only Auditor",
}


def _is_internal_user():
    return frappe.session.user != "Guest" and bool(set(frappe.get_roles()).intersection(STAFF_ROLES))


@frappe.whitelist(allow_guest=True, methods=["GET"])
def get_reference_catalog(include_internal_fields=0):
    """Return RC7 process templates with explicit draft status; never imply live availability."""
    internal = _is_internal_user()
    stages = []
    for source in PROJECT_STAGES:
        item = {key: value for key, value in source.items()
                if key not in ("reference_duration", "reference_cost", "reference_risk")}
        item["content_status"] = CONTENT_STATUS
        item["review_status"] = "Pending EGID operational/legal review"
        if internal and str(include_internal_fields).lower() in ("1", "true", "yes"):
            item.update({
                "reference_duration": source.get("reference_duration"),
                "reference_cost": source.get("reference_cost"),
                "reference_risk": source.get("reference_risk"),
            })
        stages.append(item)

    return {
        "schema_version": CONTENT_VERSION,
        "source": {"name": SOURCE_NAME, "captured_on": SOURCE_CAPTURED_ON},
        "content_status": CONTENT_STATUS,
        "project_stages": stages,
        "optional_project_stages": OPTIONAL_STAGES,
        "service_categories": SERVICE_CATEGORIES,
        "operating_workflows": OPERATING_WORKFLOWS,
        "demo_content_excluded": DEMO_CONTENT_EXCLUDED,
        "notice": (
            "هذه قوالب مرجعية مستخرجة من RC7 ولم تعتمد بعد كإجراءات أو مدد أو أسعار رسمية. "
            "لا تمثل حالة تشغيلية أو موافقة جهة حكومية."
        ),
    }


@frappe.whitelist(allow_guest=True, methods=["GET"])
def get_published_service_catalog(start=0, page_length=50, category=None):
    """Expose only human-reviewed, published service records to the public portal."""
    start = max(cint(start), 0)
    page_length = min(max(cint(page_length), 1), 100)
    filters = {
        "publication_status": "Published",
        "availability_status": ["in", ["متاحة", "متاحة بشروط", "إحالة إلى مقدم خارجي معتمد"]],
    }
    if category:
        filters["category_ar"] = strip_html(str(category)).strip()[:120]

    if not frappe.db.exists("DocType", "EGID Service Catalog Item"):
        return {"items": [], "start": start, "page_length": page_length}

    rows = frappe.get_all(
        "EGID Service Catalog Item",
        filters=filters,
        fields=[
            "name", "service_code", "title_ar", "title_en", "category_ar",
            "category_en", "description_ar", "description_en", "deliverables_ar",
            "limitations_ar", "availability_status",
            "slug_ar", "slug_en", "modified",
        ],
        order_by="category_ar asc, title_ar asc",
        start=start,
        page_length=page_length,
    )
    for row in rows:
        row["description_ar"] = strip_html(row.get("description_ar") or "")
        row["description_en"] = strip_html(row.get("description_en") or "")
        row["deliverables_ar"] = strip_html(row.get("deliverables_ar") or "")
        row["limitations_ar"] = strip_html(row.get("limitations_ar") or "")
    return {"items": rows, "start": start, "page_length": page_length}


@frappe.whitelist(methods=["POST"])
def seed_rc7_service_catalog_drafts():
    """Idempotently import missing RC7 service categories as unpublished Frappe drafts."""
    if frappe.session.user == "Guest" or "System Manager" not in set(frappe.get_roles()):
        frappe.throw(_("Only an EGID System Manager can import RC7 service drafts."),
                     frappe.PermissionError)

    created, existing = [], []
    for item in SERVICE_CATEGORIES:
        code = item["code"]
        found = frappe.db.get_value("EGID Service Catalog Item", {"service_code": code}, "name")
        if found:
            existing.append(found)
            continue
        doc = frappe.get_doc({
            "doctype": "EGID Service Catalog Item",
            "service_code": code,
            "title_ar": item["title_ar"],
            "title_en": item["title_en"],
            "category_ar": item["category_ar"],
            "category_en": item["category_en"],
            "description_ar": item["description_ar"],
            "description_en": item["description_en"],
            "availability_status": "قيد الإعداد",
            "availability_reason": "Imported from RC7 reference; EGID must confirm scope, delivery model and availability.",
            "publication_status": "Draft",
            "indexing_status": "Noindex",
            "schema_type": "None",
        })
        doc.insert(ignore_permissions=True)
        created.append(doc.name)

    return {
        "created": created,
        "already_present": existing,
        "created_count": len(created),
        "existing_count": len(existing),
        "publication_status": "Draft",
        "availability_status": "قيد الإعداد",
        "message": "No service was approved or published by this import.",
    }
