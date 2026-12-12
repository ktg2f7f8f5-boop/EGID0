"""Runtime integration coverage for customer-owned service requests.

These tests require a disposable Frappe site with the EGID Core app installed.
They exercise the real ORM permission hooks, not only the permission functions.
"""
from unittest.mock import patch
from datetime import timedelta
import hashlib

import frappe
from frappe.tests.utils import FrappeTestCase

from egid_core.api import (
    SERVICE_REQUEST_RATE_WINDOW_SECONDS,
    _enforce_customer_service_request_rate_limit,
    create_service_request,
    get_my_service_requests,
    create_consultation_booking,
    get_my_consultation_bookings,
    get_my_payment_references,
    set_consultation_booking_amount,
    submit_payment_reference,
    review_payment_reference,
    confirm_consultation_booking,
)
from egid_core.install import after_migrate
from frappe.client import get as get_document


class TestServiceRequestPermissionIntegration(FrappeTestCase):
    def setUp(self):
        super().setUp()
        # Frappe's built-in user-creation throttle is unrelated to EGID's
        # production rate limits. Disable it only while this disposable test
        # case creates synthetic users; production throttling remains intact.
        throttle_patcher = patch(
            "frappe.core.doctype.user.user.throttle_user_creation",
            return_value=None,
        )
        throttle_patcher.start()
        self.addCleanup(throttle_patcher.stop)
        suffix = frappe.generate_hash(length=10)
        self.customer_one = f"egid-customer-one-{suffix}@example.invalid"
        self.customer_two = f"egid-customer-two-{suffix}@example.invalid"

        self._create_website_user(self.customer_one)
        self._create_website_user(self.customer_two)

        self.request_one = self._create_request(
            self.customer_one, "Customer one private request"
        )
        self.request_two = self._create_request(
            self.customer_two, "Customer two private request"
        )

    def tearDown(self):
        # The service-request quota uses shared Redis state. Each integration
        # test gets fresh synthetic users, and their keys must be removed so
        # Frappe 15/16 test ordering cannot leak a prior test's quota.
        cache = frappe.cache()
        for user in (self.customer_one, self.customer_two):
            user_key = hashlib.sha256(user.encode("utf-8")).hexdigest()
            cache.delete(cache.make_key(f"egid:service-request:create:{user_key}"))
        frappe.set_user("Administrator")
        super().tearDown()

    def _create_website_user(self, email):
        frappe.get_doc({
            "doctype": "User",
            "email": email,
            "first_name": "EGID Integration Test",
            "enabled": 1,
            "user_type": "Website User",
            "send_welcome_email": 0,
        }).insert(ignore_permissions=True)

    def _create_organization(self, label):
        return frappe.get_doc({
            "doctype": "Organization",
            "organization_name": f"EGID Routing {label}",
            "legal_name": f"EGID Routing {label} Ltd.",
            "organization_type": "Company",
        }).insert(ignore_permissions=True)

    def _add_membership(self, user, organization):
        return frappe.get_doc({
            "doctype": "Organization Member",
            "user": user,
            "organization": organization,
            "is_active": 1,
        }).insert(ignore_permissions=True)

    def _create_request(self, owner, subject, organization=None):
        frappe.set_user(owner)
        values = {
            "doctype": "Service Request",
            "subject": subject,
            "request_type": "Other",
            "requester_name": "EGID Integration Test",
            "requester_contact": owner,
            "status": "New",
        }
        if organization:
            values["organization_ref"] = organization
        return frappe.get_doc(values).insert(ignore_permissions=True)

    def test_internal_staff_list_and_document_reads_are_organization_scoped(self):
        frappe.set_user("Administrator")
        suffix = frappe.generate_hash(length=8)
        org_one = frappe.get_doc({
            "doctype": "Organization",
            "organization_name": f"Staff Scope Org One {suffix}",
            "legal_name": f"Staff Scope Org One {suffix} Ltd.",
            "organization_type": "Company",
        }).insert(ignore_permissions=True)
        org_two = frappe.get_doc({
            "doctype": "Organization",
            "organization_name": f"Staff Scope Org Two {suffix}",
            "legal_name": f"Staff Scope Org Two {suffix} Ltd.",
            "organization_type": "Company",
        }).insert(ignore_permissions=True)

        staff_email = f"egid-finance-{suffix}@example.invalid"
        staff = frappe.get_doc({
            "doctype": "User",
            "email": staff_email,
            "first_name": "EGID Finance Scope Test",
            "enabled": 1,
            "user_type": "System User",
            "send_welcome_email": 0,
        }).insert(ignore_permissions=True)
        staff.add_roles("EGID Finance")

        frappe.get_doc({
            "doctype": "Organization Member",
            "user": staff_email,
            "organization": org_one.name,
            "is_active": 1,
        }).insert(ignore_permissions=True)

        request_one = self._create_request(
            self.customer_one, f"Finance visible request {suffix}", org_one.name
        )
        request_two = self._create_request(
            self.customer_two, f"Finance hidden request {suffix}", org_two.name
        )

        frappe.set_user(staff_email)
        visible = frappe.get_list(
            "Service Request",
            filters={"name": ["in", [request_one.name, request_two.name]]},
            pluck="name",
        )
        self.assertEqual(set(visible), {request_one.name})

        own_org_doc = frappe.get_doc("Service Request", request_one.name)
        other_org_doc = frappe.get_doc("Service Request", request_two.name)
        self.assertTrue(own_org_doc.has_permission("read", user=staff_email))
        self.assertFalse(other_org_doc.has_permission("read", user=staff_email))
        with self.assertRaises(frappe.PermissionError):
            get_document("Service Request", request_two.name)

    def test_website_customer_receives_the_scoped_egid_role(self):
        self.assertIn("EGID Customer", frappe.get_roles(self.customer_one))
        self.assertNotIn("EGID Operations", frappe.get_roles(self.customer_one))

        permissions = frappe.get_all(
            "DocPerm",
            filters={"parent": "Service Request", "role": "EGID Customer"},
            fields=["read", "write", "create", "delete", "if_owner"],
        )
        self.assertTrue(permissions)
        self.assertEqual(permissions[0].read, 1)
        self.assertFalse(permissions[0].if_owner)
        self.assertEqual(permissions[0].write, 0)
        self.assertEqual(permissions[0].create, 0)
        self.assertEqual(permissions[0].delete, 0)

        website_permissions = frappe.get_all(
            "DocPerm",
            filters={"parent": "Service Request", "role": "Website User"},
            fields=["read", "write", "create", "delete"],
        )
        self.assertTrue(website_permissions)
        self.assertEqual(website_permissions[0].read, 1)
        self.assertEqual(website_permissions[0].write, 0)
        self.assertEqual(website_permissions[0].create, 0)
        self.assertEqual(website_permissions[0].delete, 0)

    def test_internal_notes_are_restricted_to_internal_staff(self):
        internal_notes = frappe.get_meta("Service Request").get_field("internal_notes")
        self.assertEqual(internal_notes.permlevel, 1)

        customer_level_permissions = frappe.get_all(
            "DocPerm",
            filters={
                "parent": "Service Request",
                "role": "EGID Customer",
                "permlevel": 1,
            },
            fields=["read", "write"],
        )
        self.assertFalse(customer_level_permissions)

        operations_permissions = frappe.get_all(
            "DocPerm",
            filters={
                "parent": "Service Request",
                "role": "EGID Operations",
                "permlevel": 1,
            },
            fields=["read", "write"],
        )
        self.assertTrue(operations_permissions)
        self.assertEqual(operations_permissions[0].read, 1)
        self.assertEqual(operations_permissions[0].write, 1)

    def test_after_migrate_backfills_existing_website_users(self):
        user_doc = frappe.get_doc("User", self.customer_one)
        user_doc.set(
            "roles",
            [row for row in user_doc.roles if row.role != "EGID Customer"],
        )
        user_doc.save(ignore_permissions=True)

        self.assertNotIn("EGID Customer", frappe.get_roles(self.customer_one))

        # Run the migration hook as the existing website user: the hook must
        # not rely on an interactive Administrator session to backfill roles.
        frappe.set_user(self.customer_one)
        after_migrate()

        self.assertIn("EGID Customer", frappe.get_roles(self.customer_one))

    def test_get_list_returns_only_the_current_customers_requests(self):
        frappe.set_user(self.customer_one)

        rows = frappe.get_list(
            "Service Request",
            fields=["name"],
            order_by="name asc",
        )

        self.assertEqual(
            {row.name for row in rows},
            {self.request_one.name},
        )

    def test_direct_document_read_is_denied_for_another_customer(self):
        own_doc = frappe.get_doc("Service Request", self.request_one.name)
        other_doc = frappe.get_doc("Service Request", self.request_two.name)

        self.assertTrue(own_doc.has_permission("read", user=self.customer_one))
        self.assertFalse(other_doc.has_permission("read", user=self.customer_one))
        self.assertFalse(own_doc.has_permission("write", user=self.customer_one))
        self.assertFalse(own_doc.has_permission("delete", user=self.customer_one))

    def test_create_api_binds_new_request_to_authenticated_customer(self):
        frappe.set_user(self.customer_one)

        result = create_service_request(
            subject="Request created through the customer API",
            request_type="Other",
            details="Synthetic integration-test details",
        )
        created = frappe.get_doc("Service Request", result["name"])

        self.assertEqual(created.owner, self.customer_one)
        self.assertEqual(created.status, "New")
        self.assertTrue(result["correlation_id"])

    def test_create_api_leaves_request_unlinked_without_active_membership(self):
        frappe.set_user(self.customer_one)
        result = create_service_request(
            subject="Unlinked customer request",
            request_type="Other",
        )
        created = frappe.get_doc("Service Request", result["name"])
        self.assertFalse(created.organization_ref)
        self.assertIsNone(result["organization_ref"])

    def test_create_api_auto_links_the_only_active_membership(self):
        organization = self._create_organization("Single Membership")
        self._add_membership(self.customer_one, organization.name)
        frappe.set_user(self.customer_one)

        result = create_service_request(
            subject="Automatically linked request",
            request_type="Other",
        )
        created = frappe.get_doc("Service Request", result["name"])
        self.assertEqual(created.organization_ref, organization.name)
        self.assertEqual(result["organization_ref"], organization.name)

    def test_create_api_requires_selection_for_multiple_active_memberships(self):
        first = self._create_organization("Multiple One")
        second = self._create_organization("Multiple Two")
        self._add_membership(self.customer_one, first.name)
        self._add_membership(self.customer_one, second.name)
        frappe.set_user(self.customer_one)

        with self.assertRaises(frappe.ValidationError):
            create_service_request(
                subject="Ambiguous organization request",
                request_type="Other",
            )

        result = create_service_request(
            subject="Selected organization request",
            request_type="Other",
            organization_ref=second.name,
        )
        created = frappe.get_doc("Service Request", result["name"])
        self.assertEqual(created.organization_ref, second.name)

    def test_create_api_rejects_organization_without_active_membership(self):
        own_organization = self._create_organization("Authorized")
        other_organization = self._create_organization("Unauthorized")
        self._add_membership(self.customer_one, own_organization.name)
        frappe.set_user(self.customer_one)

        with self.assertRaises(frappe.PermissionError):
            create_service_request(
                subject="Forged organization selection",
                request_type="Other",
                organization_ref=other_organization.name,
            )

    def test_customer_api_returns_only_the_current_customers_requests(self):
        frappe.set_user(self.customer_one)

        rows = get_my_service_requests(limit=30)

        self.assertEqual(
            {row.name for row in rows},
            {self.request_one.name},
        )

    def test_frappe_permission_check_denies_cross_customer_document_read(self):
        frappe.set_user(self.customer_one)

        own_doc = frappe.get_doc("Service Request", self.request_one.name)
        own_doc.check_permission("read")

        other_doc = frappe.get_doc("Service Request", self.request_two.name)
        with self.assertRaises(frappe.PermissionError):
            other_doc.check_permission("read")


    def test_create_api_denies_authenticated_user_without_customer_role(self):
        frappe.set_user(self.customer_one)
        with patch("frappe.get_roles", return_value=[]):
            with self.assertRaises(frappe.PermissionError):
                create_service_request(
                    subject="Unauthorized request",
                    request_type="Other",
                    details="Should not be accepted",
                )

    def test_create_api_denies_guest(self):
        frappe.set_user("Guest")
        with self.assertRaises(frappe.PermissionError):
            create_service_request(
                subject="Guest request",
                request_type="Other",
            )


    def test_organization_membership_scopes_organization_and_project_records(self):
        frappe.set_user("Administrator")
        org_one = frappe.get_doc({
            "doctype": "Organization",
            "organization_name": "EGID Integration Org One",
            "legal_name": "EGID Integration Org One Ltd.",
            "organization_type": "Company",
        }).insert(ignore_permissions=True)
        org_two = frappe.get_doc({
            "doctype": "Organization",
            "organization_name": "EGID Integration Org Two",
            "legal_name": "EGID Integration Org Two Ltd.",
            "organization_type": "Company",
        }).insert(ignore_permissions=True)

        project_one = frappe.get_doc({
            "doctype": "Industrial Project",
            "project_title": "Member-visible project",
            "client_name": "Synthetic client one",
            "industry": "Manufacturing",
            "city": "Test City",
            "organization": org_one.name,
        }).insert(ignore_permissions=True)
        project_two = frappe.get_doc({
            "doctype": "Industrial Project",
            "project_title": "Other organization project",
            "client_name": "Synthetic client two",
            "industry": "Manufacturing",
            "city": "Test City",
            "organization": org_two.name,
        }).insert(ignore_permissions=True)
        investor_two = frappe.get_doc({
            "doctype": "Investor Profile",
            "investor_name": "Synthetic investor two",
            "organization": org_two.name,
            "investor_type": "Company",
        }).insert(ignore_permissions=True)
        phase_two = frappe.get_doc({
            "doctype": "Project Phase",
            "phase_title": "Other organization phase",
            "project": project_two.name,
            "sequence": 1,
            "status": "Not Started",
            "progress_percent": 0,
            "responsible_party": "EGID",
        }).insert(ignore_permissions=True)
        task_two = frappe.get_doc({
            "doctype": "Project Task",
            "task_title": "Other organization task",
            "project": project_two.name,
            "status": "Open",
            "priority": "Normal",
            "responsible_party": "EGID",
        }).insert(ignore_permissions=True)
        frappe.get_doc({
            "doctype": "Organization Member",
            "user": self.customer_one,
            "organization": org_one.name,
            "is_active": 1,
        }).insert(ignore_permissions=True)

        frappe.set_user(self.customer_one)
        visible_orgs = frappe.get_list("Organization", pluck="name")
        visible_projects = frappe.get_list("Industrial Project", pluck="name")

        self.assertEqual(set(visible_orgs), {org_one.name})
        self.assertEqual(set(visible_projects), {project_one.name})

        # Re-fetch records after switching to the customer. The objects created
        # with insert(ignore_permissions=True) carry an ignore_permissions flag;
        # using those objects would bypass the permission hook and invalidate
        # this direct-document authorization test.
        protected_records = [
            ("Organization", org_two.name),
            ("Industrial Project", project_two.name),
            ("Investor Profile", investor_two.name),
            ("Project Phase", phase_two.name),
            ("Project Task", task_two.name),
        ]
        for doctype, name in protected_records:
            fresh_doc = frappe.get_doc(doctype, name)
            self.assertFalse(
                fresh_doc.has_permission("read", user=self.customer_one),
                f"{self.customer_one} unexpectedly has direct read permission for {doctype} {name}",
            )
            with self.assertRaises(frappe.PermissionError):
                get_document(doctype, name)

        self.assertTrue(
            frappe.get_doc("Industrial Project", project_one.name).has_permission(
                "read", user=self.customer_one
            )
        )

    def test_whitelisted_api_methods_follow_read_write_semantics(self):
        from egid_core.api import get_public_catalogue

        allowed = frappe.allowed_http_methods_for_whitelisted_func
        self.assertEqual(set(allowed[create_service_request]), {"POST"})
        self.assertIn("GET", set(allowed[get_my_service_requests]))
        self.assertFalse(set(allowed[get_my_service_requests]) - {"GET", "QUERY"})
        self.assertIn("GET", set(allowed[get_public_catalogue]))
        self.assertFalse(set(allowed[get_public_catalogue]) - {"GET", "QUERY"})


    def test_customer_rate_limit_ttl_is_atomic_and_repairs_missing_expiry(self):
        import hashlib

        cache = frappe.cache()
        user_key = hashlib.sha256(self.customer_one.encode("utf-8")).hexdigest()
        cache_key = cache.make_key(f"egid:service-request:create:{user_key}")

        try:
            cache.delete(cache_key)

            # First hit creates the counter and its fixed-window expiry in
            # the same Redis-side script.
            _enforce_customer_service_request_rate_limit(self.customer_one)
            self.assertGreater(cache.ttl(cache_key), 0)

            # A legacy/interrupted counter without TTL is repaired atomically
            # on the next hit rather than remaining permanent.
            cache.persist(cache_key)
            self.assertEqual(cache.ttl(cache_key), -1)
            _enforce_customer_service_request_rate_limit(self.customer_one)
            self.assertGreater(cache.ttl(cache_key), 0)

            # The raw key must be transformed through Frappe's site prefix.
            self.assertIn(frappe.conf.db_name.encode(), cache_key)
            self.assertGreaterEqual(
                cache.ttl(cache_key),
                SERVICE_REQUEST_RATE_WINDOW_SECONDS - 5,
            )
        finally:
            cache.delete(cache_key)

    def test_create_api_rate_limits_authenticated_customers_independently(self):
        # Guests must be rejected before touching a quota. Authenticated
        # customers sharing one IP receive independent per-user quotas.
        suffix = int(frappe.generate_hash(length=8), 16)
        request_ip = f"198.18.{(suffix >> 8) & 255}.{suffix & 255}"
        original_user = frappe.session.user
        original_context = {
            "request": getattr(frappe.local, "request", None),
            "request_ip": getattr(frappe.local, "request_ip", None),
            "form_dict": getattr(frappe.local, "form_dict", None),
        }

        try:
            frappe.local.request = frappe._dict(method="POST")
            frappe.local.request_ip = request_ip
            frappe.local.form_dict = frappe._dict(
                cmd="egid_core.api.create_service_request"
            )

            frappe.set_user("Guest")
            for _ in range(10):
                with self.assertRaises(frappe.PermissionError):
                    create_service_request(
                        subject="Guest must not consume customer quota",
                        request_type="Other",
                    )

            frappe.set_user(self.customer_one)
            for index in range(10):
                create_service_request(
                    subject=f"Customer one rate-limit probe {index}",
                    request_type="Other",
                )

            with self.assertRaises(frappe.RateLimitExceededError):
                create_service_request(
                    subject="Customer one exceeds own quota",
                    request_type="Other",
                )

            # A second authenticated customer behind the same IP receives
            # its own complete quota, independent of customer one's counter.
            frappe.set_user(self.customer_two)
            for index in range(10):
                create_service_request(
                    subject=f"Customer two rate-limit probe {index}",
                    request_type="Other",
                )

            with self.assertRaises(frappe.RateLimitExceededError):
                create_service_request(
                    subject="Customer two exceeds own quota",
                    request_type="Other",
                )
        finally:
            frappe.set_user(original_user)
            for key, value in original_context.items():
                if value is None:
                    try:
                        delattr(frappe.local, key)
                    except AttributeError:
                        pass
                else:
                    setattr(frappe.local, key, value)


    def _create_booking_staff(self, role):
        suffix = frappe.generate_hash(length=8)
        email = f"egid-{role.lower().replace(' ', '-')}-{suffix}@example.invalid"
        user = frappe.get_doc({
            "doctype": "User",
            "email": email,
            "first_name": "EGID Booking Staff",
            "enabled": 1,
            "user_type": "System User",
            "send_welcome_email": 0,
        }).insert(ignore_permissions=True)
        user.add_roles(role)
        return email

    def _create_booking(self, owner):
        from frappe.utils import now_datetime

        frappe.set_user(owner)
        return create_consultation_booking(
            starts_at=now_datetime() + timedelta(days=1),
            idempotency_key=frappe.generate_hash(length=32),
        )

    def test_consultation_booking_is_bound_to_authenticated_customer_and_scoped(self):
        first = self._create_booking(self.customer_one)
        second = self._create_booking(self.customer_two)
        self.assertNotEqual(first["name"], second["name"])

        frappe.set_user(self.customer_one)
        rows = get_my_consultation_bookings()
        self.assertEqual({row.name for row in rows}, {first["name"]})
        own = frappe.get_doc("Consultation Booking", first["name"])
        other = frappe.get_doc("Consultation Booking", second["name"])
        self.assertTrue(own.has_permission("read", user=self.customer_one))
        self.assertFalse(other.has_permission("read", user=self.customer_one))
        with self.assertRaises(frappe.PermissionError):
            get_document("Consultation Booking", second["name"])

    def test_consultation_booking_idempotency_returns_original_booking_on_retry(self):
        from frappe.utils import now_datetime

        frappe.set_user(self.customer_one)
        starts = now_datetime() + timedelta(days=2)
        key = "egid-test-idempotency-key-0001"
        first = create_consultation_booking(starts_at=starts, idempotency_key=key)
        retry = create_consultation_booking(starts_at=starts, idempotency_key=key)
        self.assertEqual(first["name"], retry["name"])
        self.assertEqual(
            frappe.db.count("Consultation Booking", {"idempotency_key_hash": frappe.db.get_value(
                "Consultation Booking", first["name"], "idempotency_key_hash"
            )}),
            1,
        )
        with self.assertRaises(frappe.ValidationError):
            create_consultation_booking(
                starts_at=starts + timedelta(hours=1),
                idempotency_key=key,
            )

    def test_consultation_booking_requires_a_future_start_time(self):
        from frappe.utils import now_datetime

        frappe.set_user(self.customer_one)
        with self.assertRaises(frappe.ValidationError):
            create_consultation_booking(
                starts_at=now_datetime() - timedelta(minutes=1),
                idempotency_key="egid-test-future-date-key-0001",
            )

    def test_customer_cannot_set_session_amount_or_review_payment(self):
        booking = self._create_booking(self.customer_one)
        frappe.set_user(self.customer_one)
        with self.assertRaises(frappe.PermissionError):
            set_consultation_booking_amount(booking=booking["name"], amount=500, currency="EGP")
        with self.assertRaises(frappe.PermissionError):
            review_payment_reference(payment_reference="missing", status="Verified")

    def test_payment_reference_requires_server_set_booking_amount(self):
        booking = self._create_booking(self.customer_one)
        frappe.set_user(self.customer_one)
        with self.assertRaises(frappe.ValidationError):
            submit_payment_reference(booking=booking["name"], reference_text="BANK-REF-001")

    def test_payment_reference_copies_server_amount_and_blocks_duplicate_active_submission(self):
        booking = self._create_booking(self.customer_one)
        operations = self._create_booking_staff("EGID Operations")
        frappe.set_user(operations)
        set_consultation_booking_amount(booking=booking["name"], amount=725, currency="EGP")

        frappe.set_user(self.customer_one)
        payment = submit_payment_reference(booking=booking["name"], reference_text="BANK-REF-725")
        self.assertEqual(payment["amount"], 725)
        self.assertEqual(payment["currency"], "EGP")
        self.assertEqual(payment["status"], "Submitted")
        from egid_core.api import _payment_reference_fingerprint
        self.assertEqual(
            frappe.db.get_value("Payment Reference", payment["name"], "reference_fingerprint"),
            _payment_reference_fingerprint(booking["name"], "BANK-REF-725"),
        )
        self.assertEqual({row.name for row in get_my_payment_references()}, {payment["name"]})

        with self.assertRaises(frappe.ValidationError):
            submit_payment_reference(booking=booking["name"], reference_text="BANK-REF-726")

    def test_rejected_payment_reference_cannot_be_reused_but_new_reference_is_allowed(self):
        booking = self._create_booking(self.customer_one)
        operations = self._create_booking_staff("EGID Operations")
        frappe.set_user(operations)
        set_consultation_booking_amount(booking=booking["name"], amount=725, currency="EGP")

        frappe.set_user(self.customer_one)
        rejected_reference = "BANK-REJECTED-REF-725"
        first = submit_payment_reference(
            booking=booking["name"],
            reference_text=rejected_reference,
        )
        frappe.set_user(operations)
        review_payment_reference(
            payment_reference=first["name"],
            status="Rejected",
            review_notes="Synthetic rejection for regression test",
        )

        frappe.set_user(self.customer_one)
        with self.assertRaises(frappe.ValidationError):
            submit_payment_reference(
                booking=booking["name"],
                reference_text="  bank-rejected-ref-725  ",
            )
        second = submit_payment_reference(
            booking=booking["name"],
            reference_text="BANK-NEW-REF-726",
        )
        self.assertNotEqual(first["name"], second["name"])
        self.assertEqual(
            frappe.db.get_value("Payment Reference", first["name"], "status"),
            "Rejected",
        )

    def test_payment_reference_is_owner_scoped(self):
        booking_one = self._create_booking(self.customer_one)
        booking_two = self._create_booking(self.customer_two)
        operations = self._create_booking_staff("EGID Operations")
        frappe.set_user(operations)
        set_consultation_booking_amount(booking=booking_one["name"], amount=400, currency="EGP")
        set_consultation_booking_amount(booking=booking_two["name"], amount=500, currency="EGP")

        frappe.set_user(self.customer_one)
        payment_one = submit_payment_reference(booking=booking_one["name"], reference_text="OWNER-ONE-REF")
        frappe.set_user(self.customer_two)
        payment_two = submit_payment_reference(booking=booking_two["name"], reference_text="OWNER-TWO-REF")
        self.assertNotEqual(payment_one["name"], payment_two["name"])

        frappe.set_user(self.customer_one)
        visible = get_my_payment_references()
        self.assertEqual({row.name for row in visible}, {payment_one["name"]})
        own = frappe.get_doc("Payment Reference", payment_one["name"])
        other = frappe.get_doc("Payment Reference", payment_two["name"])
        self.assertTrue(own.has_permission("read", user=self.customer_one))
        self.assertFalse(other.has_permission("read", user=self.customer_one))
        with self.assertRaises(frappe.PermissionError):
            get_document("Payment Reference", payment_two["name"])

    def test_finance_verification_does_not_confirm_booking_and_operations_confirms_separately(self):
        booking = self._create_booking(self.customer_one)
        operations = self._create_booking_staff("EGID Operations")
        finance = self._create_booking_staff("EGID Finance")

        frappe.set_user(operations)
        set_consultation_booking_amount(booking=booking["name"], amount=950, currency="EGP")
        frappe.set_user(self.customer_one)
        payment = submit_payment_reference(booking=booking["name"], reference_text="FINANCE-VERIFY-950")

        frappe.set_user(finance)
        reviewed = review_payment_reference(payment_reference=payment["name"], status="Verified", review_notes="Synthetic verification")
        self.assertEqual(reviewed["status"], "Verified")
        still_pending = frappe.get_doc("Consultation Booking", booking["name"])
        self.assertEqual(still_pending.booking_status, "Requested")
        self.assertEqual(still_pending.payment_status, "Awaiting Transfer")
        with self.assertRaises(frappe.PermissionError):
            confirm_consultation_booking(booking=booking["name"])

        frappe.set_user(operations)
        confirmed = confirm_consultation_booking(booking=booking["name"])
        self.assertEqual(confirmed["booking_status"], "Confirmed")
        self.assertEqual(confirmed["payment_status"], "Verified")

    def test_unverified_payment_cannot_confirm_booking(self):
        booking = self._create_booking(self.customer_one)
        operations = self._create_booking_staff("EGID Operations")
        frappe.set_user(operations)
        set_consultation_booking_amount(booking=booking["name"], amount=300, currency="EGP")
        with self.assertRaises(frappe.ValidationError):
            confirm_consultation_booking(booking=booking["name"])

    def test_booking_and_payment_api_methods_are_restricted_to_expected_http_verbs(self):
        from egid_core.api import (
            create_consultation_booking as create_booking_api,
            get_my_consultation_bookings as get_bookings_api,
            get_my_payment_references as get_payments_api,
            submit_payment_reference as submit_payment_api,
            review_payment_reference as review_payment_api,
            confirm_consultation_booking as confirm_booking_api,
        )
        allowed = frappe.allowed_http_methods_for_whitelisted_func
        self.assertEqual(set(allowed[create_booking_api]), {"POST"})
        self.assertIn("GET", set(allowed[get_bookings_api]))
        self.assertIn("GET", set(allowed[get_payments_api]))
        self.assertEqual(set(allowed[submit_payment_api]), {"POST"})
        self.assertEqual(set(allowed[review_payment_api]), {"POST"})
        self.assertEqual(set(allowed[confirm_booking_api]), {"POST"})


    def test_booking_controller_blocks_direct_confirmation_without_verified_payment(self):
        booking = self._create_booking(self.customer_one)
        frappe.set_user("Administrator")
        doc = frappe.get_doc("Consultation Booking", booking["name"])
        doc.booking_status = "Confirmed"
        doc.payment_status = "Verified"
        with self.assertRaises(frappe.ValidationError):
            doc.save(ignore_permissions=True)

    def test_booking_controller_blocks_verified_payment_status_before_confirmation(self):
        booking = self._create_booking(self.customer_one)
        frappe.set_user("Administrator")
        doc = frappe.get_doc("Consultation Booking", booking["name"])
        doc.payment_status = "Verified"
        with self.assertRaises(frappe.ValidationError):
            doc.save(ignore_permissions=True)

    def test_payment_reference_controller_blocks_duplicate_active_records(self):
        booking = self._create_booking(self.customer_one)
        operations = self._create_booking_staff("EGID Operations")
        frappe.set_user(operations)
        set_consultation_booking_amount(booking=booking["name"], amount=650, currency="EGP")
        frappe.set_user(self.customer_one)
        first = submit_payment_reference(booking=booking["name"], reference_text="DUPLICATE-REF-650")
        frappe.set_user("Administrator")
        duplicate = frappe.get_doc({
            "doctype": "Payment Reference",
            "booking": booking["name"],
            "payer_user": self.customer_one,
            "amount": 650,
            "currency": "EGP",
            "payment_method": "Bank Transfer",
            "reference_text": "DUPLICATE-REF-650-SECOND",
            "status": "Submitted",
        })
        with self.assertRaises(frappe.ValidationError):
            duplicate.insert(ignore_permissions=True)
        self.assertTrue(frappe.db.exists("Payment Reference", first["name"]))
