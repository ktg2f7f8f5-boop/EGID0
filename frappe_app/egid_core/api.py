"""Controlled API boundary for the EGID Core customer portal.

Public methods expose only EGID-approved catalogue records. Customer writes are
bound to the authenticated Frappe session; the browser never supplies an owner.
"""
import hashlib

import frappe
from frappe import _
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
SERVICE_REQUEST_RATE_LIMIT = 10
SERVICE_REQUEST_RATE_WINDOW_SECONDS = 600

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


def _resolve_customer_organization(user, requested_organization=None):
    """Resolve a customer request organization from active server-side memberships."""
    memberships = frappe.get_all(
        "Organization Member",
        filters={"user": user, "is_active": 1},
        pluck="organization",
        limit_page_length=100,
    )
    organizations = sorted({name for name in memberships if name})

    if requested_organization:
        if requested_organization not in organizations:
            frappe.throw(
                _("You are not an active member of the selected organization."),
                frappe.PermissionError,
            )
        return requested_organization

    if len(organizations) > 1:
        frappe.throw(
            _("Select the organization for this request."),
            frappe.ValidationError,
        )
    return organizations[0] if organizations else None


def _enforce_customer_service_request_rate_limit(user):
    """Apply a per-authenticated-user quota using the shared site Redis cache.

    Redis INCR is atomic across workers. The key is derived only from the
    authenticated Frappe session, never from browser-supplied identity data.
    """
    user_key = hashlib.sha256(user.encode("utf-8")).hexdigest()
    cache = frappe.cache()
    # RedisWrapper.incr/expire operate on raw Redis keys in Frappe 15/16;
    # apply the site prefix explicitly so identical usernames on different
    # sites sharing one Redis instance never share a customer quota.
    cache_key = cache.make_key(f"egid:service-request:create:{user_key}")
    # Keep INCR and the first TTL assignment in one Redis-side operation.
    # The TTL check also repairs a counter left without expiry by an older
    # implementation or an interrupted request, without extending a healthy
    # fixed window on every subsequent request.
    request_count = cache.eval(
        """
        local count = redis.call('INCR', KEYS[1])
        local ttl = redis.call('TTL', KEYS[1])
        if ttl < 0 then
            redis.call('EXPIRE', KEYS[1], ARGV[1])
        end
        return count
        """,
        1,
        cache_key,
        SERVICE_REQUEST_RATE_WINDOW_SECONDS,
    )
    if request_count > SERVICE_REQUEST_RATE_LIMIT:
        frappe.throw(
            _("Too many service requests. Please try again later."),
            frappe.RateLimitExceededError,
        )


@frappe.whitelist(methods=["POST"])
def create_service_request(subject, request_type, details=None, organization_ref=None):
    """Create a request owned by the logged-in user, never by caller-supplied identity."""
    user = frappe.session.user
    if not user or user == "Guest":
        frappe.throw(_("Please sign in before submitting a request."), frappe.PermissionError)
    if "EGID Customer" not in frappe.get_roles(user):
        frappe.throw(_("Only an EGID customer account may submit portal requests."), frappe.PermissionError)

    # Authenticate and authorize before consuming a quota. Customer quotas are
    # independent even when several customers share a public IP address.
    _enforce_customer_service_request_rate_limit(user)

    subject = (subject or "").strip()
    request_type = (request_type or "").strip()
    details = (details or "").strip()
    if not subject or len(subject) > 160:
        frappe.throw(_("Subject is required and must not exceed 160 characters."))
    if request_type not in REQUEST_TYPES:
        frappe.throw(_("Unsupported request type."))
    if len(details) > 5000:
        frappe.throw(_("Request details must not exceed 5000 characters."))

    # Never trust a browser-supplied organization identifier. Resolve it only
    # against active memberships belonging to the authenticated session user.
    selected_organization = _resolve_customer_organization(user, organization_ref)

    user_doc = frappe.get_doc("User", user)
    requester_name = (user_doc.full_name or user).strip()[:140]
    requester_contact = (user_doc.email or user).strip()[:140]
    doc = frappe.get_doc({
        "doctype": "Service Request",
        "subject": subject,
        "request_type": request_type,
        "requester_name": requester_name,
        "requester_contact": requester_contact,
        "organization_ref": selected_organization,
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
    return {"name": doc.name, "status": doc.status, "organization_ref": doc.organization_ref, "correlation_id": correlation_id}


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
