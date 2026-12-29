"""Row-level permission rules for EGID customer-owned records."""
import frappe


INQUIRY_STAFF_ROLES = {"System Manager", "EGID Owner", "EGID Brokerage Officer"}
REQUEST_STAFF_ROLES = {
    "System Manager", "EGID Owner", "EGID Project Manager", "EGID Brokerage Officer",
    "EGID Finance Officer",
}

COMMENT_CUSTOMER_ROLES = {"EGID Client", "EGID Expert"}
COMMENT_STAFF_ROLES = {
    "System Manager", "EGID Owner", "EGID Verification Officer", "EGID Brokerage Officer",
    "EGID Project Manager", "EGID Finance Officer", "EGID Read Only Auditor",
}
CUSTOMER_READABLE_DOCTYPES = {"EGID Asset Inquiry", "EGID Service Request"}


def _roles(user):
    if not user or user == "Guest":
        return set()
    return set(frappe.get_roles(user))


def _is_owner_finance_read_only(roles):
    """Allow a combined Owner/Finance identity to view finance records only.

    Approval and operational actions still use the strict separation-of-duties
    guards in security.py; this exception is limited to read access.
    """
    from egid_core.security import has_conflicted_egid_roles

    roles = set(roles or ())
    if not {"EGID Owner", "EGID Finance Officer"}.issubset(roles):
        return False
    # Removing Finance must leave a non-conflicted Owner-only identity. This
    # rejects any additional operational, reviewer, system, or customer role.
    return not has_conflicted_egid_roles(roles - {"EGID Finance Officer"})


def _owner_query(user, staff_roles):
    from egid_core.security import has_conflicted_egid_roles

    user = user or frappe.session.user
    if user == "Administrator":
        return None
    roles = _roles(user)
    if user in {"Guest", "Administrator"} or has_conflicted_egid_roles(roles):
        return "1=0"
    if roles.intersection(staff_roles):
        return None
    if "EGID Client" not in roles:
        return "1=0"
    return "requested_by = {0}".format(frappe.db.escape(user))


def asset_inquiry_query(user=None):
    """Restrict customer lists to owners; Project Managers receive read-only list access."""
    user = user or frappe.session.user
    roles = _roles(user)
    from egid_core.security import has_conflicted_egid_roles

    if user == "Administrator":
        return None
    if user == "Guest" or has_conflicted_egid_roles(roles):
        return "1=0"
    if "EGID Project Manager" in roles:
        # DocPerm grants this role read only; do not classify it as general inquiry staff.
        return None
    return _owner_query(user, INQUIRY_STAFF_ROLES)


def asset_inquiry_has_permission(doc, user=None, ptype=None):
    """Enforce owner scope for direct document reads as well as writes."""
    from egid_core.security import has_conflicted_egid_roles

    user = user or frappe.session.user
    roles = _roles(user)
    if user in {"Guest", "Administrator"} or has_conflicted_egid_roles(roles):
        return False
    if roles.intersection(INQUIRY_STAFF_ROLES):
        return True
    if "EGID Project Manager" in roles:
        return ptype == "read"
    if "EGID Client" not in roles:
        return False
    if ptype == "read":
        # A customer may read only a concrete document proven to be theirs.
        # Deny doctype-level/list permission so the generic role grant cannot
        # expose every inquiry before the owner-scoped document check runs.
        if doc is None:
            return False
        return doc.get("requested_by") == user
    return False


def staff_record_query(user=None):
    """Conversation and requirement records: staff with one clear role only."""
    from egid_core.security import _record_denial, has_conflicted_egid_roles

    user = user or frappe.session.user
    if user == "Administrator":
        return None
    roles = _roles(user)
    if not roles.intersection(COMMENT_STAFF_ROLES):
        return "1=0"
    if has_conflicted_egid_roles(roles):
        _record_denial("staff_record.list", user, roles, "conflicting_roles")
        return "1=0"
    return None


def staff_record_has_permission(doc, user=None, ptype=None):
    """Reading only; every change goes through an authorized action."""
    from egid_core.security import has_conflicted_egid_roles

    roles = _roles(user or frappe.session.user)
    return bool(ptype in (None, "read", "report", "select", "print") and roles.intersection(COMMENT_STAFF_ROLES)
                and not has_conflicted_egid_roles(roles))


def service_request_query(user=None):
    """Clients see their own requests; assigned experts see only their assigned requests."""
    from egid_core.security import _record_denial, has_conflicted_finance_roles

    user = user or frappe.session.user
    if user == "Administrator":
        return None
    roles = _roles(user)
    if user == "Guest":
        return "1=0"
    if has_conflicted_finance_roles(roles):
        _record_denial("service_request.list", user, roles, "system_manager_finance_combo_denied")
        return "1=0"
    if roles.intersection(REQUEST_STAFF_ROLES):
        return None
    escaped = frappe.db.escape(user)
    if "EGID Client" in roles:
        return "requested_by = {0}".format(escaped)
    if "EGID Expert" in roles:
        return "assigned_to = {0}".format(escaped)
    return "1=0"


def service_request_has_permission(doc, user=None, ptype=None):
    """Enforce customer ownership and deny System Manager + Finance dual-role access."""
    from egid_core.security import _record_denial, has_conflicted_finance_roles

    user = user or frappe.session.user
    roles = _roles(user)
    if user in {"Guest", "Administrator"}:
        return False
    if has_conflicted_finance_roles(roles):
        _record_denial("service_request." + str(ptype or "read"), user, roles,
                       "system_manager_finance_combo_denied")
        return False
    if roles.intersection(REQUEST_STAFF_ROLES):
        privileged_request_staff = {"System Manager", "EGID Project Manager", "EGID Brokerage Officer"}
        if "EGID Finance Officer" in roles and not roles.intersection(privileged_request_staff):
            if ptype == "read":
                # True lets Frappe continue to the DocPerm check; None is a denial.
                return True
            if ptype in ("write", "create", "delete", "submit", "cancel", "amend", "share"):
                return False
        # This hook only denies exceptional Finance writes; True defers to DocPerm.
        return True
    if ptype == "read" and doc is not None:
        if "EGID Client" in roles:
            return doc.get("requested_by") == user
        if "EGID Expert" in roles:
            return doc.get("assigned_to") == user
    return False

def egid_comment_has_permission(doc, ptype="read", user=None, debug=False):
    """Hide internal timeline comments from customer accounts on owner-readable records."""
    from egid_core.security import has_conflicted_egid_roles

    user = user or frappe.session.user
    if user == "Guest":
        return False
    # The EGID deny-only hook must not block Frappe Administrator's native
    # Comment permission path for records outside the customer timeline.
    if user == "Administrator":
        return True
    if has_conflicted_egid_roles(_roles(user)):
        return False
    if ptype != "read":
        # True means this deny-only hook has no objection; Frappe continues
        # evaluating its native Comment controller and document permissions.
        return True

    user = user or frappe.session.user
    roles = _roles(user)
    if (
        roles.intersection(COMMENT_CUSTOMER_ROLES)
        and not roles.intersection(COMMENT_STAFF_ROLES)
        and doc.get("reference_doctype") in CUSTOMER_READABLE_DOCTYPES
    ):
        return False

    # True is non-denial, not an access grant: Frappe continues to its native
    # Comment controller, which checks read access to the referenced document.
    return True


PROJECT_STAFF_ROLES = {
    "System Manager", "EGID Project Manager", "EGID Verification Officer",
    "EGID Read Only Auditor",
}


def egid_project_query(user=None):
    """Limit project lists and deny System Manager + Finance dual-role accounts."""
    from egid_core.security import _record_denial, has_conflicted_finance_roles

    user = user or frappe.session.user
    if user == "Administrator":
        return None
    roles = _roles(user)
    if user == "Guest":
        return "1=0"
    if has_conflicted_finance_roles(roles):
        _record_denial("project.list", user, roles, "system_manager_finance_combo_denied")
        return "1=0"
    if roles.intersection(PROJECT_STAFF_ROLES) or "EGID Owner" in roles:
        return None
    escaped_user = frappe.db.escape(user)
    conditions = []
    if "EGID Brokerage Officer" in roles:
        conditions.append("`tabEGID Project`.`brokerage_officer` = {0}".format(escaped_user))
    if "EGID Finance Officer" in roles:
        conditions.append("`tabEGID Project`.`finance_officer` = {0}".format(escaped_user))
    if not conditions:
        return "1=0"
    return "(" + " OR ".join(conditions) + ")"


def _has_separated_compliance_role(roles):
    """Only one of the dedicated project or verification roles may enter compliance."""
    from egid_core.security import UNCONFIRMED, UNCONFIRMED_AUDITOR, UNCONFIRMED_FINANCE

    roles = set(roles or ())
    dedicated = {"EGID Project Manager", "EGID Verification Officer"}
    return (
        UNCONFIRMED not in roles
        and len(roles.intersection(dedicated)) == 1
        and not roles.intersection({
            "System Manager", "EGID Owner", "EGID Finance Officer",
            "EGID Brokerage Officer", "EGID Read Only Auditor",
            UNCONFIRMED_FINANCE, UNCONFIRMED_AUDITOR,
        })
    )


def license_compliance_query(user=None):
    """Expose compliance rows only to one dedicated, non-conflicted role."""
    from egid_core.security import _record_denial

    user = user or frappe.session.user
    if user == "Administrator":
        return None
    roles = _roles(user)
    if user == "Guest" or not _has_separated_compliance_role(roles):
        _record_denial("license_compliance.list", user, roles,
                       "compliance_domain_role_missing_or_conflicted")
        return "1=0"
    return None


def license_compliance_has_permission(doc, user=None, ptype=None):
    """Defer authorized roles to DocType permissions; deny every other identity."""
    from egid_core.security import _record_denial

    user = user or frappe.session.user
    roles = _roles(user)
    if user in {"Guest", "Administrator"} or not _has_separated_compliance_role(roles):
        _record_denial("license_compliance." + str(ptype or "read"), user, roles,
                       "compliance_domain_role_missing_or_conflicted")
        return False
    # A controller hook is deny-only in Frappe v16: None is treated as
    # denial. True means this hook does not object; Frappe must still grant
    # the operation through the DocType's native DocPerm and field permlevels.
    return True


ERP_FINANCIAL_REPORT_DOCTYPES = {
    "Sales Invoice", "Purchase Invoice", "Payment Entry", "Journal Entry",
    "GL Entry", "Bank Transaction", "Payment Request", "Expense Claim",
    "Sales Order", "Purchase Order", "Quotation", "Supplier Quotation",
    "Payment Ledger Entry", "Advance Payment Ledger Entry",
}


def erpnext_financial_report_query(user=None):
    """Hide DocType-linked financial reports from non-finance and conflicted roles."""
    from egid_core.security import _record_denial, has_conflicted_finance_roles

    user = user or frappe.session.user
    if user == "Administrator":
        return None
    roles = _roles(user)
    if (
        user == "Guest"
        or (has_conflicted_finance_roles(roles) and not _is_owner_finance_read_only(roles))
        or not roles.intersection({"EGID Owner", "EGID Finance Officer"})
    ):
        _record_denial("erpnext_financial_report.list", user, roles,
                       "erpnext_financial_report_access_denied")
        escaped = ", ".join(frappe.db.escape(value) for value in sorted(ERP_FINANCIAL_REPORT_DOCTYPES))
        return (
            "ifnull(tabReport.ref_doctype, '') not in ({0}) "
            "and ifnull(tabReport.report_type, '') not in ('Query Report', 'Script Report')"
        ).format(escaped)
    return None


def erpnext_financial_report_has_permission(doc, user=None, ptype=None):
    """Apply the finance boundary to financial DocType reports and raw SQL reports."""
    from egid_core.security import _record_denial, has_conflicted_finance_roles

    if not doc:
        return True
    sensitive_report = (
        getattr(doc, "ref_doctype", None) in ERP_FINANCIAL_REPORT_DOCTYPES
        or getattr(doc, "report_type", None) in {"Query Report", "Script Report"}
    )
    if not sensitive_report:
        return True

    user = user or frappe.session.user
    roles = _roles(user)
    if (
        user in {"Guest", "Administrator"}
        or (has_conflicted_finance_roles(roles) and not _is_owner_finance_read_only(roles))
        or not roles.intersection({"EGID Owner", "EGID Finance Officer"})
    ):
        _record_denial("erpnext_financial_report." + str(ptype or "read"), user, roles,
                       "erpnext_financial_report_access_denied")
        return False
    if "EGID Owner" in roles:
        return ptype in ("read", "report")
    if "EGID Finance Officer" in roles:
        return ptype in ("read", "report", "export", "print")
    return False


def erpnext_financial_record_query(user=None):
    """Restrict ERPNext financial transaction lists to Owner and non-conflicted Finance."""
    from egid_core.security import _record_denial, has_conflicted_finance_roles

    user = user or frappe.session.user
    if user == "Administrator":
        return None
    roles = _roles(user)
    if (
        user == "Guest"
        or (has_conflicted_finance_roles(roles) and not _is_owner_finance_read_only(roles))
        or not roles.intersection({"EGID Owner", "EGID Finance Officer"})
    ):
        _record_denial("erpnext_financial_record.list", user, roles,
                       "erpnext_financial_access_denied")
        return "1=0"
    return None


def erpnext_financial_record_has_permission(doc, user=None, ptype=None):
    """Finance operates ERPNext transactions; Owner is read-only; other roles are denied."""
    from egid_core.security import _record_denial, has_conflicted_finance_roles

    user = user or frappe.session.user
    roles = _roles(user)
    if (
        user in {"Guest", "Administrator"}
        or (has_conflicted_finance_roles(roles) and not _is_owner_finance_read_only(roles))
        or not roles.intersection({"EGID Owner", "EGID Finance Officer"})
    ):
        _record_denial("erpnext_financial_record." + str(ptype or "read"), user, roles,
                       "erpnext_financial_access_denied")
        return False

    if "EGID Owner" in roles:
        return ptype in ("read", "report", "export", "print")

    doctype = getattr(doc, "doctype", None) if doc else None
    form_dict = getattr(frappe.local, "form_dict", None)
    if not doctype and form_dict:
        doctype = form_dict.get("doctype")
    read_only_ledgers = {"GL Entry", "Payment Ledger Entry", "Advance Payment Ledger Entry"}
    if doctype in read_only_ledgers:
        return ptype in ("read", "report", "export", "print")
    if "EGID Finance Officer" in roles:
        return ptype in (
            "read", "report", "export", "print", "email",
            "write", "create", "submit", "cancel", "amend",
        )
    return False


def egid_finance_record_has_permission(doc, user=None, ptype=None):
    """Only Owner (read-only) or a dedicated Finance Officer may access financial records."""
    from egid_core.security import _record_denial, has_conflicted_finance_roles

    user = user or frappe.session.user
    roles = _roles(user)
    if user in {"Guest", "Administrator"} or (has_conflicted_finance_roles(roles) and not _is_owner_finance_read_only(roles)) or "System Manager" in roles:
        _record_denial("financial_record." + str(ptype or "read"), user, roles,
                       "system_manager_or_superuser_finance_access_denied")
        return False
    if not roles.intersection({"EGID Owner", "EGID Finance Officer"}):
        _record_denial("financial_record." + str(ptype or "read"), user, roles,
                       "finance_role_missing")
        return False
    if ptype in ("read", "report", "export", "print", "email"):
        # True is non-denial; Frappe still enforces the matching DocPerm.
        return True
    if ptype in ("write", "create"):
        # Owner is permanently read-only, including accounts with a Finance role profile.
        if "EGID Owner" in roles or "EGID Finance Officer" not in roles:
            _record_denial("financial_record." + str(ptype), user, roles,
                           "owner_finance_write_conflict")
            return False
        # True is non-denial; Frappe still enforces DocPerm and the DocType controller.
        return True
    return False


def egid_project_has_permission(doc, user=None, ptype=None):
    """Grant assigned domain officers read-only access; deny System Manager + Finance."""
    from egid_core.security import _record_denial, has_conflicted_finance_roles

    user = user or frappe.session.user
    roles = _roles(user)
    if user in {"Guest", "Administrator"}:
        return False
    if has_conflicted_finance_roles(roles):
        _record_denial("project." + str(ptype or "read"), user, roles,
                       "system_manager_finance_combo_denied")
        return False
    if user == "Guest":
        return False
    if roles.intersection(PROJECT_STAFF_ROLES):
        # True is non-denial; role-specific DocPerm grants determine the operation.
        return True
    if "EGID Owner" in roles:
        # The business Owner is read-only; DocPerm still controls actual read access.
        return True if ptype == "read" else False
    if not roles.intersection({"EGID Brokerage Officer", "EGID Finance Officer"}):
        return False
    if ptype != "read":
        return False
    if doc is None:
        # The query-condition hook scopes list results to the user's assignments.
        return True
    return bool(
        ("EGID Brokerage Officer" in roles and doc.get("brokerage_officer") == user)
        or ("EGID Finance Officer" in roles and doc.get("finance_officer") == user)
    )


EXPERT_STAFF_ROLES = {"System Manager", "EGID Owner", "EGID Project Manager", "EGID Verification Officer"}


def expert_session_query(user=None):
    """Clients see their own sessions; experts see only sessions assigned to them."""
    from egid_core.security import has_conflicted_egid_roles

    user = user or frappe.session.user
    if user == "Administrator":
        return None
    roles = _roles(user)
    if user == "Guest" or has_conflicted_egid_roles(roles):
        return "1=0"
    if roles.intersection(EXPERT_STAFF_ROLES):
        return None
    escaped = frappe.db.escape(user)
    if "EGID Client" in roles:
        return "client_user = {0}".format(escaped)
    if "EGID Expert" in roles:
        return "expert_user = {0}".format(escaped)
    return "1=0"


def expert_session_has_permission(doc, user=None, ptype=None):
    from egid_core.security import has_conflicted_egid_roles

    user = user or frappe.session.user
    roles = _roles(user)
    if user in {"Guest", "Administrator"} or has_conflicted_egid_roles(roles):
        return False
    if roles.intersection(EXPERT_STAFF_ROLES):
        return True
    if doc is None:
        return True if ptype == "read" and roles.intersection({"EGID Client", "EGID Expert"}) else False
    if "EGID Client" in roles:
        return ptype == "read" and doc.get("client_user") == user
    if "EGID Expert" in roles:
        return doc.get("expert_user") == user and ptype in ("read", "write")
    return False


def expert_availability_query(user=None):
    """Experts see only their own availability; authorized staff see the roster."""
    from egid_core.security import has_conflicted_egid_roles

    user = user or frappe.session.user
    if user == "Administrator":
        return None
    roles = _roles(user)
    if user == "Guest":
        return "1=0"
    if has_conflicted_egid_roles(roles):
        return "1=0"
    if roles.intersection(EXPERT_STAFF_ROLES):
        return None
    if "EGID Expert" in roles:
        return "expert_user = {0}".format(frappe.db.escape(user))
    return "1=0"


def expert_availability_has_permission(doc, user=None, ptype=None):
    from egid_core.security import has_conflicted_egid_roles

    user = user or frappe.session.user
    roles = _roles(user)
    if user in {"Guest", "Administrator"}:
        return False
    if has_conflicted_egid_roles(roles):
        return False
    if roles.intersection(EXPERT_STAFF_ROLES):
        return True
    if "EGID Expert" in roles:
        if doc is None:
            return True if ptype == "read" else False
        return doc.get("expert_user") == user and ptype in ("read", "write")
    return False


EXPERT_DIRECTORY_ROLES = {"EGID Owner", "EGID Project Manager"}


def user_directory_query(user=None):
    """Limit which accounts a Desk user can list or pick.

    Colleagues stay visible for assignment. Customer and expert accounts are
    listed only for the roles whose forms link to them; account administration
    belongs to System Manager.
    """
    from egid_core.security import has_conflicted_egid_roles

    user = user or frappe.session.user
    if user == "Administrator":
        return None
    if user == "Guest":
        return "1=0"
    roles = _roles(user)
    if "System Manager" in roles:
        return None

    conditions = [
        "`tabUser`.`user_type` = 'System User'",
        "`tabUser`.`name` = {0}".format(frappe.db.escape(user)),
    ]
    if not has_conflicted_egid_roles(roles):
        if "EGID Verification Officer" in roles:
            # Onboarding approval links an existing portal account.
            conditions.append("`tabUser`.`user_type` = 'Website User'")
        if roles.intersection(EXPERT_DIRECTORY_ROLES):
            conditions.append(
                "`tabUser`.`name` in (select `parent` from `tabHas Role`"
                " where `parenttype` = 'User' and `role` = 'EGID Expert')"
            )
        if "EGID Brokerage Officer" in roles:
            # A brokerage case must match the owner of its source inquiry.
            conditions.append(
                "`tabUser`.`name` in (select `requested_by` from `tabEGID Asset Inquiry`"
                " where `requested_by` is not null)"
            )
    return "(" + " or ".join(conditions) + ")"


def can_open_desk_app():
    """Show the EGID tile on the Desk home page to EGID staff only."""
    from egid_core.security import INTERNAL_ACTOR_ROLES
    return bool(INTERNAL_ACTOR_ROLES.intersection(frappe.get_roles()))
