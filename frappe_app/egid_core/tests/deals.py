"""How the tests bring a signed contract to a deal, and how somebody else confirms it. How that is attacked is in deal_attack_acceptance."""
import frappe

DEAL = "EGID Brokerage Deal"


def _pdf():
    from io import BytesIO

    from pypdf import PdfWriter

    page, out = PdfWriter(), BytesIO()
    page.add_blank_page(200, 200)
    page.add_metadata({"/Title": "Synthetic contract " + frappe.generate_hash()})  # each one has another content
    page.write(out)
    return out.getvalue()


def paper(deal):
    """A private file of the deal, as the broker uploads it."""
    return frappe.get_doc({"doctype": "File", "file_name": f"contract-{frappe.generate_hash(length=6)}.pdf", "is_private": 1, "attached_to_doctype": DEAL, "attached_to_name": deal,
                           "content": _pdf()}).insert(ignore_permissions=True).file_url


def read_from_contract(deal):
    """What whoever confirms writes down."""
    row = frappe.db.get_value(DEAL, deal, ["agreement_reference", "agreed_amount", "currency", "contract_hash"], as_dict=True)
    return dict(name=deal, agreement_reference=row.agreement_reference, amount=row.agreed_amount, currency=row.currency, contract_hash=row.contract_hash)
