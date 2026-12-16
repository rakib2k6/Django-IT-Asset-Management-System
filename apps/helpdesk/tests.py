from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.assets.models import Asset, AssetCategory
from apps.employees.models import Employee
from apps.maintenance.models import MaintenanceRecord
from apps.warranty_repairs.models import RepairRequest

from .models import SupportTicket

User = get_user_model()


class HelpdeskWarrantyRepairSprint5Tests(TestCase):
    def setUp(self):
        self.support_staff = User.objects.create_user(
            username="support_staff",
            email="support@example.com",
            first_name="Support",
            last_name="Staff",
            password="pass",
            is_staff=True,
        )
        perms = Permission.objects.filter(
            content_type__app_label="helpdesk",
            codename__in=("view_supportticket", "add_supportticket", "change_supportticket"),
        )
        self.support_staff.user_permissions.add(*perms)
        rep_perms = Permission.objects.filter(
            content_type__app_label="warranty_repairs",
            codename__in=("view_repairrequest", "add_repairrequest", "change_repairrequest"),
        )
        self.support_staff.user_permissions.add(*rep_perms)
        maint_perms = Permission.objects.filter(
            content_type__app_label="maintenance",
            codename__in=("view_maintenancerecord", "add_maintenancerecord", "change_maintenancerecord"),
        )
        self.support_staff.user_permissions.add(*maint_perms)

        self.employee = Employee.objects.create(
            employee_id="EMP-HD-01",
            first_name="Nadia",
            last_name="Islam",
            email="nadia@example.com",
            department="Finance",
            status="active",
        )
        self.category = AssetCategory.objects.create(name="Laptops")
        self.asset = Asset.objects.create(
            asset_tag="LAP-HD-01",
            name="ThinkPad T14",
            category=self.category,
            status="available",
        )

    def test_staff_creates_ticket_for_employee_without_login_links_repair_and_blocks_premature_resolve(self):
        # Employee has NO user account (self.employee.user is None)
        self.client.force_login(self.support_staff)
        create_resp = self.client.post(
            reverse("helpdesk:ticket_create"),
            {
                "employee": self.employee.pk,
                "asset": self.asset.pk,
                "category": "hardware",
                "priority": "high",
                "title": "Keyboard keys unresponsive",
                "description": "Several keys stopped working.",
            },
        )
        ticket = SupportTicket.objects.get(employee=self.employee)
        self.assertRedirects(create_resp, reverse("helpdesk:ticket_detail", args=[ticket.pk]))
        self.assertEqual(ticket.created_by, self.support_staff)
        self.assertEqual(ticket.employee, self.employee)

        # Assign and move ticket to in_progress
        self.client.post(
            reverse("helpdesk:ticket_detail", args=[ticket.pk]),
            {"action": "assign", "assigned_to": self.support_staff.pk},
        )
        self.client.post(
            reverse("helpdesk:ticket_detail", args=[ticket.pk]),
            {"action": "status", "status": SupportTicket.STATUS_IN_PROGRESS},
        )

        # Create RepairRequest linked to ticket and move to in_progress
        today = timezone.localdate()
        self.client.post(
            reverse("warranty_repairs:repair_create"),
            {
                "asset": self.asset.pk,
                "employee": self.employee.pk,
                "ticket": ticket.pk,
                "repair_type": RepairRequest.TYPE_INTERNAL,
                "status": RepairRequest.STATUS_IN_PROGRESS,
                "reported_date": today.isoformat(),
                "problem_description": "Replace internal keyboard.",
            },
        )
        repair = RepairRequest.objects.get(ticket=ticket)
        self.asset.refresh_from_db()
        self.assertEqual(self.asset.status, "maintenance")

        # Create MaintenanceRecord linked to active RepairRequest (allowed while asset is in maintenance)
        maint_resp = self.client.post(
            reverse("maintenance:maintenance_create"),
            {
                "asset": self.asset.pk,
                "repair_request": repair.pk,
                "issue_title": "Keyboard replacement",
                "description": "Swapped keyboard ribbon and tested.",
                "maintenance_type": "repair",
                "priority": "high",
                "status": "in_progress",
                "reported_date": today.isoformat(),
                "cost": "45.00",
            },
        )
        maint = MaintenanceRecord.objects.get(repair_request=repair)
        self.assertRedirects(maint_resp, reverse("maintenance:maintenance_detail", args=[maint.pk]))

        # Ticket CANNOT be resolved while RepairRequest / MaintenanceRecord are open
        resolve_blocked = self.client.post(
            reverse("helpdesk:ticket_detail", args=[ticket.pk]),
            {
                "action": "status",
                "status": SupportTicket.STATUS_RESOLVED,
                "resolution_notes": "Premature resolution attempt",
            },
        )
        self.assertEqual(resolve_blocked.status_code, 200)
        ticket.refresh_from_db()
        self.assertEqual(ticket.status, SupportTicket.STATUS_IN_PROGRESS)

        # Complete maintenance -> asset stays maintenance while RepairRequest is still open
        self.client.post(
            reverse("maintenance:maintenance_transition", args=[maint.pk, "completed"]),
            {"resolution_notes": "Done"},
        )
        self.asset.refresh_from_db()
        self.assertEqual(self.asset.status, "maintenance")

        # Complete RepairRequest -> asset returns to available, now ticket can be resolved
        self.client.post(
            reverse("warranty_repairs:repair_detail", args=[repair.pk]),
            {"target_status": RepairRequest.STATUS_COMPLETED, "actual_cost": "45.00"},
        )
        self.asset.refresh_from_db()
        self.assertEqual(self.asset.status, "available")

        self.client.post(
            reverse("helpdesk:ticket_detail", args=[ticket.pk]),
            {
                "action": "status",
                "status": SupportTicket.STATUS_RESOLVED,
                "resolution_notes": "Keyboard replaced and verified.",
            },
        )
        ticket.refresh_from_db()
        self.assertEqual(ticket.status, SupportTicket.STATUS_RESOLVED)
