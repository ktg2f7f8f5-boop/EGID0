from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from egid_core import database_setting, master_data, money_seats, owner_recovery
from egid_core.api.v1 import money_seats as api

# Every step of money goes through one of these. Taken out of one of them, the check is missed here.
STEPS = {
    "a step of a payment, a deal or a receipt": (lambda: money_seats.require_seat("payment_release_test"), "database_setting"),
    "a confirmation is stored": (lambda: money_seats.store("nobody@egid.test", "Confirmed"), "database_setting"),
    "a confirmation is decided": (lambda: api.whole_or_nothing(lambda name: "went on")("x"), "database_setting"),
    "a paper of money is written or submitted": (lambda: master_data.guard_payment(frappe._dict(doctype="Payment Order", name="x", references=[], flags=frappe._dict())), "guard_payment"),
    "a paper of money is cancelled": (lambda: master_data.guard_payment_cancel(frappe._dict(doctype="Journal Entry", name="x")), "guard_payment_cancel"),
    "the owner's recovery": (lambda: owner_recovery.recover("restore", "nobody@egid.test", "Administrator", "x", "a reason that is long enough"), None),
}


class TestDatabaseSetting(IntegrationTestCase):
    """The connection of this test is really set to the other value. What a whole server does with it is in database_setting_acceptance."""

    def setUp(self):
        self.addCleanup(self.set, "OFF")
        self.enterContext(patch.object(frappe.local, "lang", "en"))
        self.set("OFF")

    def set(self, value, isolation="REPEATABLE READ"):
        frappe.db.sql(f"set session innodb_snapshot_isolation = {value}")
        frappe.db.sql(f"set session transaction isolation level {isolation}")
        frappe.local.egid_database_differs = None

    def refused(self, step):
        """The error of this rule, and no other one: an unknown account also ends in an error."""
        try:
            step()
        except (frappe.PermissionError, owner_recovery.Refused) as error:
            return "database server is not set up" in str(error)
        except Exception:
            return False
        return False

    def test_no_step_of_money_with_the_other_setting(self):
        for label, (step, _rule) in STEPS.items():
            with self.subTest(label):
                self.set("ON")
                self.assertTrue(self.refused(step))
                self.set("OFF")
                self.assertFalse(self.refused(step))

    def test_each_refusal_is_on_record(self):
        for label, (step, rule) in STEPS.items():
            if rule:
                with self.subTest(label), patch("egid_core.refusals.record") as kept:
                    self.set("ON")
                    self.assertTrue(self.refused(step))
                    self.assertEqual([call.args[0] for call in kept.call_args_list], [rule])

    def test_a_weaker_level_of_isolation_counts_too(self):
        for level in ("READ COMMITTED", "READ UNCOMMITTED"):
            self.set("OFF", level)
            self.assertTrue(self.refused(STEPS["a step of a payment, a deal or a receipt"][0]), level)

    def test_a_server_that_does_not_say_counts_as_wrong(self):
        with patch.object(frappe.db, "sql", return_value=()):
            frappe.local.egid_database_differs = None
            self.assertEqual(database_setting.differs(), {"transaction_isolation": "unknown"})
        with patch.object(frappe.db, "sql", return_value=(("tx_isolation", "REPEATABLE-READ"),)):  # before MariaDB 11.1, which has no snapshot isolation
            frappe.local.egid_database_differs = None
            self.assertEqual(database_setting.differs(), {})
        frappe.local.egid_database_differs = None
