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

        # Valid external repair created in Requested, then walked through lifecycle to Sent to Shop
        ext_resp = self.client.post(
            reverse("warranty_repairs:repair_create"),
            {
                "asset": self.asset.pk,
                "repair_type": RepairRequest.TYPE_EXTERNAL,
                "repair_shop": self.repair_shop.pk,
                "status": RepairRequest.STATUS_REQUESTED,
                "reported_date": today.isoformat(),
                "expected_return_date": (today + timedelta(days=5)).isoformat(),
                "estimated_cost": "120.00",
                "problem_description": "Fuser assembly replacement",
            },
        )
        repair = RepairRequest.objects.get(asset=self.asset)
        self.assertTrue(repair.repair_number.startswith("RPR-"))
        self.assertRedirects(ext_resp, reverse("warranty_repairs:repair_detail", args=[repair.pk]))
        for next_st in (
            RepairRequest.STATUS_DIAGNOSING,
            RepairRequest.STATUS_APPROVED,
            RepairRequest.STATUS_SENT_TO_SHOP,
        ):
            self.client.post(
                reverse("warranty_repairs:repair_detail", args=[repair.pk]),
                {"target_status": next_st},
            )
        repair.refresh_from_db()
        self.asset.refresh_from_db()
        self.assertEqual(repair.status, RepairRequest.STATUS_SENT_TO_SHOP)
        self.assertEqual(self.asset.status, "maintenance")
        self.assertEqual(repair.sent_date, today)

        # Cannot jump directly from sent_to_shop -> completed
        self.client.post(
            reverse("warranty_repairs:repair_detail", args=[repair.pk]),
            {
                "target_status": RepairRequest.STATUS_COMPLETED,
                "ready_for_use": "1",
            },
        )
        repair.refresh_from_db()
        self.assertEqual(repair.status, RepairRequest.STATUS_SENT_TO_SHOP)

        # Receive back from shop, then complete with explicit ready_for_use confirmation
        self.client.post(
            reverse("warranty_repairs:repair_detail", args=[repair.pk]),
            {"target_status": RepairRequest.STATUS_RETURNED_FROM_SHOP},
        )
        self.client.post(
            reverse("warranty_repairs:repair_detail", args=[repair.pk]),
            {
                "target_status": RepairRequest.STATUS_COMPLETED,
                "actual_cost": "135.50",
                "resolution_notes": "Replaced fuser and tested 20 pages.",
                "ready_for_use": "1",
            },
        )
        repair.refresh_from_db()
        self.asset.refresh_from_db()
        self.assertEqual(repair.status, RepairRequest.STATUS_COMPLETED)
        self.assertTrue(repair.ready_for_use)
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

        # Cannot bypass initial workflow status to dispatch an assigned asset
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
        self.assertTrue(blocked_repair.context["form"].errors.get("status"))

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
        self.assertTrue(assign_blocked.context["form"].errors.get("assets"))

        # Walk valid lifecycle and complete repair -> Asset stays available and Asset Detail shows full lifecycle
        for next_st in (
            RepairRequest.STATUS_DIAGNOSING,
            RepairRequest.STATUS_APPROVED,
            RepairRequest.STATUS_IN_PROGRESS,
        ):
            self.client.post(
                reverse("warranty_repairs:repair_detail", args=[repair.pk]),
                {"target_status": next_st},
            )
        self.client.post(
            reverse("warranty_repairs:repair_detail", args=[repair.pk]),
            {
                "target_status": RepairRequest.STATUS_COMPLETED,
                "actual_cost": "50.00",
                "ready_for_use": "1",
            },
        )
        repair.refresh_from_db()
        self.assertEqual(repair.status, RepairRequest.STATUS_COMPLETED)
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

        # 5. Create External Repair Request + advance to sent_to_shop + link Warranty Claim
        self.client.post(
            reverse("warranty_repairs:repair_create"),
            {
                "asset": asset.pk,
                "employee": emp.pk,
                "ticket": ticket.pk,
                "repair_type": RepairRequest.TYPE_EXTERNAL,
                "repair_shop": repair_shop.pk,
                "warranty": warranty.pk,
                "status": RepairRequest.STATUS_REQUESTED,
                "reported_date": today.isoformat(),
                "expected_return_date": (today + timedelta(days=3)).isoformat(),
                "estimated_cost": "200.00",
                "problem_description": "Replace motherboard I/O controller.",
            },
        )
        repair = RepairRequest.objects.get(ticket=ticket)
        for next_st in (
            RepairRequest.STATUS_DIAGNOSING,
            RepairRequest.STATUS_APPROVED,
            RepairRequest.STATUS_SENT_TO_SHOP,
        ):
            self.client.post(
                reverse("warranty_repairs:repair_detail", args=[repair.pk]),
                {"target_status": next_st},
            )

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

        # 6. Return from shop, complete Repair (with ready_for_use), approve/complete Claim, resolve Ticket
        self.client.post(
            reverse("warranty_repairs:repair_detail", args=[repair.pk]),
            {"target_status": RepairRequest.STATUS_RETURNED_FROM_SHOP},
        )
        self.client.post(
            reverse("warranty_repairs:repair_detail", args=[repair.pk]),
            {
                "target_status": RepairRequest.STATUS_COMPLETED,
                "actual_cost": "180.00",
                "resolution_notes": "Controller replaced and verified.",
                "ready_for_use": "1",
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
                "status": RepairRequest.STATUS_REQUESTED,
                "reported_date": today.isoformat(),
                "problem_description": "Fan noise",
            },
        )
        repair = RepairRequest.objects.get(asset=self.asset_a)
        for next_st in (
            RepairRequest.STATUS_DIAGNOSING,
            RepairRequest.STATUS_APPROVED,
            RepairRequest.STATUS_IN_PROGRESS,
        ):
            transition_repair_status_atomic(
                repair_pk=repair.pk,
                target_status=next_st,
                user=self.superuser,
            )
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
                ready_for_use=True,
                user=self.superuser,
            )

        maint.status = "completed"
        maint.completion_date = today
        maint.save()

        completed = transition_repair_status_atomic(
            repair_pk=repair.pk,
            target_status=RepairRequest.STATUS_COMPLETED,
            ready_for_use=True,
            user=self.superuser,
        )
        self.assertEqual(completed.status, RepairRequest.STATUS_COMPLETED)
        self.assertTrue(completed.ready_for_use)
        self.asset_a.refresh_from_db()
        self.assertEqual(self.asset_a.status, "available")


class NavigationSeparationPhase2Tests(TestCase):
    """Verify five independent top-level navigation sections, active states, and permissions."""

    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="nav_admin",
            email="nav_admin@example.com",
            first_name="Nav",
            last_name="Admin",
            password="pass",
        )
        self.repair_only = User.objects.create_user(
            username="nav_repair",
            email="nav_repair@example.com",
            password="pass",
        )
        self.repair_only.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="warranty_repairs",
                codename="view_repairrequest",
            )
        )
        self.warranty_only = User.objects.create_user(
            username="nav_warranty",
            email="nav_warranty@example.com",
            password="pass",
        )
        self.warranty_only.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="warranty_repairs",
                codename="view_assetwarranty",
            )
        )
        self.maintenance_only = User.objects.create_user(
            username="nav_maint",
            email="nav_maint@example.com",
            password="pass",
        )
        self.maintenance_only.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="maintenance",
                codename="view_maintenancerecord",
            )
        )
        self.no_perms = User.objects.create_user(
            username="nav_none",
            email="nav_none@example.com",
            password="pass",
        )

    def _extract_submenu_html(self, html, submenu_id):
        marker = f'id="{submenu_id}"'
        start = html.find(marker)
        self.assertNotEqual(start, -1, f"Expected submenu {submenu_id} in HTML")
        end = html.find("</ul>", start)
        self.assertNotEqual(end, -1, f"Expected closing </ul> for {submenu_id}")
        return html[start:end]

    def test_five_independent_top_level_sections_and_no_repair_under_warranty(self):
        self.client.force_login(self.superuser)
        resp = self.client.get(reverse("warranty_repairs:repair_list"))
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")

        self.assertNotIn("warrantyRepairsSubmenu", html)
        self.assertIn("warrantyClaimsSubmenu", html)
        self.assertIn("repairsSubmenu", html)

        submenu_html = self._extract_submenu_html(html, "warrantyClaimsSubmenu")
        self.assertIn("Warranty Management", submenu_html)
        self.assertIn("Warranty Claims", submenu_html)
        self.assertNotIn("Repair Management", submenu_html)
        self.assertNotIn("Repair History", submenu_html)

        repairs_submenu_html = self._extract_submenu_html(html, "repairsSubmenu")
        self.assertIn("Repair Management", repairs_submenu_html)
        self.assertIn("Repair History", repairs_submenu_html)

        for label in (
            "Helpdesk",
            "Maintenance Management",
            "Warranty &amp; Claims",
            "Repairs",
            "Repair Management",
            "Repair History",
        ):
            self.assertIn(label, html)

    def test_active_navigation_state_isolation_and_separated_headers(self):
        self.client.force_login(self.superuser)

        # Repair Management page: expands Repairs, active only on Repair Management, Warranty & Claims collapsed
        repair_resp = self.client.get(reverse("warranty_repairs:repair_list"))
        repair_html = repair_resp.content.decode("utf-8")
        self.assertNotContains(repair_resp, "Warranty &amp; Repair Management")
        self.assertContains(repair_resp, "Repair Management")
        self.assertIn('id="warrantyClaimsSubmenu"', repair_html)
        self.assertIn('id="repairsSubmenu"', repair_html)
        self.assertIn('class="sidebar-submenu collapse "\n                        id="warrantyClaimsSubmenu"', repair_html)
        self.assertIn('class="sidebar-submenu collapse show"\n                        id="repairsSubmenu"', repair_html)
        self.assertIn(
            f'href="{reverse("warranty_repairs:repair_list")}"\n                               class="sidebar-sublink active"',
            repair_html,
        )
        self.assertIn(
            f'href="{reverse("warranty_repairs:repair_history")}"\n                               class="sidebar-sublink "',
            repair_html,
        )

        # Repair History page: expands Repairs, active only on Repair History, read-only eyebrow, Warranty & Claims collapsed
        hist_resp = self.client.get(reverse("warranty_repairs:repair_history"))
        hist_html = hist_resp.content.decode("utf-8")
        self.assertNotContains(hist_resp, "Warranty &amp; Repair Management")
        self.assertContains(hist_resp, "Repair History &bull; Read-Only")
        self.assertIn('class="sidebar-submenu collapse "\n                        id="warrantyClaimsSubmenu"', hist_html)
        self.assertIn('class="sidebar-submenu collapse show"\n                        id="repairsSubmenu"', hist_html)
        self.assertIn(
            f'href="{reverse("warranty_repairs:repair_history")}"\n                               class="sidebar-sublink active"',
            hist_html,
        )
        self.assertIn(
            f'href="{reverse("warranty_repairs:repair_list")}"\n                               class="sidebar-sublink "',
            hist_html,
        )

        # Warranty List page: expands Warranty & Claims, Repairs collapsed & inactive
        warranty_resp = self.client.get(reverse("warranty_repairs:warranty_list"))
        warranty_html = warranty_resp.content.decode("utf-8")
        self.assertNotContains(warranty_resp, "Warranty &amp; Repair Management")
        self.assertContains(warranty_resp, "Warranty &amp; Claims")
        self.assertIn('class="sidebar-submenu collapse show"\n                        id="warrantyClaimsSubmenu"', warranty_html)
        self.assertIn('class="sidebar-submenu collapse "\n                        id="repairsSubmenu"', warranty_html)
        self.assertIn(
            f'href="{reverse("warranty_repairs:warranty_list")}"\n                               class="sidebar-sublink active"',
            warranty_html,
        )
        self.assertIn(
            f'href="{reverse("warranty_repairs:repair_list")}"\n                               class="sidebar-sublink "',
            warranty_html,
        )

        # Warranty Claims page: expands Warranty & Claims, Claims sublink active
        claim_resp = self.client.get(reverse("warranty_repairs:claim_list"))
        claim_html = claim_resp.content.decode("utf-8")
        self.assertNotContains(claim_resp, "Warranty &amp; Repair Management")
        self.assertIn('class="sidebar-submenu collapse show"\n                        id="warrantyClaimsSubmenu"', claim_html)
        self.assertIn(
            f'href="{reverse("warranty_repairs:claim_list")}"\n                               class="sidebar-sublink active"',
            claim_html,
        )

        # Maintenance Management & Helpdesk pages mark their respective top-level link active
        maint_resp = self.client.get(reverse("maintenance:maintenance_list"))
        self.assertEqual(maint_resp.status_code, 200)
        self.assertIn(
            f'href="{reverse("maintenance:maintenance_list")}"\n                       class="sidebar-link active"',
            maint_resp.content.decode("utf-8"),
        )

        helpdesk_resp = self.client.get(reverse("helpdesk:ticket_list"))
        self.assertEqual(helpdesk_resp.status_code, 200)
        self.assertIn(
            f'href="{reverse("helpdesk:ticket_list")}"\n                       class="sidebar-link active"',
            helpdesk_resp.content.decode("utf-8"),
        )

    def test_sidebar_visibility_respects_module_permissions(self):
        self.client.force_login(self.repair_only)
        resp = self.client.get(reverse("warranty_repairs:repair_list"))
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        self.assertIn("repairsSubmenu", html)
        self.assertIn("Repair Management", html)
        self.assertIn("Repair History", html)
        self.assertNotIn("warrantyClaimsSubmenu", html)
        self.assertNotIn('title="Maintenance Management"', html)
        self.assertNotIn('title="Helpdesk"', html)

        self.client.force_login(self.warranty_only)
        resp = self.client.get(reverse("warranty_repairs:warranty_list"))
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        self.assertIn("warrantyClaimsSubmenu", html)
        self.assertIn("Warranty Management", html)
        self.assertNotIn("Warranty Claims", html)
        self.assertNotIn("repairsSubmenu", html)
        self.assertNotIn("Repair Management", html)
        self.assertNotIn("Repair History", html)

        self.client.force_login(self.maintenance_only)
        resp = self.client.get(reverse("maintenance:maintenance_list"))
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        self.assertIn("Maintenance Management", html)
        self.assertNotIn("warrantyClaimsSubmenu", html)
        self.assertNotIn("repairsSubmenu", html)
        self.assertNotIn("Repair Management", html)
        self.assertNotIn("Repair History", html)

        self.client.force_login(self.no_perms)
        self.assertEqual(self.client.get(reverse("warranty_repairs:repair_list")).status_code, 403)
        self.assertEqual(self.client.get(reverse("warranty_repairs:repair_history")).status_code, 403)
        self.assertEqual(self.client.get(reverse("warranty_repairs:warranty_list")).status_code, 403)
        self.assertEqual(self.client.get(reverse("maintenance:maintenance_list")).status_code, 403)


class RepairWorkflowPhase3Tests(TestCase):
    """Comprehensive Phase 3 tests for RepairRequest workflow, bug fixes, and asset locking."""

    def setUp(self):
        from apps.maintenance.models import MaintenanceRecord

        self.MaintenanceRecord = MaintenanceRecord
        self.superuser = User.objects.create_superuser(
            username="p3_admin",
            email="p3_admin@example.com",
            first_name="P3",
            last_name="Admin",
            password="pass",
        )
        self.tech = User.objects.create_user(
            username="p3_tech",
            email="p3_tech@example.com",
            password="pass",
        )
        self.tech.user_permissions.add(
            *Permission.objects.filter(
                content_type__app_label="warranty_repairs",
                codename__in=("view_repairrequest", "add_repairrequest", "change_repairrequest"),
            )
        )
        self.category = AssetCategory.objects.create(name="Laptops")
        self.asset = Asset.objects.create(
            asset_tag="LAP-P3-001",
            name="ThinkPad X1 P3",
            category=self.category,
            status="available",
        )
        self.asset2 = Asset.objects.create(
            asset_tag="LAP-P3-002",
            name="Latitude P3",
            category=self.category,
            status="available",
        )
        self.supplier = Vendor.objects.create(
            name="Supplier P3",
            vendor_type=Vendor.TYPE_SUPPLIER,
            is_active=True,
        )
        self.shop = Vendor.objects.create(
            name="Repair Lab P3",
            vendor_type=Vendor.TYPE_REPAIR_SHOP,
            is_active=True,
        )
        today = timezone.localdate()
        self.warranty = AssetWarranty.objects.create(
            asset=self.asset,
            warranty_provider=self.supplier,
            warranty_number="WRN-P3-01",
            warranty_type=AssetWarranty.TYPE_MANUFACTURER,
            start_date=today - timedelta(days=20),
            end_date=today + timedelta(days=200),
            status=AssetWarranty.STATUS_ACTIVE,
            created_by=self.superuser,
        )
        self.other_warranty = AssetWarranty.objects.create(
            asset=self.asset2,
            warranty_provider=self.supplier,
            warranty_number="WRN-P3-02",
            warranty_type=AssetWarranty.TYPE_MANUFACTURER,
            start_date=today - timedelta(days=20),
            end_date=today + timedelta(days=200),
            status=AssetWarranty.STATUS_ACTIVE,
            created_by=self.superuser,
        )
        self.employee = Employee.objects.create(
            employee_id="EMP-P3-01",
            first_name="Amina",
            last_name="Begum",
            email="amina.p3@example.com",
            department="IT",
            status="active",
        )

    def test_repair_update_no_nameerror_and_saves_new_fields(self):
        today = timezone.localdate()
        self.client.force_login(self.superuser)

        create_resp = self.client.post(
            reverse("warranty_repairs:repair_create"),
            {
                "asset": self.asset.pk,
                "repair_type": RepairRequest.TYPE_INTERNAL,
                "priority": RepairRequest.PRIORITY_HIGH,
                "assigned_technician": self.tech.pk,
                "warranty": self.warranty.pk,
                "status": RepairRequest.STATUS_REQUESTED,
                "reported_date": today.isoformat(),
                "problem_description": "Overheating under load",
                "diagnosis": "Dust clogged heatsink",
            },
        )
        repair = RepairRequest.objects.get(asset=self.asset)
        self.assertRedirects(create_resp, reverse("warranty_repairs:repair_detail", args=[repair.pk]))
        self.assertEqual(repair.priority, RepairRequest.PRIORITY_HIGH)
        self.assertEqual(repair.assigned_technician, self.tech)
        self.assertEqual(repair.warranty, self.warranty)

        # POST to repair_update used to raise NameError: target_status is not defined
        update_resp = self.client.post(
            reverse("warranty_repairs:repair_update", args=[repair.pk]),
            {
                "repair_type": RepairRequest.TYPE_INTERNAL,
                "priority": RepairRequest.PRIORITY_CRITICAL,
                "assigned_technician": self.tech.pk,
                "warranty": self.warranty.pk,
                "status": RepairRequest.STATUS_DIAGNOSING,
                "reported_date": today.isoformat(),
                "problem_description": "Overheating under load",
                "diagnosis": "Thermal paste dried out and fan bearing noisy",
                "work_performed": "Opened chassis and inspected fan",
                "parts_used": "Thermal paste tube",
                "resolution_notes": "Pending replacement fan",
            },
        )
        self.assertRedirects(update_resp, reverse("warranty_repairs:repair_detail", args=[repair.pk]))
        repair.refresh_from_db()
        self.assertEqual(repair.priority, RepairRequest.PRIORITY_CRITICAL)
        self.assertEqual(repair.status, RepairRequest.STATUS_DIAGNOSING)
        self.assertEqual(repair.parts_used, "Thermal paste tube")

        # Cross-asset warranty rejected on edit
        bad_warranty_resp = self.client.post(
            reverse("warranty_repairs:repair_update", args=[repair.pk]),
            {
                "repair_type": RepairRequest.TYPE_INTERNAL,
                "priority": RepairRequest.PRIORITY_HIGH,
                "warranty": self.other_warranty.pk,
                "status": RepairRequest.STATUS_DIAGNOSING,
                "reported_date": today.isoformat(),
                "problem_description": "Overheating",
            },
        )
        self.assertEqual(bad_warranty_resp.status_code, 200)
        self.assertTrue(bad_warranty_resp.context["form"].errors.get("warranty"))

    def test_delete_maintenance_during_active_repair_keeps_asset_in_maintenance(self):
        from apps.maintenance.services import delete_maintenance_record_atomic
        from .services import transition_repair_status_atomic

        today = timezone.localdate()
        self.client.force_login(self.superuser)

        repair = RepairRequest.objects.create(
            asset=self.asset,
            repair_type=RepairRequest.TYPE_INTERNAL,
            status=RepairRequest.STATUS_REQUESTED,
            reported_date=today,
            problem_description="Screen hinge broken",
            created_by=self.superuser,
        )
        transition_repair_status_atomic(repair.pk, RepairRequest.STATUS_DIAGNOSING, user=self.superuser)
        transition_repair_status_atomic(repair.pk, RepairRequest.STATUS_APPROVED, user=self.superuser)
        transition_repair_status_atomic(repair.pk, RepairRequest.STATUS_IN_PROGRESS, user=self.superuser)
        self.asset.refresh_from_db()
        self.assertEqual(self.asset.status, "maintenance")

        maint = self.MaintenanceRecord.objects.create(
            asset=self.asset,
            repair_request=repair,
            issue_title="Hinge disassembly",
            description="Active linked maintenance task",
            status="in_progress",
            reported_date=today,
            start_date=today,
            created_by=self.superuser,
        )

        delete_maintenance_record_atomic(maint.pk, user=self.superuser)
        self.asset.refresh_from_db()
        self.assertEqual(self.asset.status, "maintenance")

    def test_duplicate_active_repair_prevented_at_form_and_model_layers(self):
        from django.core.exceptions import ValidationError

        today = timezone.localdate()
        self.client.force_login(self.superuser)
        first = RepairRequest.objects.create(
            asset=self.asset,
            repair_type=RepairRequest.TYPE_INTERNAL,
            status=RepairRequest.STATUS_REQUESTED,
            reported_date=today,
            problem_description="First open repair",
            created_by=self.superuser,
        )

        # Form/view layer rejects duplicate open repair even when first is only Requested
        dup_resp = self.client.post(
            reverse("warranty_repairs:repair_create"),
            {
                "asset": self.asset.pk,
                "repair_type": RepairRequest.TYPE_INTERNAL,
                "status": RepairRequest.STATUS_REQUESTED,
                "reported_date": today.isoformat(),
                "problem_description": "Second duplicate repair",
            },
        )
        self.assertEqual(dup_resp.status_code, 200)
        self.assertTrue(dup_resp.context["form"].errors.get("asset"))
        self.assertEqual(RepairRequest.objects.filter(asset=self.asset).count(), 1)

        # Model validation also rejects duplicate open repair
        dup_model = RepairRequest(
            asset=self.asset,
            repair_type=RepairRequest.TYPE_INTERNAL,
            status=RepairRequest.STATUS_DIAGNOSING,
            reported_date=today,
            problem_description="Bypass attempt",
        )
        with self.assertRaises(ValidationError) as ctx:
            dup_model.full_clean()
        self.assertIn("asset", ctx.exception.message_dict)
        self.assertEqual(first.status, RepairRequest.STATUS_REQUESTED)

    def test_valid_and_invalid_transitions_external_return_and_ready_for_use(self):
        from django.core.exceptions import ValidationError
        from .services import transition_repair_status_atomic

        today = timezone.localdate()
        self.client.force_login(self.superuser)

        # Cannot create directly as approved / in_progress / sent_to_shop
        for skipped_status in (
            RepairRequest.STATUS_APPROVED,
            RepairRequest.STATUS_IN_PROGRESS,
            RepairRequest.STATUS_SENT_TO_SHOP,
        ):
            resp = self.client.post(
                reverse("warranty_repairs:repair_create"),
                {
                    "asset": self.asset.pk,
                    "repair_type": RepairRequest.TYPE_EXTERNAL,
                    "repair_shop": self.shop.pk,
                    "status": skipped_status,
                    "reported_date": today.isoformat(),
                    "problem_description": "Skip attempt",
                },
            )
            self.assertEqual(resp.status_code, 200)
            self.assertTrue(resp.context["form"].errors.get("status"))

        repair = RepairRequest.objects.create(
            asset=self.asset,
            repair_type=RepairRequest.TYPE_EXTERNAL,
            repair_shop=self.shop,
            status=RepairRequest.STATUS_REQUESTED,
            reported_date=today,
            problem_description="Broken display panel",
            created_by=self.superuser,
        )

        # Cannot bypass diagnosing / approval
        for illegal in (
            RepairRequest.STATUS_APPROVED,
            RepairRequest.STATUS_IN_PROGRESS,
            RepairRequest.STATUS_SENT_TO_SHOP,
            RepairRequest.STATUS_COMPLETED,
        ):
            with self.assertRaises(ValidationError):
                transition_repair_status_atomic(repair.pk, illegal, user=self.superuser)

        transition_repair_status_atomic(
            repair.pk,
            RepairRequest.STATUS_DIAGNOSING,
            diagnosis="LCD panel cracked",
            user=self.superuser,
        )
        # Cannot jump diagnosing -> sent_to_shop without approval
        with self.assertRaises(ValidationError):
            transition_repair_status_atomic(
                repair.pk, RepairRequest.STATUS_SENT_TO_SHOP, user=self.superuser
            )

        transition_repair_status_atomic(
            repair.pk, RepairRequest.STATUS_WAITING_APPROVAL, user=self.superuser
        )
        # Cannot jump waiting_approval -> completed
        with self.assertRaises(ValidationError):
            transition_repair_status_atomic(
                repair.pk, RepairRequest.STATUS_COMPLETED, ready_for_use=True, user=self.superuser
            )

        transition_repair_status_atomic(
            repair.pk, RepairRequest.STATUS_APPROVED, user=self.superuser
        )
        transition_repair_status_atomic(
            repair.pk, RepairRequest.STATUS_SENT_TO_SHOP, user=self.superuser
        )
        self.asset.refresh_from_db()
        self.assertEqual(self.asset.status, "maintenance")

        # Cannot bypass returned_from_shop for external repair
        with self.assertRaises(ValidationError):
            transition_repair_status_atomic(
                repair.pk,
                RepairRequest.STATUS_COMPLETED,
                ready_for_use=True,
                user=self.superuser,
            )

        transition_repair_status_atomic(
            repair.pk, RepairRequest.STATUS_RETURNED_FROM_SHOP, user=self.superuser
        )

        # Cannot complete without explicit ready_for_use confirmation
        with self.assertRaises(ValidationError):
            transition_repair_status_atomic(
                repair.pk,
                RepairRequest.STATUS_COMPLETED,
                ready_for_use=False,
                user=self.superuser,
            )
        self.client.post(
            reverse("warranty_repairs:repair_detail", args=[repair.pk]),
            {"target_status": RepairRequest.STATUS_COMPLETED},
        )
        repair.refresh_from_db()
        self.assertEqual(repair.status, RepairRequest.STATUS_RETURNED_FROM_SHOP)
        self.asset.refresh_from_db()
        self.assertEqual(self.asset.status, "maintenance")

        # Complete with ready_for_use confirmation -> asset returns to available
        self.client.post(
            reverse("warranty_repairs:repair_detail", args=[repair.pk]),
            {
                "target_status": RepairRequest.STATUS_COMPLETED,
                "ready_for_use": "1",
                "actual_cost": "250.00",
                "work_performed": "Replaced LCD panel",
                "parts_used": "14-inch IPS panel",
            },
        )
        repair.refresh_from_db()
        self.asset.refresh_from_db()
        self.assertEqual(repair.status, RepairRequest.STATUS_COMPLETED)
        self.assertTrue(repair.ready_for_use)
        self.assertEqual(repair.work_performed, "Replaced LCD panel")
        self.assertEqual(self.asset.status, "available")

    def test_cancelled_pre_execution_repair_preserves_asset_status_and_overlapping_holds(self):
        from .services import transition_repair_status_atomic

        today = timezone.localdate()

        # Asset already in maintenance (e.g. from damaged return) — cancelling a Requested repair must NOT make it available
        self.asset.status = "maintenance"
        self.asset.save(update_fields=["status"])
        pre_exec = RepairRequest.objects.create(
            asset=self.asset,
            repair_type=RepairRequest.TYPE_INTERNAL,
            status=RepairRequest.STATUS_REQUESTED,
            reported_date=today,
            problem_description="Initial inspection cancelled",
            created_by=self.superuser,
        )
        transition_repair_status_atomic(pre_exec.pk, RepairRequest.STATUS_CANCELLED, user=self.superuser)
        self.asset.refresh_from_db()
        self.assertEqual(self.asset.status, "maintenance")

        # Overlapping active assignment prevents repair completion from marking asset available
        Assignment.objects.create(
            employee=self.employee,
            asset=self.asset2,
            assigned_date=today,
        )
        self.asset2.status = "assigned"
        self.asset2.save(update_fields=["status"])
        overlap_repair = RepairRequest.objects.create(
            asset=self.asset2,
            repair_type=RepairRequest.TYPE_INTERNAL,
            status=RepairRequest.STATUS_RETURNED_FROM_SHOP,
            reported_date=today,
            problem_description="Overlap check",
            created_by=self.superuser,
        )
        transition_repair_status_atomic(
            overlap_repair.pk,
            RepairRequest.STATUS_COMPLETED,
            ready_for_use=True,
            user=self.superuser,
        )
        self.asset2.refresh_from_db()
        self.assertEqual(self.asset2.status, "assigned")

        # Cancelling an active repair while an in-progress maintenance exists keeps asset in maintenance
        active_repair = RepairRequest.objects.create(
            asset=self.asset,
            repair_type=RepairRequest.TYPE_INTERNAL,
            status=RepairRequest.STATUS_IN_PROGRESS,
            reported_date=today,
            started_date=today,
            problem_description="Active repair with concurrent maintenance",
            created_by=self.superuser,
        )
        self.MaintenanceRecord.objects.create(
            asset=self.asset,
            repair_request=None,
            issue_title="Separate active maintenance",
            description="Still in progress",
            status="in_progress",
            reported_date=today,
            start_date=today,
            created_by=self.superuser,
        )
        transition_repair_status_atomic(active_repair.pk, RepairRequest.STATUS_CANCELLED, user=self.superuser)
        self.asset.refresh_from_db()
        self.assertEqual(self.asset.status, "maintenance")

    def test_internal_repair_sets_started_date_and_blocks_shop_statuses(self):
        from django.core.exceptions import ValidationError
        from .services import transition_repair_status_atomic

        today = timezone.localdate()
        repair = RepairRequest.objects.create(
            asset=self.asset,
            repair_type=RepairRequest.TYPE_INTERNAL,
            status=RepairRequest.STATUS_REQUESTED,
            reported_date=today,
            problem_description="RAM upgrade",
            created_by=self.superuser,
        )
        transition_repair_status_atomic(repair.pk, RepairRequest.STATUS_DIAGNOSING, user=self.superuser)
        transition_repair_status_atomic(repair.pk, RepairRequest.STATUS_APPROVED, user=self.superuser)
        with self.assertRaises(ValidationError):
            transition_repair_status_atomic(
                repair.pk, RepairRequest.STATUS_SENT_TO_SHOP, user=self.superuser
            )
        transition_repair_status_atomic(repair.pk, RepairRequest.STATUS_IN_PROGRESS, user=self.superuser)
        repair.refresh_from_db()
        self.assertEqual(repair.started_date, today)
        self.asset.refresh_from_db()
        self.assertEqual(self.asset.status, "maintenance")


class SmartFormsAndHandoffsPhase4Tests(TestCase):
    """Phase 4 tests for smart forms, department handoffs, cross-asset safety, and permissions."""

    def setUp(self):
        from apps.maintenance.models import MaintenanceRecord

        self.MaintenanceRecord = MaintenanceRecord
        self.superuser = User.objects.create_superuser(
            username="p4_admin",
            email="p4_admin@example.com",
            first_name="P4",
            last_name="Admin",
            password="pass",
        )
        self.emp_user_a = User.objects.create_user(
            username="p4_empa",
            email="p4_empa@example.com",
            password="pass",
        )
        self.viewer_only = User.objects.create_user(
            username="p4_viewer",
            email="p4_viewer@example.com",
            password="pass",
        )
        self.viewer_only.user_permissions.add(
            Permission.objects.get(content_type__app_label="assets", codename="view_asset")
        )
        self.emp_a = Employee.objects.create(
            user=self.emp_user_a,
            employee_id="EMP-P4-A",
            first_name="Tariq",
            last_name="Hasan",
            email="tariq.p4@example.com",
            department="Finance",
            status="active",
        )
        self.emp_b = Employee.objects.create(
            employee_id="EMP-P4-B",
            first_name="Nusrat",
            last_name="Jahan",
            email="nusrat.p4@example.com",
            department="HR",
            status="active",
        )
        self.category = AssetCategory.objects.create(name="Laptops")
        self.asset_a = Asset.objects.create(
            asset_tag="LAP-P4-A",
            name="ThinkPad A",
            category=self.category,
            status="available",
        )
        self.asset_b = Asset.objects.create(
            asset_tag="LAP-P4-B",
            name="Latitude B",
            category=self.category,
            status="available",
        )
        self.asset_c = Asset.objects.create(
            asset_tag="LAP-P4-C",
            name="EliteBook C",
            category=self.category,
            status="available",
        )
        today = timezone.localdate()
        Assignment.objects.create(
            employee=self.emp_a,
            asset=self.asset_a,
            assigned_date=today - timedelta(days=5),
        )
        self.asset_a.status = "assigned"
        self.asset_a.save(update_fields=["status"])

        Assignment.objects.create(
            employee=self.emp_b,
            asset=self.asset_b,
            assigned_date=today - timedelta(days=5),
        )
        self.asset_b.status = "assigned"
        self.asset_b.save(update_fields=["status"])

        self.supplier = Vendor.objects.create(
            name="Dell Care P4",
            vendor_type=Vendor.TYPE_SUPPLIER,
            is_active=True,
        )
        self.warranty_c = AssetWarranty.objects.create(
            asset=self.asset_c,
            warranty_provider=self.supplier,
            warranty_number="WRN-P4-C",
            warranty_type=AssetWarranty.TYPE_MANUFACTURER,
            start_date=today - timedelta(days=30),
            end_date=today + timedelta(days=300),
            status=AssetWarranty.STATUS_ACTIVE,
            created_by=self.superuser,
        )
        self.warranty_b = AssetWarranty.objects.create(
            asset=self.asset_b,
            warranty_provider=self.supplier,
            warranty_number="WRN-P4-B",
            warranty_type=AssetWarranty.TYPE_MANUFACTURER,
            start_date=today - timedelta(days=30),
            end_date=today + timedelta(days=300),
            status=AssetWarranty.STATUS_ACTIVE,
            created_by=self.superuser,
        )

    def test_employee_helpdesk_form_scopes_assets_to_own_assigned_assets(self):
        self.client.force_login(self.emp_user_a)
        get_resp = self.client.get(reverse("helpdesk:ticket_create"))
        self.assertEqual(get_resp.status_code, 200)
        asset_qs = list(get_resp.context["form"].fields["asset"].queryset)
        self.assertEqual(asset_qs, [self.asset_a])

        # Attempting to spoof another employee's asset is rejected
        bad_resp = self.client.post(
            reverse("helpdesk:ticket_create"),
            {
                "asset": self.asset_b.pk,
                "category": "hardware",
                "priority": "medium",
                "title": "Spoofed asset attempt",
                "description": "Trying to log ticket against another employee asset.",
            },
        )
        self.assertEqual(bad_resp.status_code, 200)
        self.assertTrue(bad_resp.context["form"].errors.get("asset"))
        self.assertFalse(SupportTicket.objects.filter(title="Spoofed asset attempt").exists())

        # Valid own asset succeeds and associates own employee automatically
        ok_resp = self.client.post(
            reverse("helpdesk:ticket_create"),
            {
                "asset": self.asset_a.pk,
                "category": "hardware",
                "priority": "high",
                "title": "Trackpad glitch",
                "description": "Cursor jumps intermittently.",
            },
        )
        ticket = SupportTicket.objects.get(title="Trackpad glitch")
        self.assertRedirects(ok_resp, reverse("helpdesk:ticket_detail", args=[ticket.pk]))
        self.assertEqual(ticket.employee, self.emp_a)
        self.assertEqual(ticket.asset, self.asset_a)

    def test_helpdesk_to_maintenance_handoff_and_direct_resolution_block(self):
        today = timezone.localdate()
        self.client.force_login(self.superuser)
        ticket = SupportTicket.objects.create(
            employee=self.emp_a,
            created_by=self.superuser,
            asset=self.asset_c,
            category="hardware",
            priority="high",
            title="Battery calibration needed",
            description="Battery indicator jumps from 40% to 5%.",
        )
        self.client.post(
            reverse("helpdesk:ticket_detail", args=[ticket.pk]),
            {"action": "assign", "assigned_to": self.superuser.pk},
        )
        self.client.post(
            reverse("helpdesk:ticket_detail", args=[ticket.pk]),
            {"action": "status", "status": SupportTicket.STATUS_IN_PROGRESS},
        )

        # GET handoff prefills ticket, asset, title, description, priority and renders summary card
        form_resp = self.client.get(
            f"{reverse('maintenance:maintenance_create')}?ticket={ticket.pk}"
        )
        self.assertEqual(form_resp.status_code, 200)
        init = form_resp.context["form"].initial
        self.assertEqual(init["ticket"], ticket.pk)
        self.assertEqual(init["asset"], self.asset_c.pk)
        self.assertEqual(init["issue_title"], ticket.title)
        self.assertEqual(init["priority"], "high")
        self.assertContains(form_resp, ticket.ticket_id)

        # Invalid/mismatched asset+ticket GET parameters handled cleanly
        bad_get = self.client.get(
            f"{reverse('maintenance:maintenance_create')}?asset={self.asset_b.pk}&ticket={ticket.pk}"
        )
        self.assertEqual(bad_get.status_code, 200)
        self.assertIsNone(bad_get.context["prefilled_ticket"])

        # Create maintenance linked directly to ticket
        post_resp = self.client.post(
            reverse("maintenance:maintenance_create"),
            {
                "asset": self.asset_c.pk,
                "ticket": ticket.pk,
                "issue_title": ticket.title,
                "description": ticket.description,
                "maintenance_type": "servicing",
                "priority": "high",
                "status": "reported",
                "reported_date": today.isoformat(),
            },
        )
        maint = self.MaintenanceRecord.objects.get(ticket=ticket)
        self.assertRedirects(post_resp, reverse("maintenance:maintenance_detail", args=[maint.pk]))
        self.assertContains(
            self.client.get(reverse("maintenance:maintenance_detail", args=[maint.pk])),
            ticket.ticket_id,
        )

        # Ticket detail shows linked Maintenance and blocks resolving while direct maintenance is open
        t_detail = self.client.get(reverse("helpdesk:ticket_detail", args=[ticket.pk]))
        self.assertContains(t_detail, maint.issue_title)
        self.assertContains(t_detail, "Create Maintenance")
        self.assertContains(t_detail, "Send for Repair")

        self.client.post(
            reverse("helpdesk:ticket_detail", args=[ticket.pk]),
            {
                "action": "status",
                "status": SupportTicket.STATUS_RESOLVED,
                "resolution_notes": "Premature attempt",
            },
        )
        ticket.refresh_from_db()
        self.assertEqual(ticket.status, SupportTicket.STATUS_IN_PROGRESS)

        # Duplicate open maintenance on same asset rejected
        dup_m = self.client.post(
            reverse("maintenance:maintenance_create"),
            {
                "asset": self.asset_c.pk,
                "ticket": ticket.pk,
                "issue_title": "Duplicate",
                "description": "Duplicate attempt",
                "maintenance_type": "servicing",
                "priority": "medium",
                "status": "reported",
                "reported_date": today.isoformat(),
            },
        )
        self.assertEqual(dup_m.status_code, 200)
        self.assertEqual(self.MaintenanceRecord.objects.filter(asset=self.asset_c).count(), 1)

    def test_helpdesk_to_repair_auto_warranty_and_repair_to_claim_handoff(self):
        today = timezone.localdate()
        self.client.force_login(self.superuser)
        ticket = SupportTicket.objects.create(
            employee=self.emp_a,
            created_by=self.superuser,
            asset=self.asset_c,
            category="hardware",
            priority="critical",
            title="SSD failure",
            description="Drive not detected on boot.",
        )

        # Repair create prefills asset, ticket, employee, priority, description AND active warranty
        rep_get = self.client.get(
            f"{reverse('warranty_repairs:repair_create')}?ticket={ticket.pk}"
        )
        self.assertEqual(rep_get.status_code, 200)
        init = rep_get.context["form"].initial
        self.assertEqual(init["asset"], self.asset_c.pk)
        self.assertEqual(init["ticket"], ticket.pk)
        self.assertEqual(init["employee"], self.emp_a.pk)
        self.assertEqual(init["priority"], "critical")
        self.assertEqual(init["warranty"], self.warranty_c.pk)
        self.assertContains(rep_get, "WRN-P4-C")

        # Mismatched warranty GET param ignored safely
        mismatch_get = self.client.get(
            f"{reverse('warranty_repairs:repair_create')}?ticket={ticket.pk}&warranty={self.warranty_b.pk}"
        )
        self.assertEqual(mismatch_get.status_code, 200)
        self.assertIsNone(mismatch_get.context["prefilled_warranty"])

        # Create repair with linked warranty
        self.client.post(
            reverse("warranty_repairs:repair_create"),
            {
                "asset": self.asset_c.pk,
                "ticket": ticket.pk,
                "employee": self.emp_a.pk,
                "warranty": self.warranty_c.pk,
                "repair_type": RepairRequest.TYPE_INTERNAL,
                "priority": "critical",
                "status": RepairRequest.STATUS_REQUESTED,
                "reported_date": today.isoformat(),
                "estimated_cost": "180.00",
                "problem_description": "Drive not detected on boot.",
            },
        )
        repair = RepairRequest.objects.get(ticket=ticket)

        # Repair detail shows active warranty, View Asset, View Related Ticket, Create Warranty Claim
        r_detail = self.client.get(reverse("warranty_repairs:repair_detail", args=[repair.pk]))
        self.assertContains(r_detail, "View Asset")
        self.assertContains(r_detail, "View Related Ticket")
        self.assertContains(r_detail, "Create Warranty Claim")
        self.assertContains(r_detail, "WRN-P4-C")

        # Claim create from repair prefills warranty, vendor, repair_request, amount and scopes repair choices
        c_get = self.client.get(
            f"{reverse('warranty_repairs:claim_create')}?warranty={self.warranty_c.pk}&repair_request={repair.pk}"
        )
        self.assertEqual(c_get.status_code, 200)
        c_init = c_get.context["form"].initial
        self.assertEqual(c_init["warranty"], self.warranty_c.pk)
        self.assertEqual(c_init["repair_request"], repair.pk)
        self.assertEqual(c_init["vendor"], self.supplier.pk)
        self.assertEqual(list(c_get.context["form"].fields["repair_request"].queryset), [repair])

        # Cross-asset warranty + repair POST rejected by WarrantyClaimCreateForm
        bad_claim = self.client.post(
            reverse("warranty_repairs:claim_create"),
            {
                "warranty": self.warranty_b.pk,
                "repair_request": repair.pk,
                "claim_date": today.isoformat(),
                "claim_status": WarrantyClaim.STATUS_DRAFT,
                "description": "Cross-asset attempt",
            },
        )
        self.assertEqual(bad_claim.status_code, 200)
        self.assertTrue(bad_claim.context["form"].errors.get("repair_request"))

        # Valid claim saves cleanly
        ok_claim = self.client.post(
            reverse("warranty_repairs:claim_create"),
            {
                "warranty": self.warranty_c.pk,
                "repair_request": repair.pk,
                "claim_date": today.isoformat(),
                "vendor": self.supplier.pk,
                "claim_status": WarrantyClaim.STATUS_SUBMITTED,
                "claim_amount": "180.00",
                "description": "Covered SSD replacement",
            },
        )
        claim = WarrantyClaim.objects.get(repair_request=repair)
        self.assertRedirects(ok_claim, reverse("warranty_repairs:claim_detail", args=[claim.pk]))

    def test_asset_detail_handoff_buttons_respect_permissions(self):
        self.client.force_login(self.viewer_only)
        viewer_resp = self.client.get(reverse("asset_detail", args=[self.asset_c.pk]))
        self.assertEqual(viewer_resp.status_code, 200)
        self.assertNotContains(viewer_resp, "Create Maintenance")
        self.assertNotContains(viewer_resp, "New Repair")
        self.assertNotContains(viewer_resp, "Add Warranty")

        self.client.force_login(self.superuser)
        admin_resp = self.client.get(reverse("asset_detail", args=[self.asset_c.pk]))
        self.assertEqual(admin_resp.status_code, 200)
        self.assertContains(admin_resp, "Create Maintenance")
        self.assertContains(admin_resp, "New Repair")
        self.assertContains(admin_resp, "Add Warranty")


class RepairHistoryAndCrossModulePhase5To7Tests(TestCase):
    """Phase 5–7 tests for dynamic read-only Repair History, filters, permissions, and vendor separation."""

    def setUp(self):
        from apps.maintenance.models import MaintenanceRecord
        from .services import transition_repair_status_atomic

        self.MaintenanceRecord = MaintenanceRecord
        self.transition_repair = transition_repair_status_atomic

        self.superuser = User.objects.create_superuser(
            username="p5_admin",
            email="p5_admin@example.com",
            first_name="P5",
            last_name="Admin",
            password="pass",
        )
        self.repair_viewer = User.objects.create_user(
            username="p5_repview",
            email="p5_repview@example.com",
            password="pass",
        )
        self.repair_viewer.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="warranty_repairs",
                codename="view_repairrequest",
            )
        )
        self.category = AssetCategory.objects.create(name="Laptops")
        self.asset = Asset.objects.create(
            asset_tag="LAP-P5-01",
            name="ThinkPad P5",
            category=self.category,
            status="available",
        )
        self.supplier_only = Vendor.objects.create(
            name="Supplier Only P5",
            vendor_type=Vendor.TYPE_SUPPLIER,
            is_active=True,
        )
        self.repair_shop = Vendor.objects.create(
            name="Workshop P5",
            vendor_type=Vendor.TYPE_REPAIR_SHOP,
            is_active=True,
        )
        self.employee = Employee.objects.create(
            employee_id="EMP-P5-01",
            first_name="Karim",
            last_name="Ali",
            email="karim.p5@example.com",
            department="Engineering",
            status="active",
        )
        today = timezone.localdate()
        self.ticket = SupportTicket.objects.create(
            employee=self.employee,
            created_by=self.superuser,
            asset=self.asset,
            category="hardware",
            priority="high",
            title="Hinge snapped",
            description="Left hinge detached from lid.",
        )
        self.warranty = AssetWarranty.objects.create(
            asset=self.asset,
            warranty_provider=self.supplier_only,
            warranty_number="WRN-P5-01",
            warranty_type=AssetWarranty.TYPE_MANUFACTURER,
            start_date=today - timedelta(days=30),
            end_date=today + timedelta(days=300),
            status=AssetWarranty.STATUS_ACTIVE,
            created_by=self.superuser,
        )
        self.repair = RepairRequest.objects.create(
            asset=self.asset,
            employee=self.employee,
            ticket=self.ticket,
            warranty=self.warranty,
            repair_type=RepairRequest.TYPE_EXTERNAL,
            repair_shop=self.repair_shop,
            status=RepairRequest.STATUS_REQUESTED,
            reported_date=today - timedelta(days=2),
            problem_description="Left hinge detached from lid.",
            created_by=self.superuser,
        )
        self.transition_repair(self.repair.pk, RepairRequest.STATUS_DIAGNOSING, diagnosis="Broken hinge bracket", user=self.superuser)
        self.transition_repair(self.repair.pk, RepairRequest.STATUS_APPROVED, user=self.superuser)
        self.transition_repair(self.repair.pk, RepairRequest.STATUS_SENT_TO_SHOP, user=self.superuser)
        self.transition_repair(self.repair.pk, RepairRequest.STATUS_RETURNED_FROM_SHOP, user=self.superuser)
        self.transition_repair(
            self.repair.pk,
            RepairRequest.STATUS_COMPLETED,
            ready_for_use=True,
            actual_cost=Decimal("95.00"),
            work_performed="Replaced hinge bracket",
            parts_used="OEM hinge kit",
            user=self.superuser,
        )
        WarrantyClaim.objects.create(
            warranty=self.warranty,
            repair_request=self.repair,
            vendor=self.supplier_only,
            claim_date=today - timedelta(days=2),
            claim_status=WarrantyClaim.STATUS_SUBMITTED,
            claim_amount=Decimal("95.00"),
            created_by=self.superuser,
        )
        self.maint = self.MaintenanceRecord.objects.create(
            asset=self.asset,
            ticket=self.ticket,
            issue_title="BIOS check after hinge fix",
            description="Verified lid sensor and BIOS.",
            status="completed",
            reported_date=today,
            start_date=today,
            completion_date=today,
            cost=Decimal("10.00"),
            created_by=self.superuser,
        )

    def test_repair_history_displays_full_details_and_filters_accurately(self):
        today = timezone.localdate()
        self.client.force_login(self.superuser)

        # Unfiltered shows full details dynamically (no duplicate history model)
        resp = self.client.get(reverse("warranty_repairs:repair_history"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, self.repair.repair_number)
        self.assertContains(resp, self.ticket.ticket_id)
        self.assertContains(resp, "Workshop P5")
        self.assertContains(resp, "Broken hinge bracket")
        self.assertContains(resp, "Replaced hinge bracket")
        self.assertContains(resp, "WRN-P5-01")
        self.assertContains(resp, "1 claim")
        self.assertContains(resp, "95.00")
        self.assertContains(resp, self.maint.issue_title)

        # Filter by repair_type=internal excludes external repair
        internal_only = self.client.get(
            reverse("warranty_repairs:repair_history"),
            {"repair_type": "internal"},
        )
        self.assertEqual(internal_only.status_code, 200)
        self.assertEqual(list(internal_only.context["repairs"]), [])
        self.assertNotIn(self.repair, internal_only.context["repairs"])

        # Filter by date range, status, and repair shop matches
        filtered = self.client.get(
            reverse("warranty_repairs:repair_history"),
            {
                "repair_type": "external",
                "status": "completed",
                "repair_shop": self.repair_shop.pk,
                "date_from": (today - timedelta(days=5)).isoformat(),
                "date_to": today.isoformat(),
            },
        )
        self.assertContains(filtered, self.repair.repair_number)

        # Reversed date range returns warning and empty result cleanly
        bad_range = self.client.get(
            reverse("warranty_repairs:repair_history"),
            {
                "date_from": today.isoformat(),
                "date_to": (today - timedelta(days=3)).isoformat(),
            },
        )
        self.assertEqual(bad_range.status_code, 200)
        self.assertEqual(list(bad_range.context["repairs"]), [])
        self.assertEqual(list(bad_range.context["maintenance_records"]), [])

    def test_repair_history_is_read_only_and_hides_unpermitted_sections(self):
        self.client.force_login(self.repair_viewer)
        resp = self.client.get(reverse("warranty_repairs:repair_history"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, self.repair.repair_number)
        self.assertContains(resp, "Read-Only")
        # Maintenance & audit sections hidden without permissions
        self.assertNotContains(resp, self.maint.issue_title)
        self.assertNotContains(resp, "Maintenance Execution Records")
        self.assertNotContains(resp, "Recent Repair &amp; Maintenance Activity Logs")
        # Ticket stays open (was not auto-resolved by repair creation or completion)
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.status, SupportTicket.STATUS_OPEN)

    def test_vendor_purchase_and_repair_separation_preserved(self):
        from apps.vendors.forms import PurchaseForm

        p_form = PurchaseForm(
            data={
                "vendor": self.repair_shop.pk,
                "invoice_number": "INV-BAD-SHOP",
                "purchase_date": timezone.localdate().isoformat(),
                "status": "received",
            }
        )
        self.assertFalse(p_form.is_valid())
        self.assertIn("vendor", p_form.errors)

        from .forms import RepairRequestForm

        r_form = RepairRequestForm(
            data={
                "asset": self.asset.pk,
                "repair_type": RepairRequest.TYPE_EXTERNAL,
                "repair_shop": self.supplier_only.pk,
                "status": RepairRequest.STATUS_REQUESTED,
                "reported_date": timezone.localdate().isoformat(),
                "problem_description": "Should reject supplier-only vendor",
            }
        )
        self.assertFalse(r_form.is_valid())
        self.assertIn("repair_shop", r_form.errors)



