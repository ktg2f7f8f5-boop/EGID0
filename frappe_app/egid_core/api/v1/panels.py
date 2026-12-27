"""Work panels: one for the owner and senior management, one for each administration role."""
import frappe
from frappe import _

OPEN_REQUESTS = ["not in", ["Completed", "Closed", "Rejected", "Excluded", "Cancelled"]]
NEW_REQUESTS = ("طلبات خدمة جديدة", "New service requests", "EGID Service Request", {"status": "Received"})
OPEN_SERVICE_REQUESTS = ("طلبات خدمة مفتوحة", "Open service requests", "EGID Service Request", {"status": OPEN_REQUESTS})
ACTIVE_PROJECTS = ("مشروعات نشطة", "Active projects", "EGID Project", {"project_status": "Active"})
STOPPED_PROJECTS = ("مشروعات فيها توقف مفتوح", "Projects with an open stop", "EGID Project", {"open_stops": [">", 0]})
NEW_MESSAGES = ("رسائل عملاء جديدة", "New client messages", "EGID Request Message", {"kind": "Client Message", "status": "New"})
REPLIES_TO_APPROVE = ("ردود رسمية تنتظر الاعتماد", "Official replies awaiting approval", "EGID Request Message", {"status": "Reviewed"})
REPLIES_TO_REVIEW = ("ردود رسمية تنتظر المراجعة", "Official replies awaiting review", "EGID Request Message", {"status": "Pending Review"})
COMPANY_MESSAGES = ("رسائل شركات تنتظر مراجعتك", "Company messages awaiting your review", "EGID Company Message", {"status": "New"})
BLOCKED_CLIENT = ("رسائل عملاء محظورة", "Blocked client messages", "EGID Request Message", {"status": "Blocked"})
BLOCKED_COMPANY = ("رسائل شركات محظورة", "Blocked company messages", "EGID Company Message", {"status": "Blocked"})
COMPANY_REVIEW = ("شركات تنتظر المراجعة", "Companies awaiting review", "EGID Partner Company", {"status": "Awaiting Review"})
ASSIGNMENTS = ("إسنادات شركات تنتظر الموافقة", "Company assignments awaiting approval", "EGID Company Assignment", {"status": "Awaiting Approval"})
PENDING_ASSETS = ("أصول تنتظر المراجعة", "Assets awaiting review", "EGID Industrial Asset", {"verification_status": "Pending Review"})
PENDING_CLIENTS = ("طلبات تسجيل عملاء جديدة", "New client registrations", "EGID Client Onboarding", {"status": "Pending Review"})
NEW_INQUIRIES = ("استفسارات جديدة", "New inquiries", "EGID Asset Inquiry", {"status": "New"})
OPEN_CASES = ("ملفات وساطة مفتوحة", "Open brokerage cases", "EGID Brokerage Case", {"status": ["not in", ["Won", "Lost"]]})
PUBLISHED_PRODUCTS = ("منتجات منشورة في المتجر", "Published store products", "EGID Store Product", {"publication_status": "Published"})
AI_AWAITING = ("مساعدون ووكلاء ينتظرون التفعيل", "Assistants and agents awaiting approval", "EGID AI Assistant", {"status": "Awaiting Approval"})
ANSWERS_AWAITING = ("ردود جاهزة تنتظر التفعيل", "Ready answers awaiting approval", "EGID AI Answer", {"status": "Awaiting Approval"})
AI_ENABLED = ("مساعدون ووكلاء مفعّلون", "Enabled assistants and agents", "EGID AI Assistant", {"status": "Enabled"})
AI_STAFF = (("مساعدون ووكلاء أعيدوا للتعديل", "Assistants and agents returned for changes", "EGID AI Assistant", {"status": "Returned"}),
            AI_AWAITING, ANSWERS_AWAITING, AI_ENABLED)

QUEUES = {
    "EGID Owner": (
        ("إيصالات وساطة تنتظر اعتمادك", "Brokerage receipts awaiting your approval", "EGID Brokerage Payment Receipt",
         {"owner_approval_status": "Pending Owner Approval", "reconciliation_status": "Reconciled"}),
        ("مدفوعات استشارات تنتظر اعتمادك", "Consultation payments awaiting your approval", "EGID Service Request",
         {"finance_review_status": "Approved", "owner_approval_status": "Awaiting Finance Review"}),
        ("طلبات اطلاع مشترك تنتظر موافقتك", "Shared access awaiting your approval", "EGID Shared Access", {"status": "Awaiting Owner"}),
        REPLIES_TO_APPROVE, ASSIGNMENTS, BLOCKED_CLIENT, BLOCKED_COMPANY, ACTIVE_PROJECTS, STOPPED_PROJECTS, OPEN_SERVICE_REQUESTS,
        ("خبراء قيد المراجعة", "Experts under review", "EGID Expert Profile", {"approval_status": ["in", ["Applied", "Under Review"]]}),
        PUBLISHED_PRODUCTS, AI_AWAITING, ANSWERS_AWAITING, AI_ENABLED,
    ),
    "System Manager": (NEW_REQUESTS, PENDING_CLIENTS, PENDING_ASSETS, NEW_INQUIRIES),
    "EGID Project Manager": (
        NEW_REQUESTS, NEW_MESSAGES, COMPANY_MESSAGES, ASSIGNMENTS, BLOCKED_CLIENT, BLOCKED_COMPANY, REPLIES_TO_APPROVE, ACTIVE_PROJECTS, STOPPED_PROJECTS,
        ("طلبات اطلاع مشترك تنتظر موافقتك", "Shared access awaiting your approval", "EGID Shared Access", {"status": "Draft"}),
        ("تراخيص تحتاج بيانات إضافية", "Licences needing more information", "EGID License Compliance Record",
         {"status": "Additional Information Required"}),
        ("منتجات متجر قيد التجهيز", "Store products in preparation", "EGID Store Product", {"publication_status": "Draft"}),
    ),
    "EGID Verification Officer": (
        PENDING_ASSETS, PENDING_CLIENTS, COMPANY_REVIEW, REPLIES_TO_REVIEW,
        ("تراخيص قيد المراجعة", "Licences under review", "EGID License Compliance Record", {"status": "Under Review"}),
        ("منتجات متجر تنتظر المراجعة", "Store products awaiting review", "EGID Store Product", {"publication_status": "In Review"}),
    ),
    "EGID Brokerage Officer": (
        NEW_INQUIRIES, NEW_MESSAGES, COMPANY_MESSAGES, BLOCKED_CLIENT, BLOCKED_COMPANY, OPEN_CASES,
        ("تفويضات تنتظر الاعتماد", "Mandates awaiting approval", "EGID Brokerage Mandate", {"status": "Pending Approval"}),
    ),
    "EGID Finance Officer": (
        ("إيصالات تنتظر المطابقة", "Receipts awaiting reconciliation", "EGID Brokerage Payment Receipt",
         {"reconciliation_status": "Pending Reconciliation"}),
        ("مدفوعات استشارات تنتظر المراجعة", "Consultation payments awaiting review", "EGID Service Request",
         {"consultation_payment_status": "Under Review"}),
        ("عمولات معلقة", "Pending commissions", "EGID Brokerage Commission", {"status": "Pending"}),
    ),
    "EGID Read Only Auditor": (OPEN_SERVICE_REQUESTS, ACTIVE_PROJECTS, STOPPED_PROJECTS, OPEN_CASES, PUBLISHED_PRODUCTS),
    "EGID AI Operations Manager": AI_STAFF,
    "EGID AI Agent Supervisor": AI_STAFF,
}


def panel_role(user=None):
    """The single staff role that decides which panel an account gets, or None."""
    from egid_core.security import has_conflicted_egid_roles

    user = user or frappe.session.user
    if user in ("Guest", "Administrator"):
        return None
    roles = set(frappe.get_roles(user))
    matching = roles.intersection(QUEUES)
    if len(matching) != 1 or "EGID Client" in roles or has_conflicted_egid_roles(roles):
        return None
    return matching.pop()


@frappe.whitelist(methods=["GET"])
def get_panel():
    """Counts only, each limited to records the current account may read."""
    role = panel_role()
    if not role:
        frappe.throw(_("You are not permitted to perform this operation."), frappe.PermissionError)
    return {
        "layer": "management" if role == "EGID Owner" else "administration",
        "role": role,
        "queues": [
            {
                "title_ar": title_ar, "title_en": title_en, "doctype": doctype, "filters": filters,
                "count": len(frappe.get_list(doctype, filters=filters, pluck="name", limit=0)),
            }
            for title_ar, title_en, doctype, filters in QUEUES[role]
            if frappe.has_permission(doctype, "read")
        ],
    }
