import frappe
from frappe import _


EGID_ROLE_DESCRIPTIONS = {
    "System Manager": "إدارة النظام والصلاحيات العامة",
    "EGID Client": "حساب العميل ومتابعة طلباته ومشروعاته المملوكة",
    "EGID Verification Officer": "التحقق من الأصول والتراخيص والمستندات",
    "EGID Brokerage Officer": "الوساطة والاستفسارات والملفات والصفقات المسندة",
    "EGID Finance Officer": "الاطلاع المالي والمراجعات المالية والمهام المسندة",
    "EGID Project Manager": "إدارة دورة المشروع وتنسيق الخدمات والاعتمادات",
    "EGID Consultant": "الخدمات والاستشارات ضمن نطاق الصلاحيات الممنوحة",
    "EGID Expert": "الوصول الخارجي المحدود وفق التكليف",
    "EGID Company": "حساب شركة يرد على الطلبات المسندة إليه من خلال EGID فقط",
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
        return {"available": False, "read": False, "create": False, "write": False, "delete": False, "submit": False, "cancel": False}
    result = {"available": True}
    for action in ("read", "create", "write", "delete", "submit", "cancel"):
        try:
            result[action] = bool(frappe.has_permission(doctype, ptype=action, user=user))
        except Exception:
            result[action] = False
    return result


@frappe.whitelist(allow_guest=True, methods=["GET"])
def get_context():
    from frappe.sessions import get_csrf_token

    from egid_core.api.v1.panels import panel_role
    from egid_core.security import has_conflicted_egid_roles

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

    # Capabilities mirror the same dedicated-role boundaries as the server APIs.
    # They are presentation hints only; every mutation is re-authorized server-side.
    active_actor = authenticated and user != "Administrator"
    conflicts = {
        "System Manager": {
            "EGID Owner", "EGID Finance Officer", "EGID Project Manager",
            "EGID Verification Officer", "EGID Brokerage Officer",
            "EGID Read Only Auditor", "EGID Client", "EGID Expert", "EGID Consultant",
            "EGID AI Operations Manager", "EGID AI Agent Supervisor",
        },
        "EGID Project Manager": {
            "System Manager", "EGID Owner", "EGID Finance Officer",
            "EGID Verification Officer", "EGID Brokerage Officer", "EGID Read Only Auditor",
        },
        "EGID Verification Officer": {
            "System Manager", "EGID Owner", "EGID Finance Officer",
            "EGID Project Manager", "EGID Brokerage Officer", "EGID Read Only Auditor",
        },
        "EGID Brokerage Officer": {
            "System Manager", "EGID Owner", "EGID Finance Officer",
            "EGID Project Manager", "EGID Verification Officer", "EGID Read Only Auditor",
        },
        "EGID Finance Officer": {
            "EGID Owner", "System Manager", "EGID Project Manager",
            "EGID Verification Officer", "EGID Brokerage Officer", "EGID Read Only Auditor",
        },
        "EGID Owner": {
            "EGID Finance Officer", "System Manager", "EGID Project Manager",
            "EGID Verification Officer", "EGID Brokerage Officer", "EGID Read Only Auditor",
        },
    }

    def dedicated(role):
        return bool(
            active_actor and role in role_set
            and not has_conflicted_egid_roles(role_set)
            and not role_set.intersection(conflicts.get(role, set()))
        )

    client_only = bool(
        active_actor and "EGID Client" in role_set
        and not has_conflicted_egid_roles(role_set)
        and not role_set.intersection({
            "System Manager", "EGID Owner", "EGID Verification Officer",
            "EGID Brokerage Officer", "EGID Finance Officer", "EGID Project Manager",
            "EGID Consultant", "EGID Expert", "EGID Read Only Auditor",
            "EGID AI Operations Manager", "EGID AI Agent Supervisor",
        })
    )
    ai_staff = bool(
        active_actor
        and role_set.intersection({"EGID AI Operations Manager", "EGID AI Agent Supervisor"})
        and not has_conflicted_egid_roles(role_set)
        and not role_set.intersection({
            "System Manager", "EGID Owner", "EGID Verification Officer",
            "EGID Brokerage Officer", "EGID Finance Officer", "EGID Project Manager",
            "EGID Read Only Auditor", "EGID Client", "EGID Expert", "EGID Consultant",
        })
    )
    system_manager = dedicated("System Manager")
    project_manager = dedicated("EGID Project Manager")
    verifier = dedicated("EGID Verification Officer")
    brokerage = dedicated("EGID Brokerage Officer")
    finance = dedicated("EGID Finance Officer")
    owner = dedicated("EGID Owner")
    auditor = bool(
        active_actor and "EGID Read Only Auditor" in role_set
        and not has_conflicted_egid_roles(role_set)
        and not role_set.intersection({
            "System Manager", "EGID Owner", "EGID Finance Officer",
            "EGID Project Manager", "EGID Verification Officer", "EGID Brokerage Officer",
        })
    )

    capabilities = {
        "read_published_assets": True,
        "submit_asset": client_only,
        "create_inquiry": client_only,
        "review_assets": verifier,
        "view_asset_review_queue": verifier or system_manager,
        "manage_inquiries": brokerage or system_manager,
        "view_own_portal": client_only,
        "view_company_portal": bool(active_actor and "EGID Company" in role_set and not has_conflicted_egid_roles(role_set)),
        "view_projects": (
            system_manager or project_manager or verifier or auditor or brokerage or finance or owner
        ),
        "manage_projects": project_manager,
        "manage_licenses": project_manager or verifier,
        "manage_brokerage": brokerage or system_manager,
        "review_consultation_payments": finance,
        "approve_financial_disclosure": owner,
        "audit_read_only": auditor,
        "view_panel": panel_role(user) is not None,
        "edit_site_content": system_manager or project_manager or owner,
        "manage_ai_operations": system_manager or ai_staff,
    }

    return {
        "user": user,
        "authenticated": authenticated,
        "roles": roles,
        "egid_roles": [role for role in roles if role in EGID_ROLE_DESCRIPTIONS],
        "role_descriptions": {role: _(text) for role, text in EGID_ROLE_DESCRIPTIONS.items()},
        "permission_matrix": permission_matrix,
        "language": frappe.local.lang or "ar",
        # The person's own details, to fill their request forms.
        "contact": frappe.db.get_value("User", user, ["full_name", "mobile_no"], as_dict=True) if authenticated else None,
        "capabilities": capabilities,
        # Same-origin clients send this header on every write; guests have no session token.
        "csrf_token": get_csrf_token() if authenticated else None,
    }
