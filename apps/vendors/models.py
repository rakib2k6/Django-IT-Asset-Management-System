from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Vendor(models.Model):
    """Represents an IT equipment supplier, repair shop, or both."""

    TYPE_SUPPLIER = "supplier"
    TYPE_REPAIR_SHOP = "repair_shop"
    TYPE_BOTH = "both"

    VENDOR_TYPE_CHOICES = [
        (TYPE_SUPPLIER, "Supplier"),
        (TYPE_REPAIR_SHOP, "Repair Shop"),
        (TYPE_BOTH, "Supplier & Repair Shop"),
    ]

    SUPPLIER_TYPES = (TYPE_SUPPLIER, TYPE_BOTH)
    REPAIR_SHOP_TYPES = (TYPE_REPAIR_SHOP, TYPE_BOTH)

    name = models.CharField(max_length=150)
    vendor_code = models.CharField(
        max_length=50,
        unique=True,
        blank=True,
        null=True,
    )
    vendor_type = models.CharField(
        max_length=20,
        choices=VENDOR_TYPE_CHOICES,
        default=TYPE_SUPPLIER,
        db_index=True,
    )
    contact_person = models.CharField(max_length=120, blank=True, null=True)
    email = models.EmailField(max_length=255, blank=True, null=True)
    phone = models.CharField(max_length=30, blank=True, null=True)
    alternate_phone = models.CharField(max_length=30, blank=True, null=True)
    website = models.URLField(max_length=255, blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    notes = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["is_active", "name"], name="idx_vendor_active_name"),
            models.Index(
                fields=["vendor_type", "is_active", "name"],
                name="idx_vendor_type_active_name",
            ),
        ]

    @property
    def is_supplier(self):
        return self.vendor_type in self.SUPPLIER_TYPES

    @property
    def is_repair_shop(self):
        return self.vendor_type in self.REPAIR_SHOP_TYPES

    def clean(self):
        if self.vendor_code is not None:
            cleaned = self.vendor_code.strip()
            self.vendor_code = cleaned or None

    def __str__(self):
        if self.vendor_code:
            return f"{self.vendor_code} - {self.name}"
        return self.name


class Purchase(models.Model):
    """Tracks a supplier purchase / invoice that can cover one or more IT assets."""

    vendor = models.ForeignKey(
        Vendor,
        on_delete=models.PROTECT,
        related_name="purchases",
    )
    invoice_number = models.CharField(max_length=100)
    purchase_date = models.DateField(default=timezone.localdate)
    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        blank=True,
        null=True,
    )
    notes = models.TextField(blank=True, null=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recorded_purchases",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-purchase_date", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["vendor", "invoice_number"],
                name="uniq_vendor_invoice",
            ),
        ]
        indexes = [
            models.Index(fields=["purchase_date"], name="idx_purchase_date"),
        ]

    def clean(self):
        errors = {}
        if self.invoice_number is not None:
            self.invoice_number = self.invoice_number.strip()
        if not self.invoice_number:
            errors["invoice_number"] = "Invoice / reference number is required."
        if self.total_amount is not None and self.total_amount < 0:
            errors["total_amount"] = "Total amount cannot be negative."
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.invoice_number} ({self.vendor.name})"
