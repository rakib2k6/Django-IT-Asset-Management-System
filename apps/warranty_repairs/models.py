import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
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


class WarrantyClaim(models.Model):
    """Tracks warranty claim submission, review, approval/rejection, and resolution."""

    STATUS_DRAFT = "draft"
    STATUS_SUBMITTED = "submitted"
    STATUS_UNDER_REVIEW = "under_review"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"
    STATUS_COMPLETED = "completed"
    STATUS_CANCELLED = "cancelled"

    STATUS_CHOICES = [
        (STATUS_DRAFT, "Draft"),
        (STATUS_SUBMITTED, "Submitted"),
        (STATUS_UNDER_REVIEW, "Under Review"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_REJECTED, "Rejected"),
        (STATUS_COMPLETED, "Completed"),
        (STATUS_CANCELLED, "Cancelled"),
    ]

    PENDING_STATUSES = (STATUS_DRAFT, STATUS_SUBMITTED, STATUS_UNDER_REVIEW)
    CLOSED_STATUSES = (STATUS_REJECTED, STATUS_COMPLETED, STATUS_CANCELLED)

    ALLOWED_TRANSITIONS = {
        STATUS_DRAFT: {STATUS_DRAFT, STATUS_SUBMITTED, STATUS_CANCELLED},
        STATUS_SUBMITTED: {
            STATUS_SUBMITTED,
            STATUS_UNDER_REVIEW,
            STATUS_APPROVED,
            STATUS_REJECTED,
            STATUS_CANCELLED,
        },
        STATUS_UNDER_REVIEW: {
            STATUS_UNDER_REVIEW,
            STATUS_APPROVED,
            STATUS_REJECTED,
            STATUS_CANCELLED,
        },
        STATUS_APPROVED: {STATUS_APPROVED, STATUS_COMPLETED, STATUS_CANCELLED},
        STATUS_REJECTED: {STATUS_REJECTED},
        STATUS_COMPLETED: {STATUS_COMPLETED},
        STATUS_CANCELLED: {STATUS_CANCELLED},
    }

    warranty = models.ForeignKey(
        AssetWarranty,
        on_delete=models.PROTECT,
        related_name="claims",
    )
    claim_number = models.CharField(
        max_length=50,
        unique=True,
        editable=False,
        blank=True,
    )
    claim_date = models.DateField(default=timezone.localdate)
    vendor = models.ForeignKey(
        "vendors.Vendor",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="warranty_claims",
    )
    claim_status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_DRAFT,
        db_index=True,
    )
    claim_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )
    description = models.TextField(blank=True)
    resolution_notes = models.TextField(blank=True)
    resolved_date = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_warranty_claims",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-claim_date", "-created_at"]
        verbose_name = "Warranty Claim"
        verbose_name_plural = "Warranty Claims"
        indexes = [
            models.Index(fields=["claim_status", "claim_date"], name="idx_claim_status_date"),
        ]

    @property
    def is_closed(self):
        return self.claim_status in self.CLOSED_STATUSES

    def clean(self):
        errors = {}
        if self.claim_amount is not None and self.claim_amount < 0:
            errors["claim_amount"] = "Claim amount cannot be negative."

        if self.resolved_date and self.claim_date and self.resolved_date < self.claim_date:
            errors["resolved_date"] = "Resolved date cannot be earlier than claim date."

        if self.warranty_id and not self.pk:
            if self.warranty.status == AssetWarranty.STATUS_CANCELLED:
                errors["warranty"] = "Cannot file a claim against a cancelled warranty."
            elif self.warranty.effective_status == AssetWarranty.STATUS_EXPIRED:
                errors["warranty"] = "Cannot file a claim against an expired warranty."
            elif self.claim_date and self.warranty.end_date and self.claim_date > self.warranty.end_date:
                errors["claim_date"] = "Claim date cannot be after the warranty end date."

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.claim_status in (self.STATUS_COMPLETED, self.STATUS_REJECTED) and not self.resolved_date:
            self.resolved_date = max(timezone.localdate(), self.claim_date)

        if self.claim_number:
            return super().save(*args, **kwargs)

        current_year = timezone.now().year
        if self.pk:
            self.claim_number = f"CLM-{current_year}-{self.pk:04d}"
            return super().save(*args, **kwargs)

        with transaction.atomic():
            self.claim_number = f"CLM-{current_year}-TMP-{uuid.uuid4().hex}"
            super().save(*args, **kwargs)
            final_number = f"CLM-{current_year}-{self.pk:04d}"
            type(self).objects.filter(pk=self.pk).update(claim_number=final_number)
            self.claim_number = final_number

    def __str__(self):
        return f"{self.claim_number} ({self.warranty.asset.asset_tag})"
