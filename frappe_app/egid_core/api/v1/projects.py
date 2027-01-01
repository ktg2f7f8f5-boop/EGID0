"""Canonical project orchestration APIs for EGID.

Projects are the lifecycle anchor. Domain records remain owned by their
respective modules and are linked here rather than duplicated.
"""
import frappe
from frappe import _

from egid_core.egid_projects import project_flow
from egid_core.egid_projects.project_paths import PATHS
from egid_core.workflow_flags import preserve_workflow_flags


STAFF_ROLES = {"System Manager", "EGID Project Manager", "EGID Verification Officer"}
STAGE_ORDER = [
    "Opportunity", "Pre-Feasibility", "Feasibility", "Site Selection",
    "Land / Facility Acquisition", "Licensing", "Design & Engineering",
    "Financing", "Procurement", "Construction & Installation",
    "Pre-Operation", "Operation", "Expansion", "Closed",
]
STATUS_TRANSITIONS = {
    "Draft": {"Under Review", "Cancelled"},
    "Under Review": {"Active", "On Hold", "Cancelled"},
    "Active": {"On Hold", "Completed", "Cancelled"},
    "On Hold": {"Active", "Cancelled"},
    "Completed": {"Archived"},
    "Cancelled": {"Archived"},
    "Archived": set(),
}
RESPONSIBILITY_TRANSITIONS = {
    "Not Started": {"In Progress", "Deferred"},
    "In Progress": {"Under Review", "Blocked", "Deferred"},
    "Under Review": {"In Progress", "Blocked", "Completed"},
    "Blocked": {"In Progress", "Deferred"},
    "Deferred": {"Not Started"},
    "Completed": set(),
}
PROJECT_LINK_ROLES = {
    "EGID Service Request": {"System Manager", "EGID Project Manager", "EGID Verification Officer"},
    "EGID Industrial Asset": {"System Manager", "EGID Project Manager", "EGID Verification Officer"},
    "EGID License Compliance Record": {"System Manager", "EGID Project Manager", "EGID Verification Officer"},
    "EGID Asset Inquiry": {"System Manager", "EGID Project Manager", "EGID Verification Officer", "EGID Brokerage Officer"},
    "EGID Brokerage Case": {"System Manager", "EGID Project Manager", "EGID Brokerage Officer"},
    "EGID Brokerage Mandate": {"System Manager", "EGID Project Manager", "EGID Brokerage Officer"},
    "EGID Brokerage Deal": {"System Manager", "EGID Project Manager", "EGID Brokerage Officer"},
    "CRM Lead": {"System Manager", "EGID Project Manager", "EGID Verification Officer", "EGID Brokerage Officer"},
    "CRM Deal": {"System Manager", "EGID Project Manager", "EGID Brokerage Officer"},
    "CRM Organization": {"System Manager", "EGID Project Manager", "EGID Verification Officer", "EGID Brokerage Officer"},
    "Sales Invoice": {"EGID Finance Officer"},
    "Purchase Invoice": {"EGID Finance Officer"},
    "Payment Entry": {"EGID Finance Officer"},
    "Task": {"System Manager", "EGID Project Manager", "EGID Verification Officer", "EGID Brokerage Officer", "EGID Finance Officer"},
    "Event": {"System Manager", "EGID Project Manager", "EGID Verification Officer", "EGID Brokerage Officer", "EGID Finance Officer"},
}
# Compatibility labels used by earlier API clients and tests. The Dynamic Link
# child table persists the canonical Frappe DocType names above.
PROJECT_LINK_ROLES.update({
    "Service Request": PROJECT_LINK_ROLES["EGID Service Request"],
    "Industrial Asset": PROJECT_LINK_ROLES["EGID Industrial Asset"],
    "License Compliance Record": PROJECT_LINK_ROLES["EGID License Compliance Record"],
    "Asset Inquiry": PROJECT_LINK_ROLES["EGID Asset Inquiry"],
    "Brokerage Case": PROJECT_LINK_ROLES["EGID Brokerage Case"],
    "Brokerage Mandate": PROJECT_LINK_ROLES["EGID Brokerage Mandate"],
    "Brokerage Deal": PROJECT_LINK_ROLES["EGID Brokerage Deal"],
})
REFERENCE_TYPE_ALIASES = {
    "Service Request": "EGID Service Request",
    "Industrial Asset": "EGID Industrial Asset",
    "License Compliance Record": "EGID License Compliance Record",
    "Brokerage Case": "EGID Brokerage Case",
    "Brokerage Mandate": "EGID Brokerage Mandate",
    "Brokerage Deal": "EGID Brokerage Deal",
    "Asset Inquiry": "EGID Asset Inquiry",
}

REFERENCE_TYPES = {
    "EGID Service Request": "EGID Service Request",
    "EGID Industrial Asset": "EGID Industrial Asset",
    "EGID License Compliance Record": "EGID License Compliance Record",
    "EGID Brokerage Case": "EGID Brokerage Case",
    "EGID Brokerage Mandate": "EGID Brokerage Mandate",
    "EGID Brokerage Deal": "EGID Brokerage Deal",
    "EGID Asset Inquiry": "EGID Asset Inquiry",
    "CRM Lead": "CRM Lead",
    "CRM Deal": "CRM Deal",
    "CRM Organization": "CRM Organization",
    "Sales Invoice": "Sales Invoice",
    "Purchase Invoice": "Purchase Invoice",
    "Payment Entry": "Payment Entry",
    "Task": "Task",
    "Event": "Event",
}


def _require_project_staff():
    if frappe.session.user == "Guest" or not set(frappe.get_roles()).intersection(STAFF_ROLES):
        frappe.throw(_("غير مصرح بتنفيذ هذا الإجراء."), frappe.PermissionError)


def _require_project_manager_staff():
    from egid_core.security import require_project_manager
    return require_project_manager("project_management")


def _get_project(name):
    project = frappe.get_doc("EGID Project", name)
    project.check_permission("write")
    return project


def _require_project_link_access(reference_type, project, user=None, roles=None):
    # Normalize legacy display labels before applying the domain-specific role
    # matrix. Persisted Dynamic Link values remain canonical DocType names.
    from egid_core.security import (
        has_conflicted_finance_roles,
        require_brokerage_operator,
        require_finance_operator,
        require_project_manager,
        require_verification_officer,
    )

    reference_type = REFERENCE_TYPE_ALIASES.get(reference_type, reference_type)
    user = user or frappe.session.user
    roles = set(frappe.get_roles(user) if roles is None else roles)
    if user in {"Guest", "Administrator"} or has_conflicted_finance_roles(roles):
        frappe.throw(_("غير مصرح بربط هذا النوع من السجلات بالمشروع."), frappe.PermissionError)

    financial_reference_types = {"Sales Invoice", "Purchase Invoice", "Payment Entry"}
    if reference_type in financial_reference_types:
        require_finance_operator("project_financial_reference_link")
        if project.finance_officer == user:
            return
        frappe.throw(
            _("المستندات المالية لا يربطها بالمشروع إلا موظف المالية المعيّن عليه."),
            frappe.PermissionError,
        )

    if "EGID Project Manager" in roles:
        require_project_manager("project_reference_link")
        return
    if "EGID Verification Officer" in roles and reference_type in {
        "EGID Service Request", "EGID Industrial Asset", "EGID License Compliance Record",
        "EGID Asset Inquiry", "CRM Lead", "CRM Organization", "Task", "Event",
    }:
        require_verification_officer("project_reference_link")
        return
    if "System Manager" in roles:
        if roles.intersection({
            "EGID Owner", "EGID Finance Officer", "EGID Project Manager",
            "EGID Verification Officer", "EGID Brokerage Officer", "EGID Read Only Auditor",
        }):
            frappe.throw(_("حساب مدير النظام يحمل أدواراً متعارضة مع هذا الإجراء."), frappe.PermissionError)
        return
    if (
        "EGID Brokerage Officer" in roles
        and reference_type in {
            "EGID Asset Inquiry", "EGID Brokerage Case", "EGID Brokerage Mandate", "EGID Brokerage Deal",
            "CRM Lead", "CRM Deal", "CRM Organization", "Task", "Event",
        }
        and project.brokerage_officer == user
    ):
        require_brokerage_operator("project_brokerage_reference_link")
        return
    if (
        "EGID Finance Officer" in roles
        and reference_type in {"Task", "Event"}
        and project.finance_officer == user
    ):
        require_finance_operator("project_finance_reference_link")
        return
    frappe.throw(_("غير مصرح بربط هذا النوع من السجلات بهذا المشروع أو لم يتم إسناده إليك."), frappe.PermissionError)


def _validate_project_manager(project_manager):
    from egid_core.security import validate_project_assignee

    return validate_project_assignee(
        project_manager, {"EGID Project Manager"}, "project_manager_assignment"
    )


def _get_project_dashboard_filters(user, roles):
    """Build the least-privilege dashboard scope for the current EGID roles."""
    from egid_core.security import (
        has_conflicted_finance_roles,
        require_project_manager,
        require_verification_officer,
    )

    roles = set(roles or ())
    if has_conflicted_finance_roles(roles):
        frappe.throw(_("لا يمكن عرض لوحة المشروعات لحساب يحمل أدواراً متعارضة."), frappe.PermissionError)
    if "EGID Project Manager" in roles:
        require_project_manager("project_dashboard_read")
    if "EGID Verification Officer" in roles:
        require_verification_officer("project_dashboard_read")
    if "System Manager" in roles and roles.intersection({
        "EGID Owner", "EGID Finance Officer", "EGID Project Manager",
        "EGID Verification Officer", "EGID Brokerage Officer", "EGID Read Only Auditor",
    }):
        frappe.throw(_("حساب مدير النظام يحمل أدواراً متعارضة مع لوحة المشروعات."), frappe.PermissionError)
    if "EGID Read Only Auditor" in roles and roles.intersection({
        "EGID Owner", "EGID Finance Officer", "EGID Project Manager",
        "EGID Verification Officer", "EGID Brokerage Officer", "System Manager",
    }):
        frappe.throw(_("حساب المراجع يحمل أدواراً متعارضة مع لوحة المشروعات."), frappe.PermissionError)
    if roles.intersection({
        "System Manager", "EGID Project Manager",
        "EGID Verification Officer", "EGID Read Only Auditor",
    }):
        return {}

    has_brokerage = "EGID Brokerage Officer" in roles
    has_finance = "EGID Finance Officer" in roles
    if has_brokerage and has_finance:
        # A user holding both domain roles must see the union of their own
        # assignments, not only the first matching domain.
        assigned = frappe.get_all(
            "EGID Project",
            or_filters=[
                ["EGID Project", "brokerage_officer", "=", user],
                ["EGID Project", "finance_officer", "=", user],
            ],
            pluck="name",
        )
        return {"name": ["in", assigned or ["__egid_no_assigned_project__"]]}
    if has_brokerage:
        return {"brokerage_officer": user}
    if has_finance:
        return {"finance_officer": user}
    frappe.throw(_("لا تملك صلاحية عرض لوحة المشروعات."), frappe.PermissionError)


@frappe.whitelist(methods=["GET"])
def get_egid_project_overview():
    """Return a bounded, role-scoped project dashboard without exposing private notes."""
    user = frappe.session.user
    roles = set(frappe.get_roles(user))
    if user == "Guest":
        frappe.throw(_("يلزم تسجيل الدخول لعرض لوحة المشروعات."), frappe.PermissionError)

    filters = _get_project_dashboard_filters(user, roles)

    statuses = ["Draft", "Under Review", "Active", "On Hold", "Completed", "Cancelled", "Archived"]
    status_totals = {
        status: frappe.db.count("EGID Project", {**filters, "project_status": status})
        for status in statuses
    }
    stage_totals = {
        stage: frappe.db.count("EGID Project", {**filters, "project_stage": stage})
        for stage in STAGE_ORDER
    }
    projects = frappe.get_all(
        "EGID Project",
        filters=filters,
        fields=[
            "name", "project_title", "project_type", "project_stage",
            "project_status", "priority", "project_manager",
            "target_start_date", "target_completion_date", "modified",
        ],
        order_by="modified desc",
        limit_page_length=10,
    )
    return {
        "total_projects": sum(status_totals.values()),
        "status_totals": status_totals,
        "stage_totals": stage_totals,
        "recent_projects": projects,
        "scope": "all" if not filters else "assigned",
    }


def approved_financials(request_names):
    """Fees of these requests, only where both finance and the owner approved showing them."""
    if not request_names:
        return {}
    rows = frappe.get_all(
        "EGID Service Request",
        filters={
            "name": ["in", request_names],
            "finance_review_status": "Approved",
            "owner_approval_status": "Approved",
        },
        fields=[
            "name", "consultation_fee_amount", "consultation_fee_currency",
            "consultation_amount_paid", "consultation_remaining_balance",
            "consultation_payment_status", "consultation_due_date", "finance_reviewed_on",
        ],
        limit_page_length=50,
    )
    from egid_core.control_center import pauses, waited
    periods = pauses("Consulting and Experts") if rows else []
    return {row.name: {
        "fee_amount": row.consultation_fee_amount,
        "currency": row.consultation_fee_currency,
        "amount_paid": row.consultation_amount_paid,
        "remaining_balance": row.consultation_remaining_balance,
        "payment_state": row.consultation_payment_status,
        "due_date": waited(row.consultation_due_date, periods, row.get("finance_reviewed_on")),
    } for row in rows}


def _my_brokerage(user):
    """The customer's own asset inquiries and viewings, without internal notes or staff names."""
    inquiries = frappe.get_all(
        "EGID Asset Inquiry", filters={"requested_by": user},
        fields=["name", "subject", "asset", "inquiry_kind", "preferred_date", "preferred_contact_window", "status", "creation"],
        order_by="creation desc", limit=50)
    viewings = frappe.get_all(
        "EGID Brokerage Viewing", filters={"client": user},
        fields=["name", "industrial_asset", "scheduled_at", "status", "client_acknowledged_on"],
        order_by="scheduled_at desc", limit=50)
    # Only approved terms are shown; a draft rate is never presented as agreed.
    mandates = frappe.get_all(
        "EGID Brokerage Mandate", filters={"client": user, "status": ["in", ["Active", "Completed"]]},
        fields=["name", "industrial_asset", "mandate_type", "exclusivity", "commission_basis", "commission_value", "currency",
                "commission_payer", "commission_tax_treatment", "protection_period_months", "start_date", "end_date", "status"],
        order_by="creation desc", limit=50)
    return {"inquiries": inquiries, "viewings": viewings, "mandates": mandates}


@frappe.whitelist(methods=["GET"])
def get_my_egid_portal_overview():
    """Return a safe, owner-scoped customer summary without granting Desk project reads."""
    from egid_core.security import require_egid_client
    from egid_core.api.v1.shared_access import shared_with
    user = require_egid_client("customer_portal_overview")

    requests = frappe.get_all(
        "EGID Service Request",
        filters={"requested_by": user},
        fields=["name", "request_type", "subject", "status", "project_reference",
                "requested_consultation_datetime", "consultation_appointment_status",
                "creation", "modified"],
        order_by="modified desc",
        limit_page_length=50,
    )
    projects = frappe.get_all(
        "EGID Project",
        filters={"client_user": user},
        fields=["name", "project_title", "project_type", "project_stage", "project_status",
                "target_start_date", "target_completion_date", "parent_project", "modified",
                "currency", "show_costs_to_client"],
        order_by="modified desc",
        limit_page_length=50,
    )
    project_names = [project.name for project in projects]
    milestones = frappe.get_all(
        "EGID Project Milestone",
        filters={"parent": ["in", project_names or ["__egid_no_customer_projects__"]],
                 "parenttype": "EGID Project", "parentfield": "milestones"},
        fields=["parent", "step_code", "milestone_title", "title_en", "lifecycle_stage", "status",
                "planned_start", "started_on", "target_date", "completed_on", "delay_reason", "planned_cost", "actual_cost"],
        order_by="parent asc, idx asc",
        limit_page_length=500,
    )
    milestones_by_project = {}
    for milestone in milestones:
        milestones_by_project.setdefault(milestone.parent, []).append(milestone)
    for project in projects:
        project["milestones"] = milestones_by_project.get(project.name, [])
        project["stops"] = []
        shown = project.pop("show_costs_to_client", 0)
        for milestone in project["milestones"]:
            # Costs stay internal until the manager turns them on for this project.
            if not shown:
                milestone.pop("planned_cost", None)
                milestone.pop("actual_cost", None)
    projects_by_name = {project.name: project for project in projects}
    open_stops = frappe.get_all(
        "EGID Project Stop",
        filters={"parent": ["in", project_names], "parenttype": "EGID Project", "ended_on": ["is", "not set"]},
        fields=["parent", "step_code", "cause", "responsible_party", "required_action", "started_on", "review_date"],
        order_by="parent asc, idx asc",
        limit_page_length=500,
    ) if project_names else []
    for stop in open_stops:
        # The reason and the delay notes stay internal; the client sees only what the client has to do.
        if stop.responsible_party != "Client":
            stop.required_action = None
        project = projects_by_name[stop.pop("parent")]
        if project.project_status not in project_flow.FINISHED:
            project["stops"].append(stop)

    # Financial disclosure is a separate projection, gated by both approvals.
    financials = approved_financials([request.name for request in requests])
    financial_fieldnames = (
        "consultation_fee_amount", "consultation_fee_currency",
        "consultation_amount_paid", "consultation_remaining_balance",
        "consultation_payment_status", "consultation_due_date",
    )
    for request in requests:
        # Never expose raw financial fields from the initial owner-scoped query.
        # The separate summary is attached only after both finance and owner approvals.
        for fieldname in financial_fieldnames:
            request.pop(fieldname, None)
        request["financial_summary"] = financials.get(request.name)

    return {"customer": user, "total_requests": len(requests), "total_projects": len(projects),
            "requests": requests, "projects": projects, **_my_brokerage(user), "shared": shared_with(user), "scope": "owner_only"}

@frappe.whitelist(methods=["POST"])
def create_egid_project(project_title, project_type, client_name, company_name=None,
                        client_phone=None, client_email=None, project_summary=None,
                        industrial_activity=None, governorate=None, city=None,
                        industrial_zone=None, target_start_date=None,
                        target_completion_date=None, estimated_investment=None,
                        currency="EGP", project_manager=None, parent_project=None,
                        prerequisite_project=None):
    _require_project_manager_staff()
    if not client_phone and not client_email:
        frappe.throw(_("يلزم إدخال رقم هاتف أو بريد إلكتروني للعميل."))
    _validate_project_manager(project_manager)
    doc = frappe.get_doc({
        "doctype": "EGID Project",
        "project_title": project_title,
        "project_type": project_type,
        "client_name": client_name,
        "company_name": company_name,
        "client_phone": client_phone,
        "client_email": client_email,
        "parent_project": parent_project,
        "prerequisite_project": prerequisite_project,
        "project_summary": project_summary,
        "industrial_activity": industrial_activity,
        "governorate": governorate,
        "city": city,
        "industrial_zone": industrial_zone,
        "target_start_date": target_start_date,
        "target_completion_date": target_completion_date,
        "estimated_investment": frappe.utils.flt(estimated_investment),
        "currency": currency,
        "project_manager": project_manager,
    })
    doc.insert()
    return {"name": doc.name, "project_title": doc.project_title,
            "project_status": doc.project_status, "project_stage": doc.project_stage}


@frappe.whitelist(methods=["POST"])
def create_project_from_service_request(service_request, project_title, project_type,
                                        project_summary=None, project_manager=None):
    """Create one canonical project and link the originating service request."""
    _require_project_manager_staff()
    locked_request = frappe.db.sql(
        """SELECT project_reference FROM `tabEGID Service Request`
        WHERE name = %s FOR UPDATE""",
        service_request,
        as_dict=True,
    )
    if not locked_request:
        frappe.throw(_("طلب الخدمة غير موجود."))
    if locked_request[0].project_reference:
        frappe.throw(_("طلب الخدمة مرتبط بالفعل بمشروع: {0}").format(locked_request[0].project_reference))
    request = frappe.get_doc("EGID Service Request", service_request)
    _validate_project_manager(project_manager)
    if not request.contact_phone and not request.contact_email:
        frappe.throw(_("لا تتوفر بيانات تواصل كافية في طلب الخدمة."))
    doc = frappe.get_doc({
        "doctype": "EGID Project",
        "project_title": project_title,
        "project_type": project_type,
        "client_name": request.contact_name,
        "company_name": request.company_name,
        "client_phone": request.contact_phone,
        "client_email": request.contact_email,
        "client_user": request.requested_by,
        "project_summary": project_summary or request.request_details,
        "project_manager": project_manager,
        "references": [{
            "reference_type": "EGID Service Request",
            "reference_name": request.name,
            "relationship": "Originating Request",
        }],
    })
    # This internal conversion is guarded above by require_project_manager().
    # Keep the controlled service operation independent of Desk DocType grants;
    # validation hooks and the explicit EGID authorization gate still execute.
    doc.insert(ignore_permissions=True)
    request.project_reference = doc.name
    with preserve_workflow_flags("egid_service_request_project_link_action"):
        request.save(ignore_permissions=True)

    return {"name": doc.name, "service_request": request.name,
            "project_status": doc.project_status, "project_stage": doc.project_stage}


@frappe.whitelist(methods=["POST"])
def create_project_from_brokerage_deal(brokerage_deal, project_title, project_type,
                                       project_summary=None, project_manager=None):
    """Convert a completed industrial brokerage deal into a development project."""
    _require_project_manager_staff()
    _validate_project_manager(project_manager)
    locked_deal = frappe.db.sql(
        """SELECT name FROM `tabEGID Brokerage Deal`
        WHERE name = %s FOR UPDATE""",
        brokerage_deal,
    )
    if not locked_deal:
        frappe.throw(_("صفقة الوساطة غير موجودة."))
    existing_project_link = frappe.db.sql(
        """SELECT parent FROM `tabEGID Project Reference`
        WHERE parenttype = 'EGID Project'
          AND reference_type = 'EGID Brokerage Deal'
          AND reference_name = %s
        LIMIT 1 FOR UPDATE""",
        brokerage_deal,
    )
    if existing_project_link:
        frappe.throw(_("تم تحويل صفقة الوساطة هذه إلى مشروع من قبل."))
    deal = frappe.get_doc("EGID Brokerage Deal", brokerage_deal)
    if deal.status != "Completed":
        frappe.throw(_("لا يمكن إنشاء مشروع تنفيذي من صفقة وساطة قبل إتمامها."))
    from egid_core.deal_check import require_stands
    require_stands(deal)
    client = frappe.db.get_value(
        "User", deal.client, ["full_name", "email", "mobile_no"], as_dict=True
    ) or {}
    if not client.get("email") and not client.get("mobile_no"):
        frappe.throw(_("لا تتوفر بيانات تواصل للعميل في حسابه."))
    summary = project_summary or (
        "مشروع مرتبط بصفقة وساطة صناعية رقم {0}. قيمة الاتفاق: {1} {2}.".format(
            deal.deal_reference, deal.agreed_amount, deal.currency
        )
    )
    doc = frappe.get_doc({
        "doctype": "EGID Project",
        "project_title": project_title,
        "project_type": project_type,
        "client_name": client.get("full_name") or deal.client,
        "client_email": client.get("email"),
        "client_phone": client.get("mobile_no"),
        "client_user": deal.client,
        "project_summary": summary,
        "project_manager": project_manager,
        "references": [
            {"reference_type": "EGID Brokerage Deal", "reference_name": deal.name,
             "relationship": "Originating Deal"},
            {"reference_type": "EGID Brokerage Case", "reference_name": deal.brokerage_case,
             "relationship": "Supporting Record"},
            {"reference_type": "EGID Brokerage Mandate", "reference_name": deal.mandate,
             "relationship": "Supporting Record"},
            {"reference_type": "EGID Industrial Asset", "reference_name": deal.industrial_asset,
             "relationship": "Project Asset"},
        ],
    })
    # This internal conversion is guarded above by require_project_manager().
    # Keep the controlled service operation independent of Desk DocType grants;
    # validation hooks and the explicit EGID authorization gate still execute.
    doc.insert(ignore_permissions=True)
    return {"name": doc.name, "brokerage_deal": deal.name,
            "project_status": doc.project_status, "project_stage": doc.project_stage}


@frappe.whitelist(methods=["POST"])
def add_project_reference(project, reference_type, reference_name,
                          relationship="Supporting Record", reference_note=None):
    # Accept older display labels at the API boundary, but persist the real
    # Frappe DocType name because reference_name is a Dynamic Link.
    reference_type = REFERENCE_TYPE_ALIASES.get(reference_type, reference_type)
    doctype = REFERENCE_TYPES.get(reference_type)
    if not doctype:
        frappe.throw(_("نوع السجل المرتبط غير معتمد."))
    if not frappe.db.exists(doctype, reference_name):
        frappe.throw(_("السجل المراد ربطه غير موجود."))
    linked_record = frappe.get_doc(doctype, reference_name)
    linked_record.check_permission("read")
    doc = frappe.get_doc("EGID Project", project)
    _require_project_link_access(reference_type, doc)
    if doc.project_status in ("Cancelled", "Archived"):
        frappe.throw(_("لا يمكن إضافة روابط جديدة إلى مشروع ملغى أو مؤرشف."))
    if reference_type in ("EGID Service Request", "EGID License Compliance Record"):
        existing_project = frappe.db.get_value(doctype, reference_name, "project_reference")
        if existing_project and existing_project != doc.name:
            frappe.throw(_("السجل مرتبط بالفعل بمشروع آخر: {0}").format(existing_project))
    if any(row.reference_type == reference_type and row.reference_name == reference_name
           for row in doc.references):
        frappe.throw(_("السجل مرتبط بالمشروع بالفعل."))
    doc.append("references", {
        "reference_type": reference_type,
        "reference_name": reference_name,
        "relationship": relationship,
        "reference_note": reference_note,
    })
    with preserve_workflow_flags("egid_project_reference_action"):
        doc.save(ignore_permissions=True)

    # Keep legacy textual references synchronized while the domain cutover is staged.
    if reference_type in ("EGID Service Request", "EGID License Compliance Record"):
        linked_record.project_reference = doc.name
        if reference_type == "EGID Service Request":
            with preserve_workflow_flags("egid_service_request_project_link_action"):
                linked_record.save(ignore_permissions=True)
        else:
            linked_record.save(ignore_permissions=True)
    return {"project": doc.name, "reference_type": reference_type,
            "reference_name": reference_name}


@frappe.whitelist(methods=["POST"])
def transition_egid_project(project, project_status=None, project_stage=None, note=None, stop=None):
    if project_status == "Completed" or project_stage == "Closed":
        from egid_core.security import require_verification_officer
        require_verification_officer("project_delivery_approval")
    else:
        _require_project_manager_staff()
    doc = _get_project(project)
    if project_status:
        if project_status not in STATUS_TRANSITIONS.get(doc.project_status, set()):
            frappe.throw(_("الانتقال المطلوب لحالة المشروع غير مسموح به."))
        if project_status == "Completed" and not doc.actual_completion_date:
            frappe.throw(_("سجل تاريخ الإنجاز الفعلي قبل إكمال المشروع."))
        if project_status in ("Cancelled", "Archived") and not note:
            frappe.throw(_("يلزم توثيق سبب الإلغاء أو الأرشفة."))
        if doc.project_status == "On Hold":
            project_flow.close_stop(doc, note)
        if project_status == "On Hold":
            project_flow.open_stop(doc, stop)
        doc.project_status = project_status
        if project_status == "Completed":
            doc.project_stage = "Closed"
    if project_stage:
        if project_stage not in STAGE_ORDER:
            frappe.throw(_("مرحلة المشروع غير معتمدة."))
        current_index = STAGE_ORDER.index(doc.project_stage)
        next_index = STAGE_ORDER.index(project_stage)
        if next_index < current_index:
            frappe.throw(_("لا يسمح بالرجوع إلى مرحلة سابقة؛ سجل معالجة تصحيحية منفصلة."))
        if project_stage == "Closed" and doc.project_status != "Completed":
            frappe.throw(_("لا يمكن إغلاق مرحلة المشروع قبل اعتماد اكتماله."))
        doc.project_stage = project_stage
    if note:
        doc.last_status_note = note
    with preserve_workflow_flags("egid_project_workflow_action"):
        doc.save()

    return {"name": doc.name, "project_status": doc.project_status,
            "project_stage": doc.project_stage}


@frappe.whitelist(methods=["POST"])
def assign_project_domain_owner(project, domain, user):
    """Assign the project-scoped brokerage or finance officer."""
    _require_project_manager_staff()
    assignments = {
        "Brokerage": ("EGID Brokerage Officer", "brokerage_officer"),
        "Finance": ("EGID Finance Officer", "finance_officer"),
    }
    if domain not in assignments:
        frappe.throw(_("مجال الإسناد غير معتمد."))
    role, fieldname = assignments[domain]
    if not frappe.db.exists("User", user) or not frappe.db.get_value("User", user, "enabled"):
        frappe.throw(_("المستخدم المحدد غير موجود أو حسابه غير نشط."))
    from egid_core.security import as_they_are
    with as_they_are():
        held = set(frappe.get_roles(user))
    if role not in held:
        frappe.throw(_("المستخدم لا يحمل الدور المطلوب لهذا الإسناد."))
    doc = _get_project(project)
    setattr(doc, fieldname, user)
    with preserve_workflow_flags("egid_project_domain_owner_action"):
        doc.save()

    return {"project": doc.name, "domain": domain, "assigned_user": user}


@frappe.whitelist(methods=["POST"])
def add_egid_project_comment(project, content):
    """Add an internal note to the native Frappe project activity timeline."""
    _require_project_staff()
    message = (content or "").strip()
    if not message:
        frappe.throw(_("لا يمكن إضافة تعليق فارغ."))
    if len(message) > 5000:
        frappe.throw(_("يتجاوز التعليق الحد المسموح به وهو 5000 حرف."))
    doc = _get_project(project)
    comment = frappe.get_doc({
        "doctype": "Comment",
        "comment_type": "Comment",
        "reference_doctype": "EGID Project",
        "reference_name": doc.name,
        "content": frappe.utils.escape_html(message),
    })
    comment.insert(ignore_permissions=True)
    return {"project": doc.name, "comment": comment.name,
            "created_by": comment.owner, "created_on": str(comment.creation)}


@frappe.whitelist(methods=["POST"])
def assign_egid_project_manager(project, project_manager):
    _require_project_manager_staff()
    _validate_project_manager(project_manager)
    doc = _get_project(project)
    doc.project_manager = project_manager
    with preserve_workflow_flags("egid_project_manager_assignment_action"):
        doc.save()

    return {"name": doc.name, "project_manager": doc.project_manager}


@frappe.whitelist(methods=["POST"])
def change_project_client(project, client_user, reason):
    """The owner hands a running project, with its sub-projects, to another client account. The old account stops seeing it at once."""
    from egid_core.governance import refuse_old_page
    from egid_core.security import require_owner_approver

    require_owner_approver("project_client_change")
    reason = str(reason or "").strip()[:500]
    if not reason:
        frappe.throw(_("A reason is required."))
    if not frappe.db.get_value("User", client_user, "enabled") or "EGID Client" not in frappe.get_roles(client_user):
        frappe.throw(_("Choose an enabled client account."))
    names, changed = [project], []
    while names:
        doc = frappe.get_doc("EGID Project", names.pop(), for_update=True)
        if not changed:
            refuse_old_page(doc)
        doc.client_user, doc.last_status_note = client_user, reason
        with preserve_workflow_flags("egid_project_client_action"):
            doc.save(ignore_permissions=True)
        changed.append(doc.name)
        names += frappe.get_all("EGID Project", {"parent_project": doc.name}, pluck="name", limit=0)
    return {"project": project, "client_user": client_user, "changed": changed}


MILESTONE_ROLES = {
    "System Manager", "EGID Project Manager", "EGID Verification Officer",
    "EGID Brokerage Officer", "EGID Finance Officer",
}
MILESTONE_TRANSITIONS = {
    "Not Started": {"In Progress", "Deferred"},
    "In Progress": {"Blocked", "Completed", "Deferred"},
    "Blocked": {"In Progress", "Deferred"},
    "Deferred": {"Not Started", "In Progress"},
    "Completed": set(),
}


def _validate_milestone_assignee(user):
    from egid_core.security import validate_project_assignee

    return validate_project_assignee(
        user, MILESTONE_ROLES, "project_milestone_assignment"
    )


def _validate_milestone_transition(current_status, next_status):
    if next_status not in MILESTONE_TRANSITIONS.get(current_status, set()):
        frappe.throw(_("انتقال حالة المعلم غير مسموح به."))


def _validate_project_responsibility_transition(current_status, next_status):
    if next_status not in RESPONSIBILITY_TRANSITIONS.get(current_status, set()):
        frappe.throw(_("انتقال حالة بند المسؤولية غير مسموح به."))



@frappe.whitelist(methods=["POST"])
def update_egid_project_responsibility(project, responsibility, status):
    """Update responsibility execution status; independent verification closes the item."""
    if status == "Completed":
        from egid_core.security import require_verification_officer
        require_verification_officer("project_responsibility_completion")
    else:
        _require_project_manager_staff()

    doc = _get_project(project)
    if doc.project_status in ("Cancelled", "Completed", "Archived"):
        frappe.throw(_("لا يمكن تعديل مسؤوليات مشروع ملغى أو مكتمل أو مؤرشف."))
    row = next((item for item in doc.responsibilities if item.name == responsibility), None)
    if not row:
        frappe.throw(_("بند المسؤولية غير موجود ضمن هذا المشروع."))
    _validate_project_responsibility_transition(row.status, status)
    if row.responsibility == "Deferred / Not Required" and status not in ("Not Started", "Deferred"):
        frappe.throw(_("البند المؤجل أو غير المطلوب لا يمكن تسجيله قيد التنفيذ أو مكتملاً."))

    row.status = status
    if status == "Completed":
        row.completed_on = frappe.utils.getdate()
        row.completed_by = frappe.session.user
    else:
        row.completed_on = None
        row.completed_by = None

    with preserve_workflow_flags("egid_project_responsibility_action"):
        doc.save()

    return {
        "project": doc.name,
        "responsibility": row.name,
        "status": row.status,
        "completed_on": row.completed_on,
        "completed_by": row.completed_by,
    }


@frappe.whitelist(methods=["POST"])
def add_egid_project_milestone(project, milestone_title, lifecycle_stage,
                               target_date=None, responsible_user=None,
                               milestone_note=None, depends_on=None):
    """Add an accountable milestone to an active EGID project."""
    _require_project_manager_staff()
    title = (milestone_title or "").strip()
    if not title or len(title) > 140:
        frappe.throw(_("اسم المعلم مطلوب وبحد أقصى 140 حرفاً."))
    if lifecycle_stage not in STAGE_ORDER:
        frappe.throw(_("مرحلة المعلم غير معتمدة."))
    doc = _get_project(project)
    if doc.project_status in ("Cancelled", "Completed", "Archived"):
        frappe.throw(_("لا يمكن إضافة معالم إلى مشروع ملغى أو مكتمل أو مؤرشف."))
    if STAGE_ORDER.index(lifecycle_stage) < STAGE_ORDER.index(doc.project_stage):
        frappe.throw(_("لا يمكن إضافة معلم إلى مرحلة سابقة للمشروع."))
    if lifecycle_stage == "Closed":
        frappe.throw(_("مرحلة الإغلاق لا تقبل معالم تشغيلية جديدة."))
    _validate_milestone_assignee(responsible_user)
    if any(
        row.milestone_title.strip().casefold() == title.casefold()
        and row.lifecycle_stage == lifecycle_stage
        for row in doc.milestones
    ):
        frappe.throw(_("يوجد معلم بالاسم والمرحلة نفسيهما في هذا المشروع."))
    row = doc.append("milestones", {
        "milestone_title": title,
        "lifecycle_stage": lifecycle_stage,
        "target_date": target_date,
        "responsible_user": responsible_user,
        "milestone_note": milestone_note,
        "depends_on": depends_on,
        "status": "Not Started",
    })
    doc.save()
    return {
        "project": doc.name, "milestone": row.name,
        "status": row.status, "lifecycle_stage": row.lifecycle_stage,
    }


@frappe.whitelist(methods=["POST"])
def apply_egid_project_path(project):
    """Add the steps of this project type, each waiting for the step before it."""
    _require_project_manager_staff()
    doc = _get_project(project)
    if doc.project_status in project_flow.FINISHED:
        frappe.throw(_("A finished project cannot receive a path."))
    steps = PATHS.get(doc.project_type)
    if not steps:
        frappe.throw(_("This project type has no ready path. Add its steps manually."))
    if doc.milestones:
        frappe.throw(_("This project already has steps."))
    current = STAGE_ORDER.index(doc.project_stage)
    steps = [step for step in steps if STAGE_ORDER.index(step[2]) >= current]
    for number, (title_ar, title_en, stage) in enumerate(steps, 1):
        doc.append("milestones", {
            "step_code": f"S{number:02d}", "milestone_title": title_ar, "title_en": title_en,
            "lifecycle_stage": stage, "status": "Not Started",
            "depends_on": f"S{number - 1:02d}" if number > 1 else None,
        })
    doc.save()
    return {"project": doc.name, "steps": len(steps)}


@frappe.whitelist(methods=["POST"])
def update_egid_project_milestone(project, milestone, status=None,
                                  target_date=None, responsible_user=None,
                                  milestone_note=None, stop=None, depends_on=None, delay_reason=None):
    """Update an existing milestone; only an independent verifier may complete it."""
    if status == "Completed":
        from egid_core.security import require_verification_officer
        require_verification_officer("project_milestone_completion")
    else:
        _require_project_manager_staff()
    doc = _get_project(project)
    if doc.project_status in ("Cancelled", "Completed", "Archived"):
        frappe.throw(_("لا يمكن تعديل معالم مشروع ملغى أو مكتمل أو مؤرشف."))
    row = next((item for item in doc.milestones if item.name == milestone), None)
    if not row:
        frappe.throw(_("المعلم غير موجود ضمن هذا المشروع."))
    if status:
        _validate_milestone_transition(row.status, status)
        if row.status == "Blocked":
            project_flow.close_stop(doc, milestone_note, row.step_code)
        if status == "Blocked":
            project_flow.open_stop(doc, stop, row.step_code)
        row.status = status
        if status == "In Progress" and not row.started_on:
            row.started_on = frappe.utils.getdate()
        if status == "Completed":
            row.completed_on = frappe.utils.getdate()
            row.completed_by = frappe.session.user
        else:
            row.completed_on = None
            row.completed_by = None
    if target_date is not None:
        row.target_date = target_date
    if str(delay_reason or "").strip():
        row.delay_reason = str(delay_reason).strip()
    if responsible_user is not None:
        _validate_milestone_assignee(responsible_user)
        row.responsible_user = responsible_user
    if depends_on is not None:
        _require_project_manager_staff()
        if not str(milestone_note or "").strip():
            frappe.throw(_("Record the reason for changing the step dependencies."))
        row.depends_on = depends_on
    if milestone_note is not None:
        row.milestone_note = milestone_note
    with preserve_workflow_flags("egid_project_milestone_action"):
        doc.save()

    return {
        "project": doc.name, "milestone": row.name,
        "status": row.status, "completed_on": row.completed_on,
        "completed_by": row.completed_by,
    }
