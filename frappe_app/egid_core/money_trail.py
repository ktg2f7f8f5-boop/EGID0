"""Every report about money that leaves the site, and every attempt that was refused: who, which report, to whom, when, and how it ended. Never what stands in it.

The lines stand in the governance log. Nobody edits it, and the daily seal shows a line that was changed or taken out behind the application.
  Exported   a file went to somebody's own computer: an export, a print as a file, a private file about money
  Opened     the recipient of a scheduled report read it behind the link
  Emailed    a letter about money was put into the queue. The letter carries no amount, see report_mail.py
  Refused    any of these, refused
A file is taken where the answer leaves the server, so a new way to make one is seen as well. When no line can be kept, neither in the database nor in the waiting file, the file does not leave.
What somebody copies from the screen, or prints with the browser alone, is seen by no server.
"""
import json
import re
import sys

import frappe
from frappe import _

from egid_core import refusals

# The last part of a function's name. Only for what does not answer with a file: a refusal, and an export that goes on as a job.
DOOR = re.compile(r"export|download|_pdf(_|$)|^printview$|^print_by_server$|^(send_now|send_emails)$", re.I)
JOBS = {"frappe.desk.query_report.run_export_query_job": "report_name", "frappe.desk.reportview.run_report_view_export_job": "doctype"}
STATEMENT, SCHEDULED, PREPARED = "Process Statement Of Accounts", "Auto Email Report", "Prepared Report"


def about_money(kind, name=None):
    from egid_core import money_files, report_mail

    return kind in ("Report", STATEMENT) or money_files.about_money(kind, name) or report_mail.about_money(kind)


# -- what is asked for ---------------------------------------------------------------------------------------------
def _said(value):
    """A name, or several of them in one text."""
    try:
        value = json.loads(value) if isinstance(value, str) and value[:1] in "[{" else value
    except ValueError:
        pass
    return value


def _names(value):
    value = _said(value)
    return ", ".join(map(str, value)) if isinstance(value, (list, tuple)) else str(value or "") if not isinstance(value, dict) else ""


def _of_file(path, number=None):
    """The record to which the paper belongs. The same file can stand in several, and the first one about money counts."""
    from urllib.parse import unquote

    rows = frappe.get_all("File", {"name": number} if number and not path else {"file_url": unquote(path)}, ["name", "attached_to_doctype", "attached_to_name"], limit=0)
    return next(((row.attached_to_doctype, row.attached_to_name) for row in rows if about_money(row.attached_to_doctype, row.attached_to_name)), None)


def asked(path, form):
    """The function, and the records about money that are asked for: [(kind, name)]. An unknown function answers with None: nobody knows what is in it."""
    if path.startswith("/private/files/"):
        found = _of_file(path)
        return "private file", [found] if found else []
    function = [part for part in re.split(r"[./]", str(form.get("cmd") or path).rstrip("/")) if part]
    door, whole = function[-1] if function else "", str(form.get("cmd") or path)
    address = form.get("file_url")
    if address or door == "download_file":
        found = _of_file(str(address or ""))
        return door, [found] if found else []
    if "auto_email_report" in whole:
        return door, [("Report", frappe.db.get_value(SCHEDULED, str(form.get("name") or ""), "report") or "(unknown)")]
    if "process_statement_of_accounts" in whole:
        return door, [(STATEMENT, _names(form.get("document_name")) or "(unknown)")]
    if form.get("report_name"):
        return door, [("Report", _names(form.get("report_name")))]
    if form.get("dn"):
        return door, [("Report", frappe.db.get_value(PREPARED, str(form.get("dn")), "report_name") or "(unknown)")]
    kind = _said(form.get("doctype") or form.get("reference_doctype"))
    if isinstance(kind, dict):  # several prints in one file
        found = [(str(one), _names(names)) for one, names in kind.items()]
    elif kind:
        found = [(str(kind), _names(form.get("name") or form.get("names")) or "(list)")]
    else:
        return door, None
    return door, [(one, name) for one, name in found if about_money(one, name)]


# -- the answer leaves ---------------------------------------------------------------------------------------------
def _is_file(path, response):
    return "content-disposition" in {name.lower() for name in response.headers.keys()} or path.startswith("/private/files/")


def after_request(response=None, request=None):
    """Behind refusals.after_request, which has recorded what our guards refused."""
    if not request or response is None or request.method == "OPTIONS" or response.status_code in (304, 429):
        return
    form, path = frappe.local.form_dict or {}, request.path
    went = response.status_code < 300 and (_is_file(path, response) or path.rstrip("/") == "/printview")
    last = re.split(r"[./]", str(form.get("cmd") or path).rstrip("/"))[-1]
    waits = response.status_code < 300 and not went and DOOR.search(last) and frappe.utils.cint(form.get("export_in_background"))
    refused = response.status_code >= 400 and not getattr(frappe.local, "egid_refusals", None) and (DOOR.search(last) or path.startswith("/private/files/"))
    if not (went or waits or refused):
        return
    try:
        door, found = asked(path, form)
        if found is None:
            found = [("Site", f"({door})"[:140])] if _is_api(path, form) else []
        for kind, name in found:
            if refused:
                refusals.record("report_left", _("Not given out: {0}").format(response.status), record_type=kind, record_name=name)
            else:
                kept = refusals.record("report_left", "goes on as a job, the file follows" if waits else "", record_type=kind, record_name=name, action="Exported", recipient=frappe.session.user)
                if not kept:
                    raise frappe.ValidationError
    except Exception:
        if went:
            _hold(response)
        frappe.logger("egid_security").exception("what left could not be written down")


def _is_api(path, form):
    return path.startswith("/api/") or bool(form.get("cmd"))


def _hold(response):
    """Nobody could write down that it leaves, so it does not leave."""
    text = _("This could not be recorded, so nothing was given out. Try again, and tell whoever holds the server.")
    response.set_data(json.dumps({"exc_type": "ValidationError", "_server_messages": json.dumps([json.dumps({"message": text})])}, ensure_ascii=False))
    response.status_code = 503
    for header in ("Content-Disposition", "X-Accel-Redirect"):
        response.headers.pop(header, None)
    response.headers["Content-Type"] = "application/json"


# -- letters and jobs ----------------------------------------------------------------------------------------------
def _line(kind, name, action, recipient, approved_by=None):
    """In the same transaction as the letter: both are stored or none."""
    from egid_core.egid_governance.doctype.egid_governance_log.egid_governance_log import WRITER

    row = refusals.line("report_left", "", record_type=kind, record_name=name, action=action, recipient=recipient, approved_by=approved_by)
    entry = frappe.get_doc({"doctype": refusals.LOG, **{field: value for field, value in row.items() if field != "name"}, "action": action})
    entry.flags.writer = WRITER
    entry.insert(ignore_permissions=True)


def link_sent(schedule, person, approval):
    _line("Report", schedule.report, "Emailed", person, frappe.db.get_value("EGID Report Recipient", approval, "decided_by"))


def not_sent(schedule, address):
    refusals.record("report_recipient", _("This recipient has no approval that counts now, or may not read the report."), record_type="Report", record_name=schedule.report, recipient=address)


def opened(schedule, person, approval):
    if not refusals.record("report_left", "", record_type="Report", record_name=schedule.report, action="Opened", recipient=person, approved_by=frappe.db.get_value("EGID Report Recipient", approval, "decided_by")):
        frappe.throw(_("This could not be recorded, so nothing was given out. Try again, and tell whoever holds the server."))


def letter_queued(doc, method=None):
    """Email Queue: after_insert. guard_mail has let it pass, so no amount and no paper about money is in it."""
    from egid_core.report_mail import MIDDLE, _papers_of_money

    if doc.reference_doctype and doc.reference_doctype in {STATEMENT, *_papers_of_money()} - MIDDLE:
        for row in doc.recipients:
            _line(doc.reference_doctype, doc.reference_name, "Emailed", row.recipient)


def after_job(method=None, kwargs=None, result=None, transaction_type=None):
    """A large export is made by a job, which sends its maker a link to the file. Frappe calls this also when the job broke off."""
    if method not in JOBS:
        return
    kwargs = kwargs or {}
    form = kwargs.get("form_params") or {}
    kind, name = ("Report", form.get("report_name")) if JOBS[method] == "report_name" else (form.get("doctype"), "(list)")
    if about_money(kind) or not kind:
        broke = sys.exc_info()[0]
        refusals.record("report_left", _("The export broke off: {0}").format(broke.__name__) if broke else "", record_type=kind, record_name=name, action="Refused" if broke else "Emailed", recipient=kwargs.get("user_email"))
