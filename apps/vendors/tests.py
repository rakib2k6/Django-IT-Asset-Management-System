from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse

from apps.activity_logs.models import AuditLog

from .models import Vendor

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
                "contact_person": "Tariqul Islam",
                "email": "support@csl.example.com",
                "phone": "01711000000",
                "city": "Chattogram",
                "is_active": "True",
            },
        )
        vendor.refresh_from_db()
        self.assertEqual(vendor.city, "Chattogram")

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
