"""Asset requests, viewings, contract texts and the editable public lists."""
import frappe
from frappe.utils import add_days, add_to_date, now_datetime, nowdate

from egid_core import site_content as store
from egid_core.api.v1 import assets, brokerage, documents, projects, requests
from egid_core.api.v1 import site_content as content_api
from egid_core.tests.test_stage4_crm_opportunities import TestStage4CRMOpportunities as Base, _ensure_test_user


class TestDayOneBrokerage(Base):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        frappe.set_user("Administrator")
        cls.owner_user = _ensure_test_user("dayone.owner@egid.test", "Day One Owner", "EGID Owner")
        cls.manager_user = _ensure_test_user("dayone.manager@egid.test", "Day One Manager", "EGID Project Manager")

    def setUp(self):
        super().setUp()
        self.addCleanup(store.clear_payload)

    def _ask(self, asset, **values):
        frappe.set_user(self.client_a)
        return assets.submit_inquiry(**{
            "asset": asset, "subject": "Viewing", "contact_name": "Client A", "contact_phone": "+201000000000",
            "contact_data_consent": 1, "inquiry_kind": "Viewing", "preferred_date": add_days(nowdate(), 3),
            "preferred_contact_window": "19:00–22:00", **values})["name"]

    def _viewing(self, suffix):
        asset = self._create_published_asset(suffix)
        name = self._ask(asset)
        frappe.set_user(self.broker_user)
        case = brokerage.open_case_from_inquiry(name, "Purchase")
        brokerage.qualify_brokerage_case(case["name"], "Checked")
        viewing = frappe.get_doc({
            "doctype": "EGID Brokerage Viewing", "viewing_reference": frappe.generate_hash(length=8), "brokerage_case": case["name"],
            "industrial_asset": asset, "client": self.client_a, "scheduled_at": add_days(nowdate(), 3), "status": "Scheduled",
        }).insert()
        return case, viewing

    def test_viewing_request_reaches_staff_and_its_own_client_only(self):
        name = self._ask(self._create_published_asset("ask"))
        row = next(row for row in projects.get_my_egid_portal_overview()["inquiries"] if row.name == name)
        self.assertEqual((row.inquiry_kind, row.preferred_contact_window), ("Viewing", "19:00–22:00"))
        frappe.set_user("Administrator")
        told = frappe.get_all("Notification Log", {"document_type": "EGID Asset Inquiry", "document_name": name}, pluck="for_user")
        self.assertIn(self.broker_user, told)
        self.assertIn(self.client_a, told)
        frappe.set_user(self.client_b)
        self.assertNotIn(name, [row.name for row in projects.get_my_egid_portal_overview()["inquiries"]])

    def test_unknown_kinds_windows_and_past_dates_are_refused(self):
        asset = self._create_published_asset("bad")
        for values in ({"inquiry_kind": "Payment"}, {"preferred_contact_window": "10:00–12:00"}, {"preferred_date": add_days(nowdate(), -1)}):
            with self.subTest(values):
                self.assertRaises(frappe.ValidationError, self._ask, asset, **values)

    def test_case_opens_once_and_only_by_brokerage(self):
        name = self._ask(self._create_published_asset("case"))
        for user in (self.client_a, self.manager_user):
            frappe.set_user(user)
            self.assertRaises(frappe.PermissionError, brokerage.open_case_from_inquiry, name, "Purchase")
        frappe.set_user(self.broker_user)
        first = brokerage.open_case_from_inquiry(name, "Purchase")
        self.assertEqual(brokerage.open_case_from_inquiry(name, "Purchase"), {"name": first["name"], "created": False})
        self.assertEqual(frappe.db.get_value("EGID Brokerage Case", first["name"], "client"), self.client_a)

    def test_viewing_record_is_complete_then_confirmed_by_its_client(self):
        _case, viewing = self._viewing("viewing")
        brokerage.transition_viewing(viewing.name, "Confirmed")
        self.assertRaises(frappe.ValidationError, brokerage.transition_viewing, viewing.name, "Completed")
        viewing.reload()
        viewing.update({"egid_representative": self.broker_user, "attendees": "Client A, buyer"}).save()
        frappe.set_user(self.client_a)
        self.assertRaises(frappe.ValidationError, brokerage.acknowledge_viewing, viewing.name)
        frappe.set_user(self.broker_user)
        brokerage.transition_viewing(viewing.name, "Completed")
        self.assertRaises(frappe.PermissionError, brokerage.acknowledge_viewing, viewing.name)
        frappe.set_user(self.client_b)
        self.assertRaises(frappe.PermissionError, brokerage.acknowledge_viewing, viewing.name)
        frappe.set_user(self.client_a)
        self.assertTrue(brokerage.acknowledge_viewing(viewing.name)["client_acknowledged_on"])
        frappe.set_user(self.broker_user)
        viewing.reload()
        viewing.attendees = "Someone else"
        self.assertRaises(frappe.ValidationError, viewing.save)

    def _template(self, body, kind="Owner Mandate"):
        frappe.set_user(self.manager_user)
        return frappe.get_doc({"doctype": "EGID Document Template", "template_title": "Test", "template_type": kind,
                               "template_version": "1", "body": body}).insert()

    def test_contract_text_needs_the_owner_and_a_finished_text(self):
        unfinished = self._template("<p>[to be completed]</p>")
        ready = self._template("<p>Finished text</p>")
        self.assertRaises(frappe.PermissionError, documents.approve_template, ready.name, "Lawyer")
        ready.status = "Approved"
        self.assertRaises(frappe.PermissionError, ready.save)
        frappe.set_user(self.owner_user)
        self.assertRaises(frappe.ValidationError, documents.approve_template, unfinished.name, "Lawyer")
        self.assertRaises(frappe.ValidationError, documents.approve_template, ready.name, " ")
        documents.approve_template(ready.name, "Lawyer")
        frappe.set_user(self.manager_user)
        ready.reload()
        ready.body = "Changed"
        self.assertRaises(frappe.ValidationError, ready.save)

    def test_mandate_names_the_payer_and_keeps_the_approved_text(self):
        case, viewing = self._viewing("mandate")
        template = self._template("<p>Agreed wording</p>")
        frappe.set_user(self.broker_user)
        mandate = self._create_mandate(case["name"], viewing.industrial_asset)
        mandate.contract_text = "<p>Wording typed by hand</p>"
        self.assertRaises(frappe.PermissionError, mandate.save)
        mandate.reload()
        mandate.db_set("commission_payer", None)
        self.assertRaises(frappe.ValidationError, brokerage.submit_mandate, mandate.name)
        mandate.reload()
        mandate.update({"commission_payer": "Owner or Lessor", "document_template": template.name}).save()
        mandate.db_set("disposal_right_note", None)
        self.assertRaises(frappe.ValidationError, brokerage.submit_mandate, mandate.name)
        mandate.reload()
        mandate.update({"disposal_right_note": "Synthetic check"}).save()
        self.assertIn("غير صالحة للتوقيع", frappe.get_print("EGID Brokerage Mandate", mandate.name, "EGID Mandate Contract"))
        brokerage.submit_mandate(mandate.name)
        frappe.set_user(self.client_a)
        self.assertNotIn(mandate.name, [row.name for row in projects.get_my_egid_portal_overview()["mandates"]])
        frappe.set_user(self.sysmgr_user)
        self.assertRaises(frappe.ValidationError, brokerage.approve_mandate, mandate.name)
        frappe.set_user(self.owner_user)
        documents.approve_template(template.name, "Lawyer")
        frappe.set_user(self.sysmgr_user)
        brokerage.approve_mandate(mandate.name)
        frappe.set_user(self.broker_user)
        page = frappe.get_print("EGID Brokerage Mandate", mandate.name, "EGID Mandate Contract")
        self.assertIn("Agreed wording", page)
        for user, shown in ((self.client_a, True), (self.client_b, False)):
            frappe.set_user(user)
            self.assertEqual(mandate.name in [row.name for row in projects.get_my_egid_portal_overview()["mandates"]], shown)
        frappe.set_user(self.broker_user)
        self.assertNotIn("غير صالحة للتوقيع", page)
        self.assertIn("غير صالحة للتوقيع", frappe.get_print("EGID Brokerage Viewing", viewing.name, "EGID Viewing Record"))

    def test_public_lists_can_be_added_edited_and_deleted(self):
        def shown():
            return {row.name: row for row in store.build_payload()["items"]}
        frappe.set_user(self.manager_user)
        item = frappe.get_doc({"doctype": "EGID Site Item", "kind": "Glossary Term", "title_ar": "مصطلح", "title_en": "Term",
                               "details_ar": "شرح", "published": 1}).insert()
        self.assertEqual(shown()[item.name].review_status, "Under Review")
        item.review_status = "Approved"
        self.assertRaises(frappe.PermissionError, item.save)
        self.assertRaises(frappe.PermissionError, content_api.approve_item, item.name)
        frappe.set_user(self.owner_user)
        content_api.approve_item(item.name)
        frappe.set_user(self.manager_user)
        item.reload()
        item.update({"details_ar": "شرح جديد"}).save()
        self.assertEqual((shown()[item.name].details_ar, shown()[item.name].review_status), ("شرح جديد", "Under Review"))
        item.delete()
        self.assertNotIn(item.name, shown())
        frappe.set_user(self.client_a)
        self.assertRaises(frappe.PermissionError, frappe.get_doc(
            {"doctype": "EGID Site Item", "kind": "Service", "title_ar": "x", "title_en": "x"}).insert, ignore_permissions=True)

    def test_legal_page_stays_hidden_until_it_is_complete(self):
        frappe.set_user(self.manager_user)
        page = frappe.get_doc({"doctype": "EGID Site Item", "kind": "Information Page", "item_key": "test-page", "title_ar": "صفحة",
                               "title_en": "Page", "details_ar": "العنوان: [يُستكمل]"}).insert()
        page.published = 1
        self.assertRaises(frappe.ValidationError, page.save)
        page.reload()
        page.update({"details_ar": "العنوان: القاهرة", "published": 1}).save()
        twin = frappe.copy_doc(page)
        self.assertRaises(frappe.ValidationError, twin.insert)

    def test_a_client_can_complain_and_ask_about_personal_data(self):
        frappe.set_user(self.client_a)
        for kind in ("Complaint", "Personal Data Request"):
            made = requests.create_service_request(kind, "Subject", "Client A", contact_phone="+201000000000", contact_data_consent=1)
            self.assertEqual(made["request_type"], kind)

    def _request(self, kind="Service Request", user=None):
        frappe.set_user(user or self.client_a)
        return requests.create_service_request(kind, "Subject", "Client", contact_phone="+201000000000", contact_data_consent=1)["name"]

    def test_client_cancels_only_an_own_request_before_review(self):
        name = self._request()
        frappe.set_user(self.client_b)
        self.assertRaises(frappe.PermissionError, requests.cancel_service_request, name)
        frappe.set_user(self.manager_user)
        self.assertRaises(frappe.PermissionError, requests.cancel_service_request, name)
        frappe.set_user(self.client_a)
        self.assertEqual(requests.cancel_service_request(name)["status"], "Cancelled")
        self.assertRaises(frappe.ValidationError, requests.cancel_service_request, name)
        started = self._request("Expert or Supplier Application")
        frappe.set_user(self.manager_user)
        self.assertRaises(frappe.ValidationError, requests.transition_service_request, name, "Under Review")
        requests.transition_service_request(started, "Under Review")
        frappe.set_user(self.client_a)
        self.assertRaises(frappe.ValidationError, requests.cancel_service_request, started)

    def test_reminders_are_sent_once(self):
        from egid_core import reminders
        name = self._request("Consultation")
        frappe.set_user("Administrator")
        start = add_to_date(now_datetime(), minutes=10)
        frappe.get_doc("EGID Service Request", name).db_set(
            {"consultation_appointment_status": "Confirmed", "requested_consultation_datetime": start})
        licence = frappe.get_doc({"doctype": "EGID License Compliance Record", "license_subject": "Synthetic", "status": "Approved",
                                  "expiry_date": add_days(nowdate(), 20)})
        licence.flags.name_set = True
        licence.name = "EGID-LIC-REMINDER-TEST"
        licence.db_insert()

        def told(doctype, record):
            return frappe.get_all("Notification Log", {"document_type": doctype, "document_name": record}, pluck="for_user")
        earlier = told("EGID Service Request", name).count(self.client_a)
        for _round in range(2):
            reminders.consultation_start()
            reminders.licence_expiry()
        self.assertEqual(told("EGID Service Request", name).count(self.client_a) - earlier, 1)
        self.assertEqual(told("EGID License Compliance Record", licence.name).count(self.manager_user), 1)
        reminders.licence_expiry(add_days(nowdate(), 14))
        self.assertEqual(told("EGID License Compliance Record", licence.name).count(self.manager_user), 2)

    def test_official_links_must_be_secure(self):
        frappe.set_user(self.manager_user)
        for link in ("http://example.test", "javascript:alert(1)", 'https://example.test/" onclick="x'):
            with self.subTest(link):
                self.assertRaises(frappe.ValidationError, frappe.get_doc({"doctype": "EGID Site Item", "kind": "Government Body",
                    "title_ar": "جهة", "title_en": "Body", "link_url": link}).insert)

    def test_every_rate_can_have_its_own_draft_policy(self):
        frappe.set_user(self.sysmgr_user)
        rows = [frappe.get_doc({
            "doctype": "EGID Finance Policy", "policy_code": frappe.generate_hash(length=8), "policy_name": "Test rate", "policy_version": 1,
            "policy_basis": basis, "policy_value": value, "effective_from": nowdate()}).insert()
            for basis, value in (("Percentage", 1), ("Rent Months", 0.5))]
        self.assertEqual({row.status for row in rows}, {"Draft"})
        self.assertEqual(len({row.name for row in rows}), 2)

    def test_the_desk_tile_is_for_staff_only(self):
        from egid_core.permissions import can_open_desk_app
        for user, allowed in ((self.broker_user, True), (self.client_a, False)):
            frappe.set_user(user)
            self.assertEqual(can_open_desk_app(), allowed)


# The inherited suite already runs in its own module.
for _name in [name for name in dir(Base) if name.startswith("test_")]:
    if _name not in vars(TestDayOneBrokerage):
        setattr(TestDayOneBrokerage, _name, None)
del Base
