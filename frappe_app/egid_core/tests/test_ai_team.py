"""Assistants, agents and ready answers: who changes them, who enables them, and that a stopped one answers nobody."""
from unittest.mock import Mock, patch

import frappe
from frappe.tests.utils import FrappeTestCase

from egid_core import ai_team as team
from egid_core.api.v1 import ai_operations, ai_team, assistant

ASSISTANT, ANSWER = team.ASSISTANT, team.ANSWER


class TestAITeam(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, "Administrator")
        for values in ({"throttle_user_limit": 10000}, {"openai_api_key": "synthetic", "gemini_api_key": "synthetic"}):
            patcher = patch.dict(frappe.local.conf, values)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.manager, self.owner = self._user("EGID AI Operations Manager"), self._user("EGID Owner")
        self.staff, self.supervisor = self._user("EGID Project Manager"), self._user("EGID AI Agent Supervisor")

    def _user(self, role):
        frappe.set_user("Administrator")
        return frappe.get_doc({"doctype": "User", "email": f"team-{frappe.generate_hash(length=10)}@example.test", "first_name": "Team",
                               "user_type": "Website User" if role == "EGID Client" else "System User", "send_welcome_email": 0,
                               "roles": [{"role": role}]}).insert(ignore_permissions=True).name

    def _as(self, user, call, *args, **kwargs):
        frappe.set_user(user)
        return call(*args, **kwargs)

    def _new(self, doctype=ASSISTANT, **values):
        common = {"title_ar": "تجربة", "title_en": "Trial"}
        fields = {"purpose_ar": "تجربة", "kind": "Personal Assistant", "provider": "OpenAI", "human_manager": self.supervisor} if doctype == ASSISTANT \
            else {"keywords": "كلمة، word", "answer_ar": "رد", "answer_en": "Answer"}
        frappe.set_user(self.manager)
        return frappe.get_doc({"doctype": doctype, **common, **fields, **values}).insert().name

    def _enable(self, name, doctype=ASSISTANT):
        self._as(self.manager, ai_team.submit_record, doctype, name)
        return self._as(self.owner, ai_team.decide_record, doctype, name, "Enabled")

    def _ask(self, user, name=None, engine="ask", message="What is EGID?", **values):
        frappe.set_user(user)
        frappe.cache.delete_value([f"egid_assistant_cooldown:{user}", f"egid_gemini_cooldown:{user}"])
        reply = Mock(status_code=200, ok=True, json=Mock(return_value={"output_text": "Yes", "candidates": [{"content": {"parts": [{"text": "Yes"}]}}]}))
        with patch.object(assistant.requests, "post", return_value=reply) as post:
            return getattr(assistant, engine)(message, assistant=name, **values), post

    def _status(self, name, doctype=ASSISTANT):
        return frappe.db.get_value(doctype, name, "status")

    def test_only_the_owner_enables_and_a_stopped_one_answers_nobody(self):
        name = self._new(model="model-one", mission="Synthetic mission")
        self.assertEqual(self._ask(self.staff, name)[0]["code"], "assistant_disabled")
        for user in (self.staff, self.owner, self.supervisor):
            with self.assertRaises(frappe.PermissionError):
                self._as(user, ai_team.submit_record, ASSISTANT, name)
        self._as(self.manager, ai_team.submit_record, ASSISTANT, name)
        for user in (self.manager, self.staff, self.supervisor):
            with self.assertRaises(frappe.PermissionError):
                self._as(user, ai_team.decide_record, ASSISTANT, name, "Enabled")
        self._as(self.owner, ai_team.decide_record, ASSISTANT, name, "Enabled")
        answer, post = self._ask(self.staff, name)
        sent = post.call_args.kwargs["json"]
        self.assertEqual((answer["ok"], sent["model"]), (True, "model-one"))
        rules = sent["input"][0]["content"]
        self.assertTrue(rules.startswith(assistant.EGID_ASSISTANT_INSTRUCTIONS))
        self.assertIn("Synthetic mission", rules)
        with self.assertRaises(frappe.PermissionError):
            self._as(self.staff, ai_team.disable_record, ASSISTANT, name, "No")
        self._as(self.supervisor, ai_team.disable_record, ASSISTANT, name, "Checked")
        for user in (self.staff, self.manager):
            answer, post = self._ask(user, name)
            self.assertEqual((answer["code"], post.called), ("assistant_disabled", False))

    def test_an_enabled_record_changes_through_a_replacement_and_can_then_be_deleted(self):
        old = self._new()
        self._enable(old)
        frappe.set_user(self.manager)
        doc = frappe.get_doc(ASSISTANT, old)
        doc.model = "changed"
        self.assertRaises(frappe.PermissionError, doc.save)
        self.assertRaises(frappe.ValidationError, frappe.delete_doc, ASSISTANT, old)
        new = self._new(replaces=old, provider="Gemini")
        self._as(self.manager, ai_team.submit_record, ASSISTANT, new)
        self.assertEqual(self._status(old), "Enabled")
        self._as(self.owner, ai_team.decide_record, ASSISTANT, new, "Enabled")
        self.assertEqual((self._status(old), self._status(new)), ("Disabled", "Enabled"))
        self._as(self.manager, frappe.delete_doc, ASSISTANT, old)
        self.assertFalse(frappe.db.exists(ASSISTANT, old))
        self.assertTrue(self._ask(self.staff, new, "ask_gemini")[0]["ok"])
        self.assertEqual(self._ask(self.staff, new, "ask")[0]["code"], "assistant_disabled")
        frappe.set_user("Administrator")
        actions = frappe.get_all("EGID Governance Log", {"record_name": old}, pluck="action")
        self.assertIn("Deleted", actions)

    def test_nothing_goes_to_an_outside_engine_before_the_owner_enables(self):
        for provider, engine in (("OpenAI", "ask"), ("Gemini", "ask_gemini")):
            name = self._new(provider=provider)

            def refused():
                for user in (self.manager, self.supervisor, self.owner, self.staff):
                    answer, post = self._ask(user, name, engine)
                    self.assertEqual((answer["code"], post.called), ("assistant_disabled", False))

            refused()
            self._as(self.manager, ai_team.submit_record, ASSISTANT, name)
            refused()
            self._as(self.owner, ai_team.decide_record, ASSISTANT, name, "Returned", "Not yet")
            refused()
            self._enable(name)
            self.assertTrue(self._ask(self.manager, name, engine)[0]["ok"])
            self._as(self.owner, ai_team.stop_outside_engines, "Incident")
            refused()

    def test_contact_details_never_reach_an_outside_engine(self):
        phone, mail = "٠١٠ ١٢٣٤ ٥٦٧٨", "someone@example.test"
        self._enable(self._new(ANSWER, title_en="Reach us", answer_en=f"Write to {mail}", audience="Staff"), ANSWER)
        for provider, engine in (("OpenAI", "ask"), ("Gemini", "ask_gemini")):
            name = self._new(provider=provider)
            self._enable(name)
            for message in (f"العميل رقمه {phone}", f"Write a letter to {mail}", "See www.example.test", "العميل في شارع النصر"):
                answer, post = self._ask(self.staff, name, engine, message)
                self.assertEqual((answer["code"], post.called), ("private_words", False), message)
            answer, post = self._ask(self.staff, name, engine, "1234 5678", history=[{"role": "user", "content": "010"}])
            self.assertEqual((answer["code"], post.called), ("private_words", False))
            history = [{"role": "user", "content": f"Call {phone}"}, {"role": "assistant", "content": f"I will write to {mail}"}, {"role": "user", "content": "Earlier words"}]
            answer, post = self._ask(self.staff, name, engine, "المساحة 2184.83 م² والسعر 15,000,000 جنيه", history=history)
            sent = frappe.as_json(post.call_args.kwargs["json"])
            self.assertTrue(answer["ok"] and "Earlier words" in sent)
            self.assertFalse(phone in sent or mail in sent)
        for field in ("mission", "instructions", "purpose_en"):
            with self.assertRaises(frappe.ValidationError):
                self._new(**{field: f"Send it to {mail}"})

    def test_contact_details_are_caught_in_many_forms_and_ordinary_questions_pass(self):
        is_private = team.private_words()
        for text in ("01012345678", "٠١٠١٢٣٤٥٦٧٨", "+20 10 1234 5678", "010-1234-5678", "0 1 0 1 2 3 4 5 6 7 8", "0020 101 234 5678",
                     "صفر واحد صفر واحد اتنين تلاتة اربعة خمسة", "zero one zero one two three four five", "a.b@example.test", "a (at) example (dot) test",
                     "name gmail", "https://example.test", "example.com", "@some_account", "عنواني قريب من المصنع", "12 Nile Street", "30.12345, 31.12345"):
            self.assertTrue(is_private(text), text)
        for text in ("What is EGID?", "ما خطوات رخصة التشغيل؟", "المساحة 2184.83 م² بسعر 15,000,000 جنيه", "موعد 27/12/2026 الساعة 10:30", "قرار 493 لسنة 2023"):
            self.assertFalse(is_private(text), text)

    def test_names_on_record_never_reach_an_outside_engine(self):
        frappe.set_user("Administrator")
        mark = frappe.generate_hash(length=6)
        client = frappe.get_doc({"doctype": "User", "email": f"{mark}@example.test", "first_name": f"Synthetic{mark}", "last_name": "Person",
                                 "user_type": "Website User", "send_welcome_email": 0, "roles": [{"role": "EGID Client"}]}).insert(ignore_permissions=True)
        name = self._new()
        self._enable(name)
        for message in (f"Write to {client.full_name} today", f"write to synthetic{mark}  PERSON"):
            answer, post = self._ask(self.staff, name, message=message)
            self.assertEqual((answer["code"], post.called), ("private_words", False))
        answer, post = self._ask(self.staff, name, history=[{"role": "user", "content": f"About {client.full_name}"}])
        self.assertTrue(answer["ok"])
        self.assertNotIn(mark, frappe.as_json(post.call_args.kwargs["json"]))
        self.assertRaises(frappe.ValidationError, self._new, instructions=f"Always mention {client.full_name}")

    def test_logs_hold_no_question_and_no_key(self):
        name, words, key = self._new(), f"words{frappe.generate_hash(length=8)}", "synthetic-key-" + frappe.generate_hash(length=8)
        self._enable(name)
        frappe.set_user(self.staff)
        before = frappe.local.form_dict
        self.addCleanup(setattr, frappe.local, "form_dict", before)
        written = Mock()
        with patch.dict(frappe.local.conf, {"openai_api_key": key}), patch.object(assistant.frappe, "logger", return_value=written):
            for failure in ({"return_value": Mock(status_code=401, ok=False, text=key)}, {"return_value": Mock(status_code=500, ok=False, text=words)},
                            {"side_effect": RuntimeError("Broken")}):
                frappe.cache.delete_value(f"egid_assistant_cooldown:{self.staff}")
                frappe.local.form_dict = frappe._dict(message=words, history="[]", assistant=name)
                with patch.object(assistant.requests, "post", **failure):
                    try:
                        assistant.ask(words, assistant=name)
                    except RuntimeError:
                        entry = frappe.log_error(title="Synthetic failure")
            self.assertEqual(frappe.local.form_dict, {"assistant": name})
        saved = frappe.as_json(entry.as_dict()) + str(written.mock_calls)
        self.assertIn("HTTP", saved)
        self.assertIn("Broken", saved)
        self.assertNotIn(words, saved)
        self.assertNotIn(key, saved)

    def test_nobody_changes_or_deletes_the_log_of_an_assistant(self):
        name = self._new(instructions="First words")
        frappe.set_user("Administrator")
        entry = frappe.get_all("EGID Governance Log", {"record_name": name}, pluck="name")[0]
        for user in ("Administrator", self.manager, self.supervisor, self.owner):
            frappe.set_user(user)
            doc = frappe.get_doc("EGID Governance Log", entry)
            doc.changes = "{}"
            self.assertRaises(frappe.PermissionError, doc.save, ignore_permissions=True)
            self.assertRaises(frappe.PermissionError, frappe.delete_doc, "EGID Governance Log", entry, ignore_permissions=True, force=True)

    def test_the_log_keeps_the_instructions_and_the_limit_before_and_after(self):
        name = self._new(instructions="First words", daily_limit=5)
        doc = frappe.get_doc(ASSISTANT, name)
        doc.update({"instructions": "Second words", "daily_limit": 9})
        doc.save()
        frappe.delete_doc(ASSISTANT, name)
        frappe.set_user("Administrator")
        rows = frappe.get_all("EGID Governance Log", {"record_type": ASSISTANT, "record_name": name}, ["action", "user", "changes"])
        logged = {row.action: frappe.parse_json(row.changes) for row in rows}
        self.assertEqual({row.user for row in rows}, {self.manager})
        self.assertEqual((logged["Created"]["instructions"], logged["Created"]["daily_limit"]), ([None, "First words"], [None, 5]))
        self.assertEqual(logged["State changed"], {"instructions": ["First words", "Second words"], "daily_limit": [5, 9]})
        self.assertEqual(logged["Deleted"]["instructions"], ["Second words", None])

    def test_an_outside_engine_needs_a_human_manager_and_refuses_unsafe_values(self):
        for manager in (None, self.staff):
            with self.assertRaises(frappe.ValidationError):
                self._as(self.manager, ai_team.submit_record, ASSISTANT, self._new(human_manager=manager))
        for values in ({"model": "../../x"}, {"instructions": "use sk-" + "a" * 24}, {"roles": [{"role": "EGID Client"}]}, {"kind": "Visitor Guide"}):
            with self.assertRaises(frappe.ValidationError):
                self._new(**values)

    def test_roles_and_the_daily_limit_of_one_assistant(self):
        name = self._new(roles=[{"role": "EGID Project Manager"}], daily_limit=1)
        self._enable(name)
        self.assertEqual(self._ask(self.owner, name)[0]["code"], "assistant_disabled")
        self.assertTrue(self._ask(self.staff, name)[0]["ok"])
        self.assertEqual(self._ask(self.staff, name)[0]["code"], "daily_limit")
        names = [row["name"] for row in self._as(self.staff, assistant.get_status)["assistants"]]
        self.assertIn(name, names)
        self.assertNotIn(name, [row["name"] for row in self._as(self.owner, assistant.get_status)["assistants"]])

    def test_one_step_stops_every_outside_engine(self):
        names = [self._new(), self._new(provider="Gemini")]
        for name in names:
            self._enable(name)
        self.assertRaises(frappe.PermissionError, self._as, self.staff, ai_team.stop_outside_engines, "No")
        self.assertGreaterEqual(self._as(self.owner, ai_team.stop_outside_engines, "Incident")["stopped"], 2)
        self.assertEqual({self._status(name) for name in names}, {"Disabled"})
        self.assertFalse(frappe.db.exists(ASSISTANT, {"status": "Enabled", "provider": ["in", team.OUTSIDE]}))
        self.assertTrue(frappe.db.exists(ASSISTANT, {"status": "Enabled", "kind": "Visitor Guide"}))

    def test_visitors_read_enabled_visitor_answers_only(self):
        draft, staff_only, shown = self._new(ANSWER, title_en="Hidden draft"), self._new(ANSWER, title_en="Staff words", audience="Staff"), \
            self._new(ANSWER, title_en="Shown words", audience="Visitors")
        for name in (staff_only, shown):
            self._enable(name, ANSWER)
        guide = self._as("Guest", ai_team.get_visitor_guide)
        titles = {row["title_en"] for row in guide["answers"]}
        self.assertTrue(guide["enabled"] and "Shown words" in titles)
        self.assertFalse({"Hidden draft", "Staff words"} & titles)
        self.assertEqual(self._status(draft, ANSWER), "Draft")
        self.assertIn("Staff words", {row["title_en"] for row in self._as(self.staff, assistant.get_status)["answers"]})
        self._as(self.owner, ai_team.disable_record, ANSWER, shown, "Old")
        self.assertNotIn("Shown words", {row["title_en"] for row in self._as("Guest", ai_team.get_visitor_guide)["answers"]})
        for name in frappe.get_all(ASSISTANT, {"kind": "Visitor Guide", "status": "Enabled"}, pluck="name"):
            self._as(self.owner, ai_team.disable_record, ASSISTANT, name, "Off")
        self.assertEqual(self._as("Guest", ai_team.get_visitor_guide), {"enabled": False, "answers": []})

    def test_a_stopped_agent_gets_no_new_task(self):
        name = self._new(kind="Agent", runtime_agent_id="synthetic_agent")
        with patch.object(ai_operations, "_runtime_request", return_value={"ok": True}) as sent:
            frappe.set_user(self.manager)
            with patch.object(ai_operations.agent_runtime, "is_enabled", return_value=True):
                self.assertRaises(frappe.ValidationError, ai_operations.assign_agent_task, "task", "synthetic_agent", "Work")
            sent.assert_not_called()
            self._enable(name)
            with patch.object(ai_operations.agent_runtime, "is_enabled", return_value=True):
                self._as(self.manager, ai_operations.assign_agent_task, "task", "synthetic_agent", "Work")
            sent.assert_called_once()

    def test_the_starting_team_is_complete_and_outside_engines_start_off(self):
        data = frappe.get_file_json(frappe.get_app_path("egid_core", "egid_operations", "ai_team_seed.json"))
        self.assertEqual(len([row for row in data["assistants"] if row["kind"] == "Agent"]), 17)
        for row in data["assistants"]:
            self.assertEqual(row.get("status") == "Enabled", row["provider"] == "EGID Knowledge", row["title_en"])
        for row in data["answers"]:
            self.assertTrue(row["answer_ar"] and row["answer_en"] and row["keywords"])
        count = frappe.db.count(ASSISTANT)
        team.seed_once()
        self.assertEqual(frappe.db.count(ASSISTANT), count)
