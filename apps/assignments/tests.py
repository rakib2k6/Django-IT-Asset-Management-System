from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.assets.models import Asset, AssetCategory
from apps.employees.models import Employee
from apps.maintenance.models import MaintenanceRecord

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
