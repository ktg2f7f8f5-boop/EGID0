import json
from pathlib import Path

from frappe.tests.utils import FrappeTestCase


class TestEGIDFutureModulesDormant(FrappeTestCase):
    def test_account_hub_is_preserved_and_company_store_is_preview_only(self):
        app_root = Path(__file__).resolve().parents[1]
        registry_path = app_root / "config" / "egid_future_modules.json"
        registry = json.loads(registry_path.read_text(encoding="utf-8"))

        self.assertEqual(registry["registry_status"], "Partially active")
        account = registry["modules"]["customer_account_hub"]
        store = registry["modules"]["company_product_store"]

        self.assertTrue(account["enabled"])
        self.assertTrue(account["customer_visible"])
        self.assertTrue(account["route_registered"])
        self.assertTrue(account["portal_menu_registered"])
        self.assertEqual(account["preserve_existing_portal"], "/egid-portal")

        self.assertTrue(store["enabled"])
        self.assertTrue(store["experimental_preview_enabled"])
        self.assertTrue(store["customer_visible"])
        self.assertTrue(store["portal_menu_registered"])
        self.assertFalse(store["api_exposed"])
        self.assertFalse(store["doctype_seed_enabled"])
        self.assertFalse(store["notifications_enabled"])
        self.assertFalse(store["supplier_self_service_publication"])
        self.assertTrue(store["publication_requires_egid_review"])
        self.assertFalse(store["checkout_enabled"])
        self.assertFalse(store["payment_processing_enabled"])
        self.assertFalse(store["product_inquiries_enabled"])
