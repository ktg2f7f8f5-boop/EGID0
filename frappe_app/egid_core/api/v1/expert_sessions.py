"""Controlled client/expert scheduling; approval and ownership are enforced server-side."""
from urllib.parse import urlparse

import frappe
from frappe import _

from egid_core.workflow_flags import preserve_workflow_flags
from frappe.utils import escape_html, get_datetime, get_time, getdate, now_datetime

STAFF_ROLES = {"System Manager", "EGID Owner", "EGID Project Manager", "EGID Verification Officer"}
ASSIGNMENT_ROLES = {"EGID Project Manager", "System Manager"}
EXPERT_ROLE = "EGID Expert"
ACTIVE = {"Confirmed", "Rescheduled"}
TRANSITIONS = {
    "Requested": {"Proposed", "Confirmed", "Cancelled"},
    "Proposed": {"Confirmed", "Rescheduled", "Cancelled"},
    "Confirmed": {"Rescheduled", "Cancelled", "Completed"},
    "Rescheduled": {"Confirmed", "Cancelled", "Completed"},
    "Cancelled": set(),
    "Completed": set(),
}
SESSION_FIELDS = [
    "name", "service_request", "client_user", "expert_profile", "expert_user",
    "session_type", "preferred_start", "preferred_end", "scheduled_start",
    "scheduled_end", "session_status", "session_mode", "location", "requested_at",
]


def _actor():
    user = frappe.session.user
    if not user or user == "Guest":
        frappe.throw(_("يلزم تسجيل الدخول."), frappe.PermissionError)
    return user, set(frappe.get_roles(user))


def _require_expert_staff(roles):
    from egid_core.security import require_expert_operations_staff

    return require_expert_operations_staff("expert_operations")


def _payload(payload):
    if isinstance(payload, str):
        try:
            payload = frappe.parse_json(payload)
        except Exception:
            frappe.throw(_("بيانات الطلب يجب أن تكون JSON صحيحة."))
    if not isinstance(payload, dict):
        frappe.throw(_("بيانات الطلب يجب أن تكون كائناً."))
    return payload


def _range(start, end, label, required=False):
    if bool(start) != bool(end):
        frappe.throw(_("يجب إدخال بداية ونهاية الفترة {0} معاً.").format(label))
    if required and not (start and end):
        frappe.throw(_("يجب تحديد بداية ونهاية الفترة {0}.").format(label))
    if start and get_datetime(end) <= get_datetime(start):
        frappe.throw(_("نهاية الفترة {0} يجب أن تكون بعد بدايتها.").format(label))


def _approved_expert(user):
    if not user or EXPERT_ROLE not in set(frappe.get_roles(user)):
        return None
    return frappe.db.get_value(
        "EGID Expert Profile",
        {"provider_user": user, "approval_status": "Approved"},
        "name",
    )


def _availability_actor(target_user=None):
    user, roles = _actor()
    staff = bool(roles & STAFF_ROLES)
    if staff:
        _require_expert_staff(roles)
    if EXPERT_ROLE not in roles and not staff:
        frappe.throw(_("إدارة التوافر متاحة للخبير المعتمد أو فريق EGID فقط."), frappe.PermissionError)
    target = (target_user or user) if staff else user
    if not _approved_expert(target):
        frappe.throw(_("لا يمكن إدارة التوافر إلا لخبير معتمد ومربوط بحساب EGID Expert."), frappe.PermissionError)
    if not staff and target != user:
        frappe.throw(_("يمكن للخبير إدارة توافره الشخصي فقط."), frappe.PermissionError)
    return user, target, staff


def _validate_slot(values):
    weekdays = {"Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"}
    if values.get("weekday") not in weekdays:
        frappe.throw(_("اختر يوم أسبوع صحيحاً."))
    if not values.get("start_time") or not values.get("end_time"):
        frappe.throw(_("وقت بداية ونهاية التوافر مطلوبان."))
    if get_time(values["end_time"]) <= get_time(values["start_time"]):
        frappe.throw(_("وقت نهاية التوافر يجب أن يكون بعد البداية؛ قسّم الفترات العابرة لمنتصف الليل."))
    if values.get("valid_from") and values.get("valid_until") and getdate(values["valid_until"]) < getdate(values["valid_from"]):
        frappe.throw(_("تاريخ نهاية التوافر لا يمكن أن يسبق بدايته."))
    if values.get("session_mode") and values["session_mode"] not in {"Any", "Online", "In Person", "Phone"}:
        frappe.throw(_("طريقة الجلسة غير مدعومة."))
    if values.get("availability_notes") and len(values["availability_notes"]) > 1000:
        frappe.throw(_("ملاحظات التوافر تتجاوز الحد المسموح."))


@frappe.whitelist()
def get_my_expert_availability(expert_user=None):
    _user, target, _scope = _availability_actor(expert_user)
    return frappe.get_all(
        "EGID Expert Availability",
        filters={"expert_user": target},
        fields=["name", "expert_user", "weekday", "start_time", "end_time",
                "valid_from", "valid_until", "session_mode", "enabled"],
        order_by="weekday asc, start_time asc",
        limit_page_length=100,
    )


@frappe.whitelist(methods=["POST"])
def save_expert_availability(payload=None):
    data = _payload(payload)
    allowed = {"name", "expert_user", "weekday", "start_time", "end_time",
               "valid_from", "valid_until", "session_mode", "enabled", "availability_notes"}
    if set(data) - allowed:
        frappe.throw(_("حقول التوافر تحتوي على عناصر غير مسموح بها."))
    _user, target, _scope = _availability_actor(data.get("expert_user"))
    values = {key: value for key, value in data.items() if key not in {"name", "expert_user"}}
    existing = None
    if data.get("name"):
        existing = frappe.get_doc("EGID Expert Availability", data["name"])
        if existing.expert_user != target:
            frappe.throw(_("سجل التوافر لا يخص هذا الخبير."), frappe.PermissionError)
        merged = {key: existing.get(key) for key in (
            "weekday", "start_time", "end_time", "valid_from", "valid_until", "session_mode", "availability_notes"
        )}
        _validate_slot({**merged, **values})
        existing.update(values)
        existing.save(ignore_permissions=True)
        doc = existing
    else:
        _validate_slot(values)
        doc = frappe.get_doc({"doctype": "EGID Expert Availability", "expert_user": target, **values})
        doc.insert(ignore_permissions=True)
    return {"name": doc.name, "expert_user": target, "weekday": doc.weekday,
            "start_time": doc.start_time, "end_time": doc.end_time, "enabled": doc.enabled}


@frappe.whitelist(methods=["POST"])
def delete_expert_availability(name=None):
    doc = frappe.get_doc("EGID Expert Availability", (name or "").strip())
    _user, target, _scope = _availability_actor(doc.expert_user)
    if doc.expert_user != target:
        frappe.throw(_("لا تملك صلاحية حذف سجل التوافر."), frappe.PermissionError)
    doc.delete(ignore_permissions=True)
    return {"deleted": True, "name": name}


@frappe.whitelist(methods=["POST"])
def request_expert_session(payload=None):
    from egid_core.security import require_egid_client
    user = require_egid_client("expert_session_request")
    from egid_core.control_center import require_open
    require_open("Consulting and Experts")
    roles = set(frappe.get_roles(user))
    data = _payload(payload)
    allowed = {"service_request", "session_type", "preferred_start", "preferred_end", "session_mode", "client_notes"}
    if set(data) - allowed:
        frappe.throw(_("طلب الجلسة يحتوي على حقول غير مسموح بها."))
    request_name = (data.get("service_request") or "").strip()
    request = frappe.get_doc("EGID Service Request", request_name)
    if request.requested_by != user:
        frappe.throw(_("طلب الخدمة لا يخص حسابك."), frappe.PermissionError)
    session_type = (data.get("session_type") or "").strip()
    valid_types = {"Consultation", "Technical Review", "Legal Consultation", "Financial Consultation",
                   "Engineering Consultation", "Licensing Consultation", "Other"}
    if session_type not in valid_types:
        frappe.throw(_("نوع الجلسة غير مدعوم."))
    _range(data.get("preferred_start"), data.get("preferred_end"), _("الموعد المفضل"))
    mode = data.get("session_mode") or None
    if mode and mode not in {"Online", "In Person", "Phone"}:
        frappe.throw(_("طريقة الجلسة غير مدعومة."))
    notes = (data.get("client_notes") or "").strip()
    if len(notes) > 2000:
        frappe.throw(_("ملاحظات العميل تتجاوز الحد المسموح."))
    doc = frappe.get_doc({
        "doctype": "EGID Expert Session",
        "service_request": request.name,
        "client_user": user,
        "session_type": session_type,
        "preferred_start": data.get("preferred_start"),
        "preferred_end": data.get("preferred_end"),
        "session_mode": mode,
        "client_notes": escape_html(notes) if notes else None,
        "session_status": "Requested",
        "requested_at": now_datetime(),
    })
    doc.insert(ignore_permissions=True)
    return {"name": doc.name, "session_status": doc.session_status}


@frappe.whitelist()
def get_my_expert_sessions():
    user, roles = _actor()
    if roles & STAFF_ROLES:
        _require_expert_staff(roles)
        filters = {}
    elif EXPERT_ROLE in roles and _approved_expert(user):
        filters = {"expert_user": user}
    elif "EGID Client" in roles:
        filters = {"client_user": user}
    else:
        frappe.throw(_("لا تملك صلاحية عرض جلسات الخبراء."), frappe.PermissionError)
    return frappe.get_all(
        "EGID Expert Session",
        filters=filters,
        fields=SESSION_FIELDS,
        order_by="requested_at desc",
        limit_page_length=100,
    )


def _check_expert_availability(expert_user, start, end, mode=None):
    start_dt, end_dt = get_datetime(start), get_datetime(end)
    if start_dt.date() != end_dt.date():
        frappe.throw(_("يجب أن تقع الجلسة داخل فترة توافر يومية واحدة."))
    weekday = start_dt.strftime("%A")
    rows = frappe.get_all(
        "EGID Expert Availability",
        filters={"expert_user": expert_user, "weekday": weekday, "enabled": 1},
        fields=["start_time", "end_time", "valid_from", "valid_until", "session_mode"],
        limit_page_length=100,
    )
    start_time, end_time = get_time(start_dt), get_time(end_dt)
    for row in rows:
        if row.valid_from and getdate(row.valid_from) > start_dt.date():
            continue
        if row.valid_until and getdate(row.valid_until) < start_dt.date():
            continue
        if mode and row.session_mode not in (None, "", "Any", mode):
            continue
        if get_time(row.start_time) <= start_time and get_time(row.end_time) >= end_time:
            return
    frappe.throw(_("الموعد المختار خارج ساعات التوافر المعتمدة لهذا الخبير."))


def _check_expert_conflict(expert_user, start, end, exclude=None):
    values = {"expert": expert_user, "start": get_datetime(start), "end": get_datetime(end)}
    sql = """SELECT name FROM `tabEGID Expert Session`
             WHERE expert_user = %(expert)s
               AND session_status IN ('Confirmed', 'Rescheduled')
               AND scheduled_start < %(end)s AND scheduled_end > %(start)s"""
    if exclude:
        sql += " AND name != %(exclude)s"
        values["exclude"] = exclude
    # This must be a locking (current) read, not a consistent snapshot read.
    # Under InnoDB REPEATABLE READ, a plain SELECT can reuse a snapshot created
    # before waiting for the day mutex and miss a booking committed by the
    # transaction that held that mutex. FOR UPDATE reads the latest committed
    # version after the mutex is acquired, closing that MVCC race.
    sql += " LIMIT 1 FOR UPDATE"
    if frappe.db.sql(sql, values):
        frappe.throw(_("هذا الخبير لديه جلسة مؤكدة تتعارض مع الموعد المحدد."))


def _meeting_url(value):
    value = (value or "").strip()
    if not value:
        return None
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.netloc or len(value) > 500:
        frappe.throw(_("رابط الاجتماع يجب أن يكون HTTPS صالحاً وبحد أقصى 500 حرف."))
    return value


@frappe.whitelist(methods=["POST"])
def manage_expert_session(session_name=None, payload=None):
    user, roles = _actor()
    data = _payload(payload)
    allowed = {"session_status", "expert_user", "scheduled_start", "scheduled_end",
               "session_mode", "location", "meeting_url"}
    if set(data) - allowed:
        frappe.throw(_("تحديث الجلسة يحتوي على حقول غير مسموح بها."))
    doc = frappe.get_doc("EGID Expert Session", (session_name or "").strip())
    staff = bool(roles & STAFF_ROLES)
    if staff:
        _require_expert_staff(roles)
    assigned_expert = EXPERT_ROLE in roles and doc.expert_user == user and bool(_approved_expert(user))
    if not (staff or assigned_expert):
        frappe.throw(_("إدارة الجلسة متاحة لفريق EGID أو الخبير المعين والمعتمد فقط."), frappe.PermissionError)
    if "expert_user" in data:
        if not staff:
            frappe.throw(_("إسناد الخبير أو تغييره من صلاحية فريق EGID فقط."), frappe.PermissionError)
        if not (roles & ASSIGNMENT_ROLES):
            frappe.throw(_("إسناد الخبير وتحديث مسؤول طلب الخدمة متاح لمدير المشروع أو مدير النظام فقط."), frappe.PermissionError)
        target = data.get("expert_user") or None
        profile = _approved_expert(target)
        if target and not profile:
            frappe.throw(_("لا يمكن إسناد الجلسة إلا إلى خبير معتمد ومربوط بحسابه."))
        doc.expert_user = target
        doc.expert_profile = profile
    current = doc.session_status
    next_status = data.get("session_status", current)
    if not isinstance(next_status, str) or (next_status != current and next_status not in TRANSITIONS.get(current, set())):
        frappe.throw(_("انتقال حالة الجلسة غير مسموح."))
    start = data.get("scheduled_start", doc.scheduled_start)
    end = data.get("scheduled_end", doc.scheduled_end)
    if next_status in ACTIVE:
        _range(start, end, _("الموعد المؤكد"), required=True)
        if not doc.expert_user or not doc.expert_profile or _approved_expert(doc.expert_user) != doc.expert_profile:
            frappe.throw(_("يجب إسناد خبير معتمد ونشط قبل تأكيد الجلسة."))
        # Reuse the transaction-scoped day mutex to prevent concurrent double-booking.
        from egid_core.api.v1.requests import _lock_consultation_days
        _lock_consultation_days(start, end)
        _check_expert_availability(doc.expert_user, start, end, data.get("session_mode", doc.session_mode))
        _check_expert_conflict(doc.expert_user, start, end, exclude=doc.name)
    else:
        _range(start, end, _("الموعد المجدول"))
    doc.scheduled_start, doc.scheduled_end = start, end
    doc.session_status = next_status
    if "session_mode" in data:
        mode = data.get("session_mode") or None
        if mode and mode not in {"Online", "In Person", "Phone"}:
            frappe.throw(_("طريقة الجلسة غير مدعومة."))
        doc.session_mode = mode
    if "location" in data:
        location = (data.get("location") or "").strip()
        if len(location) > 255:
            frappe.throw(_("الموقع يتجاوز الحد المسموح."))
        doc.location = location or None
    if "meeting_url" in data:
        doc.meeting_url = _meeting_url(data["meeting_url"])
    doc.save(ignore_permissions=True)
    if "expert_user" in data:
        service_request_doc = frappe.get_doc("EGID Service Request", doc.service_request)
        service_request_doc.assigned_to = doc.expert_user
        with preserve_workflow_flags("egid_service_request_workflow_action"):
            service_request_doc.save(ignore_permissions=True)
    return {"name": doc.name, "session_status": doc.session_status, "expert_user": doc.expert_user,
            "scheduled_start": doc.scheduled_start, "scheduled_end": doc.scheduled_end}
