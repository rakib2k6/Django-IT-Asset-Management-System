from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.assets.models import Asset, AssetCategory
from apps.assignments.models import Assignment
from apps.employees.models import Employee

from .models import MaintenanceRecord

User = get_user_model()


class MaintenanceModuleTests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="superadmin",
            email="superadmin@example.com",
            first_name="Super",
            last_name="Admin",
            password="pass",
        )
        self.view_user = User.objects.create_user(
            username="maint_viewer",
            email="viewer@example.com",
            first_name="View",
            last_name="User",
            password="pass",
        )
        self.add_user = User.objects.create_user(
            username="maint_adder",
            email="adder@example.com",
            first_name="Add",
            last_name="User",
            password="pass",
        )
        self.change_user = User.objects.create_user(
            username="maint_editor",
            email="editor@example.com",
            first_name="Edit",
            last_name="User",
            password="pass",
        )
        self.no_perm_user = User.objects.create_user(
            username="no_perm",
            email="noperm@example.com",
            first_name="No",
            last_name="Perm",
            password="pass",
        )

        self.view_perm = Permission.objects.get(
            content_type__app_label="maintenance", codename="view_maintenancerecord"
        )
        self.add_perm = Permission.objects.get(
            content_type__app_label="maintenance", codename="add_maintenancerecord"
        )
        self.change_perm = Permission.objects.get(
            content_type__app_label="maintenance", codename="change_maintenancerecord"
        )
        self.delete_perm = Permission.objects.get(
            content_type__app_label="maintenance", codename="delete_maintenancerecord"
        )

        self.view_user.user_permissions.add(self.view_perm)
        self.add_user.user_permissions.add(self.view_perm, self.add_perm)
        self.change_user.user_permissions.add(self.view_perm, self.change_perm)

        self.category = AssetCategory.objects.create(name="Laptops")
        self.employee = Employee.objects.create(
            employee_id="EMP-100",
            first_name="Rahim",
            last_name="Uddin",
            email="rahim100@example.com",
            department="IT",
        )
        self.available_asset = Asset.objects.create(
            asset_tag="LAP-101",
            name="ThinkPad X1",
            category=self.category,
            brand="Lenovo",
            model_number="X1 Gen 10",
            status="available",
        )
        self.second_asset = Asset.objects.create(
            asset_tag="LAP-102",
            name="Latitude 5430",
            category=self.category,
            brand="Dell",
            model_number="5430",
            status="available",
        )
        self.assigned_asset = Asset.objects.create(
            asset_tag="LAP-103",
            name="MacBook Pro",
            category=self.category,
            status="assigned",
        )
        Assignment.objects.create(
            employee=self.employee,
            asset=self.assigned_asset,
            assigned_date=timezone.localdate(),
            notes="Active office laptop",
        )
        self.retired_asset = Asset.objects.create(
            asset_tag="LAP-104",
            name="Old Inspiron",
            category=self.category,
            status="retired",
        )
        self.already_maintenance_asset = Asset.objects.create(
            asset_tag="LAP-105",
            name="EliteBook",
            category=self.category,
            status="maintenance",
        )

    def test_unauthenticated_redirected_to_login(self):
        response = self.client.get(reverse("maintenance:maintenance_list"))
        self.assertRedirects(
            response,
            f"{reverse('accounts:login')}?next={reverse('maintenance:maintenance_list')}",
        )

    def test_permissions_enforced_across_views(self):
        record = MaintenanceRecord.objects.create(
            asset=self.second_asset,
            issue_title="Fan noise",
            description="Loud cooling fan",
            status="reported",
            reported_date=timezone.localdate(),
            created_by=self.superuser,
        )

        # User without maintenance permissions receives 403 on all endpoints
        self.client.force_login(self.no_perm_user)
        for url in (
            reverse("maintenance:maintenance_list"),
            reverse("maintenance:maintenance_create"),
            reverse("maintenance:maintenance_detail", args=[record.pk]),
            reverse("maintenance:maintenance_update", args=[record.pk]),
            reverse("maintenance:maintenance_transition", args=[record.pk, "in_progress"]),
            reverse("maintenance:maintenance_delete", args=[record.pk]),
            reverse("maintenance:asset_history", args=[self.second_asset.pk]),
        ):
            self.assertEqual(self.client.get(url).status_code, 403)

        # View-only user can list/detail/history but gets 403 on create/edit/transition/delete
        self.client.force_login(self.view_user)
        self.assertEqual(self.client.get(reverse("maintenance:maintenance_list")).status_code, 200)
        self.assertEqual(
            self.client.get(reverse("maintenance:maintenance_detail", args=[record.pk])).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(reverse("maintenance:asset_history", args=[self.second_asset.pk])).status_code,
            200,
        )
        self.assertEqual(self.client.get(reverse("maintenance:maintenance_create")).status_code, 403)
        self.assertEqual(
            self.client.get(reverse("maintenance:maintenance_update", args=[record.pk])).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                reverse("maintenance:maintenance_transition", args=[record.pk, "in_progress"])
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(reverse("maintenance:maintenance_delete", args=[record.pk])).status_code,
            403,
        )

        # Add user can create, cannot edit or delete
        self.client.force_login(self.add_user)
        self.assertEqual(self.client.get(reverse("maintenance:maintenance_create")).status_code, 200)
        self.assertEqual(
            self.client.get(reverse("maintenance:maintenance_update", args=[record.pk])).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(reverse("maintenance:maintenance_delete", args=[record.pk])).status_code,
            403,
        )

        # Change user can edit & transition, cannot delete
        self.client.force_login(self.change_user)
        self.assertEqual(
            self.client.get(reverse("maintenance:maintenance_update", args=[record.pk])).status_code,
            200,
        )
        self.assertEqual(
            self.client.post(reverse("maintenance:maintenance_delete", args=[record.pk])).status_code,
            403,
        )

    def test_eligible_create_and_created_by_server_enforced(self):
        self.client.force_login(self.add_user)
        today = timezone.localdate().isoformat()
        response = self.client.post(
            reverse("maintenance:maintenance_create"),
            {
                "asset": self.available_asset.pk,
                "issue_title": "Battery Replacement",
                "description": "Battery drains rapidly under normal load.",
                "maintenance_type": "repair",
                "priority": "high",
                "status": "in_progress",
                "reported_date": today,
                "service_provider": "Dell ProSupport",
                "cost": "125.50",
                "created_by": self.superuser.pk,  # tamper attempt must be ignored
            },
        )
        record = MaintenanceRecord.objects.get(asset=self.available_asset)
        self.assertRedirects(
            response, reverse("maintenance:maintenance_detail", args=[record.pk])
        )
        self.assertEqual(record.created_by, self.add_user)
        self.assertEqual(record.previous_asset_status, "available")
        self.assertEqual(record.status, "in_progress")
        self.assertIsNotNone(record.start_date)
        self.available_asset.refresh_from_db()
        self.assertEqual(self.available_asset.status, "maintenance")

    def test_assigned_maintenance_retired_and_duplicate_open_assets_rejected(self):
        self.client.force_login(self.superuser)
        today = timezone.localdate().isoformat()

        for ineligible_asset in (
            self.assigned_asset,
            self.retired_asset,
            self.already_maintenance_asset,
        ):
            response = self.client.post(
                reverse("maintenance:maintenance_create"),
                {
                    "asset": ineligible_asset.pk,
                    "issue_title": "Check",
                    "description": "Testing eligibility.",
                    "maintenance_type": "servicing",
                    "priority": "medium",
                    "status": "reported",
                    "reported_date": today,
                },
            )
            self.assertEqual(response.status_code, 200)
            self.assertFalse(MaintenanceRecord.objects.filter(asset=ineligible_asset).exists())

        # Create one open Reported record on available_asset
        MaintenanceRecord.objects.create(
            asset=self.available_asset,
            issue_title="Initial report",
            description="Trackpad unresponsive",
            status="reported",
            reported_date=timezone.localdate(),
            created_by=self.superuser,
        )
        # Second open ticket for same asset is rejected
        dup_resp = self.client.post(
            reverse("maintenance:maintenance_create"),
            {
                "asset": self.available_asset.pk,
                "issue_title": "Second report",
                "description": "Duplicate attempt.",
                "maintenance_type": "repair",
                "priority": "low",
                "status": "reported",
                "reported_date": today,
            },
        )
        self.assertEqual(dup_resp.status_code, 200)
        self.assertEqual(MaintenanceRecord.objects.filter(asset=self.available_asset).count(), 1)

    def test_assignment_blocked_while_asset_has_open_maintenance(self):
        MaintenanceRecord.objects.create(
            asset=self.available_asset,
            issue_title="Pending keyboard check",
            description="Sticky keys",
            status="reported",
            reported_date=timezone.localdate(),
            created_by=self.superuser,
        )
        # Asset status is still available while ticket is 'reported', yet assignment must be blocked
        self.client.force_login(self.superuser)
        response = self.client.post(
            reverse("assignment_create"),
            {
                "employee": self.employee.pk,
                "asset": self.available_asset.pk,
                "assigned_date": timezone.localdate().isoformat(),
                "notes": "Should fail",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Assignment.objects.filter(asset=self.available_asset).exists())

    def test_workflow_transitions_completion_cancellation_and_closed_immutability(self):
        self.client.force_login(self.change_user)
        record = MaintenanceRecord.objects.create(
            asset=self.available_asset,
            issue_title="SSD diagnostics",
            description="SMART warning detected",
            status="reported",
            reported_date=timezone.localdate(),
            previous_asset_status="available",
            created_by=self.superuser,
        )

        # Invalid jump: Reported -> Completed directly must be blocked
        jump_resp = self.client.post(
            reverse("maintenance:maintenance_transition", args=[record.pk, "completed"])
        )
        self.assertRedirects(
            jump_resp, reverse("maintenance:maintenance_detail", args=[record.pk])
        )
        record.refresh_from_db()
        self.assertEqual(record.status, "reported")

        # Valid: Reported -> In Progress syncs Asset to maintenance
        start_resp = self.client.post(
            reverse("maintenance:maintenance_transition", args=[record.pk, "in_progress"])
        )
        self.assertRedirects(
            start_resp, reverse("maintenance:maintenance_detail", args=[record.pk])
        )
        record.refresh_from_db()
        self.available_asset.refresh_from_db()
        self.assertEqual(record.status, "in_progress")
        self.assertEqual(self.available_asset.status, "maintenance")

        # Valid: In Progress -> Completed syncs Asset back to available
        comp_resp = self.client.post(
            reverse("maintenance:maintenance_transition", args=[record.pk, "completed"]),
            {"resolution_notes": "Replaced NVMe drive and verified health."},
        )
        self.assertRedirects(
            comp_resp, reverse("maintenance:maintenance_detail", args=[record.pk])
        )
        record.refresh_from_db()
        self.available_asset.refresh_from_db()
        self.assertEqual(record.status, "completed")
        self.assertIsNotNone(record.completion_date)
        self.assertEqual(record.resolution_notes, "Replaced NVMe drive and verified health.")
        self.assertEqual(self.available_asset.status, "available")

        # Closed records cannot be edited or reopened
        reopen_resp = self.client.post(
            reverse("maintenance:maintenance_transition", args=[record.pk, "in_progress"])
        )
        self.assertRedirects(
            reopen_resp, reverse("maintenance:maintenance_detail", args=[record.pk])
        )
        edit_resp = self.client.post(
            reverse("maintenance:maintenance_update", args=[record.pk]),
            {"issue_title": "Changed", "status": "in_progress"},
        )
        self.assertRedirects(
            edit_resp, reverse("maintenance:maintenance_detail", args=[record.pk])
        )
        record.refresh_from_db()
        self.assertEqual(record.status, "completed")

        # Test In Progress -> Cancelled restores asset status
        second_record = MaintenanceRecord.objects.create(
            asset=self.second_asset,
            issue_title="Screen hinge servicing",
            description="Loose left hinge",
            status="in_progress",
            reported_date=timezone.localdate(),
            start_date=timezone.localdate(),
            previous_asset_status="available",
            created_by=self.superuser,
        )
        self.second_asset.status = "maintenance"
        self.second_asset.save()

        cancel_resp = self.client.post(
            reverse("maintenance:maintenance_transition", args=[second_record.pk, "cancelled"]),
            {"resolution_notes": "Cancelled by IT manager."},
        )
        self.assertRedirects(
            cancel_resp, reverse("maintenance:maintenance_detail", args=[second_record.pk])
        )
        second_record.refresh_from_db()
        self.second_asset.refresh_from_db()
        self.assertEqual(second_record.status, "cancelled")
        self.assertEqual(self.second_asset.status, "available")

        # Retired asset must never be changed back to available when completing/cancelling
        retired_rec = MaintenanceRecord.objects.create(
            asset=self.available_asset,
            issue_title="Final check before retirement",
            description="Board failed",
            status="in_progress",
            reported_date=timezone.localdate(),
            start_date=timezone.localdate(),
            previous_asset_status="available",
            created_by=self.superuser,
        )
        self.available_asset.status = "retired"
        self.available_asset.save()
        self.client.post(
            reverse("maintenance:maintenance_transition", args=[retired_rec.pk, "completed"])
        )
        self.available_asset.refresh_from_db()
        self.assertEqual(self.available_asset.status, "retired")

    def test_date_cost_validation_and_search_filter_pagination(self):
        self.client.force_login(self.superuser)
        today = timezone.localdate()

        # Negative cost & start_date < reported_date rejected
        bad_resp = self.client.post(
            reverse("maintenance:maintenance_create"),
            {
                "asset": self.available_asset.pk,
                "issue_title": "Bad dates",
                "description": "Invalid test",
                "maintenance_type": "repair",
                "priority": "low",
                "status": "reported",
                "reported_date": today.isoformat(),
                "start_date": (today - timedelta(days=2)).isoformat(),
                "cost": "-50.00",
            },
        )
        self.assertEqual(bad_resp.status_code, 200)
        self.assertFormError(
            bad_resp.context["form"], "cost", "Repair cost cannot be negative."
        )
        self.assertFormError(
            bad_resp.context["form"],
            "start_date",
            "Start date cannot be earlier than reported date.",
        )

        # Create 17 historical records to verify search, filters, pagination, and history
        for idx in range(17):
            MaintenanceRecord.objects.create(
                asset=self.available_asset if idx % 2 == 0 else self.second_asset,
                issue_title=f"Ticket {idx:02d}",
                description="Scheduled servicing",
                maintenance_type="preventive" if idx == 0 else "servicing",
                priority="critical" if idx == 0 else "low",
                status="completed",
                reported_date=date(2026, 1, 1) + timedelta(days=idx),
                start_date=date(2026, 1, 1) + timedelta(days=idx),
                completion_date=date(2026, 1, 2) + timedelta(days=idx),
                service_provider="Vendor Alpha" if idx == 0 else "Internal IT",
                cost=Decimal("10.00"),
                created_by=self.superuser,
            )

        page1 = self.client.get(reverse("maintenance:maintenance_list"))
        self.assertEqual(len(page1.context["records"]), 15)
        page2 = self.client.get(reverse("maintenance:maintenance_list"), {"page": 2})
        self.assertEqual(len(page2.context["records"]), 2)

        filtered = self.client.get(
            reverse("maintenance:maintenance_list"),
            {"q": "Ticket 00", "priority": "critical", "provider": "Alpha"},
        )
        self.assertEqual(len(filtered.context["records"]), 1)
        self.assertEqual(filtered.context["summary"]["total_cost"], Decimal("10.00"))

        invalid_range = self.client.get(
            reverse("maintenance:maintenance_list"),
            {"date_from": "2026-05-10", "date_to": "2026-05-01"},
        )
        self.assertEqual(len(invalid_range.context["records"]), 0)
        self.assertTrue(invalid_range.context["validation_errors"])

        history_resp = self.client.get(
            reverse("maintenance:asset_history", args=[self.available_asset.pk])
        )
        self.assertEqual(history_resp.status_code, 200)
        self.assertEqual(history_resp.context["total_records"], 9)

    def test_delete_in_progress_restores_asset_status(self):
        self.client.force_login(self.superuser)
        record = MaintenanceRecord.objects.create(
            asset=self.available_asset,
            issue_title="Temp ticket",
            description="Will be deleted",
            status="in_progress",
            reported_date=timezone.localdate(),
            start_date=timezone.localdate(),
            previous_asset_status="available",
            created_by=self.superuser,
        )
        self.available_asset.status = "maintenance"
        self.available_asset.save()

        resp = self.client.post(reverse("maintenance:maintenance_delete", args=[record.pk]))
        self.assertRedirects(resp, reverse("maintenance:maintenance_list"))
        self.available_asset.refresh_from_db()
        self.assertEqual(self.available_asset.status, "available")
