"""The 14 approval steps of an asset, city details, the excluded state, the log seals and the new reminders."""
import frappe
from frappe.twofactor import set_default
from frappe.tests.utils import FrappeTestCase
from frappe.utils import now_datetime

from egid_core import asset_steps, classification, log_seal, reminders
from egid_core.api.v1 import assets, requests
from egid_core.tests.asset_approval import approve, staff
from egid_core.tests.owners import one_owner


class TestAssetSteps(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, "Administrator")
        frappe.set_user("Administrator")
        self.client = staff("EGID Client")
        self.verifier = staff("EGID Verification Officer")
        frappe.set_user(self.client)
        self.asset = assets.submit_asset(asset_title="Steps", asset_type="Factory", city="Steps City", area_sqm=1000)["name"]
        frappe.set_user(self.verifier)
        assets.review_asset(asset=self.asset, decision="Verified", notes="Synthetic")

    def _results(self):
        doc = frappe.get_doc("EGID Industrial Asset", self.asset)
        return {row["step"]: row["result"] for row in asset_steps.progress(doc, doc.review_steps)}

    def test_publishing_waits_for_every_step_and_the_owner(self):
        self.assertRaises(frappe.ValidationError, assets.publish_asset, asset=self.asset)
        frappe.set_user("Administrator")
        owner, role_only = staff("EGID Owner"), staff("EGID Owner")
        one_owner(self, owner)
        frappe.set_user(self.verifier)
        users = approve(self.asset, until=asset_steps.OWNER, owner=owner)
        self.assertEqual(frappe.db.get_value("EGID Industrial Asset", self.asset, "approval_status"), "Awaiting Owner")
        self.assertRaises(frappe.ValidationError, assets.publish_asset, asset=self.asset)
        self.assertFalse(frappe.db.exists("Notification Log", {"for_user": role_only}))
        self.assertTrue(frappe.db.exists("Notification Log", {"for_user": users[asset_steps.OWNER], "document_name": self.asset}))
        frappe.set_user(users[asset_steps.OWNER])
        asset_steps.record_step(self.asset, asset_steps.OWNER, "Passed")
        frappe.set_user(self.verifier)
        assets.publish_asset(asset=self.asset)
        row = next(row for row in assets.list_published(page_length=50)["items"] if row["name"] == self.asset)
        self.assertEqual([step["result"] in asset_steps.DONE for step in row["review_steps"]], [True] * 14)
        self.assertEqual({key for step in row["review_steps"] for key in step}, {"step", "result"})
        self.assertRaises(frappe.ValidationError, asset_steps.record_step, self.asset, "Legal Deed", "Failed", "Late")

    def test_each_step_belongs_to_one_role(self):
        owner, manager = staff("EGID Owner"), staff("EGID Project Manager")
        for user, step in ((self.verifier, asset_steps.OWNER), (self.verifier, asset_steps.SUPERVISOR), (owner, "Legal Deed"), (manager, asset_steps.OWNER),
                           (self.client, "Legal Deed"), ("Guest", "Legal Deed")):
            frappe.set_user(user)
            self.assertRaises(frappe.PermissionError, asset_steps.record_step, self.asset, step, "Passed")
        frappe.set_user(owner)
        self.assertRaises(frappe.ValidationError, asset_steps.record_step, self.asset, asset_steps.OWNER, "Passed")
        frappe.set_user(self.verifier)
        for step, result, note in (("Published", "Passed", ""), ("Survey and Boundaries", "Passed", ""), ("Legal Deed", "Failed", ""), ("Unknown", "Passed", ""), ("Legal Deed", "Done", "")):
            self.assertRaises(frappe.ValidationError, asset_steps.record_step, self.asset, step, result, note)
        by_hand = frappe.get_doc("EGID Industrial Asset", self.asset)
        by_hand.append("review_steps", {"step": "Legal Deed", "result": "Passed"})
        self.assertRaises(frappe.ValidationError, by_hand.save)

    def test_a_later_change_cancels_the_owner_approval(self):
        approve(self.asset)
        self.assertEqual(self._results()[asset_steps.OWNER], "Passed")
        asset_steps.record_step(self.asset, "Civil Defence", "Failed", "Expired certificate")
        self.assertEqual((self._results()[asset_steps.OWNER], self._results()["Civil Defence"]), ("Not Started", "Failed"))
        self.assertRaises(frappe.ValidationError, assets.publish_asset, asset=self.asset)
        logged = frappe.get_all("EGID Governance Log", {"record_name": self.asset}, pluck="changes")
        self.assertTrue(any("Failed" in changes for changes in logged))


class TestGovernanceAdditions(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, "Administrator")
        frappe.set_user("Administrator")

    def test_city_details_reach_the_site_only_when_recorded(self):
        frappe.set_user(staff("EGID Owner"))
        governorate = frappe.get_all("EGID Classification", {"kind": "Governorate"}, pluck="name", limit=1)[0]
        values = {"doctype": "EGID Classification", "kind": "Industrial City", "governorate": governorate, "enabled": 1}
        full = frappe.get_doc({**values, "title_ar": "مدينة اختبار", "title_en": "Test Zone", "allowed_en": "Food\nTextile", "checked_on": "2026-01-01"}).insert().name
        empty = frappe.get_doc({**values, "title_ar": "مدينة فارغة", "title_en": "Empty Zone"}).insert().name
        rows = {row.name: row for row in classification.items()}
        self.assertEqual((rows[full].allowed_en, rows[full].checked_on), ("Food\nTextile", "2026-01-01"))
        self.assertFalse(set(classification.ZONE) & set(rows[empty]))

    def test_the_log_seal_finds_a_change_made_behind_the_system(self):
        self.assertTrue(log_seal.seal_log(now_datetime()))
        self.assertEqual(log_seal.verify_log()["broken"], [])
        entry = frappe.get_all("EGID Governance Log", pluck="name", limit=1, order_by="creation asc")[0]
        frappe.db.sql("update `tabEGID Governance Log` set user='someone@egid.test' where name=%s", entry)
        self.assertEqual(len(log_seal.verify_log()["broken"]), 1)
        seal = frappe.get_doc("EGID Log Seal", frappe.get_all("EGID Log Seal", pluck="name", limit=1)[0])
        self.assertRaises(frappe.PermissionError, seal.save)
        self.assertRaises(frappe.PermissionError, seal.delete)
        frappe.set_user(staff("EGID Brokerage Officer"))
        self.assertRaises(frappe.PermissionError, log_seal.verify_log)

    def test_a_request_can_be_excluded(self):
        manager, client = staff("EGID Project Manager"), staff("EGID Client")
        frappe.set_user(client)
        name = requests.create_service_request(request_type="Consultation", subject="Exclude", contact_name="Name", contact_phone="+201000000000",
                                               contact_data_consent=1, request_details="Synthetic")["name"]
        frappe.set_user(manager)
        requests.transition_service_request(name, "Excluded")
        self.assertEqual(frappe.db.get_value("EGID Service Request", name, "status"), "Excluded")

    def test_reminders_for_recovery_codes_and_the_week(self):
        user, owner, role_only = staff("EGID Verification Officer"), staff("EGID Owner"), staff("EGID Owner")
        one_owner(self, owner)
        told = lambda person: frappe.db.count("Notification Log", {"for_user": person})
        frappe.db.set_single_value("System Settings", "enable_two_factor_auth", 1)
        set_default(user + "_otpsecret", "synthetic")
        reminders.recovery_codes()
        reminders.recovery_codes()
        self.assertEqual(told(user), 1)
        reminders.weekly_summary("2026-12-27")
        reminders.weekly_summary("2026-12-27")
        self.assertEqual(told(owner), 1)
        self.assertEqual(told(role_only), 0)
