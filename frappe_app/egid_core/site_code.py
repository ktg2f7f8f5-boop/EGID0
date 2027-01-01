"""No code is written on the running site, and nobody changes what a page of money shows.

A script in a form runs in the browser of whoever opens it, with that person's session and confirmed account. A setting can write into a record in the middle of somebody else's step.
Either way one administrator would approve in the owner's name. So code comes with a reviewed version of the application, and the running site refuses it from everybody.
Whoever holds the server can still do it there: bench migrate, bench console, or `egid_allow_site_code` in the server's own settings.
"""
import html
import json
import re

import frappe
from frappe import _
from frappe.utils import cint

from egid_core.security import recorded

RUNS = {"js", "javascript", "python"}  # the language of a Code field
# Code that its field does not call code. The rest is found by the kind of field, also in later versions of Frappe.
ALSO_RUNS = {
    ("DocType Layout", "client_script"), ("Navbar Item", "action"), ("Webhook", "request_url"), ("Website Script", "javascript"), ("Web Form", "client_script"), ("Web Page", "javascript"),
    ("Website Theme", "js"), ("Server Script", "script"), ("Report", "query"), ("Form Tour Step", "next_step_condition"),
    # Templates are programs too: what they put together cannot be read beforehand.
    ("Print Format", "html"), ("Print Format", "raw_commands"), ("Print Format Field Template", "template"), ("Web Template", "template"), ("Address Template", "template"),
}
FILTERS = {("Number Card", "dynamic_filters_json"), ("Dashboard Chart", "dynamic_filters_json"), ("Workspace Shortcut", "stats_filter"), ("Workspace Quick List", "quick_list_filter")}
# A template that asks the site for more than the words of its record. A job draws it with every right.
ASKS = re.compile(r"\{[{%](?:(?![%}]\}).)*\bfrappe\b(?!\.(utils|format|format_value|format_date|bold)\b)", re.S)
SPOKEN = {"Communication", "Comment", "Error Log", "Email Queue", "Version", "Deleted Document", "API Request Log", "Webhook Request Log"}  # these keep what somebody said, and are not drawn as templates
KNOWN_FILTER = re.compile(r"frappe\.defaults\.get_(user_default|global_default|default)\((['\"])[\w ]+\2\)")
# Records that everybody's pages are made of. Their texts are read for hidden code.
PAGE_MODULES = {"Website", "Printing", "Custom", "Studio"}
PAGES = {"Workspace", "Number Card", "Dashboard Chart", "Custom HTML Block", "Form Tour", "Onboarding Step", "Module Onboarding", "Custom Icon", "Translation", "Navbar Settings", "DocType", "Report",
         "Email Template", "Address Template", "Terms and Conditions", "Desktop Icon", "Workspace Sidebar"}
NOT_PAGES = {"Web Page View", "Discussion Reply", "Discussion Topic", "Personal Data Deletion Request", "Personal Data Download Request"}
TEXTS = {"Code", "HTML Editor", "Markdown Editor", "Text Editor", "Text", "Long Text", "Small Text", "Data", "JSON"}
ACTIVE = re.compile(r"<\s*/?\s*(script|object|embed|base)\b|<[^>]*[\s\"'/]on[a-z]{3,}\s*=|srcdoc\s*=|<\s*meta[^>]*http-equiv", re.I | re.S)
SCHEME = re.compile(r"(javascript|vbscript|data:text/html)[:;,]", re.I)
SIMPLE = re.compile(r"\{\{\s*(doc\.\w+|doc\.get_formatted\((['\"])\w+\2\)|_\((doc\.\w+|(['\"])[^'\"<>{}]*\4)\))\s*\}\}")
MONEY_PAGES = {"Payment Entry", "Journal Entry", "Payment Request", "Payment Order", "Bank Account", "User"}
WATCHED = {
    "System Settings": ("enable_two_factor_auth", "two_factor_method", "bypass_2fa_for_retricted_ip_users", "bypass_restrict_ip_check_if_2fa_enabled", "deny_multiple_sessions", "session_expiry", "enable_password_policy",
                        "minimum_password_score", "allow_consecutive_login_attempts", "allow_login_after_fail", "login_with_email_link", "allow_login_using_mobile_number", "allow_guests_to_upload_files", "enable_scheduler"),
    "Role": ("two_factor_auth",),
    # Other doors to the site, and the way that codes and links take to a person.
    "Social Login Key": ("enable_social_login", "base_url", "authorize_url", "access_token_url", "api_endpoint", "user_id_property"),
    "LDAP Settings": ("enabled", "ldap_server_url", "base_dn", "ldap_email_field"),
    "SMS Settings": ("sms_gateway_url", "message_parameter", "receiver_parameter"),
    "Email Account": ("email_id", "enable_incoming", "enable_outgoing", "default_outgoing", "smtp_server", "email_server"),
}
TELLS = {"Notification", "Assignment Rule", "Milestone Tracker"}  # these copy a record's text to other people, or act in the middle of a step


def _live():
    """A request or a queued job. Installing, updating and the server's own console are the way for a reviewed version."""
    flags = frappe.flags
    return bool(getattr(frappe.local, "request", None) or getattr(frappe.local, "job", None)) and not (
        flags.in_install or flags.in_migrate or flags.in_patch or flags.in_setup_wizard or frappe.conf.egid_allow_site_code)


def _ours(doctype):
    return bool(doctype) and str(frappe.db.get_value("DocType", doctype, "module", cache=True) or "").startswith("EGID")


def _no_code():
    frappe.throw(_("No code is written on the running site, and no automatic connection to the outside. Both come with a reviewed version of the application."), frappe.PermissionError)


def _no_other_page():
    frappe.throw(_("What a page of money shows, and what is written into it, changes only with a reviewed version of the application."), frappe.PermissionError)


def hidden_code(text):
    """Would a browser run something in this text? Read as it stands, with its entities solved, and with its simple placeholders taken out."""
    text = str(text or "")
    try:
        text += "\n" + json.dumps(json.loads(text), ensure_ascii=False).replace("\\", "")
    except ValueError:
        pass
    text += "\n" + html.unescape(html.unescape(text))
    text += "\n" + SIMPLE.sub("", text)
    return bool(ACTIVE.search(text) or SCHEME.search(re.sub(r"[\x00-\x20]", "", text)))


def _program(row, field, value):
    """Is this value code by the nature of its field?"""
    place = (row.doctype, field.fieldname)
    if place in FILTERS:
        try:
            given = json.loads(value)
        except ValueError:
            return True
        if place[1] != "dynamic_filters_json":
            return False
        values = given.values() if isinstance(given, dict) else [part[3] if isinstance(part, list) and len(part) > 3 else part for part in given or []]
        return any(not KNOWN_FILTER.fullmatch(str(one)) for one in values)
    return place in ALSO_RUNS or field.fieldtype == "Code" and str(field.options or "").strip().lower() in RUNS or str(value).lstrip().startswith("eval:") and (
        field.fieldname.endswith("depends_on") or row.doctype == "Property Setter")


@recorded
def site_code(doc, method=None):
    """validate, for every record: code, hidden code, and settings that reach into a payment."""
    if not _live() or _ours(doc.doctype):
        return
    before = doc.get_doc_before_save() if not doc.is_new() else None
    page = doc.doctype not in NOT_PAGES and (doc.doctype in PAGES or doc.meta.module in PAGE_MODULES)
    rows = [doc, *doc.get_all_children()]
    old = {(row.doctype, field.fieldname, str(row.get(field.fieldname))) for row in ([before, *before.get_all_children()] if before else ()) for field in row.meta.fields if row.get(field.fieldname)}
    for row in rows:
        for field in row.meta.fields:
            value = field.fieldtype in TEXTS and row.get(field.fieldname)
            if not value or (row.doctype, field.fieldname, str(value)) in old:
                continue
            if _program(row, field, value) or page and hidden_code(value) or doc.doctype not in SPOKEN | TALKS and ASKS.search(str(value)):
                _no_code()
            if page and field.fieldname in ("html", "format_data", "options") and ("{%" in str(value) or "{{" in SIMPLE.sub("", str(value))) and "<" in str(value):
                _no_code()
    _settings(doc)


TALKS = {"Flow Session", "Flow Session Message", "Flow Session Attachment", "Flow Run"}  # what an assistant writes while it works. The rest of the module says who it is, where it sends and in whose name


@recorded
def unchecked(doc, method=None):
    """before_validate, for every record. An import of a package saves without the checks of a record, so nothing that they protect comes in that way.

    ERPNext saves some of its own records without checks too, a supplier for example when offers are asked for. That is no import, and goes on."""
    if not doc.flags.ignore_validate or not _live():
        return
    from egid_core.refusals import MONEY

    if _ours(doc.doctype) or frappe.flags.in_import and doc.doctype in MONEY:
        _no_other_page()
    if frappe.flags.in_import:
        site_code(doc)


def _in_own_name(doc):
    """A scheduled report reads with the eyes of its user. This is asked before anything of it is read."""
    if _live() and doc.user != frappe.session.user:
        frappe.throw(_("An automatic report works only in the name of the person who writes it."), frappe.PermissionError)


in_own_name = recorded(_in_own_name)


def _settings(doc):
    _rights(doc)
    if doc.doctype == "Package Import":
        _no_code()
    if doc.doctype == "System Settings" and doc.disable_user_pass_login and doc.has_value_changed("disable_user_pass_login"):
        frappe.throw(_("Owners and finance decide only after signing in with their password, so it is not switched off here."), frappe.PermissionError)
    if doc.doctype in TELLS and (_ours(doc.document_type) or doc.document_type in MONEY_PAGES):
        _no_other_page()
    if doc.doctype == "Scheduled Job Type" and (doc.is_new() or doc.has_value_changed("method") or doc.has_value_changed("server_script") or str(doc.method).startswith("egid_core.")):
        frappe.throw(_("The scheduled jobs of the site change only with a reviewed version of the application."), frappe.PermissionError)
    if doc.meta.module == "Flow" and doc.doctype not in TALKS:
        _no_code()
    if doc.doctype == "Auto Email Report":
        _in_own_name(doc)
    amount_in_words = (doc.get("doc_type"), doc.get("field_name"), doc.get("property")) == ("Payment Entry", "in_words", "hidden")  # ERPNext's own switch in Global Defaults
    if doc.doctype == "Property Setter" and (_ours(doc.doc_type) or doc.doc_type in MONEY_PAGES) and not amount_in_words:
        _no_other_page()
    if doc.doctype == "Custom Field" and _ours(doc.dt) or doc.doctype in ("Workflow", "DocType Layout") and (_ours(doc.document_type) or doc.document_type in MONEY_PAGES):
        _no_other_page()
    if doc.doctype == "Automation Flow" and (_ours(doc.document_type) or doc.document_type in MONEY_PAGES or doc.run_as in ("Triggering User", "Document Owner") or doc.automation_user != frappe.session.user):
        frappe.throw(_("What a page of money shows, and what is written into it, changes only with a reviewed version of the application. An automation on other records works only in the name of the person who writes it."), frappe.PermissionError)


# -- who may do what ----------------------------------------------------------------------------------------------
def _governed(doctype):
    from egid_core.refusals import MONEY

    return _ours(doctype) or doctype in MONEY


def _no_other_rights():
    frappe.throw(_("Who may do what on the records of EGID and of money changes only with a reviewed version of the application. One line here can also take a right away from everybody else."), frappe.PermissionError)


def _rights(doc):
    if doc.doctype == "Custom DocPerm" and _governed(doc.parent):
        _no_other_rights()
    if doc.doctype == "Role" and str(doc.name).startswith("EGID ") and doc.disabled:
        _no_other_rights()
    if doc.doctype == "User Permission" and _staff_roles(frappe.get_roles(doc.user)):
        _no_limit()
    if doc.doctype == "User":  # the role goes, the limit is written, the role comes back
        before = doc.get_doc_before_save()
        new = _staff_roles(row.role for row in doc.roles) - _staff_roles(row.role for row in (before.roles if before else ()))
        if new and frappe.db.exists("User Permission", {"user": doc.name}):
            _no_limit()


def _staff_roles(roles):
    return {role for role in roles if role and role.startswith("EGID ") and role != "EGID Client"}


def _no_limit():
    """A limit to single records hides the others, and nobody notices what is missing."""
    frappe.throw(_("Staff of EGID are not limited to single records. Remove the User Permission of this account, or do not tick Create User Permission in the page of the employee."), frappe.PermissionError)


def limited():
    """Limits of staff from before this rule. They hide records until somebody removes them."""
    holders = set(frappe.get_all("User Permission", pluck="user", distinct=True, limit=0))
    return sorted(user for user in holders if user != "Administrator" and _staff_roles(frappe.get_roles(user)))


@recorded
def rights_kept(doc, method=None, *args):
    """on_trash and before_rename: a line of rights, or a role, does not disappear."""
    if _live() and (doc.doctype == "Custom DocPerm" and _governed(doc.parent) or doc.doctype == "Role" and (str(doc.name).startswith("EGID ") or method == "before_rename")):  # a role under another name takes its rights along
        _no_other_rights()


@frappe.whitelist()
def reset_rights(doctype: str):
    """In place of the button of Frappe, which goes back to the rights of ERPNext without asking any record."""
    from frappe.core.page.permission_manager.permission_manager import reset

    if _governed(doctype):
        from egid_core.refusals import record

        record("rights", "the rights of a governed record were to be reset", record_type=doctype)
        _no_other_rights()
    return reset(doctype)


def written_on_the_site():
    """What was written before this rule, for the owner's list: it still runs, and somebody has to read it."""
    found = [f"Client Script {name}" for name in frappe.get_all("Client Script", {"enabled": 1}, pluck="name")]
    found += [f"Webhook {name}" for name in frappe.get_all("Webhook", {"enabled": 1}, pluck="name")]
    found += [f"Server Script {name}" for name in frappe.get_all("Server Script", {"disabled": 0}, pluck="name")]
    found += [f"Custom HTML Block {row.name}" for row in frappe.get_all("Custom HTML Block", fields=["name", "script"]) if row.script]
    for doctype, live in (("Notification", {"enabled": 1}), ("Assignment Rule", {"disabled": 0}), ("Milestone Tracker", {"disabled": 0})):
        found += [f"{doctype} {row.name}" for row in frappe.get_all(doctype, live, ["name", "document_type"]) if _ours(row.document_type) or row.document_type in MONEY_PAGES]
    found += [f"Workflow {row.name}" for row in frappe.get_all("Workflow", {"is_active": 1}, ["name", "document_type"]) if _ours(row.document_type) or row.document_type in MONEY_PAGES]
    found += [f"Flow Trigger {name}" for name in frappe.get_all("Flow Trigger", {"enabled": 1}, pluck="name")] + [f"Flow Provider {name}" for name in frappe.get_all("Flow Provider", {"enabled": 1}, pluck="name")]
    found += [f"Auto Email Report {row.name}" for row in frappe.get_all("Auto Email Report", {"enabled": 1}, ["name", "user", "owner"]) if row.user != row.owner]
    return found


# -- a report that works in somebody's name shows what that person may read ------------------------------------------
def own_report(doc, ptype="read", user=None, debug=False):
    return doc.is_new() or doc.user == (user or frappe.session.user)


def own_report_query(user=None, doctype=None):
    return f"`tabAuto Email Report`.`user` = {frappe.db.escape(user or frappe.session.user)}"


def digest(doc, ptype="read", user=None, debug=False):
    """The summary adds up the books without asking who reads it, so it is for those who may read the books."""
    return bool(frappe.has_permission("GL Entry", "read", user=user or frappe.session.user))


# What makes the sign-in of the owner weaker: a new value, compared with the one before.
LESS, MORE = (lambda old, new: new < old), (lambda old, new: new > old)
WEAKER = {"enable_two_factor_auth": LESS, "deny_multiple_sessions": LESS, "enable_password_policy": LESS, "minimum_password_score": LESS, "allow_login_after_fail": LESS,
          "bypass_2fa_for_retricted_ip_users": MORE, "bypass_restrict_ip_check_if_2fa_enabled": MORE, "login_with_email_link": MORE, "disable_user_pass_login": MORE}


def _weakens(doc, before):
    """Fields that open the sign-in of an owner, or send its codes and links another way."""
    old, new = (lambda field: before.get(field)), (lambda field: doc.get(field))
    changed = [field for field in WATCHED[doc.doctype] if doc.meta.has_field(field) and str(old(field) or 0) != str(new(field) or 0)]
    if doc.doctype == "System Settings":
        tries = lambda value: cint(value) or 10**6  # none means no limit
        return ([field for field, weaker in WEAKER.items() if weaker(cint(old(field)), cint(new(field)))]
                + (["allow_consecutive_login_attempts"] if tries(new("allow_consecutive_login_attempts")) > tries(old("allow_consecutive_login_attempts")) else [])
                + (["two_factor_method"] if cint(old("enable_two_factor_auth")) and old("two_factor_method") == "OTP App" != new("two_factor_method") else []))
    if doc.doctype == "Role":
        return ["two_factor_auth"] if doc.name == "EGID Owner" and cint(old("two_factor_auth")) and not cint(new("two_factor_auth")) else []
    if doc.doctype == "Social Login Key":
        return changed if cint(new("enable_social_login")) else []
    if doc.doctype == "LDAP Settings":
        return changed if cint(new("enabled")) else []
    if doc.doctype == "SMS Settings":
        return changed if old("sms_gateway_url") else []  # the first one is set up by the administrator
    others = frappe.db.exists("Email Account", {"enable_outgoing": 1, "default_outgoing": 1, "name": ["!=", doc.name or ""]})
    return changed if cint(old("enable_outgoing")) or cint(new("enable_outgoing")) and cint(new("default_outgoing")) and others else []


@recorded
def sign_in_kept(doc, method=None):
    """before_validate, before Frappe tries the new server, and validate: as soon as there is an owner, nobody weakens how the owner signs in, or moves its codes and links to another place.
    Whoever holds the server opens this for a planned change, with the same switch as for code: egid_allow_site_code."""
    from egid_core.owner_identity import OWNER, anchor, proved_again

    if not _live() or not _weakens(doc, doc.get_doc_before_save() or frappe._dict()) or not (anchor()["owner"] or anchor()["generations"] is None):
        return
    if OWNER in frappe.get_roles() and proved_again():
        return
    frappe.throw(_("This would weaken how the owner signs in, or send its codes and links to another place. "
                   "Whoever holds the server allows a planned change, see the page on the owner's recovery."), frappe.PermissionError)


def protection_changed(doc, method=None):
    """on_update: a weaker sign-in, another door to the site or a stopped watchman is on record, and the owner is told."""
    before = doc.get_doc_before_save()
    if not before and not _live():
        return
    before = before or frappe._dict()
    changes = {field: [before.get(field), doc.get(field)] for field in WATCHED[doc.doctype] if doc.meta.has_field(field) and str(before.get(field) or 0) != str(doc.get(field) or 0)}
    if changes:
        from egid_core.governance import _write
        from egid_core.notices import _send, _staff

        _write(doc, "State changed", changes)
        _send(doc, _staff("EGID Owner"), "A protection of the site was changed: {0}", ", ".join(doc.meta.get_label(field) for field in changes))
