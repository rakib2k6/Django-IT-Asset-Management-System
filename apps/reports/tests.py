from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse

from apps.assets.models import Asset, AssetCategory
from apps.assignments.models import Assignment
from apps.employees.models import Employee

User = get_user_model()


class ReportsFoundationPhaseTests(TestCase):
    def setUp(self):
        self.superadmin = User.objects.create_superuser(
            username="superadmin_rep",
            email="superadmin_rep@example.com",
            first_name="Super",
            last_name="Admin",
            password="Pass123!",
        )
        self.normal_user = User.objects.create_user(
            username="normal_rep",
            email="normal_rep@example.com",
            first_name="Normal",
            last_name="User",
            password="Pass123!",
        )

    def test_unauthenticated_redirected_from_reports(self):
        url = reverse("reports:dashboard")
        response = self.client.get(url)
        self.assertRedirects(response, f"{reverse('accounts:login')}?next={url}")

    def test_superadmin_can_access_reports_and_sees_sidebar_link(self):
        self.client.force_login(self.superadmin)
        response = self.client.get(reverse("reports:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse("reports:dashboard"))

    def test_normal_user_blocked_without_reports_permission(self):
        self.client.force_login(self.normal_user)
        response = self.client.get(reverse("reports:dashboard"))
        self.assertEqual(response.status_code, 403)

    def test_normal_user_with_reports_permission_can_enter_reports_and_assign_via_form(self):
        self.client.force_login(self.superadmin)
        assign_resp = self.client.post(
            reverse("accounts:user_permissions", args=[self.normal_user.pk]),
            {"permissions": ["reports.view_reports"]},
        )
        self.assertRedirects(assign_resp, reverse("accounts:user_list"))

        self.client.force_login(self.normal_user)
        response = self.client.get(reverse("reports:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse("reports:dashboard"))


class ReportsDashboardPhaseTests(TestCase):
    def setUp(self):
        self.superadmin = User.objects.create_superuser(
            username="super_dash",
            email="super_dash@example.com",
            first_name="Super",
            last_name="Dash",
            password="Pass123!",
        )
        self.emp_only_user = User.objects.create_user(
            username="emp_rep_user",
            email="emp_rep@example.com",
            first_name="Emp",
            last_name="Rep",
            password="Pass123!",
        )
        self.reports_only_user = User.objects.create_user(
            username="rep_only",
            email="rep_only@example.com",
            first_name="Rep",
            last_name="Only",
            password="Pass123!",
        )

        cat = AssetCategory.objects.create(name="Laptop")
        emp = Employee.objects.create(
            employee_id="EMP-01",
            first_name="Rahim",
            last_name="Khan",
            email="rahim@example.com",
            department="IT",
        )
        asset = Asset.objects.create(asset_tag="LAP-01", name="MacBook", category=cat)
        Assignment.objects.create(employee=emp, asset=asset, assigned_date=date.today())

        view_reports = Permission.objects.get(
            content_type__app_label="reports", codename="view_reports"
        )
        view_employee = Permission.objects.get(
            content_type__app_label="employees", codename="view_employee"
        )
        self.reports_only_user.user_permissions.set([view_reports])
        self.emp_only_user.user_permissions.set([view_reports, view_employee])

    def test_dashboard_shows_only_permitted_module_cards(self):
        self.client.force_login(self.emp_only_user)
        resp = self.client.get(reverse("reports:dashboard"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Employee Reports")
        self.assertNotContains(resp, "Asset Reports")
        self.assertNotContains(resp, "Assignment Reports")
        self.assertIsNotNone(resp.context["employee_stats"])
        self.assertIsNone(resp.context["asset_stats"])
        self.assertIsNone(resp.context["assignment_stats"])

    def test_dashboard_without_module_permissions_omits_all_module_counts(self):
        self.client.force_login(self.reports_only_user)
        resp = self.client.get(reverse("reports:dashboard"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Limited Report Access")
        self.assertIsNone(resp.context["employee_stats"])
        self.assertIsNone(resp.context["asset_stats"])
        self.assertIsNone(resp.context["assignment_stats"])
