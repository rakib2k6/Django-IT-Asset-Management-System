from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.assignments.models import Assignment
from apps.employees.models import Employee

from .models import Asset, AssetCategory

User = get_user_model()


class AssetBugFixTests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="asset_admin",
            email="asset_admin@example.com",
            first_name="Asset",
            last_name="Admin",
            password="pass",
        )
        self.category = AssetCategory.objects.create(name="Peripherals")

    def test_multiple_assets_with_blank_serial_number_allowed(self):
        self.client.force_login(self.superuser)
        for tag in ("PER-001", "PER-002"):
            resp = self.client.post(
                reverse("asset_create"),
                {
                    "asset_tag": tag,
                    "name": f"Mouse {tag}",
                    "category": self.category.pk,
                    "serial_number": "",
                    "status": "available",
                },
            )
            self.assertRedirects(resp, reverse("asset_list"))

        self.assertIsNone(Asset.objects.get(asset_tag="PER-001").serial_number)
        self.assertIsNone(Asset.objects.get(asset_tag="PER-002").serial_number)

    def test_negative_purchase_price_rejected(self):
        self.client.force_login(self.superuser)
        resp = self.client.post(
            reverse("asset_create"),
            {
                "asset_tag": "PER-NEG",
                "name": "Keyboard",
                "category": self.category.pk,
                "purchase_price": "-10.00",
                "status": "available",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFormError(
            resp.context["form"], "purchase_price", "Purchase price cannot be negative."
        )

    def test_invalid_category_and_status_filters_do_not_crash(self):
        self.client.force_login(self.superuser)
        resp = self.client.get(
            reverse("asset_list"),
            {"category": "invalid-id", "status": "bogus"},
        )
        self.assertEqual(resp.status_code, 200)

    def test_delete_protected_asset_redirects_with_error_message(self):
        employee = Employee.objects.create(
            employee_id="EMP-902",
            first_name="Tariq",
            last_name="Islam",
            email="tariq@example.com",
            department="IT",
        )
        asset = Asset.objects.create(
            asset_tag="PER-PROT",
            name="Dock",
            category=self.category,
            status="assigned",
        )
        Assignment.objects.create(
            employee=employee,
            asset=asset,
            assigned_date=date.today(),
        )

        self.client.force_login(self.superuser)
        resp = self.client.post(
            reverse("asset_delete", args=[asset.pk]),
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(Asset.objects.filter(pk=asset.pk).exists())
        self.assertContains(resp, "Cannot delete asset")

    def test_manual_status_change_blocked_while_active_assignment_or_repair_exists(self):
        employee = Employee.objects.create(
            employee_id="EMP-903",
            first_name="Nabil",
            last_name="Karim",
            email="nabil@example.com",
            department="Finance",
        )
        asset = Asset.objects.create(
            asset_tag="PER-LOCK",
            name="Monitor",
            category=self.category,
            status="assigned",
        )
        Assignment.objects.create(
            employee=employee,
            asset=asset,
            assigned_date=date.today(),
        )

        self.client.force_login(self.superuser)
        resp = self.client.post(
            reverse("asset_update", args=[asset.pk]),
            {
                "asset_tag": asset.asset_tag,
                "name": asset.name,
                "category": self.category.pk,
                "status": "available",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context["form"].errors.get("status"))
        asset.refresh_from_db()
        self.assertEqual(asset.status, "assigned")

    def test_manual_assigned_status_without_assignment_rejected(self):
        self.client.force_login(self.superuser)
        resp = self.client.post(
            reverse("asset_create"),
            {
                "asset_tag": "PER-NOASSIGN",
                "name": "Headset",
                "category": self.category.pk,
                "status": "assigned",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context["form"].errors.get("status"))
        self.assertFalse(Asset.objects.filter(asset_tag="PER-NOASSIGN").exists())

    def test_manual_status_change_blocked_while_open_maintenance_exists(self):
        from apps.maintenance.models import MaintenanceRecord

        asset = Asset.objects.create(
            asset_tag="PER-MAINT",
            name="Printer",
            category=self.category,
            status="maintenance",
        )
        MaintenanceRecord.objects.create(
            asset=asset,
            issue_title="Paper jam sensor",
            description="Replacing sensor",
            maintenance_type="repair",
            priority="medium",
            status="in_progress",
            reported_date=date.today(),
            created_by=self.superuser,
        )
        self.client.force_login(self.superuser)
        resp = self.client.post(
            reverse("asset_update", args=[asset.pk]),
            {
                "asset_tag": asset.asset_tag,
                "name": asset.name,
                "category": self.category.pk,
                "status": "available",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context["form"].errors.get("status"))
        asset.refresh_from_db()
        self.assertEqual(asset.status, "maintenance")
