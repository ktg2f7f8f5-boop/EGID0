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
    "EGID Classification", "EGID Client Onboarding", "EGID Client Requirement", "EGID Consultation Payment Receipt", "EGID Expert Availability", "EGID Expert Profile",
    "EGID Expert Session", "EGID Finance Policy", "EGID Hidden Block", "EGID Industrial Asset",
    "EGID License Compliance Record", "EGID Operating Workflow Template", "EGID Project",
    "EGID Project Stage Template", "EGID Service Catalog Item", "EGID Request Message", "EGID Service Request", "EGID Shared Access",
    "EGID Site Example", "EGID Site Section", "EGID Site Text", "EGID Store Product",
)
# Only states and check marks keep their values. Names, amounts, contacts and notes are never copied here.
STATE_FIELD = re.compile(r"status|stage|verified|confirmed|signed|agreed|consent$|is_demo|published|decision")
REASON_FIELD = re.compile(r"note|reason")


def _states(doc):
    states = {
        field.fieldname: doc.get(field.fieldname) for field in doc.meta.fields
        if field.fieldtype in ("Select", "Check") and STATE_FIELD.search(field.fieldname)
    }
    for table in doc.meta.get_table_fields():
        for row in doc.get(table.fieldname) or []:
            states.update({f"{table.fieldname}[{row.name}].{key}": value for key, value in _states(row).items()})
    return states


def _write(doc, action, changes=None, fields=None, reason=False):
    from egid_core.security import _roles_for

    user = frappe.session.user
    entry = frappe.get_doc({
        "doctype": LOG, "action": action, "record_type": doc.doctype, "record_name": doc.name, "user": user,
        "roles": ", ".join(sorted(role for role in _roles_for(user) if role == "System Manager" or role.startswith("EGID "))),
        "logged_at": frappe.utils.now_datetime(), "changes": json.dumps(changes or {}, default=str, ensure_ascii=False, indent=1),
        "edited_fields": ", ".join(fields or [])[:1000], "reason_recorded": int(bool(reason)),
    })
    # A step that cannot be recorded does not happen: a failure here cancels the whole action.
    entry.insert(ignore_permissions=True)


def record_save(doc, method=None):
    before = doc.get_doc_before_save()
    now = _states(doc)
    if before is None:
        return _write(doc, "Created", {key: [None, value] for key, value in now.items() if value})
    old = _states(before)
    changes = {key: [old.get(key), now.get(key)] for key in {**old, **now}
               if (old.get(key) or None) != (now.get(key) or None)}
    edited = [field.fieldname for field in doc.meta.fields
              if field.fieldtype not in ("Section Break", "Column Break", "Tab Break", "HTML")
              and field.fieldname not in changes and doc.has_value_changed(field.fieldname)]
    if changes or edited:
        _write(doc, "State changed" if changes else "Edited", changes, edited,
               any(REASON_FIELD.search(name) and doc.get(name) for name in edited))


def record_delete(doc, method=None):
    _write(doc, "Deleted", {key: [value, None] for key, value in _states(doc).items() if value})


def refuse_self_approval(doc):
    """The person who prepared or submitted a record can never approve it."""
    if frappe.session.user in (doc.owner, doc.modified_by):
        frappe.throw(_("The person who prepared this record cannot approve it. Another authorized person must do it."),
                     frappe.PermissionError)
