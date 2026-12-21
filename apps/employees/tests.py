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


class EmployeeDeactivationAndDetailTests(TestCase):
    def setUp(self):
        from django.contrib.auth.models import Permission

        self.superuser = User.objects.create_superuser(
            username="emp_phase3_admin",
            email="emp_phase3_admin@example.com",
            first_name="Phase3",
            last_name="Admin",
            password="pass",
        )
        self.hr_user = User.objects.create_user(
            username="hr_operator",
            email="hr_op@example.com",
            password="pass",
        )
        self.hr_user.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="employees",
                codename="view_employee",
            ),
            Permission.objects.get(
                content_type__app_label="employees",
                codename="change_employee",
            ),
            Permission.objects.get(
                content_type__app_label="assignments",
                codename="view_assignment",
            ),
        )
        self.category = AssetCategory.objects.create(name="Workstations")
        self.asset1 = Asset.objects.create(
            asset_tag="WKS-301",
            name="Precision 3660",
            category=self.category,
            status="assigned",
        )
        self.asset2 = Asset.objects.create(
            asset_tag="WKS-302",
            name="Dell P2723DE",
            category=self.category,
            status="available",
        )
        self.emp = Employee.objects.create(
            employee_id="EMP-301",
            first_name="Tareq",
            last_name="Rahman",
            email="tareq301@example.com",
            department="Finance",
            status="active",
        )
        self.active_assignment = Assignment.objects.create(
            employee=self.emp,
            asset=self.asset1,
            assigned_date=date(2026, 2, 1),
            notes="Primary workstation",
        )
        self.returned_assignment = Assignment.objects.create(
            employee=self.emp,
            asset=self.asset2,
            assigned_date=date(2026, 1, 5),
            return_date=date(2026, 1, 20),
            notes="Temporary display",
        )

    def test_employee_with_active_assignment_cannot_be_deactivated_and_shows_asset(self):
        from apps.activity_logs.models import AuditLog

        self.client.force_login(self.hr_user)
        resp = self.client.post(
            reverse("employee_update", args=[self.emp.pk]),
            {
                "employee_id": self.emp.employee_id,
                "first_name": self.emp.first_name,
                "last_name": self.emp.last_name,
                "email": self.emp.email,
                "phone": "",
                "department": self.emp.department,
                "status": "inactive",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "WKS-301")
        self.assertContains(resp, "Precision 3660")
        self.assertContains(resp, "asset return")
        self.emp.refresh_from_db()
        self.assertEqual(self.emp.status, "active")
        self.assertFalse(
            AuditLog.objects.filter(
                module="Employee", action=AuditLog.ACTION_UPDATE, object_id=self.emp.pk
            ).exists()
        )

        # Model-level full_clean() enforces the same protection outside forms too
        self.emp.status = "inactive"
        with self.assertRaises(Exception):
            self.emp.full_clean()

    def test_employee_can_be_deactivated_after_returns_and_historical_does_not_block(self):
        from apps.activity_logs.models import AuditLog
        from apps.assignments.services import return_assignment_atomic

        return_assignment_atomic(
            self.active_assignment.pk,
            user=self.superuser,
            return_date=date(2026, 2, 15),
        )
        self.client.force_login(self.hr_user)
        resp = self.client.post(
            reverse("employee_update", args=[self.emp.pk]),
            {
                "employee_id": self.emp.employee_id,
                "first_name": self.emp.first_name,
                "last_name": self.emp.last_name,
                "email": self.emp.email,
                "phone": "",
                "department": self.emp.department,
                "status": "inactive",
            },
        )
        self.assertRedirects(resp, reverse("employee_list"))
        self.emp.refresh_from_db()
        self.assertEqual(self.emp.status, "inactive")
        # Both historical assignments remain intact and unchanged
        self.assertEqual(self.emp.assignments.count(), 2)
        self.assertEqual(self.emp.assignments.filter(return_date__isnull=False).count(), 2)
        emp_log = AuditLog.objects.filter(
            module="Employee", action=AuditLog.ACTION_UPDATE, object_id=self.emp.pk
        ).get()
        self.assertEqual(emp_log.changes["status"], {"old": "Active", "new": "Inactive"})

    def test_employee_detail_active_returned_and_total_counts_accurate(self):
        self.client.force_login(self.hr_user)
        detail = self.client.get(reverse("employee_detail", args=[self.emp.pk]))
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.context["active_assignments_count"], 1)
        self.assertEqual(detail.context["returned_assignments_count"], 1)
        self.assertEqual(detail.context["total_assignments_count"], 2)
        self.assertContains(detail, "Currently Assigned Assets")
        self.assertContains(detail, "Returned Assignments")
        self.assertContains(detail, "Total Historical Assignments")
