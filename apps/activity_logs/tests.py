from datetime import date
from decimal import Decimal

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.test import RequestFactory, TestCase

from apps.employees.models import Employee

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
