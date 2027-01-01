"""Every EGID record leaves a trail that nobody can change, and nobody approves their own work."""
import json
import re
from pathlib import Path

import frappe
from frappe.tests.utils import FrappeTestCase

from egid_core import governance
from egid_core.api.v1 import assets, content, finance


class TestGovernance(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, "Administrator")

    def _as(self, role):
        frappe.set_user("Administrator")
        user = frappe.get_doc({
            "doctype": "User", "email": f"gov-{frappe.generate_hash(length=8)}@example.test", "first_name": "Governance",
            "user_type": "System User", "send_welcome_email": 0, "roles": [{"role": role}],
        }).insert(ignore_permissions=True).name
        frappe.set_user(user)
        return user

    def _trail(self, doc):
        return frappe.get_all("EGID Governance Log", {"record_type": doc.doctype, "record_name": doc.name}, ["*"], order_by="creation asc")

    def _section(self):
        return frappe.get_doc({"doctype": "EGID Site Section", "page": "home", "position": "Top",
                               "title_ar": "سري", "title_en": "Private words", "published": 1}).insert()

    def test_every_egid_record_type_is_governed(self):
        root = Path(frappe.get_app_path("egid_core"))
        definitions = [json.loads(path.read_text()) for path in root.glob("*/doctype/*/*.json")]
        records = {row["name"] for row in definitions if row.get("doctype") == "DocType" and not row.get("istable")}
        # The log cannot log itself, and the day lock is a technical booking lock without content.
        self.assertEqual(records - {governance.LOG, "EGID Consultation Day Lock"}, set(governance.GOVERNED))

    def test_every_table_row_type_belongs_to_a_governed_record(self):
        root = Path(frappe.get_app_path("egid_core"))
        definitions = [json.loads(path.read_text()) for path in root.glob("*/doctype/*/*.json")]
        rows = {row["name"] for row in definitions if row.get("doctype") == "DocType" and row.get("istable")}
        used = {field.options for name in governance.GOVERNED for field in frappe.get_meta(name).get_table_fields()}
        self.assertEqual(rows - used, set())

    def test_no_code_writes_a_governed_record_around_the_log(self):
        root = Path(frappe.get_app_path("egid_core"))
        direct = re.compile(r"\.db_set\(|\.db_update\(|\.db_insert\(|db\.set_value\(|db\.bulk_update\(|db\.delete\("
                            r"|qb\.(?:update|into)\(|\b(?:INSERT|UPDATE|DELETE)\s+(?:IGNORE\s+)?(?:INTO|FROM|`tab)[^\n]*", re.I)
        allowed = {("install.py", "db.set_value("): 2, ("requests.py", "INSERT IGNORE INTO `tabEGID Consultation Day Lock`"): 1,
                   # The permits of open sessions: a technical table, not a record of anyone's work.
                   ("session_permits.py", "insert into `{TABLE}` (sid, account, enabled)"): 1,
                   ("session_permits.py", 'delete from `{TABLE}` where sid in %s", (tuple(sid_hashes),))'): 1,
                   ("session_permits.py", 'delete from `{TABLE}` where sid = %s", _account_key(user))'): 1,
                   ("session_permits.py", 'insert into `{TABLE}` (sid, account, enabled, since) select %s, name, enabled, %s from `tabUser` where name = %s and enabled = 1",'): 1,
                   # Signs a confirmation that was written, with its line in the log, one step before. The signature covers the stored row, so it comes after it.
                   ("money_seats.py", ".db_set("): 1,
                   # Takes the signature from confirmations that have ended when the owner file cannot be written. It only takes away, and each has its line in the log.
                   ("owner_identity.py", """update `tab{SEAT}` set binding = '' where account = %s and generation < %s", (account, generation))"""): 1,
                   # The same two for a sensitive role: signed one step after it was written, and the signature taken away when the owner file cannot be written.
                   ("role_grants.py", ".db_set("): 1,
                   ("role_grants.py", """update `tab{GRANT}` set binding = '' where account = %s and role = %s and generation < %s", (account, role, generation))"""): 1,
                   # The recovery on the server: Frappe's own limits to single records, and the old second step. Both are in its sealed record, before and after.
                   ("owner_recovery.py", "db.delete("): 2,
                   # Pauses the repeated work of a stopped account: Frappe's own records.
                   ("account_sessions.py", "db.set_value("): 1,
                   # Marks the deals that were completed before two people did it, once, at the migration. Each has its line in the log.
                   ("deal_check.py", "db.set_value("): 1,
                   # An ERPNext entry that the server submitted names the person who paid. The release itself is logged.
                   ("payment_releases.py", ".db_set("): 1,
                   # Writes the log itself, for what was refused.
                   ("refusals.py", "insert into `tab{LOG}` (name, creation, modified, owner, modified_by, docstatus, idx, logged_at, action, record_type, record_name, user, roles, {', '.join(COLUMNS)})"): 1}
        found = {}
        for path in root.rglob("*.py"):
            if "tests" in path.relative_to(root).parts:
                continue
            for match in direct.findall(path.read_text()):
                found[(path.name, match)] = found.get((path.name, match), 0) + 1
        self.assertEqual(found, allowed)

    def test_a_changed_row_is_named_without_its_words(self):
        self._as("EGID Project Manager")
        doc = frappe.get_doc({"doctype": "EGID Project", "project_title": "Demo", "project_type": "Other", "client_name": "Demo",
                              "milestones": [{"milestone_title": "First"}, {"milestone_title": "Second"}]}).insert()
        first = doc.milestones[0].name
        doc = frappe.get_doc("EGID Project", doc.name)
        doc.milestones[0].milestone_note = "Private words"
        doc.save()
        doc.save()
        trail = [row for row in self._trail(doc) if row.action != "Created"]
        self.assertEqual([row.edited_fields for row in trail], [f"milestones[{first}].milestone_note"])
        self.assertNotIn("Private", frappe.as_json(trail))

    def test_create_change_and_delete_are_recorded_without_content(self):
        user = self._as("EGID Project Manager")
        doc = self._section()
        doc.published = 0
        doc.save()
        doc.title_en = "Other words"
        doc.save()
        doc.delete()
        trail = self._trail(doc)
        self.assertEqual(sorted(row.action for row in trail), ["Created", "Deleted", "Edited", "State changed"])
        self.assertEqual({row.user for row in trail}, {user})
        self.assertTrue(all("EGID Project Manager" in row.roles for row in trail))
        changed = next(row for row in trail if row.action == "State changed")
        self.assertEqual(json.loads(changed.changes), {"published": [1, 0]})
        self.assertNotIn("words", frappe.as_json(trail))

    def test_nobody_can_change_or_delete_the_trail(self):
        self._as("EGID Project Manager")
        name = self._trail(self._section())[0].name
        for user in ("Administrator", self._as("System Manager"), self._as("EGID Owner")):
            frappe.set_user(user)
            entry = frappe.get_doc("EGID Governance Log", name)
            entry.user = "someone@example.test"
            self.assertRaises(frappe.PermissionError, entry.save, ignore_permissions=True)
            self.assertRaises(frappe.PermissionError, frappe.delete_doc, "EGID Governance Log", name, ignore_permissions=True, force=True)

    def test_only_oversight_roles_can_read_the_trail(self):
        for role, allowed in (("EGID Owner", True), ("EGID Read Only Auditor", True), ("System Manager", True),
                              ("EGID Project Manager", False), ("EGID Finance Officer", False), ("EGID Client", False)):
            with self.subTest(role):
                self._as(role)
                self.assertEqual(bool(frappe.has_permission("EGID Governance Log", "read")), allowed)
                self.assertFalse(frappe.has_permission("EGID Governance Log", "write"))
                self.assertFalse(frappe.has_permission("EGID Governance Log", "create"))

    def test_nobody_approves_their_own_work(self):
        user = self._as("System Manager")
        policy = frappe.get_doc({"doctype": "EGID Finance Policy", "name": f"T-{frappe.generate_hash(length=8)}", "status": "Draft"})
        policy.db_insert()
        self.assertEqual(frappe.db.get_value("EGID Finance Policy", policy.name, "owner"), user)
        self.assertRaises(frappe.PermissionError, finance.approve_finance_policy, policy.name)
        service = frappe.get_doc({"doctype": "EGID Service Catalog Item", "name": f"T-{frappe.generate_hash(length=8)}",
                                  "publication_status": "In Review"})
        service.db_insert()
        self.assertRaises(frappe.PermissionError, content.review_service_catalog_item, service.name, "Approved", "Approved")

    def test_rejecting_an_asset_needs_a_reason(self):
        self._as("EGID Verification Officer")
        self.assertRaisesRegex(frappe.ValidationError, "reason|السبب", assets.review_asset, "any", "Rejected", " ")
