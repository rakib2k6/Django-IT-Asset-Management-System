from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.assets.models import Asset, AssetCategory
from apps.assignments.models import Assignment

from .models import Employee

User = get_user_model()


class EmployeeBugFixTests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="emp_admin",
            email="emp_admin@example.com",
            first_name="Emp",
            last_name="Admin",
            password="pass",
        )
        self.employee = Employee.objects.create(
            employee_id="EMP-901",
            first_name="Nadia",
            last_name="Karim",
            email="nadia@example.com",
            department="Finance",
        )
        self.category = AssetCategory.objects.create(name="Monitor")
        self.asset = Asset.objects.create(
            asset_tag="MON-901",
            name="Dell U2422H",
            category=self.category,
            status="assigned",
        )
        Assignment.objects.create(
            employee=self.employee,
            asset=self.asset,
            assigned_date=date.today(),
        )

    def test_delete_protected_employee_redirects_with_error_message(self):
        self.client.force_login(self.superuser)
        resp = self.client.post(
            reverse("employee_delete", args=[self.employee.pk]),
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(Employee.objects.filter(pk=self.employee.pk).exists())
        self.assertContains(resp, "Cannot delete employee")
