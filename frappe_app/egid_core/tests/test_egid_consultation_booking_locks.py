import frappe
from frappe.tests.utils import FrappeTestCase


class TestEGIDConsultationBookingLocks(FrappeTestCase):
    def test_booking_mutex_locks_every_day_touched_by_interval(self):
        from egid_core.api.v1.requests import _lock_consultation_days

        starts_on = frappe.utils.get_datetime("2098-04-10 23:30:00")
        ends_on = frappe.utils.get_datetime("2098-04-11 00:30:00")
        lock_keys = _lock_consultation_days(starts_on, ends_on)

        self.assertEqual(lock_keys, ["2098-04-10", "2098-04-11"])
        for lock_key in lock_keys:
            self.assertTrue(frappe.db.exists("EGID Consultation Day Lock", lock_key))

    def test_booking_mutex_is_idempotent_for_same_day(self):
        from egid_core.api.v1.requests import _lock_consultation_days

        starts_on = frappe.utils.get_datetime("2098-04-12 10:00:00")
        ends_on = frappe.utils.get_datetime("2098-04-12 11:00:00")
        first = _lock_consultation_days(starts_on, ends_on)
        second = _lock_consultation_days(starts_on, ends_on)

        self.assertEqual(first, ["2098-04-12"])
        self.assertEqual(second, first)
        self.assertEqual(
            frappe.db.count("EGID Consultation Day Lock", {"lock_date": "2098-04-12"}),
            1,
        )

    def test_booking_mutex_doctype_is_not_customer_writable(self):
        meta = frappe.get_meta("EGID Consultation Day Lock")
        self.assertTrue(meta.issingle is False)
        self.assertEqual(meta.get_field("lock_date").fieldtype, "Date")
        roles = {row.role for row in meta.permissions}
        self.assertNotIn("EGID Client", roles)
