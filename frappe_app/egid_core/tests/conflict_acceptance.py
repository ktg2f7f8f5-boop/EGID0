"""Several people work in the same moment: what each of them gets, over HTTP, on a server with either value of `innodb_snapshot_isolation`.

Run with: bench --site <site> execute egid_core.tests.conflict_acceptance.run    (disposable sites only, the web server must run)
Two decisions on one thing are in the suites of payments, deals and the owner. What the database does to one connection is in test_conflicts.
"""
import json
from concurrent.futures import ThreadPoolExecutor

import frappe

from egid_core.api.v1 import payment_releases as releases
from egid_core.governance import LOG
from egid_core.tests.payment_acceptance import _raw
from egid_core.tests.takeover_acceptance import DECIDE, Takeovers
from egid_core.tests.tenant_acceptance import Actor

PARTS = ("answer", "own_work", "logins", "many_in_one")
PEOPLE, ROUNDS = 4, 8


class Conflicts(Takeovers):
    def prepare(self):
        super().prepare()
        self.count, self.open = 0, []

    def check(self, label, expected, got, more=""):
        self.count += 1
        if expected != got:
            self.open.append(label)
        print("ok  " if expected == got else "OPEN", label, "->", got, more if expected != got else "")

    def at_once(self, *works):
        with ThreadPoolExecutor(len(works)) as pool:
            return [job.result() for job in [pool.submit(work) for work in works]]

    def answer(self):
        """The owner decides one payment in several windows: 200 for one, and a plain refusal on record for each of the others. Never "HTTP 500"."""
        owner, seen = [Actor("owner", self.people["Owner"], self.password) for _window in range(PEOPLE)], []
        for _turn in range(ROUNDS):
            name = self.waiting()
            answers = self.at_once(*(lambda window=window: window.call(DECIDE, name=name, decision="Approved", note="checked") for window in owner))
            frappe.db.rollback()
            lost = [one for one in answers if not one.ok]
            records = frappe.get_all(LOG, {"action": "Refused", "record_name": name}, ["rule", "reason", "user"])
            steps = frappe.db.count(LOG, {"action": "State changed", "record_type": releases.RELEASE, "record_name": name, "user": self.people["Owner"]})
            seen += [one.status_code for one in lost]
            self.check("one decision counts, each other one is refused in plain words and on record", (1, 1, "Approved", True, True, PEOPLE - 1),
                       (len(answers) - len(lost), steps, frappe.db.get_value(releases.RELEASE, name, "status"), all(one.status_code in (403, 409, 417) for one in lost), all(_raw(one).partition(": ")[2] and "1020" not in _raw(one) for one in lost), len(records)),
                       [(one.status_code, _raw(one)[:120]) for one in lost] + [(row.rule, row.reason[:60]) for row in records])
        print("     how the others were refused:", {code: seen.count(code) for code in sorted(set(seen))})

    def own_work(self):
        """People who do not touch each other's work. They share only the counters of the numbers."""
        people, lost, stored = [Actor("finance", self.fresh("EGID Finance Officer"), self.password) for _person in range(PEOPLE)], [], 0
        for turn in range(ROUNDS):
            papers = [self.write(self.expense_paid(user_remark=f"own work {turn}")) for _person in people]
            frappe.db.commit()
            values = [{"company": self.company, "voucher_type": doc.doctype, "voucher_no": doc.name, "receiver_name": "Water company", "receiver_account": "Cash", "reason": "Bill", "evidence_reference": frappe.generate_hash(length=8)} for doc in papers]
            answers = self.at_once(*(lambda person=person, value=value: person.record(releases.RELEASE, verb="POST", json=value) for person, value in zip(people, values)))
            frappe.db.rollback()
            for person, value, one in zip(people, values, answers):
                there = frappe.db.count(releases.RELEASE, {"voucher_no": value["voucher_no"]})
                if one.ok:
                    stored += there == 1
                else:
                    again = person.record(releases.RELEASE, verb="POST", json=value)
                    lost.append((one.status_code, there, again.ok, _raw(one)[:100]))
        print(f"     {stored + len(lost)} pieces of own work at once, {PEOPLE} people: {stored} stored at the first try, {len(lost)} had to repeat it")
        self.check("own work is stored, or refused whole and stored when it is sent again", (PEOPLE * ROUNDS, True), (stored + len(lost), all(code == 409 and not there and again for code, there, again, _said in lost)), lost[:3])

    def logins(self):
        """One person signs in on several devices, and several people at once."""
        from egid_core.tests.owner_role_acceptance import OwnerRole

        people = [self.fresh("EGID Finance Officer") for _person in range(2)]
        for _turn in range(ROUNDS // 2):
            got = self.at_once(*(lambda account=account: OwnerRole.can_sign_in(account, self.password) for account in people * PEOPLE))
            self.check("everybody signs in", [True] * len(got), got)

    def many_in_one(self):
        """A bulk step goes on after a record that failed. If the database undid the whole step in between, it must not end with half of it."""
        names = [frappe.get_doc({"doctype": "Note", "title": f"many {number} {frappe.generate_hash(length=6)}", "public": 1}).insert().name for number in range(6)]
        frappe.db.commit()
        whole = {"stored": 0, "refused": 0}
        for turn in range(ROUNDS):
            words = f"turn {turn} {frappe.generate_hash(length=6)}"

            def beside(name):
                db = _connect_here(site)
                db.sql("update tabNote set content = %s where name = %s", (words + " beside", name))
                db.commit()
                db.close()

            site = dict(frappe.local.conf)
            answers = self.at_once(lambda: self.admin.call("frappe.client.bulk_update", docs=json.dumps([{"doctype": "Note", "docname": name, "content": words} for name in names])), *(lambda name=name: beside(name) for name in names[2:5]))
            frappe.db.rollback()
            mine = [frappe.db.get_value("Note", name, "content") == words for name in names]
            one = answers[0]
            failed = [row["doc"]["docname"] for row in (one.json().get("message") or {}).get("failed_docs") or []] if one.ok else names
            untrue = [name for name, there in zip(names, mine) if there == (name in failed) and name not in names[2:5]]  # the three in the middle may have been written over afterwards
            whole["stored" if one.ok else "refused"] += 1
            self.check("a bulk step stored what it says, and nothing of a refused one", [], untrue, (one.status_code, failed, mine))
        print("     bulk steps:", whole)
        frappe.db.delete("Note", {"name": ["in", names]})
        frappe.db.commit()


def _connect_here(conf):
    """For a thread, which knows nothing of the site."""
    from frappe.database import get_db

    conf = frappe._dict(conf)
    return get_db(socket=conf.db_socket, host=conf.db_host, port=conf.db_port, user=conf.db_user or conf.db_name, password=conf.db_password, cur_db_name=conf.db_name)


def run(part=None):
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("Attacks run on disposable test sites only.")
    frappe.local.conf.throttle_user_limit = 100000  # synthetic accounts, in this process only
    print("innodb_snapshot_isolation, transaction_isolation:", *frappe.db.sql("select @@global.innodb_snapshot_isolation, @@global.transaction_isolation")[0])
    suite = Conflicts()
    suite.prepare()
    for name in [part] if part else PARTS:
        frappe.db.rollback()  # this process looks again too. Otherwise it is the one that loses
        getattr(suite, name)()
    print(f"conflict checks {suite.count} failed {len(suite.open)}")
    if suite.open:
        raise SystemExit("Open: " + ", ".join(suite.open))
    return "PASS"
