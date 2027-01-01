"""Controlled EGID client onboarding for Frappe v16.

Guest users can submit an application and retrieve its status with a one-time
tracking token. EGID access is granted only after a human verification officer
approves a pre-existing Frappe Website User account.
"""
import hashlib
import hmac
import re
import secrets
from contextlib import contextmanager

import frappe
from frappe import _

from egid_core.account_phone import normalize_phone
from egid_core.account_sessions import end_sessions_after_commit

from egid_core.workflow_flags import preserve_workflow_flags

from egid_core.privacy import PRIVACY_POLICY_VERSION


CONSENT = (
    "أوافق على استخدام بيانات التواصل لمراجعة طلب التسجيل والرد عليه "
    "وفق سياسة الخصوصية وقانون حماية البيانات الشخصية المصري رقم 151 لسنة 2020."
)
POLICY_VERSION = PRIVACY_POLICY_VERSION
OPEN_STATUSES = ("Pending Review", "Under Verification", "Approved", "Suspended")
PHONE_PATTERN = re.compile(r"^\+?[0-9][0-9\s().-]{7,18}$")
EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")

IP_RATE_LIMIT = 6
IP_RATE_WINDOW_SECONDS = 900
CONTACT_RATE_LIMIT = 3
CONTACT_RATE_WINDOW_SECONDS = 86400


@contextmanager
def _workflow_write():
    """Permit protected onboarding state changes only inside authorized APIs."""
    with preserve_workflow_flags("egid_client_onboarding_workflow"):
        yield



def _require_reviewer():
    from egid_core.security import require_system_manager, require_verification_officer

    user = frappe.session.user
    roles = set(frappe.get_roles(user)) if user and user != "Guest" else set()
    if "EGID Verification Officer" in roles:
        return require_verification_officer("client_onboarding_review")
    if "System Manager" in roles:
        return require_system_manager("client_onboarding_governance")
    frappe.throw(_("يلزم مسؤول تحقق مخوّل لتنفيذ هذا الإجراء."), frappe.PermissionError)


def _allow_role_change(user):
    """The reviewer has no permission on accounts. This one save, after every check of the step, may change the client role."""
    user.flags.ignore_permissions = True


def _normalise_contact(email=None, phone=None):
    email = (email or "").strip().lower()
    phone = (phone or "").strip()
    if not email and not phone:
        frappe.throw(_("أدخل البريد الإلكتروني أو رقم الهاتف على الأقل."))
    if email and (len(email) > 140 or not EMAIL_PATTERN.fullmatch(email)):
        frappe.throw(_("صيغة البريد الإلكتروني غير صحيحة."))
    if phone and (len(phone) > 40 or not PHONE_PATTERN.fullmatch(phone)):
        frappe.throw(_("صيغة رقم الهاتف غير صحيحة."))
    return email, phone


def _increment_rate_limit(raw_key, limit, window_seconds):
    """Use Redis INCR+EXPIRE atomically; keys contain hashes, not raw PII."""
    cache = frappe.cache()
    cache_key = cache.make_key(raw_key)
    count = cache.eval(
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
        window_seconds,
    )
    if int(count or 0) > limit:
        frappe.throw(_("تم تجاوز عدد محاولات التسجيل المسموح. يرجى المحاولة لاحقاً."))


def _rate_limit_submission(email, phone):
    request_ip = (
        getattr(frappe.local, "request_ip", None)
        or getattr(getattr(frappe.local, "request", None), "remote_addr", None)
        or "unknown"
    )
    ip_hash = hashlib.sha256(str(request_ip).encode("utf-8")).hexdigest()
    _increment_rate_limit(
        "egid:client-onboarding:ip:" + ip_hash,
        IP_RATE_LIMIT,
        IP_RATE_WINDOW_SECONDS,
    )
    for contact in (email, phone):
        if contact:
            contact_hash = hashlib.sha256(contact.encode("utf-8")).hexdigest()
            _increment_rate_limit(
                "egid:client-onboarding:contact:" + contact_hash,
                CONTACT_RATE_LIMIT,
                CONTACT_RATE_WINDOW_SECONDS,
            )


def _save_workflow_record(doc):
    with _workflow_write():
        doc.save(ignore_permissions=True)


def _record_internal_event(doc, message):
    # The DocType is restricted to verification staff and System Manager.
    # Frappe's tracked document history remains the immutable state-change trail.
    doc.add_comment("Comment", text=message)


@frappe.whitelist(methods=["POST"], allow_guest=True)
def submit_client_onboarding(
    applicant_name,
    email=None,
    phone=None,
    company_name=None,
    preferred_channel="Phone",
    privacy_consent=0,
):
    """Create a pending application only; never creates a user or grants a role."""
    from egid_core.control_center import require_open
    require_open("Account Registration")
    if str(privacy_consent).lower() not in ("1", "true", "yes"):
        frappe.throw(_("يلزم قبول موافقة الخصوصية لإرسال طلب التسجيل."))

    if not isinstance(applicant_name, str):
        frappe.throw(_("يرجى إدخال الاسم الكامل."))
    applicant_name = applicant_name.strip()
    company_name = (company_name or "").strip()
    if len(applicant_name) < 2 or len(applicant_name) > 140:
        frappe.throw(_("يرجى إدخال اسم صحيح لا يتجاوز 140 حرفاً."))
    if len(company_name) > 140:
        frappe.throw(_("اسم الشركة لا يجب أن يتجاوز 140 حرفاً."))

    email, phone = _normalise_contact(email, phone)
    if preferred_channel not in ("Phone", "Email", "WhatsApp"):
        frappe.throw(_("وسيلة التواصل غير صحيحة."))
    if preferred_channel == "Email" and not email:
        frappe.throw(_("أدخل البريد الإلكتروني لاستخدامه كوسيلة التواصل المفضلة."))
    if preferred_channel in ("Phone", "WhatsApp") and not phone:
        frappe.throw(_("أدخل رقم الهاتف لاستخدامه كوسيلة التواصل المفضلة."))

    _rate_limit_submission(email, phone)

    # Check both identifiers independently; supplying both must not bypass a
    # duplicate phone check. Keep the response generic to avoid account lookup.
    for fieldname, value in (("email", email), ("phone", phone)):
        if value and frappe.db.exists(
            "EGID Client Onboarding",
            {fieldname: value, "status": ["in", list(OPEN_STATUSES)]},
        ):
            frappe.throw(_("يوجد طلب تسجيل قائم بهذه البيانات بالفعل."))

    status_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(status_token.encode("utf-8")).hexdigest()
    doc = frappe.get_doc({
        "doctype": "EGID Client Onboarding",
        "applicant_name": applicant_name,
        "company_name": company_name or None,
        "email": email or None,
        "phone": phone or None,
        "preferred_channel": preferred_channel,
        "privacy_consent": 1,
        "consent_text": CONSENT,
        "consent_timestamp": frappe.utils.now_datetime(),
        "policy_version": POLICY_VERSION,
        "status": "Pending Review",
        "identity_verified": 0,
        "status_token_hash": token_hash,
    })
    doc.insert(ignore_permissions=True)
    return {
        "application_id": doc.name,
        "status": doc.status,
        "status_token": status_token,
        "message": _(
            "تم استلام طلب التسجيل للمراجعة. لم يتم إنشاء حساب أو منح صلاحية EGID بعد. "
            "احتفظ برقم الطلب ورمز المتابعة."
        ),
    }


@frappe.whitelist(methods=["POST"], allow_guest=True)
def get_client_onboarding_status(application_id, status_token):
    """Return a minimal status view protected by the one-time-issued tracking token."""
    application_id = (application_id or "").strip()
    status_token = (status_token or "").strip()
    if not application_id or not status_token or len(status_token) > 160:
        frappe.throw(_("تعذر التحقق من بيانات المتابعة."), frappe.PermissionError)

    record = frappe.db.get_value(
        "EGID Client Onboarding",
        application_id,
        ["status", "status_token_hash"],
        as_dict=True,
    )
    candidate_hash = hashlib.sha256(status_token.encode("utf-8")).hexdigest()
    stored_hash = (record or {}).get("status_token_hash") or ""
    if not record or not hmac.compare_digest(candidate_hash, stored_hash):
        frappe.throw(_("تعذر التحقق من بيانات المتابعة."), frappe.PermissionError)

    messages = {
        "Pending Review": "طلبك مستلم وفي انتظار المراجعة.",
        "Under Verification": "طلبك قيد التحقق من البيانات والهوية.",
        "Approved": "تم اعتماد طلبك وتفعيل صلاحية عميل EGID.",
        "Rejected": "تم إغلاق الطلب. يرجى التواصل مع EGID لمعرفة الإجراء التالي.",
        "Suspended": "تم تعليق صلاحية العميل. يرجى التواصل مع EGID.",
    }
    return {
        "application_id": application_id,
        "status": record.status,
        "status_label": _(record.status),
        "message": _(messages.get(record.status, "حالة الطلب غير متاحة.")),
    }


@frappe.whitelist(methods=["POST"])
def review_client_onboarding(
    application_id,
    decision,
    identity_verified=0,
    verification_method=None,
    verification_reference=None,
    target_user=None,
    review_note=None,
):
    """Advance the application through human review and least-privilege approval."""
    reviewer = _require_reviewer()
    if decision not in ("Under Verification", "Approve", "Reject"):
        frappe.throw(_("قرار المراجعة غير صحيح."))
    if not isinstance(application_id, str) or not application_id.strip():
        frappe.throw(_("رقم طلب التسجيل مطلوب."))
    if review_note is not None and not isinstance(review_note, str):
        frappe.throw(_("ملاحظة المراجعة يجب أن تكون نصاً."))
    review_note = (review_note or "").strip()[:2000]

    request = frappe.get_doc("EGID Client Onboarding", application_id.strip())
    if request.status not in ("Pending Review", "Under Verification"):
        frappe.throw(_("لا يمكن تغيير طلب مغلق أو معتمد."))

    request.reviewed_by = reviewer
    request.reviewed_on = frappe.utils.now_datetime()
    request.review_note = review_note or None

    if decision == "Under Verification":
        if request.status != "Pending Review":
            frappe.throw(_("يمكن بدء التحقق من الطلبات الجديدة فقط."))
        request.status = "Under Verification"
        request.identity_verified = 0
        _save_workflow_record(request)
        _record_internal_event(request, "بدأ مسؤول EGID التحقق من طلب التسجيل.")
        return {"application_id": request.name, "status": request.status}

    if decision == "Reject":
        if not review_note:
            frappe.throw(_("يجب توثيق سبب رفض الطلب."))
        request.status = "Rejected"
        request.identity_verified = 0
        _save_workflow_record(request)
        _record_internal_event(request, "تم رفض طلب التسجيل مع توثيق السبب في سجل المراجعة.")
        return {"application_id": request.name, "status": request.status}

    if request.status != "Under Verification":
        frappe.throw(_("يجب نقل الطلب إلى مرحلة التحقق قبل الاعتماد."))
    if str(identity_verified).lower() not in ("1", "true", "yes"):
        frappe.throw(_("لا يمكن الاعتماد قبل إتمام التحقق من الهوية."))
    if verification_method not in (
        "In-person review",
        "Official company email",
        "Official company documents",
        "Authorized representative review",
    ):
        frappe.throw(_("حدد وسيلة تحقق معتمدة."))
    verification_reference = (verification_reference or "").strip()
    if not verification_reference or len(verification_reference) > 200:
        frappe.throw(_("سجل مرجع إثبات التحقق في سجل المراجعة."))
    if not target_user or not frappe.db.exists("User", target_user):
        frappe.throw(_("يجب ربط الطلب بحساب مستخدم موجود ومحدد."))

    user = frappe.get_doc("User", target_user)
    if user.user_type != "Website User" or not user.enabled:
        frappe.throw(_("لا يمكن اعتماد حساب غير مفعّل أو حساب موظف داخلي."))
    if request.email and (user.email or "").strip().lower() != request.email:
        frappe.throw(_("البريد الإلكتروني للحساب لا يطابق طلب التسجيل."))
    if request.phone:
        registered_phone = (user.mobile_no or user.phone or "").strip()
        submitted_digits, registered_digits = (
            re.sub(r"\D", "", normalize_phone(phone) or phone) for phone in (request.phone, registered_phone))
        if not registered_digits or registered_digits != submitted_digits:
            frappe.throw(_("رقم الهاتف للحساب لا يطابق طلب التسجيل."))
    if not request.email and not request.phone:
        frappe.throw(_("لا توجد وسيلة تواصل يمكن مطابقتها."))
    if not frappe.db.exists("Role", "EGID Client"):
        frappe.throw(_("دور EGID Client غير مثبت."))
    if "EGID Client" in set(frappe.get_roles(target_user)):
        frappe.throw(_("الحساب يحمل صلاحية EGID Client بالفعل؛ يلزم فحص سجل الاعتماد السابق."))

    _allow_role_change(user)
    user.add_roles("EGID Client")
    request.identity_verified = 1
    request.verification_method = verification_method
    request.verification_reference = verification_reference
    request.target_user = target_user
    request.status = "Approved"
    request.approved_by = reviewer
    request.approved_on = frappe.utils.now_datetime()
    _save_workflow_record(request)
    _record_internal_event(request, "تم التحقق من الهوية واعتماد حساب العميل ومنحه دور EGID Client.")
    return {
        "application_id": request.name,
        "status": request.status,
        "target_user": target_user,
        "role_granted": "EGID Client",
    }


@frappe.whitelist(methods=["POST"])
def suspend_egid_client(target_user, reason):
    """Revoke EGID Client access and preserve the suspension decision in history."""
    reviewer = _require_reviewer()
    reason = (reason or "").strip()
    if not reason or len(reason) > 2000:
        frappe.throw(_("يجب تسجيل سبب تعليق الحساب."))
    if not target_user or not frappe.db.exists("User", target_user):
        frappe.throw(_("حساب المستخدم غير موجود."))

    approved = frappe.get_all(
        "EGID Client Onboarding",
        filters={"target_user": target_user, "status": "Approved"},
        fields=["name"],
        order_by="modified desc",
        limit_page_length=5,
    )
    if not approved:
        frappe.throw(_("لا يوجد اعتماد عميل نشط لهذا الحساب."))

    user = frappe.get_doc("User", target_user)
    if "EGID Client" not in set(frappe.get_roles(target_user)):
        frappe.throw(_("الحساب لا يحمل صلاحية EGID Client حالياً."))
    _allow_role_change(user)
    user.remove_roles("EGID Client")
    end_sessions_after_commit(target_user)

    for row in approved:
        request = frappe.get_doc("EGID Client Onboarding", row.name)
        request.status = "Suspended"
        request.suspended_by = reviewer
        request.suspended_on = frappe.utils.now_datetime()
        request.review_note = reason
        _save_workflow_record(request)
        _record_internal_event(request, "تم تعليق صلاحية EGID Client. سبب التعليق موثق في سجل المراجعة.")

    return {"target_user": target_user, "role_removed": "EGID Client", "status": "Suspended"}


@frappe.whitelist(methods=["POST"])
def reinstate_egid_client(target_user, reason):
    """Restore a previously approved, suspended Website User after human review."""
    reviewer = _require_reviewer()
    reason = (reason or "").strip()
    if not reason or len(reason) > 2000:
        frappe.throw(_("يجب تسجيل سبب إعادة التفعيل."))
    if not target_user or not frappe.db.exists("User", target_user):
        frappe.throw(_("حساب المستخدم غير موجود."))

    suspended = frappe.get_all(
        "EGID Client Onboarding",
        filters={"target_user": target_user, "status": "Suspended"},
        fields=["name"],
        order_by="modified desc",
        limit_page_length=1,
    )
    if not suspended:
        frappe.throw(_("لا يوجد طلب عميل معلّق يمكن إعادة تفعيله."))

    user = frappe.get_doc("User", target_user)
    if user.user_type != "Website User" or not user.enabled:
        frappe.throw(_("لا يمكن إعادة تفعيل حساب غير مفعّل أو حساب موظف داخلي."))
    if "EGID Client" in set(frappe.get_roles(target_user)):
        frappe.throw(_("صلاحية EGID Client مفعّلة بالفعل."))

    _allow_role_change(user)
    user.add_roles("EGID Client")
    request = frappe.get_doc("EGID Client Onboarding", suspended[0].name)
    request.status = "Approved"
    request.approved_by = reviewer
    request.approved_on = frappe.utils.now_datetime()
    request.reviewed_by = reviewer
    request.reviewed_on = frappe.utils.now_datetime()
    request.review_note = reason
    _save_workflow_record(request)
    _record_internal_event(request, "أعيد تفعيل صلاحية EGID Client بعد مراجعة بشرية.")
    return {"target_user": target_user, "role_granted": "EGID Client", "status": "Approved"}
