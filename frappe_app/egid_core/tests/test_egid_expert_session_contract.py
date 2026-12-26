"""Runtime and source-contract checks for EGID-native expert scheduling."""
from pathlib import Path
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

ROOT = Path(__file__).resolve().parents[1]


class TestEGIDExpertSessionContract(FrappeTestCase):
    def test_expert_scheduling_is_bound_to_egid_client_and_service_request(self):
        source = (ROOT / "api/v1/expert_sessions.py").read_text()
        schema = (ROOT / "egid_services/doctype/egid_expert_session/egid_expert_session.json").read_text()
        self.assertIn('"EGID Client"', source)
        self.assertIn('"EGID Service Request"', source)
        self.assertIn('"client_user"', schema)
        self.assertIn('"service_request"', schema)
        self.assertIn("request.requested_by != user", source)

    def test_only_approved_experts_can_be_assigned_or_manage_availability(self):
        source = (ROOT / "api/v1/expert_sessions.py").read_text()
        profile = (ROOT / "egid_services/doctype/egid_expert_profile/egid_expert_profile.json").read_text()
        self.assertIn('"provider_user"', profile)
        self.assertIn('"approval_status": "Approved"', source)
        self.assertIn("def _approved_expert(user)", source)

    def test_expert_session_transitions_and_overlap_are_enforced(self):
        source = (ROOT / "api/v1/expert_sessions.py").read_text()
        self.assertIn('"Requested": {"Proposed", "Confirmed", "Cancelled"}', source)
        self.assertIn("def _check_expert_conflict(", source)
        self.assertIn("scheduled_start < %(end)s AND scheduled_end > %(start)s", source)
        self.assertIn("def _check_expert_availability(", source)
        self.assertIn("_lock_consultation_days(start, end)", source)

    def test_experts_cannot_reassign_sessions_and_clients_cannot_manage_them(self):
        source = (ROOT / "api/v1/expert_sessions.py").read_text()
        self.assertIn("if not staff:", source)
        self.assertIn("إسناد الخبير أو تغييره من صلاحية فريق EGID فقط", source)
        self.assertIn("assigned_expert = EXPERT_ROLE in roles and doc.expert_user == user", source)

    def test_availability_validates_weekday_time_and_date_ranges(self):
        source = (ROOT / "api/v1/expert_sessions.py").read_text()
        self.assertIn("def _validate_slot(values)", source)
        self.assertIn('get_time(values["end_time"]) <= get_time(values["start_time"])', source)
        self.assertIn('getdate(values["valid_until"]) < getdate(values["valid_from"])', source)

    def test_meeting_urls_require_https(self):
        source = (ROOT / "api/v1/expert_sessions.py").read_text()
        self.assertIn('parsed.scheme != "https"', source)


    def test_expert_conflict_check_uses_innodb_current_read(self):
        from egid_core.api.v1 import expert_sessions

        with patch(
            "egid_core.api.v1.expert_sessions.frappe.db.sql",
            return_value=[],
        ) as sql:
            expert_sessions._check_expert_conflict(
                "expert@example.test",
                "2099-01-05 10:00:00",
                "2099-01-05 11:00:00",
            )

        query = sql.call_args.args[0]
        self.assertRegex(query, r"LIMIT 1\s+FOR UPDATE\s*$")


    def test_doc_controllers_block_direct_assignment_and_cross_owner_mutation(self):
        session = (ROOT / "egid_services/doctype/egid_expert_session/egid_expert_session.py").read_text()
        availability = (ROOT / "egid_services/doctype/egid_expert_availability/egid_expert_availability.py").read_text()
        self.assertIn("previous.expert_user != user", session)
        self.assertIn("self.client_user != user", session)
        self.assertIn("immutable = (\"service_request\", \"client_user\", \"expert_profile\")", session)
        self.assertIn("self.expert_user != user", availability)
        self.assertIn('"approval_status": "Approved"', availability)

    def test_expert_availability_doctype_rejects_invalid_time_range(self):
        doc = frappe.get_doc({
            "doctype": "EGID Expert Availability",
            "expert_user": "expert-availability@example.test",
            "weekday": "Monday",
            "start_time": "17:00:00",
            "end_time": "09:00:00",
            "enabled": 1,
        })
        with patch.dict(frappe.session, {"user": "expert-availability@example.test"}), patch(
            "egid_core.egid_services.doctype.egid_expert_availability.egid_expert_availability.frappe.get_roles",
            return_value={"EGID Expert"},
        ), patch(
            "egid_core.egid_services.doctype.egid_expert_availability.egid_expert_availability.frappe.db.get_value",
            return_value="EGID-EXP-TEST",
        ):
            with self.assertRaises(frappe.ValidationError):
                doc.validate()

    def test_expert_session_doctype_contains_owner_and_assignment_fields(self):
        meta = frappe.get_meta("EGID Expert Session")
        self.assertEqual(meta.get_field("client_user").fieldtype, "Link")
        self.assertEqual(meta.get_field("expert_user").options, "User")
        self.assertEqual(meta.get_field("service_request").options, "EGID Service Request")
