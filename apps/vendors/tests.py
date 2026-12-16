from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse

from apps.activity_logs.models import AuditLog
from apps.assets.models import Asset, AssetCategory

from .models import Purchase, Vendor

User = get_user_model()


class VendorPhase1ModelTests(TestCase):
    def test_vendor_creation_optional_fields_and_blank_code_handling(self):
        v1 = Vendor.objects.create(name="Star Tech Ltd", vendor_code="")
        v1.full_clean()
        v1.save()

        v2 = Vendor(name="Ryans Computers", vendor_code="   ")
        v2.full_clean()
        v2.save()

        self.assertIsNone(v1.vendor_code)
        self.assertIsNone(v2.vendor_code)
        self.assertTrue(v1.is_active)
        self.assertEqual(str(v1), "Star Tech Ltd")

        v3 = Vendor.objects.create(
            name="Global Brand Pvt",
            vendor_code="VND-001",
            contact_person="Kamrul Hasan",
            email="sales@globalbrand.example.com",
            phone="+8801700000000",
            website="https://globalbrand.example.com",
            city="Dhaka",
        )
        self.assertEqual(str(v3), "VND-001 - Global Brand Pvt")
        self.assertEqual(list(Vendor.objects.values_list("name", flat=True)), [
            "Global Brand Pvt",
            "Ryans Computers",
            "Star Tech Ltd",
        ])


class VendorPhase2CRUDTests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="vendor_admin",
            email="vendor_admin@example.com",
            first_name="Vendor",
            last_name="Admin",
            password="pass",
        )
        self.viewer = User.objects.create_user(
            username="vendor_viewer",
            email="vendor_viewer@example.com",
            first_name="Vendor",
            last_name="Viewer",
            password="pass",
        )
        self.blocked = User.objects.create_user(
            username="vendor_blocked",
            email="vendor_blocked@example.com",
            first_name="Vendor",
            last_name="Blocked",
            password="pass",
        )
        view_perm = Permission.objects.get(
            content_type__app_label="vendors", codename="view_vendor"
        )
        self.viewer.user_permissions.add(view_perm)

    def test_vendor_permissions_and_crud_deactivate_flow(self):
        self.client.force_login(self.blocked)
        self.assertEqual(self.client.get(reverse("vendors:vendor_list")).status_code, 403)
        self.assertEqual(self.client.get(reverse("vendors:vendor_create")).status_code, 403)

        self.client.force_login(self.superuser)
        create_resp = self.client.post(
            reverse("vendors:vendor_create"),
            {
                "name": "Computer Source Ltd",
                "vendor_code": "VND-CSL",
                "vendor_type": Vendor.TYPE_SUPPLIER,
                "contact_person": "Tariqul Islam",
                "email": "info@csl.example.com",
                "phone": "01711000000",
                "website": "https://csl.example.com",
                "city": "Dhaka",
                "is_active": "True",
            },
        )
        vendor = Vendor.objects.get(name="Computer Source Ltd")
        self.assertRedirects(create_resp, reverse("vendors:vendor_detail", args=[vendor.pk]))
        self.assertEqual(
            AuditLog.objects.filter(module="Vendor", action=AuditLog.ACTION_CREATE).count(), 1
        )

        # Duplicate vendor_code rejected (case-insensitive)
        dup_resp = self.client.post(
            reverse("vendors:vendor_create"),
            {
                "name": "Another Vendor",
                "vendor_code": "vnd-csl",
                "vendor_type": Vendor.TYPE_SUPPLIER,
                "is_active": "True",
            },
        )
        self.assertEqual(dup_resp.status_code, 200)
        self.assertFormError(
            dup_resp.context["form"],
            "vendor_code",
            "A supplier with this vendor code already exists.",
        )

        # Update & Deactivate
        self.client.post(
            reverse("vendors:vendor_update", args=[vendor.pk]),
            {
                "name": "Computer Source Ltd",
                "vendor_code": "VND-CSL",
                "vendor_type": Vendor.TYPE_BOTH,
                "contact_person": "Tariqul Islam",
                "email": "support@csl.example.com",
                "phone": "01711000000",
                "city": "Chattogram",
                "is_active": "True",
            },
        )
        vendor.refresh_from_db()
        self.assertEqual(vendor.city, "Chattogram")
        self.assertEqual(vendor.vendor_type, Vendor.TYPE_BOTH)

        self.client.post(reverse("vendors:vendor_toggle_status", args=[vendor.pk]))
        vendor.refresh_from_db()
        self.assertFalse(vendor.is_active)

        # Read-only viewer can list & view detail, blocked on edit/toggle/delete
        self.client.force_login(self.viewer)
        self.assertEqual(
            self.client.get(reverse("vendors:vendor_list"), {"status": "inactive"}).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(reverse("vendors:vendor_detail", args=[vendor.pk])).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(reverse("vendors:vendor_update", args=[vendor.pk])).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(reverse("vendors:vendor_toggle_status", args=[vendor.pk])).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(reverse("vendors:vendor_delete", args=[vendor.pk])).status_code,
            403,
        )

        # Superuser deletes vendor cleanly when no purchases exist
        self.client.force_login(self.superuser)
        del_resp = self.client.post(reverse("vendors:vendor_delete", args=[vendor.pk]))
        self.assertRedirects(del_resp, reverse("vendors:vendor_list"))
        self.assertFalse(Vendor.objects.filter(pk=vendor.pk).exists())


class VendorPurchaseAndAssetIntegrationTests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="pur_admin",
            email="pur_admin@example.com",
            first_name="Pur",
            last_name="Admin",
            password="pass",
        )
        self.purchase_viewer = User.objects.create_user(
            username="pur_viewer",
            email="pur_viewer@example.com",
            first_name="Pur",
            last_name="Viewer",
            password="pass",
        )
        self.purchase_viewer.user_permissions.add(
            Permission.objects.get(content_type__app_label="vendors", codename="view_vendor"),
            Permission.objects.get(content_type__app_label="vendors", codename="view_purchase"),
        )
        self.vendor = Vendor.objects.create(name="Star Tech", vendor_code="V-ST")
        self.other_vendor = Vendor.objects.create(name="Ryans", vendor_code="V-RY")
        self.inactive_vendor = Vendor.objects.create(name="Old Supply", is_active=False)
        self.cat_laptop = AssetCategory.objects.create(name="Laptop")
        self.cat_monitor = AssetCategory.objects.create(name="Monitor")
        self.asset1 = Asset.objects.create(
            asset_tag="LAP-V1",
            name="ThinkPad",
            category=self.cat_laptop,
            purchase_price=Decimal("1000.00"),
            status="available",
        )
        self.asset2 = Asset.objects.create(
            asset_tag="MON-V2",
            name="Dell Monitor",
            category=self.cat_monitor,
            purchase_price=Decimal("300.00"),
            status="assigned",
        )
        self.legacy_asset = Asset.objects.create(
            asset_tag="LEG-01",
            name="Legacy Switch",
            category=self.cat_monitor,
            status="available",
        )

    def test_purchase_create_links_multiple_assets_and_protects_history(self):
        self.client.force_login(self.superuser)

        # Inactive vendor rejected
        bad_resp = self.client.post(
            reverse("vendors:purchase_create"),
            {
                "vendor": self.inactive_vendor.pk,
                "invoice_number": "INV-BAD",
                "purchase_date": "2026-12-10",
                "total_amount": "500.00",
            },
        )
        self.assertEqual(bad_resp.status_code, 200)
        self.assertFalse(Purchase.objects.exists())

        # Create purchase linking asset1 & asset2
        resp = self.client.post(
            reverse("vendors:purchase_create"),
            {
                "vendor": self.vendor.pk,
                "invoice_number": "INV-2026-100",
                "purchase_date": "2026-12-10",
                "total_amount": "1300.00",
                "notes": "Bulk order",
                "assets": [self.asset1.pk, self.asset2.pk],
            },
        )
        purchase = Purchase.objects.get(invoice_number="INV-2026-100")
        self.assertRedirects(resp, reverse("vendors:purchase_detail", args=[purchase.pk]))
        self.assertEqual(purchase.recorded_by, self.superuser)
        self.asset1.refresh_from_db()
        self.asset2.refresh_from_db()
        self.assertEqual(self.asset1.purchase, purchase)
        self.assertEqual(self.asset1.vendor, self.vendor)
        self.assertEqual(self.asset2.purchase, purchase)

        # Duplicate invoice per same vendor rejected; same invoice allowed for different vendor
        dup_resp = self.client.post(
            reverse("vendors:purchase_create"),
            {
                "vendor": self.vendor.pk,
                "invoice_number": "inv-2026-100",
                "purchase_date": "2026-12-11",
            },
        )
        self.assertEqual(dup_resp.status_code, 200)

        other_resp = self.client.post(
            reverse("vendors:purchase_create"),
            {
                "vendor": self.other_vendor.pk,
                "invoice_number": "INV-2026-100",
                "purchase_date": "2026-12-11",
            },
        )
        self.assertEqual(other_resp.status_code, 302)

        # ProtectedError prevents deleting vendor with purchases or purchase with assets
        del_v = self.client.post(reverse("vendors:vendor_delete", args=[self.vendor.pk]), follow=True)
        self.assertTrue(Vendor.objects.filter(pk=self.vendor.pk).exists())
        self.assertContains(del_v, "Cannot delete supplier")

        del_p = self.client.post(reverse("vendors:purchase_delete", args=[purchase.pk]), follow=True)
        self.assertTrue(Purchase.objects.filter(pk=purchase.pk).exists())
        self.assertContains(del_p, "Cannot delete purchase")

    def test_supplier_wise_assets_filters_and_asset_list_vendor_filter(self):
        purchase = Purchase.objects.create(
            vendor=self.vendor,
            invoice_number="INV-77",
            purchase_date=date(2026, 12, 1),
            total_amount=Decimal("1300.00"),
            recorded_by=self.superuser,
        )
        self.asset1.purchase = purchase
        self.asset1.save()
        self.asset2.purchase = purchase
        self.asset2.save()

        self.client.force_login(self.superuser)

        # Vendor detail shows purchase history and supplier-wise assets filtered cleanly
        detail_resp = self.client.get(
            reverse("vendors:vendor_detail", args=[self.vendor.pk]),
            {"asset_status": "available"},
        )
        self.assertEqual(detail_resp.status_code, 200)
        self.assertContains(detail_resp, "INV-77")
        self.assertEqual(len(detail_resp.context["supplier_assets"]), 1)
        self.assertEqual(detail_resp.context["supplier_assets"][0].asset_tag, "LAP-V1")

        # Asset list vendor filter preserves legacy assets separately
        asset_list_resp = self.client.get(
            reverse("asset_list"), {"vendor": str(self.vendor.pk)}
        )
        self.assertEqual(asset_list_resp.context["total_assets"], 2)
        self.assertNotContains(asset_list_resp, "LEG-01")

        # Purchase viewer without assets.view_asset cannot see asset data inside vendor/purchase detail
        self.client.force_login(self.purchase_viewer)
        pv_resp = self.client.get(reverse("vendors:vendor_detail", args=[self.vendor.pk]))
        self.assertFalse(pv_resp.context["can_view_assets"])
        self.assertNotContains(pv_resp, "LAP-V1")


class VendorReportsAndExportsPhase7And8Tests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="vrep_admin",
            email="vrep_admin@example.com",
            first_name="VRep",
            last_name="Admin",
            password="pass",
        )
        self.rep_only = User.objects.create_user(
            username="vrep_only",
            email="vrep_only@example.com",
            first_name="VRep",
            last_name="Only",
            password="pass",
        )
        self.rep_vendor_user = User.objects.create_user(
            username="vrep_vendor",
            email="vrep_vendor@example.com",
            first_name="VRep",
            last_name="Vendor",
            password="pass",
        )
        view_reports = Permission.objects.get(
            content_type__app_label="reports", codename="view_reports"
        )
        view_vendor = Permission.objects.get(
            content_type__app_label="vendors", codename="view_vendor"
        )
        view_purchase = Permission.objects.get(
            content_type__app_label="vendors", codename="view_purchase"
        )
        self.rep_only.user_permissions.add(view_reports)
        self.rep_vendor_user.user_permissions.add(view_reports, view_vendor, view_purchase)

        self.vendor = Vendor.objects.create(name="Smart Tech", vendor_code="V-SM")
        self.cat = AssetCategory.objects.create(name="Printer")
        self.purchase = Purchase.objects.create(
            vendor=self.vendor,
            invoice_number="INV-R-01",
            purchase_date=date(2026, 12, 5),
            total_amount=Decimal("2500.00"),
            recorded_by=self.superuser,
        )
        # Attach 2 assets to verify Subquery spend calculation does NOT double-count 2500.00 -> 5000.00
        Asset.objects.create(asset_tag="PRT-01", name="HP Laser 1", category=self.cat, purchase=self.purchase)
        Asset.objects.create(asset_tag="PRT-02", name="HP Laser 2", category=self.cat, purchase=self.purchase)

    def test_vendor_and_purchase_report_permissions_accuracy_and_exports(self):
        self.client.force_login(self.rep_only)
        self.assertEqual(self.client.get(reverse("reports:vendor_report")).status_code, 403)
        self.assertEqual(self.client.get(reverse("reports:vendor_export_csv")).status_code, 403)
        self.assertEqual(self.client.get(reverse("reports:purchase_report")).status_code, 403)
        self.assertEqual(self.client.get(reverse("reports:purchase_export_pdf")).status_code, 403)

        self.client.force_login(self.rep_vendor_user)
        v_resp = self.client.get(reverse("reports:vendor_report"))
        self.assertEqual(v_resp.status_code, 200)
        v_row = v_resp.context["vendors"][0]
        self.assertEqual(v_row.purchase_count, 1)
        self.assertEqual(v_row.asset_count, 2)
        self.assertEqual(v_row.total_spend, Decimal("2500.00"))

        p_resp = self.client.get(
            reverse("reports:purchase_report"),
            {"vendor": str(self.vendor.pk), "date_from": "2026-12-01", "date_to": "2026-12-10"},
        )
        self.assertEqual(p_resp.status_code, 200)
        self.assertEqual(p_resp.context["summary"]["total"], 1)
        self.assertEqual(p_resp.context["summary"]["total_amount"], Decimal("2500.00"))

        for url_name, ctype in (
            ("reports:vendor_export_csv", "text/csv; charset=utf-8"),
            (
                "reports:vendor_export_excel",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            ),
            ("reports:vendor_export_pdf", "application/pdf"),
            ("reports:purchase_export_csv", "text/csv; charset=utf-8"),
            (
                "reports:purchase_export_excel",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            ),
            ("reports:purchase_export_pdf", "application/pdf"),
        ):
            exp_resp = self.client.get(reverse(url_name))
            self.assertEqual(exp_resp.status_code, 200)
            self.assertEqual(exp_resp["Content-Type"], ctype)


class VendorTypeSprint1Tests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="vt_admin",
            email="vt_admin@example.com",
            first_name="VT",
            last_name="Admin",
            password="pass",
        )
        self.supplier = Vendor.objects.create(
            name="Tech Source BD",
            vendor_code="V-SUP",
            vendor_type=Vendor.TYPE_SUPPLIER,
            is_active=True,
        )
        self.repair_shop = Vendor.objects.create(
            name="Dhaka Care Center",
            vendor_code="V-REP",
            vendor_type=Vendor.TYPE_REPAIR_SHOP,
            is_active=True,
        )
        self.both_vendor = Vendor.objects.create(
            name="Smart Fix & Supply",
            vendor_code="V-BOTH",
            vendor_type=Vendor.TYPE_BOTH,
            is_active=True,
        )

    def test_vendor_type_properties_and_filtering(self):
        self.assertTrue(self.supplier.is_supplier)
        self.assertFalse(self.supplier.is_repair_shop)
        self.assertFalse(self.repair_shop.is_supplier)
        self.assertTrue(self.repair_shop.is_repair_shop)
        self.assertTrue(self.both_vendor.is_supplier)
        self.assertTrue(self.both_vendor.is_repair_shop)

        self.client.force_login(self.superuser)
        resp = self.client.get(
            reverse("vendors:vendor_list"),
            {"vendor_type": Vendor.TYPE_REPAIR_SHOP},
        )
        self.assertEqual(resp.status_code, 200)
        names = [v.name for v in resp.context["vendors"]]
        self.assertEqual(names, ["Dhaka Care Center"])

        invalid_resp = self.client.get(
            reverse("vendors:vendor_list"),
            {"vendor_type": "invalid_type"},
        )
        self.assertEqual(invalid_resp.status_code, 200)
        self.assertEqual(len(invalid_resp.context["vendors"]), 3)

    def test_purchase_restricts_to_active_suppliers(self):
        self.client.force_login(self.superuser)
        form_resp = self.client.get(reverse("vendors:purchase_create"))
        vendor_ids = set(form_resp.context["form"].fields["vendor"].queryset.values_list("pk", flat=True))
        self.assertIn(self.supplier.pk, vendor_ids)
        self.assertIn(self.both_vendor.pk, vendor_ids)
        self.assertNotIn(self.repair_shop.pk, vendor_ids)

        bad_post = self.client.post(
            reverse("vendors:purchase_create"),
            {
                "vendor": self.repair_shop.pk,
                "invoice_number": "INV-BAD-REP",
                "purchase_date": "2026-12-10",
            },
        )
        self.assertEqual(bad_post.status_code, 200)
        self.assertTrue(bad_post.context["form"].errors.get("vendor"))
        self.assertFalse(Purchase.objects.filter(invoice_number="INV-BAD-REP").exists())

        detail_resp = self.client.get(
            reverse("vendors:vendor_detail", args=[self.repair_shop.pk])
        )
        self.assertEqual(detail_resp.status_code, 200)
        self.assertNotContains(detail_resp, "Record Purchase")
