"""Customers and supplier data: one person prepares, another checks, another decides, and the server alone writes to ERPNext."""
import frappe
from frappe import _
from frappe.utils import add_days, cint, now_datetime

from egid_core.api.v1.contracting import _decision, _different, _load, _reason
from egid_core.master_data import FLAG
from egid_core.security import (
    require_finance_operator,
    require_owner_approver,
    require_project_manager,
    require_verification_officer,
)
from egid_core.workflow_flags import preserve_workflow_flags

CUSTOMER, SUPPLIER = "EGID Customer Request", "EGID Supplier Change"
OLD_FIELDS = {"old_account": "name", "old_bank": "bank", "old_iban": "iban", "old_account_no": "bank_account_no", "old_branch_code": "branch_code"}


def _save(doc, **values):
    doc.update(values)
    with preserve_workflow_flags("egid_contracting_action"):
        doc.save(ignore_permissions=True)
    return {"name": doc.name, "status": doc.status}


def _wait_for(subject, doctype, field, name):
    """Two decisions about one client or one supplier wait here for each other, before either holds its own record."""
    frappe.db.get_value(subject, frappe.db.get_value(doctype, str(name or ""), field) or "", "name", for_update=True)


@frappe.whitelist(methods=["POST"])
def submit_customer(name):
    user = require_project_manager("customer_request_submit")
    doc = _load(CUSTOMER, name, "Draft", "Rejected")
    doc.check()
    return _save(doc, status="Awaiting Review", submitted_by=user, decided_by=None, decided_on=None, decision_note=None)


@frappe.whitelist(methods=["GET"])
def similar_customers(name):
    """Customers with the same name, so that finance links one instead of making a second."""
    require_finance_operator("customer_request_review")
    doc = frappe.get_doc(CUSTOMER, str(name or ""))
    return _similar(doc.customer_name)


def _similar(customer_name):
    return frappe.get_all("Customer", {"customer_name": (customer_name or "").strip()}, ["name", "customer_name"], limit=20)


@frappe.whitelist(methods=["POST"])
def decide_customer(name, decision, note, existing_customer=None, not_the_same=0):
    user = require_finance_operator("customer_request_decision")
    _wait_for("User", CUSTOMER, "client_user", name)
    doc = _load(CUSTOMER, name, "Awaiting Review")
    _different(user, doc.owner, doc.submitted_by)
    values = {"status": _decision(decision, "Approved", "Rejected"), "decided_by": user, "decided_on": now_datetime(), "decision_note": _reason(note)}
    if decision == "Approved":
        doc.check(for_update=True)
        values["erpnext_customer"] = _customer(doc, existing_customer, cint(not_the_same))
    return _save(doc, **values)


def _customer(doc, existing, not_the_same):
    if existing:
        if not frappe.db.get_value("Customer", existing, "name", for_update=True):
            frappe.throw(_("This customer was not found."))
        if frappe.db.get_value(CUSTOMER, {"erpnext_customer": existing, "status": "Approved"}, for_update=True):
            frappe.throw(_("This customer already belongs to another client."))
        return existing
    if not not_the_same and _similar(doc.customer_name):
        frappe.throw(_("A customer with this name exists. Choose it, or confirm that it is someone else."))
    with preserve_workflow_flags(FLAG):
        return frappe.get_doc({"doctype": "Customer", "customer_name": doc.customer_name.strip(), "customer_type": doc.customer_type}).insert(ignore_permissions=True).name


def _present(doc, for_update=False):
    """What the supplier has now."""
    tax = frappe.db.get_value("Supplier", doc.supplier, "tax_id", for_update=for_update)
    account = frappe.db.get_value("Bank Account", {"party_type": "Supplier", "party": doc.supplier, "disabled": 0},
                                  list(OLD_FIELDS.values()), as_dict=True, order_by="is_default desc, creation desc", for_update=for_update) or {}
    return {"old_tax_id": tax or None, **{field: account.get(source) or None for field, source in OLD_FIELDS.items()}}


@frappe.whitelist(methods=["POST"])
def submit_supplier_change(name):
    user = require_finance_operator("supplier_change_submit")
    _wait_for("Supplier", SUPPLIER, "supplier", name)
    doc = _load(SUPPLIER, name, "Draft")
    doc.check()
    now = _present(doc, for_update=True)
    waiting = frappe.db.get_value(SUPPLIER, {"supplier": doc.supplier, "status": ["like", "Awaiting%"], "name": ["!=", doc.name]}, for_update=True)
    if waiting:
        frappe.throw(_("Another change for this supplier is waiting: {0}.").format(waiting))
    return _save(doc, status="Awaiting Review", submitted_by=user, submitted_on=now_datetime(), **now)


def _trusted(doc):
    """Numbers on contacts that nobody touched since well before the request. A number that came with the request is never one."""
    days = max(cint(frappe.conf.get("egid_trusted_contact_days")) or 30, 1)
    linked = frappe.get_all("Dynamic Link", {"link_doctype": "Supplier", "link_name": doc.supplier, "parenttype": "Contact"}, pluck="parent", limit=0)
    contacts = frappe.get_all("Contact", {"name": ["in", linked or [""]], "modified": ["<", add_days(doc.creation, -days)]}, ["name", "full_name"], limit=0)
    rows = frappe.get_all("Contact Phone", {"parenttype": "Contact", "parent": ["in", [row.name for row in contacts] or [""]]}, ["parent", "phone"], limit=0)
    names = {row.name: row.full_name for row in contacts}
    return [{"contact": row.parent, "person": names[row.parent], "number": row.phone} for row in rows if row.phone]


@frappe.whitelist(methods=["GET"])
def trusted_numbers(name):
    require_verification_officer("supplier_change_review")
    doc = frappe.get_doc(SUPPLIER, str(name or ""))
    return _trusted(doc) if doc.status == "Awaiting Review" else []


@frappe.whitelist(methods=["POST"])
def review_supplier_change(name, result, note, number=None, exception_reason=None, exception_evidence=None):
    """The officer calls a number that we already had, never the one in the request."""
    user = require_verification_officer("supplier_change_review")
    doc = _load(SUPPLIER, name, "Awaiting Review")
    _different(user, doc.owner, doc.submitted_by)
    values = {"reviewed_by": user, "reviewed_on": now_datetime(), "review_note": _reason(note)}
    if _decision(result, "Confirmed", "Refused", "Number Unreachable") == "Refused":
        return _save(doc, status="Rejected", **values)
    trusted = _trusted(doc)
    if result == "Confirmed":
        match = next((row for row in trusted if row["number"] == (number or "").strip()), None)
        if not match:
            frappe.throw(_("Choose a number that was recorded well before this request."))
        return _save(doc, status="Awaiting Owner", verified_through="Recorded Number", trusted_contact=match["contact"], trusted_number=match["number"], **values)
    return _save(doc, status="Awaiting Second Review", verified_through="Exception", exception_reason=_reason(exception_reason),
                 exception_evidence=_reason(exception_evidence), **values)


@frappe.whitelist(methods=["POST"])
def confirm_supplier_exception(name, decision, note):
    """When the old number does not answer, a second person from another department has to agree first."""
    user = require_project_manager("supplier_change_second_review")
    doc = _load(SUPPLIER, name, "Awaiting Second Review")
    _different(user, doc.owner, doc.submitted_by, doc.reviewed_by)
    return _save(doc, status="Awaiting Owner" if _decision(decision, "Approved", "Rejected") == "Approved" else "Rejected",
                 second_reviewed_by=user, second_reviewed_on=now_datetime(), second_review_note=_reason(note))


@frappe.whitelist(methods=["POST"])
def decide_supplier_change(name, decision, note):
    user = require_owner_approver("supplier_change_decision")
    _wait_for("Supplier", SUPPLIER, "supplier", name)
    doc = _load(SUPPLIER, name, "Awaiting Owner")
    _different(user, doc.owner, doc.submitted_by, doc.reviewed_by, doc.second_reviewed_by)
    values = {"decided_by": user, "decided_on": now_datetime(), "decision_note": _reason(note)}
    if _decision(decision, "Approved", "Rejected") == "Rejected":
        return _save(doc, status="Rejected", **values)
    doc.check()
    if any((doc.get(field) or None) != value for field, value in _present(doc, for_update=True).items()):
        frappe.throw(_("The supplier's data changed after this request. Reject it and write a new one."))
    return _save(doc, status="Applied", applied_account=_apply(doc), **values)


def _apply(doc):
    with preserve_workflow_flags(FLAG):
        if doc.change_type == "Tax Number":
            supplier = frappe.get_doc("Supplier", doc.supplier)
            supplier.tax_id = doc.new_tax_id
            supplier.save(ignore_permissions=True)
            return None
        # Every older account of the supplier closes, so nobody pays it by mistake. It stays readable.
        for (name,) in frappe.db.get_values("Bank Account", {"party_type": "Supplier", "party": doc.supplier, "disabled": 0}, "name", for_update=True):
            old = frappe.get_doc("Bank Account", name)
            old.disabled = 1
            old.save(ignore_permissions=True)
        return frappe.get_doc({
            "doctype": "Bank Account", "account_name": f"{doc.new_account_name.strip()} {doc.name}", "bank": doc.new_bank, "party_type": "Supplier",
            "party": doc.supplier, "iban": doc.new_iban, "bank_account_no": doc.new_account_no, "branch_code": doc.new_branch_code, "is_default": 1,
        }).insert(ignore_permissions=True).name
