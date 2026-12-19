import uuid
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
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
    """Tracks a supplier invoice header covering one or more purchased product lines."""

    STATUS_DRAFT = "draft"
    STATUS_RECEIVED = "received"
    STATUS_CANCELLED = "cancelled"

    STATUS_CHOICES = [
        (STATUS_DRAFT, "Draft"),
        (STATUS_RECEIVED, "Received"),
        (STATUS_CANCELLED, "Cancelled"),
    ]

    vendor = models.ForeignKey(
        Vendor,
        on_delete=models.PROTECT,
        related_name="purchases",
    )
    purchase_reference = models.CharField(
        max_length=40,
        unique=True,
        blank=True,
        db_index=True,
    )
    invoice_number = models.CharField(max_length=100)
    purchase_date = models.DateField(default=timezone.localdate)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_RECEIVED,
        db_index=True,
    )
    subtotal = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    discount_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    tax_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    additional_charges = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        blank=True,
        null=True,
        default=Decimal("0.00"),
    )
    supplier_invoice_total = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        blank=True,
        null=True,
    )
    invoice_file = models.FileField(
        upload_to="purchases/%Y/%m/",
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
            models.Index(fields=["status", "purchase_date"], name="idx_purchase_status_date"),
        ]

    @staticmethod
    def compute_grand_total(subtotal, discount_amount=None, tax_amount=None, additional_charges=None):
        sub = subtotal or Decimal("0.00")
        disc = discount_amount or Decimal("0.00")
        tax = tax_amount or Decimal("0.00")
        add = additional_charges or Decimal("0.00")
        return (sub - disc + tax + add).quantize(Decimal("0.01"))

    def recalculate_totals(self, save=True):
        """Recalculate subtotal and grand total from persisted PurchaseItem rows."""
        if self.pk:
            items = list(self.items.all())
            if items:
                self.subtotal = sum(
                    (item.line_total for item in items),
                    Decimal("0.00"),
                ).quantize(Decimal("0.01"))
        computed = self.compute_grand_total(
            self.subtotal,
            self.discount_amount,
            self.tax_amount,
            self.additional_charges,
        )
        self.total_amount = computed
        if save and self.pk:
            type(self).objects.filter(pk=self.pk).update(
                subtotal=self.subtotal,
                total_amount=self.total_amount,
            )
        return self.total_amount

    @property
    def has_registered_assets(self):
        if self.assets.exists():
            return True
        from apps.assets.models import Asset

        return Asset.objects.filter(purchase_item__purchase_id=self.pk).exists()

    @property
    def can_register_assets(self):
        return self.status == self.STATUS_RECEIVED

    @property
    def can_cancel(self):
        return self.status != self.STATUS_CANCELLED and not self.has_registered_assets

    @property
    def invoice_total_mismatch(self):
        if self.supplier_invoice_total is None or self.total_amount is None:
            return False
        return self.supplier_invoice_total.quantize(Decimal("0.01")) != self.total_amount.quantize(Decimal("0.01"))

    def clean(self):
        errors = {}
        if self.invoice_number is not None:
            self.invoice_number = self.invoice_number.strip()
        if not self.invoice_number:
            errors["invoice_number"] = "Invoice / reference number is required."

        for field_name, label in (
            ("subtotal", "Subtotal"),
            ("discount_amount", "Discount"),
            ("tax_amount", "Tax / VAT"),
            ("additional_charges", "Additional charges"),
        ):
            val = getattr(self, field_name)
            if val is not None and val < 0:
                errors[field_name] = f"{label} cannot be negative."

        if self.supplier_invoice_total is not None and self.supplier_invoice_total < 0:
            errors["supplier_invoice_total"] = "Supplier invoice total cannot be negative."

        if self.total_amount is not None and self.total_amount < 0:
            errors["total_amount"] = "Total amount cannot be negative."

        computed = self.compute_grand_total(
            self.subtotal,
            self.discount_amount,
            self.tax_amount,
            self.additional_charges,
        )
        if (self.subtotal > 0 or (self.pk and self.items.exists())) and computed < 0:
            errors["discount_amount"] = "Discount cannot exceed subtotal plus charges and tax."

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        ref_year = self.purchase_date.year if self.purchase_date else timezone.now().year
        if self.purchase_reference:
            return super().save(*args, **kwargs)
        if self.pk:
            self.purchase_reference = f"PUR-{ref_year}-{self.pk:04d}"
            return super().save(*args, **kwargs)

        with transaction.atomic():
            self.purchase_reference = f"PUR-{ref_year}-TMP-{uuid.uuid4().hex[:16]}"
            super().save(*args, **kwargs)
            final_ref = f"PUR-{ref_year}-{self.pk:04d}"
            type(self).objects.filter(pk=self.pk).update(purchase_reference=final_ref)
            self.purchase_reference = final_ref

    def __str__(self):
        ref = f"{self.purchase_reference} | " if self.purchase_reference else ""
        return f"{ref}{self.invoice_number} ({self.vendor.name})"


class PurchaseItem(models.Model):
    """Represents one product/model line item within a supplier Purchase invoice."""

    purchase = models.ForeignKey(
        Purchase,
        on_delete=models.CASCADE,
        related_name="items",
    )
    category = models.ForeignKey(
        "assets.AssetCategory",
        on_delete=models.PROTECT,
        related_name="purchase_items",
        null=True,
        blank=True,
    )
    product_name = models.CharField(max_length=150)
    brand = models.CharField(max_length=100, blank=True, null=True)
    model_number = models.CharField(max_length=100, blank=True, null=True)
    supplier_product_code = models.CharField(max_length=80, blank=True, null=True)
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]
        indexes = [
            models.Index(fields=["purchase", "category"], name="idx_puritem_purchase_cat"),
        ]

    @property
    def line_total(self):
        qty = Decimal(self.quantity or 0)
        price = self.unit_price if self.unit_price is not None else Decimal("0.00")
        return (qty * price).quantize(Decimal("0.01"))

    @property
    def registered_count(self):
        annotated = getattr(self, "registered_asset_count", None)
        if annotated is not None:
            return annotated
        return self.assets.count()

    @property
    def remaining_quantity(self):
        return max(0, (self.quantity or 0) - self.registered_count)

    @property
    def is_fully_registered(self):
        return self.remaining_quantity == 0

    def clean(self):
        errors = {}
        self.product_name = (self.product_name or "").strip()
        if not self.product_name:
            errors["product_name"] = "Product / item name is required."

        if self.brand is not None:
            self.brand = self.brand.strip() or None
        if self.model_number is not None:
            self.model_number = self.model_number.strip() or None
        if self.supplier_product_code is not None:
            self.supplier_product_code = self.supplier_product_code.strip() or None

        if self.quantity is None or self.quantity < 1:
            errors["quantity"] = "Quantity must be at least 1."
        elif self.pk:
            linked_count = self.assets.count()
            if self.quantity < linked_count:
                errors["quantity"] = (
                    f"Quantity cannot be reduced below {linked_count} already registered asset(s)."
                )

        if self.unit_price is None or self.unit_price < 0:
            errors["unit_price"] = "Unit price cannot be negative."

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.product_name} x{self.quantity} ({self.purchase.invoice_number})"
