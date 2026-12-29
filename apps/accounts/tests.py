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
        self.assertRedirects(response, reverse("accounts:no_access"))

        from django.contrib.auth.models import Permission

        dash_perm = Permission.objects.get(
            content_type__app_label="accounts", codename="view_dashboard"
        )
        self.normal_user.user_permissions.add(dash_perm)
        self.client.post(reverse("accounts:logout"))

        dash_response = self.client.post(
            reverse("accounts:login"),
            {"username": "normaluser", "password": "StrongPass123!"},
        )
        self.assertRedirects(dash_response, reverse("dashboard"))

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
            reverse("assignment_delete", args=[self.assignment.pk]),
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
        self.assertRedirects(
            response,
            reverse("accounts:user_permissions", args=[User.objects.get(username="karim").pk]),
        )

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


class IndividualPermissionManagementPhaseTests(TestCase):
    def setUp(self):
        self.superadmin = User.objects.create_superuser(
            username="superadmin",
            email="superadmin@example.com",
            first_name="Super",
            last_name="Admin",
            password="StrongPass123!",
        )
        self.rahim = User.objects.create_user(
            username="rahim",
            email="rahim@example.com",
            first_name="Rahim",
            last_name="Uddin",
            password="StrongPass123!",
        )

    def test_required_permissions_exist_in_database(self):
        from django.contrib.auth.models import Permission

        expected = {
            ("accounts", "view_dashboard"),
            ("employees", "view_employee"),
            ("employees", "add_employee"),
            ("employees", "change_employee"),
            ("employees", "delete_employee"),
            ("assets", "view_asset"),
            ("assets", "add_asset"),
            ("assets", "change_asset"),
            ("assets", "delete_asset"),
            ("assignments", "view_assignment"),
            ("assignments", "add_assignment"),
            ("assignments", "change_assignment"),
            ("assignments", "delete_assignment"),
        }
        actual = set(
            Permission.objects.filter(
                content_type__app_label__in=["accounts", "employees", "assets", "assignments"]
            ).values_list("content_type__app_label", "codename")
        )
        self.assertTrue(expected.issubset(actual))

    def test_superadmin_can_assign_and_update_individual_permissions(self):
        self.client.force_login(self.superadmin)

        # Rahim example: Dashboard View, Employees View, Assets View+Add+Edit, Assignments View
        selected = [
            "accounts.view_dashboard",
            "employees.view_employee",
            "assets.view_asset",
            "assets.add_asset",
            "assets.change_asset",
            "assignments.view_assignment",
        ]
        response = self.client.post(
            reverse("accounts:user_permissions", args=[self.rahim.pk]),
            {"permissions": selected},
        )
        self.assertRedirects(response, reverse("accounts:user_list"))

        self.rahim = User.objects.get(pk=self.rahim.pk)
        for perm in selected:
            self.assertTrue(self.rahim.has_perm(perm), f"Missing {perm}")
        self.assertFalse(self.rahim.has_perm("assets.delete_asset"))
        self.assertFalse(self.rahim.has_perm("employees.add_employee"))

        # Update permissions later (clear to only Assets View)
        update_response = self.client.post(
            reverse("accounts:user_permissions", args=[self.rahim.pk]),
            {"permissions": ["assets.view_asset"]},
        )
        self.assertRedirects(update_response, reverse("accounts:user_list"))

        self.rahim = User.objects.get(pk=self.rahim.pk)
        self.assertTrue(self.rahim.has_perm("assets.view_asset"))
        self.assertFalse(self.rahim.has_perm("accounts.view_dashboard"))
        self.assertFalse(self.rahim.has_perm("assets.add_asset"))

    def test_permission_form_rejects_add_edit_delete_without_view(self):
        self.client.force_login(self.superadmin)
        for bad_perm in [
            "employees.add_employee",
            "assets.change_asset",
            "assignments.delete_assignment",
        ]:
            response = self.client.post(
                reverse("accounts:user_permissions", args=[self.rahim.pk]),
                {"permissions": [bad_perm]},
            )
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.context["form"].errors)
            self.rahim = User.objects.get(pk=self.rahim.pk)
            self.assertFalse(self.rahim.has_perm(bad_perm))

    def test_permission_form_rejects_user_management_permissions(self):
        self.client.force_login(self.superadmin)
        response = self.client.post(
            reverse("accounts:user_permissions", args=[self.rahim.pk]),
            {"permissions": ["accounts.view_user", "accounts.change_user"]},
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
        self.rahim = User.objects.get(pk=self.rahim.pk)
        self.assertFalse(self.rahim.has_perm("accounts.view_user"))
        self.assertFalse(self.rahim.has_perm("accounts.change_user"))

    def test_normal_user_cannot_access_user_permissions_view(self):
        self.client.force_login(self.rahim)
        response = self.client.get(
            reverse("accounts:user_permissions", args=[self.rahim.pk])
        )
        self.assertEqual(response.status_code, 403)


class BackendAccessControlPhaseTests(TestCase):
    def setUp(self):
        self.superadmin = User.objects.create_superuser(
            username="superadmin",
            email="superadmin@example.com",
            first_name="Super",
            last_name="Admin",
            password="StrongPass123!",
        )
        self.normal_user = User.objects.create_user(
            username="normal_test",
            email="normal_test@example.com",
            first_name="Normal",
            last_name="Tester",
            password="StrongPass123!",
        )
        self.category = AssetCategory.objects.create(name="Desktop")
        self.employee = Employee.objects.create(
            employee_id="EMP-101",
            first_name="Karim",
            last_name="Hasan",
            email="karim.emp@example.com",
            department="Finance",
        )
        self.asset = Asset.objects.create(
            asset_tag="DESK-101",
            name="OptiPlex",
            category=self.category,
            status="available",
        )
        self.asset_for_assignment = Asset.objects.create(
            asset_tag="DESK-102",
            name="ProDesk",
            category=self.category,
            status="assigned",
        )
        self.assignment = Assignment.objects.create(
            employee=self.employee,
            asset=self.asset_for_assignment,
            assigned_date=date.today(),
        )

    def _grant(self, user, *perm_strings):
        from django.contrib.auth.models import Permission

        perms = []
        for perm_str in perm_strings:
            app_label, codename = perm_str.split(".")
            perms.append(
                Permission.objects.get(
                    content_type__app_label=app_label, codename=codename
                )
            )
        user.user_permissions.set(perms)

    def test_dashboard_access_control(self):
        self.client.force_login(self.normal_user)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 403)

        self._grant(self.normal_user, "accounts.view_dashboard")
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)

    def test_employee_module_access_control(self):
        self.client.force_login(self.normal_user)
        self.assertEqual(self.client.get(reverse("employee_list")).status_code, 403)
        self.assertEqual(self.client.get(reverse("employee_create")).status_code, 403)
        self.assertEqual(
            self.client.get(reverse("employee_update", args=[self.employee.pk])).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(reverse("employee_delete", args=[self.employee.pk])).status_code,
            403,
        )

        # Grant View only
        self._grant(self.normal_user, "employees.view_employee")
        self.assertEqual(self.client.get(reverse("employee_list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("employee_create")).status_code, 403)
        self.assertEqual(
            self.client.get(reverse("employee_update", args=[self.employee.pk])).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(reverse("employee_delete", args=[self.employee.pk])).status_code,
            403,
        )

        # Grant Add + Edit + Delete
        self._grant(
            self.normal_user,
            "employees.view_employee",
            "employees.add_employee",
            "employees.change_employee",
            "employees.delete_employee",
        )
        create_resp = self.client.post(
            reverse("employee_create"),
            {
                "employee_id": "EMP-102",
                "first_name": "Hasan",
                "last_name": "Ali",
                "email": "hasan.emp@example.com",
                "department": "HR",
                "status": "active",
            },
        )
        self.assertRedirects(create_resp, reverse("employee_list"))
        new_emp = Employee.objects.get(employee_id="EMP-102")

        edit_resp = self.client.post(
            reverse("employee_update", args=[new_emp.pk]),
            {
                "employee_id": "EMP-102",
                "first_name": "Hasan",
                "last_name": "Updated",
                "email": "hasan.emp@example.com",
                "department": "IT",
                "status": "active",
            },
        )
        self.assertRedirects(edit_resp, reverse("employee_list"))
        new_emp.refresh_from_db()
        self.assertEqual(new_emp.last_name, "Updated")

        del_resp = self.client.post(reverse("employee_delete", args=[new_emp.pk]))
        self.assertRedirects(del_resp, reverse("employee_list"))
        self.assertFalse(Employee.objects.filter(pk=new_emp.pk).exists())

    def test_asset_module_access_control(self):
        self.client.force_login(self.normal_user)
        self.assertEqual(self.client.get(reverse("asset_list")).status_code, 403)

        self._grant(self.normal_user, "assets.view_asset")
        self.assertEqual(self.client.get(reverse("asset_list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("asset_create")).status_code, 403)
        self.assertEqual(
            self.client.get(reverse("asset_update", args=[self.asset.pk])).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(reverse("asset_delete", args=[self.asset.pk])).status_code,
            403,
        )

        self._grant(
            self.normal_user,
            "assets.view_asset",
            "assets.add_asset",
            "assets.change_asset",
            "assets.delete_asset",
        )
        create_resp = self.client.post(
            reverse("asset_create"),
            {
                "asset_tag": "DESK-999",
                "name": "Temp Asset",
                "category": self.category.pk,
                "status": "available",
            },
        )
        self.assertRedirects(create_resp, reverse("asset_list"))
        new_asset = Asset.objects.get(asset_tag="DESK-999")

        edit_resp = self.client.post(
            reverse("asset_update", args=[new_asset.pk]),
            {
                "asset_tag": "DESK-999",
                "name": "Temp Asset Updated",
                "category": self.category.pk,
                "status": "maintenance",
            },
        )
        self.assertRedirects(edit_resp, reverse("asset_list"))
        new_asset.refresh_from_db()
        self.assertEqual(new_asset.status, "maintenance")

        del_resp = self.client.post(reverse("asset_delete", args=[new_asset.pk]))
        self.assertRedirects(del_resp, reverse("asset_list"))
        self.assertFalse(Asset.objects.filter(pk=new_asset.pk).exists())

    def test_assignment_module_access_control_including_return_and_delete(self):
        self.client.force_login(self.normal_user)
        self.assertEqual(self.client.get(reverse("assignment_list")).status_code, 403)

        # View only -> Add, Edit, Return, Delete all blocked with 403
        self._grant(self.normal_user, "assignments.view_assignment")
        self.assertEqual(self.client.get(reverse("assignment_list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("assignment_create")).status_code, 403)
        self.assertEqual(
            self.client.get(reverse("assignment_update", args=[self.assignment.pk])).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(reverse("assignment_return", args=[self.assignment.pk])).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(reverse("assignment_delete", args=[self.assignment.pk])).status_code,
            403,
        )

        # Grant Add + Change -> Create, Edit, Return work; Delete still 403
        self._grant(
            self.normal_user,
            "assignments.view_assignment",
            "assignments.add_assignment",
            "assignments.change_assignment",
        )
        create_resp = self.client.post(
            reverse("assignment_create"),
            {
                "employee": self.employee.pk,
                "asset": self.asset.pk,
                "assigned_date": date.today().isoformat(),
                "notes": "Issued to Karim",
            },
        )
        self.assertRedirects(create_resp, reverse("assignment_list"))
        created_assign = Assignment.objects.get(asset=self.asset)
        self.asset.refresh_from_db()
        self.assertEqual(self.asset.status, "assigned")

        # Update allowed
        update_resp = self.client.post(
            reverse("assignment_update", args=[created_assign.pk]),
            {
                "employee": self.employee.pk,
                "asset": self.asset.pk,
                "assigned_date": date.today().isoformat(),
                "notes": "Updated note",
            },
        )
        self.assertRedirects(update_resp, reverse("assignment_list"))

        # Return allowed (checks change_assignment)
        return_resp = self.client.post(
            reverse("assignment_return", args=[created_assign.pk])
        )
        self.assertRedirects(return_resp, reverse("assignment_list"))
        created_assign.refresh_from_db()
        self.asset.refresh_from_db()
        self.assertIsNotNone(created_assign.return_date)
        self.assertEqual(self.asset.status, "available")

        # Delete still 403 without delete_assignment
        self.assertEqual(
            self.client.post(reverse("assignment_delete", args=[created_assign.pk])).status_code,
            403,
        )

        # Grant Delete and delete active assignment -> restores asset to available
        self._grant(
            self.normal_user,
            "assignments.view_assignment",
            "assignments.delete_assignment",
        )
        del_resp = self.client.post(
            reverse("assignment_delete", args=[self.assignment.pk])
        )
        self.assertRedirects(del_resp, reverse("assignment_list"))
        self.assertFalse(Assignment.objects.filter(pk=self.assignment.pk).exists())
        self.asset_for_assignment.refresh_from_db()
        self.assertEqual(self.asset_for_assignment.status, "available")

    def test_normal_user_cannot_access_django_admin(self):
        self.client.force_login(self.normal_user)
        response = self.client.get(reverse("admin:index"))
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "Access Denied", status_code=403)

        # Even attempting admin login as normal user fails
        self.client.post(reverse("accounts:logout"))
        admin_login_resp = self.client.post(
            reverse("admin:login"),
            {"username": "normal_test", "password": "StrongPass123!"},
        )
        self.assertEqual(admin_login_resp.status_code, 200)
        self.assertFalse(admin_login_resp.wsgi_request.user.is_authenticated)

    def test_superadmin_can_access_django_admin(self):
        self.client.force_login(self.superadmin)
        response = self.client.get(reverse("admin:index"))
        self.assertEqual(response.status_code, 200)

    def test_permission_updated_by_admin_takes_effect_immediately(self):
        self.client.force_login(self.normal_user)
        self.assertEqual(self.client.get(reverse("asset_list")).status_code, 403)

        # Admin updates permissions in another client session
        admin_client = self.client_class()
        admin_client.force_login(self.superadmin)
        admin_client.post(
            reverse("accounts:user_permissions", args=[self.normal_user.pk]),
            {"permissions": ["assets.view_asset"]},
        )

        # Normal user's next request immediately succeeds
        self.assertEqual(self.client.get(reverse("asset_list")).status_code, 200)


class UserInterfacePhaseTests(TestCase):
    def setUp(self):
        self.superadmin = User.objects.create_superuser(
            username="superadmin",
            email="superadmin@example.com",
            first_name="Super",
            last_name="Admin",
            password="StrongPass123!",
        )
        self.rahim = User.objects.create_user(
            username="rahim",
            email="rahim@example.com",
            first_name="Rahim",
            last_name="Uddin",
            password="StrongPass123!",
        )
        self.asset_viewer = User.objects.create_user(
            username="viewer",
            email="viewer@example.com",
            first_name="Asset",
            last_name="Viewer",
            password="StrongPass123!",
        )

        self.category = AssetCategory.objects.create(name="Laptop")
        self.employee = Employee.objects.create(
            employee_id="EMP-501",
            first_name="Sadia",
            last_name="Khan",
            email="sadia@example.com",
            department="HR",
        )
        self.asset = Asset.objects.create(
            asset_tag="LAP-501",
            name="EliteBook",
            category=self.category,
            status="assigned",
        )
        self.assignment = Assignment.objects.create(
            employee=self.employee,
            asset=self.asset,
            assigned_date=date.today(),
        )

        from django.contrib.auth.models import Permission

        def grant(user, *perm_strings):
            perms = [
                Permission.objects.get(
                    content_type__app_label=p.split(".")[0],
                    codename=p.split(".")[1],
                )
                for p in perm_strings
            ]
            user.user_permissions.set(perms)

        grant(
            self.rahim,
            "accounts.view_dashboard",
            "employees.view_employee",
            "assets.view_asset",
            "assets.add_asset",
            "assets.change_asset",
            "assignments.view_assignment",
        )
        grant(self.asset_viewer, "assets.view_asset")

    def test_superadmin_sees_all_navigation_username_and_logout(self):
        self.client.force_login(self.superadmin)
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "superadmin")
        self.assertContains(response, reverse("accounts:logout"), count=1)
        self.assertContains(response, reverse("accounts:user_list"))
        self.assertContains(response, reverse("admin:index"))
        self.assertContains(response, reverse("employee_list"))
        self.assertContains(response, reverse("asset_list"))
        self.assertContains(response, reverse("assignment_list"))

    def test_rahim_sees_only_permitted_links_and_action_buttons(self):
        self.client.force_login(self.rahim)

        # Dashboard: shows username & logout, hides User Management & Django Admin
        dash_resp = self.client.get(reverse("dashboard"))
        self.assertEqual(dash_resp.status_code, 200)
        self.assertContains(dash_resp, "rahim")
        self.assertContains(dash_resp, reverse("accounts:logout"))
        self.assertNotContains(dash_resp, reverse("accounts:user_list"))
        self.assertNotContains(dash_resp, reverse("admin:index"))
        self.assertContains(dash_resp, reverse("asset_list"))
        self.assertNotContains(dash_resp, reverse("employee_create"))
        self.assertNotContains(dash_resp, reverse("assignment_create"))

        # Employees: view only -> no Add/Edit/Delete buttons
        emp_resp = self.client.get(reverse("employee_list"))
        self.assertEqual(emp_resp.status_code, 200)
        self.assertNotContains(emp_resp, reverse("employee_create"))
        self.assertNotContains(emp_resp, reverse("employee_update", args=[self.employee.pk]))
        self.assertNotContains(emp_resp, reverse("employee_delete", args=[self.employee.pk]))

        # Assets: view + add + edit -> Add & Edit shown, Delete hidden
        asset_resp = self.client.get(reverse("asset_list"))
        self.assertEqual(asset_resp.status_code, 200)
        self.assertContains(asset_resp, reverse("asset_create"))
        self.assertContains(asset_resp, reverse("asset_update", args=[self.asset.pk]))
        self.assertNotContains(asset_resp, reverse("asset_delete", args=[self.asset.pk]))

        # Assignments: view only -> Add, Edit, Return, Delete all hidden
        assign_resp = self.client.get(reverse("assignment_list"))
        self.assertEqual(assign_resp.status_code, 200)
        self.assertNotContains(assign_resp, reverse("assignment_create"))
        self.assertNotContains(assign_resp, reverse("assignment_update", args=[self.assignment.pk]))
        self.assertNotContains(assign_resp, reverse("assignment_return", args=[self.assignment.pk]))
        self.assertNotContains(assign_resp, reverse("assignment_delete", args=[self.assignment.pk]))

    def test_asset_only_user_login_lands_on_asset_list_with_minimal_sidebar(self):
        login_resp = self.client.post(
            reverse("accounts:login"),
            {"username": "viewer", "password": "StrongPass123!"},
        )
        self.assertRedirects(login_resp, reverse("asset_list"))

        asset_resp = self.client.get(reverse("asset_list"))
        self.assertEqual(asset_resp.status_code, 200)
        self.assertContains(asset_resp, reverse("asset_list"))
        self.assertNotContains(asset_resp, reverse("employee_list"))
        self.assertNotContains(asset_resp, reverse("assignment_list"))
        self.assertNotContains(asset_resp, reverse("accounts:user_list"))
        self.assertNotContains(asset_resp, reverse("admin:index"))

    def test_enterprise_sidebar_active_links_and_shared_css(self):
        import re

        self.client.force_login(self.superadmin)
        cases = [
            (reverse("dashboard"), reverse("dashboard")),
            (reverse("employee_list"), reverse("employee_list")),
            (reverse("employee_create"), reverse("employee_list")),
            (reverse("asset_list"), reverse("asset_list")),
            (reverse("asset_create"), reverse("asset_list")),
            (reverse("assignment_list"), reverse("assignment_list")),
            (reverse("assignment_create"), reverse("assignment_list")),
            (reverse("maintenance:maintenance_list"), reverse("maintenance:maintenance_list")),
            (reverse("vendors:vendor_list"), reverse("vendors:vendor_list")),
            (reverse("vendors:purchase_list"), reverse("vendors:vendor_list")),
            (reverse("reports:dashboard"), reverse("reports:dashboard")),
            (reverse("reports:summary"), reverse("reports:dashboard")),
            (reverse("reports:employee_report"), reverse("reports:dashboard")),
            (reverse("reports:asset_report"), reverse("reports:dashboard")),
            (reverse("reports:assignment_report"), reverse("reports:dashboard")),
            (reverse("activity_logs:list"), reverse("activity_logs:list")),
            (reverse("accounts:user_list"), reverse("accounts:user_list")),
        ]
        active_pattern = re.compile(
            r'<a\s+href="([^"]+)"[^>]*class="[^"]*sidebar-(?:sub)?link[^"]*\bactive\b[^"]*"',
            re.DOTALL,
        )

        for url, expected_active_href in cases:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, f"Failed GET {url}")
            html = resp.content.decode("utf-8")
            self.assertIn("css/style.css", html)
            self.assertIn('id="sidebarCollapseBtn"', html)
            self.assertIn('aria-label="Close navigation"', html)
            self.assertIn("Super Administrator", html)
            active_hrefs = active_pattern.findall(html)
            self.assertEqual(
                active_hrefs,
                [expected_active_href],
                f"Unexpected active sidebar link(s) on {url}: {active_hrefs}",
            )

        # Normal user shows Normal User role in sidebar bottom summary
        self.client.force_login(self.rahim)
        rahim_resp = self.client.get(reverse("dashboard"))
        self.assertContains(rahim_resp, "Normal User")


class FinalIntegrationPhaseTests(TestCase):
    def setUp(self):
        self.superadmin = User.objects.create_superuser(
            username="superadmin",
            email="superadmin@example.com",
            first_name="Super",
            last_name="Admin",
            password="StrongPass123!",
        )
        self.category = AssetCategory.objects.create(name="Networking")

    def test_superadmin_end_to_end_existing_modules_still_work(self):
        self.client.force_login(self.superadmin)

        # Create Employee
        self.assertRedirects(
            self.client.post(
                reverse("employee_create"),
                {
                    "employee_id": "EMP-701",
                    "first_name": "Tariq",
                    "last_name": "Mahmud",
                    "email": "tariq@example.com",
                    "department": "IT",
                    "status": "active",
                },
            ),
            reverse("employee_list"),
        )
        employee = Employee.objects.get(employee_id="EMP-701")

        # Create Asset
        self.assertRedirects(
            self.client.post(
                reverse("asset_create"),
                {
                    "asset_tag": "NET-701",
                    "name": "Cisco Switch",
                    "category": self.category.pk,
                    "status": "available",
                },
            ),
            reverse("asset_list"),
        )
        asset = Asset.objects.get(asset_tag="NET-701")

        # Assign Asset -> Return Asset
        self.assertRedirects(
            self.client.post(
                reverse("assignment_create"),
                {
                    "employee": employee.pk,
                    "asset": asset.pk,
                    "assigned_date": date.today().isoformat(),
                    "notes": "Core switch deployment",
                },
            ),
            reverse("assignment_list"),
        )
        assignment = Assignment.objects.get(employee=employee, asset=asset)
        asset.refresh_from_db()
        self.assertEqual(asset.status, "assigned")

        self.assertRedirects(
            self.client.post(reverse("assignment_return", args=[assignment.pk])),
            reverse("assignment_list"),
        )
        asset.refresh_from_db()
        self.assertEqual(asset.status, "available")

        # Dashboard renders updated statistics
        dash_resp = self.client.get(reverse("dashboard"))
        self.assertEqual(dash_resp.status_code, 200)
        self.assertEqual(dash_resp.context["total_employees"], 1)
        self.assertEqual(dash_resp.context["total_assets"], 1)
        self.assertEqual(dash_resp.context["returned_assignments"], 1)

    def test_karim_and_hasan_permission_profiles(self):
        self.client.force_login(self.superadmin)

        # Create Karim and assign: Dashboard View, Employees View+Add+Edit, Assets View, Assignments View+Add
        self.client.post(
            reverse("accounts:user_create"),
            {
                "username": "karim",
                "email": "karim@example.com",
                "first_name": "Karim",
                "last_name": "Rahman",
                "password1": "KarimPass123!",
                "password2": "KarimPass123!",
                "is_active": "True",
            },
        )
        karim = User.objects.get(username="karim")
        self.client.post(
            reverse("accounts:user_permissions", args=[karim.pk]),
            {
                "permissions": [
                    "accounts.view_dashboard",
                    "employees.view_employee",
                    "employees.add_employee",
                    "employees.change_employee",
                    "assets.view_asset",
                    "assignments.view_assignment",
                    "assignments.add_assignment",
                ]
            },
        )

        # Create Hasan and assign: Dashboard View, Employees View, Assets View+Add+Edit+Delete, Assignments View+Add+Edit
        self.client.post(
            reverse("accounts:user_create"),
            {
                "username": "hasan",
                "email": "hasan@example.com",
                "first_name": "Hasan",
                "last_name": "Ali",
                "password1": "HasanPass123!",
                "password2": "HasanPass123!",
                "is_active": "True",
            },
        )
        hasan = User.objects.get(username="hasan")
        self.client.post(
            reverse("accounts:user_permissions", args=[hasan.pk]),
            {
                "permissions": [
                    "accounts.view_dashboard",
                    "employees.view_employee",
                    "assets.view_asset",
                    "assets.add_asset",
                    "assets.change_asset",
                    "assets.delete_asset",
                    "assignments.view_assignment",
                    "assignments.add_assignment",
                    "assignments.change_assignment",
                ]
            },
        )

        # Verify Karim's effective access
        karim_client = self.client_class()
        karim_client.post(
            reverse("accounts:login"),
            {"username": "karim", "password": "KarimPass123!"},
        )
        self.assertEqual(karim_client.get(reverse("dashboard")).status_code, 200)
        self.assertEqual(karim_client.get(reverse("employee_create")).status_code, 200)
        self.assertEqual(karim_client.get(reverse("asset_create")).status_code, 403)
        self.assertEqual(karim_client.get(reverse("assignment_create")).status_code, 200)
        self.assertEqual(karim_client.get(reverse("accounts:user_list")).status_code, 403)
        self.assertEqual(karim_client.get(reverse("admin:index")).status_code, 403)

        # Verify Hasan's effective access
        hasan_client = self.client_class()
        hasan_client.post(
            reverse("accounts:login"),
            {"username": "hasan", "password": "HasanPass123!"},
        )
        self.assertEqual(hasan_client.get(reverse("dashboard")).status_code, 200)
        self.assertEqual(hasan_client.get(reverse("employee_list")).status_code, 200)
        self.assertEqual(hasan_client.get(reverse("employee_create")).status_code, 403)
        self.assertEqual(hasan_client.get(reverse("asset_create")).status_code, 200)
        self.assertEqual(hasan_client.get(reverse("assignment_create")).status_code, 200)

    def test_deactivating_logged_in_user_invalidates_session_access(self):
        user = User.objects.create_user(
            username="session_user",
            email="session@example.com",
            first_name="Session",
            last_name="User",
            password="SessionPass123!",
        )
        from django.contrib.auth.models import Permission

        user.user_permissions.add(
            Permission.objects.get(content_type__app_label="accounts", codename="view_dashboard")
        )

        user_client = self.client_class()
        user_client.force_login(user)
        self.assertEqual(user_client.get(reverse("dashboard")).status_code, 200)

        # Admin deactivates user
        self.client.force_login(self.superadmin)
        self.client.post(reverse("accounts:user_deactivate", args=[user.pk]))

        # Deactivated user's next request is redirected to login
        resp = user_client.get(reverse("dashboard"))
        self.assertRedirects(
            resp, f"{reverse('accounts:login')}?next={reverse('dashboard')}"
        )

    def test_non_superuser_staff_flag_cannot_enter_admin_or_user_management(self):
        staff_non_super = User.objects.create_user(
            username="staffonly",
            email="staffonly@example.com",
            first_name="Staff",
            last_name="Only",
            password="StaffPass123!",
            is_staff=True,
            is_superuser=False,
        )
        self.client.force_login(staff_non_super)
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 403)
        self.assertEqual(self.client.get(reverse("accounts:user_list")).status_code, 403)

    def test_any_password_allowed_without_complexity_restrictions(self):
        self.client.force_login(self.superadmin)
        cases = [
            ("user0", "1234"),       # short & entirely numeric
            ("user1", "password"),   # commonly used password
            ("user2", "user2"),      # identical to username / personal info
            ("user3", "a"),          # single character
        ]
        for username, simple_password in cases:
            resp = self.client.post(
                reverse("accounts:user_create"),
                {
                    "username": username,
                    "email": f"{username}@example.com",
                    "first_name": "Test",
                    "last_name": "User",
                    "password1": simple_password,
                    "password2": simple_password,
                    "is_active": "True",
                },
            )
            created = User.objects.get(username=username)
            self.assertRedirects(
                resp, reverse("accounts:user_permissions", args=[created.pk])
            )
            self.assertTrue(created.check_password(simple_password))

        # Verify mismatched passwords are still rejected
        mismatch_resp = self.client.post(
            reverse("accounts:user_create"),
            {
                "username": "mismatch_user",
                "email": "mismatch@example.com",
                "first_name": "Test",
                "last_name": "User",
                "password1": "1234",
                "password2": "5678",
                "is_active": "True",
            },
        )
        self.assertEqual(mismatch_resp.status_code, 200)
        self.assertIn("password2", mismatch_resp.context["form"].errors)

        # Verify password reset rejects weak passwords now that AUTH_PASSWORD_VALIDATORS is enabled
        target = User.objects.get(username="user0")
        weak_reset = self.client.post(
            reverse("accounts:user_password_reset", args=[target.pk]),
            {"new_password1": "99", "new_password2": "99"},
        )
        self.assertEqual(weak_reset.status_code, 200)
        self.assertIn("new_password2", weak_reset.context["form"].errors)

        # Verify strong password reset succeeds
        strong_reset = self.client.post(
            reverse("accounts:user_password_reset", args=[target.pk]),
            {"new_password1": "SecurePass!2026", "new_password2": "SecurePass!2026"},
        )
        self.assertRedirects(strong_reset, reverse("accounts:user_list"))
        target.refresh_from_db()
        self.assertTrue(target.check_password("SecurePass!2026"))

        # Verify create form loads cleanly
        form_resp = self.client.get(reverse("accounts:user_create"))
        self.assertEqual(form_resp.status_code, 200)

    def test_health_check_and_login_rate_limiting(self):
        from django.core.cache import cache

        cache.clear()
        health = self.client.get(reverse("health_check"))
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json(), {"status": "ok", "database": "ok"})

        self.client.logout()
        login_url = reverse("accounts:login")
        for _ in range(5):
            r = self.client.post(login_url, {"username": "superadmin", "password": "wrong"})
            self.assertEqual(r.status_code, 200)
        locked = self.client.post(login_url, {"username": "superadmin", "password": "wrong"})
        self.assertEqual(locked.status_code, 429)
        self.assertContains(locked, "Too many failed login attempts", status_code=429)
        cache.clear()


class BrowserSessionManagementTests(TestCase):
    def setUp(self):
        from django.contrib.auth.models import Permission
        from django.core.cache import cache

        cache.clear()
        self.superadmin = User.objects.create_superuser(
            username="session_admin",
            email="session_admin@example.com",
            first_name="Session",
            last_name="Admin",
            password="StrongPass123!",
        )
        self.normal_user = User.objects.create_user(
            username="session_normal",
            email="session_normal@example.com",
            first_name="Session",
            last_name="Normal",
            password="StrongPass123!",
        )
        dash_perm = Permission.objects.get(
            content_type__app_label="accounts", codename="view_dashboard"
        )
        self.normal_user.user_permissions.add(dash_perm)

    def test_session_and_csrf_security_settings(self):
        from django.conf import settings

        self.assertTrue(settings.SESSION_COOKIE_HTTPONLY)
        self.assertEqual(settings.SESSION_COOKIE_SAMESITE, "Lax")
        self.assertEqual(settings.SESSION_COOKIE_AGE, 30 * 60)
        self.assertTrue(settings.SESSION_SAVE_EVERY_REQUEST)
        self.assertTrue(settings.SESSION_EXPIRE_AT_BROWSER_CLOSE)
        self.assertTrue(settings.CSRF_COOKIE_HTTPONLY)
        self.assertEqual(settings.CSRF_COOKIE_SAMESITE, "Lax")
        self.assertEqual(
            settings.SECURE_PROXY_SSL_HEADER, ("HTTP_X_FORWARDED_PROTO", "https")
        )

    def test_login_and_csrf_cookie_attributes(self):
        login_page = self.client.get(reverse("accounts:login"))
        self.assertEqual(login_page.status_code, 200)
        csrf_cookie = login_page.cookies.get("csrftoken")
        self.assertIsNotNone(csrf_cookie)
        self.assertTrue(csrf_cookie["httponly"])
        self.assertEqual(csrf_cookie["samesite"], "Lax")

        login_resp = self.client.post(
            reverse("accounts:login"),
            {"username": "session_admin", "password": "StrongPass123!"},
        )
        self.assertRedirects(login_resp, reverse("dashboard"))
        session_cookie = login_resp.cookies.get("sessionid")
        self.assertIsNotNone(session_cookie)
        self.assertTrue(session_cookie["httponly"])
        self.assertEqual(session_cookie["samesite"], "Lax")
        # Browser-close expiry omits persistent max-age
        self.assertEqual(session_cookie["max-age"], "")

    def test_session_key_rotates_on_login(self):
        # Establish an anonymous session before login (session fixation scenario)
        session = self.client.session
        session["pre_login_marker"] = "anon"
        session.save()
        old_session_key = session.session_key
        self.assertIsNotNone(old_session_key)

        login_resp = self.client.post(
            reverse("accounts:login"),
            {"username": "session_admin", "password": "StrongPass123!"},
        )
        self.assertRedirects(login_resp, reverse("dashboard"))
        new_session_key = self.client.session.session_key
        self.assertIsNotNone(new_session_key)
        self.assertNotEqual(old_session_key, new_session_key)

    def test_logout_completely_invalidates_session(self):
        from django.contrib.sessions.models import Session

        self.client.post(
            reverse("accounts:login"),
            {"username": "session_admin", "password": "StrongPass123!"},
        )
        session_key = self.client.session.session_key
        self.assertTrue(Session.objects.filter(session_key=session_key).exists())

        logout_resp = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(logout_resp, reverse("accounts:login"))
        self.assertFalse(Session.objects.filter(session_key=session_key).exists())

        dash_resp = self.client.get(reverse("dashboard"))
        self.assertRedirects(
            dash_resp,
            f"{reverse('accounts:login')}?next={reverse('dashboard')}",
        )

    def test_inactivity_timeout_refreshes_and_expires_session(self):
        import time
        from django.conf import settings
        from django.contrib.sessions.models import Session
        from apps.accounts.middleware import SESSION_LAST_ACTIVITY_KEY

        self.client.post(
            reverse("accounts:login"),
            {"username": "session_normal", "password": "StrongPass123!"},
        )

        # Simulate activity 10 minutes ago -> should succeed and refresh timestamp
        ten_min_ago = int(time.time()) - (10 * 60)
        session = self.client.session
        session[SESSION_LAST_ACTIVITY_KEY] = ten_min_ago
        session.save()

        ok_resp = self.client.get(reverse("dashboard"))
        self.assertEqual(ok_resp.status_code, 200)
        refreshed = self.client.session.get(SESSION_LAST_ACTIVITY_KEY)
        self.assertGreater(refreshed, ten_min_ago)

        # Simulate inactivity past 30-minute timeout -> redirects to login with message
        old_session_key = self.client.session.session_key
        session = self.client.session
        session[SESSION_LAST_ACTIVITY_KEY] = int(time.time()) - (settings.SESSION_COOKIE_AGE + 1)
        session.save()

        expired_resp = self.client.get(reverse("dashboard"), follow=True)
        self.assertRedirects(
            expired_resp,
            f"{reverse('accounts:login')}?next={reverse('dashboard')}",
        )
        self.assertContains(
            expired_resp,
            "Your session has expired due to inactivity. Please sign in again.",
        )
        self.assertFalse(Session.objects.filter(session_key=old_session_key).exists())

        # Expired session on POST redirects cleanly to login without ?next=
        self.client.post(
            reverse("accounts:login"),
            {"username": "session_normal", "password": "StrongPass123!"},
        )
        session = self.client.session
        session[SESSION_LAST_ACTIVITY_KEY] = int(time.time()) - (settings.SESSION_COOKIE_AGE + 1)
        session.save()

        post_expired_resp = self.client.post(reverse("dashboard"))
        self.assertRedirects(post_expired_resp, reverse("accounts:login"))

    def test_concurrent_sessions_and_selective_logout(self):
        client_a = self.client_class()
        client_b = self.client_class()

        client_a.post(
            reverse("accounts:login"),
            {"username": "session_normal", "password": "StrongPass123!"},
        )
        client_b.post(
            reverse("accounts:login"),
            {"username": "session_normal", "password": "StrongPass123!"},
        )

        self.assertNotEqual(
            client_a.session.session_key,
            client_b.session.session_key,
        )
        self.assertEqual(client_a.get(reverse("dashboard")).status_code, 200)
        self.assertEqual(client_b.get(reverse("dashboard")).status_code, 200)

        # Normal user role-based restrictions remain enforced in active sessions
        self.assertEqual(client_b.get(reverse("accounts:user_list")).status_code, 403)
        self.assertEqual(client_b.get(reverse("admin:index")).status_code, 403)

        # Logging out session A does not invalidate session B
        client_a.post(reverse("accounts:logout"))
        self.assertRedirects(
            client_a.get(reverse("dashboard")),
            f"{reverse('accounts:login')}?next={reverse('dashboard')}",
        )
        self.assertEqual(client_b.get(reverse("dashboard")).status_code, 200)

        # Admin resetting password invalidates remaining active session B
        admin_client = self.client_class()
        admin_client.force_login(self.superadmin)
        admin_client.post(
            reverse("accounts:user_password_reset", args=[self.normal_user.pk]),
            {
                "new_password1": "BrandNewPass!2026",
                "new_password2": "BrandNewPass!2026",
            },
        )
        self.assertRedirects(
            client_b.get(reverse("dashboard")),
            f"{reverse('accounts:login')}?next={reverse('dashboard')}",
        )
