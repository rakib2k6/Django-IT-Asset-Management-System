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


class UserManagementPhaseTests(TestCase):
    def setUp(self):
        self.superadmin = User.objects.create_superuser(
            username="superadmin",
            email="superadmin@example.com",
            first_name="Super",
            last_name="Admin",
            password="StrongPass123!",
        )
        self.normal_user = User.objects.create_user(
            username="rahim",
            email="rahim@example.com",
            first_name="Rahim",
            last_name="Uddin",
            password="StrongPass123!",
        )

    def test_superadmin_can_view_user_list_and_search(self):
        self.client.force_login(self.superadmin)
        response = self.client.get(reverse("accounts:user_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "rahim")
        self.assertNotContains(response, "superadmin@example.com")

        search_response = self.client.get(reverse("accounts:user_list"), {"q": "rahim"})
        self.assertContains(search_response, "rahim@example.com")

    def test_normal_user_cannot_access_user_management(self):
        self.client.force_login(self.normal_user)
        urls = [
            reverse("accounts:user_list"),
            reverse("accounts:user_create"),
            reverse("accounts:user_update", args=[self.normal_user.pk]),
            reverse("accounts:user_deactivate", args=[self.normal_user.pk]),
            reverse("accounts:user_activate", args=[self.normal_user.pk]),
            reverse("accounts:user_password_reset", args=[self.normal_user.pk]),
        ]
        for url in urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 403, f"Expected 403 for {url}")

    def test_create_normal_user_forces_non_privileged_flags_and_hashes_password(self):
        self.client.force_login(self.superadmin)
        response = self.client.post(
            reverse("accounts:user_create"),
            {
                "username": "karim",
                "email": "karim@example.com",
                "first_name": "Karim",
                "last_name": "Ahmed",
                "password1": "ComplexPass987!",
                "password2": "ComplexPass987!",
                "is_active": "True",
                "is_superuser": "True",
                "is_staff": "True",
            },
        )
        self.assertRedirects(response, reverse("accounts:user_list"))

        created = User.objects.get(username="karim")
        self.assertFalse(created.is_superuser)
        self.assertFalse(created.is_staff)
        self.assertTrue(created.is_active)
        self.assertNotEqual(created.password, "ComplexPass987!")
        self.assertTrue(created.check_password("ComplexPass987!"))

    def test_create_user_validates_unique_username_and_email(self):
        self.client.force_login(self.superadmin)
        response = self.client.post(
            reverse("accounts:user_create"),
            {
                "username": "RAHIM",
                "email": "RAHIM@example.com",
                "first_name": "Duplicate",
                "last_name": "User",
                "password1": "ComplexPass987!",
                "password2": "ComplexPass987!",
                "is_active": "True",
            },
        )
        self.assertEqual(response.status_code, 200)
        form = response.context["form"]
        self.assertIn("username", form.errors)
        self.assertIn("email", form.errors)

    def test_edit_normal_user_updates_profile_and_status(self):
        self.client.force_login(self.superadmin)
        response = self.client.post(
            reverse("accounts:user_update", args=[self.normal_user.pk]),
            {
                "username": "rahim_updated",
                "email": "rahim.new@example.com",
                "first_name": "Md Rahim",
                "last_name": "Khan",
                "is_active": "False",
                "is_superuser": "True",
                "is_staff": "True",
            },
        )
        self.assertRedirects(response, reverse("accounts:user_list"))
        self.normal_user.refresh_from_db()
        self.assertEqual(self.normal_user.username, "rahim_updated")
        self.assertEqual(self.normal_user.email, "rahim.new@example.com")
        self.assertFalse(self.normal_user.is_active)
        self.assertFalse(self.normal_user.is_superuser)
        self.assertFalse(self.normal_user.is_staff)

    def test_deactivate_and_activate_normal_user(self):
        self.client.force_login(self.superadmin)
        get_deactivate = self.client.get(
            reverse("accounts:user_deactivate", args=[self.normal_user.pk])
        )
        self.assertEqual(get_deactivate.status_code, 200)

        post_deactivate = self.client.post(
            reverse("accounts:user_deactivate", args=[self.normal_user.pk])
        )
        self.assertRedirects(post_deactivate, reverse("accounts:user_list"))
        self.normal_user.refresh_from_db()
        self.assertFalse(self.normal_user.is_active)

        post_activate = self.client.post(
            reverse("accounts:user_activate", args=[self.normal_user.pk])
        )
        self.assertRedirects(post_activate, reverse("accounts:user_list"))
        self.normal_user.refresh_from_db()
        self.assertTrue(self.normal_user.is_active)

    def test_superadmin_can_reset_normal_user_password(self):
        self.client.force_login(self.superadmin)
        get_response = self.client.get(
            reverse("accounts:user_password_reset", args=[self.normal_user.pk])
        )
        self.assertEqual(get_response.status_code, 200)
        self.assertNotContains(get_response, self.normal_user.password)

        post_response = self.client.post(
            reverse("accounts:user_password_reset", args=[self.normal_user.pk]),
            {
                "new_password1": "NewSecretPass456!",
                "new_password2": "NewSecretPass456!",
            },
        )
        self.assertRedirects(post_response, reverse("accounts:user_list"))
        self.normal_user.refresh_from_db()
        self.assertTrue(self.normal_user.check_password("NewSecretPass456!"))
        self.assertFalse(self.normal_user.check_password("StrongPass123!"))

    def test_superuser_cannot_be_targeted_by_normal_user_views(self):
        self.client.force_login(self.superadmin)
        response = self.client.get(
            reverse("accounts:user_update", args=[self.superadmin.pk])
        )
        self.assertEqual(response.status_code, 404)
