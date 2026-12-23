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
    repair_request = models.ForeignKey(
        "RepairRequest",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="warranty_claims",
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

        if (
            self.warranty_id
            and self.repair_request_id
            and self.repair_request.asset_id != self.warranty.asset_id
        ):
            errors["repair_request"] = (
                "Selected repair request belongs to a different asset than the warranty."
            )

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


class RepairRequest(models.Model):
    """Coordinates internal and external IT asset repair workflows and costs."""

    TYPE_INTERNAL = "internal"
    TYPE_EXTERNAL = "external"

    TYPE_CHOICES = [
        (TYPE_INTERNAL, "Internal"),
        (TYPE_EXTERNAL, "External"),
    ]

    PRIORITY_LOW = "low"
    PRIORITY_MEDIUM = "medium"
    PRIORITY_HIGH = "high"
    PRIORITY_CRITICAL = "critical"

    PRIORITY_CHOICES = [
        (PRIORITY_LOW, "Low"),
        (PRIORITY_MEDIUM, "Medium"),
        (PRIORITY_HIGH, "High"),
        (PRIORITY_CRITICAL, "Critical"),
    ]

    STATUS_REQUESTED = "requested"
    STATUS_DIAGNOSING = "diagnosing"
    STATUS_WAITING_APPROVAL = "waiting_approval"
    STATUS_APPROVED = "approved"
    STATUS_IN_PROGRESS = "in_progress"
    STATUS_WAITING_PARTS = "waiting_parts"
    STATUS_SENT_TO_SHOP = "sent_to_shop"
    STATUS_RETURNED_FROM_SHOP = "returned_from_shop"
    STATUS_COMPLETED = "completed"
    STATUS_CANCELLED = "cancelled"

    STATUS_CHOICES = [
        (STATUS_REQUESTED, "Requested"),
        (STATUS_DIAGNOSING, "Diagnosing"),
        (STATUS_WAITING_APPROVAL, "Waiting for Approval"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_IN_PROGRESS, "In Progress"),
        (STATUS_WAITING_PARTS, "Waiting for Parts"),
        (STATUS_SENT_TO_SHOP, "Sent to Repair Shop"),
        (STATUS_RETURNED_FROM_SHOP, "Returned from Repair Shop"),
        (STATUS_COMPLETED, "Completed"),
        (STATUS_CANCELLED, "Cancelled"),
    ]

    CLOSED_STATUSES = (STATUS_COMPLETED, STATUS_CANCELLED)
    OPEN_STATUSES = (
        STATUS_REQUESTED,
        STATUS_DIAGNOSING,
        STATUS_WAITING_APPROVAL,
        STATUS_APPROVED,
        STATUS_IN_PROGRESS,
        STATUS_WAITING_PARTS,
        STATUS_SENT_TO_SHOP,
        STATUS_RETURNED_FROM_SHOP,
    )
    ACTIVE_EXECUTION_STATUSES = (
        STATUS_IN_PROGRESS,
        STATUS_WAITING_PARTS,
        STATUS_SENT_TO_SHOP,
        STATUS_RETURNED_FROM_SHOP,
    )

    ALLOWED_TRANSITIONS = {
        STATUS_REQUESTED: {
            STATUS_REQUESTED,
            STATUS_DIAGNOSING,
            STATUS_CANCELLED,
        },
        STATUS_DIAGNOSING: {
            STATUS_DIAGNOSING,
            STATUS_WAITING_APPROVAL,
            STATUS_APPROVED,
            STATUS_CANCELLED,
        },
        STATUS_WAITING_APPROVAL: {
            STATUS_WAITING_APPROVAL,
            STATUS_APPROVED,
            STATUS_CANCELLED,
        },
        STATUS_APPROVED: {
            STATUS_APPROVED,
            STATUS_IN_PROGRESS,
            STATUS_SENT_TO_SHOP,
            STATUS_CANCELLED,
        },
        STATUS_IN_PROGRESS: {
            STATUS_IN_PROGRESS,
            STATUS_WAITING_PARTS,
            STATUS_SENT_TO_SHOP,
            STATUS_COMPLETED,
            STATUS_CANCELLED,
        },
        STATUS_WAITING_PARTS: {
            STATUS_WAITING_PARTS,
            STATUS_IN_PROGRESS,
            STATUS_SENT_TO_SHOP,
            STATUS_CANCELLED,
        },
        STATUS_SENT_TO_SHOP: {
            STATUS_SENT_TO_SHOP,
            STATUS_RETURNED_FROM_SHOP,
            STATUS_CANCELLED,
        },
        STATUS_RETURNED_FROM_SHOP: {
            STATUS_RETURNED_FROM_SHOP,
            STATUS_IN_PROGRESS,
            STATUS_COMPLETED,
            STATUS_CANCELLED,
        },
        STATUS_COMPLETED: {STATUS_COMPLETED},
        STATUS_CANCELLED: {STATUS_CANCELLED},
    }

    repair_number = models.CharField(
        max_length=50,
        unique=True,
        editable=False,
        blank=True,
    )
    asset = models.ForeignKey(
        "assets.Asset",
        on_delete=models.PROTECT,
        related_name="repair_requests",
    )
    employee = models.ForeignKey(
        "employees.Employee",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="repair_requests",
    )
    ticket = models.ForeignKey(
        "helpdesk.SupportTicket",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="repair_requests",
    )
    repair_type = models.CharField(
        max_length=20,
        choices=TYPE_CHOICES,
        default=TYPE_INTERNAL,
        db_index=True,
    )
    repair_shop = models.ForeignKey(
        "vendors.Vendor",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="repair_requests",
    )
    priority = models.CharField(
        max_length=10,
        choices=PRIORITY_CHOICES,
        default=PRIORITY_MEDIUM,
        db_index=True,
    )
    assigned_technician = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_repair_requests",
    )
    warranty = models.ForeignKey(
        AssetWarranty,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="repair_requests",
    )
    reported_date = models.DateField(default=timezone.localdate)
    started_date = models.DateField(null=True, blank=True)
    sent_date = models.DateField(null=True, blank=True)
    expected_return_date = models.DateField(null=True, blank=True)
    actual_return_date = models.DateField(null=True, blank=True)
    estimated_cost = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )
    actual_cost = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )
    status = models.CharField(
        max_length=25,
        choices=STATUS_CHOICES,
        default=STATUS_REQUESTED,
        db_index=True,
    )
    previous_asset_status = models.CharField(
        max_length=20,
        blank=True,
        default="available",
    )
    problem_description = models.TextField()
    diagnosis = models.TextField(blank=True, default="")
    work_performed = models.TextField(blank=True, default="")
    parts_used = models.TextField(blank=True, default="")
    resolution_notes = models.TextField(blank=True)
    ready_for_use = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_repair_requests",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-reported_date", "-created_at"]
        verbose_name = "Repair Request"
        verbose_name_plural = "Repair Requests"
        indexes = [
            models.Index(fields=["status", "reported_date"], name="idx_repair_status_date"),
            models.Index(fields=["asset", "status"], name="idx_repair_asset_status"),
        ]

    @property
    def is_open(self):
        return self.status in self.OPEN_STATUSES

    @property
    def is_closed(self):
        return self.status in self.CLOSED_STATUSES

    @property
    def downtime_days(self):
        start = self.sent_date or self.started_date or self.reported_date
        if not start:
            return None
        end = self.actual_return_date
        if not end:
            if self.status == self.STATUS_COMPLETED:
                end = self.updated_at.date() if self.updated_at else timezone.localdate()
            elif self.is_open and self.status in self.ACTIVE_EXECUTION_STATUSES:
                end = timezone.localdate()
            else:
                return 0
        return max((end - start).days, 0)

    def clean(self):
        errors = {}
        if self.repair_type == self.TYPE_INTERNAL:
            self.repair_shop = None
            if self.status in (self.STATUS_SENT_TO_SHOP, self.STATUS_RETURNED_FROM_SHOP):
                errors["status"] = "Shop dispatch statuses apply only to External repairs."
        elif self.repair_type == self.TYPE_EXTERNAL:
            if not self.repair_shop_id:
                errors["repair_shop"] = "External repair requires selecting an active Repair Shop."
            elif not self.repair_shop.is_repair_shop:
                errors["repair_shop"] = "Selected vendor is not marked as a Repair Shop."
            elif not self.repair_shop.is_active and not self.pk:
                errors["repair_shop"] = "Selected Repair Shop is inactive."

        if self.estimated_cost is not None and self.estimated_cost < 0:
            errors["estimated_cost"] = "Estimated cost cannot be negative."
        if self.actual_cost is not None and self.actual_cost < 0:
            errors["actual_cost"] = "Actual cost cannot be negative."

        if self.started_date and self.reported_date and self.started_date < self.reported_date:
            errors["started_date"] = "Start date cannot be earlier than reported date."
        if self.sent_date and self.reported_date and self.sent_date < self.reported_date:
            errors["sent_date"] = "Sent date cannot be earlier than reported date."
        if self.expected_return_date and self.sent_date and self.expected_return_date < self.sent_date:
            errors["expected_return_date"] = "Expected return date cannot be earlier than sent date."
        elif self.expected_return_date and self.reported_date and self.expected_return_date < self.reported_date:
            errors["expected_return_date"] = "Expected return date cannot be earlier than reported date."

        if self.actual_return_date and self.sent_date and self.actual_return_date < self.sent_date:
            errors["actual_return_date"] = "Actual return date cannot be earlier than sent date."
        elif self.actual_return_date and self.started_date and self.actual_return_date < self.started_date:
            errors["actual_return_date"] = "Actual return date cannot be earlier than start date."
        elif self.actual_return_date and self.reported_date and self.actual_return_date < self.reported_date:
            errors["actual_return_date"] = "Actual return date cannot be earlier than reported date."

        if self.warranty_id and self.asset_id and self.warranty.asset_id != self.asset_id:
            errors["warranty"] = "Selected warranty belongs to a different asset."

        if self.asset_id and self.is_open:
            duplicate_open = (
                RepairRequest.objects.filter(
                    asset_id=self.asset_id,
                    status__in=self.OPEN_STATUSES,
                )
                .exclude(pk=self.pk)
                .exists()
            )
            if duplicate_open:
                errors["asset"] = "An open repair request already exists for this asset."

        if self.status == self.STATUS_COMPLETED and not self.ready_for_use:
            errors["ready_for_use"] = (
                "Confirm the asset is ready for use before completing this repair."
            )

        if (
            self.ticket_id
            and self.asset_id
            and self.ticket.asset_id
            and self.ticket.asset_id != self.asset_id
        ):
            errors["ticket"] = "Selected helpdesk ticket is linked to a different asset."

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.repair_number:
            return super().save(*args, **kwargs)

        current_year = timezone.now().year
        if self.pk:
            self.repair_number = f"RPR-{current_year}-{self.pk:04d}"
            return super().save(*args, **kwargs)

        with transaction.atomic():
            self.repair_number = f"RPR-{current_year}-TMP-{uuid.uuid4().hex}"
            super().save(*args, **kwargs)
            final_number = f"RPR-{current_year}-{self.pk:04d}"
            type(self).objects.filter(pk=self.pk).update(repair_number=final_number)
            self.repair_number = final_number

    def __str__(self):
        return f"{self.repair_number} - {self.asset.asset_tag}"


def get_repair_technicians():
    """Return active users eligible to be assigned internal repairs."""
    from django.contrib.auth import get_user_model
    from django.db.models import Q

    User = get_user_model()
    repair_codenames = ("change_repairrequest", "add_repairrequest")
    return (
        User.objects.filter(is_active=True)
        .filter(
            Q(is_superuser=True)
            | Q(
                user_permissions__content_type__app_label="warranty_repairs",
                user_permissions__codename__in=repair_codenames,
            )
            | Q(
                groups__permissions__content_type__app_label="warranty_repairs",
                groups__permissions__codename__in=repair_codenames,
            )
        )
        .distinct()
        .order_by("username")
    )
