import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, now_datetime
from unittest.mock import patch

from egid_core import deal_check, owner_identity
from egid_core.api.v1 import deal_rules
from egid_core.deal_check import RULE
from egid_core.tests.owners import one_owner, seated


class TestDealCheck(IntegrationTestCase):
    """Who may confirm which deal. The whole way over HTTP is in deal_attack_acceptance."""

    def setUp(self):
        frappe.set_user("Administrator")
        self.addCleanup(frappe.set_user, "Administrator")
        self.owner, self.verifier, self.broker = self._user("EGID Owner"), self._user("EGID Verification Officer"), self._user("EGID Brokerage Officer")
        one_owner(self, self.owner)
        seated(self.verifier)
        frappe.db.delete(RULE)  # taken back with the test
        self.real_touched = deal_check.touched
        writers = patch.object(deal_check, "touched", side_effect=lambda deal: {deal.owner, deal.requested_by})
        writers.start()
        self.addCleanup(writers.stop)

    def _user(self, role):
        return frappe.get_doc({"doctype": "User", "email": f"check-{frappe.generate_hash(length=8)}@egid.test", "first_name": "Demo", "send_welcome_email": 0, "roles": [{"role": role}]}).insert(ignore_permissions=True).name

    def deal(self, amount=100, currency="EGP", **values):
        return frappe._dict({"doctype": deal_check.DEAL, "name": "D", "owner": self.broker, "requested_by": self.broker, "agreed_amount": amount, "currency": currency, "creation": now_datetime(), **values})

    def place(self, who, deal):
        frappe.set_user(who)
        try:
            return deal_check.require_checker(deal)[0]
        except frappe.PermissionError:
            return None
        finally:
            frappe.set_user("Administrator")

    def rule(self, method, *values):
        frappe.set_user(self.owner)
        try:
            return method(*values)
        finally:
            frappe.set_user("Administrator")

    def test_without_a_limit_the_owner_confirms_every_deal(self):
        self.assertIsNone(deal_check.limit())
        self.assertEqual((self.place(self.owner, self.deal(1)), self.place(self.verifier, self.deal(1)), self.place(self.broker, self.deal(1))), ("Owner", None, None))

    def test_the_limit_itself_belongs_to_the_owner(self):
        self.rule(deal_rules.set_deal_limit, 100, "EGP", "Synthetic")
        for amount, currency, officer in ((99.99, "EGP", "Verification Officer"), (100, "EGP", None), (100.01, "EGP", None), (1, "USD", None), (1, "EUR", None)):
            with self.subTest(amount=amount, currency=currency):
                self.assertEqual(self.place(self.verifier, self.deal(amount, currency)), officer)
                self.assertEqual(self.place(self.owner, self.deal(amount, currency)), "Owner")

    def test_the_limit_in_force_counts_and_not_the_newest_record(self):
        self.rule(deal_rules.set_deal_limit, 100, "EGP", "Synthetic")
        self.rule(deal_rules.set_deal_limit, 10 ** 9, "EGP", "Synthetic", str(add_days(now_datetime(), 1)))
        self.assertEqual(deal_check.limit().amount, 100)
        self.assertIsNone(self.place(self.verifier, self.deal(500)))

    def test_nobody_confirms_a_deal_that_they_touched(self):
        self.rule(deal_rules.set_deal_limit, 100, "EGP", "Synthetic")
        for field in ("owner", "requested_by"):
            self.assertIsNone(self.place(self.verifier, self.deal(1, **{field: self.verifier})))
            self.assertIsNone(self.place(self.owner, self.deal(1, **{field: self.owner})))

    def test_a_deal_of_the_owner_waits_for_a_substitute_named_before(self):
        mine = lambda **values: self.deal(owner=self.owner, **values)
        self.assertEqual((self.place(self.owner, mine()), self.place(self.verifier, mine())), (None, None))
        early = add_days(now_datetime(), -1)
        name = self.rule(deal_rules.name_deal_substitute, self.verifier, "Synthetic")["name"]
        self.assertIsNone(self.place(self.verifier, mine(creation=early)))
        self.assertEqual(self.place(self.verifier, mine()), "Substitute of the Owner")
        self.assertIsNone(self.place(self.verifier, self.deal()), "the substitute stands in only where the owner cannot")
        self.assertIsNone(self.place(self.verifier, mine(requested_by=self.verifier)))
        with self.assertRaises(frappe.ValidationError):  # named twice, one end would not be enough
            self.rule(deal_rules.name_deal_substitute, self.verifier, "Synthetic")
        self.rule(deal_rules.end_deal_substitute, name, "Synthetic")
        self.assertIsNone(self.place(self.verifier, mine()))

    def test_a_deal_of_the_owner_below_the_limit_waits_for_the_substitute_too(self):
        self.rule(deal_rules.set_deal_limit, 100, "EGP", "Synthetic")
        for field in ("owner", "requested_by"):
            with self.subTest(field):
                self.assertIsNone(self.place(self.verifier, self.deal(1, **{field: self.owner})))
        self.rule(deal_rules.name_deal_substitute, self.verifier, "Synthetic")
        self.assertEqual(self.place(self.verifier, self.deal(1, owner=self.owner)), "Substitute of the Owner")
        self.assertEqual(self.place(self.verifier, self.deal(1)), "Verification Officer")

    def test_what_an_owner_before_decided_does_not_count(self):
        self.rule(deal_rules.set_deal_limit, 100, "EGP", "Synthetic")
        self.rule(deal_rules.name_deal_substitute, self.verifier, "Synthetic")
        frappe.db.sql(f"update `tab{RULE}` set set_by = %s", self.broker)
        self.assertIsNone(deal_check.limit())
        self.assertIsNone(self.place(self.verifier, self.deal(1)))
        self.assertIsNone(self.place(self.verifier, self.deal(1, owner=self.owner)))

    def test_whoever_wrote_the_offer_or_changed_the_deal_touched_it(self):
        offer = frappe._dict(doctype="EGID Brokerage Offer", name="O", owner=self.verifier)
        with patch.object(frappe, "get_doc", return_value=offer), patch("egid_core.governance._writers", side_effect=lambda doc: {self.owner} if doc.name == "D" else set()):
            self.assertEqual(self.real_touched(self.deal()), {self.broker, self.verifier, self.owner})

    def test_deals_from_before_are_marked_once_and_not_changed(self):
        names = [frappe.generate_hash(length=12) for _each in range(3)]
        for name, status, confirmed_by in zip(names, ("Completed", "Completed", "Pending"), (None, self.owner, None)):
            frappe.db.sql(f"insert into `tab{deal_check.DEAL}` (name, status, confirmed_by, modified, deal_reference) values (%s, %s, %s, '2026-01-01', %s)", (name, status, confirmed_by, name))
        before = frappe.db.get_default("egid_old_deals_marked")
        self.addCleanup(frappe.db.set_default, "egid_old_deals_marked", before)
        read = lambda: [frappe.db.sql(f"select {deal_check.UNCHECKED}, status, confirmed_by, date(modified) from `tab{deal_check.DEAL}` where name = %s", name)[0] for name in names]
        old = read()
        frappe.db.set_default("egid_old_deals_marked", "")
        deal_check.mark_old_once()
        self.assertEqual([row[0] for row in read()], [1, 0, 0])
        self.assertEqual([row[1:] for row in read()], [row[1:] for row in old])
        self.assertEqual([frappe.db.count("EGID Governance Log", {"record_type": deal_check.DEAL, "record_name": name}) for name in names], [1, 0, 0], "each mark has its line")
        frappe.db.sql(f"update `tab{deal_check.DEAL}` set {deal_check.UNCHECKED} = 0 where name = %s", names[0])
        deal_check.mark_old_once()
        self.assertEqual(read()[0][0], 0, "marked once, and never again")

    def test_a_verification_officer_sees_what_waits_and_what_they_confirmed(self):
        names = {}
        for label, status, confirmed_by in (("pending", "Pending", None), ("waiting", deal_check.WAITING, None), ("own", "Completed", self.verifier), ("other", "Completed", self.owner)):
            names[label] = frappe.generate_hash(length=12)
            frappe.db.sql(f"insert into `tab{deal_check.DEAL}` (name, status, confirmed_by, deal_reference) values (%s, %s, %s, %s)", (names[label], status, confirmed_by, names[label]))
        for person, wanted in ((self.verifier, {"waiting", "own"}), (self.owner, set(names))):
            frappe.set_user(person)
            listed = set(frappe.get_list(deal_check.DEAL, {"name": ["in", list(names.values())]}, pluck="name"))
            self.assertEqual({label for label in names if names[label] in listed}, wanted)
            self.assertEqual({label for label in names if deal_check.deal_has_permission(frappe.get_doc(deal_check.DEAL, names[label]))}, wanted)

    def test_a_seat_that_ended_since_the_page_was_opened_does_not_confirm(self):
        self.rule(deal_rules.set_deal_limit, 100, "EGP", "Synthetic")
        frappe.set_user(self.verifier)
        with patch("egid_core.security.require_verification_officer"):  # as the request saw it when it began
            self.assertEqual(deal_check.require_checker(self.deal(1), held=True)[0], "Verification Officer")
            frappe.db.sql("update `tabEGID Money Seat` set status = 'Closed' where account = %s", self.verifier)
            with self.assertRaises(frappe.PermissionError):
                deal_check.require_checker(self.deal(1), held=True)

    def test_only_the_owner_decides_and_a_decision_stays(self):
        for person in (self.verifier, self.broker):
            frappe.set_user(person)
            with self.assertRaises(frappe.PermissionError):
                deal_rules.set_deal_limit(1, "EGP", "Synthetic")
        frappe.set_user("Administrator")
        name = self.rule(deal_rules.set_deal_limit, 100, "EGP", "Synthetic")["name"]
        frappe.set_user(self.owner)
        doc = frappe.get_doc(RULE, name)
        doc.amount = 5
        with self.assertRaises(frappe.PermissionError):
            doc.save(ignore_permissions=True)
        with self.assertRaises(frappe.PermissionError):
            frappe.delete_doc(RULE, name, ignore_permissions=True)
        for values in ((0, "EGP", "x"), (5, None, "x"), (5, "EGP", " "), (5, "EGP", "x", str(add_days(now_datetime(), -1)))):
            with self.subTest(values=values), self.assertRaises(frappe.ValidationError):
                deal_rules.set_deal_limit(*values)
        for person in (self.owner, self.broker, self._as_admin("EGID Verification Officer")):
            with self.assertRaises(frappe.ValidationError):  # not another person, not an officer, not confirmed
                deal_rules.name_deal_substitute(person, "Synthetic")

    def _as_admin(self, role):
        frappe.set_user("Administrator")
        try:
            return self._user(role)
        finally:
            frappe.set_user(self.owner)

    def test_what_was_completed_before_the_check_is_marked_once(self):
        with patch.object(frappe.db, "sql") as sql, patch.object(frappe.db, "get_default", return_value="then"):
            deal_check.mark_old_once()
        sql.assert_not_called()
        self.assertTrue(deal_check.stands(frappe._dict(completed_without_check=1)))
        self.assertFalse(deal_check.stands(frappe._dict(status="Completed")))
