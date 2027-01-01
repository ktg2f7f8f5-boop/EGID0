"""The switch of the agents, the supervisor of a task, and the narrow way of the owner. The agent service is a stand-in here; its own rules are tested in agent-runtime/tests."""
from unittest.mock import patch

import frappe
import requests
from frappe.tests.utils import FrappeTestCase

from egid_core import agent_runtime, ai_team as team
from egid_core.api.v1 import ai_operations, ai_team

SWITCH, DECISION = "EGID Agent Runtime Switch", "EGID Agent Decision"
SETTINGS = {"egid_agent_runtime_url": "https://agents.example.test", "egid_agent_admin_token": "synthetic-token", "egid_agent_proxy_secret": "synthetic-secret"}


class Service:
    """Answers like the agent service, as far as this site sees it."""

    def __init__(self, manager, backup, requested_by):
        self.calls, self.down, self.lose_answer, self.open = [], False, False, None
        self.number = 0
        self.task = {"task_id": "task-1", "assigned_agent_id": "synthetic_agent", "requested_by": "human:" + requested_by, "events": [], "human_review": {
            "manager_id": "human:" + manager, "backup_manager_id": "human:" + backup, "review_status": "pending", "updated_at": "0"}}
        self.event("assigned", "human:" + manager)
        self.event("completed", "synthetic_agent")

    def event(self, kind, actor, reason=""):
        self.number += 1
        self.task["events"].append({"event_id": frappe.generate_hash(length=20), "event_type": kind, "actor_id": actor, "reason": reason})
        self.task["human_review"]["updated_at"] = str(self.number)

    def __call__(self, method, url, headers=None, data=None, **_kwargs):
        if self.down:
            raise requests.ConnectionError("down")
        path, who, sent = url.split("example.test", 1)[1], headers["X-EGID-Principal"], frappe.parse_json(data.decode()) if data else {}
        self.calls.append((method, path, who, sent))
        status, answer = 200, {}
        if path.endswith("/runtime-switch"):
            self.open = sent
            answer = {"open": sent["enabled"], "switch_id": sent["switch_id"]}
        elif path.endswith("/human-review"):
            review = self.task["human_review"]
            if sent.get("expected_updated_at") not in (None, review["updated_at"]):
                status, answer = 409, {"detail": "changed"}
            else:
                state = agent_runtime.STATES[sent["decision"]]
                self.event("human_review_" + state, who, sent["reason"])
                review.update(review_status=state, reviewer_id=who)
                answer = {"task": self.task, "external_actions_enabled": False}
                if self.lose_answer:
                    raise requests.ReadTimeout("lost")
        elif path.endswith("/execution-results"):
            answer = {"results": []}
        elif path.endswith("/assign"):
            answer = {"task_state": "assigned"}
        else:
            answer = {"task": self.task}
        reply = requests.Response()
        reply.status_code, reply._content = status, frappe.as_json(answer).encode()
        return reply

    def writes(self, end="/human-review"):
        return [call for call in self.calls if call[0] == "POST" and call[1].endswith(end)]


class TestAgentRuntime(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, "Administrator")
        for values in ({"throttle_user_limit": 10000}, SETTINGS):
            patcher = patch.dict(frappe.local.conf, values)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.owner, self.manager = self._user("EGID Owner"), self._user("EGID AI Operations Manager")
        self.supervisor, self.backup, self.stranger = (self._user("EGID AI Agent Supervisor") for _turn in range(3))
        self.service = Service(self.supervisor, self.backup, self.manager)
        for target, name, value in ((ai_operations.requests, "request", self.service), (ai_operations.time, "sleep", lambda _seconds: None)):
            patcher = patch.object(target, name, side_effect=value)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = patch("egid_core.owner_identity.owner", return_value=self.owner)
        patcher.start()
        self.addCleanup(patcher.stop)
        frappe.db.set_single_value(SWITCH, {"egid_agent_runtime_enabled": 0, "switch_id": None, "changed_by": None, "service_state": None}, update_modified=False)
        frappe.db.delete(DECISION)

    def _user(self, role):
        frappe.set_user("Administrator")
        return frappe.get_doc({"doctype": "User", "email": f"agents-{frappe.generate_hash(length=10)}@example.test", "first_name": "Agents", "user_type": "System User",
                               "send_welcome_email": 0, "roles": [{"role": role}]}).insert(ignore_permissions=True).name

    def _as(self, user, call, *args, **kwargs):
        frappe.set_user(user)
        return call(*args, **kwargs)

    def _agent(self, runtime_id="synthetic_agent"):
        frappe.set_user(self.manager)
        name = frappe.get_doc({"doctype": team.ASSISTANT, "title_ar": "وكيل", "title_en": "Agent", "purpose_ar": "تجربة", "kind": "Agent", "provider": "OpenAI",
                               "human_manager": self.supervisor, "runtime_agent_id": runtime_id}).insert().name
        ai_team.submit_record(team.ASSISTANT, name)
        self._as(self.owner, ai_team.decide_record, team.ASSISTANT, name, "Enabled")
        return name

    def _assign(self):
        return self._as(self.manager, ai_operations.assign_agent_task, "task-1", "synthetic_agent", "Work")

    def _review(self, user, decision="confirm", reason="Checked"):
        return self._as(user, ai_operations.review_agent_task, "task-1", decision, reason)

    def _decide(self, user, decision="confirm", reason="Owner decided"):
        return self._as(user, ai_operations.review_escalated_agent_task, "task-1", decision, reason)

    def _refused(self, call, *args, error=frappe.PermissionError):
        lines, before = frappe.db.count(DECISION), len(self.service.writes())
        with self.assertRaises(error):
            call(*args)
        self.assertEqual((frappe.db.count(DECISION), len(self.service.writes())), (lines, before))

    # the switch
    def test_the_agents_are_off_until_the_owner_opens_them(self):
        self._agent()
        self.assertFalse(agent_runtime.is_enabled())
        with patch("egid_core.refusals.record") as logged:
            self.assertRaises(frappe.ValidationError, self._assign)
        self.assertEqual(logged.call_args.args[0], "agent_runtime_off")
        self.assertNotIn("synthetic-", frappe.as_json(logged.call_args.args[1]))
        self.assertEqual(self.service.calls, [])
        for user in (self.manager, self.supervisor, "Administrator"):
            with self.assertRaises(frappe.PermissionError):
                self._as(user, ai_team.open_agent_runtime, "Not the owner")
        self.assertTrue(self._as(self.owner, ai_team.open_agent_runtime, "Synthetic opening")["enabled"])
        self.assertEqual(self._assign()["task_state"], "assigned")
        for user in (self._user("EGID Project Manager"), "Administrator"):
            for call, words in ((ai_team.close_agent_runtime, ("Not theirs",)), (ai_team.agent_runtime_status, ())):
                self.assertRaises(frappe.PermissionError, self._as, user, call, *words)
        self.assertTrue(agent_runtime.is_enabled())
        self.assertFalse(self._as(self.supervisor, ai_team.close_agent_runtime, "Incident")["enabled"])
        self.assertRaises(frappe.ValidationError, self._assign)
        self.assertEqual(len(self.service.writes("/assign")), 1)

    def test_nobody_edits_the_switch_or_a_decision(self):
        for user in (self.owner, self.manager, "Administrator"):
            frappe.set_user(user)
            for values in ({}, {"ignore_permissions": True}):
                row = frappe.get_doc(SWITCH)
                row.egid_agent_runtime_enabled = 1
                self.assertRaises(frappe.PermissionError, row.save, **values)
        name = self._review(self.supervisor)["decision"]
        frappe.set_user("Administrator")
        doc = frappe.get_doc(DECISION, name)
        doc.reason = "Another"
        self.assertRaises(frappe.PermissionError, doc.save, ignore_permissions=True)
        self.assertRaises(frappe.PermissionError, frappe.delete_doc, DECISION, name, ignore_permissions=True)
        self.assertRaises(frappe.PermissionError, frappe.get_doc({**doc.as_dict(), "name": None, "service_event": "made-up"}).insert, ignore_permissions=True)

    def test_an_opening_ends_with_its_owner(self):
        self._as(self.owner, ai_team.open_agent_runtime, "Synthetic opening")
        for owner in (None, self._user("EGID Owner")):
            with patch("egid_core.owner_identity.owner", return_value=owner):
                self.assertFalse(agent_runtime.is_enabled())
                agent_runtime.sync()
                self.assertFalse(self.service.open["enabled"])

    def test_the_service_hears_the_state_and_which_agents_may_work(self):
        frappe.db.set_value(team.ASSISTANT, {"kind": "Agent"}, "status", "Draft")
        agent_runtime.sync()
        self.assertEqual(self.service.calls, [])  # nothing was ever opened
        name = self._agent()
        self._as(self.owner, ai_team.open_agent_runtime, "Synthetic opening")
        agent_runtime.sync()
        self.assertEqual((self.service.open["enabled"], self.service.open["agents"]), (True, ["synthetic_agent"]))
        self.assertEqual(self.service.calls[-1][2], "human:" + self.owner)
        self.assertEqual(agent_runtime.status()["service_state"], "Confirmed")
        self._as(self.supervisor, ai_team.disable_record, team.ASSISTANT, name, "Only this one")
        agent_runtime.sync()
        self.assertEqual((self.service.open["enabled"], self.service.open["agents"]), (True, []))
        first = self.service.open["switch_id"]
        self._as(self.supervisor, ai_team.close_agent_runtime, "Incident")
        agent_runtime.sync()
        self.assertEqual((self.service.open["enabled"], self.service.open["switch_id"]), (False, first))
        calls = len(self.service.calls)
        agent_runtime.sync()
        self.assertEqual(len(self.service.calls), calls)  # confirmed once
        self._as(self.owner, ai_team.open_agent_runtime, "Again")
        agent_runtime.sync()
        self.assertNotEqual(self.service.open["switch_id"], first)

    def test_one_step_stops_the_outside_engines_and_the_agents_also_without_the_service(self):
        name = self._agent()
        self._as(self.owner, ai_team.open_agent_runtime, "Synthetic opening")
        self.service.down = True
        self.assertFalse(self._as(self.supervisor, ai_team.stop_outside_engines, "Incident")["agents_enabled"])
        frappe.local.message_log = []
        agent_runtime.sync()
        self.assertEqual(agent_runtime.status()["service_state"], "No Answer")
        self.assertEqual(frappe.local.message_log, [])
        self.assertFalse(agent_runtime.is_enabled())
        self.assertEqual(frappe.db.get_value(team.ASSISTANT, name, "status"), "Disabled")
        self.service.down = False
        agent_runtime.sync()
        self.assertEqual((self.service.open["enabled"], agent_runtime.status()["service_state"]), (False, "Confirmed"))

    def test_every_change_of_the_switch_is_in_the_log(self):
        self._as(self.owner, ai_team.open_agent_runtime, "Synthetic opening")
        self._as(self.supervisor, ai_team.close_agent_runtime, "Incident")
        rows = frappe.get_all("EGID Governance Log", {"record_type": SWITCH, "user": ["in", [self.owner, self.supervisor]]}, ["user", "changes"], order_by="creation asc")
        self.assertEqual([row.user for row in rows], [self.owner, self.supervisor])
        self.assertTrue(all("egid_agent_runtime_enabled" in row.changes for row in rows))

    def test_the_five_minutes_are_planned(self):
        self.assertIn("egid_core.agent_runtime.sync", frappe.get_hooks("scheduler_events")["cron"]["*/5 * * * *"])

    # the supervisor
    def test_only_the_supervisor_of_the_task_decides(self):
        for user in (self.stranger, self.manager):
            for decision in ("confirm", "return"):
                self._refused(self._review, user, decision)
        self._refused(self._review, self.stranger, "escalate")
        self._refused(self._review, self.owner)
        result = self._review(self.supervisor)
        line = frappe.get_doc(DECISION, result["decision"])
        self.assertEqual((line.decided_by, line.acted_as, line.decision, line.reason, line.agent_id), (self.supervisor, "Supervisor", "confirm", "Checked", "synthetic_agent"))
        self.assertEqual(self.service.writes()[0][2], "human:" + self.supervisor)
        self.assertFalse(result["external_actions_enabled"])

    def test_the_backup_supervisor_decides_too(self):
        self.assertEqual(frappe.db.get_value(DECISION, self._review(self.backup, "return")["decision"], "acted_as"), "Backup Supervisor")

    def test_the_same_decision_again_is_one_decision_and_another_one_is_refused(self):
        first, again = self._review(self.supervisor), self._review(self.supervisor)
        self.assertEqual((again["decision"], again["already_recorded"]), (first["decision"], True))
        self.assertEqual(len(self.service.writes()), 1)
        for user, decision, reason in ((self.supervisor, "return", "Checked"), (self.supervisor, "confirm", "Other words"), (self.backup, "confirm", "Checked")):
            self._refused(self._review, user, decision, reason, error=frappe.ValidationError)

    def test_a_decision_on_a_state_that_changed_meanwhile_is_not_recorded(self):
        seen = agent_runtime.read_task

        def another_was_faster(*args):
            task = frappe.parse_json(frappe.as_json(seen(*args)))
            self.service.event("human_review_manager_reassigned", "human:somebody")
            return task

        with patch.object(agent_runtime, "read_task", side_effect=another_was_faster), self.assertRaises(frappe.ValidationError):
            self._review(self.supervisor)
        self.assertEqual(frappe.db.count(DECISION, {"task_id": "task-1"}), 0)
        self.assertEqual(self.service.task["human_review"]["review_status"], "pending")

    def test_nobody_approves_their_own_work(self):
        self.service.task["requested_by"] = "human:" + self.supervisor
        self._refused(self._review, self.supervisor)
        self.service.task["requested_by"] = "human:" + self.manager
        self.service.event("completed", "human:" + self.supervisor)  # reported the result by hand
        self._refused(self._review, self.supervisor)
        self.assertTrue(self._review(self.backup)["decision_recorded"])

    def test_who_asked_for_the_work_may_still_hand_it_over(self):
        self.service.task["requested_by"] = "human:" + self.supervisor
        self.assertTrue(self._review(self.supervisor, "escalate")["decision_recorded"])

    def test_without_the_service_there_is_no_decision(self):
        self.service.down = True
        with patch.object(ai_operations.frappe, "log_error") as logged:
            self._refused(self._review, self.supervisor, error=ai_operations.ServiceUnavailable)
        # The line names the call and never its variables: among them are the keys of the service.
        self.assertEqual(logged.call_args.kwargs["message"], "GET /v1/ops/tasks/task-1")
        self.service.down = False
        self.service.lose_answer = True
        with self.assertRaises(ai_operations.ServiceUnavailable):
            self._review(self.supervisor)
        self.assertEqual(frappe.db.count(DECISION, {"task_id": "task-1"}), 0)
        self.service.lose_answer = False  # the service had recorded it; sent again, it finds its line and is not recorded twice
        self.assertTrue(self._review(self.supervisor)["already_recorded"])
        self.assertEqual((len(self.service.writes()), frappe.db.count(DECISION, {"task_id": "task-1"})), (1, 1))

    def test_an_answer_about_another_task_is_no_answer(self):
        self.service.task["task_id"] = "task-2"
        self._refused(self._review, self.supervisor, error=frappe.ValidationError)

    def test_open_work_is_decided_while_the_agents_are_off(self):
        self.assertFalse(agent_runtime.is_enabled())
        self.assertTrue(self._review(self.supervisor)["decision_recorded"])

    # the owner
    def test_the_owner_decides_only_on_what_was_escalated(self):
        self._refused(self._decide, self.owner)
        self._review(self.supervisor, "escalate", "Needs the owner")
        escalation = frappe.get_last_doc(DECISION, {"decision": "escalate", "task_id": "task-1"})
        self.assertEqual((escalation.escalated_to, escalation.decided_by), (self.owner, self.supervisor))
        self.assertTrue(frappe.db.exists("Notification Log", {"for_user": self.owner, "document_name": escalation.name}))
        for user in (self.supervisor, self.manager, self._user("EGID Owner")):
            self._refused(self._decide, user)
        self._refused(self._review, self.supervisor)
        self.assertEqual([row.task_id for row in self._as(self.owner, ai_operations.list_escalated_agent_tasks)["items"]], ["task-1"])
        self.assertEqual(self._as(self.owner, ai_operations.get_escalated_agent_task, "task-1")["task"]["task_id"], "task-1")
        first = self._decide(self.owner)
        line = frappe.get_doc(DECISION, first["decision"])
        self.assertEqual((line.acted_as, line.escalation, line.escalated_by, line.escalation_reason, line.decided_by, line.reason, line.decision),
                         ("Owner", escalation.name, self.supervisor, "Needs the owner", self.owner, "Owner decided", "confirm"))
        self.assertTrue(line.decided_on)
        again = self._decide(self.owner)
        self.assertEqual((again["decision"], again["already_recorded"]), (line.name, True))
        self.assertEqual(len(self.service.writes()), 2)
        self._refused(self._decide, self.owner, "return", error=frappe.ValidationError)
        self.assertEqual(self._as(self.owner, ai_operations.list_escalated_agent_tasks)["items"], [])

    def test_the_way_of_the_owner_opens_nothing_else(self):
        self._review(self.supervisor, "escalate", "Needs the owner")
        frappe.set_user(self.owner)
        for call in (ai_operations.list_agent_supervision, ai_operations.list_human_review_queue, ai_operations.worker_operations_status,
                     lambda: ai_operations.assign_agent_task("task-1", "synthetic_agent", "Work"), lambda: ai_operations.review_agent_task("task-1", "confirm", "Checked"),
                     lambda: ai_operations.get_agent_task_execution_results("task-1"), lambda: ai_operations.get_escalated_agent_task("task-2")):
            self.assertRaises(frappe.PermissionError, call)
        self.assertIn("EGID Owner", ai_operations.AI_OPERATIONS_CONFLICT_ROLES)

    def test_a_name_in_an_escalation_is_not_enough(self):
        name = self._review(self.supervisor, "escalate", "Needs the owner")["decision"]
        frappe.db.set_value(DECISION, name, "escalated_to", self.stranger)
        self._refused(self._decide, self.stranger)
        for call in (ai_operations.list_escalated_agent_tasks, lambda: ai_operations.get_escalated_agent_task("task-1")):
            self.assertRaises(frappe.PermissionError, call)

    def test_an_operations_manager_may_only_hand_over(self):
        result = self._review(self.manager, "escalate", "Nobody answers")
        self.assertEqual(frappe.db.get_value(DECISION, result["decision"], "acted_as"), "Operations Manager")

    def test_an_escalation_that_the_service_no_longer_shows_is_not_decided(self):
        self._review(self.supervisor, "escalate", "Needs the owner")
        self.service.event("human_review_escalated", "human:somebody")
        self._refused(self._decide, self.owner, error=frappe.ValidationError)

    def test_the_owner_does_not_approve_own_work_and_nobody_escalates_to_nobody(self):
        self.service.task["requested_by"] = "human:" + self.owner
        with patch("egid_core.owner_identity.owner", return_value=None):
            self._refused(self._review, self.supervisor, "escalate", error=frappe.ValidationError)
        self._review(self.supervisor, "escalate", "Needs the owner")
        self._refused(self._decide, self.owner)
        self.assertTrue(self._decide(self.owner, "return")["decision_recorded"])
