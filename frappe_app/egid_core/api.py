"""Controlled API boundary for the EGID Core customer portal.

Public methods expose only EGID-approved catalogue records. Customer writes are
bound to the authenticated Frappe session; the browser never supplies an owner.
"""
import hashlib

import frappe
from frappe import _
from frappe.utils import cint, get_datetime, now_datetime, flt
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


BOOKING_CURRENCIES = {"EGP", "USD", "EUR"}


def _require_customer_session():
    user = frappe.session.user
    if not user or user == "Guest" or "EGID Customer" not in frappe.get_roles(user):
        frappe.throw(_("An authenticated EGID customer account is required."), frappe.PermissionError)
    return user


def _require_booking_operations(allow_finance=False):
    user = frappe.session.user
    roles = set(frappe.get_roles(user))
    allowed = {"System Manager", "EGID Operations"}
    if allow_finance:
        allowed.add("EGID Finance")
    if not roles & allowed:
        frappe.throw(_("You are not authorized to manage consultation bookings or payment references."), frappe.PermissionError)
    return user


def _consultation_booking_result(doc):
    return {
        "name": doc.name,
        "starts_at": doc.starts_at,
        "duration_minutes": doc.duration_minutes,
        "session_amount": doc.session_amount,
        "currency": doc.currency,
        "booking_status": doc.booking_status,
        "payment_status": doc.payment_status,
        "organization": doc.organization,
    }


@frappe.whitelist(methods=["POST"])
def create_consultation_booking(starts_at, idempotency_key, duration_minutes=60, organization_ref=None):
    """Create an idempotent booking for the authenticated customer.

    The opaque client key is namespaced by the authenticated user and hashed
    before persistence. A unique database constraint is the concurrency
    boundary; retries return the original booking and never create a second
    payable request.
    """
    user = _require_customer_session()
    key = (idempotency_key or "").strip()
    if len(key) < 16 or len(key) > 128:
        frappe.throw(_("A valid consultation idempotency key is required."))

    try:
        starts = get_datetime(starts_at)
    except Exception:
        frappe.throw(_("A valid consultation start date and time is required."))
    if not starts or starts <= now_datetime():
        frappe.throw(_("The consultation start time must be in the future."))
    duration = cint(duration_minutes) or 60
    if duration < 15 or duration > 240:
        frappe.throw(_("Consultation duration must be between 15 and 240 minutes."))
    organization = _resolve_customer_organization(user, organization_ref)

    key_hash = hashlib.sha256(
        f"{user}:consultation-booking:{key}".encode("utf-8")
    ).hexdigest()
    request_fingerprint = hashlib.sha256(
        f"{starts}|{duration}|{organization or ''}".encode("utf-8")
    ).hexdigest()

    existing = frappe.db.get_value(
        "Consultation Booking",
        {"idempotency_key_hash": key_hash},
        ["name", "request_fingerprint"],
        as_dict=True,
    )
    if existing:
        if existing.request_fingerprint != request_fingerprint:
            frappe.throw(_("This idempotency key was already used for a different booking request."))
        return _consultation_booking_result(frappe.get_doc("Consultation Booking", existing.name))

    doc = frappe.get_doc({
        "doctype": "Consultation Booking",
        "client_user": user,
        "organization": organization,
        "starts_at": starts,
        "duration_minutes": duration,
        "session_amount": 0,
        "currency": "EGP",
        "booking_status": "Requested",
        "payment_status": "Awaiting Transfer",
        "idempotency_key_hash": key_hash,
        "request_fingerprint": request_fingerprint,
    })
    try:
        doc.insert(ignore_permissions=True)
    except frappe.DuplicateEntryError:
        # A concurrent retry may win the unique-key insert. Resolve the
        # committed winner and return it only when the request is identical.
        existing = frappe.db.get_value(
            "Consultation Booking",
            {"idempotency_key_hash": key_hash},
            ["name", "request_fingerprint"],
            as_dict=True,
        )
        if not existing:
            raise
        if existing.request_fingerprint != request_fingerprint:
            frappe.throw(_("This idempotency key was already used for a different booking request."))
        return _consultation_booking_result(frappe.get_doc("Consultation Booking", existing.name))

    record_audit_event(
        event_time=now_datetime(),
        actor=user,
        action="Consultation Booking Created",
        reference_doctype="Consultation Booking",
        reference_name=doc.name,
        summary="Customer portal booking request",
    )
    return _consultation_booking_result(doc)

@frappe.whitelist(methods=["GET"])
def get_my_consultation_bookings(limit=30):
    user = _require_customer_session()
    safe_limit = max(1, min(cint(limit) or 30, 50))
    return frappe.get_all(
        "Consultation Booking",
        filters={"client_user": user},
        fields=[
            "name", "starts_at", "duration_minutes", "session_amount",
            "currency", "booking_status", "payment_status", "creation",
        ],
        order_by="starts_at desc",
        limit_page_length=safe_limit,
    )


@frappe.whitelist(methods=["GET"])
def get_my_payment_references(limit=30):
    user = _require_customer_session()
    safe_limit = max(1, min(cint(limit) or 30, 50))
    return frappe.get_all(
        "Payment Reference",
        filters={"payer_user": user},
        fields=["name", "booking", "amount", "currency", "reference_text", "status", "creation"],
        order_by="creation desc",
        limit_page_length=safe_limit,
    )


@frappe.whitelist(methods=["POST"])
def set_consultation_booking_amount(booking, amount, currency="EGP"):
    user = _require_booking_operations()
    amount = flt(amount)
    currency = (currency or "EGP").strip().upper()
    if amount <= 0:
        frappe.throw(_("Session amount must be greater than zero."))
    if currency not in BOOKING_CURRENCIES:
        frappe.throw(_("Unsupported booking currency."))
    doc = frappe.get_doc("Consultation Booking", booking)
    if doc.booking_status != "Requested" or doc.payment_status != "Awaiting Transfer":
        frappe.throw(_("The session amount can only be set for a pending booking awaiting transfer."))
    doc.session_amount = amount
    doc.currency = currency
    doc.save(ignore_permissions=True)
    record_audit_event(
        event_time=now_datetime(),
        actor=user,
        action="Consultation Booking Amount Set",
        reference_doctype="Consultation Booking",
        reference_name=doc.name,
        summary=f"Session amount set in {currency}",
    )
    return {"name": doc.name, "session_amount": doc.session_amount, "currency": doc.currency}


def _payment_reference_fingerprint(booking_name, reference_text):
    normalized = " ".join((reference_text or "").split()).casefold()
    if not normalized:
        return ""
    return hashlib.sha256(
        f"{booking_name}\x1f{normalized}".encode("utf-8")
    ).hexdigest()


@frappe.whitelist(methods=["POST"])
def submit_payment_reference(booking, reference_text):
    """Submit a transfer reference; amount and payer are derived server-side."""
    user = _require_customer_session()
    booking_name = (booking or "").strip()
    reference_text = " ".join((reference_text or "").split())
    if not booking_name:
        frappe.throw(_("A consultation booking is required."))
    if not reference_text or len(reference_text) > 160:
        frappe.throw(_("A transfer reference of 1 to 160 characters is required."))

    # Serialize submissions for a booking. The unique fingerprint below also
    # protects against retries after rejection and concurrent inserts.
    frappe.db.sql(
        "select name from `tabConsultation Booking` where name = %s for update",
        booking_name,
    )
    booking_doc = frappe.get_doc("Consultation Booking", booking_name)
    if booking_doc.client_user != user:
        frappe.throw(_("You cannot submit a payment reference for another customer's booking."), frappe.PermissionError)
    if booking_doc.booking_status != "Requested" or booking_doc.payment_status != "Awaiting Transfer":
        frappe.throw(_("This booking is not awaiting a transfer reference."))
    if flt(booking_doc.session_amount) <= 0:
        frappe.throw(_("The session amount must be set by EGID Operations before submitting a transfer reference."))

    active_reference = frappe.db.exists("Payment Reference", {
        "booking": booking_name,
        "status": ["in", ["Submitted", "Verified"]],
    })
    if active_reference:
        frappe.throw(_("An active payment reference already exists for this booking."))

    fingerprint = _payment_reference_fingerprint(booking_name, reference_text)
    if frappe.db.exists("Payment Reference", {"reference_fingerprint": fingerprint}):
        frappe.throw(_("This transfer reference has already been submitted for this booking, including a rejected submission."))

    # Legacy rows created before the fingerprint field existed are checked as
    # well, so deployment does not reopen a rejected reference for reuse.
    history = frappe.get_all(
        "Payment Reference",
        filters={"booking": booking_name},
        fields=["name", "reference_text"],
        limit_page_length=0,
    )
    if any(
        " ".join((row.reference_text or "").split()).casefold()
        == " ".join(reference_text.split()).casefold()
        for row in history
    ):
        frappe.throw(_("This transfer reference has already been submitted for this booking, including a rejected submission."))

    payment = frappe.get_doc({
        "doctype": "Payment Reference",
        "booking": booking_name,
        "payer_user": user,
        "amount": booking_doc.session_amount,
        "currency": booking_doc.currency,
        "payment_method": "Bank Transfer",
        "reference_text": reference_text,
        "reference_fingerprint": fingerprint,
        "status": "Submitted",
    })
    payment.insert(ignore_permissions=True)
    record_audit_event(
        event_time=now_datetime(),
        actor=user,
        action="Payment Reference Submitted",
        reference_doctype="Payment Reference",
        reference_name=payment.name,
        summary=f"Transfer reference submitted for {booking_name}",
    )
    return {
        "name": payment.name,
        "booking": payment.booking,
        "amount": payment.amount,
        "currency": payment.currency,
        "reference_text": payment.reference_text,
        "status": payment.status,
    }

@frappe.whitelist(methods=["POST"])
def review_payment_reference(payment_reference, status, review_notes=None):
    user = _require_booking_operations(allow_finance=True)
    status = (status or "").strip().title()
    if status not in {"Verified", "Rejected"}:
        frappe.throw(_("Payment review status must be Verified or Rejected."))
    doc = frappe.get_doc("Payment Reference", payment_reference)
    if doc.status != "Submitted":
        frappe.throw(_("Only a submitted payment reference may be reviewed."))
    doc.status = status
    doc.review_notes = (review_notes or "").strip()
    if status == "Verified":
        doc.verified_by = user
        doc.verified_at = now_datetime()
    doc.save(ignore_permissions=True)
    record_audit_event(
        event_time=now_datetime(),
        actor=user,
        action=f"Payment Reference {status}",
        reference_doctype="Payment Reference",
        reference_name=doc.name,
        summary=f"Payment reference {status.lower()} for {doc.booking}",
    )
    # Deliberately do not confirm the booking here. Verification and booking
    # confirmation are separate audited operations.
    return {"name": doc.name, "status": doc.status, "verified_by": doc.verified_by, "verified_at": doc.verified_at}


@frappe.whitelist(methods=["POST"])
def confirm_consultation_booking(booking):
    user = _require_booking_operations()
    doc = frappe.get_doc("Consultation Booking", booking)
    if doc.booking_status != "Requested":
        frappe.throw(_("Only a requested booking may be confirmed."))
    verified_payment = frappe.db.exists("Payment Reference", {
        "booking": doc.name,
        "status": "Verified",
    })
    if not verified_payment:
        frappe.throw(_("A verified payment reference is required before confirming the booking."))
    doc.booking_status = "Confirmed"
    doc.payment_status = "Verified"
    doc.save(ignore_permissions=True)
    record_audit_event(
        event_time=now_datetime(),
        actor=user,
        action="Consultation Booking Confirmed",
        reference_doctype="Consultation Booking",
        reference_name=doc.name,
        summary="Booking confirmed after payment verification",
    )
    return {"name": doc.name, "booking_status": doc.booking_status, "payment_status": doc.payment_status}
