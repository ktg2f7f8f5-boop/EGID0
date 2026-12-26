"""Regression coverage for exact restoration of Frappe workflow flags."""
import inspect
import unittest
from pathlib import Path

import frappe

from egid_core.api.v1 import requests
from egid_core.egid_services.doctype.egid_consultation_payment_receipt.egid_consultation_payment_receipt import (
    EGIDConsultationPaymentReceipt,
)
from egid_core.workflow_flags import preserve_workflow_flags


class TestWorkflowFlagRestoration(unittest.TestCase):
    def _assert_restored(self, flag_name, initial_state, raises=False):
        flags = frappe.flags
        originally_present = flag_name in flags
        original_value = flags.get(flag_name)
        try:
            if initial_state == "absent":
                flags.pop(flag_name, None)
            elif initial_state == "none":
                flags[flag_name] = None
            elif initial_state == "false":
                flags[flag_name] = False
            elif initial_state == "true":
                flags[flag_name] = True
            else:
                raise AssertionError(initial_state)

            if raises:
                with self.assertRaisesRegex(RuntimeError, "save failed"):
                    with preserve_workflow_flags(flag_name):
                        self.assertIs(flags.get(flag_name), True)
                        raise RuntimeError("save failed")
            else:
                with preserve_workflow_flags(flag_name):
                    self.assertIs(flags.get(flag_name), True)

            if initial_state == "absent":
                self.assertNotIn(flag_name, flags)
            else:
                expected = {"none": None, "false": False, "true": True}[initial_state]
                self.assertIn(flag_name, flags)
                self.assertIs(flags[flag_name], expected)
        finally:
            if originally_present:
                flags[flag_name] = original_value
            else:
                flags.pop(flag_name, None)

    def test_absent_none_false_and_true_states_restore_after_success(self):
        for state in ("absent", "none", "false", "true"):
            with self.subTest(state=state):
                self._assert_restored("egid_test_workflow_flag", state)

    def test_absent_none_false_and_true_states_restore_after_exception(self):
        for state in ("absent", "none", "false", "true"):
            with self.subTest(state=state):
                self._assert_restored("egid_test_workflow_flag", state, raises=True)

    def test_multiple_flags_restore_independently(self):
        names = ("egid_test_payment_flag", "egid_test_finance_flag")
        flags = frappe.flags
        old = {name: (name in flags, flags.get(name)) for name in names}
        try:
            flags.pop(names[0], None)
            flags[names[1]] = False
            with preserve_workflow_flags(*names):
                self.assertTrue(all(flags[name] is True for name in names))
            self.assertNotIn(names[0], flags)
            self.assertIs(flags[names[1]], False)
        finally:
            for name, (present, value) in old.items():
                if present:
                    flags[name] = value
                else:
                    flags.pop(name, None)

    def test_nested_calls_restore_outer_true_state(self):
        flag = "egid_test_nested_flag"
        flags = frappe.flags
        old_present, old_value = flag in flags, flags.get(flag)
        try:
            flags[flag] = False
            with preserve_workflow_flags(flag):
                self.assertIs(flags[flag], True)
                with preserve_workflow_flags(flag):
                    self.assertIs(flags[flag], True)
                self.assertIs(flags[flag], True)
            self.assertIs(flags[flag], False)
        finally:
            if old_present:
                flags[flag] = old_value
            else:
                flags.pop(flag, None)

    def test_all_affected_save_paths_use_the_shared_restoration_context(self):
        functions = (
            requests.request_consultation_slot,
            requests.set_consultation_fee,
            requests.confirm_consultation_appointment,
            requests.review_service_request_financials,
            requests.approve_service_request_financial_disclosure,
            EGIDConsultationPaymentReceipt.after_insert,
        )
        for function in functions:
            with self.subTest(function=function.__qualname__):
                self.assertIn("preserve_workflow_flags", inspect.getsource(function))


    def test_explicit_false_and_none_values_restore_exactly(self):
        flag = "egid_test_explicit_value_flag"
        flags = frappe.flags
        old_present, old_value = flag in flags, flags.get(flag)
        try:
            for temporary_value in (False, None):
                flags[flag] = True
                with preserve_workflow_flags(
                    flag, values={flag: temporary_value}
                ):
                    self.assertIs(flags[flag], temporary_value)
                self.assertIs(flags[flag], True)
        finally:
            if old_present:
                flags[flag] = old_value
            else:
                flags.pop(flag, None)

    def test_unlisted_temporary_value_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "not included"):
            with preserve_workflow_flags(
                "egid_test_allowed_flag",
                values={"egid_test_other_flag": False},
            ):
                pass

    def test_workflow_modules_do_not_assign_scoped_flags_directly(self):
        app_root = Path(__file__).resolve().parents[1]
        relative_paths = (
            "api/v1/requests.py",
            "api/v1/finance_approvals.py",
            "api/v1/brokerage.py",
            "api/v1/projects.py",
            "api/v1/assets.py",
            "api/v1/compliance.py",
            "api/v1/onboarding.py",
            "api/v1/content.py",
            "api/v1/rc7_catalog.py",
            "api/v1/expert_sessions.py",
            "install.py",
            "egid_services/doctype/egid_consultation_payment_receipt/"
            "egid_consultation_payment_receipt.py",
        )
        for relative_path in relative_paths:
            source = (app_root / relative_path).read_text(encoding="utf-8")
            with self.subTest(path=relative_path):
                self.assertIn("preserve_workflow_flags", source)
                self.assertNotRegex(
                    source,
                    r"frappe\.flags(?:\.[A-Za-z_][A-Za-z0-9_]*|\[[^]]+\])\s*=",
                )
