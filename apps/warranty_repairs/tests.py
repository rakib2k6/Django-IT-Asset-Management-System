from decimal import Decimal
import shutil
import tempfile
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.activity_logs.models import AuditLog
from apps.assets.models import Asset, AssetCategory
from apps.assignments.models import Assignment
from apps.employees.models import Employee
from apps.helpdesk.models import SupportTicket
from apps.vendors.models import Purchase, Vendor

from .models import AssetWarranty, RepairRequest, WarrantyClaim

User = get_user_model()


class WarrantyManagementSprint2Tests(TestCase):
    def setUp(self):
        self.media_dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media_dir, ignore_errors=True)

        self.superuser = User.objects.create_superuser(
            username="wr_admin",
            email="wr_admin@example.com",
            first_name="WR",
            last_name="Admin",
            password="pass",
        )
        self.viewer = User.objects.create_user(
            username="wr_viewer",
            email="wr_viewer@example.com",
            first_name="WR",
            last_name="Viewer",
            password="pass",
        )
        self.blocked = User.objects.create_user(
            username="wr_blocked",
            email="wr_blocked@example.com",
            first_name="WR",
            last_name="Blocked",
            password="pass",
        )
        view_perm = Permission.objects.get(
            content_type__app_label="warranty_repairs",
            codename="view_assetwarranty",
        )
        self.viewer.user_permissions.add(view_perm)

        self.category = AssetCategory.objects.create(name="Laptops")
        self.supplier = Vendor.objects.create(
            name="Dell Partner BD",
            vendor_code="V-DELL",
            vendor_type=Vendor.TYPE_SUPPLIER,
            is_active=True,
        )
        self.purchase = Purchase.objects.create(
            vendor=self.supplier,
            invoice_number="INV-WR-101",
            purchase_date=timezone.localdate() - timedelta(days=60),
        )
        self.asset = Asset.objects.create(
            asset_tag="LAP-WR-001",
            name="Dell Latitude 5440",
            category=self.category,
            purchase=self.purchase,
            status="available",
        )

    def test_multiple_warranties_expiry_filters_and_document_upload(self):
        with override_settings(MEDIA_ROOT=self.media_dir):
            today = timezone.localdate()
            self.client.force_login(self.superuser)

            # Invalid date range rejected
            bad_resp = self.client.post(
                reverse("warranty_repairs:warranty_create"),
                {
                    "asset": self.asset.pk,
                    "warranty_provider": self.supplier.pk,
                    "warranty_number": "WRN-BAD",
                    "warranty_type": AssetWarranty.TYPE_MANUFACTURER,
                    "start_date": today.isoformat(),
                    "end_date": (today - timedelta(days=1)).isoformat(),
                    "status": AssetWarranty.STATUS_ACTIVE,
                },
            )
            self.assertEqual(bad_resp.status_code, 200)
            self.assertTrue(bad_resp.context["form"].errors.get("end_date"))

            # Create manufacturer warranty expiring in 15 days with uploaded PDF
            doc = SimpleUploadedFile(
                "warranty_cert.pdf",
                b"%PDF-1.4 sample warranty document",
                content_type="application/pdf",
            )
            create_resp = self.client.post(
                reverse("warranty_repairs:warranty_create"),
                {
                    "asset": self.asset.pk,
                    "warranty_provider": self.supplier.pk,
                    "warranty_number": "WRN-MFG-001",
                    "warranty_type": AssetWarranty.TYPE_MANUFACTURER,
                    "start_date": (today - timedelta(days=350)).isoformat(),
                    "end_date": (today + timedelta(days=15)).isoformat(),
                    "status": AssetWarranty.STATUS_ACTIVE,
                    "coverage_details": "Full hardware parts and battery replacement.",
                    "document": doc,
                },
            )
            w1 = AssetWarranty.objects.get(warranty_number="WRN-MFG-001")
            self.assertRedirects(
                create_resp,
                reverse("warranty_repairs:warranty_detail", args=[w1.pk]),
            )
            self.assertTrue(w1.is_expiring_soon)
            self.assertEqual(
                AuditLog.objects.filter(module="Warranty", action=AuditLog.ACTION_CREATE).count(),
                1,
            )

            # Create second (extended) warranty expiring in 400 days + an already-expired one
            AssetWarranty.objects.create(
                asset=self.asset,
                warranty_provider=self.supplier,
                warranty_number="WRN-EXT-002",
                warranty_type=AssetWarranty.TYPE_EXTENDED,
                start_date=today,
                end_date=today + timedelta(days=400),
                status=AssetWarranty.STATUS_ACTIVE,
                created_by=self.superuser,
            )
            AssetWarranty.objects.create(
                asset=self.asset,
                warranty_provider=self.supplier,
                warranty_number="WRN-OLD-000",
                warranty_type=AssetWarranty.TYPE_SELLER,
                start_date=today - timedelta(days=500),
                end_date=today - timedelta(days=10),
                status=AssetWarranty.STATUS_ACTIVE,
                created_by=self.superuser,
            )

            # Filter expiring_30 -> only WRN-MFG-001
            exp30 = self.client.get(
                reverse("warranty_repairs:warranty_list"),
                {"status": "expiring_30"},
            )
            self.assertEqual(
                [w.warranty_number for w in exp30.context["warranties"]],
                ["WRN-MFG-001"],
            )

            # Filter expired -> WRN-OLD-000 (active past end_date counted as expired)
            expired_resp = self.client.get(
                reverse("warranty_repairs:warranty_list"),
                {"status": "expired"},
            )
            self.assertEqual(
                [w.warranty_number for w in expired_resp.context["warranties"]],
                ["WRN-OLD-000"],
            )

            # Document download permission check
            dl_url = reverse("warranty_repairs:warranty_document_download", args=[w1.pk])
            self.assertEqual(self.client.get(dl_url).status_code, 200)

            self.client.force_login(self.blocked)
            self.assertEqual(self.client.get(dl_url).status_code, 403)
            self.assertEqual(
                self.client.get(reverse("warranty_repairs:warranty_list")).status_code,
                403,
            )

            # Viewer can view list, detail, document, and asset_detail warranty section
            self.client.force_login(self.viewer)
            self.assertEqual(self.client.get(dl_url).status_code, 200)
            self.assertEqual(
                self.client.get(reverse("warranty_repairs:warranty_create")).status_code,
                403,
            )

            self.client.force_login(self.superuser)
            asset_resp = self.client.get(reverse("asset_detail", args=[self.asset.pk]))
            self.assertEqual(asset_resp.status_code, 200)
            self.assertContains(asset_resp, "WRN-MFG-001")
            self.assertContains(asset_resp, "WRN-EXT-002")
            self.assertContains(asset_resp, "INV-WR-101")


class WarrantyClaimSprint3Tests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="clm_admin",
            email="clm_admin@example.com",
            first_name="CLM",
            last_name="Admin",
            password="pass",
        )
        self.blocked = User.objects.create_user(
            username="clm_blocked",
            email="clm_blocked@example.com",
            first_name="CLM",
            last_name="Blocked",
            password="pass",
        )
        self.category = AssetCategory.objects.create(name="Monitors")
        self.vendor = Vendor.objects.create(
            name="LG Care BD",
            vendor_code="V-LG",
            vendor_type=Vendor.TYPE_SUPPLIER,
            is_active=True,
        )
        self.asset = Asset.objects.create(
            asset_tag="MON-CLM-01",
            name="LG UltraSharp",
            category=self.category,
            status="available",
        )
        today = timezone.localdate()
        self.active_warranty = AssetWarranty.objects.create(
            asset=self.asset,
            warranty_provider=self.vendor,
            warranty_number="WRN-LG-1",
            warranty_type=AssetWarranty.TYPE_MANUFACTURER,
            start_date=today - timedelta(days=30),
            end_date=today + timedelta(days=300),
            status=AssetWarranty.STATUS_ACTIVE,
            created_by=self.superuser,
        )
        self.expired_warranty = AssetWarranty.objects.create(
            asset=self.asset,
            warranty_provider=self.vendor,
            warranty_number="WRN-LG-OLD",
            warranty_type=AssetWarranty.TYPE_SELLER,
            start_date=today - timedelta(days=400),
            end_date=today - timedelta(days=10),
            status=AssetWarranty.STATUS_EXPIRED,
            created_by=self.superuser,
        )

    def test_claim_lifecycle_validation_and_permissions(self):
        today = timezone.localdate()
        self.client.force_login(self.blocked)
        self.assertEqual(self.client.get(reverse("warranty_repairs:claim_list")).status_code, 403)
        self.assertEqual(self.client.get(reverse("warranty_repairs:claim_create")).status_code, 403)

        self.client.force_login(self.superuser)
        # Cannot file against expired warranty
        expired_resp = self.client.post(
            reverse("warranty_repairs:claim_create"),
            {
                "warranty": self.expired_warranty.pk,
                "claim_date": today.isoformat(),
                "claim_status": WarrantyClaim.STATUS_SUBMITTED,
                "description": "Screen flicker",
            },
        )
        self.assertEqual(expired_resp.status_code, 200)
        self.assertTrue(expired_resp.context["form"].errors.get("warranty"))

        # File valid claim against active warranty
        create_resp = self.client.post(
            reverse("warranty_repairs:claim_create"),
            {
                "warranty": self.active_warranty.pk,
                "claim_date": today.isoformat(),
                "claim_status": WarrantyClaim.STATUS_SUBMITTED,
                "claim_amount": "150.00",
                "description": "Display dead pixels",
            },
        )
        claim = WarrantyClaim.objects.get(warranty=self.active_warranty)
        self.assertTrue(claim.claim_number.startswith("CLM-"))
        self.assertEqual(claim.vendor, self.vendor)
        self.assertRedirects(create_resp, reverse("warranty_repairs:claim_detail", args=[claim.pk]))

        # Invalid jump submitted -> completed blocked
        bad_trans = self.client.post(
            reverse("warranty_repairs:claim_detail", args=[claim.pk]),
            {"target_status": WarrantyClaim.STATUS_COMPLETED},
        )
        self.assertEqual(bad_trans.status_code, 200)
        claim.refresh_from_db()
        self.assertEqual(claim.claim_status, WarrantyClaim.STATUS_SUBMITTED)

        # Valid transitions: submitted -> under_review -> approved -> completed
        for next_st in (
            WarrantyClaim.STATUS_UNDER_REVIEW,
            WarrantyClaim.STATUS_APPROVED,
            WarrantyClaim.STATUS_COMPLETED,
        ):
            self.client.post(
                reverse("warranty_repairs:claim_detail", args=[claim.pk]),
                {"target_status": next_st, "resolution_notes": f"Moved to {next_st}"},
            )
        claim.refresh_from_db()
        self.assertEqual(claim.claim_status, WarrantyClaim.STATUS_COMPLETED)
        self.assertIsNotNone(claim.resolved_date)
        self.assertEqual(
            AuditLog.objects.filter(module="WarrantyClaim").count(),
            4,
        )


class RepairManagementSprint4Tests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="rep_admin",
            email="rep_admin@example.com",
            first_name="Rep",
            last_name="Admin",
            password="pass",
        )
        self.blocked = User.objects.create_user(
            username="rep_blocked",
            email="rep_blocked@example.com",
            first_name="Rep",
            last_name="Blocked",
            password="pass",
        )
        self.category = AssetCategory.objects.create(name="Printers")
        self.supplier_only = Vendor.objects.create(
            name="Only Supplier Co",
            vendor_type=Vendor.TYPE_SUPPLIER,
            is_active=True,
        )
        self.repair_shop = Vendor.objects.create(
            name="QuickFix Workshop",
            vendor_type=Vendor.TYPE_REPAIR_SHOP,
            is_active=True,
        )
        self.inactive_shop = Vendor.objects.create(
            name="Old Repair Shop",
            vendor_type=Vendor.TYPE_REPAIR_SHOP,
            is_active=False,
        )
        self.asset = Asset.objects.create(
            asset_tag="PRT-REP-01",
            name="HP LaserJet Pro",
            category=self.category,
            status="available",
        )

    def test_internal_and_external_repair_validation_and_workflow(self):
        today = timezone.localdate()
        self.client.force_login(self.blocked)
        self.assertEqual(self.client.get(reverse("warranty_repairs:repair_list")).status_code, 403)
        self.assertEqual(self.client.get(reverse("warranty_repairs:repair_history")).status_code, 403)

        self.client.force_login(self.superuser)
        # External without repair shop -> rejected
        missing_shop = self.client.post(
            reverse("warranty_repairs:repair_create"),
            {
                "asset": self.asset.pk,
                "repair_type": RepairRequest.TYPE_EXTERNAL,
                "status": RepairRequest.STATUS_REQUESTED,
                "reported_date": today.isoformat(),
                "problem_description": "Paper jam sensor broken",
            },
        )
        self.assertEqual(missing_shop.status_code, 200)
        self.assertTrue(missing_shop.context["form"].errors.get("repair_shop"))

        # External with supplier-only or inactive shop -> rejected
        bad_shop = self.client.post(
            reverse("warranty_repairs:repair_create"),
            {
                "asset": self.asset.pk,
                "repair_type": RepairRequest.TYPE_EXTERNAL,
                "repair_shop": self.supplier_only.pk,
                "status": RepairRequest.STATUS_REQUESTED,
                "reported_date": today.isoformat(),
                "problem_description": "Sensor broken",
            },
        )
        self.assertEqual(bad_shop.status_code, 200)
        self.assertTrue(bad_shop.context["form"].errors.get("repair_shop"))

        # Valid external repair sent to shop -> sets Asset to maintenance
        ext_resp = self.client.post(
            reverse("warranty_repairs:repair_create"),
            {
                "asset": self.asset.pk,
                "repair_type": RepairRequest.TYPE_EXTERNAL,
                "repair_shop": self.repair_shop.pk,
                "status": RepairRequest.STATUS_SENT_TO_SHOP,
                "reported_date": today.isoformat(),
                "expected_return_date": (today + timedelta(days=5)).isoformat(),
                "estimated_cost": "120.00",
                "problem_description": "Fuser assembly replacement",
            },
        )
        repair = RepairRequest.objects.get(asset=self.asset)
        self.assertTrue(repair.repair_number.startswith("RPR-"))
        self.assertRedirects(ext_resp, reverse("warranty_repairs:repair_detail", args=[repair.pk]))
        self.asset.refresh_from_db()
        self.assertEqual(self.asset.status, "maintenance")
        self.assertEqual(repair.sent_date, today)

        # Complete repair -> sets actual_return_date, actual_cost, restores Asset to available
        self.client.post(
            reverse("warranty_repairs:repair_detail", args=[repair.pk]),
            {
                "target_status": RepairRequest.STATUS_COMPLETED,
                "actual_cost": "135.50",
                "resolution_notes": "Replaced fuser and tested 20 pages.",
            },
        )
        repair.refresh_from_db()
        self.asset.refresh_from_db()
        self.assertEqual(repair.status, RepairRequest.STATUS_COMPLETED)
        self.assertEqual(repair.actual_cost, Decimal("135.50"))
        self.assertEqual(repair.actual_return_date, today)
        self.assertEqual(self.asset.status, "available")

        # Internal repair does not require repair shop
        int_resp = self.client.post(
            reverse("warranty_repairs:repair_create"),
            {
                "asset": self.asset.pk,
                "repair_type": RepairRequest.TYPE_INTERNAL,
                "status": RepairRequest.STATUS_REQUESTED,
                "reported_date": today.isoformat(),
                "problem_description": "Firmware update and cleaning",
            },
        )
        int_rep = RepairRequest.objects.exclude(pk=repair.pk).get(asset=self.asset)
        self.assertRedirects(int_resp, reverse("warranty_repairs:repair_detail", args=[int_rep.pk]))
        self.assertIsNone(int_rep.repair_shop)

        hist_resp = self.client.get(reverse("warranty_repairs:repair_history"))
        self.assertEqual(hist_resp.status_code, 200)
        self.assertContains(hist_resp, repair.repair_number)


class AssetAndAssignmentIntegrationSprint6Tests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="int_admin",
            email="int_admin@example.com",
            first_name="Int",
            last_name="Admin",
            password="pass",
        )
        self.category = AssetCategory.objects.create(name="Desktops")
        self.employee = Employee.objects.create(
            employee_id="EMP-S6-01",
            first_name="Kamal",
            last_name="Ahmed",
            email="kamal.s6@example.com",
            department="Operations",
            status="active",
        )
        self.shop = Vendor.objects.create(
            name="Apex Fix Center",
            vendor_type=Vendor.TYPE_REPAIR_SHOP,
            is_active=True,
        )
        self.asset = Asset.objects.create(
            asset_tag="DSK-S6-01",
            name="Dell OptiPlex 7010",
            category=self.category,
            status="available",
        )
        self.retired_asset = Asset.objects.create(
            asset_tag="DSK-S6-RET",
            name="Old OptiPlex",
            category=self.category,
            status="retired",
        )

    def test_assigned_asset_must_be_returned_before_repair_dispatch_and_open_repair_blocks_assignment(self):
        today = timezone.localdate()
        self.client.force_login(self.superuser)

        # Assign asset to employee
        self.client.post(
            reverse("assignment_create"),
            {
                "employee": self.employee.pk,
                "asset": self.asset.pk,
                "assigned_date": today.isoformat(),
                "notes": "Initial issue",
            },
        )
        assignment = Assignment.objects.get(asset=self.asset, return_date__isnull=True)
        self.asset.refresh_from_db()
        self.assertEqual(self.asset.status, "assigned")

        # Cannot dispatch assigned asset into active repair before return
        blocked_repair = self.client.post(
            reverse("warranty_repairs:repair_create"),
            {
                "asset": self.asset.pk,
                "repair_type": RepairRequest.TYPE_EXTERNAL,
                "repair_shop": self.shop.pk,
                "status": RepairRequest.STATUS_SENT_TO_SHOP,
                "reported_date": today.isoformat(),
                "problem_description": "PSU failure",
            },
        )
        self.assertEqual(blocked_repair.status_code, 200)
        self.assertTrue(blocked_repair.context["form"].errors.get("asset"))

        # Retired asset cannot enter repair
        retired_resp = self.client.post(
            reverse("warranty_repairs:repair_create"),
            {
                "asset": self.retired_asset.pk,
                "repair_type": RepairRequest.TYPE_INTERNAL,
                "status": RepairRequest.STATUS_REQUESTED,
                "reported_date": today.isoformat(),
                "problem_description": "Check old unit",
            },
        )
        self.assertEqual(retired_resp.status_code, 200)
        self.assertTrue(retired_resp.context["form"].errors.get("asset"))

        # Return assignment (history preserved), then start repair
        self.client.post(reverse("assignment_return", args=[assignment.pk]))
        assignment.refresh_from_db()
        self.assertIsNotNone(assignment.return_date)

        self.client.post(
            reverse("warranty_repairs:repair_create"),
            {
                "asset": self.asset.pk,
                "employee": self.employee.pk,
                "repair_type": RepairRequest.TYPE_INTERNAL,
                "status": RepairRequest.STATUS_REQUESTED,
                "reported_date": today.isoformat(),
                "problem_description": "PSU check",
            },
        )
        repair = RepairRequest.objects.get(asset=self.asset)

        # Open repair (even before in_progress) blocks new Assignment
        assign_blocked = self.client.post(
            reverse("assignment_create"),
            {
                "employee": self.employee.pk,
                "asset": self.asset.pk,
                "assigned_date": today.isoformat(),
            },
        )
        self.assertEqual(assign_blocked.status_code, 200)
        self.assertTrue(assign_blocked.context["form"].errors.get("asset"))

        # Complete repair -> Asset stays available and Asset Detail shows full lifecycle
        self.client.post(
            reverse("warranty_repairs:repair_detail", args=[repair.pk]),
            {"target_status": RepairRequest.STATUS_COMPLETED, "actual_cost": "50.00"},
        )
        detail_resp = self.client.get(reverse("asset_detail", args=[self.asset.pk]))
        self.assertEqual(detail_resp.status_code, 200)
        self.assertContains(detail_resp, self.employee.employee_id)
        self.assertContains(detail_resp, repair.repair_number)


class WarrantyRepairReportsPermissionsAndE2ESprint7To9Tests(TestCase):
    def setUp(self):
        self.superadmin = User.objects.create_superuser(
            username="e2e_super",
            email="e2e_super@example.com",
            first_name="E2E",
            last_name="Admin",
            password="pass",
        )
        self.operator = User.objects.create_user(
            username="e2e_operator",
            email="e2e_operator@example.com",
            first_name="IT",
            last_name="Support",
            password="pass",
            is_staff=True,
        )
        self.blocked = User.objects.create_user(
            username="e2e_blocked",
            email="e2e_blocked@example.com",
            first_name="No",
            last_name="Access",
            password="pass",
        )

    def test_permissions_matrix_reports_exports_dashboard_and_full_e2e_lifecycle(self):
        today = timezone.localdate()

        # Assign granular permissions via Superadmin Permission Matrix
        self.client.force_login(self.superadmin)
        assign_perms = [
            "accounts.view_dashboard",
            "reports.view_reports",
            "warranty_repairs.view_assetwarranty",
            "warranty_repairs.add_assetwarranty",
            "warranty_repairs.change_assetwarranty",
            "warranty_repairs.view_warrantyclaim",
            "warranty_repairs.add_warrantyclaim",
            "warranty_repairs.change_warrantyclaim",
            "warranty_repairs.view_repairrequest",
            "warranty_repairs.add_repairrequest",
            "warranty_repairs.change_repairrequest",
        ]
        perm_resp = self.client.post(
            reverse("accounts:user_permissions", args=[self.operator.pk]),
            {"permissions": assign_perms},
        )
        self.assertRedirects(perm_resp, reverse("accounts:user_list"))

        # Add operational permissions needed for E2E flow
        extra = Permission.objects.filter(
            codename__in=(
                "view_vendor", "add_vendor", "add_purchase", "view_purchase",
                "view_asset", "add_asset",
                "view_employee", "add_employee",
                "view_assignment", "add_assignment", "change_assignment",
                "view_supportticket", "add_supportticket", "change_supportticket",
                "view_maintenancerecord", "add_maintenancerecord", "change_maintenancerecord",
                "view_auditlog",
            )
        )
        self.operator.user_permissions.add(*extra)

        # Blocked user cannot access any report or export endpoints
        self.client.force_login(self.blocked)
        for url_name in (
            "reports:warranty_report",
            "reports:warranty_export_csv",
            "reports:warranty_claim_report",
            "reports:warranty_claim_export_excel",
            "reports:repair_report",
            "reports:repair_export_pdf",
        ):
            self.assertEqual(self.client.get(reverse(url_name)).status_code, 403)

        # E2E Scenario executed by authorized operator
        self.client.force_login(self.operator)

        # 1. Supplier + Repair Shop + Purchase + Asset
        supplier = Vendor.objects.create(
            name="Global Suppliers Ltd",
            vendor_type=Vendor.TYPE_SUPPLIER,
            is_active=True,
        )
        repair_shop = Vendor.objects.create(
            name="ProCare Repair Lab",
            vendor_type=Vendor.TYPE_REPAIR_SHOP,
            is_active=True,
        )
        cat = AssetCategory.objects.create(name="Workstations")
        purchase = Purchase.objects.create(
            vendor=supplier,
            invoice_number="INV-E2E-2026",
            purchase_date=today - timedelta(days=40),
            total_amount=Decimal("1800.00"),
            recorded_by=self.operator,
        )
        asset = Asset.objects.create(
            asset_tag="WKS-E2E-01",
            name="Dell Precision 3660",
            category=cat,
            purchase=purchase,
            purchase_price=Decimal("1800.00"),
            status="available",
        )

        # 2. Register Warranty expiring in 20 days
        self.client.post(
            reverse("warranty_repairs:warranty_create"),
            {
                "asset": asset.pk,
                "warranty_provider": supplier.pk,
                "warranty_number": "WRN-E2E-001",
                "warranty_type": AssetWarranty.TYPE_MANUFACTURER,
                "start_date": (today - timedelta(days=345)).isoformat(),
                "end_date": (today + timedelta(days=20)).isoformat(),
                "status": AssetWarranty.STATUS_ACTIVE,
                "coverage_details": "3-year pro support",
            },
        )
        warranty = AssetWarranty.objects.get(warranty_number="WRN-E2E-001")

        # 3. Employee + Assignment + Return before repair
        emp = Employee.objects.create(
            employee_id="EMP-E2E-01",
            first_name="Sadia",
            last_name="Rahman",
            email="sadia.e2e@example.com",
            department="Engineering",
            status="active",
        )
        self.client.post(
            reverse("assignment_create"),
            {
                "employee": emp.pk,
                "asset": asset.pk,
                "assigned_date": (today - timedelta(days=10)).isoformat(),
            },
        )
        assignment = Assignment.objects.get(asset=asset, return_date__isnull=True)

        # 4. Staff creates Helpdesk Ticket on behalf of Employee (no user login)
        self.client.post(
            reverse("helpdesk:ticket_create"),
            {
                "employee": emp.pk,
                "asset": asset.pk,
                "category": "hardware",
                "priority": "high",
                "title": "Motherboard USB failure",
                "description": "Front USB ports stopped responding.",
            },
        )
        ticket = SupportTicket.objects.get(asset=asset)
        self.client.post(
            reverse("helpdesk:ticket_detail", args=[ticket.pk]),
            {"action": "assign", "assigned_to": self.operator.pk},
        )
        self.client.post(
            reverse("helpdesk:ticket_detail", args=[ticket.pk]),
            {"action": "status", "status": SupportTicket.STATUS_IN_PROGRESS},
        )

        # Return asset before dispatching repair
        self.client.post(reverse("assignment_return", args=[assignment.pk]))

        # 5. Create External Repair Request + link Warranty Claim
        self.client.post(
            reverse("warranty_repairs:repair_create"),
            {
                "asset": asset.pk,
                "employee": emp.pk,
                "ticket": ticket.pk,
                "repair_type": RepairRequest.TYPE_EXTERNAL,
                "repair_shop": repair_shop.pk,
                "status": RepairRequest.STATUS_SENT_TO_SHOP,
                "reported_date": today.isoformat(),
                "expected_return_date": (today + timedelta(days=3)).isoformat(),
                "estimated_cost": "200.00",
                "problem_description": "Replace motherboard I/O controller.",
            },
        )
        repair = RepairRequest.objects.get(ticket=ticket)

        self.client.post(
            reverse("warranty_repairs:claim_create"),
            {
                "warranty": warranty.pk,
                "repair_request": repair.pk,
                "claim_date": today.isoformat(),
                "vendor": supplier.pk,
                "claim_status": WarrantyClaim.STATUS_SUBMITTED,
                "claim_amount": "200.00",
                "description": "Covered motherboard warranty repair.",
            },
        )
        claim = WarrantyClaim.objects.get(warranty=warranty)
        self.assertEqual(claim.repair_request, repair)

        # 6. Complete Repair, approve/complete Claim, resolve Ticket
        self.client.post(
            reverse("warranty_repairs:repair_detail", args=[repair.pk]),
            {
                "target_status": RepairRequest.STATUS_COMPLETED,
                "actual_cost": "180.00",
                "resolution_notes": "Controller replaced and verified.",
            },
        )
        self.client.post(
            reverse("warranty_repairs:claim_detail", args=[claim.pk]),
            {"target_status": WarrantyClaim.STATUS_APPROVED},
        )
        self.client.post(
            reverse("warranty_repairs:claim_detail", args=[claim.pk]),
            {"target_status": WarrantyClaim.STATUS_COMPLETED},
        )
        self.client.post(
            reverse("helpdesk:ticket_detail", args=[ticket.pk]),
            {
                "action": "status",
                "status": SupportTicket.STATUS_RESOLVED,
                "resolution_notes": "Returned from ProCare and verified working.",
            },
        )

        # 7. Dashboard KPIs & Reports & Exports
        dash_resp = self.client.get(reverse("dashboard"))
        self.assertEqual(dash_resp.status_code, 200)
        self.assertContains(dash_resp, "Warranty &amp; Repair Operations")
        self.assertEqual(dash_resp.context["warranty_kpis"]["active"], 1)
        self.assertEqual(dash_resp.context["warranty_kpis"]["expiring_30"], 1)
        self.assertEqual(dash_resp.context["repair_kpis"]["total_cost"], Decimal("180.00"))

        w_rep = self.client.get(reverse("reports:warranty_report"), {"status": "expiring_30"})
        self.assertEqual(w_rep.status_code, 200)
        self.assertContains(w_rep, "WRN-E2E-001")

        c_rep = self.client.get(reverse("reports:warranty_claim_report"))
        self.assertEqual(c_rep.status_code, 200)
        self.assertContains(c_rep, claim.claim_number)

        r_rep = self.client.get(reverse("reports:repair_report"))
        self.assertEqual(r_rep.status_code, 200)
        self.assertContains(r_rep, repair.repair_number)
        self.assertContains(r_rep, "ProCare Repair Lab")
        self.assertEqual(r_rep.context["summary"]["total_actual_cost"], Decimal("180.00"))

        for exp_url, ctype in (
            ("reports:warranty_export_csv", "text/csv; charset=utf-8"),
            ("reports:warranty_export_excel", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
            ("reports:warranty_export_pdf", "application/pdf"),
            ("reports:warranty_claim_export_csv", "text/csv; charset=utf-8"),
            ("reports:warranty_claim_export_excel", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
            ("reports:warranty_claim_export_pdf", "application/pdf"),
            ("reports:repair_export_csv", "text/csv; charset=utf-8"),
            ("reports:repair_export_excel", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
            ("reports:repair_export_pdf", "application/pdf"),
        ):
            exp = self.client.get(reverse(exp_url))
            self.assertEqual(exp.status_code, 200)
            self.assertEqual(exp["Content-Type"], ctype)

        # Verify AuditLogs captured Warranty, Claim, Repair, and Export
        self.assertTrue(AuditLog.objects.filter(module="Warranty", action=AuditLog.ACTION_CREATE).exists())
        self.assertTrue(AuditLog.objects.filter(module="WarrantyClaim", action=AuditLog.ACTION_CREATE).exists())
        self.assertTrue(AuditLog.objects.filter(module="RepairRequest", action=AuditLog.ACTION_CREATE).exists())
        self.assertGreaterEqual(AuditLog.objects.filter(module="Report", action=AuditLog.ACTION_EXPORT).count(), 9)


class CrossModuleIntegrityTests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="integrity_admin",
            email="integrity@example.com",
            first_name="Int",
            last_name="Admin",
            password="pass",
        )
        self.category = AssetCategory.objects.create(name="Laptops")
        self.asset_a = Asset.objects.create(
            asset_tag="LAP-INT-A",
            name="Asset A",
            category=self.category,
            status="available",
        )
        self.asset_b = Asset.objects.create(
            asset_tag="LAP-INT-B",
            name="Asset B",
            category=self.category,
            status="available",
        )
        self.employee = Employee.objects.create(
            employee_id="EMP-INT-01",
            first_name="Rafiq",
            last_name="Mia",
            email="rafiq@example.com",
            department="IT",
            status="active",
        )
        self.supplier = Vendor.objects.create(
            name="TechVendor",
            vendor_code="TV-01",
            vendor_type=Vendor.TYPE_SUPPLIER,
            is_active=True,
        )

    def test_cross_asset_claim_and_repair_ticket_links_rejected(self):
        from django.core.exceptions import ValidationError

        today = timezone.localdate()
        warranty_a = AssetWarranty.objects.create(
            asset=self.asset_a,
            warranty_provider=self.supplier,
            warranty_number="WRN-INT-A",
            warranty_type=AssetWarranty.TYPE_MANUFACTURER,
            start_date=today - timedelta(days=10),
            end_date=today + timedelta(days=90),
            status=AssetWarranty.STATUS_ACTIVE,
        )
        repair_b = RepairRequest.objects.create(
            asset=self.asset_b,
            repair_type=RepairRequest.TYPE_INTERNAL,
            status=RepairRequest.STATUS_REQUESTED,
            reported_date=today,
            problem_description="Screen issue on B",
        )
        bad_claim = WarrantyClaim(
            warranty=warranty_a,
            repair_request=repair_b,
            claim_date=today,
            claim_status=WarrantyClaim.STATUS_DRAFT,
        )
        with self.assertRaises(ValidationError) as ctx:
            bad_claim.full_clean()
        self.assertIn("repair_request", ctx.exception.message_dict)

        ticket_b = SupportTicket.objects.create(
            employee=self.employee,
            created_by=self.superuser,
            asset=self.asset_b,
            category="hardware",
            priority="medium",
            title="Battery issue on B",
            description="Needs check",
        )
        bad_repair = RepairRequest(
            asset=self.asset_a,
            ticket=ticket_b,
            repair_type=RepairRequest.TYPE_INTERNAL,
            status=RepairRequest.STATUS_REQUESTED,
            reported_date=today,
            problem_description="Mismatch ticket test",
        )
        with self.assertRaises(ValidationError) as r_ctx:
            bad_repair.full_clean()
        self.assertIn("ticket", r_ctx.exception.message_dict)

        generic_ticket = SupportTicket.objects.create(
            employee=self.employee,
            created_by=self.superuser,
            asset=None,
            category="other",
            priority="low",
            title="General issue",
            description="No asset set on ticket initially",
        )
        ok_repair = RepairRequest(
            asset=self.asset_a,
            ticket=generic_ticket,
            repair_type=RepairRequest.TYPE_INTERNAL,
            status=RepairRequest.STATUS_REQUESTED,
            reported_date=today,
            problem_description="Allowed when ticket has no asset",
        )
        ok_repair.full_clean()

    def test_repair_cannot_complete_while_linked_maintenance_is_open(self):
        from apps.maintenance.models import MaintenanceRecord
        from django.core.exceptions import ValidationError
        from .services import transition_repair_status_atomic

        today = timezone.localdate()
        self.client.force_login(self.superuser)
        self.client.post(
            reverse("warranty_repairs:repair_create"),
            {
                "asset": self.asset_a.pk,
                "repair_type": RepairRequest.TYPE_INTERNAL,
                "status": RepairRequest.STATUS_IN_PROGRESS,
                "reported_date": today.isoformat(),
                "problem_description": "Fan noise",
            },
        )
        repair = RepairRequest.objects.get(asset=self.asset_a)
        maint = MaintenanceRecord.objects.create(
            asset=self.asset_a,
            repair_request=repair,
            issue_title="Clean cooling fan",
            description="Reported maintenance task",
            maintenance_type="servicing",
            priority="medium",
            status="reported",
            reported_date=today,
            created_by=self.superuser,
        )

        with self.assertRaises(ValidationError):
            transition_repair_status_atomic(
                repair_pk=repair.pk,
                target_status=RepairRequest.STATUS_COMPLETED,
                user=self.superuser,
            )

        maint.status = "completed"
        maint.completion_date = today
        maint.save()

        completed = transition_repair_status_atomic(
            repair_pk=repair.pk,
            target_status=RepairRequest.STATUS_COMPLETED,
            user=self.superuser,
        )
        self.assertEqual(completed.status, RepairRequest.STATUS_COMPLETED)
        self.asset_a.refresh_from_db()
        self.assertEqual(self.asset_a.status, "available")



