"""Focused regression tests for the P1 permission, upload, and flag fixes."""
import io
import unittest
from unittest.mock import MagicMock, patch

import frappe
from egid_core import permissions
from egid_core.api.v1 import requests as requests_api


class TestServiceRequestPermissionReturn(unittest.TestCase):
    def test_non_conflicted_staff_is_explicitly_allowed(self):
        with (
            patch.object(frappe, "get_roles", return_value=["EGID Project Manager"]),
            patch("egid_core.security.has_conflicted_finance_roles", return_value=False),
        ):
            self.assertIs(
                permissions.service_request_has_permission(
                    MagicMock(), user="pm@example.test", ptype="write"
                ),
                True,
            )

    def test_finance_only_staff_cannot_write_service_request(self):
        with (
            patch.object(frappe, "get_roles", return_value=["EGID Finance Officer"]),
            patch("egid_core.security.has_conflicted_finance_roles", return_value=False),
        ):
            self.assertIs(
                permissions.service_request_has_permission(
                    MagicMock(), user="finance@example.test", ptype="write"
                ),
                False,
            )

    def test_conflicted_staff_is_denied_before_staff_allow(self):
        with (
            patch.object(frappe, "get_roles",
                         return_value=["EGID Project Manager", "EGID Finance Officer"]),
            patch("egid_core.security.has_conflicted_finance_roles", return_value=True),
            patch("egid_core.security._record_denial") as record_denial,
        ):
            self.assertIs(
                permissions.service_request_has_permission(
                    MagicMock(), user="mixed@example.test", ptype="read"
                ),
                False,
            )
            record_denial.assert_called_once()


class TestAssetInquiryProjectManagerReadOnly(unittest.TestCase):
    def test_project_manager_can_read_inquiries_and_list_query_is_unrestricted(self):
        with (
            patch.object(frappe, "get_roles", return_value=["EGID Project Manager"]),
            patch("egid_core.security.has_conflicted_egid_roles", return_value=False),
        ):
            self.assertIs(
                permissions.asset_inquiry_has_permission(
                    MagicMock(), user="pm@example.test", ptype="read"
                ),
                True,
            )
            self.assertIsNone(permissions.asset_inquiry_query(user="pm@example.test"))

    def test_project_manager_cannot_write_create_or_delete_inquiries(self):
        with (
            patch.object(frappe, "get_roles", return_value=["EGID Project Manager"]),
            patch("egid_core.security.has_conflicted_egid_roles", return_value=False),
        ):
            for ptype in ("write", "create", "delete"):
                with self.subTest(ptype=ptype):
                    self.assertIs(
                        permissions.asset_inquiry_has_permission(
                            MagicMock(), user="pm@example.test", ptype=ptype
                        ),
                        False,
                    )

    def test_project_manager_can_add_internal_comment_notes(self):
        self.assertIn("EGID Project Manager", permissions.COMMENT_STAFF_ROLES)
        comment = MagicMock(reference_doctype="EGID Asset Inquiry")
        with (
            patch.object(frappe, "get_roles", return_value=["EGID Project Manager"]),
            patch("egid_core.security.has_conflicted_egid_roles", return_value=False),
        ):
            self.assertIs(
                permissions.egid_comment_has_permission(
                    comment, ptype="create", user="pm@example.test"
                ),
                True,
            )
            self.assertIs(
                permissions.egid_comment_has_permission(
                    comment, ptype="write", user="pm@example.test"
                ),
                True,
            )
            self.assertIs(
                permissions.egid_comment_has_permission(
                    comment, ptype="read", user="pm@example.test"
                ),
                True,
            )


class TestAssetInquiryCombinedStaffRoles(unittest.TestCase):
    def test_inquiry_staff_role_with_project_manager_keeps_write_create_delete(self):
        roles = ["EGID Brokerage Officer", "EGID Project Manager"]
        with (
            patch.object(frappe, "get_roles", return_value=roles),
            patch("egid_core.security.has_conflicted_egid_roles", return_value=False),
        ):
            for ptype in ("write", "create", "delete"):
                with self.subTest(ptype=ptype):
                    self.assertIs(
                        permissions.asset_inquiry_has_permission(
                            MagicMock(), user="combined@example.test", ptype=ptype
                        ),
                        True,
                    )


class TestPrivateRequestUpload(unittest.TestCase):
    def setUp(self):
        # Texts are read once here, so that a mock below never meets a cold cache.
        frappe._("Not permitted")

    def test_finance_field_requires_finance_guard_before_file_save(self):
        for role in ("EGID Project Manager", "EGID Client"):
            with self.subTest(role=role):
                request = MagicMock()
                request.files = {"file": MagicMock(filename="proof.pdf",
                                                   stream=io.BytesIO(b"proof"))}
                with (
                    patch.object(frappe, "get_roles", return_value=[role]),
                    patch("egid_core.security.has_conflicted_egid_roles", return_value=False),
                    patch.object(frappe, "get_doc", return_value=MagicMock()),
                    patch.object(frappe, "get_meta") as get_meta,
                    patch.object(requests_api, "_require_finance_operator",
                                 side_effect=frappe.PermissionError("service_cost_confirmation_file")),
                    patch("frappe.utils.file_manager.save_file") as save_file,
                    patch.object(frappe, "request", request, create=True),
                ):
                    with self.assertRaises(frappe.PermissionError):
                        requests_api.upload_private_request_file(
                            "EGID Service Request", "SR-1",
                            "service_cost_confirmation_file"
                        )
                    save_file.assert_not_called()
                    get_meta.assert_not_called()

    def test_finance_only_cannot_upload_provider_agreement_file(self):
        request = MagicMock()
        request.files = {"file": MagicMock(filename="agreement.pdf",
                                           stream=io.BytesIO(b"agreement"))}
        with (
            patch.object(frappe, "session") as session,
            patch.object(session, "user", "finance@example.test"),
            patch.object(frappe, "get_roles", return_value=["EGID Finance Officer"]),
            patch("egid_core.security.has_conflicted_egid_roles", return_value=False),
            patch.object(frappe, "get_doc", return_value=MagicMock()),
            patch("frappe.utils.file_manager.save_file") as save_file,
            patch.object(frappe, "request", request, create=True),
        ):
            with self.assertRaises(frappe.PermissionError):
                requests_api.upload_private_request_file(
                    "EGID Service Request", "SR-1", "provider_agreement_file"
                )
        save_file.assert_not_called()

    def test_owning_client_cannot_upload_any_request_file(self):
        request = MagicMock()
        request.files = {"file": MagicMock(filename="agreement.pdf",
                                           stream=io.BytesIO(b"agreement"))}
        with (
            patch.object(frappe, "session") as session,
            patch.object(session, "user", "client@example.test"),
            patch.object(frappe, "get_roles", return_value=["EGID Client"]),
            patch("egid_core.security.has_conflicted_egid_roles", return_value=False),
            patch.object(frappe, "get_doc", return_value=MagicMock(requested_by="client@example.test")),
            patch.object(requests_api, "_require_finance_operator", side_effect=frappe.PermissionError),
            patch("frappe.utils.file_manager.save_file") as save_file,
            patch.object(frappe, "request", request, create=True),
        ):
            for fieldname in ("provider_agreement_file", "service_cost_confirmation_file"):
                with self.subTest(fieldname=fieldname), self.assertRaises(frappe.PermissionError):
                    requests_api.upload_private_request_file(
                        "EGID Service Request", "SR-1", fieldname
                    )
        save_file.assert_not_called()

    def test_oversized_upload_is_rejected_before_file_save(self):
        stream = MagicMock()
        stream.read.return_value = b"x" * (requests_api.MAX_REQUEST_UPLOAD_BYTES + 1)
        uploaded = MagicMock(filename="oversized.pdf", stream=stream)
        request = MagicMock(files={"file": uploaded})
        doc = MagicMock(requested_by="client@example.test")
        with (
            patch.object(frappe, "session") as session,
            patch.object(session, "user", "pm@example.test"),
            patch.object(frappe, "get_roles", return_value=["EGID Project Manager"]),
            patch("egid_core.security.has_conflicted_egid_roles", return_value=False),
            patch.object(frappe, "get_doc", return_value=doc),
            patch.object(frappe, "get_meta", return_value=MagicMock(
                get_field=lambda name: MagicMock(permlevel=0)
            )),
            patch("frappe.utils.file_manager.save_file") as save_file,
            patch.object(frappe, "request", request, create=True),
        ):
            with self.assertRaises(frappe.ValidationError):
                requests_api.upload_private_request_file(
                    "EGID Service Request", "SR-1", "provider_agreement_file"
                )
        stream.read.assert_called_once_with(requests_api.MAX_REQUEST_UPLOAD_BYTES + 1)
        save_file.assert_not_called()

    def test_upload_forces_private_and_sets_attachment_field(self):
        uploaded = MagicMock(filename="evidence.pdf", stream=io.BytesIO(b"evidence"))
        request = MagicMock(files={"file": uploaded})
        doc = MagicMock(requested_by="client@example.test")
        doc.name = "SR-1"
        file_doc = MagicMock(name="FILE-1", file_url="/private/files/evidence.pdf")
        field = MagicMock(permlevel=0)
        with (
            patch.object(frappe, "session") as session,
            patch.object(session, "user", "pm@example.test"),
            patch.object(frappe, "get_roles", return_value=["EGID Project Manager"]),
            patch("egid_core.security.has_conflicted_egid_roles", return_value=False),
            patch.object(frappe, "get_doc", return_value=doc),
            patch.object(frappe, "get_meta", return_value=MagicMock(get_field=lambda name: field)),
            patch("frappe.utils.file_manager.save_file", return_value=file_doc) as save_file,
            patch.object(frappe, "request", request, create=True),
        ):
            result = requests_api.upload_private_request_file(
                "EGID Service Request", "SR-1", "provider_agreement_file"
            )
        self.assertEqual(save_file.call_args.kwargs["is_private"], 1)
        self.assertEqual(file_doc.attached_to_doctype, "EGID Service Request")
        self.assertEqual(file_doc.attached_to_name, "SR-1")
        self.assertEqual(file_doc.attached_to_field, "provider_agreement_file")
        self.assertEqual(file_doc.is_private, 1)
        self.assertEqual(result["is_private"], 1)
        doc.save.assert_called_once_with(ignore_permissions=True)



    def test_document_save_failure_deletes_new_file_and_reraises(self):
        uploaded = MagicMock(filename="evidence.pdf", stream=io.BytesIO(b"evidence"))
        request = MagicMock(files={"file": uploaded})
        doc = MagicMock(requested_by="client@example.test")
        doc.name = "SR-FAIL"
        doc.save.side_effect = RuntimeError("document save failed")
        file_doc = MagicMock(name="FILE-ORPHAN", file_url="/private/files/evidence.pdf")
        field = MagicMock(permlevel=0)
        with (
            patch.object(frappe, "session") as session,
            patch.object(session, "user", "pm@example.test"),
            patch.object(frappe, "get_roles", return_value=["EGID Project Manager"]),
            patch("egid_core.security.has_conflicted_egid_roles", return_value=False),
            patch.object(frappe, "get_doc", return_value=doc),
            patch.object(frappe, "get_meta", return_value=MagicMock(get_field=lambda name: field)),
            patch("frappe.utils.file_manager.save_file", return_value=file_doc),
            patch.object(frappe, "delete_doc") as delete_doc,
            patch.object(frappe, "request", request, create=True),
        ):
            with self.assertRaisesRegex(RuntimeError, "document save failed"):
                requests_api.upload_private_request_file(
                    "EGID Service Request", "SR-FAIL", "provider_agreement_file"
                )
        delete_doc.assert_called_once_with(
            "File", file_doc.name, ignore_permissions=True, force=True
        )

    def test_finance_upload_requires_and_accepts_permlevel_two_field(self):
        uploaded = MagicMock(filename="finance.pdf", stream=io.BytesIO(b"finance"))
        request = MagicMock(files={"file": uploaded})
        doc = MagicMock(requested_by="client@example.test")
        doc.name = "SR-2"
        file_doc = MagicMock(name="FILE-2", file_url="/private/files/finance.pdf")
        field = MagicMock(permlevel=2)
        with (
            patch.object(frappe, "session") as session,
            patch.object(session, "user", "finance@example.test"),
            patch.object(frappe, "get_roles", return_value=["EGID Finance Officer"]),
            patch("egid_core.security.has_conflicted_egid_roles", return_value=False),
            patch.object(frappe, "get_doc", return_value=doc),
            patch.object(frappe, "get_meta", return_value=MagicMock(get_field=lambda name: field)),
            patch.object(requests_api, "_require_finance_operator") as finance_guard,
            patch("frappe.utils.file_manager.save_file", return_value=file_doc) as save_file,
            patch.object(frappe, "request", request, create=True),
        ):
            result = requests_api.upload_private_request_file(
                "EGID Service Request", "SR-2", "service_cost_confirmation_file"
            )
        finance_guard.assert_called_once()
        self.assertEqual(save_file.call_args.kwargs["is_private"], 1)
        self.assertEqual(file_doc.attached_to_field, "service_cost_confirmation_file")
        self.assertEqual(file_doc.is_private, 1)
        self.assertEqual(result["is_private"], 1)



class TestPrivateRequestUploadControllerValidation(unittest.TestCase):
    @staticmethod
    def _document(changed_field, current_value="new-value"):
        from types import SimpleNamespace
        from egid_core.egid_services.doctype.egid_service_request.egid_service_request import (
            EGIDServiceRequest,
        )

        doc = MagicMock()
        doc.is_new.return_value = False
        doc.meta.fields = [
            SimpleNamespace(fieldname=changed_field),
            SimpleNamespace(fieldname="subject"),
        ]
        prior = {changed_field: "old-value", "subject": "unchanged"}
        current = dict(prior)
        current[changed_field] = current_value
        # Give protected financial fields concrete, unchanged values before
        # building the synthetic before-save snapshot. MagicMock defaults are
        # distinct from the real values assigned below and falsely trigger
        # the controller's financial-tampering guard.
        protected_defaults = {
            "consultation_amount_paid": 0,
            "consultation_remaining_balance": 0,
            "consultation_payment_status": "Not Required",
            "consultation_payment_reviewed_by": None,
            "consultation_payment_reviewed_on": None,
            "consultation_payment_review_note": None,
            "finance_review_status": None,
            "finance_reviewed_by": None,
            "finance_reviewed_on": None,
            "finance_review_note": None,
            "owner_approval_status": None,
            "owner_approved_by": None,
            "owner_approved_on": None,
            "owner_approval_note": None,
        }
        for fieldname, value in protected_defaults.items():
            setattr(doc, fieldname, value)

        previous = MagicMock()
        previous.get.side_effect = lambda fieldname: prior.get(fieldname)
        for fieldname in (
            "consultation_amount_paid", "consultation_remaining_balance",
            "consultation_payment_status", "consultation_payment_reviewed_by",
            "consultation_payment_reviewed_on", "consultation_payment_review_note",
            "finance_review_status", "finance_reviewed_by", "finance_reviewed_on",
            "finance_review_note", "owner_approval_status", "owner_approved_by",
            "owner_approved_on", "owner_approval_note",
        ):
            setattr(previous, fieldname, getattr(doc, fieldname, None))
        doc.get_doc_before_save.return_value = previous
        doc.get.side_effect = lambda fieldname: current.get(fieldname)
        doc.requested_by = "client@example.test"
        doc.contact_phone = "01000000000"
        doc.contact_email = None
        doc.contact_data_consent = 1
        doc.consent_text = "consent"
        doc.consent_timestamp = "2026-12-22 10:00:00"
        doc.privacy_policy_version = "2026-12-12"
        doc.consent_purpose = "service response"
        doc.service_catalog_item = None
        doc.external_provider_selected = 0
        doc.external_provider_agreement_signed = 0
        doc.provider_agreement_file = current.get("provider_agreement_file")
        doc.service_cost_confirmed = 0
        doc.request_type = "Service Request"
        doc.consultation_appointment_status = "Not Requested"
        doc.consultation_fee_currency = "EGP"
        doc.validate = EGIDServiceRequest.validate.__get__(doc, EGIDServiceRequest)
        return doc

    def _validate_as(self, doc, roles, user="actor@example.test"):
        from egid_core.api.v1.requests import _temporary_flag
        from egid_core.egid_services.doctype.egid_service_request.egid_service_request import (
            EGIDServiceRequest,
        )

        def finance_guard(*args, **kwargs):
            if "EGID Finance Officer" not in roles:
                raise frappe.PermissionError("Finance role required.")
            return True

        with (
            patch.object(frappe, "session") as session,
            patch.object(session, "user", user),
            patch.object(frappe, "get_roles", return_value=roles),
            patch("egid_core.security.has_conflicted_egid_roles", return_value=False),
            patch("egid_core.security.require_finance_operator", side_effect=finance_guard),
            _temporary_flag("egid_service_request_private_upload_action"),
        ):
            EGIDServiceRequest.validate(doc)

    def test_provider_agreement_denies_owning_client(self):
        with self.assertRaises(frappe.PermissionError):
            self._validate_as(
                self._document("provider_agreement_file"),
                ["EGID Client"], "client@example.test",
            )

    def test_provider_agreement_allows_approved_staff(self):
        actors = (
            (["EGID Project Manager"], "pm@example.test"),
            (["EGID Owner"], "owner@example.test"),
            (["EGID Brokerage Officer"], "broker@example.test"),
            (["System Manager"], "system@example.test"),
        )
        for roles, user in actors:
            with self.subTest(roles=roles):
                self._validate_as(self._document("provider_agreement_file"), roles, user)

    def test_provider_agreement_denies_finance_only(self):
        with self.assertRaises(frappe.PermissionError):
            self._validate_as(
                self._document("provider_agreement_file"),
                ["EGID Finance Officer"], "finance@example.test",
            )

    def test_service_cost_confirmation_allows_finance_only(self):
        self._validate_as(
            self._document("service_cost_confirmation_file"),
            ["EGID Finance Officer"], "finance@example.test",
        )

    def test_service_cost_confirmation_denies_project_manager_and_client(self):
        for roles, user in (
            (["EGID Project Manager"], "pm@example.test"),
            (["EGID Client"], "client@example.test"),
        ):
            with self.subTest(roles=roles):
                with self.assertRaises(frappe.PermissionError):
                    self._validate_as(
                        self._document("service_cost_confirmation_file"), roles, user
                    )

    def test_private_upload_action_rejects_unrelated_changed_field(self):
        with self.assertRaises(frappe.PermissionError):
            self._validate_as(
                self._document("subject"), ["EGID Project Manager"], "pm@example.test"
            )


class TestTemporaryFlag(unittest.TestCase):
    def test_absent_flag_is_removed_after_context(self):
        name = "egid_test_p1_absent_flag"
        frappe.flags.pop(name, None)
        with requests_api._temporary_flag(name):
            self.assertIs(frappe.flags[name], True)
        self.assertNotIn(name, frappe.flags)

    def test_existing_flag_value_is_restored_exactly_even_on_error(self):
        name = "egid_test_p1_existing_flag"
        previous = {"sentinel": object()}
        frappe.flags[name] = previous
        try:
            with self.assertRaisesRegex(RuntimeError, "expected"):
                with requests_api._temporary_flag(name):
                    raise RuntimeError("expected")
            self.assertIs(frappe.flags[name], previous)
        finally:
            frappe.flags.pop(name, None)


if __name__ == "__main__":
    unittest.main()
