"""Whoever administers accounts takes no list of clients, assets, projects, service requests or brokerage out as a file.

Frappe answers "yes" to every question about an export as soon as somebody is a System Manager, before it reads the table of rights. So the table alone is not enough, and the answer is given here:
  1. `frappe.permissions.can_export` says no for the kinds of record below. Every export of Frappe asks there.
  2. The export itself looks once more at what is really in it: another kind behind a link, a line of a table, a report made from another report, a column that somebody added.
  3. The table of rights says the same, so the Desk shows no button that would be refused.
Many records printed into one file, a report as a PDF, and many files in one are such a file too. One record is printed as before.
It holds for the account, whatever other roles it has beside this one. The owner's own rights stay as they are. Reading on the screen, and an empty form for an import, are no export.
"""
import json
import re
from functools import wraps

import frappe
from frappe import _
from frappe.utils import cint

ADMIN = "System Manager"
# Whole parts of the site whose records are about clients, their assets and their projects. A new kind of record in them belongs here without another word.
MODULES = {"CRM", "FCRM", "Contacts", "Selling", "Projects", "Assets", "Support", "Maintenance", "Telephony"}
KINDS = {
    "User", "User Invitation", "Communication", "Comment", "Event", "Email Group Member", "Email Unsubscribe", "Google Contacts", "Personal Data Deletion Request", "Personal Data Download Request",
    "Delivery Note", "Shipment", "Blanket Order", "Serial No", "Pick List", "Material Request", "Subcontracting Inward Order", "Version", "Deleted Document", "Prepared Report", "File"}
# Of EGID, everything else stays. These are texts of the site, prices and patterns, and say nothing about anybody.
OPEN = {"EGID Document Template", "EGID Site Item", "EGID Site Text", "EGID Site Section", "EGID Site Example", "EGID Hidden Block", "EGID Classification", "EGID Finance Policy",
        "EGID Operating Workflow Template", "EGID Project Stage Template", "EGID Service Catalog Item"}


def stays(kind):
    """This kind of record does not leave through an administrator of accounts. A line of a table counts as the record it stands in."""
    if not kind or not isinstance(kind, str) or kind in OPEN:
        return False
    if kind in KINDS:
        return True
    known = frappe.db.get_value("DocType", kind, ["module", "istable"], as_dict=True, cache=True)
    if not known:
        return False
    if known.istable:
        above = {row.parent for table in ("DocField", "Custom Field") for row in frappe.get_all(table, {"fieldtype": ["in", ["Table", "Table MultiSelect"]], "options": kind}, ["dt as parent" if table == "Custom Field" else "parent"], limit=0)}
        return any(stays(parent) for parent in above if not frappe.db.get_value("DocType", parent, "istable", cache=True))
    return known.module in MODULES or str(known.module).startswith("EGID")


def administers(user=None):
    from egid_core.owner_identity import OWNER

    user = user or frappe.session.user
    roles = frappe.get_roles(user) if user != "Administrator" else ()
    return ADMIN in roles and OWNER not in roles


def refuse(kinds, user=None):
    """Says no when one of these stays and this person administers accounts."""
    if not administers(user):
        return
    kept = sorted({kind for kind in kinds if stays(kind)})
    if kept:
        _no(kept[0])


def _no(kind):
    from egid_core.security import record_refusal

    record_refusal("export_rights", "a list of clients, assets, projects or requests was to be taken out by an administrator of accounts", frappe._dict(doctype=kind, name="(list)"))
    frappe.throw(_("An administrator of accounts does not take lists of clients, assets, projects, service requests or brokerage out as a file. Ask whoever is responsible for these records."), frappe.PermissionError)


# -- what is really in it ------------------------------------------------------------------------------------------
def behind(kind, asked):
    """The kinds of record that the wanted columns come from: `tabOther`.field, or link.field."""
    text = asked if isinstance(asked, str) else json.dumps(asked, default=str)
    found = {kind, *re.findall(r"tab([A-Z][^`\"\\.]*?)[`\"\\.]", text)}
    meta = frappe.get_meta(kind)
    for name, _field in re.findall(r"(\w+)`?\.`?(\w+)", text):
        field = meta.get_field(name)
        if field and field.fieldtype == "Dynamic Link":
            found |= {row[0] for row in frappe.get_all(kind, fields=[field.options], distinct=True, as_list=True, limit=0) if row[0]} if meta.get_field(field.options) else set()
        elif field and field.options:
            found.add(field.options)
    return found


def of_report(name):
    """A report, and the one that it was made from."""
    found, seen = set(), set()
    while name and name not in seen:
        seen.add(name)
        report = frappe.db.get_value("Report", name, ["ref_doctype", "reference_report", "report_type", "json", "module"], as_dict=True)
        if not report:
            break
        if report.report_type == "Report Builder":  # its columns are pairs: the field, and the record it is taken from
            pairs = frappe.parse_json(report.json or "{}").get("fields") or []
            found |= behind(report.ref_doctype, report.json or "") | {pair[1] for pair in pairs if isinstance(pair, list) and len(pair) > 1 and isinstance(pair[1], str)}
        else:
            found.add(report.ref_doctype)
        found |= of_columns(frappe.parse_json(report.json or "{}").get("columns") if report.report_type == "Custom Report" else None)
        if report.module in MODULES:
            found.add("Customer")
        name = report.reference_report
    return found


def of_columns(columns):
    """A column that links to a client names that client, and one that was added in the Desk says which record it was taken from."""
    found = set()
    for column in columns or []:
        if isinstance(column, str):
            parts = column.split(":")
            found |= {parts[1].partition("/")[2]} if len(parts) > 1 and parts[1].startswith("Link/") else set()
        elif isinstance(column, dict):
            found |= {column.get("options") if column.get("fieldtype") == "Link" else None, column.get("doctype")}
    return found - {None, ""}


# -- the places ----------------------------------------------------------------------------------------------------
def file_stays(kind, name, user):
    """A file that was made earlier: the one of a stored report, or an export that was made in the background. That one names its report, or the kind of its records."""
    if kind not in ("Prepared Report", "Report") or not administers(user):
        return False
    report = frappe.db.get_value(kind, name, "report_name") if kind == "Prepared Report" else name
    return any(stays(one) for one in of_report(report) or {report})


def _can_export(old):
    def can_export(doctype, raise_exception=False, is_owner=False):
        if raise_exception:
            refuse([doctype])
        return False if administers() and stays(doctype) else old(doctype, raise_exception=raise_exception, is_owner=is_owner)
    return can_export


def _list(old):
    def _export_query(form_params, csv_params, populate_response=True):
        refuse(behind(form_params.get("doctype"), [form_params.get("fields"), form_params.get("group_by"), form_params.get("order_by")]))
        return old(form_params, csv_params, populate_response=populate_response)
    return _export_query


def _report(old):
    def _export_query(form_params, csv_params, populate_response=True):
        refuse(of_report(form_params.report_name) | of_columns(frappe.parse_json(form_params.custom_columns or "[]")))
        return old(form_params, csv_params, populate_response=populate_response)
    return _export_query


def _columns(old):
    """Between the answer of a report and its file."""
    def format_fields(data, file_format_type=None):
        refuse(of_columns(data.columns))
        return old(data, file_format_type)
    return format_fields


def _with_data(old):
    def add_data(self):
        if cint(self.with_data) or not self.template:
            refuse([self.doctype, self.parent_doctype])
        return old(self)
    return add_data


def _card(old):
    def get_vcard(self):
        refuse(["Contact"])
        return old(self)
    return get_vcard


def _stored(old):
    """The file of a stored report. The Desk reads the same report on the screen in another way."""
    def get_prepared_data(self, with_file_name=False):
        if with_file_name:
            refuse(of_report(self.report_name))
        return old(self, with_file_name=with_file_name)
    return get_prepared_data


def refuse_printed(doctype, name):
    """More than one record in one file, of one kind or of several."""
    kinds = set(doctype) if isinstance(doctype, dict) else {doctype}
    try:
        many = sum(len(names) for names in doctype.values()) if isinstance(doctype, dict) else len(frappe.parse_json(name))
    except TypeError:
        many = 2  # nobody knows how many
    if many > 1:
        refuse(kinds)


def _many(old):
    """Asked at the door, before a file is made and before work is put into the queue."""
    def _get_multi_pdf_doc_count(doctype, name):
        refuse_printed(doctype, name)
        return old(doctype, name)
    return _get_multi_pdf_doc_count


def guard_job(method=None, kwargs=None, transaction_type=None):
    """before_job: the worker asks again. What is in the queue may be older than the role. A worker finds the function before this application is loaded, so its name is what counts."""
    if method == "frappe.utils.print_format._download_multi_pdf":
        refuse_printed((kwargs or {}).get("doctype"), (kwargs or {}).get("name"))


def _run(old):
    """Only where a report is made into a PDF. The Desk reads the same report on the screen by the other name."""
    def run(report_name, *args, custom_columns=None, **more):
        refuse(of_report(report_name) | of_columns(frappe.parse_json(custom_columns or "[]")))
        answer = old(report_name, *args, custom_columns=custom_columns, **more)
        refuse(of_columns(answer.get("columns")))
        return answer
    return run


def _answer(old):
    """What a record answers as a file. Nothing in the Desk asks for that, and nobody knows before what is in it."""
    def build_csv_response(data, filename):
        if administers():
            _no(frappe.response.docs[-1].doctype if frappe.response.get("docs") else "DocType")
        return old(data, filename)
    return build_csv_response


def _zip(old):
    """Many files in one: none that is private, and none that belongs to a record of these."""
    def zip_files(files):
        names = {getattr(one, "name", one) for one in files}
        if len(names) > 1 and administers():
            rows = frappe.get_all("File", {"name": ["in", sorted(names)], "is_folder": 0}, ["is_private", "attached_to_doctype"], limit=0)
            refuse({"File" if row.is_private else row.attached_to_doctype for row in rows})
        return old(files)
    return zip_files


def _only_here(module, name, make):
    """Puts ours in the place of a function in this one module. Elsewhere Frappe's own goes on."""
    old = getattr(module, name)
    if not getattr(old, "egid", None):
        new = wraps(old)(make(old))
        new.egid = old
        setattr(module, name, new)


def install():
    """Loaded with the guard of the sessions, before every request and job."""
    import frappe.core.doctype.data_export.exporter as data_export
    import frappe.core.doctype.prepared_report.prepared_report as stored
    import frappe.contacts.doctype.contact.contact as contact
    import frappe.desk.query_report as reports
    import frappe.desk.reportview as lists
    import frappe.handler as handler
    import frappe.permissions as permissions
    import frappe.utils.print_format as printing
    from frappe.core.doctype.file.file import File

    from egid_core.owner_identity import _instead

    _instead(permissions, "can_export", _can_export)
    _instead(lists, "_export_query", _list)
    _instead(reports, "_export_query", _report)
    _instead(reports, "format_fields", _columns)
    _instead(printing, "_get_multi_pdf_doc_count", _many)
    _only_here(printing, "run", _run)
    _only_here(handler, "build_csv_response", _answer)
    for kind, name, make in ((data_export.DataExporter, "add_data", _with_data), (contact.Contact, "get_vcard", _card), (stored.PreparedReport, "get_prepared_data", _stored)):
        old = getattr(kind, name)
        if not getattr(old, "egid", None):
            new = wraps(old)(make(old))
            new.egid = old
            setattr(kind, name, new)
    if not getattr(File.zip_files, "egid", None):
        new = wraps(File.zip_files)(_zip(File.zip_files))
        new.egid = File.zip_files
        File.zip_files = staticmethod(new)


def no_button(bootinfo):
    """extend_bootinfo: the Desk offers no export that would be refused."""
    if administers():
        bootinfo.user.can_export = [kind for kind in bootinfo.user.can_export or [] if not stays(kind)]
