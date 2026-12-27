"""Match percentage between a client's needs and published assets, editing a request, and the partner pages."""
import frappe
from frappe.tests.utils import FrappeTestCase

from egid_core import site_content
from egid_core.api.v1 import assets, requests, requirements
from egid_core.tests.asset_approval import approve


class TestRequirementMatches(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, "Administrator")
        frappe.set_user("Administrator")
        self.verifier, self.manager = self._user("EGID Verification Officer"), self._user("EGID Project Manager")
        self.client, self.other = self._user("EGID Client", "Website User"), self._user("EGID Client", "Website User")

    def _user(self, role, user_type="System User"):
        return frappe.get_doc({
            "doctype": "User", "email": f"match-{frappe.generate_hash(length=10)}@example.test", "first_name": "Match",
            "user_type": user_type, "send_welcome_email": 0, "roles": [{"role": role}]}).insert(ignore_permissions=True).name

    def _asset(self, publish=True, **values):
        frappe.set_user(self.other)
        name = assets.submit_asset(**{"asset_title": "Match", "asset_type": "Factory", "city": "Match City", "transaction_type": "حق انتفاع",
                                      "area_sqm": 1000, "asking_price": 5000000, **values})["name"]
        if publish:
            frappe.set_user(self.verifier)
            assets.review_asset(asset=name, decision="Verified", notes="Synthetic")
            approve(name)
            assets.publish_asset(asset=name)
        return name

    def _need(self, **values):
        frappe.set_user(self.client)
        requirements.save_my_requirement({"asset_type": "Factory", "transaction_type": "Usufruct", "first_city": "Match City", **values})
        return {row["asset"]: row for row in requirements.get_my_matches()["items"]}

    def test_the_percentage_counts_only_what_the_client_filled(self):
        full, hidden = self._asset(), self._asset(publish=False)
        rows = self._need()
        self.assertEqual((rows[full]["percent"], rows[full]["unmatched"]), (100, []))
        self.assertNotIn(hidden, rows)
        row = self._need(minimum_area_sqm=2000, maximum_budget=6000000)[full]
        self.assertEqual((row["percent"], row["unmatched"]), (83, ["minimum_area_sqm"]))

    def test_missing_values_other_currencies_and_the_alternative_city(self):
        name = self._asset(area_sqm=None, currency="USD")
        row = self._need(minimum_area_sqm=100, maximum_budget=9000000, first_city="Elsewhere", second_city="Match City")[name]
        self.assertEqual(sorted(row["not_recorded"]), ["maximum_budget", "minimum_area_sqm"])
        self.assertTrue(row["alternative_city"])
        self.assertEqual(row["percent"], 56)

    def test_only_the_client_and_permitted_staff_see_matches(self):
        self._asset()
        self._need()
        name = frappe.db.get_value("EGID Client Requirement", {"client_user": self.client})
        frappe.set_user(self.manager)
        self.assertTrue(requirements.get_requirement_matches(name)["items"])
        frappe.set_user(self.other)
        self.assertRaises(frappe.PermissionError, requirements.get_requirement_matches, name)
        self.assertEqual(requirements.get_my_matches(), {"has_requirement": False, "items": []})

    def test_a_request_can_be_edited_until_its_review_starts(self):
        frappe.set_user(self.client)
        name = requests.create_service_request(request_type="Partnership or Investment", subject="First", contact_name="Name",
                                               contact_email=self.client, contact_data_consent=1)["name"]
        requests.update_service_request(name, {"subject": "Corrected", "request_details": "More"})
        self.assertEqual(requests.get_my_service_request(name).subject, "Corrected")
        for field in ("status", "requested_by", "service_cost", "contact_data_consent"):
            self.assertRaises(frappe.ValidationError, requests.update_service_request, name, {field: "x"})
        frappe.set_user(self.other)
        self.assertRaises(frappe.PermissionError, requests.get_my_service_request, name)
        self.assertRaises(frappe.PermissionError, requests.update_service_request, name, {"subject": "Mine"})
        frappe.set_user(self.manager)
        requests.transition_service_request(name, "Under Review")
        frappe.set_user(self.client)
        self.assertRaises(frappe.ValidationError, requests.update_service_request, name, {"subject": "Late"})
        frappe.set_user("Administrator")
        self.assertTrue(frappe.db.exists("EGID Governance Log", {"record_name": name, "changes": ["like", "%Corrected%"]})
                        or frappe.db.exists("EGID Governance Log", {"record_name": name, "edited_fields": ["like", "%subject%"]}))
        self.assertTrue(frappe.db.exists("Notification Log", {"document_name": name, "for_user": self.manager, "title": ["like", "%edited%"]})
                        or frappe.db.exists("Notification Log", {"document_name": name, "for_user": self.manager, "title": ["like", "%عدّل%"]}))

    def test_partner_pages_are_added_once_and_marked_under_review(self):
        pages = {row.item_key: row for row in site_content.build_payload()["items"] if row.kind == "Information Page"}
        self.assertEqual({pages[key].review_status for key in ("partners", "investors")}, {"Under Review"})
        frappe.set_user(self.manager)
        frappe.delete_doc("EGID Site Item", frappe.db.get_value("EGID Site Item", {"item_key": "partners"}))
        frappe.set_user("Administrator")
        site_content.seed_items_once()
        self.assertFalse(frappe.db.exists("EGID Site Item", {"item_key": "partners"}))

    def test_a_published_asset_shows_sources_and_dates_but_not_the_internal_note(self):
        name = self._asset()
        frappe.set_user(self.verifier)
        doc = frappe.get_doc("EGID Industrial Asset", name)
        doc.append("data_sources", {"datum": "Area", "source": "Survey Measurement", "checked_on": frappe.utils.nowdate(), "reference_note": "Private"})
        doc.save()
        frappe.set_user("Guest")
        row = next(row for row in assets.list_published(city="Match City", page_length=50)["items"] if row["name"] == name)
        self.assertEqual([(item.datum, item.source) for item in row["data_sources"]], [("Area", "Survey Measurement")])
        self.assertNotIn("Private", frappe.as_json(row))
        frappe.set_user(self.verifier)
        doc.data_sources[0].checked_on = frappe.utils.add_days(frappe.utils.nowdate(), 1)
        self.assertRaises(frappe.ValidationError, doc.save)

    def test_a_boundary_that_crosses_itself_is_refused(self):
        from egid_core.api.v1.cad import transform_polygon

        same = {"x": [1, 0, 0], "y": [0, 1, 0]}
        points = lambda *pairs: [{"x": x, "y": y} for x, y in pairs]
        self.assertEqual(transform_polygon(points((0, 0), (4, 0), (4, 3), (0, 3)), same)["area_sqm"], 12)
        self.assertEqual(transform_polygon(points((0, 0), (4, 0), (4, 3), (0, 3), (0, 0)), same)["area_sqm"], 12)
        self.assertEqual(transform_polygon(points((0, 0), (4, 0), (4, 4), (2, 1), (0, 4)), same)["area_sqm"], 10)
        for crossed in (points((0, 0), (4, 3), (4, 0), (0, 2)), points((0, 0), (4, 0), (4, 4), (2, 0), (0, 4))):
            with self.assertRaisesRegex(ValueError, "crosses itself"):
                transform_polygon(crossed, same)
