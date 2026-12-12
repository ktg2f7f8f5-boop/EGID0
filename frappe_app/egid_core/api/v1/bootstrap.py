import frappe


EGID_ROLE_DESCRIPTIONS = {
    "System Manager": "إدارة النظام والصلاحيات العامة",
    "EGID Client": "حساب العميل ومتابعة طلباته ومشروعاته المملوكة",
    "EGID Verification Officer": "التحقق من الأصول والتراخيص والمستندات",
    "EGID Brokerage Officer": "الوساطة والاستفسارات والملفات والصفقات المسندة",
    "EGID Finance Officer": "الاطلاع المالي والمراجعات المالية والمهام المسندة",
    "EGID Project Manager": "إدارة دورة المشروع وتنسيق الخدمات والاعتمادات",
    "EGID Consultant": "الخدمات والاستشارات ضمن نطاق الصلاحيات الممنوحة",
    "EGID Expert": "الوصول الخارجي المحدود وفق التكليف",
    "EGID Read Only Auditor": "الاطلاع والتدقيق دون صلاحيات تعديل",
    "EGID AI Operations Manager": "إدارة تشغيل وكلاء الذكاء الاصطناعي",
    "EGID AI Agent Supervisor": "الإشراف ومراجعة مهام الوكلاء",
}

PERMISSION_DOCTYPES = (
    "EGID Project",
    "EGID Service Request",
    "EGID Industrial Asset",
    "EGID License Compliance Record",
    "EGID Brokerage Case",
    "EGID Brokerage Mandate",
    "EGID Brokerage Deal",
    "EGID Brokerage Commission",
    "EGID Asset Inquiry",
    "Task",
    "Event",
)


def _doctype_permissions(user, doctype):
    if not frappe.db.exists("DocType", doctype):
        return {"available": False, "read": False, "create": False, "write": False, "delete": False}
    result = {"available": True}
    for action in ("read", "create", "write", "delete"):
        try:
            result[action] = bool(frappe.has_permission(doctype, ptype=action, user=user))
        except Exception:
            result[action] = False
    return result


@frappe.whitelist(allow_guest=True, methods=["GET"])
def get_context():
    user = frappe.session.user
    authenticated = bool(user and user != "Guest")
    roles = frappe.get_roles(user) if authenticated else []
    role_set = set(roles)

    permission_matrix = {}
    if authenticated:
        permission_matrix = {
            doctype: _doctype_permissions(user, doctype)
            for doctype in PERMISSION_DOCTYPES
        }

    capabilities = {
        # Public catalogue access is intentionally available to guests.
        "read_published_assets": True,
        "submit_asset": authenticated and bool(role_set.intersection({
            "EGID Client", "EGID Consultant", "EGID Project Manager", "System Manager"
        })),
        "create_inquiry": authenticated and bool(role_set.intersection({
            "EGID Client", "EGID Brokerage Officer", "System Manager"
        })),
        "review_assets": bool(role_set.intersection({"System Manager", "EGID Verification Officer"})),
        "manage_inquiries": bool(role_set.intersection({"System Manager", "EGID Brokerage Officer"})),
        "view_projects": bool(role_set.intersection({
            "System Manager", "EGID Project Manager", "EGID Verification Officer",
            "EGID Read Only Auditor", "EGID Brokerage Officer", "EGID Finance Officer"
        })),
        "manage_projects": bool(role_set.intersection({"System Manager", "EGID Project Manager"})),
        "manage_licenses": bool(role_set.intersection({
            "System Manager", "EGID Project Manager", "EGID Verification Officer"
        })),
        "manage_brokerage": bool(role_set.intersection({
            "System Manager", "EGID Project Manager", "EGID Brokerage Officer"
        })),
        "review_consultation_payments": bool(role_set.intersection({
            "System Manager", "EGID Project Manager", "EGID Finance Officer"
        })),
        "audit_read_only": "EGID Read Only Auditor" in role_set,
        "manage_ai_operations": bool(role_set.intersection({
            "System Manager", "EGID AI Operations Manager", "EGID AI Agent Supervisor"
        })),
    }

    return {
        "user": user,
        "authenticated": authenticated,
        "roles": roles,
        "egid_roles": [role for role in roles if role in EGID_ROLE_DESCRIPTIONS],
        "role_descriptions": EGID_ROLE_DESCRIPTIONS,
        "permission_matrix": permission_matrix,
        "language": frappe.local.lang or "ar",
        "capabilities": capabilities,
    }
