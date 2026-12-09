"""Controlled API boundary for the EGID Core customer portal.

Public methods expose only EGID-approved catalogue records. Customer writes are
bound to the authenticated Frappe session; the browser never supplies an owner.
"""
import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import cint, now_datetime
from uuid import uuid4

from egid_core.doctype.audit_event.audit_event import record_audit_event


PUBLIC_PROPERTY_FIELDS = [
    "name", "property_title", "property_type", "city", "industrial_zone",
    "area_sqm", "built_up_area_sqm", "publication_status",
]
PUBLIC_EXPERT_FIELDS = [
    "name", "provider_name", "provider_type", "service_category",
    "specialties", "city", "approval_status",
]
REQUEST_TYPES = {
    "Property Search", "Brokerage Mandate", "Feasibility", "Licensing",
    "Engineering", "Finance", "Expert Consultation", "Other",
}


@frappe.whitelist(allow_guest=True, methods=["GET"])
def get_public_catalogue():
    """Return a minimal, EGID-approved public catalogue; never expose internal notes."""
    properties = frappe.get_all(
        "Industrial Property",
        filters={"publication_status": "Published", "ownership_status": "Owner Verified"},
        fields=PUBLIC_PROPERTY_FIELDS,
        order_by="modified desc",
        limit_page_length=24,
    )
    experts = frappe.get_all(
        "Expert Provider",
        filters={"approval_status": "Approved"},
        fields=PUBLIC_EXPERT_FIELDS,
        order_by="modified desc",
        limit_page_length=24,
    )
    return {"properties": properties, "experts": experts}


@frappe.whitelist(methods=["POST"])
# Shared Frappe 15/16 contract: IP-based counters work on both supported versions.
# The deployment must configure trusted proxies correctly; users behind one NAT
# share the same quota and the limit should be tuned using observed 429 responses.
@rate_limit(limit=10, seconds=600, methods=["POST"], ip_based=True)
def create_service_request(subject, request_type, details=None):
    """Create a request owned by the logged-in user, never by caller-supplied identity."""
    user = frappe.session.user
    if not user or user == "Guest":
        frappe.throw(_("Please sign in before submitting a request."), frappe.PermissionError)
    if "EGID Customer" not in frappe.get_roles(user):
        frappe.throw(_("Only an EGID customer account may submit portal requests."), frappe.PermissionError)

    subject = (subject or "").strip()
    request_type = (request_type or "").strip()
    details = (details or "").strip()
    if not subject or len(subject) > 160:
        frappe.throw(_("Subject is required and must not exceed 160 characters."))
    if request_type not in REQUEST_TYPES:
        frappe.throw(_("Unsupported request type."))
    if len(details) > 5000:
        frappe.throw(_("Request details must not exceed 5000 characters."))

    user_doc = frappe.get_doc("User", user)
    requester_name = (user_doc.full_name or user).strip()[:140]
    requester_contact = (user_doc.email or user).strip()[:140]
    doc = frappe.get_doc({
        "doctype": "Service Request",
        "subject": subject,
        "request_type": request_type,
        "requester_name": requester_name,
        "requester_contact": requester_contact,
        "status": "New",
        "internal_notes": "",
    })
    # This is a narrowly scoped portal operation. Identity is derived from the
    # authenticated session; Frappe sets the document owner during insert.
    doc.insert(ignore_permissions=True)
    if details:
        doc.add_comment("Comment", text=details)

    # Keep a server-side audit trail for customer-originated submissions.
    correlation_id = str(uuid4())
    record_audit_event(
        event_time=now_datetime(),
        actor=user,
        action="Service Request Created",
        reference_doctype="Service Request",
        reference_name=doc.name,
        summary="Customer portal submission",
        correlation_id=correlation_id,
    )
    return {"name": doc.name, "status": doc.status, "correlation_id": correlation_id}


@frappe.whitelist(methods=["GET"])
def get_my_service_requests(limit=30):
    """Return only records whose built-in Frappe owner is the current user."""
    user = frappe.session.user
    if not user or user == "Guest":
        frappe.throw(_("Please sign in to view your requests."), frappe.PermissionError)
    safe_limit = max(1, min(cint(limit) or 30, 50))
    rows = frappe.get_all(
        "Service Request",
        filters={"owner": user},
        fields=["name", "subject", "request_type", "status", "creation", "modified"],
        order_by="modified desc",
        limit_page_length=safe_limit,
    )
    return rows
