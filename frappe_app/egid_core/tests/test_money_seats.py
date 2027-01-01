import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils.password import update_password

from egid_core import money_seats, owner_identity
from egid_core.api.v1 import money_seats as api
from egid_core.tests.owners import keep_file, seated


class TestMoneySeats(IntegrationTestCase):
    """The rule itself. Every way over HTTP is in takeover_acceptance."""

    def setUp(self):
        frappe.set_user("Administrator")
        self.owner, self.finance, self.other = (self._user(role) for role in ("EGID Owner", "EGID Finance Officer", "Employee"))
        self.addCleanup(frappe.set_user, "Administrator")
        keep_file(self)

    def _user(self, role):
        name = frappe.get_doc({"doctype": "User", "email": f"seat-{frappe.generate_hash(length=8)}@egid.test", "first_name": "Demo", "send_welcome_email": 0, "roles": [{"role": role}]}).insert(ignore_permissions=True).name
        update_password(name, "Seat-" + frappe.generate_hash(length=12))
        return name

    def test_a_seat_follows_the_account_and_not_the_record(self):
        self.assertFalse(money_seats.confirmed(self.finance))
        money_seats.store(self.finance, "Confirmed")
        self.assertTrue(money_seats.confirmed(self.finance))
        update_password(self.finance, "Seat-" + frappe.generate_hash(length=12))  # written without saving the user record
        self.assertFalse(money_seats.confirmed(self.finance))
        money_seats.store(self.finance, "Confirmed")
        self.assertEqual(frappe.db.count(money_seats.SEAT, {"account": self.finance, "status": "Confirmed"}), 1)
        frappe.db.set_value("User", self.finance, "api_key", "made-later")
        self.assertFalse(money_seats.confirmed(self.finance))

    def test_a_job_needs_the_seat_and_the_server_console_does_not(self):
        frappe.set_user(self.finance)
        money_seats.require_seat("money_test")
        frappe.local.job = frappe._dict(method="test")
        self.addCleanup(setattr, frappe.local, "job", None)
        self.assertRaises(frappe.PermissionError, money_seats.require_seat, "money_test")

    def test_only_an_account_with_a_money_role_gets_a_seat(self):
        self.assertRaises(frappe.ValidationError, money_seats.store, self.other, "Confirmed")
        self.assertRaises(frappe.PermissionError, money_seats.store, self.owner, "Confirmed")  # the role alone, and the server named somebody else

    def test_who_counts_as_the_owner(self):
        """The one that the server names, also while the own confirmation is broken. Never confirmed, or named before, does not count."""
        self.assertFalse(owner_identity.owner_account(self.owner))
        seated(self.owner)
        self.assertTrue(owner_identity.owner_ready())
        update_password(self.owner, "Seat-" + frappe.generate_hash(length=12))
        self.assertTrue(owner_identity.owner_account(self.owner))
        self.assertFalse(owner_identity.owner_ready())
        after = self._user("EGID Owner")
        seated(after)
        self.assertFalse(owner_identity.owner_account(self.owner))
        self.assertEqual(owner_identity.owner(), after)
        seated(self.finance)
        self.assertFalse(owner_identity.owner_account(self.finance))

    def test_the_owners_account_is_kept(self):
        person = frappe.get_doc("User", self.owner)
        person.enabled = 0
        person.save()  # nobody confirmed this one yet
        person.enabled = 1
        person.save()
        seated(self.owner)
        for change in ({"enabled": 0}, {"roles": []}, {"new_password": "Other-" + frappe.generate_hash(length=12)}, {"login_after": 3}, {"restrict_ip": "10.1.1.1"}, {"api_key": "x"}):
            with self.subTest(change=change):
                self.assertRaises(frappe.PermissionError, frappe.get_doc("User", self.owner).update(change).save)
        self.assertRaises(frappe.PermissionError, frappe.delete_doc, "User", self.owner, force=True)
        frappe.get_doc("User", self.owner).update({"bio": "x"}).save()
        self.assertRaises(frappe.PermissionError, owner_identity.impersonate, self.owner, "help")

    def test_the_owner_needs_the_code_and_no_owner_is_confirmed_in_the_desk(self):
        waiting = money_seats.store(self.finance, "Awaiting Owner")
        api._save(waiting, code=money_seats._keyed(waiting.name, "12345678"))
        seated(self.owner)
        own = money_seats.store(self.owner, "Awaiting Owner")
        api._save(own, code=money_seats._keyed(own.name, "12345678"))
        frappe.set_user(self.owner)
        self.assertRaises(frappe.PermissionError, api.decide_money_seat, own.name, "Confirmed", "me", "12345678")
        self.assertEqual(api.decide_money_seat(waiting.name, "Confirmed", "spoke to them", "1234 5678")["status"], "Confirmed")
        self.assertTrue(money_seats.confirmed(self.finance))

    def test_nobody_edits_or_deletes_a_seat(self):
        seat = money_seats.store(self.finance, "Awaiting Owner")
        for user in (self.owner, "Administrator"):
            frappe.set_user(user)
            seat.reload()
            seat.status = "Confirmed"
            self.assertRaises(frappe.PermissionError, seat.save, ignore_permissions=True)
            self.assertRaises(frappe.PermissionError, frappe.delete_doc, money_seats.SEAT, seat.name, ignore_permissions=True, force=True)
