"""Four states for every section: the server refuses new work, open work goes on, only the owner opens, and the trail says who, when and why."""
import ast
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

import frappe
from frappe import _
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, add_to_date, getdate, now_datetime, nowdate

from egid_core import control_center as cc, refusals, reminders, site_content, site_sections
from egid_core.api.v1 import assets, content, expert_sessions, messages, onboarding, rc7_catalog, requests, requirements
from egid_core.api.v1.site_content import get_content
from egid_core.tests.owners import one_owner

SERVICE = "EGID Service Catalog Item"
REQUEST = "EGID Service Request"
STATES = (cc.PREPARING, cc.SOON, cc.CLOSED)


class TestSectionStates(FrappeTestCase):
    def setUp(self):
        self.addCleanup(site_content.clear_payload)
        self.addCleanup(frappe.set_user, "Administrator")
        frappe.set_user("Administrator")
        frappe.db.savepoint("section_states")
        self.addCleanup(frappe.clear_document_cache, cc.DOCTYPE, cc.DOCTYPE)
        self.addCleanup(frappe.db.rollback, save_point="section_states")
        cc.ensure_sections()
        self.people = {}

    def _as(self, role, user_type="System User"):
        frappe.set_user("Administrator")
        if role not in self.people:
            self.people[role] = frappe.get_doc({
                "doctype": "User", "email": f"state-{frappe.generate_hash(length=10)}@example.test", "first_name": "State",
                "user_type": user_type, "send_welcome_email": 0, "roles": [{"role": role}]}).insert(ignore_permissions=True).name
        frappe.set_user(self.people[role])
        return self.people[role]

    def _client(self):
        return self._as("EGID Client", "Website User")

    def _set(self, section, reason=None, **values):
        doc = frappe.get_doc(cc.DOCTYPE)
        next(row for row in doc.sections if row.section == section).update({"closing_reason": reason or frappe.generate_hash(length=12), **values})
        return doc.save()

    def _row(self, section):
        return next(row for row in frappe.get_doc(cc.DOCTYPE).sections if row.section == section)

    def _changes(self, name, kind="Section"):
        return frappe.get_all(cc.CHANGE, {"record_type": kind, "record_name": name}, ["from_state", "to_state", "reason", "changed_by", "changed_on", "by_schedule"], order_by="name asc")

    def _send(self, request_type="Service Request", **more):
        return requests.create_service_request(request_type=request_type, subject="Synthetic", contact_name="Test",
                                               contact_email="synthetic@example.test", contact_data_consent=1, **more)["name"]

    def _refused(self, call, *args, **kwargs):
        # The text of the state itself, and not another refusal of the same step.
        with self.assertRaisesRegex(frappe.ValidationError, "closed for maintenance|تحت الصيانة|preparing this section|نجهز هذا القسم|coming soon|سيتاح قريبًا"):
            call(*args, **kwargs)

    def _service(self, **values):
        frappe.set_user("Administrator")
        doc = frappe.get_doc({"doctype": SERVICE, "service_code": "syn_" + frappe.generate_hash(length=8), "title_ar": "خدمة", "title_en": "Synthetic service", "category_ar": "فئة",
                              "description_ar": "وصف", "limitations_ar": "حدود", "requires_technical_review": 0, "technical_review_status": "Not Required"})
        self._as("EGID Project Manager")
        doc.insert(ignore_permissions=True)
        frappe.db.set_value(SERVICE, doc.name, {"availability_status": "متاحة", "publication_status": "Published", "reviewed_by": "Administrator", "reviewed_on": now_datetime(),
                                                "published_by": "Administrator", "published_on": now_datetime(), **values})
        return doc.name

    # -- the server refuses new work --------------------------------------------------------------------------------
    def test_every_step_that_writes_is_named_with_its_section(self):
        api, written = Path(requests.__file__).parent, set()
        for path in api.glob("*.py"):
            for node in ast.parse(path.read_text()).body:
                if isinstance(node, ast.FunctionDef) and any("whitelist" in ast.unparse(mark) and "['GET']" not in ast.unparse(mark) for mark in node.decorator_list):
                    written.add(f"{path.stem}.{node.name}")
        named = [*site_sections.SECTION_OF, *site_sections.OPEN_WORK, *site_sections.ACCOUNT, *(f"{module}.{name}" for module, names in site_sections.STAFF.items() for name in names)]
        self.assertEqual(sorted(named), sorted(written))

    def test_each_section_in_each_state_refuses_new_work_at_the_server(self):
        own = {
            "Services": [lambda: self._send()], "Consulting and Experts": [lambda: self._send("Consultation"), lambda: expert_sessions.request_expert_session({}),],
            "Company Store": [lambda: self._send("Product Quotation")], "Supply": [lambda: self._send("Supply Request")],
            "Opportunities": [lambda: self._send("Industrial Opportunity"), lambda: assets.submit_asset("x", "Factory", "x"), lambda: assets.submit_inquiry("x", "x", "x", "x"), lambda: requirements.save_my_requirement("{}")],
            "Deal Room": [lambda: assets.submit_inquiry("x", "x", "x", "x", inquiry_kind="Deal")], "Account Registration": [lambda: onboarding.submit_client_onboarding("x")],
        }
        self.assertEqual(set(cc.SECTIONS), {*own, *site_sections.SHOWN_ONLY, cc.WHOLE_SITE, "Messages"})
        for section in set(cc.SECTIONS) - {"Messages"}:
            steps = [step for steps in own.values() for step in steps] if section == cc.WHOLE_SITE else own.get(section, [])
            for state in STATES:
                frappe.db.set_value("EGID Section Control", {"parent": cc.DOCTYPE, "section": section}, "status", state)
                self._client()
                for step in [*steps, lambda: self._send(site_section=section)]:
                    with self.subTest(section=section, state=state):
                        self._refused(step)
                for kind in cc.ALWAYS_OPEN:
                    self.assertTrue(self._send(kind, site_section=section))
            frappe.db.set_value("EGID Section Control", {"parent": cc.DOCTYPE, "section": section}, "status", "Open")
            self.assertTrue(self._send(site_section=section))

    def test_supply_has_its_own_section(self):
        self._as("EGID Owner")
        self._set("Supply", status=cc.CLOSED)
        self._client()
        self._refused(self._send, "Supply Request")
        self._send("Service Request")
        self._send("Complaint")
        self._as("EGID Owner")
        self._set("Services", status=cc.CLOSED)
        self._set("Supply", status="Open")
        self._client()
        self._send("Supply Request")

    def test_a_record_that_does_not_come_through_its_step_is_refused_too(self):
        self._as("EGID Owner")
        self._set("Opportunities", status=cc.SOON)
        self._client()
        inquiry = {"doctype": "EGID Asset Inquiry", "asset": "x", "subject": "x", "inquiry_kind": "Inquiry"}
        self._refused(frappe.get_doc(inquiry).insert, ignore_permissions=True, ignore_links=True)
        self._as("EGID Project Manager")  # the staff keep working in a closed section
        cc.guard_new(frappe.get_doc(inquiry))

    def test_a_service_belongs_to_a_section(self):
        name = self._service(site_section="Licences")
        self._as("EGID Owner")
        self._set("Licences", status=cc.CLOSED)
        self._client()
        self._refused(self._send, service_catalog_item=name)
        self.assertRaisesRegex(frappe.ValidationError, "does not exist|غير موجود", self._send, site_section="No such section")

    # -- open work goes on -------------------------------------------------------------------------------------------
    def test_open_requests_go_on_and_the_client_is_told(self):
        client = self._client()
        name = self._send("Consultation")
        self._as("EGID Owner")
        self._set("Consulting and Experts", status=cc.CLOSED)
        self._set(cc.WHOLE_SITE, status=cc.CLOSED)
        frappe.set_user("Administrator")
        cc.turn()
        cc.turn()
        told = lambda back: [title for title in frappe.get_all("Notification Log", {"for_user": client, "document_name": name}, pluck="title")
                             if ("works again" in title or "يعمل من جديد" in title) == back and ("maintenance" in title or "صيانة" in title)]
        self.assertEqual((len(told(False)), len(told(True))), (2, 0))  # the section and the whole site, once each
        self._client()
        self.assertTrue(messages.send_message(name, "متى أبدأ؟")["name"])
        self._refused(requests.request_consultation_slot, name, str(add_to_date(now_datetime(), days=3)))
        self._as("EGID Project Manager")
        requests.transition_service_request(name, "Under Review")
        before = frappe.db.get_value(REQUEST, name, ["status", "subject", "contact_email", "requested_by"])
        self._as("EGID Owner")
        self._set(cc.WHOLE_SITE, status="Open")
        self._set("Consulting and Experts", status="Open")
        self.assertEqual(frappe.db.get_value(REQUEST, name, ["status", "subject", "contact_email", "requested_by"]), before)
        frappe.set_user("Administrator")
        cc.turn()
        self.assertEqual((len(told(False)), len(told(True))), (2, 2))

    def test_only_the_section_of_messages_stops_a_message_and_never_for_a_complaint(self):
        self._client()
        name, complaint = self._send(), self._send("Complaint")
        self._as("EGID Owner")
        self._set("Messages", status=cc.CLOSED)
        self._client()
        self._refused(messages.send_message, name, "سؤال")
        self.assertTrue(messages.send_message(complaint, "سؤال")["name"])

    def test_a_stopped_service_does_not_block_the_team_on_open_requests(self):
        service = self._service()
        self._client()
        name = self._send(service_catalog_item=service)
        self._as("EGID Project Manager")
        content.set_service_availability(service, "متوقفة مؤقتًا", "Synthetic stop")
        requests.transition_service_request(name, "Under Review")
        self.assertEqual(frappe.db.get_value(REQUEST, name, "status"), "Under Review")
        self._client()
        self.assertRaises(frappe.ValidationError, self._send, service_catalog_item=service)

    def test_dates_wait_for_the_maintenance(self):
        frappe.set_user("Administrator")
        now = now_datetime()
        cc.record_change("Section", "Projects", "Open", cc.CLOSED, "Synthetic", changed_on=now - timedelta(days=10))
        cc.record_change("Section", "Projects", cc.CLOSED, "Open", "Synthetic", changed_on=now - timedelta(days=4))
        cc.record_change("Section", cc.WHOLE_SITE, "Open", cc.CLOSED, "Synthetic", changed_on=now - timedelta(days=5))
        cc.record_change("Section", cc.WHOLE_SITE, cc.CLOSED, "Open", "Synthetic", changed_on=now - timedelta(days=3))
        cc.record_change("Section", "Projects", "Open", cc.SOON, "Synthetic", changed_on=now - timedelta(days=2))
        periods = cc.pauses("Projects")
        self.assertEqual([(stop - start).days for start, stop in periods], [7])
        today = getdate(now)
        self.assertEqual(cc.waited(add_days(today, -8), periods), getdate(add_days(today, -1)))
        self.assertEqual(cc.waited(add_days(today, -12), periods), getdate(add_days(today, -12)))
        self.assertEqual(cc.waited(add_days(today, -8), periods, now - timedelta(days=5)), getdate(add_days(today, -6)))
        self.assertTrue(cc.was_paused("Projects", now - timedelta(days=6)))
        self.assertFalse(cc.was_paused("Projects", now - timedelta(days=1)))

    def test_an_appointment_that_fell_into_the_maintenance_is_not_lost(self):
        self._client()
        name = self._send("Consultation")
        hour = now_datetime() - timedelta(hours=2)
        frappe.set_user("Administrator")
        event = frappe.get_doc({"doctype": "Event", "subject": "Synthetic", "starts_on": hour, "event_type": "Private"}).insert().name
        frappe.db.set_value(REQUEST, name, {"consultation_event": event, "requested_consultation_datetime": hour, "consultation_appointment_status": "Rescheduled"})
        self._client()
        self.assertRaises(frappe.ValidationError, requests.request_consultation_slot, name, str(add_to_date(now_datetime(), days=3)))
        frappe.set_user("Administrator")
        cc.record_change("Section", "Consulting and Experts", "Open", cc.CLOSED, "Synthetic", changed_on=hour - timedelta(hours=1))
        cc.record_change("Section", "Consulting and Experts", cc.CLOSED, "Open", "Synthetic", changed_on=hour + timedelta(hours=1))
        self._client()
        self.assertEqual(requests.request_consultation_slot(name, str(add_to_date(now_datetime(), days=3)))["appointment_status"], "Requested")

    def test_no_reminder_of_an_appointment_while_it_waits(self):
        client = self._client()
        name = self._send("Consultation")
        frappe.db.set_value(REQUEST, name, {"requested_consultation_datetime": add_to_date(now_datetime(), minutes=5), "consultation_appointment_status": "Confirmed"})
        frappe.db.set_value("EGID Section Control", {"parent": cc.DOCTYPE, "section": "Consulting and Experts"}, "status", cc.CLOSED)
        frappe.set_user("Administrator")
        told = lambda: frappe.db.count("Notification Log", {"for_user": client, "document_name": name})
        before = told()
        reminders.consultation_start()
        self.assertEqual(told(), before)
        frappe.db.set_value("EGID Section Control", {"parent": cc.DOCTYPE, "section": "Consulting and Experts"}, "status", "Open")
        reminders.consultation_start()
        self.assertEqual(told(), before + 1)

    # -- who stops and who opens -------------------------------------------------------------------------------------
    def test_closing_is_quick_and_only_the_owner_opens(self):
        for role in ("EGID Project Manager", "System Manager"):
            self._as(role)
            self._set("Rooms", status=cc.CLOSED)
            self.assertRaises(frappe.PermissionError, self._set, "Rooms", status="Open")
            self.assertRaises(frappe.PermissionError, self._set, "Rooms", reopens_on=add_to_date(now_datetime(), minutes=1))
            owner = self._as("EGID Owner")
            self.assertRaises(frappe.ValidationError, self._set, "Rooms", self._row("Rooms").closing_reason, status="Open")
            self._set("Rooms", "Checked and ready", status="Open")
        last = self._changes("Rooms")[-1]
        self.assertEqual((last.from_state, last.to_state, last.reason, last.changed_by, last.by_schedule), (cc.CLOSED, "Open", "Checked and ready", owner, 0))
        self.assertTrue(last.changed_on)

    def _site_as(self, status, back=None):
        frappe.db.set_value("EGID Section Control", {"parent": cc.DOCTYPE, "section": cc.WHOLE_SITE}, {"status": status, "reopens_on": back, "closing_reason": "Synthetic"})
        frappe.clear_document_cache(cc.DOCTYPE, cc.DOCTYPE)

    def test_the_whole_site_belongs_to_the_owner_alone(self):
        back = add_to_date(now_datetime(), hours=5).replace(microsecond=0)
        changes = [("Open", None, {"status": state}) for state in STATES] + [("Open", None, {"status": cc.CLOSED, "reopens_on": back}), ("Open", None, {"archived": 1})]
        changes += [(cc.CLOSED, back, values) for values in ({"status": "Open"}, {"status": cc.SOON}, {"archived": 1}, {"reopens_on": None},
                                                            {"reopens_on": add_to_date(back, hours=-1)}, {"reopens_on": add_to_date(back, hours=1)})]
        others = [role for role in frappe.get_all("Role", {"name": ["like", "EGID%"]}, pluck="name") if role != "EGID Owner"] + ["System Manager"]
        self.assertIn("EGID Project Manager", others)
        for role in (*others, "EGID Owner"):
            for status, time, values in changes:
                with self.subTest(role=role, status=status, values=values):
                    self._site_as(status, time)
                    self._as(role, "Website User" if role in ("EGID Client", "EGID Company", "EGID Expert") else "System User")
                    if role == "EGID Owner" and not values.get("archived"):
                        self._set(cc.WHOLE_SITE, **values)
                        for field, value in values.items():
                            self.assertEqual(str(self._row(cc.WHOLE_SITE).get(field)), str(value))
                        continue
                    self.assertRaises(frappe.ValidationError if role == "EGID Owner" else frappe.PermissionError, self._set, cc.WHOLE_SITE, **values)
                    row = self._row(cc.WHOLE_SITE)
                    self.assertEqual((row.status, row.reopens_on, row.archived), (status, time, 0))

    def test_every_way_to_save_the_whole_site_is_refused_and_recorded(self):
        from frappe import client
        from frappe.desk.form.save import savedocs

        def form():
            doc = frappe.get_doc(cc.DOCTYPE).as_dict()
            next(row for row in doc.sections if row.section == cc.WHOLE_SITE).update({"status": cc.CLOSED, "closing_reason": "Synthetic stop"})
            return frappe.as_json(doc)

        line = self._row(cc.WHOLE_SITE).name
        ways = {
            "the form": lambda: savedocs(form(), "Save"),
            "client.save": lambda: client.save(form()),
            "client.set_value": lambda: client.set_value(cc.DOCTYPE, cc.DOCTYPE, {"sections": frappe.parse_json(form())["sections"]}),
            "client.set_value of the line": lambda: client.set_value("EGID Section Control", line, {"status": cc.CLOSED, "closing_reason": "Synthetic stop"}),
            "the line by itself": lambda: frappe.get_doc("EGID Section Control", line).update({"status": cc.CLOSED, "closing_reason": "Synthetic stop"}).save(),
        }
        for role in ("EGID Project Manager", "System Manager"):
            for way, save in ways.items():
                with self.subTest(role=role, way=way):
                    self._as(role)
                    frappe.local.egid_refusals = []
                    self.assertRaises(frappe.PermissionError, save)
                    self.assertEqual(frappe.local.egid_refusals, [(cc.DOCTYPE, cc.DOCTYPE)])
                    self.assertEqual(self._row(cc.WHOLE_SITE).status, "Open")
        self.assertFalse(self._changes(cc.WHOLE_SITE))
        db = refusals._connect()  # the refusal is stored by a connection of its own
        self.addCleanup(db.close)
        stored = {user: [rule for rule, in db.sql(f"select rule from `tab{refusals.LOG}` where user = %s and action = 'Refused'", user)] for user in (self.people["EGID Project Manager"], self.people["System Manager"])}
        for rules in stored.values():
            self.assertEqual(sorted(rules), ["line_alone", *["whole_site_state"] * 4])

    def test_the_team_goes_on_with_the_other_sections_while_the_site_is_closed(self):
        self._site_as(cc.CLOSED, add_to_date(now_datetime(), hours=5))
        for role in ("EGID Project Manager", "System Manager"):
            self._as(role)
            self._set(cc.WHOLE_SITE, message_ar="نص", message_en="Text " + role)  # the text is no change of the state
            self._set("Rooms", status=cc.CLOSED)
            self._as("EGID Owner")
            self._set("Rooms", status="Open")

    def test_a_new_section_does_not_take_the_name_of_another(self):
        self._as("EGID Project Manager")
        for name in ("whole site", "ROOMS"):
            doc = frappe.get_doc(cc.DOCTYPE)
            doc.append("sections", {"section": name, "title_ar": "قسم"})
            self.assertRaisesRegex(frappe.ValidationError, "with this name exists|بهذا الاسم", doc.save)
        self.assertFalse(cc.is_closed())

    def test_a_registered_time_never_opens_a_section(self):
        manager = self._as("EGID Project Manager")
        later = add_to_date(now_datetime(), hours=5)
        self._set("Company Store", status=cc.CLOSED, reopens_on=later)
        self._set("Company Store", reopens_on=add_to_date(later, hours=1))  # later is no opening
        self.assertRaises(frappe.PermissionError, self._set, "Company Store", reopens_on=add_to_date(later, hours=-1))
        self._set("Rooms", status=cc.PREPARING)
        self.assertRaises(frappe.PermissionError, self._set, "Rooms", status=cc.CLOSED, reopens_on=later)
        past = add_to_date(now_datetime(), minutes=-1)
        frappe.db.set_value("EGID Section Control", {"parent": cc.DOCTYPE, "section": "Company Store"}, "reopens_on", past)
        frappe.set_user("Administrator")
        cc.turn()
        self.assertEqual((self._row("Company Store").status, self._row("Company Store").reopens_on), (cc.CLOSED, past))
        lines = self._changes("Company Store")
        self.assertEqual([(row.from_state, row.to_state, row.changed_by) for row in lines], [("Open", cc.CLOSED, manager), (cc.CLOSED, cc.CLOSED, manager)])
        self._as("EGID Project Manager")
        self.assertRaises(frappe.PermissionError, self._set, "Company Store", status="Open")
        owner = self._as("EGID Owner")
        self._set("Company Store", "Ready", status="Open")
        last = self._changes("Company Store")[-1]
        self.assertEqual((last.from_state, last.to_state, last.by_schedule, last.changed_by, last.reason), (cc.CLOSED, "Open", 0, owner, "Ready"))
        self.assertLess(now_datetime() - last.changed_on, timedelta(minutes=1))

    def _reminders(self, user, doctype=cc.DOCTYPE, name=cc.DOCTYPE):
        return frappe.get_all("Notification Log", {"for_user": user, "document_type": doctype, "document_name": name, "title": ["like", "%still stopped%"]}, pluck="title") + \
            frappe.get_all("Notification Log", {"for_user": user, "document_type": doctype, "document_name": name, "title": ["like", "%وما زال متوقفًا%"]}, pluck="title")

    def test_the_owner_is_reminded_once_for_each_time_and_nothing_opens(self):
        owner, manager = self._as("EGID Owner"), self._as("EGID Project Manager")
        one_owner(self, owner)
        service = self._service(availability_status="متوقفة مؤقتًا", returns_on=add_to_date(now_datetime(), minutes=-5), title_ar="خدمة A & B < C")
        frappe.set_user("Administrator")
        for section in (cc.WHOLE_SITE, "Rooms"):
            frappe.db.set_value("EGID Section Control", {"parent": cc.DOCTYPE, "section": section}, {"status": cc.CLOSED, "reopens_on": add_to_date(now_datetime(), minutes=-5)})
        frappe.db.set_value("EGID Section Control", {"parent": cc.DOCTYPE, "section": "Supply"}, {"status": cc.CLOSED, "reopens_on": add_to_date(now_datetime(), hours=5)})
        for language in ("ar", "en"):  # the same person in another language is not told again
            frappe.db.set_value("User", owner, "language", language)
            for _turn in range(2):
                cc.turn()
        self.assertEqual((len(self._reminders(owner)), len(self._reminders(owner, SERVICE, service))), (2, 1))
        self.assertEqual((self._reminders(manager), self._reminders(manager, SERVICE, service)), ([], []))
        self.assertEqual((self._row(cc.WHOLE_SITE).status, self._row("Rooms").status, frappe.db.get_value(SERVICE, service, "availability_status")), (cc.CLOSED, cc.CLOSED, "متوقفة مؤقتًا"))
        frappe.db.set_value("EGID Section Control", {"parent": cc.DOCTYPE, "section": "Rooms"}, "reopens_on", add_to_date(now_datetime(), minutes=-2))
        cc.turn()
        cc.turn()
        self.assertEqual(len(self._reminders(owner)), 3)  # another time is another reminder

    def test_a_time_that_passed_keeps_everything_closed_until_the_owner_opens(self):
        past = add_to_date(now_datetime(), minutes=-1)
        client = self._client()
        name = self._send("Consultation")
        for section, step in ((cc.WHOLE_SITE, lambda: self._send()), ("Consulting and Experts", lambda: self._send("Consultation"))):
            with self.subTest(section=section):
                self._as("EGID Owner")
                self._set(section, status=cc.CLOSED, reopens_on=add_to_date(now_datetime(), hours=1))
                self.assertTrue(next(row for row in get_content()["closed"] if row["section"] == section)["reopens_at"])
                frappe.db.set_value("EGID Section Control", {"parent": cc.DOCTYPE, "section": section}, "reopens_on", past)
                site_content.clear_payload()
                frappe.set_user("Administrator")
                cc.turn()
                told = lambda: [title for title in frappe.get_all("Notification Log", {"for_user": client, "document_name": name}, pluck="title") if "works again" in title or "يعمل من جديد" in title]
                before = len(told())
                self.assertTrue(cc.is_closed(section))
                self.assertTrue(cc.under_maintenance(section))
                for kept in (get_content(), site_content.build_payload()):
                    row = next(row for row in kept["closed"] if row["section"] == section)
                    self.assertEqual((row["reopens_at"], row["reopens_on"]), (None, None))
                self._client()
                self._refused(step)
                self._as("EGID Owner")
                self._set(section, status="Open")
                frappe.set_user("Administrator")
                cc.turn()
                self.assertEqual(len(told()), before + 1)
                self._client()
                self.assertTrue(step())

    def test_the_copy_kept_for_visitors_drops_a_time_that_passed_meanwhile(self):
        self._as("EGID Owner")
        self._set("Rooms", status=cc.CLOSED, reopens_on=add_to_date(now_datetime(), hours=1))
        shown = lambda: next(row for row in get_content()["closed"] if row["section"] == "Rooms")
        self.assertTrue(shown()["reopens_on"])
        with patch.object(cc, "now_datetime", return_value=add_to_date(now_datetime(), hours=2)):
            self.assertEqual((shown()["reopens_at"], shown()["reopens_on"]), (None, None))

    def test_a_maintenance_lasts_until_it_was_really_opened(self):
        frappe.set_user("Administrator")
        now = now_datetime()
        line = lambda before, after, days, back=None: cc.record_change("Section", "Projects", before, after, "Synthetic", back and now - timedelta(days=back), changed_on=now - timedelta(days=days))
        line("Open", cc.CLOSED, 30, back=28)
        line(cc.CLOSED, "Open", 28)  # as the registered time opened it before stage 30
        line("Open", cc.CLOSED, 20, back=18)
        line(cc.CLOSED, "Open", 15)
        line("Open", cc.CLOSED, 9, back=8)
        self.assertEqual([(round((now - start) / timedelta(days=1)), round((now - stop) / timedelta(days=1))) for start, stop in cc.pauses("Projects")], [(30, 28), (20, 15), (9, 0)])

    def test_an_update_changes_no_state_when_the_time_has_passed(self):
        service = self._service(availability_status="متوقفة مؤقتًا", returns_on=add_to_date(now_datetime(), days=-3))
        frappe.set_user("Administrator")
        frappe.db.set_value("EGID Section Control", {"parent": cc.DOCTYPE, "section": "Rooms"}, {"status": cc.CLOSED, "closing_reason": "Older", "reopens_on": add_to_date(now_datetime(), days=-3)})
        rows = lambda: (frappe.get_all("EGID Section Control", {"parent": cc.DOCTYPE}, ["*"], order_by="name asc", limit=0), frappe.get_all(SERVICE, ["*"], order_by="name asc", limit=0))
        before = rows()
        for _time in range(2):
            cc.ensure_sections()
            cc.ensure_service_lines()
        self.assertEqual(rows(), before)
        self.assertEqual([len(self._changes("Rooms")), len(self._changes(service, "Service"))], [1, 1])

    def test_the_trail_is_written_once(self):
        self._as("EGID Owner")
        self._set("Rooms", status=cc.CLOSED)
        frappe.set_user("Administrator")
        doc = frappe.get_last_doc(cc.CHANGE)
        doc.reason = "Another"
        self.assertRaises(frappe.PermissionError, doc.save, ignore_permissions=True)
        doc = frappe.get_doc(cc.CHANGE, doc.name)
        doc.update({"reason": "Another", "clients_told": 1})
        with cc.preserve_workflow_flags("egid_availability_told_action"):
            self.assertRaises(frappe.PermissionError, doc.save, ignore_permissions=True)
        self.assertRaises(frappe.PermissionError, doc.delete, ignore_permissions=True)
        self.assertRaises(frappe.PermissionError, frappe.get_doc({"doctype": cc.CHANGE, "record_type": "Section", "record_name": "Rooms", "to_state": "Open",
                                                                 "changed_by": "Administrator", "changed_on": now_datetime()}).insert, ignore_permissions=True)

    # -- new sections and the archive --------------------------------------------------------------------------------
    def test_a_new_section_starts_in_preparation_and_an_archived_one_comes_back_whole(self):
        self._as("EGID Project Manager")
        doc = frappe.get_doc(cc.DOCTYPE)
        doc.append("sections", {"section": "Auctions", "title_ar": "المزادات", "status": "Open"})
        doc.save()
        self.assertEqual(self._row("Auctions").status, cc.PREPARING)
        self._set("Auctions", message_ar="نص القسم", message_en="Text of the section")
        self._client()
        self.assertRaisesRegex(frappe.ValidationError, "Text of the section|نص القسم", self._send, site_section="Auctions")
        self._as("EGID Owner")
        self._set("Auctions", status="Open")
        self._client()
        self._send(site_section="Auctions")
        self._as("EGID Project Manager")
        doc = frappe.get_doc(cc.DOCTYPE)
        doc.sections = [row for row in doc.sections if row.section != "Auctions"]
        self.assertRaises(frappe.ValidationError, doc.save)
        before = self._row("Auctions").as_dict()
        self._set("Auctions", archived=1)
        self.assertEqual(next(row for row in get_content()["closed"] if row["section"] == "Auctions")["state"], cc.ARCHIVED)
        self._client()
        self.assertRaises(frappe.ValidationError, self._send, site_section="Auctions")
        self._as("EGID Project Manager")
        self.assertRaises(frappe.PermissionError, self._set, "Auctions", archived=0)
        self._as("EGID Owner")
        self.assertRaises(frappe.ValidationError, self._set, cc.WHOLE_SITE, archived=1)
        self._set("Auctions", archived=0)
        after = self._row("Auctions").as_dict()
        self.assertEqual({key: after[key] for key in cc.ROW}, {key: before[key] for key in cc.ROW})

    def test_an_update_adds_a_later_section_in_preparation_and_keeps_the_others(self):
        frappe.db.set_value("EGID Section Control", {"parent": cc.DOCTYPE, "section": "Services"}, {"status": cc.CLOSED, "closing_reason": "Kept"})
        frappe.db.delete("EGID Section Control", {"parent": cc.DOCTYPE, "section": "Rooms"})
        frappe.clear_document_cache(cc.DOCTYPE, cc.DOCTYPE)
        cc.ensure_sections()
        self.assertEqual((self._row("Rooms").status, self._row("Services").status, self._row("Services").closing_reason), (cc.PREPARING, cc.CLOSED, "Kept"))
        cc.ensure_sections()
        self.assertEqual([(row.to_state, row.reason) for row in self._changes("Services")], [(cc.CLOSED, "Kept")])

    def test_the_texts_of_the_states_change_on_the_screen(self):
        self._as("EGID Owner")
        for section, state in zip(("Rooms", "Licences", "Supply"), STATES):
            self._set(section, status=state)
        shown = {row["section"]: row for row in get_content()["closed"]}
        for section, state in zip(("Rooms", "Licences", "Supply"), STATES):
            self.assertEqual((shown[section]["state"], shown[section]["message_ar"], shown[section]["message_en"]), (state, *cc.TEXTS[state][1:]))
        doc = frappe.get_doc(cc.DOCTYPE)
        doc.soon_ar = "ترقبوا القسم"
        doc.save()
        self.assertEqual(next(row for row in get_content()["closed"] if row["section"] == "Licences")["message_ar"], "ترقبوا القسم")

    # -- services ----------------------------------------------------------------------------------------------------
    def test_every_older_word_has_one_of_the_four_states(self):
        words = lambda doctype, field: set(frappe.get_meta(doctype).get_field(field).options.split("\n"))
        self.assertEqual(words(SERVICE, "availability_status"), set(cc.SERVICE_STATES))
        self.assertEqual(words("EGID Site Item", "availability"), set(cc.ITEM_STATES))
        for states in (cc.SERVICE_STATES, cc.ITEM_STATES):
            self.assertEqual(set(states.values()), {"Open", *STATES})

    def test_a_stopped_service_stays_in_sight_and_only_the_owner_opens_it(self):
        name = self._service()
        self._as("EGID Project Manager")
        self.assertRaises(frappe.ValidationError, content.set_service_availability, name, "متوقفة مؤقتًا")
        content.set_service_availability(name, "متوقفة مؤقتًا", "Synthetic stop")
        frappe.set_user("Guest")
        self.assertNotIn(name, [row["name"] for row in rc7_catalog.get_published_service_catalog(page_length=100)["items"]])
        row = next(row for row in rc7_catalog.get_stopped_services()["items"] if row["name"] == name)
        self.assertEqual((row["state"], row["message_en"]), (cc.CLOSED, cc.TEXTS[cc.CLOSED][2]))
        self.assertNotIn("availability_reason", row)
        for role in ("EGID Project Manager", "System Manager"):
            self._as(role)
            self.assertRaises(frappe.PermissionError, content.set_service_availability, name, "متاحة", "Back")
            self.assertRaises(frappe.PermissionError, content.set_service_availability, name, "متوقفة مؤقتًا", "Back", str(add_to_date(now_datetime(), hours=1)))
        owner = self._as("EGID Owner")
        doc = frappe.get_doc(SERVICE, name)
        doc.title_en = "Another title"
        self.assertRaises(frappe.PermissionError, doc.save)
        content.set_service_availability(name, "متاحة بشروط", "Ready again")
        self.assertEqual(frappe.db.get_value(SERVICE, name, ["publication_status", "availability_status"]), ("Published", "متاحة بشروط"))
        self.assertEqual([(row.from_state, row.to_state, row.reason) for row in self._changes(name, "Service")], [("Open", cc.CLOSED, "Synthetic stop"), (cc.CLOSED, "Open", "Ready again")])
        self.assertEqual(self._changes(name, "Service")[-1].changed_by, owner)

    def test_a_service_stays_stopped_after_its_registered_time(self):
        name = self._service(availability_status="متاحة بشروط")
        self._as("EGID Project Manager")
        content.set_service_availability(name, "متوقفة مؤقتًا", "Synthetic stop", str(add_to_date(now_datetime(), hours=1)))
        frappe.set_user("Administrator")
        cc.turn()
        self.assertEqual(frappe.db.get_value(SERVICE, name, "availability_status"), "متوقفة مؤقتًا")
        frappe.db.set_value(SERVICE, name, "returns_on", add_to_date(now_datetime(), minutes=-1))
        cc.turn()
        self.assertEqual(frappe.db.get_value(SERVICE, name, ["availability_status", "publication_status"]), ("متوقفة مؤقتًا", "Published"))
        self.assertEqual(len(self._changes(name, "Service")), 1)
        frappe.set_user("Guest")
        self.assertIsNone(next(row for row in rc7_catalog.get_stopped_services()["items"] if row["name"] == name)["returns_on"])
        self._client()
        self.assertRaises(frappe.ValidationError, self._send, service_catalog_item=name)
        self._as("EGID Project Manager")
        self.assertRaises(frappe.PermissionError, content.set_service_availability, name, "متاحة بشروط", "Ready")
        owner = self._as("EGID Owner")
        for reason in (None, "Synthetic stop"):
            self.assertRaises(frappe.ValidationError, content.set_service_availability, name, "متاحة بشروط", reason)
            doc = frappe.get_doc(SERVICE, name).update({"availability_status": "متاحة بشروط", "availability_reason": reason})
            with self.assertRaises(frappe.ValidationError) as said:  # the record keeps the rule by itself too
                doc.save()
            self.assertIn(_("Write a new reason for this change: {0}").format(doc.title_en or doc.title_ar), str(said.exception))
        content.set_service_availability(name, "متاحة بشروط", "Ready")
        self.assertEqual(frappe.db.get_value(SERVICE, name, ["availability_status", "publication_status", "returns_on"]), ("متاحة بشروط", "Published", None))
        last = self._changes(name, "Service")[-1]
        self.assertEqual((last.by_schedule, last.changed_by, last.reason), (0, owner, "Ready"))
        self._client()
        self.assertTrue(self._send(service_catalog_item=name))

    def test_a_listed_service_keeps_the_same_rule(self):
        self._as("EGID Owner")
        doc = frappe.get_doc({"doctype": "EGID Site Item", "kind": "Service", "title_ar": "خدمة", "title_en": "Listed", "availability": "Available", "published": 1}).insert()
        self._as("EGID Project Manager")
        doc.availability = "Under Maintenance"
        self.assertRaises(frappe.ValidationError, doc.save)
        doc.reload()
        doc.update({"availability": "Under Maintenance", "availability_reason": "Synthetic stop"})
        doc.save()
        shown = next(row for row in site_content.build_payload()["items"] if row["name"] == doc.name)
        self.assertEqual((shown["state"], "availability_reason" in shown), (cc.CLOSED, False))
        doc.update({"availability": "On Special Request", "availability_reason": "Ready"})
        self.assertRaises(frappe.PermissionError, doc.save)
        self._as("EGID Owner")
        doc = frappe.get_doc("EGID Site Item", doc.name)
        doc.update({"availability": "On Special Request", "availability_reason": "Ready"})
        doc.save()
        self.assertEqual([(row.from_state or None, row.to_state) for row in self._changes(doc.name, "Site Item")], [(None, "Open"), ("Open", cc.CLOSED), (cc.CLOSED, "Open")])

    def _listed(self, **values):
        self._as("EGID Owner")
        title = "Synthetic " + frappe.generate_hash(length=8)
        return frappe.get_doc({"doctype": "EGID Site Item", "kind": "Service", "title_ar": "خدمة " + title, "title_en": title, "availability": "Under Maintenance", "published": 1, **values}).insert()

    def _edit(self, name, **values):
        doc = frappe.get_doc("EGID Site Item", name)
        doc.update({"availability_reason": frappe.generate_hash(length=12), **values})
        return doc.save()

    def test_every_way_back_of_a_listed_service_asks_the_owner(self):
        for role in ("EGID Project Manager", "System Manager"):
            with self.subTest(role=role):
                one, two = self._listed(), self._listed()
                open_one = self._listed(availability="Available")
                self._as(role)
                self.assertEqual(self._edit(one.name, availability="").availability, "Coming Soon")
                self._edit(two.name, kind="Glossary Term")
                back = ((one.name, {"availability": "Available"}), (two.name, {"kind": "Service", "availability": "On Special Request"}), (open_one.name, {"title_en": one.title_en}))
                for name, values in back:
                    self.assertRaises(frappe.PermissionError, self._edit, name, **values)
                frappe.delete_doc("EGID Site Item", one.name)
                again = {"doctype": "EGID Site Item", "kind": "Service", "title_ar": one.title_ar, "title_en": one.title_en}
                self.assertRaises(frappe.PermissionError, frappe.get_doc({**again, "availability": "Available"}).insert)
                new = frappe.get_doc(again).insert()
                self._as("EGID Owner")
                self._edit(two.name, kind="Service", availability="On Special Request")
                self._edit(new.name, availability="Available")
                trail = lambda name: [(row.from_state or None, row.to_state) for row in self._changes(name, "Site Item")]
                self.assertEqual(trail(one.name), [(None, cc.CLOSED), (cc.CLOSED, cc.SOON), (cc.SOON, cc.ARCHIVED)])
                self.assertEqual(trail(two.name), [(None, cc.CLOSED), (cc.CLOSED, cc.ARCHIVED), (None, "Open")])
                self.assertEqual(trail(new.name), [(None, cc.SOON), (cc.SOON, "Open")])

    def test_the_owner_opens_a_listed_service_with_a_new_reason(self):
        doc = self._listed(availability_reason="Synthetic stop")
        self.assertRaises(frappe.ValidationError, self._edit, doc.name, availability="Available", availability_reason="Synthetic stop")
        self._edit(doc.name, availability="Available", availability_reason="Ready")
        last = self._changes(doc.name, "Site Item")[-1]
        self.assertEqual((last.from_state, last.to_state, last.reason, last.changed_by), (cc.CLOSED, "Open", "Ready", frappe.session.user))

    def test_a_stopped_listed_service_takes_no_new_request(self):
        doc = self._listed(availability="Available")
        ask = lambda kind="Service Request", **more: requests.create_service_request(request_type=kind, contact_name="Test", contact_email="synthetic@example.test", contact_data_consent=1, **more)["name"]
        ways = [{"subject": "Anything", "site_item": doc.name}, {"subject": doc.title_en}, {"subject": doc.title_ar}, {"subject": "Special request: " + doc.title_en}, {"subject": "طلب خاص: " + doc.title_ar}]
        self._client()
        opened = [ask(**way) for way in ways][0]
        for word in ("Under Maintenance", "In Preparation", "Coming Soon"):
            self._as("EGID Owner")
            self._edit(doc.name, availability=word)
            self._client()
            for way in ways:
                with self.subTest(word=word, way=way):
                    self.assertRaisesRegex(frappe.ValidationError, "takes no new requests|لا تُستقبل طلبات جديدة", ask, **way)
                    self.assertRaisesRegex(frappe.ValidationError, "takes no new requests|لا تُستقبل طلبات جديدة", frappe.get_doc({"doctype": REQUEST, "request_type": "Service Request", **way}).insert, ignore_permissions=True)
                    for kind in cc.ALWAYS_OPEN:
                        self.assertTrue(ask(kind, **way))
            self.assertTrue(ask(subject="Another matter"))
        self.assertRaises(frappe.ValidationError, ask, subject="Anything", site_item="No such item")
        self._as("EGID Project Manager")
        requests.transition_service_request(opened, "Under Review")
        self._as("EGID Owner")
        self._edit(doc.name, availability="On Special Request")
        self._client()
        self.assertTrue(ask(**ways[3]))

    def test_a_service_that_stopped_before_the_records_asks_the_owner_too(self):
        for status in ("Archived", "Draft", "Published"):
            for role in ("EGID Project Manager", "System Manager"):
                with self.subTest(status=status, role=role):
                    name = self._service(availability_status="متوقفة مؤقتًا", publication_status=status)
                    self._as(role)
                    self.assertRaises(frappe.PermissionError, content.set_service_availability, name, "متاحة", "Back")
                    doc = frappe.get_doc(SERVICE, name)
                    doc.update({"availability_status": "متاحة", "availability_reason": "Back"})
                    self.assertRaises(frappe.PermissionError, doc.save)
            owner = self._as("EGID Owner")
            content.set_service_availability(name, "متاحة", "Ready")
            self.assertEqual(frappe.db.get_value(SERVICE, name, ["availability_status", "publication_status"]), ("متاحة", "Published" if status == "Published" else "Draft"))
            self.assertEqual([(row.to_state, row.changed_by) for row in self._changes(name, "Service")], [("Open", owner)])

    def test_the_owner_returns_an_archived_service_but_not_its_text(self):
        name = self._service(publication_status="Draft")
        self._as("EGID Owner")
        content.set_service_availability(name, "متوقفة مؤقتًا", "Synthetic stop")
        self.assertEqual(frappe.db.get_value(SERVICE, name, "publication_status"), "Archived")
        doc = frappe.get_doc(SERVICE, name)
        doc.publication_status = "Draft"
        self.assertRaises(frappe.PermissionError, doc.save)
        for field, value in (("title_en", "Another"), ("publication_status", "Approved")):
            doc = frappe.get_doc(SERVICE, name)
            doc.update({"publication_status": "Draft", field: value})
            self.assertRaises(frappe.PermissionError, content._save_content_action, doc)
        content.set_service_availability(name, "متاحة", "Ready")
        self.assertEqual(frappe.db.get_value(SERVICE, name, "publication_status"), "Draft")

    def test_an_update_writes_the_first_line_of_a_stopped_service_once(self):
        stopped, works = self._service(availability_status="متوقفة مؤقتًا", availability_reason="Older stop"), self._service()
        frappe.set_user("Administrator")
        before = frappe.get_all(SERVICE, fields=["*"], order_by="name asc", limit=0)
        cc.ensure_service_lines()
        cc.ensure_service_lines()
        self.assertEqual(frappe.get_all(SERVICE, fields=["*"], order_by="name asc", limit=0), before)
        self.assertEqual([(row.from_state or None, row.to_state, row.reason) for row in self._changes(stopped, "Service")], [(None, cc.CLOSED, "Older stop")])
        self.assertFalse(self._changes(works, "Service"))

    def test_an_older_service_stays_stopped_after_the_time_that_the_owner_registers(self):
        name = self._service(availability_status="متوقفة مؤقتًا")
        self._as("EGID Owner")
        content.set_service_availability(name, "غير متاحة حاليًا", "Ready soon", str(add_to_date(now_datetime(), hours=1)))
        frappe.set_user("Administrator")
        frappe.db.set_value(SERVICE, name, "returns_on", add_to_date(now_datetime(), minutes=-1))
        cc.turn()
        self.assertEqual(frappe.db.get_value(SERVICE, name, "availability_status"), "غير متاحة حاليًا")
        new = frappe.get_doc({"doctype": SERVICE, "service_code": "syn_" + frappe.generate_hash(length=8), "title_ar": "خدمة", "category_ar": "فئة", "description_ar": "وصف", "limitations_ar": "حدود",
                              "returns_on": add_to_date(now_datetime(), hours=1)})
        self._as("EGID Project Manager")
        self.assertIsNone(new.insert(ignore_permissions=True).returns_on)
