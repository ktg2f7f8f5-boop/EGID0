from queue import Queue
from threading import Event, Thread
from unittest.mock import MagicMock, patch
from uuid import uuid4

import frappe
from frappe.tests.utils import FrappeTestCase

from egid_core.api.v1 import brokerage
from egid_core.database_setting import differs


class TestEGIDBrokerageWorkflow(FrappeTestCase):
    def setUp(self):
        # Settings, texts and record types are read once here, so that a mock below never meets a cold cache.
        frappe.utils.now_datetime()
        frappe._("Not permitted")
        frappe.get_meta("Error Log")
        differs()  # asked once for each connection

    def _offer(self):
        offer = MagicMock()
        offer.name = "EGID-OFR-TEST"
        offer.status = "Submitted"
        offer.brokerage_case = "EGID-CASE-TEST"
        offer.accepted_on = None
        return offer

    def test_brokerage_case_records_are_non_deletable(self):
        meta = frappe.get_meta("EGID Brokerage Case")
        self.assertFalse(any(permission.delete for permission in meta.permissions))
        doc = frappe.get_doc({"doctype": "EGID Brokerage Case"})
        with self.assertRaises(frappe.PermissionError):
            doc.on_trash()

    def test_system_manager_and_broker_dual_role_cannot_execute_brokerage_workflow(self):
        offer = self._offer()
        with (
            patch.dict(frappe.session, {"user": "dual-broker-admin@example.test"}),
            patch("egid_core.api.v1.brokerage.frappe.get_roles",
                  return_value={"System Manager", "EGID Brokerage Officer"}),
            patch("egid_core.security.frappe.log_error"),
            patch("egid_core.security.frappe.logger"),
            patch("egid_core.security.frappe.throw", side_effect=frappe.PermissionError),
            patch("egid_core.api.v1.brokerage.frappe.get_doc") as get_doc,
        ):
            with self.assertRaises(frappe.PermissionError):
                brokerage.transition_offer(offer.name, "Accepted")
            with self.assertRaises(frappe.PermissionError):
                brokerage.submit_mandate("EGID-MAN-TEST")
        get_doc.assert_not_called()

    def test_mandate_approval_is_separate_from_brokerage_execution(self):
        mandate = MagicMock()
        mandate.name = "EGID-MAN-TEST"
        mandate.status = "Pending Approval"
        mandate.document_template = None
        with (
            patch.dict(frappe.session, {"user": "broker-only@example.test"}),
            patch("egid_core.api.v1.brokerage.frappe.get_roles", return_value={"EGID Brokerage Officer"}),
            patch("egid_core.security.frappe.log_error"),
            patch("egid_core.security.frappe.logger"),
            patch("egid_core.security.frappe.throw", side_effect=frappe.PermissionError),
            patch("egid_core.api.v1.brokerage.frappe.get_doc") as get_doc,
        ):
            with self.assertRaises(frappe.PermissionError):
                brokerage.approve_mandate(mandate.name)
        get_doc.assert_not_called()

        with (
            patch.dict(frappe.session, {"user": "mandate-approver@example.test"}),
            patch("egid_core.api.v1.brokerage.frappe.get_roles", return_value={"System Manager"}),
            patch("egid_core.api.v1.brokerage.frappe.get_doc", return_value=mandate),
            patch("egid_core.api.v1.brokerage.frappe.utils.now_datetime", return_value="2026-12-15 10:00:00"),
            patch("egid_core.api.v1.brokerage._save_workflow_action",
                  return_value={"name": mandate.name, "status": "Active"}) as save_action,
        ):
            result = brokerage.approve_mandate(mandate.name)
        self.assertEqual(result["status"], "Active")
        self.assertEqual(mandate.approved_by, "mandate-approver@example.test")
        save_action.assert_called_once_with(mandate)

    def test_acceptance_locks_case_then_checks_for_existing_accepted_offer(self):
        offer = self._offer()
        with patch("egid_core.api.v1.brokerage.frappe.get_roles", return_value={"EGID Brokerage Officer"}):
            with patch.dict(frappe.session, {"user": "brokerage-workflow-test@example.test"}):
                with patch("egid_core.api.v1.brokerage.frappe.get_doc", return_value=offer):
                    with patch("egid_core.api.v1.brokerage.frappe.db.sql", side_effect=[[{"name": offer.brokerage_case}], [{"name": offer.name, "status": "Submitted", "brokerage_case": offer.brokerage_case}], []]) as sql:
                        with patch("egid_core.api.v1.brokerage.frappe.utils.now_datetime", return_value="2026-12-14 20:00:00"):
                            with patch.object(offer, "save") as save:
                                result = brokerage.transition_offer(offer.name, "Accepted")

        self.assertEqual(result["status"], "Accepted")
        self.assertEqual(offer.accepted_on, "2026-12-14 20:00:00")
        self.assertEqual(sql.call_count, 3)
        self.assertIn("tabEGID Brokerage Case", sql.call_args_list[0].args[0])
        self.assertIn("FOR UPDATE", sql.call_args_list[0].args[0])
        self.assertIn("tabEGID Brokerage Offer", sql.call_args_list[1].args[0])
        self.assertIn("FOR UPDATE", sql.call_args_list[1].args[0])
        save.assert_called_once()

    def test_acceptance_is_rejected_when_case_already_has_accepted_offer(self):
        offer = self._offer()
        with patch("egid_core.api.v1.brokerage.frappe.get_roles", return_value={"EGID Brokerage Officer"}):
            with patch.dict(frappe.session, {"user": "brokerage-workflow-test@example.test"}):
                with patch("egid_core.api.v1.brokerage.frappe.get_doc", return_value=offer):
                    with patch(
                        "egid_core.api.v1.brokerage.frappe.db.sql",
                        side_effect=[[{"name": offer.brokerage_case}], [{"name": offer.name, "status": "Submitted", "brokerage_case": offer.brokerage_case}], [{"name": "EGID-OFR-OTHER"}]],
                    ) as sql:
                        with patch.object(offer, "save") as save:
                            with self.assertRaises(frappe.ValidationError):
                                brokerage.transition_offer(offer.name, "Accepted")

        self.assertEqual(sql.call_count, 3)
        save.assert_not_called()

    def test_offer_transition_rejects_stale_orm_status_after_row_lock(self):
        offer = self._offer()
        locked_offer = {"name": offer.name, "status": "Withdrawn", "brokerage_case": offer.brokerage_case}
        with patch("egid_core.api.v1.brokerage.frappe.get_roles", return_value={"EGID Brokerage Officer"}):
            with patch.dict(frappe.session, {"user": "brokerage-workflow-test@example.test"}):
                with patch("egid_core.api.v1.brokerage.frappe.get_doc", return_value=offer):
                    with patch("egid_core.api.v1.brokerage.frappe.db.sql", side_effect=[[{"name": offer.brokerage_case}], [locked_offer]]) as sql:
                        with patch.object(offer, "save") as save:
                            with self.assertRaises(frappe.ValidationError):
                                brokerage.transition_offer(offer.name, "Accepted")
        self.assertEqual(sql.call_count, 2)
        self.assertIn("FOR UPDATE", sql.call_args_list[0].args[0])
        self.assertIn("FOR UPDATE", sql.call_args_list[1].args[0])
        save.assert_not_called()

    def test_complete_deal_locks_and_uses_current_deal_state(self):
        deal = MagicMock()
        deal.name = "EGID-DAL-TEST"
        deal.status = "Pending"
        deal.mandate = "EGID-MAN-TEST"
        deal.brokerage_case = "EGID-CASE-TEST"
        mandate = MagicMock()
        case = MagicMock()
        locked = {
            "name": deal.name,
            "status": "Pending",
            "mandate": deal.mandate,
            "brokerage_case": deal.brokerage_case,
        }
        with patch("egid_core.api.v1.brokerage.frappe.get_roles", return_value={"EGID Brokerage Officer"}):
            with patch.dict(frappe.session, {"user": "brokerage-workflow-test@example.test"}):
                with patch("egid_core.api.v1.brokerage.frappe.db.sql", return_value=[locked]) as sql:
                    with patch("egid_core.api.v1.brokerage.frappe.get_doc", side_effect=[deal, mandate, case]):
                        with patch("egid_core.api.v1.brokerage.frappe.utils.now_datetime", return_value="2026-12-14 20:00:00"):
                            with (patch("egid_core.api.v1.brokerage._save_workflow_action", return_value={"name": deal.name, "status": "Awaiting Contract Check"}) as save_action,
                                  patch("egid_core.api.v1.brokerage._lock_asset_of"),
                                  patch("egid_core.deal_check.take", return_value="digest") as taken,
                                  patch("egid_core.api.v1.brokerage._refuse_second_sale") as second_sale):  # needs real records: deal_attack_acceptance
                                result = brokerage.complete_deal(deal.name, "AGREEMENT-001", "/private/files/contract.pdf")
        taken.assert_called_once_with(deal, "/private/files/contract.pdf")
        second_sale.assert_called_once_with(deal)

        self.assertEqual(result["status"], "Awaiting Contract Check")
        self.assertEqual(deal.status, "Awaiting Contract Check")
        self.assertEqual((deal.contract_file, deal.contract_hash, deal.requested_by), ("/private/files/contract.pdf", "digest", "brokerage-workflow-test@example.test"))
        self.assertEqual(deal.agreement_reference, "AGREEMENT-001")
        # Both end only when somebody else has confirmed the deal: test_deal_check and deal_attack_acceptance.
        self.assertNotEqual(mandate.status, "Completed")
        self.assertNotEqual(case.status, "Won")
        self.assertIn("FOR UPDATE", sql.call_args.args[0])
        self.assertEqual(sql.call_count, 1)
        save_action.assert_called_once_with(deal)
        mandate.save.assert_not_called()
        case.save.assert_not_called()

    def test_complete_deal_rejects_stale_pending_orm_snapshot(self):
        deal = MagicMock()
        deal.name = "EGID-DAL-TEST"
        deal.status = "Pending"  # Simulate a stale ORM snapshot.
        deal.mandate = "EGID-MAN-TEST"
        deal.brokerage_case = "EGID-CASE-TEST"
        locked = {
            "name": deal.name,
            "status": "Completed",
            "mandate": deal.mandate,
            "brokerage_case": deal.brokerage_case,
        }
        with patch("egid_core.api.v1.brokerage.frappe.get_roles", return_value={"EGID Brokerage Officer"}):
            with patch.dict(frappe.session, {"user": "brokerage-workflow-test@example.test"}):
                with patch("egid_core.api.v1.brokerage.frappe.db.sql", return_value=[locked]) as sql:
                    with patch("egid_core.api.v1.brokerage.frappe.get_doc", return_value=deal):
                        with patch("egid_core.api.v1.brokerage._save_workflow_action") as save_action, patch("egid_core.api.v1.brokerage._lock_asset_of"):
                            with self.assertRaises(frappe.ValidationError):
                                brokerage.complete_deal(deal.name, "AGREEMENT-001")

        self.assertIn("FOR UPDATE", sql.call_args.args[0])
        save_action.assert_not_called()

    def test_deal_cannot_be_created_twice_for_the_same_accepted_offer(self):
        from types import SimpleNamespace
        from egid_core.egid_brokerage.doctype.egid_brokerage_deal.egid_brokerage_deal import (
            EGIDBrokerageDeal,
        )

        deal = SimpleNamespace(accepted_offer="EGID-OFR-TEST")
        with (
            patch.dict(frappe.session, {"user": "brokerage-duplicate-test@example.test"}),
            patch("frappe.get_roles", return_value={"EGID Brokerage Officer"}),
            patch(
                "egid_core.egid_brokerage.doctype.egid_brokerage_deal.egid_brokerage_deal.frappe.db.exists",
                return_value="EGID-DAL-EXISTING",
            ),
        ):
            with self.assertRaises(frappe.ValidationError):
                EGIDBrokerageDeal.before_insert(deal)

    def test_accepted_offer_link_is_unique_in_deal_schema(self):
        field = frappe.get_meta("EGID Brokerage Deal").get_field("accepted_offer")
        self.assertIsNotNone(field)
        self.assertTrue(field.unique)

    def test_system_manager_cannot_create_commission_receipt_directly(self):
        from types import SimpleNamespace
        from egid_core.egid_brokerage.doctype.egid_brokerage_payment_receipt.egid_brokerage_payment_receipt import (
            EGIDBrokeragePaymentReceipt,
        )

        receipt = SimpleNamespace(
            receipt_reference="EGID-RCP-TEST",
            amount=1,
            evidence_file=None,
            is_new=lambda: True,
            confirmation_type="Manual Confirmation",
            confirmation_note="Attempt to bypass the finance-only workflow.",
        )
        with patch(
            "egid_core.egid_brokerage.doctype.egid_brokerage_payment_receipt.egid_brokerage_payment_receipt.frappe.get_roles",
            return_value={"System Manager"},
        ):
            with self.assertRaises(frappe.PermissionError):
                EGIDBrokeragePaymentReceipt.validate(receipt)

    def test_system_manager_cannot_issue_commission_directly(self):
        from types import SimpleNamespace
        from egid_core.egid_brokerage.doctype.egid_brokerage_commission.egid_brokerage_commission import (
            EGIDBrokerageCommission,
        )

        commission = SimpleNamespace(deal="EGID-DAL-TEST")
        with patch(
            "egid_core.egid_brokerage.doctype.egid_brokerage_commission.egid_brokerage_commission.frappe.get_roles",
            return_value={"System Manager"},
        ):
            with self.assertRaises(frappe.PermissionError):
                EGIDBrokerageCommission.before_insert(commission)

    def test_mariadb_independent_sessions_serialize_row_lock(self):
        if frappe.conf.db_type != "mariadb":
            self.skipTest("This concurrency test requires MariaDB/InnoDB.")

        site = frappe.local.site
        sites_path = frappe.local.sites_path
        table = "egid_lock_probe_" + uuid4().hex
        quoted_table = "`" + table + "`"
        frappe.db.sql_ddl(
            "CREATE TABLE " + quoted_table + " (name VARCHAR(140) PRIMARY KEY, value INT NOT NULL) ENGINE=InnoDB"
        )
        frappe.db.sql("INSERT INTO " + quoted_table + " (name, value) VALUES (%s, %s)", ("probe", 0))
        frappe.db.commit()

        first_locked = Event()
        release_first = Event()
        second_started = Event()
        second_locked = Event()
        errors = Queue()

        def session_worker(is_first):
            try:
                frappe.init(site=site, sites_path=sites_path)
                frappe.connect()
                frappe.db.sql("SET SESSION innodb_lock_wait_timeout = 10")
                frappe.db.sql("START TRANSACTION")
                if is_first:
                    frappe.db.sql("SELECT name FROM " + quoted_table + " WHERE name = %s FOR UPDATE", "probe")
                    first_locked.set()
                    if not release_first.wait(8):
                        raise TimeoutError("First MariaDB session was not released.")
                    frappe.db.commit()
                else:
                    second_started.set()
                    frappe.db.sql("SELECT name FROM " + quoted_table + " WHERE name = %s FOR UPDATE", "probe")
                    second_locked.set()
                    frappe.db.commit()
            except BaseException as exc:
                errors.put(exc)
            finally:
                try:
                    frappe.destroy()
                except Exception as close_error:
                    errors.put(close_error)

        first = Thread(target=session_worker, args=(True,), daemon=True)
        second = Thread(target=session_worker, args=(False,), daemon=True)
        try:
            first.start()
            self.assertTrue(first_locked.wait(8), "First independent MariaDB session did not acquire the row lock.")
            second.start()
            self.assertTrue(second_started.wait(8), "Second independent MariaDB session did not start its lock query.")
            self.assertFalse(
                second_locked.wait(0.5),
                "Second session acquired the row while the first session still held FOR UPDATE.",
            )
            release_first.set()
            self.assertTrue(second_locked.wait(8), "Second session did not acquire the row after the first committed.")
            first.join(8)
            second.join(8)
            self.assertFalse(first.is_alive(), "First MariaDB session did not finish.")
            self.assertFalse(second.is_alive(), "Second MariaDB session did not finish.")
            if not errors.empty():
                raise errors.get()
        finally:
            release_first.set()
            first.join(8)
            second.join(8)
            frappe.db.sql_ddl("DROP TABLE IF EXISTS " + quoted_table)
