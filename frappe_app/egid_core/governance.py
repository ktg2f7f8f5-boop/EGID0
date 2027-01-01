"""One append-only trail for every EGID record: who did what, when, and from which state to which."""
import json
import re

import frappe
from frappe import _

LOG = "EGID Governance Log"
# Every EGID record type. A test fails when a new one is added without being listed here.
GOVERNED = (
    "EGID Asset Inquiry", "EGID Brokerage Case", "EGID Brokerage Commission", "EGID Brokerage Deal",
    "EGID Brokerage Mandate", "EGID Brokerage Offer", "EGID Brokerage Payment Receipt", "EGID Brokerage Viewing",
    "EGID Classification", "EGID Client Company", "EGID Client Onboarding", "EGID Client Requirement", "EGID Company Member",
    "EGID Control Center", "EGID Availability Change", "EGID Consultation Payment Receipt", "EGID Expert Availability", "EGID Expert Profile",
    "EGID Expert Session", "EGID Finance Policy", "EGID Hidden Block", "EGID Industrial Asset",
    "EGID License Compliance Record", "EGID Operating Workflow Template", "EGID Project",
    "EGID Project Stage Template", "EGID Service Catalog Item", "EGID Request Message", "EGID Service Request", "EGID Session Review", "EGID Shared Access",
    "EGID Document Template", "EGID Site Example", "EGID Site Item", "EGID Site Section", "EGID Site Text", "EGID Store Product",
    "EGID Log Seal", "EGID Contractor", "EGID BOQ", "EGID Contractor Bid", "EGID Project Drawing", "EGID Handover Certificate",
    "EGID Partner Company", "EGID Company Assignment", "EGID Company Message",
    "EGID AI Assistant", "EGID AI Answer", "EGID Agent Runtime Switch", "EGID Agent Decision", "EGID Customer Request", "EGID Supplier Change", "EGID Supplier Payment", "EGID Company Bank Change", "EGID Payment Release", "EGID Money Seat", "EGID Role Grant", "EGID Deal Link", "EGID Deal Rule", "EGID Report Recipient", "EGID Report Link",
)
# Only states and check marks keep their values. Names, amounts, contacts and notes are never copied here.
# The exception is KEPT_VALUES: what an assistant is told and how much it may answer keep their full text before and after.
STATE_FIELD = re.compile(r"status|stage|verified|confirmed|signed|agreed|consent$|is_demo|published|decision|^result$")
REASON_FIELD = re.compile(r"note|reason")
KEPT_VALUES = {"EGID AI Assistant": ("title_en", "purpose_en", "mission", "deliverables", "boundaries", "instructions", "daily_limit"), "EGID Agent Runtime Switch": ("egid_agent_runtime_enabled",)}


def _states(doc):
    states = {
        field.fieldname: doc.get(field.fieldname) for field in doc.meta.fields
        if field.fieldtype in ("Select", "Check") and STATE_FIELD.search(field.fieldname)
    }
    states.update({name: doc.get(name) for name in KEPT_VALUES.get(doc.doctype, ())})
    for table in doc.meta.get_table_fields():
        for row in doc.get(table.fieldname) or []:
            states.update({f"{table.fieldname}[{row.name}].{key}": value for key, value in _states(row).items()})
    return states


LAYOUT = ("Section Break", "Column Break", "Tab Break", "HTML")


def _plain(row, field):
    """A value in one form, so a date typed as text equals the same date read from the database."""
    value = row.get(field.fieldname)
    if field.fieldtype in frappe.model.numeric_fieldtypes:
        return frappe.utils.flt(value)
    if value and field.fieldtype == "Datetime":
        return frappe.utils.get_datetime(value)
    return frappe.utils.cstr(value)


def _edited_fields(doc, before, changes):
    """Names of the changed fields, down to the row: a step, a stop or a responsibility is part of its record."""
    tables = [field.fieldname for field in doc.meta.get_table_fields()]
    edited = [field.fieldname for field in doc.meta.fields
              if field.fieldtype not in LAYOUT and field.fieldname not in tables
              and field.fieldname not in changes and doc.has_value_changed(field.fieldname)]
    for table in tables:
        old = {row.name: row for row in before.get(table) or []}
        new = {row.name: row for row in doc.get(table) or []}
        edited += [f"{table}[{name}] added" for name in new if name not in old]
        edited += [f"{table}[{name}] removed" for name in old if name not in new]
        edited += [f"{table}[{name}].{field.fieldname}" for name, row in new.items() if name in old
                   for field in row.meta.fields
                   if field.fieldtype not in LAYOUT and f"{table}[{name}].{field.fieldname}" not in changes
                   and _plain(row, field) != _plain(old[name], field)]
    return edited


def _write(doc, action, changes=None, fields=None, reason=False):
    from egid_core.egid_governance.doctype.egid_governance_log.egid_governance_log import WRITER
    from egid_core.security import _roles_for

    user = frappe.session.user
    entry = frappe.get_doc({
        "doctype": LOG, "action": action, "record_type": doc.doctype, "record_name": doc.name, "user": user,
        "roles": ", ".join(sorted(role for role in _roles_for(user) if role == "System Manager" or role.startswith("EGID "))),
        "logged_at": frappe.utils.now_datetime(), "changes": json.dumps(changes or {}, default=str, ensure_ascii=False, indent=1),
        "edited_fields": ", ".join(fields or [])[:1000], "reason_recorded": int(bool(reason)),
    })
    # A step that cannot be recorded does not happen: a failure here cancels the whole action.
    entry.flags.writer = WRITER
    entry.insert(ignore_permissions=True)


def record_save(doc, method=None):
    before = doc.get_doc_before_save()
    now = _states(doc)
    if before is None:
        return _write(doc, "Created", {key: [None, value] for key, value in now.items() if value})
    old = _states(before)
    changes = {key: [old.get(key), now.get(key)] for key in {**old, **now}
               if (old.get(key) or None) != (now.get(key) or None)}
    edited = _edited_fields(doc, before, changes)
    if changes or edited:
        _write(doc, "State changed" if changes else "Edited", changes, edited,
               any(REASON_FIELD.search(name) and ("[" in name or doc.get(name)) for name in edited))


def record_delete(doc, method=None):
    _write(doc, "Deleted", {key: [value, None] for key, value in _states(doc).items() if value})


def refuse_old_page(doc):
    """A Desk button sends which record its page shows and from which moment. Whoever approves has to see what is stored now."""
    seen = str(frappe.form_dict.get("egid_seen") or "").rsplit("|", 2)
    if len(seen) == 3 and seen[:2] == [doc.doctype, doc.name] and seen[2] != str(doc.modified):
        frappe.throw(_("This record changed after you opened it. Load it again and read it before you decide."))


STEP_FIELD = re.compile(r"_by$|_on$|note|reason|status|_file$|^modified")


def _writers(doc):
    """Everybody who wrote the text that waits for approval, since the last time it was approved. Steps are not writing."""
    people = set()
    for entry in frappe.get_all(LOG, {"record_type": doc.doctype, "record_name": doc.name}, ["user", "action", "changes", "edited_fields"], order_by="creation desc, name desc", limit=500):
        changes = json.loads(entry.changes or "{}")
        if any(isinstance(changes.get(field), list) and changes[field][1] == "Approved" for field in ("status", "publication_status", "review_status")):
            break
        fields = [*filter(None, (entry.edited_fields or "").split(", ")), *changes]
        if entry.action == "Created" or any(not STEP_FIELD.search(field) for field in fields):
            people.add(entry.user)
    return people


def refuse_self_approval(doc, last_step=True):
    """The person who prepared, changed or submitted a record can never approve it. Where one approver takes two steps in a row, the last step does not count."""
    refuse_old_page(doc)
    if frappe.session.user in {doc.owner, doc.modified_by if last_step else None, *_writers(doc)}:
        frappe.throw(_("The person who prepared this record cannot approve it. Another authorized person must do it."),
                     frappe.PermissionError)
