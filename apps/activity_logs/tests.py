from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.test import RequestFactory, TestCase

from apps.employees.models import Employee

from .admin import AuditLogAdmin
from .models import AuditLog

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
