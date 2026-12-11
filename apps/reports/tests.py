from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse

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
