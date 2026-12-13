import json
from pathlib import Path

from frappe.tests.utils import FrappeTestCase


class TestEGIDFutureModulesDormant(FrappeTestCase):
    def test_future_customer_modules_are_explicitly_disabled(self):
        app_root = Path(__file__).resolve().parents[1]
        registry_path = app_root / "config" / "egid_future_modules.json"
        registry = json.loads(registry_path.read_text(encoding="utf-8"))

        self.assertEqual(registry["registry_status"], "Dormant")
        self.assertTrue(registry["activation_requires_explicit_approval"])
        self.assertFalse(registry["runtime_wired"])

        account = registry["modules"]["customer_account_hub"]
        store = registry["modules"]["company_product_store"]
        for module in (account, store):
            self.assertFalse(module["enabled"])
            self.assertFalse(module["customer_visible"])
            self.assertFalse(module["route_registered"])
            self.assertFalse(module["portal_menu_registered"])
            self.assertFalse(module["api_exposed"])
            self.assertFalse(module["doctype_seed_enabled"])
            self.assertFalse(module["notifications_enabled"])

        self.assertEqual(account["preserve_existing_portal"], "/egid-portal")
        self.assertFalse(store["supplier_self_service_publication"])
        self.assertTrue(store["publication_requires_egid_review"])
        self.assertFalse(store["checkout_enabled"])
        self.assertFalse(store["payment_processing_enabled"])
