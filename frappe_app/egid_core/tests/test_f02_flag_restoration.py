"""Draft regression tests (v2.1) for F-02: workflow flag restoration in requests.py.

Standalone draft — NOT applied to the repository.
Matches every exact guard, DB lock call, import, and document precondition in
`egid_core/api/v1/requests.py`:

1. `request_consultation_slot` (L193–220)
   - Flag: `egid_consultation_payment_action`
2. `set_consultation_fee` (L230–275)
   - Flags: `egid_consultation_payment_action`, `egid_finance_approval_action`
   - Tests the full Cartesian product of initial states `(False, True, _MISSING)^2`,
     including all mixed states `(False, True)`, `(True, False)`, `(_MISSING, True)`,
     `(True, _MISSING)`, `(_MISSING, False)`, and `(False, _MISSING)`.
3. `review_service_request_financials` (L418–452)
   - Flag: `egid_finance_approval_action`
4. `approve_service_request_financial_disclosure` (L456–494)
   - Guard: `egid_core.security.require_owner_approver`
   - Preconditions: `doc.finance_review_status == "Approved"`, `doc.finance_reviewed_by != frappe.session.user`
   - Flag: `egid_finance_approval_action`

Restores `frappe.flags` entries and `frappe.session.user` with exact presence
semantics (including `None` and absent attribute).
"""

from __future__ import annotations

import itertools
import unittest
from unittest.mock import MagicMock, patch

import frappe
from egid_core.api.v1 import requests as requests_api

_MISSING = object()
_PAYMENT_FLAG = "egid_consultation_payment_action"
_FINANCE_FLAG = "egid_finance_approval_action"
_TEST_CLIENT = "client-f02@example.com"
_TEST_FINANCE = "finance-f02@example.com"
_TEST_OWNER = "owner-f02@example.com"


def _set_flag(name: str, value) -> None:
    if value is _MISSING:
        frappe.flags.pop(name, None)
    else:
        frappe.flags[name] = value


def _assert_flag_state(testcase: unittest.TestCase, name: str, expected) -> None:
    if expected is _MISSING:
        testcase.assertNotIn(
            name,
            frappe.flags,
            f"Expected flag {name!r} to remain absent, got {frappe.flags.get(name)!r}",
        )
    else:
        testcase.assertIn(name, frappe.flags, f"Expected flag {name!r} to remain present")
        testcase.assertIs(frappe.flags[name], expected)


def _make_doc(
    *,
    requested_by: str = _TEST_CLIENT,
    finance_review_status: str = "Pending Review",
    finance_reviewed_by: str | None = _TEST_FINANCE,
    raise_on_save: bool = False,
) -> MagicMock:
    doc = MagicMock()
    doc.name = "EGID-SR-TEST-0001"
    doc.requested_by = requested_by
    doc.consultation_amount_paid = 0
    doc.consultation_fee_amount = 100
    doc.consultation_fee_currency = "EGP"
    doc.consultation_due_date = None
    doc.consultation_payment_status = "Unpaid"
    doc.finance_review_status = finance_review_status
    doc.finance_reviewed_by = finance_reviewed_by
    doc.owner_approval_status = "Awaiting Finance Review"
    doc.consultation_event = None
    doc.reload.return_value = doc
    if raise_on_save:
        doc.save.side_effect = RuntimeError("simulated save failure")
    return doc


class TestF02RequestsFlagRestoration(unittest.TestCase):
    """Independent unit tests (v2.1) for F-02 flag restoration semantics."""

    def setUp(self) -> None:
        self._orig_payment = frappe.flags[_PAYMENT_FLAG] if _PAYMENT_FLAG in frappe.flags else _MISSING
        self._orig_finance = frappe.flags[_FINANCE_FLAG] if _FINANCE_FLAG in frappe.flags else _MISSING
        self._orig_user_present = hasattr(frappe.session, "user")
        self._orig_user = getattr(frappe.session, "user", _MISSING)

    def tearDown(self) -> None:
        _set_flag(_PAYMENT_FLAG, self._orig_payment)
        _set_flag(_FINANCE_FLAG, self._orig_finance)
        if self._orig_user_present:
            frappe.session.user = self._orig_user
        elif hasattr(frappe.session, "user"):
            delattr(frappe.session, "user")

    def _run_site(self, site: str, doc: MagicMock) -> None:
        future_dt = frappe.utils.add_days(frappe.utils.now_datetime(), 3)
        if site == "request_consultation_slot":
            frappe.session.user = _TEST_CLIENT
            with (
                patch.object(requests_api, "_require_client"),
                patch.object(requests_api, "_get_owned_consultation", return_value=doc),
                patch.object(frappe, "get_doc", return_value=doc),
            ):
                requests_api.request_consultation_slot(doc.name, future_dt)
        elif site == "set_consultation_fee":
            frappe.session.user = _TEST_FINANCE
            with (
                patch.object(requests_api, "_require_finance_operator"),
                patch.object(requests_api, "_get_owned_consultation", return_value=doc),
                patch.object(frappe.db, "sql"),
            ):
                requests_api.set_consultation_fee(doc.name, 1000, currency="EGP")
        elif site == "review_service_request_financials":
            frappe.session.user = _TEST_FINANCE
            with (
                patch.object(requests_api, "_require_finance_operator"),
                patch.object(requests_api, "refuse_own_money_review"),
                patch.object(frappe.db, "sql"),
                patch.object(frappe, "get_doc", return_value=doc),
            ):
                requests_api.review_service_request_financials(doc.name, "Approved", "ok")
        elif site == "approve_service_request_financial_disclosure":
            frappe.session.user = _TEST_OWNER
            with (
                patch("egid_core.security.require_owner_approver"),
                patch.object(frappe.db, "sql"),
                patch.object(frappe, "get_doc", return_value=doc),
            ):
                requests_api.approve_service_request_financial_disclosure(
                    doc.name, "Approved", "ok"
                )
        else:
            raise ValueError(f"Unknown site: {site}")

    def _check_matrix(
        self,
        site: str,
        flags: tuple[str, ...],
        *,
        finance_review_status: str = "Pending Review",
        finance_reviewed_by: str | None = _TEST_FINANCE,
    ) -> None:
        for state_tuple in itertools.product((False, True, _MISSING), repeat=len(flags)):
            for raise_on_save in (False, True):
                with self.subTest(
                    site=site,
                    initial=dict(zip(flags, state_tuple)),
                    raise_on_save=raise_on_save,
                ):
                    for flag_name, initial in zip(flags, state_tuple):
                        _set_flag(flag_name, initial)
                    doc = _make_doc(
                        requested_by=_TEST_CLIENT,
                        finance_review_status=finance_review_status,
                        finance_reviewed_by=finance_reviewed_by,
                        raise_on_save=raise_on_save,
                    )
                    if raise_on_save:
                        with self.assertRaises(RuntimeError):
                            self._run_site(site, doc)
                    else:
                        self._run_site(site, doc)
                    doc.save.assert_called_once_with(ignore_permissions=True)
                    for flag_name, initial in zip(flags, state_tuple):
                        _assert_flag_state(self, flag_name, initial)

    def test_request_consultation_slot_restores_payment_flag(self) -> None:
        self._check_matrix("request_consultation_slot", (_PAYMENT_FLAG,))

    def test_set_consultation_fee_restores_both_flags_including_mixed_states(self) -> None:
        self._check_matrix("set_consultation_fee", (_PAYMENT_FLAG, _FINANCE_FLAG))

    def test_review_service_request_financials_restores_finance_flag(self) -> None:
        self._check_matrix("review_service_request_financials", (_FINANCE_FLAG,))

    def test_approve_service_request_financial_disclosure_restores_finance_flag(self) -> None:
        self._check_matrix(
            "approve_service_request_financial_disclosure",
            (_FINANCE_FLAG,),
            finance_review_status="Approved",
            finance_reviewed_by=_TEST_FINANCE,
        )


if __name__ == "__main__":
    unittest.main()
