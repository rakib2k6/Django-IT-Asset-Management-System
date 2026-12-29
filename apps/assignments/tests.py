from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.activity_logs.models import AuditLog
from apps.assets.models import Asset, AssetCategory
from apps.employees.models import Employee
from apps.maintenance.models import MaintenanceRecord
from apps.warranty_repairs.models import RepairRequest

from .models import Assignment

User = get_user_model()


class AssignmentBugFixTests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="assign_admin",
            email="assign_admin@example.com",
            first_name="Assign",
            last_name="Admin",
            password="pass",
        )
        self.active_employee = Employee.objects.create(
            employee_id="EMP-910",
            first_name="Sadia",
            last_name="Akter",
            email="sadia910@example.com",
            department="HR",
            status="active",
        )
        self.inactive_employee = Employee.objects.create(
            employee_id="EMP-911",
            first_name="Kamal",
            last_name="Hossain",
            email="kamal911@example.com",
            department="Sales",
            status="inactive",
        )
        self.category = AssetCategory.objects.create(name="Laptops")
        self.asset1 = Asset.objects.create(
            asset_tag="LAP-910",
            name="ThinkPad T14",
            category=self.category,
            status="available",
        )
        self.asset2 = Asset.objects.create(
            asset_tag="LAP-911",
            name="EliteBook 840",
            category=self.category,
            status="available",
        )

    def test_invalid_assigned_date_filter_does_not_crash(self):
        self.client.force_login(self.superuser)
        resp = self.client.get(
            reverse("assignment_list"),
            {"assigned_date": "not-a-date"},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Invalid Assigned Date filter ignored")

    def test_cannot_assign_asset_to_inactive_employee(self):
        self.client.force_login(self.superuser)
        resp = self.client.post(
            reverse("assignment_create"),
            {
                "employee": self.inactive_employee.pk,
                "asset": self.asset1.pk,
                "assigned_date": date.today().isoformat(),
                "notes": "Should reject inactive employee",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Assignment.objects.exists())
        self.asset1.refresh_from_db()
        self.assertEqual(self.asset1.status, "available")

    def test_editing_returned_assignment_does_not_corrupt_asset_status(self):
        assignment = Assignment.objects.create(
            employee=self.active_employee,
            asset=self.asset1,
            assigned_date=date(2026, 1, 5),
            return_date=date(2026, 1, 10),
            notes="Original note",
        )
        self.client.force_login(self.superuser)
        resp = self.client.post(
            reverse("assignment_update", args=[assignment.pk]),
            {
                "employee": self.active_employee.pk,
                "asset": self.asset1.pk,
                "assigned_date": "2026-01-05",
                "notes": "Updated historical note",
            },
        )
        self.assertRedirects(resp, reverse("assignment_list"))
        assignment.refresh_from_db()
        self.asset1.refresh_from_db()
        self.assertEqual(assignment.notes, "Updated historical note")
        self.assertEqual(assignment.return_date, date(2026, 1, 10))
        self.assertEqual(self.asset1.status, "available")

        # Swapping asset on returned assignment must be rejected
        swap_resp = self.client.post(
            reverse("assignment_update", args=[assignment.pk]),
            {
                "employee": self.active_employee.pk,
                "asset": self.asset2.pk,
                "assigned_date": "2026-01-05",
                "notes": "Swap asset",
            },
        )
        self.assertEqual(swap_resp.status_code, 200)
        assignment.refresh_from_db()
        self.assertEqual(assignment.asset, self.asset1)

    def test_active_assignment_update_blocks_open_maintenance_asset(self):
        assignment = Assignment.objects.create(
            employee=self.active_employee,
            asset=self.asset1,
            assigned_date=date.today(),
            notes="Active laptop",
        )
        self.asset1.status = "assigned"
        self.asset1.save()

        MaintenanceRecord.objects.create(
            asset=self.asset2,
            issue_title="Reported issue",
            description="Pending check",
            status="reported",
            reported_date=date.today(),
            created_by=self.superuser,
        )

        self.client.force_login(self.superuser)
        resp = self.client.post(
            reverse("assignment_update", args=[assignment.pk]),
            {
                "employee": self.active_employee.pk,
                "asset": self.asset2.pk,
                "assigned_date": date.today().isoformat(),
                "notes": "Try swap",
            },
        )
        self.assertEqual(resp.status_code, 200)
        assignment.refresh_from_db()
        self.asset1.refresh_from_db()
        self.assertEqual(assignment.asset, self.asset1)
        self.assertEqual(self.asset1.status, "assigned")


class AssignmentPhase1HardeningTests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="phase1_admin",
            email="phase1_admin@example.com",
            first_name="Phase1",
            last_name="Admin",
            password="pass",
        )
        self.emp1 = Employee.objects.create(
            employee_id="EMP-P1-01",
            first_name="Tariq",
            last_name="Mahmud",
            email="tariq.p1@example.com",
            department="IT",
            status="active",
        )
        self.emp2 = Employee.objects.create(
            employee_id="EMP-P1-02",
            first_name="Nabila",
            last_name="Islam",
            email="nabila.p1@example.com",
            department="Finance",
            status="active",
        )
        self.inactive_emp = Employee.objects.create(
            employee_id="EMP-P1-03",
            first_name="Former",
            last_name="Staff",
            email="former.p1@example.com",
            department="Ops",
            status="inactive",
        )
        self.category = AssetCategory.objects.create(name="Laptop", tag_prefix="LAP")
        self.avail_asset = Asset.objects.create(
            asset_tag="LAP-P1-01",
            name="Dell Latitude 5440",
            category=self.category,
            status="available",
        )
        self.avail_asset2 = Asset.objects.create(
            asset_tag="LAP-P1-02",
            name="HP ProBook 450",
            category=self.category,
            status="available",
        )
        self.assigned_asset = Asset.objects.create(
            asset_tag="LAP-P1-03",
            name="Busy ThinkPad",
            category=self.category,
            status="assigned",
        )
        Assignment.objects.create(
            employee=self.emp1,
            asset=self.assigned_asset,
            assigned_date=date.today() - timedelta(days=2),
        )
        self.maint_asset = Asset.objects.create(
            asset_tag="LAP-P1-04",
            name="Repairing Dell",
            category=self.category,
            status="maintenance",
        )
        self.retired_asset = Asset.objects.create(
            asset_tag="LAP-P1-05",
            name="Old Retired Laptop",
            category=self.category,
            status="retired",
        )

    def test_create_form_dropdown_shows_only_eligible_available_assets(self):
        self.client.force_login(self.superuser)
        resp = self.client.get(reverse("assignment_create"))
        self.assertEqual(resp.status_code, 200)
        dropdown_ids = {asset.pk for asset in resp.context["eligible_assets"]}
        self.assertIn(self.avail_asset.pk, dropdown_ids)
        self.assertIn(self.avail_asset2.pk, dropdown_ids)
        self.assertNotIn(self.assigned_asset.pk, dropdown_ids)
        self.assertNotIn(self.maint_asset.pk, dropdown_ids)
        self.assertNotIn(self.retired_asset.pk, dropdown_ids)

        # Open RepairRequest on an available asset also hides and blocks it
        RepairRequest.objects.create(
            asset=self.avail_asset2,
            repair_type=RepairRequest.TYPE_INTERNAL,
            status=RepairRequest.STATUS_REQUESTED,
            problem_description="Screen flicker",
            created_by=self.superuser,
        )
        resp_after_repair = self.client.get(reverse("assignment_create"))
        dropdown_ids2 = {asset.pk for asset in resp_after_repair.context["eligible_assets"]}
        self.assertNotIn(self.avail_asset2.pk, dropdown_ids2)

        for bad_asset in (self.assigned_asset, self.maint_asset, self.retired_asset, self.avail_asset2):
            post_resp = self.client.post(
                reverse("assignment_create"),
                {
                    "employee": self.emp2.pk,
                    "asset": bad_asset.pk,
                    "assigned_date": date.today().isoformat(),
                },
            )
            self.assertEqual(post_resp.status_code, 200)
            self.assertFalse(
                Assignment.objects.filter(employee=self.emp2, asset=bad_asset).exists()
            )

    def test_returned_assignment_locks_employee_and_assigned_date_history(self):
        hist = Assignment.objects.create(
            employee=self.emp1,
            asset=self.avail_asset,
            assigned_date=date(2026, 12, 1),
            return_date=date(2026, 12, 5),
            notes="Initial",
        )
        self.client.force_login(self.superuser)

        # Attempt to rewrite employee on returned history -> rejected
        bad_emp = self.client.post(
            reverse("assignment_update", args=[hist.pk]),
            {
                "employee": self.emp2.pk,
                "asset": self.avail_asset.pk,
                "assigned_date": "2026-12-01",
                "notes": "Tampered",
            },
        )
        self.assertEqual(bad_emp.status_code, 200)
        hist.refresh_from_db()
        self.assertEqual(hist.employee, self.emp1)

        # Attempt to rewrite assigned_date on returned history -> rejected
        bad_date = self.client.post(
            reverse("assignment_update", args=[hist.pk]),
            {
                "employee": self.emp1.pk,
                "asset": self.avail_asset.pk,
                "assigned_date": "2026-12-02",
                "notes": "Tampered date",
            },
        )
        self.assertEqual(bad_date.status_code, 200)
        hist.refresh_from_db()
        self.assertEqual(hist.assigned_date, date(2026, 12, 1))

    def test_active_assignment_update_rejects_inactive_employee(self):
        active = Assignment.objects.create(
            employee=self.emp1,
            asset=self.avail_asset,
            assigned_date=date.today(),
        )
        self.avail_asset.status = "assigned"
        self.avail_asset.save(update_fields=["status"])

        self.client.force_login(self.superuser)
        resp = self.client.post(
            reverse("assignment_update", args=[active.pk]),
            {
                "employee": self.inactive_emp.pk,
                "asset": self.avail_asset.pk,
                "assigned_date": date.today().isoformat(),
            },
        )
        self.assertEqual(resp.status_code, 200)
        active.refresh_from_db()
        self.assertEqual(active.employee, self.emp1)

    def test_model_clean_rejects_conflicting_states_and_bad_dates(self):
        bad_dates = Assignment(
            employee=self.emp1,
            asset=self.avail_asset,
            assigned_date=date(2026, 12, 10),
            return_date=date(2026, 12, 5),
        )
        with self.assertRaises(ValidationError) as ctx1:
            bad_dates.full_clean()
        self.assertIn("return_date", ctx1.exception.message_dict)

        dup_active = Assignment(
            employee=self.emp2,
            asset=self.assigned_asset,
            assigned_date=date.today(),
        )
        with self.assertRaises(ValidationError) as ctx2:
            dup_active.full_clean()
        self.assertIn("asset", ctx2.exception.message_dict)

        retired_assign = Assignment(
            employee=self.emp1,
            asset=self.retired_asset,
            assigned_date=date.today(),
        )
        with self.assertRaises(ValidationError) as ctx3:
            retired_assign.full_clean()
        self.assertIn("asset", ctx3.exception.message_dict)

    def test_create_return_and_reassign_preserves_history_and_logs(self):
        self.client.force_login(self.superuser)
        # Assign available asset to emp1
        self.client.post(
            reverse("assignment_create"),
            {
                "employee": self.emp1.pk,
                "asset": self.avail_asset.pk,
                "assigned_date": date.today().isoformat(),
                "notes": "First custody",
            },
        )
        a1 = Assignment.objects.get(employee=self.emp1, asset=self.avail_asset)
        self.avail_asset.refresh_from_db()
        self.assertEqual(self.avail_asset.status, "assigned")

        # Return asset -> Available
        self.client.post(reverse("assignment_return", args=[a1.pk]))
        a1.refresh_from_db()
        self.avail_asset.refresh_from_db()
        self.assertIsNotNone(a1.return_date)
        self.assertEqual(self.avail_asset.status, "available")

        # Reassign to emp2 -> previous history preserved, new active row created
        self.client.post(
            reverse("assignment_create"),
            {
                "employee": self.emp2.pk,
                "asset": self.avail_asset.pk,
                "assigned_date": date.today().isoformat(),
                "notes": "Second custody",
            },
        )
        self.assertEqual(Assignment.objects.filter(asset=self.avail_asset).count(), 2)
        a1.refresh_from_db()
        self.assertIsNotNone(a1.return_date)
        self.assertEqual(a1.employee, self.emp1)
        self.assertTrue(
            Assignment.objects.filter(
                asset=self.avail_asset, employee=self.emp2, return_date__isnull=True
            ).exists()
        )
        self.assertEqual(
            AuditLog.objects.filter(module="Assignment", action=AuditLog.ACTION_CREATE).count(),
            2,
        )
        self.assertEqual(
            AuditLog.objects.filter(module="Assignment", action=AuditLog.ACTION_RETURN).count(),
            1,
        )


class AssignmentPhase2AccountabilityTests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="p2_admin",
            email="p2_admin@example.com",
            first_name="Phase2",
            last_name="Admin",
            password="pass",
        )
        self.operator = User.objects.create_user(
            username="p2_operator",
            email="p2_operator@example.com",
            first_name="Ops",
            last_name="Staff",
            password="pass",
        )
        from django.contrib.auth.models import Permission

        for app_label, codename in (
            ("assignments", "view_assignment"),
            ("assignments", "add_assignment"),
            ("assignments", "change_assignment"),
            ("maintenance", "view_maintenancerecord"),
            ("maintenance", "add_maintenancerecord"),
            ("maintenance", "change_maintenancerecord"),
            ("warranty_repairs", "view_repairrequest"),
            ("warranty_repairs", "add_repairrequest"),
        ):
            self.operator.user_permissions.add(
                Permission.objects.get(content_type__app_label=app_label, codename=codename)
            )

        self.emp1 = Employee.objects.create(
            employee_id="EMP-P2-01",
            first_name="Amina",
            last_name="Begum",
            email="amina.p2@example.com",
            department="Finance",
            status="active",
        )
        self.category = AssetCategory.objects.create(name="Laptop", tag_prefix="LAP")
        self.asset1 = Asset.objects.create(
            asset_tag="LAP-P2-01",
            name="ThinkPad X1",
            category=self.category,
            status="available",
        )
        self.asset2 = Asset.objects.create(
            asset_tag="LAP-P2-02",
            name="Latitude 5450",
            category=self.category,
            status="available",
        )
        self.asset3 = Asset.objects.create(
            asset_tag="LAP-P2-03",
            name="ProBook 450",
            category=self.category,
            status="available",
        )

    def test_unique_assignment_number_expected_date_and_assigned_by(self):
        self.client.force_login(self.operator)
        today = date.today()

        # Expected return date earlier than assigned date rejected
        bad_resp = self.client.post(
            reverse("assignment_create"),
            {
                "employee": self.emp1.pk,
                "asset": self.asset1.pk,
                "assigned_date": today.isoformat(),
                "expected_return_date": (today - timedelta(days=1)).isoformat(),
                "assign_condition": Assignment.CONDITION_GOOD,
            },
        )
        self.assertEqual(bad_resp.status_code, 200)
        self.assertFormError(
            bad_resp.context["form"],
            "expected_return_date",
            "Expected return date cannot be earlier than assigned date.",
        )

        # Create two assignments -> unique ASN numbers & assigned_by tracked
        self.client.post(
            reverse("assignment_create"),
            {
                "employee": self.emp1.pk,
                "asset": self.asset1.pk,
                "assigned_date": today.isoformat(),
                "expected_return_date": (today + timedelta(days=14)).isoformat(),
                "assign_condition": Assignment.CONDITION_FAIR,
                "notes": "Handover bag included",
            },
        )
        self.client.post(
            reverse("assignment_create"),
            {
                "employee": self.emp1.pk,
                "asset": self.asset2.pk,
                "assigned_date": today.isoformat(),
                "assign_condition": Assignment.CONDITION_GOOD,
            },
        )
        a1 = Assignment.objects.get(asset=self.asset1)
        a2 = Assignment.objects.get(asset=self.asset2)
        self.assertRegex(a1.assignment_number, r"^ASN-\d{4}-\d{4}$")
        self.assertRegex(a2.assignment_number, r"^ASN-\d{4}-\d{4}$")
        self.assertNotEqual(a1.assignment_number, a2.assignment_number)
        self.assertEqual(a1.assigned_by, self.operator)
        self.assertEqual(a1.assign_condition, Assignment.CONDITION_FAIR)
        self.assertEqual(a1.expected_return_date, today + timedelta(days=14))

        # Detail view displays all accountability fields
        detail = self.client.get(reverse("assignment_detail", args=[a1.pk]))
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, a1.assignment_number)
        self.assertContains(detail, self.operator.username)
        self.assertContains(detail, "Fair / Normal Wear")
        self.assertContains(detail, "Handover bag included")

    def test_backfill_function_populates_missing_assignment_numbers_safely(self):
        from importlib import import_module

        mig = import_module(
            "apps.assignments.migrations.0003_alter_assignment_options_assignment_assign_condition_and_more"
        )
        a1 = Assignment.objects.create(
            employee=self.emp1,
            asset=self.asset1,
            assigned_date=date(2025, 11, 20),
        )
        Assignment.objects.filter(pk=a1.pk).update(assignment_number="")

        class FakeApps:
            @staticmethod
            def get_model(app_label, model_name):
                return Assignment

        mig.backfill_assignment_numbers(FakeApps, None)
        a1.refresh_from_db()
        self.assertEqual(a1.assignment_number, f"ASN-2025-{a1.pk:04d}")

    def test_good_and_fair_returns_track_user_reject_bad_date_and_duplicates(self):
        from apps.assignments.services import return_assignment_atomic

        self.client.force_login(self.operator)
        assigned_day = date.today() - timedelta(days=5)
        a1 = Assignment.objects.create(
            employee=self.emp1,
            asset=self.asset1,
            assigned_date=assigned_day,
            assigned_by=self.superuser,
        )
        self.asset1.status = "assigned"
        self.asset1.save(update_fields=["status"])

        # Return date earlier than assigned date rejected
        bad_ret = self.client.post(
            reverse("assignment_return", args=[a1.pk]),
            {
                "return_date": (assigned_day - timedelta(days=1)).isoformat(),
                "return_condition": Assignment.CONDITION_GOOD,
            },
        )
        self.assertEqual(bad_ret.status_code, 200)
        a1.refresh_from_db()
        self.assertIsNone(a1.return_date)

        # Fair return -> Available & returned_by + return_notes saved & logged
        ok_ret = self.client.post(
            reverse("assignment_return", args=[a1.pk]),
            {
                "return_date": date.today().isoformat(),
                "return_condition": Assignment.CONDITION_FAIR,
                "return_notes": "Minor lid scratches",
            },
        )
        self.assertRedirects(ok_ret, reverse("assignment_list"))
        a1.refresh_from_db()
        self.asset1.refresh_from_db()
        self.assertEqual(a1.return_condition, Assignment.CONDITION_FAIR)
        self.assertEqual(a1.returned_by, self.operator)
        self.assertEqual(a1.return_notes, "Minor lid scratches")
        self.assertEqual(self.asset1.status, "available")

        # Duplicate / concurrent return rejected cleanly
        dup_post = self.client.post(
            reverse("assignment_return", args=[a1.pk]),
            {
                "return_date": date.today().isoformat(),
                "return_condition": Assignment.CONDITION_GOOD,
            },
            follow=True,
        )
        self.assertContains(dup_post, "already been returned")
        _, was_ret2, _ = return_assignment_atomic(a1.pk, user=self.superuser)
        self.assertFalse(was_ret2)
        self.assertEqual(
            AuditLog.objects.filter(module="Assignment", action=AuditLog.ACTION_RETURN).count(),
            1,
        )

        # Good return on asset2 -> Available + detail shows return accountability
        a2 = Assignment.objects.create(
            employee=self.emp1,
            asset=self.asset2,
            assigned_date=assigned_day,
        )
        self.asset2.status = "assigned"
        self.asset2.save(update_fields=["status"])
        self.client.post(
            reverse("assignment_return", args=[a2.pk]),
            {
                "return_date": date.today().isoformat(),
                "return_condition": Assignment.CONDITION_GOOD,
                "return_notes": "Clean condition",
            },
        )
        self.asset2.refresh_from_db()
        self.assertEqual(self.asset2.status, "available")
        detail = self.client.get(reverse("assignment_detail", args=[a2.pk]))
        self.assertContains(detail, "Clean condition")
        self.assertContains(detail, self.operator.username)

    def test_damaged_return_never_makes_available_and_integrates_maintenance_and_repair(self):
        self.client.force_login(self.operator)
        assigned_day = date.today() - timedelta(days=3)

        # 1. Damaged return with status_only -> sets Asset status to Maintenance (NOT Available)
        a1 = Assignment.objects.create(
            employee=self.emp1,
            asset=self.asset1,
            assigned_date=assigned_day,
        )
        self.asset1.status = "assigned"
        self.asset1.save(update_fields=["status"])

        r1 = self.client.post(
            reverse("assignment_return", args=[a1.pk]),
            {
                "return_date": date.today().isoformat(),
                "return_condition": Assignment.CONDITION_DAMAGED,
                "damaged_followup": "status_only",
                "return_notes": "Cracked hinge",
            },
        )
        self.assertRedirects(r1, reverse("assignment_list"))
        a1.refresh_from_db()
        self.asset1.refresh_from_db()
        self.assertEqual(a1.return_condition, Assignment.CONDITION_DAMAGED)
        self.assertEqual(a1.returned_by, self.operator)
        self.assertEqual(self.asset1.status, "maintenance")

        # User with add_repairrequest can open a RepairRequest on that damaged-returned asset without deadlock
        rep_post = self.client.post(
            reverse("warranty_repairs:repair_create"),
            {
                "asset": self.asset1.pk,
                "employee": self.emp1.pk,
                "repair_type": RepairRequest.TYPE_INTERNAL,
                "status": RepairRequest.STATUS_REQUESTED,
                "reported_date": date.today().isoformat(),
                "problem_description": "Replace damaged hinge",
            },
        )
        rep = RepairRequest.objects.get(asset=self.asset1)
        self.assertRedirects(rep_post, reverse("warranty_repairs:repair_detail", args=[rep.pk]))
        self.assertEqual(rep.status, RepairRequest.STATUS_REQUESTED)
        self.asset1.refresh_from_db()
        self.assertEqual(self.asset1.status, "maintenance")

        # Operator without change_repairrequest cannot advance repair status
        self.client.post(
            reverse("warranty_repairs:repair_detail", args=[rep.pk]),
            {"target_status": RepairRequest.STATUS_DIAGNOSING},
        )
        rep.refresh_from_db()
        self.assertEqual(rep.status, RepairRequest.STATUS_REQUESTED)

        # Superuser advances repair through valid workflow; asset remains in maintenance
        self.client.force_login(self.superuser)
        for next_st in (
            RepairRequest.STATUS_DIAGNOSING,
            RepairRequest.STATUS_APPROVED,
            RepairRequest.STATUS_IN_PROGRESS,
        ):
            self.client.post(
                reverse("warranty_repairs:repair_detail", args=[rep.pk]),
                {"target_status": next_st},
            )
        rep.refresh_from_db()
        self.asset1.refresh_from_db()
        self.assertEqual(rep.status, RepairRequest.STATUS_IN_PROGRESS)
        self.assertEqual(self.asset1.status, "maintenance")
        self.client.force_login(self.operator)

        # 2. Damaged return with auto MaintenanceRecord creation -> opens 1 record & logs both Return & Maintenance
        a2 = Assignment.objects.create(
            employee=self.emp1,
            asset=self.asset2,
            assigned_date=assigned_day,
        )
        self.asset2.status = "assigned"
        self.asset2.save(update_fields=["status"])

        r2 = self.client.post(
            reverse("assignment_return", args=[a2.pk]),
            {
                "return_date": date.today().isoformat(),
                "return_condition": Assignment.CONDITION_DAMAGED,
                "damaged_followup": "create_maintenance",
                "return_notes": "Keyboard faulty",
            },
        )
        maint = MaintenanceRecord.objects.get(asset=self.asset2)
        self.assertRedirects(r2, reverse("maintenance:maintenance_detail", args=[maint.pk]))
        self.asset2.refresh_from_db()
        self.assertEqual(self.asset2.status, "maintenance")
        self.assertEqual(maint.status, "in_progress")
        self.assertEqual(maint.created_by, self.operator)
        self.assertIn("Keyboard faulty", maint.description)

        # Completing that Maintenance restores asset2 to Available cleanly
        self.client.post(
            reverse("maintenance:maintenance_transition", args=[maint.pk, "completed"]),
            {"resolution_notes": "Keyboard replaced"},
        )
        self.asset2.refresh_from_db()
        self.assertEqual(self.asset2.status, "available")

        # 3. Damaged return with create_repair when no duplicate exists redirects to repair_create with prefill
        a3 = Assignment.objects.create(
            employee=self.emp1,
            asset=self.asset3,
            assigned_date=assigned_day,
        )
        self.asset3.status = "assigned"
        self.asset3.save(update_fields=["status"])
        r3 = self.client.post(
            reverse("assignment_return", args=[a3.pk]),
            {
                "return_date": date.today().isoformat(),
                "return_condition": Assignment.CONDITION_DAMAGED,
                "damaged_followup": "create_repair",
                "return_notes": "Broken display",
            },
        )
        expected_url = (
            f"{reverse('warranty_repairs:repair_create')}?asset={self.asset3.pk}&employee={self.emp1.pk}"
        )
        self.assertRedirects(r3, expected_url)
        self.asset3.refresh_from_db()
        self.assertEqual(self.asset3.status, "maintenance")

        # Activity logs captured RETURN with return_condition and returned_by
        ret_log = AuditLog.objects.filter(
            module="Assignment",
            action=AuditLog.ACTION_RETURN,
            object_id=a1.pk,
        ).get()
        self.assertEqual(
            ret_log.changes["return_condition"],
            {"old": None, "new": "Damaged / Needs Maintenance"},
        )
        self.assertEqual(
            ret_log.changes["asset_status"],
            {"old": "Assigned", "new": "Maintenance"},
        )


class AssignmentPhase3HistoryProtectionTests(TestCase):
    def setUp(self):
        from django.contrib.auth.models import Permission

        self.superuser = User.objects.create_superuser(
            username="p3_assign_admin",
            email="p3_assign_admin@example.com",
            first_name="P3",
            last_name="Admin",
            password="pass",
        )
        self.viewer = User.objects.create_user(
            username="p3_viewer",
            email="p3_viewer@example.com",
            password="pass",
        )
        self.viewer.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="assignments", codename="view_assignment"
            ),
        )
        self.deleter = User.objects.create_user(
            username="p3_deleter",
            email="p3_deleter@example.com",
            password="pass",
        )
        self.deleter.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="assignments", codename="view_assignment"
            ),
            Permission.objects.get(
                content_type__app_label="assignments", codename="delete_assignment"
            ),
        )
        self.no_perm_user = User.objects.create_user(
            username="p3_noperm",
            email="p3_noperm@example.com",
            password="pass",
        )

        self.category = AssetCategory.objects.create(name="Laptops")
        self.emp = Employee.objects.create(
            employee_id="EMP-P3-1",
            first_name="Mitu",
            last_name="Islam",
            email="mitu@example.com",
            department="Operations",
            status="active",
        )
        self.asset_active = Asset.objects.create(
            asset_tag="LAP-P3-01",
            name="ThinkPad X13",
            category=self.category,
            status="assigned",
        )
        self.asset_returned = Asset.objects.create(
            asset_tag="LAP-P3-02",
            name="Latitude 5440",
            category=self.category,
            status="available",
        )
        self.active_assign = Assignment.objects.create(
            employee=self.emp,
            asset=self.asset_active,
            assigned_date=date(2026, 2, 1),
            assigned_by=self.superuser,
            notes="Active custody",
        )
        self.returned_assign = Assignment.objects.create(
            employee=self.emp,
            asset=self.asset_returned,
            assigned_date=date(2026, 1, 1),
            return_date=date(2026, 1, 15),
            return_condition=Assignment.CONDITION_GOOD,
            assigned_by=self.superuser,
            returned_by=self.superuser,
            notes="Historical custody",
            return_notes="Clean return",
        )

    def test_assignment_detail_permissions_and_read_only_rendering(self):
        # Unauthenticated redirects to login
        anon_resp = self.client.get(reverse("assignment_detail", args=[self.active_assign.pk]))
        self.assertEqual(anon_resp.status_code, 302)

        # User without view_assignment gets 403
        self.client.force_login(self.no_perm_user)
        denied_resp = self.client.get(reverse("assignment_detail", args=[self.active_assign.pk]))
        self.assertEqual(denied_resp.status_code, 403)

        # Viewer sees active & returned details, graceful empty fields, no Employee/Asset detail links
        self.client.force_login(self.viewer)
        active_resp = self.client.get(reverse("assignment_detail", args=[self.active_assign.pk]))
        self.assertEqual(active_resp.status_code, 200)
        self.assertContains(active_resp, self.active_assign.assignment_number)
        self.assertContains(active_resp, "Not Returned")
        self.assertNotContains(active_resp, reverse("employee_detail", args=[self.emp.pk]))
        self.assertNotContains(active_resp, reverse("asset_detail", args=[self.asset_active.pk]))

        ret_resp = self.client.get(reverse("assignment_detail", args=[self.returned_assign.pk]))
        self.assertEqual(ret_resp.status_code, 200)
        self.assertContains(ret_resp, self.returned_assign.assignment_number)
        self.assertContains(ret_resp, "Clean return")
        self.assertContains(ret_resp, "Returned custody history is locked")
        self.assertNotContains(ret_resp, reverse("assignment_delete", args=[self.returned_assign.pk]))

    def test_returned_assignment_history_cannot_be_deleted_and_remains_intact(self):
        from .admin import AssignmentAdmin
        from django.contrib.admin.sites import AdminSite
        from django.test import RequestFactory

        self.client.force_login(self.superuser)
        get_del = self.client.get(reverse("assignment_delete", args=[self.returned_assign.pk]))
        self.assertEqual(get_del.status_code, 200)
        self.assertContains(get_del, "Returned History Protected")
        self.assertNotContains(get_del, "Yes, Delete Active Assignment")

        post_del = self.client.post(
            reverse("assignment_delete", args=[self.returned_assign.pk]),
            follow=True,
        )
        self.assertRedirects(
            post_del, reverse("assignment_detail", args=[self.returned_assign.pk])
        )
        self.assertContains(post_del, "Returned assignment history cannot be deleted")
        self.returned_assign.refresh_from_db()
        self.assertEqual(self.returned_assign.return_notes, "Clean return")
        self.assertEqual(self.returned_assign.return_date, date(2026, 1, 15))
        self.assertFalse(
            AuditLog.objects.filter(
                module="Assignment",
                action=AuditLog.ACTION_DELETE,
                object_id=self.returned_assign.pk,
            ).exists()
        )

        # Admin also denies deletion of returned assignment records
        admin_inst = AssignmentAdmin(Assignment, AdminSite())
        rf = RequestFactory()
        req = rf.get("/")
        req.user = self.superuser
        self.assertFalse(admin_inst.has_delete_permission(req, self.returned_assign))
        self.assertTrue(admin_inst.has_delete_permission(req, self.active_assign))

    def test_active_assignment_correction_follows_permissions_and_logs_reason(self):
        # User without delete_assignment is blocked (403)
        self.client.force_login(self.viewer)
        self.assertEqual(
            self.client.get(reverse("assignment_delete", args=[self.active_assign.pk])).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(reverse("assignment_delete", args=[self.active_assign.pk])).status_code,
            403,
        )
        self.assertTrue(Assignment.objects.filter(pk=self.active_assign.pk).exists())

        # User with delete_assignment can remove mistaken active entry with reason
        self.client.force_login(self.deleter)
        del_resp = self.client.post(
            reverse("assignment_delete", args=[self.active_assign.pk]),
            {"correction_reason": "Issued to wrong laptop tag"},
        )
        self.assertRedirects(del_resp, reverse("assignment_list"))
        self.assertFalse(Assignment.objects.filter(pk=self.active_assign.pk).exists())
        self.asset_active.refresh_from_db()
        self.assertEqual(self.asset_active.status, "available")

        del_log = AuditLog.objects.filter(
            module="Assignment",
            action=AuditLog.ACTION_DELETE,
            object_id=self.active_assign.pk,
        ).get()
        self.assertIn("Issued to wrong laptop tag", del_log.description)
        self.assertEqual(
            del_log.changes["correction_reason"],
            {"old": None, "new": "Issued to wrong laptop tag"},
        )


class AssignmentPhase4IntegrationTests(TestCase):
    def setUp(self):
        from django.contrib.auth.models import Permission

        self.superuser = User.objects.create_superuser(
            username="p4_super",
            email="p4_super@example.com",
            first_name="P4",
            last_name="Super",
            password="pass",
        )
        self.asset_viewer = User.objects.create_user(
            username="p4_asset_viewer",
            email="p4_av@example.com",
            password="pass",
        )
        self.asset_viewer.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="assets", codename="view_asset"
            ),
        )
        self.assign_user = User.objects.create_user(
            username="p4_assign_user",
            email="p4_au@example.com",
            password="pass",
        )
        self.assign_user.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="assets", codename="view_asset"
            ),
            Permission.objects.get(
                content_type__app_label="assignments", codename="view_assignment"
            ),
            Permission.objects.get(
                content_type__app_label="assignments", codename="add_assignment"
            ),
            Permission.objects.get(
                content_type__app_label="assignments", codename="change_assignment"
            ),
        )
        self.category = AssetCategory.objects.create(name="Laptops")
        self.emp = Employee.objects.create(
            employee_id="EMP-P4-01",
            first_name="Arif",
            last_name="Chowdhury",
            email="arif_p4@example.com",
            department="IT",
            status="active",
        )
        self.available_asset = Asset.objects.create(
            asset_tag="LAP-P4-AVAIL",
            name="Dell Latitude 5450",
            category=self.category,
            status="available",
        )
        self.overdue_asset = Asset.objects.create(
            asset_tag="LAP-P4-OVER",
            name="ThinkPad L14",
            category=self.category,
            status="assigned",
        )
        self.overdue_assignment = Assignment.objects.create(
            employee=self.emp,
            asset=self.overdue_asset,
            assigned_date=date.today() - timedelta(days=10),
            expected_return_date=date.today() - timedelta(days=2),
            assign_condition=Assignment.CONDITION_GOOD,
            notes="Loaner laptop overdue",
        )

    def test_assignment_list_overdue_filter_and_dashboard_count(self):
        self.client.force_login(self.superuser)

        list_resp = self.client.get(reverse("assignment_list"), {"status": "overdue"})
        self.assertEqual(list_resp.status_code, 200)
        self.assertEqual(list_resp.context["total_assignments"], 1)
        self.assertContains(list_resp, self.overdue_assignment.assignment_number)
        self.assertContains(list_resp, "Overdue")

        dash_resp = self.client.get(reverse("dashboard"))
        self.assertEqual(dash_resp.status_code, 200)
        self.assertEqual(dash_resp.context["overdue_assignments"], 1)
        self.assertContains(dash_resp, "1 overdue")

    def test_asset_detail_quick_assign_return_actions_and_prefill(self):
        # Asset viewer without assignment permissions sees neither Assign nor Return buttons
        self.client.force_login(self.asset_viewer)
        no_perm_avail = self.client.get(
            reverse("asset_detail", args=[self.available_asset.pk])
        )
        self.assertNotContains(no_perm_avail, "Assign Asset")
        no_perm_assigned = self.client.get(
            reverse("asset_detail", args=[self.overdue_asset.pk])
        )
        self.assertNotContains(no_perm_assigned, "Return Asset")

        # Authorized user sees Assign Asset on available asset and Return Asset on assigned asset
        self.client.force_login(self.assign_user)
        avail_resp = self.client.get(
            reverse("asset_detail", args=[self.available_asset.pk])
        )
        self.assertContains(
            avail_resp,
            f"{reverse('assignment_create')}?asset={self.available_asset.pk}",
        )
        assigned_resp = self.client.get(
            reverse("asset_detail", args=[self.overdue_asset.pk])
        )
        self.assertContains(
            assigned_resp,
            reverse("assignment_return", args=[self.overdue_assignment.pk]),
        )

        # ?asset= prefill selects the requested asset on assignment_create
        prefill_resp = self.client.get(
            reverse("assignment_create"),
            {"asset": self.available_asset.pk},
        )
        self.assertEqual(prefill_resp.status_code, 200)
        self.assertEqual(
            prefill_resp.context["form"].initial.get("assets"),
            [self.available_asset.pk],
        )

    def test_helpdesk_ticket_detail_shows_current_asset_custodian_with_permission(self):
        from django.contrib.auth.models import Permission
        from apps.helpdesk.models import SupportTicket

        ticket = SupportTicket.objects.create(
            employee=self.emp,
            asset=self.overdue_asset,
            created_by=self.superuser,
            category="hardware",
            priority="medium",
            title="Battery drain issue",
            description="Needs checkup.",
        )

        # Ticket owner with no assignment/helpdesk manager permission does not see custodian card
        hd_staff = User.objects.create_user(
            username="p4_hd_staff",
            email="p4_hd@example.com",
            password="pass",
        )
        hd_staff.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="helpdesk", codename="view_supportticket"
            ),
        )
        self.client.force_login(hd_staff)
        no_cust_resp = self.client.get(
            reverse("helpdesk:ticket_detail", args=[ticket.pk])
        )
        self.assertEqual(no_cust_resp.status_code, 200)
        self.assertNotContains(no_cust_resp, "Current Asset Custodian")

        # User with assignments.view_assignment + helpdesk.view_supportticket sees custodian link
        hd_staff.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="assignments", codename="view_assignment"
            ),
        )
        cust_resp = self.client.get(
            reverse("helpdesk:ticket_detail", args=[ticket.pk])
        )
        self.assertContains(cust_resp, "Current Asset Custodian")
        self.assertContains(cust_resp, self.emp.employee_id)
        self.assertContains(
            cust_resp,
            reverse("assignment_detail", args=[self.overdue_assignment.pk]),
        )


class MultiAssetAssignmentAndFilterTests(TestCase):
    """Tests for multi-asset atomic assignment, independent partial returns, and list filters."""

    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="multi_admin",
            email="multi_admin@example.com",
            first_name="Multi",
            last_name="Admin",
            password="pass",
        )
        self.emp1 = Employee.objects.create(
            employee_id="EMP-M01",
            first_name="Rakib",
            last_name="Hasan",
            email="rakib_m01@example.com",
            department="Engineering",
            status="active",
        )
        self.emp2 = Employee.objects.create(
            employee_id="EMP-M02",
            first_name="Nadia",
            last_name="Islam",
            email="nadia_m02@example.com",
            department="Finance",
            status="active",
        )
        self.inactive_emp = Employee.objects.create(
            employee_id="EMP-M03",
            first_name="Inactive",
            last_name="User",
            email="inactive_m03@example.com",
            department="Ops",
            status="inactive",
        )
        self.cat_laptop = AssetCategory.objects.create(name="MultiLaptops", tag_prefix="MLP")
        self.cat_monitor = AssetCategory.objects.create(name="MultiMonitors", tag_prefix="MMN")
        self.cat_accessory = AssetCategory.objects.create(name="MultiAccessories", tag_prefix="MAC")

        self.laptop = Asset.objects.create(
            asset_tag="MLP-001", name="Dell Laptop", category=self.cat_laptop, status="available"
        )
        self.monitor = Asset.objects.create(
            asset_tag="MMN-001", name="Dell Monitor", category=self.cat_monitor, status="available"
        )
        self.keyboard = Asset.objects.create(
            asset_tag="MAC-001", name="Keyboard", category=self.cat_accessory, status="available"
        )
        self.mouse = Asset.objects.create(
            asset_tag="MAC-002", name="Mouse", category=self.cat_accessory, status="available"
        )
        self.retired_asset = Asset.objects.create(
            asset_tag="MLP-RET", name="Old Laptop", category=self.cat_laptop, status="retired"
        )
        self.maint_asset = Asset.objects.create(
            asset_tag="MLP-MNT", name="Service Laptop", category=self.cat_laptop, status="maintenance"
        )
        self.repair_asset = Asset.objects.create(
            asset_tag="MLP-RPR", name="Repair Laptop", category=self.cat_laptop, status="available"
        )
        RepairRequest.objects.create(
            asset=self.repair_asset,
            repair_type=RepairRequest.TYPE_INTERNAL,
            status=RepairRequest.STATUS_IN_PROGRESS,
            reported_date=date.today(),
            problem_description="Screen flicker",
            created_by=self.superuser,
        )

    def test_assign_multiple_assets_creates_separate_records_and_audit_logs(self):
        self.client.force_login(self.superuser)
        resp = self.client.post(
            reverse("assignment_create"),
            {
                "employee": self.emp1.pk,
                "assets": [self.laptop.pk, self.monitor.pk, self.keyboard.pk, self.mouse.pk],
                "assigned_date": date.today().isoformat(),
                "assign_condition": Assignment.CONDITION_GOOD,
                "notes": "Onboarding kit",
            },
        )
        self.assertRedirects(resp, reverse("assignment_list"))
        assignments = Assignment.objects.filter(employee=self.emp1)
        self.assertEqual(assignments.count(), 4)
        self.assertEqual(
            set(assignments.values_list("asset__asset_tag", flat=True)),
            {"MLP-001", "MMN-001", "MAC-001", "MAC-002"},
        )
        for asset in (self.laptop, self.monitor, self.keyboard, self.mouse):
            asset.refresh_from_db()
            self.assertEqual(asset.status, "assigned")
        self.assertEqual(
            AuditLog.objects.filter(module="Assignment", action=AuditLog.ACTION_CREATE).count(),
            4,
        )

    def test_duplicate_asset_ids_in_single_submission_are_deduplicated(self):
        self.client.force_login(self.superuser)
        resp = self.client.post(
            reverse("assignment_create"),
            {
                "employee": self.emp1.pk,
                "assets": [self.laptop.pk, self.laptop.pk, self.monitor.pk],
                "assigned_date": date.today().isoformat(),
            },
        )
        self.assertRedirects(resp, reverse("assignment_list"))
        self.assertEqual(Assignment.objects.filter(employee=self.emp1).count(), 2)

    def test_atomic_rollback_when_one_selected_asset_is_unavailable(self):
        self.client.force_login(self.superuser)
        for blocked_asset in (self.retired_asset, self.maint_asset, self.repair_asset):
            resp = self.client.post(
                reverse("assignment_create"),
                {
                    "employee": self.emp1.pk,
                    "assets": [self.laptop.pk, blocked_asset.pk],
                    "assigned_date": date.today().isoformat(),
                },
            )
            self.assertEqual(resp.status_code, 200)
            self.assertContains(resp, blocked_asset.asset_tag)
            self.assertEqual(Assignment.objects.count(), 0)
            self.laptop.refresh_from_db()
            self.assertEqual(self.laptop.status, "available")

    def test_atomic_rollback_when_one_asset_already_assigned(self):
        Assignment.objects.create(
            employee=self.emp2,
            asset=self.monitor,
            assigned_date=date.today(),
        )
        self.monitor.status = "assigned"
        self.monitor.save(update_fields=["status"])

        self.client.force_login(self.superuser)
        resp = self.client.post(
            reverse("assignment_create"),
            {
                "employee": self.emp1.pk,
                "assets": [self.laptop.pk, self.monitor.pk],
                "assigned_date": date.today().isoformat(),
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, self.monitor.asset_tag)
        self.assertEqual(Assignment.objects.filter(employee=self.emp1).count(), 0)
        self.laptop.refresh_from_db()
        self.assertEqual(self.laptop.status, "available")

    def test_partial_independent_asset_return(self):
        self.client.force_login(self.superuser)
        self.client.post(
            reverse("assignment_create"),
            {
                "employee": self.emp1.pk,
                "assets": [self.laptop.pk, self.monitor.pk, self.keyboard.pk, self.mouse.pk],
                "assigned_date": date.today().isoformat(),
            },
        )
        laptop_asn = Assignment.objects.get(employee=self.emp1, asset=self.laptop)
        resp = self.client.post(
            reverse("assignment_return", args=[laptop_asn.pk]),
            {
                "return_date": date.today().isoformat(),
                "return_condition": Assignment.CONDITION_GOOD,
                "return_notes": "Returned laptop only",
            },
        )
        self.assertRedirects(resp, reverse("assignment_list"))

        self.laptop.refresh_from_db()
        self.assertEqual(self.laptop.status, "available")
        for kept in (self.monitor, self.keyboard, self.mouse):
            kept.refresh_from_db()
            self.assertEqual(kept.status, "assigned")
        self.assertEqual(
            Assignment.objects.filter(employee=self.emp1, return_date__isnull=True).count(),
            3,
        )

    def test_assignment_list_filters_by_employee_category_and_return_date(self):
        today = date.today()
        yesterday = today - timedelta(days=1)
        a1 = Assignment.objects.create(
            employee=self.emp1,
            asset=self.laptop,
            assigned_date=yesterday,
            return_date=today,
            return_condition=Assignment.CONDITION_GOOD,
        )
        a2 = Assignment.objects.create(
            employee=self.emp2,
            asset=self.monitor,
            assigned_date=today,
        )

        self.client.force_login(self.superuser)

        resp_emp = self.client.get(reverse("assignment_list"), {"employee": self.emp1.pk})
        self.assertContains(resp_emp, a1.assignment_number)
        self.assertNotContains(resp_emp, a2.assignment_number)

        resp_cat = self.client.get(reverse("assignment_list"), {"category": self.cat_monitor.pk})
        self.assertContains(resp_cat, a2.assignment_number)
        self.assertNotContains(resp_cat, a1.assignment_number)

        resp_ret = self.client.get(reverse("assignment_list"), {"return_date": today.isoformat()})
        self.assertContains(resp_ret, a1.assignment_number)
        self.assertNotContains(resp_ret, a2.assignment_number)

        resp_bad = self.client.get(reverse("assignment_list"), {"return_date": "bad-date"})
        self.assertEqual(resp_bad.status_code, 200)
        self.assertContains(resp_bad, "Invalid Return Date filter ignored")
