"""Standalone Stage 4 Assets & GIS verification suite for Frappe-EGID-TEST.

Run on branch review/rc1-clean without modifying any application files:
    bench --site egid.local run-tests --module egid_core.tests.test_stage4_assets_gis
"""
import json
import math
import unittest

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import now_datetime

from egid_core.api.v1 import assets as assets_api
from egid_core.api.v1 import cad as cad_api
from egid_core.egid_core.doctype.egid_industrial_asset.egid_industrial_asset import (
    validate_google_maps_url,
)
from egid_core.tests.asset_approval import approve


def _ensure_test_user(email, first_name, role):
    if frappe.db.exists("User", email):
        user = frappe.get_doc("User", email)
    else:
        user = frappe.get_doc({
            "doctype": "User",
            "email": email,
            "first_name": first_name,
            "enabled": 1,
            "send_welcome_email": 0,
            "user_type": "System User" if role != "EGID Client" else "Website User",
        }).insert(ignore_permissions=True)
    existing_roles = {r.role for r in user.roles}
    if role not in existing_roles:
        user.append("roles", {"role": role})
        user.save(ignore_permissions=True)
    return email


class TestStage4AssetsGIS(FrappeTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        previous_user = frappe.session.user
        try:
            frappe.set_user("Administrator")
            cls.client_user = _ensure_test_user(
                "stage4.client@egid.test", "Stage4 Client", "EGID Client"
            )
            cls.verifier_user = _ensure_test_user(
                "stage4.verifier@egid.test", "Stage4 Verifier", "EGID Verification Officer"
            )
            cls.second_verifier = _ensure_test_user(
                "stage4.verifier2@egid.test", "Stage4 Second Verifier", "EGID Verification Officer"
            )
            cls.broker_user = _ensure_test_user(
                "stage4.broker@egid.test", "Stage4 Broker", "EGID Brokerage Officer"
            )
            cls.auditor_user = _ensure_test_user(
                "stage4.auditor@egid.test", "Stage4 Auditor", "EGID Read Only Auditor"
            )
        finally:
            frappe.set_user(previous_user)

    def setUp(self):
        super().setUp()
        self._previous_user = frappe.session.user

    def tearDown(self):
        frappe.set_user(self._previous_user)
        super().tearDown()

    # ------------------------------------------------------------------
    # 1. End-to-end Assets & GIS lifecycle
    # ------------------------------------------------------------------
    def _create_verified_published_asset(self, title_suffix="E2E"):
        control_points = [
            {"source_x": 0, "source_y": 0, "target_x": 379000, "target_y": 3342000},
            {"source_x": 100, "source_y": 0, "target_x": 379100, "target_y": 3342000},
            {"source_x": 100, "source_y": 50, "target_x": 379100, "target_y": 3342050},
            {"source_x": 0, "source_y": 50, "target_x": 379000, "target_y": 3342050},
        ]
        vertices = [
            {"x": 0, "y": 0},
            {"x": 100, "y": 0},
            {"x": 100, "y": 50},
            {"x": 0, "y": 50},
        ]

        frappe.set_user(self.client_user)
        submitted = assets_api.submit_asset(
            asset_title=f"Stage4 Factory {title_suffix}",
            asset_type="Factory",
            city="10th of Ramadan City",
            governorate="Sharqia",
            industrial_zone="Zone A1",
            area_sqm=5000,
            transaction_type="Sale",
            google_maps_url="https://maps.google.com/?q=30.2045514,31.7491324",
            latitude=30.2045514,
            longitude=31.7491324,
            coordinate_source="Google Maps shared location",
        )
        asset_name = submitted["name"]

        # Unverified draft must NOT appear in Guest catalog
        frappe.set_user("Guest")
        guest_before = assets_api.list_published(page_length=50)["items"]
        self.assertFalse(any(r["name"] == asset_name for r in guest_before))

        frappe.set_user(self.verifier_user)
        assets_api.review_asset_coordinates(
            asset=asset_name,
            decision="Verified",
            latitude=30.2045514,
            longitude=31.7491324,
            source="EGID field survey",
            note="Stage4 coordinate pin confirmed",
        )
        assets_api.calculate_asset_cad_calibration(
            asset_name=asset_name,
            source_crs="LOCAL_CAD_M",
            target_crs="EPSG:32636",
            source_units="Meters",
            control_points_json=json.dumps(control_points),
            vertices_json=json.dumps(vertices),
        )
        decision = {"asset_name": asset_name, "decision": "Approved", "note": "Stage4 4-point calibration verified"}
        # Whoever calculated the boundary cannot approve it, and nobody can write the result by hand.
        with self.assertRaises(frappe.PermissionError):
            assets_api.review_asset_cad_boundary(**decision)
        for field, value in (("cad_boundary_review_status", "Verified"), ("cad_calculated_by", ""), ("cad_map_vertices_json", "[]"), ("cad_measured_area_sqm", 9000)):
            by_hand = frappe.get_doc("EGID Industrial Asset", asset_name)
            by_hand.set(field, value)
            self.assertRaises(frappe.ValidationError, by_hand.save)
        frappe.set_user(self.second_verifier)
        assets_api.review_asset_cad_boundary(**decision)
        frappe.set_user(self.verifier_user)
        assets_api.review_asset(
            asset=asset_name,
            decision="Verified",
            notes="Confidential internal reviewer note",
        )
        approve(asset_name)
        pub = assets_api.publish_asset(asset=asset_name)
        self.assertEqual(pub["publication_status"], "Published")
        return asset_name

    def test_full_asset_gis_lifecycle_and_guest_projection(self):
        asset_name = self._create_verified_published_asset("Lifecycle")

        frappe.set_user("Administrator")
        doc = frappe.get_doc("EGID Industrial Asset", asset_name)
        self.assertAlmostEqual(doc.cad_rms_error_m, 0.0, places=6)
        self.assertAlmostEqual(doc.cad_measured_area_sqm, 5000.0, places=4)
        self.assertAlmostEqual(doc.cad_perimeter_m, 300.0, places=4)

        frappe.set_user("Guest")
        items = assets_api.list_published(page_length=50)["items"]
        match = next((r for r in items if r["name"] == asset_name), None)
        self.assertIsNotNone(match, "Verified & published asset missing from list_published")
        self.assertNotIn("internal_notes", match)
        self.assertNotIn("coordinate_review_note", match)
        self.assertEqual(match["coordinate_status"], "Verified")
        self.assertIsNotNone(match["latitude"])
        self.assertIsNotNone(match["cad_transformed_vertices_json"])

    def test_payment_terms_are_checked_and_cleared_for_cash(self):
        frappe.set_user(self.client_user)
        name = assets_api.submit_asset(asset_title="Terms", asset_type="Factory", city="10th of Ramadan City")["name"]
        frappe.set_user(self.verifier_user)
        doc = frappe.get_doc("EGID Industrial Asset", name)
        doc.update({"payment_method": "Installments", "down_payment_percent": 120})
        self.assertRaises(frappe.ValidationError, doc.save)
        doc.reload()
        doc.update({"payment_method": "Installments", "down_payment_percent": 25, "installment_months": 36})
        doc.save()
        self.assertEqual((doc.down_payment_percent, doc.installment_months), (25, 36))
        doc.payment_method = "Cash"
        doc.save()
        self.assertEqual((doc.down_payment_percent, doc.installment_months), (0, 0))
        doc.area_sqm = 500
        doc.save()
        doc.area_sqm = 0
        self.assertRaises(frappe.ValidationError, doc.save)

    # ------------------------------------------------------------------
    # 2. Guest isolation for unverified coordinates & unapproved CAD
    # ------------------------------------------------------------------
    def test_guest_isolation_hides_unverified_coords_and_cad(self):
        frappe.set_user(self.client_user)
        asset_name = assets_api.submit_asset(
            asset_title="Stage4 Partial Isolation",
            asset_type="Warehouse",
            city="10th of Ramadan City",
            area_sqm=1200,
            latitude=30.21,
            longitude=31.75,
            coordinate_source="Owner supplied pin",
        )["name"]

        # Verify & publish asset WITHOUT verifying coordinates or CAD
        frappe.set_user(self.verifier_user)
        assets_api.review_asset(asset=asset_name, decision="Verified", notes="TOP SECRET")
        approve(asset_name)
        assets_api.publish_asset(asset=asset_name)

        # Confirm apple_maps_url is included in public projection when present
        frappe.set_user("Administrator")
        test_apple_url = "https://maps.apple.com/?ll=30.21,31.75&q=Stage4"
        frappe.db.set_value("EGID Industrial Asset", asset_name, "apple_maps_url", test_apple_url)

        frappe.set_user("Guest")
        items = assets_api.list_published(page_length=50)["items"]
        match = next((r for r in items if r["name"] == asset_name), None)
        self.assertIsNotNone(match)
        self.assertIsNone(match["latitude"])
        self.assertIsNone(match["longitude"])
        self.assertIsNone(match["coordinate_source"])
        self.assertIsNone(match["cad_transformed_vertices_json"])
        self.assertIsNone(match["cad_map_vertices_json"])
        self.assertNotIn("internal_notes", match)
        self.assertEqual(match["apple_maps_url"], test_apple_url)

    # ------------------------------------------------------------------
    # 3. Map URL validation (Google Maps strict; Apple Maps note)
    # ------------------------------------------------------------------
    def test_google_maps_url_validation(self):
        valid_urls = [
            "https://maps.google.com/?q=30.2045,31.7491",
            "https://www.google.com/maps/@30.2045,31.7491,15z",
            "https://maps.app.goo.gl/example123",
        ]
        for url in valid_urls:
            validate_google_maps_url(url)

        invalid_urls = [
            "http://maps.google.com/?q=30.2,31.7",
            "https://evil.example.com/maps?q=1,2",
            "https://maps.google.com:8443/?q=1,2",
            "https://user:pass@maps.google.com/?q=1,2",
            "https://www.google.com/search?q=not-maps",
        ]
        for url in invalid_urls:
            with self.assertRaises(frappe.ValidationError, msg=f"Should reject {url}"):
                validate_google_maps_url(url)

    # ------------------------------------------------------------------
    # 4. CAD geometry & numerical guardrails
    # ------------------------------------------------------------------
    def test_cad_affine_bounds_and_invalid_inputs(self):
        # Minimum valid (3 non-collinear points)
        pts_3 = [
            {"source_x": 0, "source_y": 0, "target_x": 1000, "target_y": 2000},
            {"source_x": 10, "source_y": 0, "target_x": 1020, "target_y": 2000},
            {"source_x": 0, "source_y": 10, "target_x": 1000, "target_y": 2020},
        ]
        res = cad_api.calibrate_affine(pts_3)
        self.assertEqual(res["control_points_count"], 3)
        self.assertLess(res["rms_error_m"], 1e-9)

        # Maximum valid (100 points)
        pts_100 = [
            {
                "source_x": i,
                "source_y": (i % 10) + (i // 10) ** 2 * 0.1,
                "target_x": 500 + 2 * i,
                "target_y": 800 + 3 * ((i % 10) + (i // 10) ** 2 * 0.1),
            }
            for i in range(100)
        ]
        self.assertEqual(cad_api.calibrate_affine(pts_100)["control_points_count"], 100)

        # < 3 and > 100 rejected
        with self.assertRaises(ValueError):
            cad_api.calibrate_affine(pts_3[:2])
        with self.assertRaises(ValueError):
            cad_api.calibrate_affine(pts_100 + [pts_100[0]])

        # Collinear rejected
        collinear = [
            {"source_x": 0, "source_y": 0, "target_x": 0, "target_y": 0},
            {"source_x": 5, "source_y": 5, "target_x": 10, "target_y": 10},
            {"source_x": 10, "source_y": 10, "target_x": 20, "target_y": 20},
        ]
        with self.assertRaises(ValueError):
            cad_api.calibrate_affine(collinear)

        # NaN, Inf, non-numeric rejected
        for bad in (float("nan"), float("inf"), "not-a-number"):
            bad_pts = [dict(p) for p in pts_3]
            bad_pts[0]["source_x"] = bad
            with self.assertRaises(ValueError):
                cad_api.calibrate_affine(bad_pts)

    def test_cad_polygon_area_perimeter_and_degenerate(self):
        params = {"x": [1.0, 0.0, 0.0], "y": [0.0, 1.0, 0.0]}
        rect = cad_api.transform_polygon(
            [{"x": 0, "y": 0}, {"x": 40, "y": 0}, {"x": 40, "y": 25}, {"x": 0, "y": 25}],
            params,
        )
        self.assertAlmostEqual(rect["area_sqm"], 1000.0, places=6)
        self.assertAlmostEqual(rect["perimeter_m"], 130.0, places=6)
        self.assertEqual(rect["boundary_status"], "Pending Survey Review")

        with self.assertRaises(ValueError):
            cad_api.transform_polygon(
                [{"x": 0, "y": 0}, {"x": 10, "y": 0}, {"x": 20, "y": 0}],
                params,
            )

    # ------------------------------------------------------------------
    # 5. Role & SoD separation on APIs (server-side enforcement)
    # ------------------------------------------------------------------
    def test_role_separation_and_server_side_write_protection(self):
        frappe.set_user(self.client_user)
        asset_name = assets_api.submit_asset(
            asset_title="Stage4 SoD Asset",
            asset_type="Industrial Land",
            city="10th of Ramadan City",
            area_sqm=2500,
        )["name"]

        for unauthorized in (self.guest_context, self.broker_user, self.auditor_user):
            user = "Guest" if callable(unauthorized) else unauthorized
            frappe.set_user(user)
            with self.assertRaises(frappe.PermissionError, msg=f"{user} must not verify coords"):
                assets_api.review_asset_coordinates(asset_name, "Verified", 30.2, 31.7)
            with self.assertRaises(frappe.PermissionError, msg=f"{user} must not verify asset"):
                assets_api.review_asset(asset_name, "Verified")
            with self.assertRaises(frappe.PermissionError, msg=f"{user} must not publish asset"):
                assets_api.publish_asset(asset_name)
            with self.assertRaises(frappe.PermissionError, msg=f"{user} must not calibrate CAD"):
                assets_api.calculate_asset_cad_calibration(
                    asset_name, "LOCAL_CAD_M", "EPSG:32636", "Meters", "[]", "[]"
                )

        # Client cannot modify permlevel=1 apple_maps_url directly
        frappe.set_user(self.client_user)
        with self.assertRaises(frappe.PermissionError):
            doc = frappe.get_doc("EGID Industrial Asset", asset_name)
            doc.apple_maps_url = "https://maps.apple.com/?ll=0,0"
            doc.save()

    # ------------------------------------------------------------------
    # 6. land_area_sqm regression checks (blank vs 0.0 reload vs explicit 0)
    # ------------------------------------------------------------------
    def test_land_area_sqm_validation_cases(self):
        # Case 1: Omitted (blank) land_area_sqm on create must pass
        frappe.set_user(self.client_user)
        blank_asset = assets_api.submit_asset(
            asset_title="Stage4 Blank Land Area",
            asset_type="Warehouse",
            city="10th of Ramadan City",
            area_sqm=800,
        )["name"]

        # Case 2: Blank Float materialized by Frappe/MariaDB as 0.0 without change must pass
        frappe.set_user(self.verifier_user)
        assets_api.review_asset(asset=blank_asset, decision="Verified", notes="Check blank reload")
        doc = frappe.get_doc("EGID Industrial Asset", blank_asset)
        self.assertIn(doc.land_area_sqm, (None, 0, 0.0))
        doc.save()

        # Case 3a: Explicitly entering 0 on create must be rejected
        frappe.set_user(self.client_user)
        with self.assertRaises(frappe.ValidationError):
            assets_api.submit_asset(
                asset_title="Stage4 Zero Land Area Create",
                asset_type="Warehouse",
                city="10th of Ramadan City",
                area_sqm=800,
                land_area_sqm=0,
            )

        # Case 3b: Changing a positive land_area_sqm to 0 on update must be rejected
        positive_asset = assets_api.submit_asset(
            asset_title="Stage4 Positive Land Area",
            asset_type="Warehouse",
            city="10th of Ramadan City",
            area_sqm=800,
            land_area_sqm=1000,
        )["name"]
        frappe.set_user(self.verifier_user)
        pos_doc = frappe.get_doc("EGID Industrial Asset", positive_asset)
        pos_doc.land_area_sqm = 0
        with self.assertRaises(frappe.ValidationError):
            pos_doc.save()

    @staticmethod
    def guest_context():
        return "Guest"


if __name__ == "__main__":
    unittest.main()