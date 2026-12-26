"""Stage 6 P1 runtime guard tests for EGID expert session transitions and reassignment."""
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests.utils import FrappeTestCase

from egid_core.api.v1 import expert_sessions
from egid_core.egid_services.doctype.egid_expert_session.egid_expert_session import (
    EGIDExpertSession,
)


def _make_session_doc(**overrides):
    data = {
        "doctype": "EGID Expert Session",
        "name": "EGID-EXS-TEST-001",
        "service_request": "EGID-SR-TEST-001",
        "client_user": "client@egid.test",
        "expert_user": "expert1@egid.test",
        "expert_profile": "EGID-EXP-001",
        "session_status": "Requested",
        "scheduled_start": None,
        "scheduled_end": None,
        "session_mode": "Online",
        "location": None,
        "meeting_url": None,
    }
    data.update(overrides)
    doc = frappe.new_doc("EGID Expert Session")
    for k, v in data.items():
        setattr(doc, k, v)
    doc.__dict__["__islocal"] = 0
    return doc


def _make_previous_doc(**overrides):
    data = {
        "service_request": "EGID-SR-TEST-001",
        "client_user": "client@egid.test",
        "expert_user": "expert1@egid.test",
        "expert_profile": "EGID-EXP-001",
        "session_status": "Requested",
    }
    data.update(overrides)
    prev = MagicMock()
    prev.service_request = data["service_request"]
    prev.client_user = data["client_user"]
    prev.expert_user = data["expert_user"]
    prev.expert_profile = data["expert_profile"]
    prev.session_status = data["session_status"]
    prev.get.side_effect = lambda field: data.get(field)
    return prev


class TestStage6P1ExpertSessionGuards(FrappeTestCase):
    def _mock_validate_env(self, roles, user="staff@egid.test", profile="EGID-EXP-001", owner="client@egid.test"):
        def get_roles(target_user=None):
            if target_user in ("expert1@egid.test", "expert2@egid.test"):
                return ["EGID Expert"]
            return list(roles)

        def db_get_value(doctype, filters, fieldname=None):
            if doctype == "EGID Service Request":
                return owner
            if doctype == "EGID Expert Profile":
                return profile
            return None

        return (
            patch.object(frappe, "session", MagicMock(user=user)),
            patch("egid_core.egid_services.doctype.egid_expert_session.egid_expert_session.frappe.get_roles", side_effect=get_roles),
            patch("egid_core.egid_services.doctype.egid_expert_session.egid_expert_session.frappe.db.get_value", side_effect=db_get_value),
            patch("egid_core.security.require_expert_operations_staff", return_value=None),
        )

    def test_staff_cannot_make_invalid_status_transition(self):
        doc = _make_session_doc(session_status="Completed")
        prev = _make_previous_doc(session_status="Requested")
        p1, p2, p3, p4 = self._mock_validate_env({"EGID Project Manager"})
        with p1, p2, p3, p4, patch.object(EGIDExpertSession, "get_doc_before_save", return_value=prev), patch.object(EGIDExpertSession, "is_new", return_value=False):
            with self.assertRaises(frappe.ValidationError):
                doc.validate()

    def test_staff_cannot_change_terminal_status_cancelled(self):
        doc = _make_session_doc(session_status="Confirmed")
        prev = _make_previous_doc(session_status="Cancelled")
        p1, p2, p3, p4 = self._mock_validate_env({"System Manager"})
        with p1, p2, p3, p4, patch.object(EGIDExpertSession, "get_doc_before_save", return_value=prev), patch.object(EGIDExpertSession, "is_new", return_value=False):
            with self.assertRaises(frappe.ValidationError):
                doc.validate()

    def test_staff_cannot_change_service_request(self):
        doc = _make_session_doc(service_request="EGID-SR-OTHER")
        prev = _make_previous_doc(service_request="EGID-SR-TEST-001")
        p1, p2, p3, p4 = self._mock_validate_env({"EGID Project Manager"})
        with p1, p2, p3, p4, patch.object(EGIDExpertSession, "get_doc_before_save", return_value=prev), patch.object(EGIDExpertSession, "is_new", return_value=False):
            with self.assertRaises(frappe.PermissionError):
                doc.validate()

    def test_staff_cannot_change_client_user(self):
        doc = _make_session_doc(client_user="other_client@egid.test")
        prev = _make_previous_doc(client_user="client@egid.test")
        p1, p2, p3, p4 = self._mock_validate_env({"EGID Project Manager"}, owner="other_client@egid.test")
        with p1, p2, p3, p4, patch.object(EGIDExpertSession, "get_doc_before_save", return_value=prev), patch.object(EGIDExpertSession, "is_new", return_value=False):
            with self.assertRaises(frappe.PermissionError):
                doc.validate()

    def test_staff_can_change_expert_profile_on_valid_reassignment(self):
        doc = _make_session_doc(expert_user="expert2@egid.test", expert_profile="EGID-EXP-002", session_status="Proposed")
        prev = _make_previous_doc(expert_user="expert1@egid.test", expert_profile="EGID-EXP-001", session_status="Requested")
        p1, p2, p3, p4 = self._mock_validate_env({"EGID Project Manager"}, profile="EGID-EXP-002")
        with p1, p2, p3, p4, patch.object(EGIDExpertSession, "get_doc_before_save", return_value=prev), patch.object(EGIDExpertSession, "is_new", return_value=False):
            doc.validate()

    def test_expert_cannot_make_invalid_status_transition(self):
        doc = _make_session_doc(session_status="Completed")
        prev = _make_previous_doc(session_status="Requested")
        p1, p2, p3, p4 = self._mock_validate_env({"EGID Expert"}, user="expert1@egid.test")
        with p1, p2, p3, p4, patch.object(EGIDExpertSession, "get_doc_before_save", return_value=prev), patch.object(EGIDExpertSession, "is_new", return_value=False):
            with self.assertRaises(frappe.ValidationError):
                doc.validate()

    def test_expert_cannot_change_immutable_fields(self):
        for field, value in (
            ("service_request", "EGID-SR-OTHER"),
            ("client_user", "other@egid.test"),
            ("expert_profile", "EGID-EXP-999"),
        ):
            doc = _make_session_doc(**{field: value})
            prev = _make_previous_doc()
            owner = value if field == "client_user" else "client@egid.test"
            profile = value if field == "expert_profile" else "EGID-EXP-001"
            p1, p2, p3, p4 = self._mock_validate_env({"EGID Expert"}, user="expert1@egid.test", owner=owner, profile=profile)
            with p1, p2, p3, p4, patch.object(EGIDExpertSession, "get_doc_before_save", return_value=prev), patch.object(EGIDExpertSession, "is_new", return_value=False):
                with self.assertRaises(frappe.PermissionError):
                    doc.validate()

    def test_manage_session_reassignment_allowed_for_pm_and_sysmgr(self):
        for role in ("EGID Project Manager", "System Manager"):
            session_doc = MagicMock(
                name="EGID-EXS-TEST-001",
                service_request="EGID-SR-TEST-001",
                expert_user="expert1@egid.test",
                expert_profile="EGID-EXP-001",
                session_status="Requested",
                scheduled_start=None,
                scheduled_end=None,
                session_mode="Online",
            )
            sr_doc = MagicMock()
            observed_flag = {}

            def sr_save(ignore_permissions=False):
                observed_flag["during_save"] = getattr(frappe.flags, "egid_service_request_workflow_action", False)
                observed_flag["ignore_permissions"] = ignore_permissions

            sr_doc.save.side_effect = sr_save
            frappe.flags.egid_service_request_workflow_action = False

            with patch.object(expert_sessions, "_actor", return_value=("pm@egid.test", {role})),                  patch.object(expert_sessions, "_require_expert_staff", return_value=None),                  patch.object(expert_sessions, "_approved_expert", return_value="EGID-EXP-002"),                  patch.object(expert_sessions.frappe, "get_doc", side_effect=[session_doc, sr_doc]):
                result = expert_sessions.manage_expert_session(
                    session_name="EGID-EXS-TEST-001",
                    payload={"expert_user": "expert2@egid.test"},
                )

            self.assertEqual(result["expert_user"], "expert2@egid.test")
            session_doc.save.assert_called_once_with(ignore_permissions=True)
            self.assertEqual(sr_doc.assigned_to, "expert2@egid.test")
            self.assertTrue(observed_flag["during_save"])
            self.assertTrue(observed_flag["ignore_permissions"])
            self.assertFalse(getattr(frappe.flags, "egid_service_request_workflow_action", False))

    def test_manage_session_reassignment_denied_for_owner_and_verification_officer(self):
        for role in ("EGID Owner", "EGID Verification Officer"):
            session_doc = MagicMock(
                name="EGID-EXS-TEST-001",
                service_request="EGID-SR-TEST-001",
                expert_user="expert1@egid.test",
                expert_profile="EGID-EXP-001",
                session_status="Requested",
            )
            with patch.object(expert_sessions, "_actor", return_value=("user@egid.test", {role})),                  patch.object(expert_sessions, "_require_expert_staff", return_value=None),                  patch.object(expert_sessions.frappe, "get_doc", return_value=session_doc):
                with self.assertRaises(frappe.PermissionError):
                    expert_sessions.manage_expert_session(
                        session_name="EGID-EXS-TEST-001",
                        payload={"expert_user": "expert2@egid.test"},
                    )
            session_doc.save.assert_not_called()

    def test_manage_session_restores_previous_workflow_flag_on_exception(self):
        for initial_flag in (False, True):
            session_doc = MagicMock(
                name="EGID-EXS-TEST-001",
                service_request="EGID-SR-TEST-001",
                expert_user="expert1@egid.test",
                expert_profile="EGID-EXP-001",
                session_status="Requested",
                scheduled_start=None,
                scheduled_end=None,
                session_mode="Online",
            )
            sr_doc = MagicMock()
            sr_doc.save.side_effect = RuntimeError("simulated save error")
            frappe.flags.egid_service_request_workflow_action = initial_flag

            with patch.object(expert_sessions, "_actor", return_value=("pm@egid.test", {"EGID Project Manager"})),                  patch.object(expert_sessions, "_require_expert_staff", return_value=None),                  patch.object(expert_sessions, "_approved_expert", return_value="EGID-EXP-002"),                  patch.object(expert_sessions.frappe, "get_doc", side_effect=[session_doc, sr_doc]):
                with self.assertRaises(RuntimeError):
                    expert_sessions.manage_expert_session(
                        session_name="EGID-EXS-TEST-001",
                        payload={"expert_user": "expert2@egid.test"},
                    )

            self.assertEqual(
                getattr(frappe.flags, "egid_service_request_workflow_action", None),
                initial_flag,
            )

    def test_manage_session_restores_none_workflow_flag_on_success_and_exception(self):
        for should_fail in (False, True):
            session_doc = MagicMock(
                name="EGID-EXS-TEST-001",
                service_request="EGID-SR-TEST-001",
                expert_user="expert1@egid.test",
                expert_profile="EGID-EXP-001",
                session_status="Requested",
                scheduled_start=None,
                scheduled_end=None,
                session_mode="Online",
            )
            sr_doc = MagicMock()
            if should_fail:
                sr_doc.save.side_effect = RuntimeError("simulated save error")
            frappe.flags.egid_service_request_workflow_action = None

            with patch.object(expert_sessions, "_actor", return_value=("pm@egid.test", {"EGID Project Manager"})), \
                 patch.object(expert_sessions, "_require_expert_staff", return_value=None), \
                 patch.object(expert_sessions, "_approved_expert", return_value="EGID-EXP-002"), \
                 patch.object(expert_sessions.frappe, "get_doc", side_effect=[session_doc, sr_doc]):
                if should_fail:
                    with self.assertRaises(RuntimeError):
                        expert_sessions.manage_expert_session(
                            session_name="EGID-EXS-TEST-001",
                            payload={"expert_user": "expert2@egid.test"},
                        )
                else:
                    expert_sessions.manage_expert_session(
                        session_name="EGID-EXS-TEST-001",
                        payload={"expert_user": "expert2@egid.test"},
                    )

            self.assertIn("egid_service_request_workflow_action", frappe.flags)
            self.assertIsNone(frappe.flags.egid_service_request_workflow_action)

    def test_manage_session_deletes_absent_workflow_flag_on_success_and_exception(self):
        for should_fail in (False, True):
            session_doc = MagicMock(
                name="EGID-EXS-TEST-001",
                service_request="EGID-SR-TEST-001",
                expert_user="expert1@egid.test",
                expert_profile="EGID-EXP-001",
                session_status="Requested",
                scheduled_start=None,
                scheduled_end=None,
                session_mode="Online",
            )
            sr_doc = MagicMock()
            observed_flag = {}

            def sr_save(ignore_permissions=False):
                observed_flag["during_save"] = getattr(frappe.flags, "egid_service_request_workflow_action", None)
                if should_fail:
                    raise RuntimeError("simulated save error")

            sr_doc.save.side_effect = sr_save
            frappe.flags.pop("egid_service_request_workflow_action", None)
            self.assertNotIn("egid_service_request_workflow_action", frappe.flags)

            with patch.object(expert_sessions, "_actor", return_value=("pm@egid.test", {"EGID Project Manager"})), \
                 patch.object(expert_sessions, "_require_expert_staff", return_value=None), \
                 patch.object(expert_sessions, "_approved_expert", return_value="EGID-EXP-002"), \
                 patch.object(expert_sessions.frappe, "get_doc", side_effect=[session_doc, sr_doc]):
                if should_fail:
                    with self.assertRaises(RuntimeError):
                        expert_sessions.manage_expert_session(
                            session_name="EGID-EXS-TEST-001",
                            payload={"expert_user": "expert2@egid.test"},
                        )
                else:
                    expert_sessions.manage_expert_session(
                        session_name="EGID-EXS-TEST-001",
                        payload={"expert_user": "expert2@egid.test"},
                    )

            self.assertTrue(observed_flag["during_save"])
            self.assertNotIn("egid_service_request_workflow_action", frappe.flags)
