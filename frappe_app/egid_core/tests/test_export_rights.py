"""Which kinds of record stay on the site, compared with what is installed. A new kind that holds people or clients is noticed here."""
from unittest.mock import Mock, patch

import frappe
from frappe.tests.utils import FrappeTestCase

from egid_core import export_rights as rights
from egid_core.permissions import ERP_FINANCIAL_REPORT_DOCTYPES
from egid_core.refusals import MONEY

CLIENTS = {"Customer", "Lead", "Opportunity", "Prospect", "CRM Lead", "CRM Deal", "CRM Organization", "Contact"}
# Read one by one: settings and goods where a client is an exception, purchasing, staff, and mail settings.
HARMLESS = {
    "Coupon Code", "POS Profile", "Pricing Rule", "Promotional Scheme", "Tax Rule", "Item Price", "Production Plan", "Company", "Employee", "Purchase Receipt", "Request for Quotation", "Warehouse", "ToDo", "Email Account", "Email Queue",
    "Email Rule", "Notification", "Custom DocPerm", "Subcontracting Order", "Subcontracting Receipt", "Process Statement Of Accounts", "Item", "Stock Entry", "Quality Inspection"}


class TestExportRights(FrappeTestCase):
    def test_every_kind_with_people_or_clients_is_known(self):
        new = []
        for kind in frappe.get_all("DocType", {"istable": 0, "issingle": 0, "is_virtual": 0}, pluck="name"):
            fields = frappe.get_meta(kind).fields
            about = any(field.fieldtype == "Link" and field.options in CLIENTS or field.fieldtype == "Data" and field.options in ("Phone", "Email") for field in fields)
            if about and not rights.stays(kind) and kind not in HARMLESS and kind not in MONEY and kind not in ERP_FINANCIAL_REPORT_DOCTYPES and frappe.get_meta(kind).module != "Accounts":
                new.append(kind)
        self.assertEqual(new, [])

    def test_a_line_counts_as_its_record(self):
        self.assertEqual([rights.stays(kind) for kind in ("Contact Email", "Contact Phone", "EGID Project", "EGID Service Request", "EGID Brokerage Deal")], [True] * 5)
        self.assertEqual([rights.stays(kind) for kind in ("Dynamic Link", "Sales Taxes and Charges")], [True] * 2)  # their own part of the site is another one, what they stand in is a contact and an offer
        self.assertEqual([rights.stays(kind) for kind in ("ToDo", "Item", "EGID Document Template", "EGID Site Item", "EGID Service Catalog Item", None)], [False] * 6)

    def test_the_table_of_rights_says_the_same(self):
        kinds = frappe.get_all("DocPerm", {"role": rights.ADMIN, "export": 1, "parent": ["like", "EGID %"]}, pluck="parent")
        self.assertEqual([kind for kind in kinds if rights.stays(kind)], [])

    def test_what_a_list_and_a_report_are_made_of(self):
        self.assertIn("Contact", rights.behind("ToDo", ["`tabToDo`.`name`", "`tabContact`.`email_id`"]))
        self.assertIn("Customer", rights.behind("Item Price", ["customer.mobile_no"]))
        self.assertIn("Customer", rights.behind("Item Price", "`customer`.`mobile_no`"))
        self.assertEqual(rights.behind("ToDo", ["`tabToDo`.`name`"]), {"ToDo"})
        self.assertEqual(rights.of_columns(["Client:Link/Customer:120", {"fieldtype": "Link", "options": "Lead"}, {"doctype": "Contact", "fieldname": "email_id"}, "Total:Currency"]), {"Customer", "Lead", "Contact"})
        first = frappe.get_doc({"doctype": "Report", "report_name": "EGID T " + frappe.generate_hash(length=8), "report_type": "Report Builder", "ref_doctype": "Contact", "is_standard": "No", "module": "Core"}).insert(ignore_permissions=True)
        second = frappe.get_doc({"doctype": "Report", "report_name": "EGID T " + frappe.generate_hash(length=8), "report_type": "Custom Report", "ref_doctype": "ToDo", "reference_report": first.name, "is_standard": "No", "module": "Core"}).insert(ignore_permissions=True)
        self.assertIn("Contact", rights.of_report(second.name))

    def test_a_report_about_something_else_that_shows_clients(self):
        """Frappe asks about the record that the report names. Here that is a task, and what the report shows is a client."""
        report = frappe.get_doc({"doctype": "Report", "report_name": "EGID T " + frappe.generate_hash(length=8), "report_type": "Report Builder", "ref_doctype": "ToDo", "is_standard": "No", "module": "Core",
                                 "json": frappe.as_json({"fields": [["name", "ToDo"], ["email_id", "Contact"]]})}).insert(ignore_permissions=True).name
        shown, added = [{"fieldtype": "Link", "options": "Customer"}], frappe.as_json([{"doctype": "Contact", "fieldname": "email_id"}])
        plain = frappe._dict(report_name="Synthetic", custom_columns=None)
        for administers in (True, False):
            made = Mock(return_value="a file")
            ways = {"the report": lambda: rights._report(made)(frappe._dict(report_name=report), {}), "a column that was added": lambda: rights._report(made)(frappe._dict(plain, custom_columns=added), {}),
                    "what the answer shows": lambda: rights._columns(made)(frappe._dict(columns=shown))}
            with patch.object(rights, "administers", return_value=administers):
                for label, way in ways.items():
                    with self.subTest(label, administers=administers):
                        if administers:
                            self.assertRaises(frappe.PermissionError, way)
                        else:
                            self.assertEqual(way(), "a file")
            self.assertEqual(made.called, not administers)

    def both(self, ways, kept):
        """Each way as an administrator of accounts and as anybody else. What is kept is refused to the first only."""
        for administers in (True, False):
            with patch.object(rights, "administers", return_value=administers):
                for label, way in ways.items():
                    with self.subTest(label, administers=administers):
                        if administers and label in kept:
                            self.assertRaises(frappe.PermissionError, way)
                        else:
                            try:
                                way()
                            except frappe.PermissionError:
                                self.fail("refused")

    def test_many_records_printed_into_one_file(self):
        """At the door and in the worker. One record is not many."""
        made, name = Mock(return_value=2), "frappe.utils.print_format._download_multi_pdf"
        ask = {"door": rights._many(made), "worker": lambda doctype, name_: rights.guard_job(name, {"doctype": doctype, "name": name_})}
        many = {"one kind": ("Contact", '["a", "b"]'), "a list and no text": ("Contact", ["a", "b"]), "two kinds": ({"Contact": ["a"], "ToDo": ["b"]}, "x"), "nobody knows how many": ("Contact", None)}
        few = {"one record": ("Contact", '["a"]'), "one record by kinds": ({"Contact": ["a"]}, "x"), "tasks": ("ToDo", '["a", "b"]')}
        ways = {f"{place}: {label}": (lambda way=way, what=what: way(*what)) for place, way in ask.items() for label, what in {**many, **few}.items()}
        self.both(ways, {f"{place}: {label}" for place in ask for label in many})
        with patch.object(rights, "administers", return_value=True):
            rights.guard_job("frappe.utils.print_format.other", {"doctype": "Contact", "name": ["a", "b"]})
        self.assertIn("egid_core.export_rights.guard_job", frappe.get_hooks("before_job"))

    def test_a_report_as_a_pdf(self):
        report = frappe.get_doc({"doctype": "Report", "report_name": "EGID T " + frappe.generate_hash(length=8), "report_type": "Report Builder", "ref_doctype": "Contact", "is_standard": "No", "module": "Core"}).insert(ignore_permissions=True).name
        answer = lambda *columns: rights._run(Mock(return_value=frappe._dict(columns=list(columns))))
        added = frappe.as_json([{"doctype": "Contact", "fieldname": "email_id"}])
        ways = {"of clients": lambda: answer()(report), "a column added": lambda: answer()("Synthetic", custom_columns=added), "a column of the answer": lambda: answer("Client:Link/Customer:120")("Synthetic"),
                "of something else": lambda: answer("Total:Currency")("Synthetic")}
        self.both(ways, {"of clients", "a column added", "a column of the answer"})

    def test_the_answer_of_a_record_as_a_file(self):
        made = Mock()
        with patch.object(frappe.local, "response", frappe._dict(docs=[frappe._dict(doctype="ToDo")])):
            self.both({"any answer": lambda: rights._answer(made)([["x"]], "ToDo")}, {"any answer"})
        self.assertEqual(made.call_count, 1)

    def test_many_files_in_one(self):
        task = frappe.get_doc({"doctype": "ToDo", "description": "x"}).insert(ignore_permissions=True)
        contact = frappe.get_doc({"doctype": "Contact", "first_name": "EGID T"}).insert(ignore_permissions=True)
        file = lambda private, to=None: frappe.get_doc({"doctype": "File", "file_name": f"{frappe.generate_hash(length=8)}.txt", "content": frappe.generate_hash(length=8), "is_private": private,
                                                        **({"attached_to_doctype": to.doctype, "attached_to_name": to.name} if to else {})}).insert(ignore_permissions=True).name
        pictures, of_client, private = [file(0), file(0, task)], file(0, contact), file(1)
        zipped = rights._zip(Mock())
        self.both({"private ones": lambda: zipped([private, pictures[0]]), "of a client": lambda: zipped([of_client, pictures[0]]), "one": lambda: zipped([private]), "the same one twice": lambda: zipped([private, private]),
                   "pictures": lambda: zipped(pictures)}, {"private ones", "of a client"})
