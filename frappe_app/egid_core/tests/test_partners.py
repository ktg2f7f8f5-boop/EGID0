"""The company and the client never meet: staff read both directions, and contact details are stopped on the way."""
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from egid_core.api.v1 import messages, partners, requests
from egid_core.contact_filter import find_contacts
from egid_core.tests.owners import one_owner


class TestContactFilter(FrappeTestCase):
    def test_contact_details_are_found_in_every_form(self):
        for kind, texts in {
            "Phone Number": ("كلمني على 01012345678", "٠١٠ ١٢٣ ٤٥ ٦٧٨", "0-1-0-1-2-3-4-5-6-7-8", "+20 (10) 1234 5678", "0020 1012345678", "0224567890",
                             "رقمي 1012345678", "صفر واحد صفر واحد اتنين تلاتة أربعة خمسة", "zero one zero one two three four", "0\u200b10\u200b12345678"),
            "Email Address": ("a.b@example.com", "name (at) example (dot) com", "ابعتلي على جيميل", "me at Gmail"),
            "Link": ("https://example.test/x", "www.example.com", "شوف example.com", "wa.me/20100", "@my_page"),
            "Address": ("مقرنا في شارع التسعين", "عمارة رقم 12", "عنوان الشركة بجوار البنك", "12 Tahrir Street", "30.0444, 31.2357"),
        }.items():
            for text in texts:
                self.assertIn(kind, find_contacts(text), text)

    def test_ordinary_project_talk_is_not_blocked(self):
        for text in ("المساحة 2184.83 متر والسعر 12,500,000 جنيه", "التسليم 05/12/2026 الساعة 10:30", "1000000000 جنيه", "قطعة 18 في المنطقة الصناعية",
                     "نحتاج 3 مخازن بارتفاع 15 متر وقدرة 1000 ك.ف.أ", "Two or three weeks, 40-70% ratio", "القرار 493 لسنة 2023", "المدة من 2026-01-01 إلى 2026-12-31",
                     "العرض ساري 30 يوم. الدفع على 4 دفعات", "الأبعاد 59.54 و36.42 و60.05 و36.68"):
            self.assertEqual(find_contacts(text), [], text)

    def test_a_number_sent_in_parts_is_found(self):
        self.assertEqual(find_contacts("45678", ["010", "123"]), ["Phone Number"])
        self.assertEqual(find_contacts("45678", ["المساحة 010", "تمام"]), [])


class TestPartners(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, "Administrator")
        # The whole suite makes more accounts than Frappe allows in one hour; the live limit stays as it is.
        limit = patch.dict(frappe.local.conf, {"throttle_user_limit": 10000})
        limit.start()
        self.addCleanup(limit.stop)
        frappe.set_user("Administrator")
        for name, role in (("client", "EGID Client"), ("rival", "EGID Company"), ("manager", "EGID Project Manager"), ("second", "EGID Project Manager"),
                           ("verifier", "EGID Verification Officer"), ("owner", "EGID Owner"), ("broker", "EGID Brokerage Officer")):
            setattr(self, name, self._user(role))
        doc = frappe.new_doc("EGID Service Request")
        doc.update({"request_type": "Service Request", "subject": "Demo", "contact_name": "Synthetic Client Person", "requested_by": self.client,
                    "contact_email": "client@example.test", "status": "Received"})
        doc.name = "SR-" + frappe.generate_hash(length=8)
        doc.db_insert()
        self.request = doc.name
        self.company = self._company()
        self.account = frappe.db.get_value("EGID Partner Company", self.company, "account_user")
        self.assignment = self._assignment(self.company)

    def _user(self, role):
        user = frappe.get_doc({"doctype": "User", "email": f"partner-{frappe.generate_hash(length=10)}@example.test", "first_name": "Partner",
                               "user_type": "Website User" if role in ("EGID Client", "EGID Company") else "System User", "send_welcome_email": 0,
                               "enabled": 1, "roles": [{"role": role}]})
        before, frappe.flags.in_import = frappe.flags.in_import, True
        try:
            user.insert(ignore_permissions=True)
        finally:
            frappe.flags.in_import = before
        return user.name

    def _as(self, user, call, *args, **kwargs):
        frappe.set_user(user)
        return call(*args, **kwargs)

    def _denied(self, user, call, *args, **kwargs):
        frappe.set_user(user)
        with self.assertRaises(frappe.PermissionError):
            call(*args, **kwargs)

    def _refused(self, user, call, *args, **kwargs):
        frappe.set_user(user)
        with self.assertRaises(frappe.ValidationError):
            call(*args, **kwargs)

    def _company(self):
        mark = frappe.generate_hash(length=8)
        frappe.set_user(self.manager)
        doc = frappe.get_doc({"doctype": "EGID Partner Company", "company_name": f"Synthetic Supplier {mark}", "services": "Steel", "evidence_reference": "File 1",
                              "representative_name": "Synthetic Person", "representative_email": f"company-{mark}@example.test"}).insert()
        partners.submit_company(doc.name)
        self._denied(self.manager, partners.review_company, doc.name, "Active", "Mine")
        self._as(self.verifier, partners.review_company, doc.name, "Active", "Checked")
        return doc.name

    def _assignment(self, company):
        frappe.set_user(self.manager)
        doc = frappe.get_doc({"doctype": "EGID Company Assignment", "assignment_title": "Steel frame", "brief": "1000 m2 frame",
                              "service_request": self.request, "partner_company": company}).insert()
        partners.submit_assignment(doc.name)
        self._denied(self.manager, partners.decide_assignment, doc.name, "Approved")
        self._denied(self.account if hasattr(self, "account") else self.rival, partners.get_company_messages, doc.name)
        self._as(self.second, partners.decide_assignment, doc.name, "Approved")
        return doc.name

    def _client_sees(self):
        return [(row["from_company"], row["body"]) for row in self._as(self.client, messages.get_messages, self.request)["messages"]]

    def _company_sees(self):
        return [(row["from_egid"], row["body"], row["status"]) for row in self._as(self.account, partners.get_company_messages, self.assignment)["messages"]]

    def test_the_account_is_a_website_account_with_one_role(self):
        self.assertEqual(frappe.db.get_value("User", self.account, "user_type"), "Website User")
        self.assertEqual([role for role in frappe.get_roles(self.account) if role.startswith("EGID")], ["EGID Company"])
        for doctype in ("EGID Service Request", "EGID Company Message", "EGID Company Assignment", "EGID Partner Company", "EGID Request Message"):
            self.assertFalse(frappe.has_permission(doctype, "read", user=self.account), doctype)

    def test_company_reply_reaches_the_client_only_through_staff_and_without_a_name(self):
        name = self._as(self.account, partners.send_company_message, self.assignment, "Ready in 30 days")["name"]
        self.assertEqual(self._client_sees(), [])
        for user in (self.account, self.client, self.verifier, self.owner):
            self._denied(user, partners.pass_to_client, name)
        company_name = frappe.db.get_value("EGID Partner Company", self.company, "company_name")
        self._refused(self.manager, partners.pass_to_client, name, f"{company_name} is ready")
        self._refused(self.manager, partners.pass_to_client, name, "Call 01012345678")
        self._as(self.broker, partners.pass_to_client, name)
        self.assertEqual(self._client_sees(), [(True, "Ready in 30 days")])
        self.assertEqual(self._company_sees(), [(False, "Ready in 30 days", "Passed On")])
        self._refused(self.manager, partners.pass_to_client, name)

    def test_client_reply_reaches_the_company_only_through_staff_and_without_a_name(self):
        name = self._as(self.client, messages.send_message, self.request, "30 days is fine")["name"]
        self.assertEqual(self._company_sees(), [])
        for user in (self.account, self.client, self.owner):
            self._denied(user, partners.pass_to_company, name, self.assignment)
        self._refused(self.manager, partners.pass_to_company, name, self.assignment, "Synthetic client person agrees")
        self._as(self.manager, partners.pass_to_company, name, self.assignment)
        self.assertEqual(self._company_sees(), [(True, "30 days is fine", "Sent")])
        self.assertNotIn(self.request, frappe.as_json(self._as(self.account, partners.get_my_assignments)))

    def test_contact_details_are_blocked_kept_for_staff_and_reported(self):
        frappe.set_user("Administrator")
        role_only = self._user("EGID Owner")
        one_owner(self, self.owner)
        for sender, call, target, doctype in ((self.account, partners.send_company_message, self.assignment, "EGID Company Message"),
                                              (self.client, messages.send_message, self.request, "EGID Request Message")):
            answer = self._as(sender, call, target, "My number is ٠١٠١٢٣٤٥٦٧٨")
            self.assertEqual((answer["status"], answer["blocked"]), ("Blocked", ["Phone Number"]))
            self.assertTrue(answer["message"])
            told = lambda user: frappe.get_all("Notification Log", {"for_user": user, "document_type": doctype}, pluck="document_name")
            self.assertIn(answer["name"], told(self.manager))
            self.assertNotIn(answer["name"], told(self.owner))
            self._as(sender, call, target, "www.example.com")
            third = self._as(sender, call, target, "a@example.com")["name"]
            self.assertIn(third, told(self.owner))
            self.assertEqual(told(role_only), [])
        self.assertEqual((self._client_sees(), self._company_sees()), ([], []))
        self._refused(self.manager, partners.pass_to_client, frappe.db.get_value("EGID Company Message", {"assignment": self.assignment}))

    def test_official_replies_also_carry_no_contact_details(self):
        self._refused(self.manager, messages.write_reply, self.request, "Write to a@example.com")
        company_name = frappe.db.get_value("EGID Partner Company", self.company, "company_name")
        self._refused(self.manager, messages.write_reply, self.request, f"The company is {company_name}")

    def test_the_brief_never_shows_the_client(self):
        frappe.set_user(self.manager)
        other = self._company()
        for brief in ("For Synthetic Client Person", "Email client@example.test", "https://example.test"):
            frappe.set_user(self.manager)
            doc = frappe.get_doc({"doctype": "EGID Company Assignment", "assignment_title": "Steel", "brief": brief, "service_request": self.request, "partner_company": other})
            self.assertRaises(frappe.ValidationError, doc.insert)

    def test_another_company_and_a_suspended_company_are_refused(self):
        self._denied(self.rival, partners.get_my_assignments)
        other = frappe.db.get_value("EGID Partner Company", self._company(), "account_user")
        self.assertEqual(self._as(other, partners.get_my_assignments)["items"], [])
        self._denied(other, partners.get_company_messages, self.assignment)
        self._denied(other, partners.send_company_message, self.assignment, "Hello")
        self._denied(self.client, partners.get_company_messages, self.assignment)
        self._as(self.manager, partners.suspend_company, self.company, "Papers expired")
        self.assertNotIn("EGID Company", frappe.get_roles(self.account))
        self._denied(self.account, partners.get_company_messages, self.assignment)

    def test_closing_stops_the_conversation_and_records_cannot_be_edited(self):
        name = self._as(self.account, partners.send_company_message, self.assignment, "Hello")["name"]
        frappe.set_user("Administrator")
        doc = frappe.get_doc("EGID Company Message", name)
        doc.body = "Changed"
        self.assertRaises(frappe.PermissionError, doc.save)
        self.assertRaises(frappe.PermissionError, frappe.delete_doc, "EGID Company Message", name)
        self._refused(self.manager, partners.return_to_company, name, "")
        self._as(self.manager, partners.return_to_company, name, "Write the price")
        self._as(self.manager, partners.close_assignment, self.assignment, "Done")
        self._refused(self.account, partners.send_company_message, self.assignment, "Late")
        self.assertFalse(self._as(self.account, partners.get_company_messages, self.assignment)["open"])

    def test_a_store_request_goes_to_the_company_of_its_supplier(self):
        frappe.set_user("Administrator")
        supplier = f"Synthetic Supplier {frappe.generate_hash(length=6)}"
        product = f"EGID-PRD-{frappe.generate_hash(length=6)}"
        frappe.db.set_value("EGID Partner Company", self.company, "supplier", supplier)
        doc = frappe.new_doc("EGID Store Product")
        doc.update({"supplier": supplier, "title_ar": "منتج"})
        doc.name = product
        doc.db_insert()
        frappe.db.set_value("EGID Service Request", self.request, "store_product", product)
        self._as(self.manager, partners.close_assignment, self.assignment, "Replaced")
        self._denied(self.broker, partners.assign_request, self.request, "Supply", "Ten units")
        with patch("frappe.model.document.Document._validate_links"):
            result = self._as(self.manager, partners.assign_request, self.request, "Supply", "Ten units")
        row = frappe.db.get_value("EGID Company Assignment", result["name"], ["partner_company", "status"])
        self.assertEqual(row, (self.company, "Awaiting Approval"))
        frappe.db.set_value("EGID Service Request", self.request, "store_product", None)
        self._refused(self.manager, partners.assign_request, self.request, "Supply", "Ten units")

    def test_staff_follow_both_sides_in_one_window(self):
        self._as(self.client, messages.send_message, self.request, "First question")
        name = self._as(self.account, partners.send_company_message, self.assignment, "The answer")["name"]
        self._as(self.account, partners.send_company_message, self.assignment, "www.example.com")
        self._as(self.manager, partners.pass_to_client, name)
        for user in (self.manager, self.broker, self.owner, self.verifier):
            rows = self._as(user, partners.get_conversation, self.request)["messages"]
            self.assertEqual([(row["body"], row["status"]) for row in rows],
                             [("First question", "New"), ("The answer", "Passed On"), ("www.example.com", "Blocked")])
        for user in (self.client, self.account, self.rival):
            self._denied(user, partners.get_conversation, self.request)

    def test_a_company_asks_for_a_product_or_a_service_for_itself(self):
        def ask(user, kind, **values):
            return self._as(user, requests.create_service_request, kind, "Ten thousand units", "Contact Person", contact_email="a@example.test",
                            contact_data_consent=1, **values)["name"]

        name = ask(self.account, "Contract Manufacturing", company_name="Another Name", buyer_type="Individual")
        row = frappe.db.get_value("EGID Service Request", name, ["requested_by", "company_name", "buyer_type"])
        # The reviewed name is used, whatever the browser sends.
        self.assertEqual(row, (self.account, frappe.db.get_value("EGID Partner Company", self.company, "company_name"), "Company"))
        self.assertEqual([item.name for item in self._as(self.account, partners.get_my_assignments)["requests"]], [name])
        self._as(self.account, messages.send_message, name, "When can it start?")
        self._denied(self.client, messages.get_messages, name)
        self._refused(self.account, requests.create_service_request, "Industrial Opportunity", "x", "x", contact_email="a@example.test", contact_data_consent=1)
        self._denied(self.rival, requests.create_service_request, "Supply Request", "x", "x", contact_email="a@example.test", contact_data_consent=1)
        # It is the client of this request, so another company answers it.
        self._refused(self.manager, partners.assign_request, name, "Units", "Ten thousand units", self.company)
        other = self._company()
        self.assertTrue(self._as(self.manager, partners.assign_request, name, "Units", "Ten thousand units", other)["name"])

        personal = ask(self.client, "Supply Request", buyer_type="Individual")
        self.assertEqual(frappe.db.get_value("EGID Service Request", personal, "buyer_type"), "Individual")
        frappe.set_user(self.client)
        with self.assertRaises(frappe.ValidationError):
            ask(self.client, "Supply Request", buyer_type="Company")
