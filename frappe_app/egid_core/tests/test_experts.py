"""Public expert pages, booking a chosen expert, and ratings after a completed session."""
import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, now_datetime

from egid_core.api.v1 import expert_sessions, experts, requests


class TestExperts(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, "Administrator")
        frappe.set_user("Administrator")
        self.manager, self.verifier = self._user("EGID Project Manager"), self._user("EGID Verification Officer")
        self.client, self.other = self._user("EGID Client", "Website User"), self._user("EGID Client", "Website User")
        self.expert = self._user("EGID Expert", "Website User")
        self.profile = self._profile(provider_user=self.expert, phone="01000000001", email=self.expert, public_listing_enabled=1)

    def _user(self, role, user_type="System User"):
        with self.set_user("Administrator"):
            return frappe.get_doc({
                "doctype": "User", "email": f"expert-{frappe.generate_hash(length=10)}@example.test", "first_name": "Expert test",
                "user_type": user_type, "send_welcome_email": 0, "roles": [{"role": role}]}).insert(ignore_permissions=True).name

    def _profile(self, **values):
        frappe.set_user(self.verifier)
        return frappe.get_doc({
            "doctype": "EGID Expert Profile", "provider_name": "خبير تجريبي", "name_en": "Synthetic expert", "service_category": "Licensing",
            "approval_status": "Approved", "hourly_rate": 500, "internal_notes": "Private note",
            "works": [{"work_year": 2024, "title_ar": "عمل", "title_en": "Work"}], **values}).insert().name

    def _public(self, name=None):
        return next((row for row in experts.list_experts()["items"] if row.name == (name or self.profile)), None)

    def _book(self, profile=None):
        frappe.set_user(self.client)
        request = requests.create_service_request(
            request_type="Consultation", subject="Synthetic", contact_name="Test", contact_email=self.client,
            contact_data_consent=1, preferred_expert=profile or self.profile)["name"]
        return request, frappe.db.get_value("EGID Expert Session", {"service_request": request})

    def _finish(self, session):
        frappe.set_user(self.expert)
        start = add_days(now_datetime(), 3).replace(hour=10, minute=0, second=0, microsecond=0)
        expert_sessions.save_expert_availability({"weekday": start.strftime("%A"), "start_time": "08:00:00", "end_time": "18:00:00", "session_mode": "Any"})
        frappe.set_user(self.manager)
        expert_sessions.manage_expert_session(session, {
            "expert_user": self.expert, "session_status": "Confirmed", "scheduled_start": str(start), "scheduled_end": str(start.replace(hour=11)),
            "meeting_url": "https://meet.example.test/room"})

    def test_only_approved_listed_experts_appear_without_private_details(self):
        hidden = self._profile(provider_name="غير منشور")
        frappe.set_user("Guest")
        row = self._public()
        self.assertEqual((row.hourly_rate, row.works[0].title_en, row.rating), (500, "Work", None))
        sent = frappe.as_json(experts.list_experts())
        for private in (self.expert, "01000000001", "Private note", hidden, "provider_user"):
            self.assertNotIn(private, sent)

    def test_a_private_photo_or_negative_price_is_refused(self):
        self.assertRaises(frappe.ValidationError, self._profile, photo="/private/files/a.png")
        self.assertRaises(frappe.ValidationError, self._profile, hourly_rate=-1)

    def test_booking_opens_a_session_and_only_public_experts_can_be_chosen(self):
        _request, session = self._book()
        self.assertEqual(frappe.db.get_value("EGID Expert Session", session, ["session_status", "preferred_expert"]), ("Requested", self.profile))
        mine = experts.get_my_sessions()["items"][0]
        self.assertEqual((mine.asked_en, mine.expert_ar), ("Synthetic expert", None))
        hidden = self._profile()
        self.assertRaises(frappe.ValidationError, self._book, hidden)

    def test_the_meeting_link_appears_only_after_full_payment(self):
        request, session = self._book()
        self._finish(session)
        frappe.set_user(self.client)
        mine = lambda: experts.get_my_sessions()["items"][0]  # noqa: E731
        self.assertEqual((mine().session_status, mine().meeting_url), ("Confirmed", None))
        self.assertNotIn(self.expert, frappe.as_json(mine()))
        frappe.db.set_value("EGID Service Request", request, {"consultation_payment_status": "Paid", "finance_review_status": "Approved"})
        self.assertEqual(mine().meeting_url, "https://meet.example.test/room")
        frappe.set_user(self.other)
        self.assertEqual(experts.get_my_sessions()["items"], [])

    def test_one_rating_after_completion_shown_only_after_review(self):
        _request, session = self._book()
        self._finish(session)
        frappe.set_user(self.client)
        self.assertRaises(frappe.ValidationError, experts.rate_session, session, 5)
        frappe.set_user(self.expert)
        expert_sessions.manage_expert_session(session, {"session_status": "Completed"})
        self.assertRaises(frappe.PermissionError, experts.rate_session, session, 5)
        frappe.set_user(self.other)
        self.assertRaises(frappe.PermissionError, experts.rate_session, session, 5)
        frappe.set_user(self.client)
        self.assertTrue(experts.get_my_sessions()["items"][0].can_rate)
        self.assertRaises(frappe.ValidationError, experts.rate_session, session, 6)
        review = experts.rate_session(session, 4, "Useful")["name"]
        self.assertRaises(frappe.ValidationError, experts.rate_session, session, 1)
        self.assertRaises(frappe.PermissionError, experts.decide_review, review, "Published")
        self.assertIsNone(self._public().rating)
        frappe.set_user(self.manager)
        self.assertRaises(frappe.ValidationError, experts.decide_review, review, "Hidden")
        experts.decide_review(review, "Published")
        row = self._public()
        self.assertEqual((row.rating, row.rating_count, row.reviews[0]["comment"]), (4, 1, "Useful"))
        self.assertNotIn(self.client, frappe.as_json(row))
        doc = frappe.get_doc("EGID Session Review", review)
        doc.rating = 5
        self.assertRaises(frappe.PermissionError, doc.save, ignore_permissions=True)
