"""Curated company store: EGID reviews and publishes; customers request quotations. No payments."""
import frappe
from frappe import _
from frappe.query_builder.functions import Count
from frappe.utils import cint

from egid_core.egid_services.doctype.egid_store_product.egid_store_product import (
    REVIEW_FIELDS,
    VERIFIABLE_CLAIMS,
)
from egid_core.workflow_flags import preserve_workflow_flags

DOCTYPE = "EGID Store Product"
MAX_SEARCH_LENGTH = 80


def _is_yes(value):
    return str(value).lower() in ("1", "true", "yes")


def _published():
    """Published demo products, and real ones whose ERPNext item and supplier are still enabled."""
    product = frappe.qb.DocType(DOCTYPE)
    item, supplier = frappe.qb.DocType("Item"), frappe.qb.DocType("Supplier")
    return (
        frappe.qb.from_(product)
        .left_join(item).on(item.name == product.item)
        .left_join(supplier).on(supplier.name == product.supplier)
        .where(product.publication_status == "Published")
        .where((product.is_demo == 1) | ((item.disabled == 0) & (supplier.disabled == 0)))
    ), product


def is_product_available(name):
    query, product = _published()
    return bool(query.select(product.name).where(product.name == name).run())


@frappe.whitelist(allow_guest=True, methods=["GET"])
def list_products(category=None, search=None, start=0, page_length=20):
    """Return published products only; the supplier and internal review data are never included."""
    start = max(cint(start), 0)
    page_length = min(max(cint(page_length), 1), 50)

    query, product = _published()
    counts = dict(
        query.select(product.category, Count("*")).groupby(product.category).run()
    )
    query, product = _published()
    query = query.select(
        product.name, product.is_demo, product.title_ar, product.title_en, product.category, product.image,
        product.description_ar, product.description_en, product.specifications_ar,
        product.specifications_en, product.last_verified_on,
        *(product[field] for pair in VERIFIABLE_CLAIMS.items() for field in pair),
    )
    if category:
        query = query.where(product.category == str(category))
    if search and str(search).strip():
        text = str(search).strip()[:MAX_SEARCH_LENGTH]
        for mark in ("\\", "%", "_"):
            text = text.replace(mark, "\\" + mark)
        query = query.where(product.title_ar.like(f"%{text}%") | product.title_en.like(f"%{text}%"))
    # One extra row tells the page whether more products exist.
    rows = (
        query.orderby(product.published_on, order=frappe.qb.desc).orderby(product.name)
        .limit(page_length + 1).offset(start).run(as_dict=True)
    )
    for row in rows:
        for claim, verified in VERIFIABLE_CLAIMS.items():
            if not row.pop(verified):
                row[claim] = None
    return {"items": rows[:page_length], "has_more": len(rows) > page_length, "counts": counts}


def _save(doc):
    with preserve_workflow_flags("egid_store_product_workflow_action"):
        doc.save(ignore_permissions=True)
    return {"name": doc.name, "publication_status": doc.publication_status}


def _get(name, expected):
    doc = frappe.get_doc(DOCTYPE, name, for_update=True)
    if doc.publication_status not in expected:
        frappe.throw(_("This action is not available in the product's current status."))
    return doc


def _return_to_draft(doc, note):
    for field in REVIEW_FIELDS:
        doc.set(field, None)
    doc.publication_status = "Draft"
    doc.review_notes = note


def _show_demo(doc):
    """Demo products always carry a demo label and no verified claims, so they need no review."""
    doc.publication_status = "Published"
    doc.published_by = frappe.session.user
    doc.published_on = frappe.utils.now_datetime()
    return _save(doc)


@frappe.whitelist(methods=["POST"])
def add_demo_products():
    """Add the sample products that are missing. Never runs by itself, and never overwrites an edited one."""
    from egid_core.security import require_project_manager
    require_project_manager("store_demo_products_add")
    path = frappe.get_app_path("egid_core", "egid_services", "store_demo_products.json")
    added = 0
    for sample in frappe.get_file_json(path):
        if frappe.db.exists(DOCTYPE, {"is_demo": 1, "title_en": sample["title_en"]}):
            continue
        _show_demo(frappe.get_doc({"doctype": DOCTYPE, "is_demo": 1, **sample}).insert())
        added += 1
    return {"added": added}


@frappe.whitelist(methods=["POST"])
def remove_demo_products():
    """Delete every demo product; one linked to a customer request is hidden instead."""
    from egid_core.security import require_project_manager
    require_project_manager("store_demo_products_remove")
    result = {"deleted": 0, "hidden": 0}
    for name in frappe.get_all(DOCTYPE, filters={"is_demo": 1}, pluck="name"):
        if frappe.db.exists("EGID Service Request", {"store_product": name}):
            doc = frappe.get_doc(DOCTYPE, name)
            if doc.publication_status != "Draft":
                _return_to_draft(doc, None)
                _save(doc)
            result["hidden"] += 1
        else:
            frappe.delete_doc(DOCTYPE, name)
            result["deleted"] += 1
    return result


@frappe.whitelist(methods=["POST"])
def submit_product_for_review(name):
    from egid_core.security import require_project_manager
    require_project_manager("store_product_submit")
    doc = _get(name, ("Draft",))
    if doc.is_demo:
        return _show_demo(doc)
    if not (doc.source_evidence or "").strip():
        frappe.throw(_("Record the source evidence before sending the product for review."))
    doc.publication_status = "In Review"
    return _save(doc)


@frappe.whitelist(methods=["POST"])
def review_product(name, decision, supplier_identity_verified=0, stock_status_verified=0,
                   lead_time_verified=0, warranty_verified=0, certifications_verified=0, notes=None):
    """Independent review; each supplier claim is verified separately."""
    from egid_core.security import require_verification_officer
    require_verification_officer("store_product_review")
    if decision not in ("Approved", "Rejected"):
        frappe.throw(_("Decision must be Approved or Rejected."))
    doc = _get(name, ("In Review",))
    notes = (notes or "").strip() or None
    if decision == "Rejected":
        if not notes:
            frappe.throw(_("A reason is required."))
        _return_to_draft(doc, notes)
        return _save(doc)

    if not _is_yes(supplier_identity_verified):
        frappe.throw(_("Verify the supplier's identity and authority before approval."))
    claims = {
        "stock_status_verified": stock_status_verified, "lead_time_verified": lead_time_verified,
        "warranty_verified": warranty_verified, "certifications_verified": certifications_verified,
    }
    for claim, field in VERIFIABLE_CLAIMS.items():
        if _is_yes(claims[field]) and not doc.get(claim):
            frappe.throw(_("A claim without a value cannot be verified."))
        doc.set(field, cint(_is_yes(claims[field])))
    doc.supplier_identity_verified = 1
    doc.last_verified_on = frappe.utils.nowdate()
    doc.reviewed_by = frappe.session.user
    doc.reviewed_on = frappe.utils.now_datetime()
    doc.review_notes = notes
    doc.publication_status = "Approved"
    return _save(doc)


@frappe.whitelist(methods=["POST"])
def publish_product(name):
    from egid_core.security import require_verification_officer
    require_verification_officer("store_product_publication")
    doc = _get(name, ("Approved",))
    if frappe.db.get_value("Item", doc.item, "disabled") or frappe.db.get_value("Supplier", doc.supplier, "disabled"):
        frappe.throw(_("The linked item or supplier is disabled."))
    doc.published_by = frappe.session.user
    doc.published_on = frappe.utils.now_datetime()
    doc.publication_status = "Published"
    return _save(doc)


@frappe.whitelist(methods=["POST"])
def withdraw_product(name, reason):
    """Remove a product from the store; it needs a new review before it can return."""
    from egid_core.security import require_project_manager, require_verification_officer
    if "EGID Project Manager" in frappe.get_roles():
        require_project_manager("store_product_withdrawal")
    else:
        require_verification_officer("store_product_withdrawal")
    reason = (reason or "").strip()
    if not reason:
        frappe.throw(_("A reason is required."))
    doc = _get(name, ("In Review", "Approved", "Published"))
    _return_to_draft(doc, reason)
    return _save(doc)
