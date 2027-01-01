"""The papers of a record about money are private. A public file is given out by the web server itself, and nobody is asked who reads it.

  - A new file for such a record is stored as a private one, whatever was asked for.
  - Of a file that is public already the record gets a private copy. The site may show that file elsewhere, so it is not moved. Its address in a field, and connecting the public file itself, is refused.
  - A paper of such a record does not become public, and is not taken away from the record to become so.
What was public before this rule stays as it is, and `public_ones` names it. A logo and the pictures of goods and suppliers are no papers.
"""
import re
from urllib.parse import unquote

import frappe
from frappe import _
from frappe.core.doctype.file.file import File
from frappe.utils import cint

from egid_core.papers import WRITTEN, keep
from egid_core.security import recorded

PICTURES = {("Company", "company_logo"), ("Supplier", "image")}  # and `image` in the rows of goods, which comes from the item
PICTURE = re.compile(r"\.(png|jpe?g|gif|webp|svg)$", re.IGNORECASE)
AMOUNTS = {"EGID BOQ", "EGID Contractor Bid", "EGID License Compliance Record", "EGID Project Responsibility", "Proforma Invoice", "Import Supplier Invoice", "Delivery Note", "Purchase Receipt",
           "Contract", "Blanket Order", "Request for Quotation", "Landed Cost Voucher", "Asset", "Asset Repair"}
LETTERS = {"Communication", "Data Import"}  # they can be connected with another record later
UPLOADS = {"upload_file", "frappe.handler.upload_file"}


def kinds():
    from egid_core.finance_readers import BANKS
    from egid_core.permissions import ERP_FINANCIAL_REPORT_DOCTYPES
    from egid_core.refusals import MONEY

    return MONEY | ERP_FINANCIAL_REPORT_DOCTYPES | {*BANKS, *AMOUNTS, *LETTERS, "Report", "Prepared Report"}


def about_money(kind, name=None):
    if not kind:
        return False
    if kind in kinds():
        return True
    if kind == "Comment":
        return bool(name) and frappe.db.get_value(kind, name, "reference_doctype") in kinds()
    if not frappe.db.get_value("DocType", kind, "istable"):
        return False
    tables = {"options": kind, "fieldtype": ["in", ["Table", "Table MultiSelect"]]}
    return bool(kinds() & {*frappe.get_all("DocField", tables, pluck="parent"), *frappe.get_all("Custom Field", tables, pluck="dt")})


def is_public(address):
    from egid_core.finance_readers import own_paths

    return any(path.startswith("/files/") for path in own_paths(frappe._dict(file_url=str(address)))) if "/" in str(address or "") else False


def paper(row):
    """This file belongs to a record about money, and is no picture."""
    picture = (row.attached_to_doctype, row.attached_to_field) in PICTURES and PICTURE.search(str(row.file_url or row.file_name or ""))
    return not picture and about_money(row.attached_to_doctype, row.attached_to_name)


def _fields(meta):
    for field in meta.fields:
        if (field.fieldtype in ("Attach", "Attach Image") or field.fieldname in WRITTEN) and (meta.name, field.fieldname) not in PICTURES and not (meta.istable and field.fieldname == "image"):
            yield field.fieldname


def _refuse():
    frappe.throw(_("Papers of a record about money are private. This file is public or would become so. Upload it again at the record, it is stored as a private file then."), frappe.PermissionError)


def _is_used(doc, stored):
    """The same content or address is a paper of a record about money, in the list of files or in a field. Frappe changes all files of the same content together."""
    from egid_core.finance_readers import own_paths

    addresses = {stored.file_url, doc.file_url, *own_paths(stored), *own_paths(doc)} - {None, ""}
    rows = frappe.get_all("File", or_filters=[["file_url", "in", list(addresses)], *([["content_hash", "=", stored.content_hash]] if stored.content_hash else [])], fields=["name", "file_url", "file_name", "attached_to_doctype", "attached_to_name", "attached_to_field"], limit=0)
    if any(paper(row) for row in rows if row.name != doc.name):
        return True
    addresses |= {row.file_url for row in rows if row.file_url}
    return any(frappe.db.exists(kind, {field: ["in", list(addresses)]}) for kind, field in _places())


def _places():
    wanted = kinds()
    found = {row.parent for table in ("DocField", "Custom Field") for row in frappe.get_all(table, or_filters=[["fieldtype", "in", ["Attach", "Attach Image"]], ["fieldname", "in", list(WRITTEN)]], fields=["dt as parent" if table == "Custom Field" else "parent"], limit=0)}
    for kind in sorted(found):
        if frappe.db.exists("DocType", kind) and (kind in wanted or about_money(kind)):
            meta = frappe.get_meta(kind)
            if not meta.issingle and not meta.is_virtual:
                yield from ((kind, field) for field in _fields(meta))


class MoneyFile(File):
    """Frappe writes a file on the disk before it asks any rule of an application, so this stands in front of Frappe's own steps."""

    def before_insert(self):
        if not self.is_folder and paper(self):
            if str(self.file_url or "").startswith("/files/"):
                self.copy_privately()
            elif self.file_url and is_public(self.file_url):
                papers_kept(self)
            self.is_private = 1
        super().before_insert()

    def copy_privately(self):
        self.file_url = unquote(self.file_url)
        self.normalize_file_url()  # refuses a way out of the folder
        address = self.file_url
        name, dot, kind = address.rpartition("/")[2].rpartition(".")
        self.file_name = f"{name}-{frappe.generate_hash(length=6)}.{kind}" if dot else f"{kind}-{frappe.generate_hash(length=6)}"  # its own, so that the public one can still become private under its name
        self.is_private = 0
        self.validate_file_path()
        with open(self.get_full_path(), "rb") as file:
            self.content = file.read()
        self.file_url, self.flags.copy_from_existing_file = "", False
        frappe.msgprint(_("The record got a private copy. The public file {0} itself is still public.").format(frappe.utils.escape_html(address)), alert=True)

    def before_validate(self):
        if not self.is_new() and not self.get("content"):  # it says which files have the same content, so nobody writes it
            self.content_hash = frappe.db.get_value("File", self.name, "content_hash")
        keep(self, "before_validate")  # a paper behind an approval has a stricter rule, which gives its own reason
        papers_kept(self)
        super().before_validate()

    def validate(self):
        super().validate()
        papers_kept(self)


@recorded
def papers_kept(doc):
    if doc.is_folder:
        return
    public = not cint(doc.is_private) or is_public(doc.file_url)
    stored = None if doc.is_new() else frappe.db.get_value("File", doc.name, ["file_url", "file_name", "is_private", "content_hash", "attached_to_doctype", "attached_to_name", "attached_to_field"], as_dict=True)
    if not stored:
        if public and paper(doc):
            _refuse()
        return
    if public and paper(doc) and not (paper(stored) and not stored.is_private and stored.file_url == doc.file_url):
        _refuse()  # what was public before stays as it is
    if paper(stored) and not paper(doc):
        _refuse()
    if public and stored.is_private and (paper(stored) or _is_used(doc, stored)):
        _refuse()


@recorded
def no_public_paper(doc, method=None):
    """Every record: validate, and the change of one that is submitted. An address that stood there before does not stop the work on the record."""
    wanted = kinds()
    whole = doc.doctype in wanted or bool(doc.meta.istable) and about_money(doc.doctype)
    rows = [doc, *doc.get_all_children()] if whole else [row for row in doc.get_all_children() if row.doctype in wanted]
    if not rows:
        return
    before = doc.get_doc_before_save()
    for row in rows:
        fields = [field for field in _fields(row.meta) if is_public(row.get(field))]
        if not fields:
            continue
        old = before if row is doc else next((other for other in before.get_all_children() if other.doctype == row.doctype and other.name == row.name), None) if before else None
        if any(not old or old.get(field) != row.get(field) for field in fields):
            _refuse()


def guard_uploads():
    """Before every request: Frappe keeps the pieces of a large file next to the place where it will stand."""
    form = frappe.form_dict
    if frappe.local.request.path.rstrip("/").rpartition("/")[2] in UPLOADS or form.get("cmd") in UPLOADS:
        if paper(frappe._dict(attached_to_doctype=form.get("doctype"), attached_to_name=form.get("docname"), attached_to_field=form.get("fieldname"), file_name=form.get("file_name"), file_url=form.get("file_url"))):
            form.is_private = 1


def public_ones():
    """Reads only. For the server: `bench --site <site> execute egid_core.money_files.public_ones`. The names are for the owner."""
    files = [row for row in frappe.get_all("File", {"is_folder": 0, "attached_to_doctype": ["is", "set"]}, ["name", "file_name", "file_url", "is_private", "attached_to_doctype", "attached_to_name", "attached_to_field"], limit=0) if (not row.is_private or is_public(row.file_url)) and paper(row)]
    fields = [{"record": f"{kind} {row.name}", "field": field, "file_url": row[field]} for kind, field in _places() for row in frappe.get_all(kind, {field: ["like", "%files/%"]}, ["name", field], limit=0) if is_public(row[field])]
    return {"count": len({row.file_url for row in files} | {row["file_url"] for row in fields}), "files": files, "fields": fields}
