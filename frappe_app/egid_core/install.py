import json
from pathlib import Path

import click
import frappe
from frappe import _

from egid_core.session_permits import ensure_table
from egid_core.workflow_flags import preserve_workflow_flags


EGID_ROLES = {
    "EGID Client": False,
    "EGID Verification Officer": True,
    "EGID Brokerage Officer": True,
    "EGID Finance Officer": True,
    "EGID Owner": True,
    "EGID Project Manager": True,
    "EGID Consultant": True,
    "EGID Expert": False,
    "EGID Company": False,
    "EGID Read Only Auditor": True,
    "EGID AI Operations Manager": True,
    "EGID AI Agent Supervisor": True,
}


def ensure_roles():
    """Idempotently provision EGID roles and enforce their intended Desk access."""
    for role_name, desk_access in EGID_ROLES.items():
        if not frappe.db.exists("Role", role_name):
            frappe.get_doc({
                "doctype": "Role",
                "role_name": role_name,
                "desk_access": desk_access,
            }).insert(ignore_permissions=True)
        else:
            frappe.db.set_value("Role", role_name, "desk_access", desk_access, update_modified=False)



def seed_service_catalog_drafts():
    """Idempotently import the reviewed content baseline as unpublished drafts.

    Existing records are never overwritten: editorial changes, review decisions,
    availability and publication state remain under EGID human control.
    """
    doctype = "EGID Service Catalog Item"
    if not frappe.db.exists("DocType", doctype):
        return 0

    seed_path = Path(__file__).resolve().parent / "egid_services" / "service_catalog_seed_ar.json"
    if not seed_path.is_file():
        frappe.throw(_("EGID Arabic service catalog seed file is missing."))

    payload = json.loads(seed_path.read_text(encoding="utf-8"))
    services = payload.get("services")
    if not isinstance(services, list):
        frappe.throw(_("EGID Arabic service catalog seed has an invalid services list."))

    inserted = 0
    for item in services:
        code = str(item.get("service_code") or "").strip()
        if not code:
            frappe.throw(_("EGID service catalog seed contains an item without service_code."))
        if frappe.db.exists(doctype, code):
            existing_doc = frappe.get_doc(doctype, code)
            seo_fields = (
                "slug_en", "seo_title_ar", "seo_title_en",
                "meta_description_ar", "meta_description_en",
            )
            backfilled = []
            if existing_doc.publication_status == "Draft":
                for fieldname in seo_fields:
                    if not existing_doc.get(fieldname) and item.get(fieldname):
                        existing_doc.set(fieldname, item[fieldname])
                        backfilled.append(fieldname)
            if backfilled:
                with preserve_workflow_flags("egid_service_catalog_seed_action"):
                    existing_doc.save(ignore_permissions=True)

            continue

        technical_required = 1 if item.get("technical_review_required") else 0
        legal_required = 1 if item.get("legal_review_required") else 0
        external_allowed = 1 if item.get("external_provider_allowed") else 0
        doc = frappe.get_doc({
            "doctype": doctype,
            "service_code": code,
            "title_ar": item.get("title_ar") or code,
            "title_en": item.get("title_en") or "",
            "category_ar": item.get("category_ar") or "خدمات EGID",
            "category_en": item.get("category_en") or "",
            "description_ar": item.get("description_ar") or "",
            "description_en": item.get("description_en") or "",
            "deliverables_ar": item.get("deliverables_ar") or "",
            "deliverables_en": item.get("deliverables_en") or "",
            "limitations_ar": item.get("limitations_ar") or "تخضع الخدمة للمراجعة وتأكيد النطاق قبل التنفيذ.",
            "limitations_en": item.get("limitations_en") or "",
            "availability_status": "قيد الإعداد",
            "external_provider_allowed": external_allowed,
            "written_agreement_required": 1 if external_allowed else 0,
            "requires_technical_review": technical_required,
            "requires_legal_review": legal_required,
            "technical_review_status": "Pending" if technical_required else "Not Required",
            "legal_review_status": "Pending" if legal_required else "Not Required",
            "publication_status": "Draft",
            "indexing_status": "Noindex",
            "slug_ar": item.get("slug_ar") or "",
            "slug_en": item.get("slug_en") or "",
            "seo_title_ar": item.get("seo_title_ar") or "",
            "seo_title_en": item.get("seo_title_en") or "",
            "meta_description_ar": item.get("meta_description_ar") or "",
            "meta_description_en": item.get("meta_description_en") or "",
            "canonical_path": item.get("canonical_path") or "",
            "schema_type": "Service",
        })
        # Migration-only seed operation; the DocType controller accepts this
        # scoped flag only for Frappe's Administrator migration actor.
        with preserve_workflow_flags("egid_service_catalog_seed_action"):
            doc.insert(ignore_permissions=True)

        inserted += 1

    return inserted



ERP_FINANCE_DOCTYPES = {
    "Sales Invoice", "Purchase Invoice", "Payment Entry", "Journal Entry",
    "GL Entry", "Bank Transaction", "Payment Request", "Expense Claim",
    "Sales Order", "Purchase Order", "Quotation", "Supplier Quotation",
    "Payment Ledger Entry", "Advance Payment Ledger Entry", "Report",
}
ERP_READ_ONLY_LEDGER_DOCTYPES = {
    "GL Entry", "Payment Ledger Entry", "Advance Payment Ledger Entry", "Report",
}


def ensure_erpnext_finance_doc_permissions():
    """Provision explicit Owner-read / Finance-operational Custom DocPerms idempotently."""
    for doctype in sorted(ERP_FINANCE_DOCTYPES):
        if not frappe.db.exists("DocType", doctype):
            continue

        frappe.permissions.setup_custom_perms(doctype)
        # The server alone writes payment entries, from an approved EGID Supplier Payment.
        finance_can_operate = doctype not in ERP_READ_ONLY_LEDGER_DOCTYPES | {"Payment Entry"}
        permission_rows = {
            "EGID Owner": {
                "read": 1, "write": 0, "create": 0, "delete": 0,
                "submit": 0, "cancel": 0, "amend": 0,
                "report": 1, "export": 0, "import": 0,
                "print": 1, "email": 0, "share": 0,
            },
            "EGID Finance Officer": {
                "read": 1, "write": 1 if finance_can_operate else 0,
                "create": 1 if finance_can_operate else 0, "delete": 0,
                "submit": 1 if finance_can_operate else 0,
                "cancel": 1 if finance_can_operate else 0,
                "amend": 1 if finance_can_operate else 0,
                "report": 1, "export": 1, "import": 0,
                "print": 1, "email": 1, "share": 0,
            },
        }
        permlevels = {0}
        permlevels.update(
            int(field.permlevel or 0)
            for field in frappe.get_meta(doctype).fields
            if getattr(field, "permlevel", None) is not None
        )
        for permlevel in sorted(permlevels):
            for role, permissions in permission_rows.items():
                existing = frappe.get_all(
                    "Custom DocPerm",
                    filters={
                        "parent": doctype, "role": role,
                        "permlevel": permlevel, "if_owner": 0,
                    },
                    pluck="name",
                    limit=1,
                )
                values = {
                    # Custom DocPerm is a standalone DocType in Frappe v16.
                    # Its schema has "parent" but no child-table parenttype/parentfield columns.
                    "parent": doctype,
                    "role": role,
                    "permlevel": permlevel,
                    "if_owner": 0,
                    **permissions,
                }
                if existing:
                    frappe.db.set_value("Custom DocPerm", existing[0], values, update_modified=False)
                else:
                    frappe.get_doc({"doctype": "Custom DocPerm", **values}).insert(ignore_permissions=True)
        frappe.clear_cache(doctype=doctype)


def ensure_store_master_permissions():
    """Let store staff link ERPNext items and suppliers without wider purchasing access."""
    store = {
        "EGID Project Manager": {"select": 1, "read": 1, "create": 1},
        "EGID Verification Officer": {"select": 1, "read": 1},
    }
    finance = {"EGID Finance Officer": {"select": 1, "read": 1}}
    for doctype, grants in {
        "Item": store, "Supplier": {**store, **finance}, "Customer": finance,
        "Bank": {"EGID Finance Officer": {"select": 1, "read": 1, "create": 1}},
        "Bank Account": {"EGID Finance Officer": {"select": 1}},  # to choose which of our accounts pays
        # Names only: enough to say that a CRM deal and a brokerage deal are the same sale.
        "CRM Deal": {"EGID Brokerage Officer": {"select": 1}},
    }.items():
        frappe.permissions.setup_custom_perms(doctype)
        for role, permissions in grants.items():
            key = {"parent": doctype, "role": role, "permlevel": 0, "if_owner": 0}
            if not frappe.db.exists("Custom DocPerm", key):
                frappe.get_doc({"doctype": "Custom DocPerm", **key, **permissions}).insert(ignore_permissions=True)
        frappe.clear_cache(doctype=doctype)


def ensure_configured_owner_roles():
    """Keep the configured business Owner separate from the Frappe System Manager."""
    owner_user = frappe.conf.get("egid_owner_user")
    if not owner_user:
        return False
    if not frappe.db.exists("User", owner_user):
        frappe.throw("Configured EGID owner user does not exist: {0}".format(owner_user))
    from egid_core.owner_identity import owner

    if owner() not in (None, owner_user):
        print("egid_owner_user names another account than the owner of this site. Its role is not given. See docs/security/OWNER_RECOVERY.md")
        return False
    user_doc = frappe.get_doc("User", owner_user)
    # Earlier EGID bootstrap versions granted System Manager to the business Owner.
    # Remove that direct grant; never remove roles inherited from a Role Profile silently.
    if "System Manager" in {row.role for row in user_doc.roles}:
        user_doc.remove_roles("System Manager")
    user_doc = frappe.get_doc("User", owner_user)
    user_doc.add_roles("EGID Owner")
    frappe.clear_cache(user=owner_user)
    effective_roles = set(frappe.get_roles(owner_user))
    conflicts = effective_roles.intersection({
        "System Manager", "EGID Finance Officer", "EGID Project Manager",
        "EGID Verification Officer", "EGID Brokerage Officer", "EGID Read Only Auditor",
    })
    if conflicts:
        frappe.throw(
            "Configured EGID Owner account has conflicting roles: {0}. "
            "Remove them from direct assignments or Role Profiles before migration."
            .format(", ".join(sorted(conflicts)))
        )
    return True

def ensure_cairo_time():
    """Frappe falls back to India time. Appointments and the log need Cairo time; a zone someone chose is kept."""
    settings = frappe.get_single("System Settings")
    if settings.time_zone in (None, "", "Asia/Kolkata"):
        settings.time_zone = "Africa/Cairo"
        settings.flags.ignore_mandatory = True
        settings.save(ignore_permissions=True)


def ensure_phone_sign_in():
    """Turned on once. Later choices in System Settings are kept."""
    if frappe.db.get_default("egid_phone_sign_in_set"):
        return
    settings = frappe.get_single("System Settings")
    settings.allow_login_using_mobile_number = 1
    settings.flags.ignore_mandatory = True
    settings.save(ignore_permissions=True)
    frappe.db.set_default("egid_phone_sign_in_set", "1")


def ensure_egyptian_currency():
    """New records start in Egyptian pounds. Runs once, and never changes the currency of a registered company."""
    if frappe.db.get_default("egid_currency_set"):
        return
    if not frappe.db.exists("DocType", "Company") or not frappe.get_all("Company", limit=1):
        currency = frappe.get_doc("Currency", "EGP")
        if not currency.enabled:
            currency.enabled = 1
            currency.save(ignore_permissions=True)
        for doctype, field in (("Global Defaults", "default_currency"), ("System Settings", "currency"), ("FCRM Settings", "currency")):
            if frappe.db.exists("DocType", doctype) and frappe.get_meta(doctype).has_field(field):
                settings = frappe.get_single(doctype)
                settings.set(field, "EGP")
                settings.flags.ignore_mandatory = True
                settings.save(ignore_permissions=True)
        frappe.db.set_default("currency", "EGP")
    frappe.db.set_default("egid_currency_set", "1")


def before_install():
    ensure_roles()


def after_install():
    from egid_core.owner_identity import ensure_file

    ensure_table()
    ensure_roles()
    ensure_cairo_time()
    ensure_file()
    from egid_core.role_grants import begin, report, reseal
    report(begin(), reseal())


def warn_about_database_setting():
    """Steps of money stop on such a server. Better to hear it now."""
    from egid_core.database_setting import differs

    if wrong := differs():
        click.secho("EGID: steps of money will stop, the database is set up in another way: " + ", ".join(f"{name}={value}" for name, value in sorted(wrong.items())) + ". See docs/OPERATIONS_RUNBOOK.md", fg="red")
    return bool(wrong)


def after_migrate():
    """Restore EGID roles, seed missing unpublished service drafts and AST-18, then sync portal."""
    ensure_table()
    warn_about_database_setting()
    ensure_cairo_time()
    ensure_phone_sign_in()
    ensure_egyptian_currency()
    ensure_roles()
    ensure_configured_owner_roles()
    from egid_core.owner_identity import ensure_file, report_candidates
    ensure_file()
    report_candidates()
    from egid_core.role_grants import begin, report, reseal
    report(begin(), reseal())
    ensure_erpnext_finance_doc_permissions()
    ensure_store_master_permissions()
    from egid_core.deal_check import mark_old_once
    mark_old_once()
    seed_service_catalog_drafts()
    from egid_core.classification import seed_added_activities_once, seed_building_ratios_once, seed_licence_types_once, seed_once
    seed_once()
    seed_added_activities_once()
    seed_building_ratios_once()
    seed_licence_types_once()
    # Import lazily to avoid coupling app installation to API module initialization.
    from egid_core.api.v1.assets import ensure_plot18_reference_draft
    if frappe.db.exists("DocType", "EGID Industrial Asset"):
        ensure_plot18_reference_draft()
    from egid_core.site_content import seed_examples_once, seed_items_once
    seed_examples_once()
    seed_items_once()
    from egid_core.ai_team import seed_once as seed_ai_team_once
    seed_ai_team_once()
    from egid_core.control_center import ensure_sections, ensure_service_lines
    ensure_sections()
    ensure_service_lines()
    if frappe.db.exists("DocType", "Portal Settings"):
        frappe.get_single("Portal Settings").sync_menu()
