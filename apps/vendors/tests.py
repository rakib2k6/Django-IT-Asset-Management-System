from django.test import TestCase

from .models import Vendor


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
