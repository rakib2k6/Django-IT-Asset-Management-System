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

    def test_employee_list_filters_pagination_and_detail_view(self):
        from django.contrib.auth.models import Permission

        for i in range(1, 18):
            Employee.objects.create(
                employee_id=f"EMP-PG-{i:02d}",
                first_name=f"User{i}",
                last_name="Staff",
                email=f"user{i}@example.com",
                department="Engineering" if i <= 10 else "HR",
                status="active" if i % 2 == 1 else "inactive",
            )

        self.client.force_login(self.superuser)
        page2 = self.client.get(reverse("employee_list"), {"page": 2})
        self.assertEqual(page2.status_code, 200)
        self.assertEqual(len(page2.context["employees"]), 3)  # 18 total -> 15 on p1, 3 on p2

        filtered = self.client.get(
            reverse("employee_list"),
            {"department": "HR", "status": "inactive"},
        )
        self.assertEqual(filtered.status_code, 200)
        self.assertEqual(filtered.context["total_employees"], 3)

        detail_resp = self.client.get(reverse("employee_detail", args=[self.employee.pk]))
        self.assertEqual(detail_resp.status_code, 200)
        self.assertContains(detail_resp, "MON-901")

        # User with employees.view_employee only does not see Assignment section on employee_detail
        emp_only = User.objects.create_user(
            username="emp_only",
            email="emp_only@example.com",
            password="pass",
        )
        emp_only.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="employees",
                codename="view_employee",
            )
        )
        self.client.force_login(emp_only)
        restricted_detail = self.client.get(reverse("employee_detail", args=[self.employee.pk]))
        self.assertEqual(restricted_detail.status_code, 200)
        self.assertNotContains(restricted_detail, "MON-901")
