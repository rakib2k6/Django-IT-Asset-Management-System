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



