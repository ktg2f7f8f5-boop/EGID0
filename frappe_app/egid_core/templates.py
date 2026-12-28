"""A written template shows the words of its record and nothing else of the site.

Frappe draws every template with its functions at hand: it reads any record without asking who the reader is, and the record itself can be saved from inside the text.
Here a template asks with the rights of the person who draws it, and changes nothing. The pages that come with the applications keep what they use.
"""
import frappe
from frappe import _
from frappe.email.doctype.notification import notification
from frappe.model.base_document import BaseDocument
from frappe.utils import safe_exec
from jinja2.sandbox import SandboxedEnvironment

# What a record does for a template. Saving, deleting and reading its passwords are not among it.
DOES = {"get", "get_formatted", "set", "as_dict", "get_title", "get_url", "is_new", "is_print_hide", "in_format_data", "is_rounded_total_disabled", "get_label", "get_field", "has_field"}
# What the pages of the applications print of a record that the reader may not open.
PRINTED = {"Company": None, "EGID Document Template": None, "EGID Industrial Asset": {"asset_title", "governorate", "city"}, "User": {"name", "full_name", "username", "user_image"}}
HIDDEN = {"User", "Email Queue", "Email Account", "File", "Version", "Deleted Document"}
_all_names = safe_exec.render_safe_globals
_safe_attribute = SandboxedEnvironment.is_safe_attribute


def _refuse(doctype=None):
    from egid_core.refusals import record

    reason = _("A template reads no record that its reader may not open, and changes nothing.")
    record("template", reason, record_type=doctype or "Site")
    frappe.throw(reason, frappe.PermissionError)


def _guarded(doctype):
    """The kinds that this record belongs to and that are not for everybody."""
    from egid_core.refusals import MONEY
    from egid_core.site_code import _ours

    kinds = [doctype]
    if frappe.db.get_value("DocType", doctype, "istable", cache=True):
        for fields, parent in (("DocField", "parent"), ("Custom Field", "dt")):
            kinds += frappe.get_all(fields, {"fieldtype": ["in", ("Table", "Table MultiSelect")], "options": doctype}, pluck=parent)
    return [kind for kind in kinds if kind in HIDDEN or kind in MONEY or _ours(kind)]


def _may(doctype, name=None, fields=None):
    """True where the rules of the record have nothing to say, or let this person in."""
    if not isinstance(doctype, str):
        _refuse()
    if doctype in PRINTED and (PRINTED[doctype] is None or fields and set([fields] if isinstance(fields, str) else fields) <= PRINTED[doctype]):
        return True
    kinds = _guarded(doctype)
    if any(not frappe.has_permission(kind, "read", doc=name if kind == doctype else None) for kind in kinds):
        _refuse(doctype)
    return not kinds


def _lists(rows):
    def ask(doctype, *args, **kwargs):
        if _may(doctype, fields=kwargs.get("fields") or (args[1] if len(args) > 1 else kwargs.get("pluck"))):
            return rows(doctype, *args, **kwargs)
        kwargs.pop("ignore_permissions", None)
        return frappe.get_list(doctype, *args, **kwargs)

    return ask


def _one(read):
    def ask(doctype, name=None, *args, **kwargs):
        name = kwargs.pop("filters", name)
        found = name if isinstance(name, str | int) else frappe.db.get_value(doctype, name, "name") if isinstance(doctype, str) else None
        _may(doctype, found, args[0] if args else kwargs.get("fieldname"))
        return read(doctype, name, *args, **kwargs)

    return ask


def _kind(read):
    def ask(doctype, *args, **kwargs):
        _may(doctype)
        return read(doctype, *args, **kwargs)

    return ask


class Closed:
    """Free questions to the database, and to other addresses."""

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return self

    def __call__(self, *args, **kwargs):
        _refuse()


def names():
    out = _all_names()
    api, db = out.frappe, out.frappe.db
    for place, wrap, functions in ((api, _lists, ("get_all", "get_list")), (db, _lists, ("get_all", "get_list")), (api, _one, ("get_doc", "get_cached_doc")), (db, _one, ("get_value",)),
                                   (api, _kind, ("get_last_doc",)), (db, _kind, ("get_single_value", "exists", "count"))):
        for function in functions:
            place[function] = wrap(place[function])
    api.qb = api.make_get_request = db.sql = Closed()
    return out


def safe_attribute(self, obj, attr, value):
    if isinstance(obj, BaseDocument) and callable(value) and attr not in DOES:
        return False
    return _safe_attribute(self, obj, attr, value)


def guard_templates():
    """Before every request and job. Loading this module is what counts, and it is done once in each process."""


safe_exec.render_safe_globals = names
safe_exec.is_render_exec_enabled = lambda: True
notification.get_safe_globals = names
SandboxedEnvironment.is_safe_attribute = safe_attribute
