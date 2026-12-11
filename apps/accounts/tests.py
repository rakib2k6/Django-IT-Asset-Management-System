from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.assets.models import Asset, AssetCategory
from apps.assignments.models import Assignment
from apps.employees.models import Employee

User = get_user_model()


class AuthenticationPhaseTests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="superadmin",
            email="superadmin@example.com",
            first_name="Super",
            last_name="Admin",
            password="StrongPass123!",
        )
        self.normal_user = User.objects.create_user(
            username="normaluser",
            email="normal@example.com",
            first_name="Normal",
            last_name="User",
            password="StrongPass123!",
        )
        self.inactive_user = User.objects.create_user(
            username="inactiveuser",
            email="inactive@example.com",
            first_name="Inactive",
            last_name="User",
            password="StrongPass123!",
            is_active=False,
        )

        self.category = AssetCategory.objects.create(name="Laptop")
        self.employee = Employee.objects.create(
            employee_id="EMP-001",
            first_name="Rahim",
            last_name="Uddin",
            email="rahim.emp@example.com",
            department="IT",
        )
        self.asset = Asset.objects.create(
            asset_tag="LAP-001",
            name="ThinkPad",
            category=self.category,
        )
        self.assignment = Assignment.objects.create(
            employee=self.employee,
            asset=self.asset,
            assigned_date=date.today(),
        )

    def test_superadmin_login_and_dashboard_access(self):
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "superadmin", "password": "StrongPass123!"},
        )
        self.assertRedirects(response, reverse("dashboard"))
        dashboard_response = self.client.get(reverse("dashboard"))
        self.assertEqual(dashboard_response.status_code, 200)

    def test_normal_user_login_success(self):
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "normaluser", "password": "StrongPass123!"},
        )
        self.assertRedirects(response, reverse("dashboard"))

    def test_inactive_user_login_denied(self):
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "inactiveuser", "password": "StrongPass123!"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    def test_invalid_credentials_rejected(self):
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "normaluser", "password": "WrongPassword!"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    def test_logout_redirects_to_login(self):
        self.client.force_login(self.superuser)
        response = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(response, reverse("accounts:login"))

        dashboard_response = self.client.get(reverse("dashboard"))
        self.assertRedirects(
            dashboard_response,
            f"{reverse('accounts:login')}?next={reverse('dashboard')}",
        )

    def test_all_module_views_require_login(self):
        protected_urls = [
            reverse("dashboard"),
            reverse("employee_list"),
            reverse("employee_create"),
            reverse("employee_update", args=[self.employee.pk]),
            reverse("employee_delete", args=[self.employee.pk]),
            reverse("asset_list"),
            reverse("asset_create"),
            reverse("asset_update", args=[self.asset.pk]),
            reverse("asset_delete", args=[self.asset.pk]),
            reverse("assignment_list"),
            reverse("assignment_create"),
            reverse("assignment_update", args=[self.assignment.pk]),
            reverse("assignment_return", args=[self.assignment.pk]),
        ]
        login_url = reverse("accounts:login")
        for url in protected_urls:
            response = self.client.get(url)
            self.assertRedirects(response, f"{login_url}?next={url}")
