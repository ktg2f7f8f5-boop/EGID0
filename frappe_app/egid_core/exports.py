"""Nobody takes the whole site out through the running site, and the trail of changes shows no more than the record itself.

Frappe lets every administrator of accounts download the backups. They hold all records, the stored keys, and the site's own configuration with the key that opens them and the password of the database.
Its console answers any question to the database, past the rule of each record. Backups and such questions belong to whoever holds the server.
"""
import re

import frappe
from frappe import _, client
from frappe.desk.doctype.system_console import system_console
from frappe.desk.page.backups import backups
from frappe.email.doctype.email_queue import email_queue
from frappe.utils import backups as tools
from frappe.utils import print_format_generator

CLOSED = (backups.schedule_files_backup, backups.get_backup_files, tools.fetch_latest_backups, tools.get_backup_encryption_key, system_console.execute_code, system_console.show_processlist)
# A stored password in plain words, a page drawn from any text, and the switch that silences every message of the site.
INNER = (client.get_password, print_format_generator.render_jinja_template, email_queue.toggle_sending)
NAMES = {function.__name__ for function in CLOSED + INNER}


def guard_exports():
    """Before every request. The name counts and not the module, because Frappe also finds a function where another module imported it."""
    for function in CLOSED + INNER:
        frappe.whitelisted.discard(function)  # for the ways that name a function inside their arguments
    path = re.sub("/+", "/", frappe.local.request.path)
    asked = {re.split(r"[./]", str(name).rstrip("/"))[-1] for name in (path, frappe.form_dict.get("cmd") or "")}
    if not (re.match(r"/backups(/|$)", path) or asked & NAMES):
        return
    from egid_core.refusals import record

    reason = _("Copies of the whole site, and questions straight to the database, are only for whoever holds the server.")
    if asked & {function.__name__ for function in INNER}:
        reason = _("Stored passwords, pages drawn from any text, and the switch of all outgoing mail are only for whoever holds the server.")
    record("guard_exports", reason, record_type="Site", record_name=path.rsplit("/", 1)[-1][:100])
    frappe.throw(reason, frappe.PermissionError)


# -- what a record said before, kept beside it ---------------------------------------------------------------------
def _not_for(user):
    from egid_core.refusals import MONEY

    return sorted(doctype for doctype in MONEY if not frappe.has_permission(doctype, "read", user=user))


def version_query(user=None, doctype=None, field="ref_doctype", table="Version"):
    """The list of changes shows no change of a record whose kind this person may not read."""
    user = user or frappe.session.user
    hidden = _not_for(user) if user != "Administrator" else []
    return f"`tab{table}`.`{field}` not in ({', '.join(frappe.db.escape(name) for name in hidden)})" if hidden else ""


def deleted_query(user=None, doctype=None):
    return version_query(user, field="deleted_doctype", table="Deleted Document")


def trail_has_permission(doc, ptype="read", user=None, debug=False):
    user = user or frappe.session.user
    return user == "Administrator" or (doc.get("ref_doctype") or doc.get("deleted_doctype")) not in _not_for(user)


# -- letters on their way out: links for a new password and codes stand in them ------------------------------------
def mail_query(user=None, doctype=None):
    return "" if (user or frappe.session.user) == "Administrator" else "1=0"


def mail_has_permission(doc, ptype="read", user=None, debug=False):
    return (user or frappe.session.user) == "Administrator"
