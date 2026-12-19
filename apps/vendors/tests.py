from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.activity_logs.models import AuditLog
from apps.assets.models import Asset, AssetCategory

from .models import Purchase, PurchaseItem, Vendor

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
                "status": Purchase.STATUS_RECEIVED,
                "discount_amount": "0.00",
                "tax_amount": "0.00",
                "additional_charges": "0.00",
                "items-TOTAL_FORMS": "1",
                "items-INITIAL_FORMS": "0",
                "items-MIN_NUM_FORMS": "0",
                "items-MAX_NUM_FORMS": "1000",
                "items-0-category": self.cat_laptop.pk,
                "items-0-product_name": "ThinkPad X1",
                "items-0-quantity": "1",
                "items-0-unit_price": "500.00",
            },
        )
        self.assertEqual(bad_resp.status_code, 200)
        self.assertFalse(Purchase.objects.exists())

        # Create multi-item purchase invoice
        resp = self.client.post(
            reverse("vendors:purchase_create"),
            {
                "vendor": self.vendor.pk,
                "invoice_number": "INV-2026-100",
                "purchase_date": "2026-12-10",
                "status": Purchase.STATUS_RECEIVED,
                "discount_amount": "0.00",
                "tax_amount": "0.00",
                "additional_charges": "0.00",
                "notes": "Bulk order",
                "items-TOTAL_FORMS": "2",
                "items-INITIAL_FORMS": "0",
                "items-MIN_NUM_FORMS": "0",
                "items-MAX_NUM_FORMS": "1000",
                "items-0-category": self.cat_laptop.pk,
                "items-0-product_name": "ThinkPad T14",
                "items-0-brand": "Lenovo",
                "items-0-model_number": "T14 G4",
                "items-0-quantity": "1",
                "items-0-unit_price": "1000.00",
                "items-1-category": self.cat_monitor.pk,
                "items-1-product_name": "Dell P2425H",
                "items-1-brand": "Dell",
                "items-1-model_number": "P2425H",
                "items-1-quantity": "1",
                "items-1-unit_price": "300.00",
            },
        )
        purchase = Purchase.objects.get(invoice_number="INV-2026-100")
        self.assertRedirects(resp, reverse("vendors:purchase_detail", args=[purchase.pk]))
        self.assertEqual(purchase.recorded_by, self.superuser)
        self.assertTrue(purchase.purchase_reference.startswith("PUR-2026-"))
        self.assertEqual(purchase.total_amount, Decimal("1300.00"))
        self.assertEqual(purchase.items.count(), 2)

        # Register an Asset from item 0
        item_laptop = purchase.items.get(product_name="ThinkPad T14")
        reg_resp = self.client.post(
            reverse("vendors:purchase_item_register_assets", args=[item_laptop.pk]),
            {
                "rows-TOTAL_FORMS": "1",
                "rows-INITIAL_FORMS": "0",
                "rows-MIN_NUM_FORMS": "0",
                "rows-MAX_NUM_FORMS": "1000",
                "rows-0-include": "on",
                "rows-0-category": self.cat_laptop.pk,
                "rows-0-name": "ThinkPad T14",
                "rows-0-brand": "Lenovo",
                "rows-0-model_number": "T14 G4",
                "rows-0-serial_number": "SN-T14-001",
                "rows-0-asset_tag": "LAP-901",
                "rows-0-purchase_price": "1000.00",
                "rows-0-status": "available",
            },
        )
        self.assertRedirects(reg_resp, reverse("vendors:purchase_detail", args=[purchase.pk]))
        registered = Asset.objects.get(asset_tag="LAP-901")
        self.assertEqual(registered.purchase, purchase)
        self.assertEqual(registered.purchase_item, item_laptop)
        self.assertEqual(registered.vendor, self.vendor)

        # Duplicate invoice per same vendor rejected; same invoice allowed for different vendor
        dup_resp = self.client.post(
            reverse("vendors:purchase_create"),
            {
                "vendor": self.vendor.pk,
                "invoice_number": "inv-2026-100",
                "purchase_date": "2026-12-11",
                "status": Purchase.STATUS_RECEIVED,
                "items-TOTAL_FORMS": "1",
                "items-INITIAL_FORMS": "0",
                "items-MIN_NUM_FORMS": "0",
                "items-MAX_NUM_FORMS": "1000",
                "items-0-product_name": "Mouse",
                "items-0-quantity": "1",
                "items-0-unit_price": "15.00",
            },
        )
        self.assertEqual(dup_resp.status_code, 200)

        other_resp = self.client.post(
            reverse("vendors:purchase_create"),
            {
                "vendor": self.other_vendor.pk,
                "invoice_number": "INV-2026-100",
                "purchase_date": "2026-12-11",
                "status": Purchase.STATUS_RECEIVED,
                "items-TOTAL_FORMS": "1",
                "items-INITIAL_FORMS": "0",
                "items-MIN_NUM_FORMS": "0",
                "items-MAX_NUM_FORMS": "1000",
                "items-0-product_name": "Mouse",
                "items-0-quantity": "1",
                "items-0-unit_price": "15.00",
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


class LeanPurchaseInvoiceWorkflowTests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="lean_admin",
            email="lean_admin@example.com",
            first_name="Lean",
            last_name="Admin",
            password="pass",
        )
        self.purchase_only = User.objects.create_user(
            username="lean_pur_only",
            email="lean_pur_only@example.com",
            first_name="Pur",
            last_name="Only",
            password="pass",
        )
        self.purchase_only.user_permissions.add(
            Permission.objects.get(content_type__app_label="vendors", codename="view_purchase"),
            Permission.objects.get(content_type__app_label="vendors", codename="add_purchase"),
            Permission.objects.get(content_type__app_label="vendors", codename="change_purchase"),
        )
        self.supplier = Vendor.objects.create(
            name="Star Tech Ltd",
            vendor_code="V-STAR",
            vendor_type=Vendor.TYPE_SUPPLIER,
            is_active=True,
        )
        self.cat_laptop = AssetCategory.objects.create(name="Laptop", tag_prefix="LAP")
        self.cat_monitor = AssetCategory.objects.create(name="Monitor", tag_prefix="MON")

    def test_multi_item_totals_server_calculation_and_mismatch_acknowledgement(self):
        self.client.force_login(self.superuser)

        # Mismatched supplier_invoice_total without acknowledgement is rejected cleanly & preserves inputs
        mismatch_resp = self.client.post(
            reverse("vendors:purchase_create"),
            {
                "vendor": self.supplier.pk,
                "invoice_number": "INV-2026-001",
                "purchase_date": "2026-12-15",
                "status": Purchase.STATUS_RECEIVED,
                "discount_amount": "5000.00",
                "tax_amount": "2000.00",
                "additional_charges": "1000.00",
                "supplier_invoice_total": "235000.00",
                "items-TOTAL_FORMS": "2",
                "items-INITIAL_FORMS": "0",
                "items-MIN_NUM_FORMS": "0",
                "items-MAX_NUM_FORMS": "1000",
                "items-0-category": self.cat_laptop.pk,
                "items-0-product_name": "Dell Latitude 5450",
                "items-0-brand": "Dell",
                "items-0-model_number": "Latitude 5450",
                "items-0-quantity": "2",
                "items-0-unit_price": "85000.00",
                "items-1-category": self.cat_monitor.pk,
                "items-1-product_name": "Dell P2425H",
                "items-1-brand": "Dell",
                "items-1-model_number": "P2425H",
                "items-1-quantity": "3",
                "items-1-unit_price": "22000.00",
            },
        )
        self.assertEqual(mismatch_resp.status_code, 200)
        self.assertFormError(
            mismatch_resp.context["form"],
            "supplier_invoice_total",
            "Supplier invoice total (235000.00) differs from calculated grand total (234000.00). Adjust the line items/charges or tick 'Confirm invoice total difference'.",
        )
        self.assertEqual(
            mismatch_resp.context["form"].data.get("invoice_number"), "INV-2026-001"
        )
        self.assertFalse(Purchase.objects.exists())

        # Submitting with acknowledge_total_mismatch succeeds and recalculates totals on server
        ok_resp = self.client.post(
            reverse("vendors:purchase_create"),
            {
                "vendor": self.supplier.pk,
                "invoice_number": "INV-2026-001",
                "purchase_date": "2026-12-15",
                "status": Purchase.STATUS_RECEIVED,
                "discount_amount": "5000.00",
                "tax_amount": "2000.00",
                "additional_charges": "1000.00",
                "supplier_invoice_total": "235000.00",
                "acknowledge_total_mismatch": "on",
                "items-TOTAL_FORMS": "2",
                "items-INITIAL_FORMS": "0",
                "items-MIN_NUM_FORMS": "0",
                "items-MAX_NUM_FORMS": "1000",
                "items-0-category": self.cat_laptop.pk,
                "items-0-product_name": "Dell Latitude 5450",
                "items-0-brand": "Dell",
                "items-0-model_number": "Latitude 5450",
                "items-0-quantity": "2",
                "items-0-unit_price": "85000.00",
                "items-1-category": self.cat_monitor.pk,
                "items-1-product_name": "Dell P2425H",
                "items-1-brand": "Dell",
                "items-1-model_number": "P2425H",
                "items-1-quantity": "3",
                "items-1-unit_price": "22000.00",
            },
        )
        purchase = Purchase.objects.get(invoice_number="INV-2026-001")
        self.assertRedirects(ok_resp, reverse("vendors:purchase_detail", args=[purchase.pk]))
        self.assertEqual(purchase.subtotal, Decimal("236000.00"))
        self.assertEqual(purchase.total_amount, Decimal("234000.00"))
        self.assertTrue(purchase.invoice_total_mismatch)
        self.assertEqual(
            AuditLog.objects.filter(module="Purchase", action=AuditLog.ACTION_CREATE).count(),
            1,
        )

    def test_validation_rejects_empty_items_zero_qty_and_negative_prices(self):
        self.client.force_login(self.superuser)

        # Missing items
        empty_resp = self.client.post(
            reverse("vendors:purchase_create"),
            {
                "vendor": self.supplier.pk,
                "invoice_number": "INV-EMPTY",
                "purchase_date": "2026-12-15",
                "status": Purchase.STATUS_RECEIVED,
                "items-TOTAL_FORMS": "1",
                "items-INITIAL_FORMS": "0",
                "items-MIN_NUM_FORMS": "0",
                "items-MAX_NUM_FORMS": "1000",
                "items-0-product_name": "",
                "items-0-quantity": "1",
                "items-0-unit_price": "0.00",
            },
        )
        self.assertEqual(empty_resp.status_code, 200)
        self.assertFalse(Purchase.objects.exists())

        # Zero quantity & negative unit price
        bad_row_resp = self.client.post(
            reverse("vendors:purchase_create"),
            {
                "vendor": self.supplier.pk,
                "invoice_number": "INV-BADROW",
                "purchase_date": "2026-12-15",
                "status": Purchase.STATUS_RECEIVED,
                "items-TOTAL_FORMS": "1",
                "items-INITIAL_FORMS": "0",
                "items-MIN_NUM_FORMS": "0",
                "items-MAX_NUM_FORMS": "1000",
                "items-0-product_name": "Bad Mouse",
                "items-0-quantity": "0",
                "items-0-unit_price": "-25.00",
            },
        )
        self.assertEqual(bad_row_resp.status_code, 200)
        self.assertIn("quantity", bad_row_resp.context["item_formset"].errors[0])
        self.assertIn("unit_price", bad_row_resp.context["item_formset"].errors[0])
        self.assertFalse(Purchase.objects.exists())

    def test_register_multiple_assets_nsn_capacity_guard_and_permissions(self):
        purchase = Purchase.objects.create(
            vendor=self.supplier,
            invoice_number="INV-REG-01",
            purchase_date=date(2026, 12, 16),
            status=Purchase.STATUS_RECEIVED,
            subtotal=Decimal("172000.00"),
            total_amount=Decimal("172000.00"),
            recorded_by=self.superuser,
        )
        laptop_item = PurchaseItem.objects.create(
            purchase=purchase,
            category=self.cat_laptop,
            product_name="Dell Latitude 5450",
            brand="Dell",
            model_number="Latitude 5450",
            quantity=2,
            unit_price=Decimal("85000.00"),
        )
        consumable_item = PurchaseItem.objects.create(
            purchase=purchase,
            product_name="USB-C Adapter Pack",
            quantity=5,
            unit_price=Decimal("400.00"),
        )

        # User without assets.add_asset cannot register assets from item
        self.client.force_login(self.purchase_only)
        self.assertEqual(
            self.client.get(
                reverse("vendors:purchase_item_register_assets", args=[laptop_item.pk])
            ).status_code,
            403,
        )

        # Authorized user gets sequential tags prefilled on GET and registers both units (one with serial, one NSN)
        self.client.force_login(self.superuser)
        get_reg = self.client.get(
            reverse("vendors:purchase_item_register_assets", args=[laptop_item.pk])
        )
        self.assertEqual(get_reg.status_code, 200)
        self.assertEqual(get_reg.context["formset"].forms[0].initial["asset_tag"], "LAP-001")
        self.assertEqual(get_reg.context["formset"].forms[1].initial["asset_tag"], "LAP-002")

        post_reg = self.client.post(
            reverse("vendors:purchase_item_register_assets", args=[laptop_item.pk]),
            {
                "rows-TOTAL_FORMS": "2",
                "rows-INITIAL_FORMS": "0",
                "rows-MIN_NUM_FORMS": "0",
                "rows-MAX_NUM_FORMS": "1000",
                "rows-0-include": "on",
                "rows-0-category": self.cat_laptop.pk,
                "rows-0-name": "Dell Latitude 5450",
                "rows-0-brand": "Dell",
                "rows-0-model_number": "Latitude 5450",
                "rows-0-serial_number": "SN-5450-1",
                "rows-0-asset_tag": "LAP-001",
                "rows-0-purchase_price": "85000.00",
                "rows-0-status": "available",
                "rows-1-include": "on",
                "rows-1-category": self.cat_laptop.pk,
                "rows-1-name": "Dell Latitude 5450",
                "rows-1-brand": "Dell",
                "rows-1-model_number": "Latitude 5450",
                "rows-1-nsn": "on",
                "rows-1-asset_tag": "LAP-002",
                "rows-1-purchase_price": "85000.00",
                "rows-1-status": "available",
            },
        )
        self.assertRedirects(post_reg, reverse("vendors:purchase_detail", args=[purchase.pk]))
        a1 = Asset.objects.get(asset_tag="LAP-001")
        a2 = Asset.objects.get(asset_tag="LAP-002")
        self.assertTrue(a1.has_serial_number)
        self.assertEqual(a1.serial_number, "SN-5450-1")
        self.assertFalse(a2.has_serial_number)
        self.assertIsNone(a2.serial_number)
        self.assertEqual(a1.purchase_item, laptop_item)
        self.assertEqual(a2.purchase_item, laptop_item)
        self.assertEqual(laptop_item.remaining_quantity, 0)
        self.assertEqual(consumable_item.assets.count(), 0)

        # Cannot register extra asset beyond quantity (endpoint + model validation)
        over_resp = self.client.post(
            reverse("vendors:purchase_item_register_assets", args=[laptop_item.pk]),
            {"rows-TOTAL_FORMS": "1", "rows-INITIAL_FORMS": "0", "rows-MIN_NUM_FORMS": "0", "rows-MAX_NUM_FORMS": "1000"},
            follow=True,
        )
        self.assertContains(over_resp, "already registered")

        extra_asset = Asset(
            category=self.cat_laptop,
            name="Extra Laptop",
            asset_tag="LAP-003",
            purchase=purchase,
            purchase_item=laptop_item,
            status="available",
        )
        with self.assertRaises(ValidationError) as ctx:
            extra_asset.full_clean()
        self.assertIn("purchase_item", ctx.exception.message_dict)

        # Purchase with registered assets cannot remove the item or be cancelled
        self.assertFalse(purchase.can_cancel)
        cancel_resp = self.client.post(
            reverse("vendors:purchase_cancel", args=[purchase.pk]),
            follow=True,
        )
        purchase.refresh_from_db()
        self.assertEqual(purchase.status, Purchase.STATUS_RECEIVED)
        self.assertContains(cancel_resp, "Cannot cancel purchase")

    def test_draft_and_cancel_rules_and_legacy_asset_preservation(self):
        legacy = Asset.objects.create(
            asset_tag="LEG-999",
            name="Legacy Router",
            category=self.cat_monitor,
            status="available",
        )
        self.assertIsNone(legacy.purchase)
        self.assertIsNone(legacy.purchase_item)

        draft_purchase = Purchase.objects.create(
            vendor=self.supplier,
            invoice_number="INV-DRAFT-01",
            purchase_date=date(2026, 12, 16),
            status=Purchase.STATUS_DRAFT,
            subtotal=Decimal("22000.00"),
            total_amount=Decimal("22000.00"),
            recorded_by=self.superuser,
        )
        draft_item = PurchaseItem.objects.create(
            purchase=draft_purchase,
            category=self.cat_monitor,
            product_name="Dell P2425H",
            quantity=1,
            unit_price=Decimal("22000.00"),
        )

        self.client.force_login(self.superuser)
        # Draft cannot register assets
        draft_reg = self.client.get(
            reverse("vendors:purchase_item_register_assets", args=[draft_item.pk]),
            follow=True,
        )
        self.assertContains(draft_reg, "Received")

        # Cancel purchase with 0 assets succeeds, excludes from active spend, and blocks future edits
        cancel_ok = self.client.post(reverse("vendors:purchase_cancel", args=[draft_purchase.pk]))
        self.assertRedirects(cancel_ok, reverse("vendors:purchase_detail", args=[draft_purchase.pk]))
        draft_purchase.refresh_from_db()
        self.assertEqual(draft_purchase.status, Purchase.STATUS_CANCELLED)
        self.assertEqual(
            AuditLog.objects.filter(
                module="Purchase",
                action=AuditLog.ACTION_UPDATE,
                object_id=draft_purchase.pk,
            ).count(),
            1,
        )
        report_resp = self.client.get(reverse("reports:purchase_report"))
        self.assertEqual(report_resp.context["summary"]["total_amount"], None)
