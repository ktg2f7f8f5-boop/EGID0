"""Stage 6 P1 integration tests proving HTTP-boundary atomicity for manage_expert_session."""
import json
import threading
from unittest.mock import patch

import frappe
import frappe.handler as frappe_handler
from frappe.tests.utils import FrappeTestCase
from werkzeug.test import Client
from werkzeug.wrappers import Response

from egid_core.egid_services.doctype.egid_expert_session.egid_expert_session import (
    EGIDExpertSession,
)
from egid_core.egid_services.doctype.egid_service_request.egid_service_request import (
    EGIDServiceRequest,
)
from egid_core.privacy import CONTACT_CONSENT_TEXT, PRIVACY_POLICY_VERSION
from egid_core.tests.owners import approved


class TestStage6P1Atomicity(FrappeTestCase):
    def setUp(self):
        super().setUp()
        self._previous_user = frappe.session.user
        self.addCleanup(frappe.set_user, self._previous_user)
        frappe.set_user("Administrator")
        self.suffix = frappe.generate_hash(length=8)
        self.client_user = f"atom-client-{self.suffix}@egid.test"
        self.pm_user = f"atom-pm-{self.suffix}@egid.test"
        self.verifier_user = f"atom-ver-{self.suffix}@egid.test"
        self.expert_a = f"atom-expa-{self.suffix}@egid.test"
        self.expert_b = f"atom-expb-{self.suffix}@egid.test"
        self._created_users = [
            self.client_user, self.pm_user, self.verifier_user, self.expert_a, self.expert_b
        ]
        self._created_profiles = []
        self._created_requests = []
        self._created_sessions = []

        self._ensure_user(self.client_user, "Atom Client", ["EGID Client"])
        self._ensure_user(self.pm_user, "Atom PM", ["EGID Project Manager"])
        self._ensure_user(self.verifier_user, "Atom Verifier", ["EGID Verification Officer"])
        self._ensure_user(self.expert_a, "Atom Expert A", ["EGID Expert"])
        self._ensure_user(self.expert_b, "Atom Expert B", ["EGID Expert"])

        self.profile_a = self._create_approved_profile("Atom Profile A", self.expert_a)
        self.profile_b = self._create_approved_profile("Atom Profile B", self.expert_b)
        self.service_request = self._create_service_request()
        self.session_name = self._create_expert_session()
        self.pm_sid = self._create_session_cookie(self.pm_user)

        frappe.db.commit()

    def tearDown(self):
        frappe.set_user("Administrator")
        frappe.db.rollback()
        for session_name in self._created_sessions:
            frappe.db.delete("EGID Expert Session", {"name": session_name})
        for req_name in self._created_requests:
            frappe.db.delete("EGID Service Request", {"name": req_name})
        for profile_name in self._created_profiles:
            frappe.db.delete("EGID Expert Profile", {"name": profile_name})
        if hasattr(self, "pm_sid") and self.pm_sid:
            frappe.db.delete("Sessions", {"sid": self.pm_sid})
        for email in self._created_users:
            frappe.db.delete("Has Role", {"parent": email, "parenttype": "User"})
            frappe.db.delete("EGID Role Grant", {"account": email})
            frappe.db.delete("User", {"name": email})
        frappe.flags.pop("egid_service_request_workflow_action", None)
        frappe.db.commit()
        frappe.set_user(self._previous_user)
        super().tearDown()

    def _ensure_user(self, email, first_name, roles):
        doc = frappe.get_doc({
            "doctype": "User",
            "email": email,
            "first_name": first_name,
            "enabled": 1,
            "send_welcome_email": 0,
            "roles": [{"role": role} for role in roles],
        })
        doc.insert(ignore_permissions=True)
        approved(doc.name)
        return doc.name

    def _create_approved_profile(self, name, provider_user):
        doc = frappe.get_doc({
            "doctype": "EGID Expert Profile",
            "provider_name": f"{name} {self.suffix}",
            "provider_type": "Individual Expert",
            "service_category": "Engineering",
            "provider_user": provider_user,
            "approval_status": "Applied",
        })
        previous_user = frappe.session.user
        frappe.set_user(self.verifier_user)
        try:
            doc.insert(ignore_permissions=True)
        finally:
            frappe.set_user(previous_user)
        frappe.db.set_value(
            "EGID Expert Profile",
            doc.name,
            "approval_status",
            "Approved",
            update_modified=False,
        )
        self._created_profiles.append(doc.name)
        return doc.name

    def _create_service_request(self):
        doc = frappe.get_doc({
            "doctype": "EGID Service Request",
            "naming_series": "EGID-REQ-.YYYY.-",
            "request_type": "Consultation",
            "subject": f"Atomicity test {self.suffix}",
            "contact_name": "Atom Client",
            "contact_email": self.client_user,
            "preferred_channel": "Email",
            "status": "Received",
            "consultation_appointment_status": "Not Requested",
            "contact_data_consent": 1,
            "consent_text": CONTACT_CONSENT_TEXT,
            "consent_timestamp": frappe.utils.now_datetime(),
            "privacy_policy_version": PRIVACY_POLICY_VERSION,
            "consent_purpose": "الرد على الطلب والتواصل بشأنه فقط",
            "consultation_fee_currency": "EGP",
            "requested_by": self.client_user,
        })
        previous_user = frappe.session.user
        frappe.set_user(self.client_user)
        try:
            doc.insert(ignore_permissions=True)
        finally:
            frappe.set_user(previous_user)
        frappe.db.set_value(
            "EGID Service Request",
            doc.name,
            {"status": "Assigned", "assigned_to": self.expert_a},
            update_modified=False,
        )
        self._created_requests.append(doc.name)
        return doc.name

    def _create_expert_session(self):
        doc = frappe.get_doc({
            "doctype": "EGID Expert Session",
            "service_request": self.service_request,
            "client_user": self.client_user,
            "expert_user": self.expert_a,
            "expert_profile": self.profile_a,
            "session_type": "Consultation",
            "session_status": "Requested",
        })
        previous_user = frappe.session.user
        frappe.set_user(self.pm_user)
        try:
            doc.insert(ignore_permissions=True)
        finally:
            frappe.set_user(previous_user)
        self._created_sessions.append(doc.name)
        return doc.name

    def _create_session_cookie(self, user):
        from frappe.sessions import Session

        from egid_core import session_permits

        original_user = frappe.session.user
        try:
            sess = Session(user=user)
            session_permits.grant(sess.sid_hash, {user})  # signing in does this
            return sess.sid
        finally:
            frappe.set_user(original_user)

    def _post_manage_expert_session(self, target_expert):
        from frappe.app import application

        site = getattr(frappe.local, "site", None)
        real_execute_cmd = frappe_handler.execute_cmd
        result = {"response": None, "error": None, "flag_present_after": None}
        thread_ref = {"worker": None}

        def _spied_execute_cmd(*args, **kwargs):
            try:
                return real_execute_cmd(*args, **kwargs)
            finally:
                if threading.current_thread() is thread_ref["worker"]:
                    result["flag_present_after"] = (
                        "egid_service_request_workflow_action" in frappe.flags
                    )

        def _worker():
            try:
                client = Client(application, Response)
                headers = {"Content-Type": "application/json"}
                if site:
                    headers["X-Frappe-Site-Name"] = site
                client.set_cookie("sid", self.pm_sid)
                response = client.post(
                    "/api/method/egid_core.api.v1.expert_sessions.manage_expert_session",
                    data=json.dumps({
                        "session_name": self.session_name,
                        "payload": {"expert_user": target_expert},
                    }),
                    headers=headers,
                )
                response.get_data()
                response.close()
                result["response"] = response
            except BaseException as exc:
                result["error"] = exc

        # Run the WSGI request in an isolated thread so frappe.destroy() does not
        # tear down the test thread's frappe.local or database connection, while
        # capturing the workflow flag state immediately after execute_cmd completes.
        thread = threading.Thread(target=_worker, daemon=True)
        thread_ref["worker"] = thread
        with patch.object(frappe_handler, "execute_cmd", new=_spied_execute_cmd):
            thread.start()
            thread.join()
        if result["error"] is not None:
            raise result["error"]
        return result["response"], result["flag_present_after"]

    def _fetch_persisted_state(self):
        frappe.clear_document_cache("EGID Expert Session", self.session_name)
        frappe.clear_document_cache("EGID Service Request", self.service_request)
        session_row = frappe.db.get_value(
            "EGID Expert Session",
            self.session_name,
            ["expert_user", "expert_profile"],
            as_dict=True,
        )
        request_row = frappe.db.get_value(
            "EGID Service Request",
            self.service_request,
            ["assigned_to"],
            as_dict=True,
        )
        return session_row, request_row

    def test_reassignment_rolls_back_session_when_service_request_save_fails(self):
        calls = {"session_save": 0, "service_request_save": 0}
        real_session_save = EGIDExpertSession.save

        def tracked_session_save(doc, *args, **kwargs):
            calls["session_save"] += 1
            return real_session_save(doc, *args, **kwargs)

        def failing_sr_save(doc, *args, **kwargs):
            calls["service_request_save"] += 1
            frappe.throw("Simulated service request save failure")

        with (
            patch.object(EGIDExpertSession, "save", new=tracked_session_save),
            patch.object(EGIDServiceRequest, "save", new=failing_sr_save),
        ):
            response, flag_present_after = self._post_manage_expert_session(self.expert_b)

        self.assertGreaterEqual(response.status_code, 400)
        self.assertEqual(calls["session_save"], 1)
        self.assertEqual(calls["service_request_save"], 1)
        self.assertIsNotNone(flag_present_after)
        self.assertFalse(flag_present_after)

        session_row, request_row = self._fetch_persisted_state()
        self.assertEqual(session_row.expert_user, self.expert_a)
        self.assertEqual(session_row.expert_profile, self.profile_a)
        self.assertEqual(request_row.assigned_to, self.expert_a)

    def test_reassignment_commits_session_and_service_request_together(self):
        response, flag_present_after = self._post_manage_expert_session(self.expert_b)

        self.assertEqual(response.status_code, 200)
        self.assertIsNotNone(flag_present_after)
        self.assertFalse(flag_present_after)

        session_row, request_row = self._fetch_persisted_state()
        self.assertEqual(session_row.expert_user, self.expert_b)
        self.assertEqual(session_row.expert_profile, self.profile_b)
        self.assertEqual(request_row.assigned_to, self.expert_b)
