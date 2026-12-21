from datetime import date
from decimal import Decimal

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser, Permission
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone

from apps.assets.models import Asset, AssetCategory
from apps.assignments.models import Assignment
from apps.employees.models import Employee
from apps.maintenance.models import MaintenanceRecord

from .admin import AuditLogAdmin
from .models import AuditLog
from .services import (
    capture_model_snapshot,
    compute_field_changes,
    log_activity,
    sanitize_changes_dict,
)

User = get_user_model()


class AuditLogPhase1Tests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="audit_admin",
            email="audit_admin@example.com",
            first_name="Audit",
            last_name="Admin",
            password="pass",
        )
        self.employee = Employee.objects.create(
            employee_id="EMP-AUD-1",
            first_name="Amina",
            last_name="Begum",
            email="amina@example.com",
            department="HR",
        )

    def test_audit_log_creation_and_preservation_on_user_or_object_delete(self):
        actor = User.objects.create_user(
            username="temp_actor",
            email="temp_actor@example.com",
            first_name="Temp",
            last_name="Actor",
            password="pass",
        )
        ct = ContentType.objects.get_for_model(Employee)
        log = AuditLog.objects.create(
            user=actor,
            action=AuditLog.ACTION_CREATE,
            module="Employee",
            content_type=ct,
            object_id=self.employee.pk,
            object_repr=str(self.employee),
            description="Created employee Amina Begum",
            changes={"status": {"old": None, "new": "Active"}},
            ip_address="127.0.0.1",
            user_agent="TestAgent/1.0",
        )
        self.assertEqual(log.content_object, self.employee)

        # Deleting acting user and target object must preserve the audit log snapshot
        actor.delete()
        self.employee.delete()
        log.refresh_from_db()
        self.assertIsNone(log.user)
        self.assertEqual(log.object_repr, "EMP-AUD-1 - Amina Begum")

    def test_audit_log_admin_is_strictly_read_only(self):
        rf = RequestFactory()
        request = rf.get("/admin/")
        request.user = self.superuser
        model_admin = AuditLogAdmin(AuditLog, admin.site)

        self.assertFalse(model_admin.has_add_permission(request))
        self.assertFalse(model_admin.has_change_permission(request))
        self.assertFalse(model_admin.has_delete_permission(request))
        self.assertTrue(model_admin.has_view_permission(request))


class AuditLogPhase2ServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="svc_actor",
            email="svc_actor@example.com",
            first_name="Svc",
            last_name="Actor",
            password="pass",
        )
        self.employee = Employee.objects.create(
            employee_id="EMP-SVC-1",
            first_name="Karim",
            last_name="Miah",
            email="karim.svc@example.com",
            department="IT",
            status="active",
        )

    def test_log_activity_captures_metadata_and_json_safe_values(self):
        rf = RequestFactory()
        request = rf.post(
            "/employees/",
            REMOTE_ADDR="192.168.10.25",
            HTTP_USER_AGENT="Mozilla/5.0 ITAMS-Test",
            HTTP_X_FORWARDED_FOR="203.0.113.99",
        )
        log = log_activity(
            user=self.user,
            action="CREATE",
            module="Employee",
            instance=self.employee,
            description="Employee registered",
            changes={"amount": {"old": None, "new": Decimal("1250.50")}, "date": {"old": None, "new": date(2026, 12, 12)}},
            request=request,
        )
        self.assertEqual(log.ip_address, "192.168.10.25")
        self.assertEqual(log.user_agent, "Mozilla/5.0 ITAMS-Test")
        self.assertEqual(log.changes["amount"]["new"], "1250.50")
        self.assertEqual(log.changes["date"]["new"], "2026-12-12")
        self.assertEqual(log.user, self.user)

    def test_sensitive_fields_stripped_and_anonymous_actor_handled(self):
        rf = RequestFactory()
        request = rf.get("/", REMOTE_ADDR="not-an-ip")
        cleaned = sanitize_changes_dict({
            "email": {"old": "a@example.com", "new": "b@example.com"},
            "password": {"old": "123", "new": "456"},
            "api_token": {"old": "x", "new": "y"},
            "client_secret": {"old": "a", "new": "b"},
        })
        self.assertEqual(list(cleaned.keys()), ["email"])

        log = log_activity(
            user=AnonymousUser(),
            action="OTHER",
            module="System",
            description="System task executed",
            changes={"password_hash": {"old": "a", "new": "b"}, "note": {"old": None, "new": "ok"}},
            request=request,
        )
        self.assertIsNone(log.user)
        self.assertIsNone(log.ip_address)
        self.assertNotIn("password_hash", log.changes)
        self.assertEqual(log.changes, {"note": {"old": None, "new": "ok"}})

    def test_allowlisted_snapshot_and_diff_only_records_changed_fields(self):
        allowed = ("employee_id", "first_name", "department", "status")
        before = capture_model_snapshot(self.employee, allowed)
        self.employee.department = "Finance"
        self.employee.status = "inactive"
        self.employee.save()
        diff = compute_field_changes(before, self.employee, allowed)
        self.assertEqual(
            diff,
            {
                "department": {"old": "IT", "new": "Finance"},
                "status": {"old": "Active", "new": "Inactive"},
            },
        )

    def test_audit_log_rolls_back_with_atomic_transaction(self):
        before_count = AuditLog.objects.count()
        try:
            with transaction.atomic():
                log_activity(
                    user=self.user,
                    action="UPDATE",
                    module="Employee",
                    instance=self.employee,
                    description="Should roll back",
                )
                raise RuntimeError("Simulated DB failure")
        except RuntimeError:
            pass
        self.assertEqual(AuditLog.objects.count(), before_count)


class AuditLogPhase3And4IntegrationTests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="emp_asset_admin",
            email="ea_admin@example.com",
            first_name="EA",
            last_name="Admin",
            password="pass",
        )
        self.category = AssetCategory.objects.create(name="Workstations")

    def test_employee_create_update_delete_and_protected_delete_audit(self):
        self.client.force_login(self.superuser)

        # Create
        self.client.post(
            reverse("employee_create"),
            {
                "employee_id": "EMP-A01",
                "first_name": "Rafiq",
                "last_name": "Islam",
                "email": "rafiq.a01@example.com",
                "department": "IT",
                "status": "active",
            },
        )
        emp = Employee.objects.get(employee_id="EMP-A01")
        create_log = AuditLog.objects.filter(module="Employee", action=AuditLog.ACTION_CREATE).get()
        self.assertEqual(create_log.object_id, emp.pk)
        self.assertEqual(create_log.user, self.superuser)
        self.assertEqual(create_log.changes["department"]["new"], "IT")

        # Update only changed fields recorded
        self.client.post(
            reverse("employee_update", args=[emp.pk]),
            {
                "employee_id": "EMP-A01",
                "first_name": "Rafiq",
                "last_name": "Islam",
                "email": "rafiq.a01@example.com",
                "department": "Operations",
                "status": "inactive",
            },
        )
        update_log = AuditLog.objects.filter(module="Employee", action=AuditLog.ACTION_UPDATE).get()
        self.assertEqual(
            update_log.changes,
            {
                "department": {"old": "IT", "new": "Operations"},
                "status": {"old": "Active", "new": "Inactive"},
            },
        )

        # Protected delete must NOT create a DELETE log
        asset = Asset.objects.create(
            asset_tag="WS-001", name="Precision", category=self.category, status="assigned"
        )
        assign = Assignment.objects.create(
            employee=emp, asset=asset, assigned_date=date(2026, 12, 12)
        )
        self.client.post(reverse("employee_delete", args=[emp.pk]))
        self.assertFalse(AuditLog.objects.filter(module="Employee", action=AuditLog.ACTION_DELETE).exists())

        # Remove assignment cleanly, then delete employee -> 1 DELETE log
        assign.delete()
        self.client.post(reverse("employee_delete", args=[emp.pk]))
        del_log = AuditLog.objects.filter(module="Employee", action=AuditLog.ACTION_DELETE).get()
        self.assertIn("EMP-A01", del_log.object_repr)

    def test_asset_create_update_delete_audit_no_duplicates(self):
        self.client.force_login(self.superuser)

        self.client.post(
            reverse("asset_create"),
            {
                "asset_tag": "LAP-A10",
                "name": "ThinkPad Z13",
                "category": self.category.pk,
                "brand": "Lenovo",
                "status": "available",
            },
        )
        asset = Asset.objects.get(asset_tag="LAP-A10")
        self.assertEqual(AuditLog.objects.filter(module="Asset", action=AuditLog.ACTION_CREATE).count(), 1)

        self.client.post(
            reverse("asset_update", args=[asset.pk]),
            {
                "asset_tag": "LAP-A10",
                "name": "ThinkPad Z13",
                "category": self.category.pk,
                "brand": "Lenovo",
                "status": "maintenance",
            },
        )
        update_log = AuditLog.objects.filter(module="Asset", action=AuditLog.ACTION_UPDATE).get()
        self.assertEqual(
            update_log.changes,
            {"status": {"old": "Available", "new": "Maintenance"}},
        )

        self.client.post(reverse("asset_delete", args=[asset.pk]))
        del_log = AuditLog.objects.filter(module="Asset", action=AuditLog.ACTION_DELETE).get()
        self.assertIn("LAP-A10", del_log.object_repr)


class AuditLogPhase5And6IntegrationTests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="ops_admin",
            email="ops_admin@example.com",
            first_name="Ops",
            last_name="Admin",
            password="pass",
        )
        self.employee = Employee.objects.create(
            employee_id="EMP-OPS-1",
            first_name="Tariq",
            last_name="Mahmud",
            email="tariq.ops@example.com",
            department="IT",
            status="active",
        )
        self.category = AssetCategory.objects.create(name="Laptops")
        self.asset = Asset.objects.create(
            asset_tag="LAP-OPS-1",
            name="Latitude 7440",
            category=self.category,
            status="available",
        )

    def test_assignment_create_update_return_and_delete_audit_logs(self):
        self.client.force_login(self.superuser)

        self.client.post(
            reverse("assignment_create"),
            {
                "employee": self.employee.pk,
                "asset": self.asset.pk,
                "assigned_date": "2026-12-12",
                "notes": "Issued for work",
            },
        )
        assignment = Assignment.objects.get(asset=self.asset)
        create_log = AuditLog.objects.filter(module="Assignment", action=AuditLog.ACTION_CREATE).get()
        self.assertEqual(create_log.changes["asset_status"], {"old": "Available", "new": "Assigned"})

        self.client.post(
            reverse("assignment_update", args=[assignment.pk]),
            {
                "employee": self.employee.pk,
                "asset": self.asset.pk,
                "assigned_date": "2026-12-12",
                "notes": "Updated desk note",
            },
        )
        update_log = AuditLog.objects.filter(module="Assignment", action=AuditLog.ACTION_UPDATE).get()
        self.assertEqual(update_log.changes, {"notes": {"old": "Issued for work", "new": "Updated desk note"}})

        self.client.post(reverse("assignment_return", args=[assignment.pk]))
        return_log = AuditLog.objects.filter(module="Assignment", action=AuditLog.ACTION_RETURN).get()
        self.assertEqual(return_log.changes["asset_status"], {"old": "Assigned", "new": "Available"})

        # Re-posting return on an already-returned assignment must NOT duplicate RETURN log
        self.client.post(reverse("assignment_return", args=[assignment.pk]))
        self.assertEqual(AuditLog.objects.filter(module="Assignment", action=AuditLog.ACTION_RETURN).count(), 1)

        # Returned assignment history must NOT be deleted
        self.client.post(reverse("assignment_delete", args=[assignment.pk]))
        self.assertTrue(Assignment.objects.filter(pk=assignment.pk).exists())
        self.assertEqual(AuditLog.objects.filter(module="Assignment", action=AuditLog.ACTION_DELETE).count(), 0)

        # Active assignment deletion (administrative correction) is allowed and audited
        self.client.post(
            reverse("assignment_create"),
            {
                "employee": self.employee.pk,
                "asset": self.asset.pk,
                "assigned_date": "2026-12-13",
                "notes": "Mistaken active entry",
            },
        )
        active_entry = Assignment.objects.get(return_date__isnull=True)
        self.client.post(reverse("assignment_delete", args=[active_entry.pk]))
        self.assertEqual(AuditLog.objects.filter(module="Assignment", action=AuditLog.ACTION_DELETE).count(), 1)

    def test_maintenance_create_update_complete_and_delete_audit_logs(self):
        self.client.force_login(self.superuser)

        self.client.post(
            reverse("maintenance:maintenance_create"),
            {
                "asset": self.asset.pk,
                "issue_title": "Battery check",
                "description": "Low battery capacity",
                "maintenance_type": "repair",
                "priority": "high",
                "status": "in_progress",
                "reported_date": "2026-12-12",
                "cost": "45.00",
            },
        )
        record = MaintenanceRecord.objects.get(asset=self.asset)
        create_log = AuditLog.objects.filter(module="Maintenance", action=AuditLog.ACTION_CREATE).get()
        self.assertEqual(create_log.changes["asset_status"], {"old": "Available", "new": "Maintenance"})

        self.client.post(
            reverse("maintenance:maintenance_transition", args=[record.pk, "completed"]),
            {"resolution_notes": "Replaced battery cell."},
        )
        update_log = AuditLog.objects.filter(module="Maintenance", action=AuditLog.ACTION_UPDATE).get()
        self.assertEqual(update_log.changes["status"], {"old": "In Progress", "new": "Completed"})
        self.assertEqual(update_log.changes["asset_status"], {"old": "Maintenance", "new": "Available"})

        self.client.post(reverse("maintenance:maintenance_delete", args=[record.pk]))
        self.assertEqual(AuditLog.objects.filter(module="Maintenance", action=AuditLog.ACTION_DELETE).count(), 1)


class AuditLogPhase7AuthUserAndExportTests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="sec_admin",
            email="sec_admin@example.com",
            first_name="Sec",
            last_name="Admin",
            password="SecretLoginPass!",
        )

    def test_login_logout_user_management_and_export_audit_logs_exclude_secrets(self):
        # Failed login creates no LOGIN log
        self.client.post(
            reverse("accounts:login"),
            {"username": "sec_admin", "password": "WrongPassword!"},
        )
        self.assertEqual(AuditLog.objects.filter(action=AuditLog.ACTION_LOGIN).count(), 0)

        # Valid login -> 1 LOGIN log
        self.client.post(
            reverse("accounts:login"),
            {"username": "sec_admin", "password": "SecretLoginPass!"},
        )
        self.assertEqual(AuditLog.objects.filter(action=AuditLog.ACTION_LOGIN).count(), 1)

        # Create normal user -> audit log excludes password
        self.client.post(
            reverse("accounts:user_create"),
            {
                "username": "audit_norm",
                "email": "audit_norm@example.com",
                "first_name": "Audit",
                "last_name": "Norm",
                "password1": "TopSecret999",
                "password2": "TopSecret999",
                "is_active": "True",
            },
        )
        target = User.objects.get(username="audit_norm")
        create_log = AuditLog.objects.filter(
            module="Accounts", action=AuditLog.ACTION_CREATE, object_id=target.pk
        ).get()
        self.assertNotIn("TopSecret999", str(create_log.changes))
        self.assertNotIn("password", str(create_log.changes).lower())

        # Password reset -> audit log stores empty changes & zero secret exposure
        self.client.post(
            reverse("accounts:user_password_reset", args=[target.pk]),
            {"new_password1": "NewSecret123", "new_password2": "NewSecret123"},
        )
        reset_log = AuditLog.objects.filter(
            module="Accounts", action=AuditLog.ACTION_UPDATE, description__icontains="Reset password"
        ).get()
        self.assertEqual(reset_log.changes, {})
        self.assertNotIn("NewSecret123", reset_log.description)

        # Permissions update -> logs readable permission diff
        self.client.post(
            reverse("accounts:user_permissions", args=[target.pk]),
            {"permissions": ["assets.view_asset"]},
        )
        perm_log = AuditLog.objects.filter(
            module="Accounts", action=AuditLog.ACTION_UPDATE, description__icontains="permissions"
        ).get()
        self.assertEqual(perm_log.changes["permissions"]["new"], "assets.view_asset")

        # Export CSV -> creates 1 EXPORT log
        self.client.get(reverse("reports:asset_export_csv"))
        export_log = AuditLog.objects.filter(module="Report", action=AuditLog.ACTION_EXPORT).get()
        self.assertIn("CSV", export_log.object_repr)

        # Logout -> 1 LOGOUT log
        self.client.post(reverse("accounts:logout"))
        self.assertEqual(AuditLog.objects.filter(action=AuditLog.ACTION_LOGOUT).count(), 1)


class AuditLogPhase8And9UITests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="ui_super",
            email="ui_super@example.com",
            first_name="UI",
            last_name="Super",
            password="pass",
        )
        self.authorized_user = User.objects.create_user(
            username="audit_viewer",
            email="audit_viewer@example.com",
            first_name="Audit",
            last_name="Viewer",
            password="pass",
        )
        self.unauthorized_user = User.objects.create_user(
            username="audit_blocked",
            email="audit_blocked@example.com",
            first_name="Audit",
            last_name="Blocked",
            password="pass",
        )
        self.view_perm = Permission.objects.get(
            content_type__app_label="activity_logs", codename="view_auditlog"
        )
        self.authorized_user.user_permissions.add(self.view_perm)

    def test_permissions_and_read_only_enforcement(self):
        log = AuditLog.objects.create(
            user=self.superuser,
            action=AuditLog.ACTION_UPDATE,
            module="Asset",
            object_repr="LAP-999",
            description="Changed asset status",
            changes={"status": {"old": "Available", "new": "Maintenance"}},
        )

        # Unauthenticated redirects to login
        list_url = reverse("activity_logs:list")
        self.assertRedirects(
            self.client.get(list_url),
            f"{reverse('accounts:login')}?next={list_url}",
        )

        # Normal user without permission receives 403
        self.client.force_login(self.unauthorized_user)
        self.assertEqual(self.client.get(list_url).status_code, 403)
        self.assertEqual(
            self.client.get(reverse("activity_logs:detail", args=[log.pk])).status_code,
            403,
        )

        # Normal user granted view_auditlog can view list & detail, sees sidebar link, no edit/delete routes
        self.client.force_login(self.authorized_user)
        list_resp = self.client.get(list_url)
        self.assertEqual(list_resp.status_code, 200)
        self.assertContains(list_resp, "Activity Logs")
        self.assertContains(list_resp, "LAP-999")

        detail_resp = self.client.get(reverse("activity_logs:detail", args=[log.pk]))
        self.assertEqual(detail_resp.status_code, 200)
        self.assertContains(detail_resp, "Available")
        self.assertContains(detail_resp, "Maintenance")

    def test_search_filters_date_validation_and_pagination(self):
        self.client.force_login(self.superuser)
        for idx in range(25):
            AuditLog.objects.create(
                user=self.superuser if idx % 2 == 0 else None,
                action=AuditLog.ACTION_CREATE if idx == 0 else AuditLog.ACTION_UPDATE,
                module="Employee" if idx == 0 else "Asset",
                object_repr=f"OBJ-{idx:02d}",
                description=f"Audit event number {idx:02d}",
            )

        total_logs = AuditLog.objects.count()
        page1 = self.client.get(reverse("activity_logs:list"))
        self.assertEqual(len(page1.context["logs"]), 20)
        page2 = self.client.get(reverse("activity_logs:list"), {"page": 2})
        self.assertEqual(len(page2.context["logs"]), total_logs - 20)

        today_str = timezone.localdate().isoformat()
        filtered = self.client.get(
            reverse("activity_logs:list"),
            {
                "q": "OBJ-00",
                "module": "Employee",
                "action": "CREATE",
                "user": str(self.superuser.pk),
                "date_from": today_str,
                "date_to": today_str,
            },
        )
        self.assertEqual(filtered.status_code, 200)
        self.assertEqual(len(filtered.context["logs"]), 1)

        bad_dates = self.client.get(
            reverse("activity_logs:list"),
            {"date_from": "2026-12-20", "date_to": "2026-12-01"},
        )
        self.assertEqual(bad_dates.status_code, 200)
        self.assertEqual(len(bad_dates.context["logs"]), 0)
        self.assertTrue(bad_dates.context["validation_errors"])
