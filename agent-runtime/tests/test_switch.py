"""The central switch: off by default, off when nobody repeats it, and a task that it stops is neither lost nor run twice."""
import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from egid_agents import api, crew, delegation, registry, switch, worker

OWNER, MANAGER, BACKUP, ADMIN = "human:test-owner", "human:test-manager", "human:test-backup", "human:ops-admin"
AGENTS = ["industrial_asset", "brokerage"]
RESULT = {"status": "awaiting_admin_review", "human_review_required": True, "execution_authorized": False, "providers": [
    {"provider": name, "model": "test", "status": "completed", "report": f"{name} says", "error": ""} for name in crew.PROVIDERS]}


class SwitchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = os.path.join(self.temp.name, "switch.sqlite3")
        values = patch.dict(os.environ, {"EGID_AGENT_AUDIT_DB": self.path, "GEMINI_API_KEY": "isolated-test-placeholder", "EGID_AGENT_OWNER_PRINCIPALS": OWNER})
        values.start()
        self.addCleanup(values.stop)
        worker.initialize_worker()
        for agent in AGENTS:
            registry.transition_agent(agent, "testing", MANAGER, "Test")
            registry.transition_agent(agent, "approved", MANAGER, "Test", "TEST")
            registry.assign_human_manager(agent, MANAGER, OWNER, "Test supervisor", backup_manager_id=BACKUP)
            registry.transition_agent(agent, "active", MANAGER, "Test", "APPROVAL")
        self.number = 0

    def _on(self, agents=AGENTS):
        self.number += 1
        self.switch_id = f"switch-number-{self.number}"
        return switch.set_switch(True, self.switch_id, agents, OWNER, "Synthetic opening", [OWNER])

    def _off(self, actor=MANAGER):
        return switch.set_switch(False, self.switch_id, [], actor, "Synthetic incident")

    def _task(self, agent="industrial_asset"):
        task = delegation.create_task("asset_review", "Synthetic", "Sanitized only", MANAGER)
        return delegation.assign_task(task["task_id"], agent, MANAGER, "Synthetic assignment")["task_id"]

    def _sql(self, query, *values):
        db = sqlite3.connect(self.path)
        try:
            rows = db.execute(query, values).fetchall()
            db.commit()
            return rows
        finally:
            db.close()

    def _lease(self, task):
        return self._sql("SELECT state,retry_count,held_attempt FROM worker_task_leases WHERE task_id=?", task)[0]

    def _events(self, task):
        return [event["event_type"] for event in delegation.get_task(task)["events"]]

    def test_it_is_off_until_an_owner_opens_it(self):
        task = self._task()
        with patch.object(worker, "run_four_model_review") as asked:
            self.assertEqual(worker.run_once("one"), {"claimed": False})
            with self.assertRaises(PermissionError):
                switch.set_switch(True, "switch-by-a-manager", AGENTS, MANAGER, "Not the owner", [OWNER])
            self.assertEqual(worker.run_once("one"), {"claimed": False})
            asked.assert_not_called()
            self.assertEqual(delegation.get_task(task)["status"], "assigned")
            self._on()
            asked.return_value = RESULT
            self.assertEqual(worker.run_once("one")["result"]["task_id"], task)
            asked.assert_called_once()

    def test_an_old_word_or_an_unreadable_one_is_off(self):
        self._on()
        self.assertTrue(switch.may_run("industrial_asset"))
        self.assertFalse(switch.may_run("seo"))
        with patch.object(switch.time, "time", return_value=switch.time.time() + switch.VALID_SECONDS + 1):
            self.assertFalse(switch.may_run())
        with patch.object(switch, "_connect", side_effect=sqlite3.OperationalError("unreadable")):
            self.assertFalse(switch.may_run())
        # The site repeats its word, and that is no new opening.
        switch.set_switch(True, self.switch_id, AGENTS, OWNER, "Synthetic opening", [OWNER])
        self.assertEqual(self._sql("SELECT count(*) FROM runtime_switch_audit WHERE event_type='opened'"), [(1,)])

    def test_a_closed_switch_does_not_open_again_by_a_late_message(self):
        self._on()
        self._off()
        with self.assertRaises(ValueError):
            switch.set_switch(True, self.switch_id, AGENTS, OWNER, "Came late", [OWNER])
        self.assertFalse(switch.may_run())
        first = self.switch_id
        self._on()
        self._on()
        with self.assertRaises(ValueError):
            switch.set_switch(True, "switch-number-2", AGENTS, OWNER, "Came late", [OWNER])
        self.assertNotEqual(first, switch.current()["switch_id"])
        self.assertTrue(switch.may_run())
        for change in ("UPDATE runtime_switch_audit SET reason='x'", "DELETE FROM runtime_switch_audit"):
            with self.assertRaises(sqlite3.IntegrityError):
                self._sql(change)

    def test_work_that_runs_when_it_closes_is_kept_and_not_run_again(self):
        task = self._task()
        self._on()

        def closes_meanwhile(*_args):
            self._off()
            return RESULT

        with patch.object(worker, "run_four_model_review", side_effect=closes_meanwhile) as asked:
            self.assertEqual(worker.run_once("one")["result"]["status"], "stopped")
            self.assertEqual(delegation.get_task(task)["status"], "in_progress")
            self.assertEqual(delegation.get_task(task)["human_review"]["review_status"], "awaiting_agent_result")
            self.assertEqual(self._lease(task), ("retry", 0, 1))
            self.assertEqual(worker.run_once("one"), {"claimed": False})
            self._on()
            done = worker.run_once("two")["result"]
            self.assertEqual(asked.call_count, 1)
        self.assertEqual(done["status"], "awaiting_admin_review")
        self.assertEqual(worker.run_once("two"), {"claimed": False})
        self.assertEqual(delegation.get_task(task)["status"], "completed")
        events = self._events(task)
        self.assertEqual([events.count(kind) for kind in ("in_progress", "execution_stopped", "completed", "human_review_pending")], [1, 1, 1, 1])
        self.assertEqual(len(worker.execution_results_for_task(task)["results"]), 1)

    def test_work_that_had_no_answer_yet_runs_once_after_the_next_opening(self):
        task = self._task()
        self._on()
        claim = worker.claim_task("one")
        self._off()
        with patch.object(worker, "run_four_model_review", return_value=RESULT) as asked:
            self.assertEqual(worker.execute_claim(claim, "one")["status"], "stopped")
            asked.assert_not_called()
            self.assertEqual(self._lease(task), ("retry", 0, 0))
            self._on()
            self.assertEqual(worker.run_once("one")["result"]["status"], "awaiting_admin_review")
            asked.assert_called_once()

    def test_a_kept_answer_that_was_changed_is_not_used(self):
        task = self._task()
        self._on()
        with patch.object(worker, "run_four_model_review", side_effect=lambda *_: (self._off(), RESULT)[1]):
            worker.run_once("one")
        self._sql("DROP TRIGGER prevent_worker_result_update")
        self._sql("UPDATE worker_execution_results SET result_json='{}'")
        self._on()
        with patch.object(worker, "run_four_model_review", return_value=RESULT) as asked:
            worker.run_once("one")
            asked.assert_called_once()
        self.assertEqual(delegation.get_task(task)["status"], "completed")

    def test_a_waiting_retry_keeps_its_turn_and_loses_no_try(self):
        task = self._task()
        self._on()
        worker.fail_claim(worker.claim_task("one"), RuntimeError("provider timeout"), "one")
        self._off()
        self._sql("UPDATE worker_task_leases SET next_attempt_at=0,retry_count=?", worker.MAX_ATTEMPTS)
        before = self._lease(task)
        self.assertIsNone(worker.claim_task("one"))
        self.assertEqual(self._lease(task), before)  # not repeated, and not given up either
        self.assertEqual(delegation.get_task(task)["status"], "in_progress" if "in_progress" in self._events(task) else "assigned")
        self._sql("UPDATE worker_task_leases SET retry_count=1")
        self._on()
        with patch.object(worker, "run_four_model_review", return_value=RESULT) as asked:
            worker.run_once("one")
            worker.run_once("one")
            asked.assert_called_once()

    def test_one_agent_that_is_not_enabled_waits_and_the_others_work(self):
        waits, works = self._task("industrial_asset"), self._task("brokerage")
        self._on(["brokerage"])
        with patch.object(worker, "run_four_model_review", return_value=RESULT) as asked:
            self.assertEqual(worker.run_once("one")["result"]["task_id"], works)
            self.assertEqual(worker.run_once("one"), {"claimed": False})
            self.assertEqual(delegation.get_task(waits)["status"], "assigned")
            switch.set_switch(True, self.switch_id, AGENTS, OWNER, "One more agent", [OWNER])
            self.assertEqual(worker.run_once("one")["result"]["task_id"], waits)
            self.assertEqual(asked.call_count, 2)

    def test_no_model_is_asked_while_it_is_off(self):
        self.assertIs(crew._only_while_on(None), False)
        with patch.object(crew, "Crew") as made:
            self.assertEqual(crew.run_four_model_review("Synthetic")["status"], "review_unavailable")
            made.assert_not_called()
        from crewai.hooks import get_before_llm_call_hooks
        self.assertIn(crew._only_while_on, get_before_llm_call_hooks())
        self._on()
        self.assertIsNone(crew._only_while_on(None))

    def test_a_question_that_was_not_sent_yet_is_stopped_inside_crewai(self):
        keys = {"ANTHROPIC_API_KEY": "isolated-test-placeholder", "XAI_API_KEY": "isolated-test-placeholder", "DEEPSEEK_API_KEY": "isolated-test-placeholder",
                "CREWAI_DISABLE_TELEMETRY": "true"}
        for provider in ("claude", "grok", "deepseek"):
            first = iter([True])
            with self.subTest(provider=provider), patch.dict(os.environ, keys), patch("httpx.Client.send", side_effect=AssertionError("sent")) as sent, \
                    patch.object(crew, "LLM", wraps=crew.LLM) as made, patch.object(crew, "may_run", side_effect=lambda: next(first, False)):
                self.assertEqual(crew._review(provider, "Synthetic", "")["error"], "LLMCallBlockedError")
                sent.assert_not_called()
                self.assertEqual(made.call_args.kwargs["max_retries"], 0)


class SwitchDoors(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        SwitchTests.setUp(self)

    _on, _off, _task, _sql = SwitchTests._on, SwitchTests._off, SwitchTests._task, SwitchTests._sql

    async def _refused(self, status, call):
        with self.assertRaises(HTTPException) as stopped:
            await call
        self.assertEqual(stopped.exception.status_code, status)

    async def test_every_door_that_starts_work_is_closed_and_reading_stays_open(self):
        task = self._task()
        new = delegation.create_task("asset_review", "Second", "Sanitized only", MANAGER)["task_id"]
        assign = api.TaskAssignmentRequest(agent_id="industrial_asset", reason="Synthetic")
        with patch.object(api, "EGIDAdvisoryFlow") as flow, patch.object(api, "discover_repository") as reader:
            await self._refused(423, api.create_review(api.ReviewRequest(request="Synthetic")))
            await self._refused(423, api.create_github_review(api.GitHubReviewRequest(request="Synthetic")))
            await self._refused(423, api.assign_delegated_task(new, assign, MANAGER))
            flow.assert_not_called()
            reader.assert_not_called()
        self.assertEqual(delegation.get_task(new)["status"], "queued")
        refused = self._sql("SELECT actor_id,reason FROM runtime_switch_audit WHERE event_type='refused' ORDER BY rowid")
        self.assertEqual(refused, [("service:agent-token", "advisory_review"), ("service:agent-token", "repository_review"), (MANAGER, "assign_task industrial_asset")])
        self.assertEqual((await api.get_delegated_task(task, MANAGER))["task"]["task_id"], task)
        self.assertFalse((await api.health())["runtime_open"])
        self._on(["brokerage"])
        await self._refused(423, api.assign_delegated_task(new, assign, MANAGER))
        self._on()
        self.assertEqual((await api.assign_delegated_task(new, assign, MANAGER))["task_state"], "assigned")

    async def test_only_a_configured_owner_opens_and_everybody_signed_closes(self):
        word = api.RuntimeSwitchRequest(enabled=True, switch_id="switch-by-door", agents=AGENTS, reason="Synthetic")
        await self._refused(403, api.set_runtime_switch(word, MANAGER))
        self.assertTrue((await api.set_runtime_switch(word, OWNER))["open"])
        closing = word.model_copy(update={"enabled": False})
        self.assertFalse((await api.set_runtime_switch(closing, MANAGER))["open"])
        await self._refused(409, api.set_runtime_switch(word, OWNER))


class DecisionTests(unittest.TestCase):
    _task, _sql = SwitchTests._task, SwitchTests._sql

    def setUp(self):
        SwitchTests.setUp(self)
        self.task = self._task()
        delegation.update_task_status(self.task, "in_progress", "industrial_asset", "Started")
        delegation.update_task_status(self.task, "completed", "industrial_asset", "Finished", "Synthetic result")

    def _decide(self, who, decision, seen=""):
        return delegation.review_task(self.task, who, decision, "Synthetic reason", [OWNER], [ADMIN], seen)["human_review"]

    def test_a_decision_on_an_older_state_is_not_recorded(self):
        seen = delegation.get_task(self.task)["human_review"]["updated_at"]
        self._decide(MANAGER, "escalate", seen)
        with self.assertRaises(ValueError):
            self._decide(OWNER, "confirm", seen)
        self.assertEqual(delegation.get_task(self.task)["human_review"]["review_status"], "escalated")

    def test_an_escalated_task_waits_for_the_owner(self):
        self._decide(MANAGER, "escalate")
        for who, decision in ((MANAGER, "confirm"), (BACKUP, "return"), (ADMIN, "escalate"), (OWNER, "escalate")):
            with self.assertRaises(PermissionError):
                self._decide(who, decision)
        with self.assertRaises(PermissionError):
            delegation.assign_task(self.task, "brokerage", MANAGER, "Past the owner")
        self.assertEqual(self._decide(OWNER, "return")["review_status"], "returned")
        for decision in ("confirm", "return"):
            with self.assertRaises(ValueError):
                self._decide(MANAGER, decision)
        self.assertEqual(delegation.assign_task(self.task, "brokerage", MANAGER, "Another result")["status"], "assigned")


if __name__ == "__main__":
    unittest.main()
