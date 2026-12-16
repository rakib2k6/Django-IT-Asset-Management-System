from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class AssetWarranty(models.Model):
    """Tracks manufacturer, seller, or extended warranty coverage for an IT asset."""

    TYPE_MANUFACTURER = "manufacturer"
    TYPE_SELLER = "seller"
    TYPE_EXTENDED = "extended"

    TYPE_CHOICES = [
        (TYPE_MANUFACTURER, "Manufacturer"),
        (TYPE_SELLER, "Seller"),
        (TYPE_EXTENDED, "Extended"),
    ]

    STATUS_ACTIVE = "active"
    STATUS_EXPIRED = "expired"
    STATUS_CLAIMED = "claimed"
    STATUS_CANCELLED = "cancelled"

    STATUS_CHOICES = [
        (STATUS_ACTIVE, "Active"),
        (STATUS_EXPIRED, "Expired"),
        (STATUS_CLAIMED, "Claimed"),
        (STATUS_CANCELLED, "Cancelled"),
    ]

    asset = models.ForeignKey(
        "assets.Asset",
        on_delete=models.PROTECT,
        related_name="warranties",
    )
    warranty_provider = models.ForeignKey(
        "vendors.Vendor",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="provided_warranties",
    )
    warranty_number = models.CharField(max_length=100, blank=True)
    warranty_type = models.CharField(
        max_length=20,
        choices=TYPE_CHOICES,
        default=TYPE_MANUFACTURER,
    )
    start_date = models.DateField()
    end_date = models.DateField(db_index=True)
    coverage_details = models.TextField(blank=True)
    document = models.FileField(
        upload_to="warranties/%Y/%m/",
        blank=True,
        null=True,
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_ACTIVE,
        db_index=True,
    )
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_warranties",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-end_date", "-created_at"]
        verbose_name = "Asset Warranty"
        verbose_name_plural = "Asset Warranties"
        indexes = [
            models.Index(fields=["asset", "status", "end_date"], name="idx_warranty_asset_status"),
        ]

    @property
    def days_remaining(self):
        if not self.end_date:
            return None
        return (self.end_date - timezone.localdate()).days

    @property
    def is_expired_by_date(self):
        return bool(self.end_date and self.end_date < timezone.localdate())

    @property
    def effective_status(self):
        if self.status == self.STATUS_ACTIVE and self.is_expired_by_date:
            return self.STATUS_EXPIRED
        return self.status

    @property
    def is_currently_active(self):
        return self.status == self.STATUS_ACTIVE and not self.is_expired_by_date

    @property
    def is_expiring_soon(self):
        days = self.days_remaining
        return self.is_currently_active and days is not None and 0 <= days <= 30

    def clean(self):
        errors = {}
        if self.warranty_number is not None:
            self.warranty_number = self.warranty_number.strip()
        if self.start_date and self.end_date and self.end_date < self.start_date:
            errors["end_date"] = "Warranty end date cannot be earlier than start date."
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        ref = self.warranty_number or self.get_warranty_type_display()
        return f"{self.asset.asset_tag} - {ref}"
