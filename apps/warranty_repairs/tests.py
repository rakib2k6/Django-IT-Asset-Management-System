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
from apps.vendors.models import Purchase, Vendor

from .models import AssetWarranty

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
