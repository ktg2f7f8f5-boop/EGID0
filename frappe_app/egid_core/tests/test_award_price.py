"""The price that the owner approved is the price that stays. Real connections, so these records are stored and taken away again."""
import threading

import frappe
from frappe.tests.utils import FrappeTestCase

from egid_core.api.v1 import contracting
from egid_core.tests import test_contracting

BOQ, BID = "EGID BOQ", "EGID Contractor Bid"
CLOSED = "Bids are recorded only while the bill of quantities is issued."


class TestTheApprovedPriceStays(FrappeTestCase):
    _user, _new, _as, _contractor, _boq, _bid = (test_contracting.TestContracting.__dict__[name] for name in ("_user", "_new", "_as", "_contractor", "_boq", "_bid"))

    def setUp(self):
        self.addCleanup(self._forget)
        frappe.set_user("Administrator")
        test_contracting.TestContracting.setUp(self)
        self.boq = self._boq()
        self.bid = self._bid(self.boq, 10, 20).name  # 10 x 10 + 2 x 20 = 140
        self.contractor = frappe.db.get_value(BID, self.bid, "contractor")
        frappe.db.commit()

    def _forget(self):
        frappe.db.rollback()
        frappe.set_user("Administrator")
        project = getattr(self, "project", None)
        bills = frappe.get_all(BOQ, {"project": project}, pluck="name") or [""]
        bids = frappe.get_all(BID, {"boq": ["in", bills]}, ["name", "contractor"])
        frappe.db.delete("EGID Bid Price", {"parent": ["in", [row.name for row in bids] or [""]]})
        frappe.db.delete("EGID BOQ Item", {"parent": ["in", bills]})
        for doctype, names in ((BID, [row.name for row in bids]), (BOQ, bills), ("EGID Contractor", [row.contractor for row in bids]), ("EGID Project", [project])):
            frappe.db.delete(doctype, {"name": ["in", names or [""]]})
        frappe.db.commit()
        for user in filter(None, (getattr(self, name, None) for name in ("manager", "verifier", "owner"))):
            frappe.delete_doc("User", user, force=True, ignore_permissions=True)
        frappe.db.commit()

    def _start(self, user, call):
        """Another person, on a connection of their own, whose step is stored at its end."""
        site, answer = frappe.local.site, []

        def work():
            frappe.init(site)
            frappe.connect()
            try:
                frappe.set_user(user)
                answer.append(call())
                frappe.db.commit()
            except Exception as error:
                frappe.db.rollback()
                answer.append(error)
            finally:
                frappe.destroy()

        thread = threading.Thread(target=work)
        thread.start()
        return thread, answer

    def _elsewhere(self, user, call):
        thread, answer = self._start(user, call)
        thread.join(60)
        self.assertFalse(thread.is_alive())
        return answer[0]

    def _award(self):
        for user, call in ((self.manager, lambda: contracting.propose_award(self.boq, self.bid, "Best price")), (self.owner, lambda: contracting.decide_award(self.boq, "Approved"))):
            self.assertIsInstance(self._elsewhere(user, call), dict)

    def _dearer(self, hold=None):
        doc = frappe.get_doc(BID, self.bid)
        for row in doc.prices:
            row.unit_price *= 3
        if hold:
            check = type(doc).check
            doc.check = lambda: (check(doc), hold())
        doc.save()
        return doc.total

    def _stored(self):
        frappe.db.rollback()
        return frappe.db.get_value(BOQ, self.boq, "status"), frappe.db.get_value(BID, self.bid, "total")

    def _begins_before(self, step):
        """The step belongs to a page and a transaction from before the award. The award is stored in between."""
        frappe.set_user(self.manager)
        doc = frappe.get_doc(BID, self.bid)
        self.assertEqual((doc.total, frappe.db.get_value(BOQ, self.boq, "status")), (140, "Issued"))
        self._award()
        with self.assertRaises(Exception) as refused:
            step(doc)
        said = refused.exception
        self.assertTrue(CLOSED in str(said) or type(said).__name__ == "SameMoment", repr(said))
        self.assertEqual(self._stored(), ("Awarded", 140))

    def test_a_change_that_began_before_the_award_is_not_stored_after_it(self):
        def dearer(doc):
            doc.prices[0].unit_price = 999
            doc.save()

        self._begins_before(dearer)

    def test_the_awarded_bid_is_not_taken_away_by_a_step_from_before(self):
        self._begins_before(lambda doc: doc.delete())
        self.assertTrue(frappe.db.exists(BID, self.bid))

    def test_the_awarded_bid_does_not_move_to_another_bill(self):
        other = self._boq()
        frappe.db.commit()

        self._award()
        frappe.db.rollback()

        def move(doc):
            doc.boq = other
            doc.save()

        self.assertRaises(frappe.CannotChangeConstantError, move, frappe.get_doc(BID, self.bid))
        self.assertEqual(frappe.db.get_value(BID, self.bid, "boq"), self.boq)

    def test_a_change_that_is_being_stored_comes_first_and_the_owner_decides_on_the_new_price(self):
        """The one that lets the price through on its way: held between its check and its storing."""
        looked, go = threading.Event(), threading.Event()
        edit, edited = self._start(self.manager, lambda: self._dearer(lambda: (looked.set(), go.wait(30))))
        self.assertTrue(looked.wait(30))
        propose, proposed = self._start(self.manager, lambda: contracting.propose_award(self.boq, self.bid, "Best price"))
        propose.join(1.5)
        self.assertTrue(propose.is_alive())  # it waits for the bill
        go.set()
        edit.join(30), propose.join(30)
        self.assertEqual(edited, [420])
        frappe.db.rollback()
        if not isinstance(proposed[0], dict):  # a database that refuses instead of waiting. Asked again, it works
            self.assertEqual(type(proposed[0]).__name__, "SameMoment")
            self._elsewhere(self.manager, lambda: contracting.propose_award(self.boq, self.bid, "Best price"))
        frappe.db.rollback()
        self.assertEqual(frappe.db.get_value(BOQ, self.boq, ["status", "proposed_total"]), ("Awaiting Owner", 420))
        self.assertEqual(self._elsewhere(self.owner, lambda: contracting.decide_award(self.boq, "Approved"))["status"], "Awarded")
        self.assertEqual(self._stored(), ("Awarded", 420))

    def test_a_proposal_names_the_price_of_now_and_not_of_its_first_look(self):
        frappe.set_user(self.manager)
        self.assertEqual(frappe.db.get_value(BID, self.bid, "total"), 140)
        self.assertEqual(self._elsewhere(self.manager, self._dearer), 420)
        try:
            contracting.propose_award(self.boq, self.bid, "Best price")
            frappe.db.commit()
        except Exception as error:
            self.assertEqual(type(error).__name__, "SameMoment")
            frappe.db.rollback()
            contracting.propose_award(self.boq, self.bid, "Best price")
            frappe.db.commit()
        self.assertEqual(frappe.db.get_value(BOQ, self.boq, "proposed_total"), 420)

    def test_the_owner_approves_no_other_price_than_the_proposed_one(self):
        contracting.propose_award(self.boq, self.bid, "Best price")
        self.assertEqual(frappe.db.get_value(BOQ, self.boq, "proposed_total"), 140)
        frappe.db.set_value(BID, self.bid, "total", 420, update_modified=False)  # behind the application
        with self.assertRaisesRegex(frappe.ValidationError, "not the price that was proposed"):
            self._as(self.owner, contracting.decide_award, self.boq, "Approved")
        self.assertEqual(frappe.db.get_value(BOQ, self.boq, "status"), "Awaiting Owner")
        self._as(self.owner, contracting.decide_award, self.boq, "Returned", "Look at the price")
        self.assertFalse(frappe.db.get_value(BOQ, self.boq, "proposed_total"))
        doc = frappe.get_doc(BOQ, self.boq)
        doc.proposed_total = 1
        self.assertRaises(frappe.PermissionError, doc.save)

    def test_the_owner_decides_on_the_bids_and_contractors_of_now(self):
        """The request looked before somebody else changed the bid, or stopped the contractor."""
        contractor = frappe.db.get_value(BID, self.bid, "contractor")
        for doctype, name, change, back in ((BID, self.bid, {"total": 420}, {"total": 140}), ("EGID Contractor", contractor, {"status": "Suspended"}, {"status": frappe.db.get_value("EGID Contractor", contractor, "status")})):
            with self.subTest(doctype=doctype):
                if frappe.db.get_value(BOQ, self.boq, "status") == "Issued":
                    contracting.propose_award(self.boq, self.bid, "Best price")
                frappe.db.commit()
                frappe.db.get_value(doctype, name, list(change))  # the first look
                self.assertNotIsInstance(self._elsewhere("Administrator", lambda: frappe.db.set_value(doctype, name, change)), Exception)
                with self.assertRaises(Exception):
                    self._as(self.owner, contracting.decide_award, self.boq, "Approved")
                frappe.db.rollback()
                self.assertEqual(frappe.db.get_value(BOQ, self.boq, "status"), "Awaiting Owner")
                frappe.db.set_value(doctype, name, back)
                frappe.db.commit()
        self.assertEqual(self._as(self.owner, contracting.decide_award, self.boq, "Approved")["status"], "Awarded")

    def test_a_line_is_written_with_its_record_only(self):
        """Before the award and after it, for the bid and for the bill, as the interface does it."""
        from frappe import client

        self._award()
        frappe.db.rollback()
        frappe.set_user(self.manager)
        for doctype, parent, field in (("EGID Bid Price", self.bid, "unit_price"), ("EGID BOQ Item", self.boq, "quantity")):
            line = frappe.get_doc(doctype, frappe.db.get_value(doctype, {"parent": parent}))
            was = line.get(field)
            with self.subTest(doctype=doctype):
                with self.assertRaisesRegex(frappe.PermissionError, "changed with its record"):
                    client.save({**line.as_dict(), field: 999})
                with self.assertRaisesRegex(frappe.PermissionError, "changed with its record"):
                    frappe.delete_doc(doctype, line.name)
                with self.assertRaises((frappe.PermissionError, frappe.ValidationError)):
                    client.delete(doctype, line.name)  # Frappe saves the record without the line, and the record refuses
                self.assertEqual(frappe.db.get_value(doctype, line.name, field), was)

    def test_a_line_stays_in_its_record(self):
        """Another draft that names a line of an awarded bill."""
        from frappe import client

        mine = frappe.get_doc(BOQ, self.boq).as_dict()
        self._award()
        frappe.db.rollback()
        frappe.set_user(self.manager)
        line = frappe.get_doc("EGID BOQ Item", frappe.db.get_value("EGID BOQ Item", {"parent": self.boq})).as_dict()
        draft = client.insert({"doctype": BOQ, **{field: value for field, value in mine.items() if field not in ("name", "creation", "modified", "owner", "modified_by", "status", "items") and not field.startswith("_")},
                               "items": [{field: value for field, value in line.items() if field not in ("name", "parent", "creation", "modified")}]})
        before = frappe.db.get_value("EGID BOQ Item", line.name, ["parent", "quantity"])
        taken = {**line, "item_code": "OTHER", "quantity": 999}
        with self.assertRaisesRegex(frappe.PermissionError, "line of another record"):
            client.save({**draft, "items": [*draft["items"], taken]})
        self.assertEqual(frappe.db.get_value("EGID BOQ Item", line.name, ["parent", "quantity"]), before)
        again = client.save({**client.get(BOQ, draft["name"]), "notes": "Synthetic"})  # its own lines are saved as before
        self.assertEqual(len(again["items"]), 1)

    def test_the_role_of_a_person_stays_with_the_person(self):
        """The rule counts for the lines of every record, also of Frappe's own."""
        role = frappe.get_doc("Has Role", frappe.db.get_value("Has Role", {"parent": self.manager, "parenttype": "User"}))
        profile = frappe.get_doc({"doctype": "Role Profile", "role_profile": "Synthetic " + frappe.generate_hash(length=6), "roles": [{"role": "Desk User"}]}).insert(ignore_permissions=True)
        profile.append("roles", {**role.as_dict(), "__islocal": 0})
        with self.assertRaisesRegex(frappe.PermissionError, "line of another record"):
            profile.save(ignore_permissions=True)
        self.assertEqual(frappe.db.get_value("Has Role", role.name, ["parent", "parenttype"]), (self.manager, "User"))

    def test_no_step_of_a_record_takes_the_line_of_another(self):
        """Frappe asks at another place for each of these steps, and stores the lines after all of them."""
        role = frappe.get_doc("Has Role", frappe.db.get_value("Has Role", {"parent": self.manager, "parenttype": "User"}))
        profile = frappe.get_doc({"doctype": "Role Profile", "role_profile": "Synthetic " + frappe.generate_hash(length=6), "roles": [{"role": "Desk User"}]}).insert(ignore_permissions=True)
        profile.append("roles", {**role.as_dict(), "__islocal": 0})
        for step in ("save", "submit", "update_after_submit", "cancel"):
            with self.subTest(step), self.assertRaisesRegex(frappe.PermissionError, "line of another record"):
                profile._action = step
                profile.run_before_save_methods()

    def test_one_contractor_has_one_bid_also_when_two_people_write_it_down(self):
        frappe.set_user(self.manager)
        other = self._contractor()
        frappe.db.commit()
        self.assertEqual(frappe.db.count(BID, {"boq": self.boq}), 1)
        self.assertFalse(isinstance(self._elsewhere(self.manager, lambda: self._bid(self.boq, 1, 1, contractor=other).name), Exception))
        with self.assertRaises(Exception) as refused:
            self._bid(self.boq, 2, 2, contractor=other)
        self.assertTrue("already has a bid" in str(refused.exception) or type(refused.exception).__name__ == "SameMoment", refused.exception)
        frappe.db.rollback()
        self.assertEqual(frappe.db.count(BID, {"boq": self.boq, "contractor": other}), 1)

    def test_an_ordinary_change_before_the_award_still_works(self):
        self.assertEqual(self._elsewhere(self.manager, self._dearer), 420)
        frappe.db.rollback()
        self._award()
        self.assertEqual(self._stored(), ("Awarded", 420))
