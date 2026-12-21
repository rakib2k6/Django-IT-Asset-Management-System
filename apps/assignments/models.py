import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils import timezone


class Assignment(models.Model):

    CONDITION_GOOD = "good"
    CONDITION_FAIR = "fair"
    CONDITION_DAMAGED = "damaged"

    ASSIGN_CONDITION_CHOICES = [
        (CONDITION_GOOD, "Good"),
        (CONDITION_FAIR, "Fair / Normal Wear"),
    ]

    RETURN_CONDITION_CHOICES = [
        (CONDITION_GOOD, "Good"),
        (CONDITION_FAIR, "Fair / Normal Wear"),
        (CONDITION_DAMAGED, "Damaged / Needs Maintenance"),
    ]

    assignment_number = models.CharField(
        max_length=40,
        unique=True,
        blank=True,
        db_index=True,
    )

    employee = models.ForeignKey(
        "employees.Employee",
        on_delete=models.PROTECT,
        related_name="assignments"
    )

    asset = models.ForeignKey(
        "assets.Asset",
        on_delete=models.PROTECT,
        related_name="assignments"
    )

    assigned_date = models.DateField()

    expected_return_date = models.DateField(
        blank=True,
        null=True
    )

    assign_condition = models.CharField(
        max_length=20,
        choices=ASSIGN_CONDITION_CHOICES,
        default=CONDITION_GOOD,
    )

    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_assignments",
    )

    return_date = models.DateField(
        blank=True,
        null=True
    )

    return_condition = models.CharField(
        max_length=20,
        choices=RETURN_CONDITION_CHOICES,
        blank=True,
        null=True,
    )

    returned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="processed_returns",
    )

    notes = models.TextField(
        blank=True,
        null=True
    )

    return_notes = models.TextField(
        blank=True,
        null=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-assigned_date", "-created_at"]
        indexes = [
            models.Index(fields=["asset", "return_date"], name="idx_assign_asset_return"),
            models.Index(fields=["employee", "return_date"], name="idx_assign_emp_return"),
            models.Index(fields=["return_date"], name="idx_assign_return_date"),
            models.Index(fields=["expected_return_date"], name="idx_assign_expected_ret"),
        ]

    @property
    def is_active(self):
        return self.return_date is None

    @property
    def is_overdue(self):
        return (
            self.return_date is None
            and self.expected_return_date is not None
            and self.expected_return_date < timezone.localdate()
        )

    def clean(self):
        from apps.maintenance.models import MaintenanceRecord
        from apps.warranty_repairs.models import RepairRequest

        errors = {}
        original = None
        if self.pk:
            original = type(self).objects.filter(pk=self.pk).first()

        if (
            self.expected_return_date
            and self.assigned_date
            and self.expected_return_date < self.assigned_date
        ):
            errors["expected_return_date"] = (
                "Expected return date cannot be earlier than assigned date."
            )

        if self.return_date and self.assigned_date and self.return_date < self.assigned_date:
            errors["return_date"] = "Return date cannot be earlier than assigned date."

        if self.return_date is not None and not self.return_condition:
            # Allow legacy returned records edited without changing return_condition.
            if not (original and original.return_date is not None):
                self.return_condition = self.CONDITION_GOOD

        if original and original.return_date is not None:
            if self.employee_id != original.employee_id:
                errors["employee"] = "Cannot change employee on an already-returned assignment record."
            if self.asset_id != original.asset_id:
                errors["asset"] = "Cannot change the asset on an already-returned assignment record."
            if self.assigned_date != original.assigned_date:
                errors["assigned_date"] = "Cannot change assigned date on an already-returned assignment record."
            if self.return_date is None:
                errors["return_date"] = "Cannot clear return date on an already-returned assignment record."

        if self.employee_id:
            if (not original or self.employee_id != original.employee_id) and self.employee.status != "active":
                errors["employee"] = "Assets cannot be assigned to an inactive employee."

        if self.asset_id and self.return_date is None:
            is_new_or_swapped_asset = not original or self.asset_id != original.asset_id
            duplicate_active = (
                Assignment.objects.filter(asset_id=self.asset_id, return_date__isnull=True)
                .exclude(pk=self.pk)
                .exists()
            )
            if duplicate_active:
                errors["asset"] = "This asset already has an active assignment."
            elif is_new_or_swapped_asset and self.asset.status != "available":
                errors["asset"] = (
                    f"Only available assets can be assigned (current status: {self.asset.get_status_display()})."
                )
            elif self.asset.status in ("maintenance", "retired"):
                errors["asset"] = (
                    f"Asset cannot remain actively assigned while status is {self.asset.get_status_display()}."
                )

            if is_new_or_swapped_asset:
                if MaintenanceRecord.objects.filter(
                    asset_id=self.asset_id,
                    status__in=MaintenanceRecord.OPEN_STATUSES,
                ).exists():
                    errors["asset"] = "This asset has an open maintenance record and cannot be assigned."
                elif RepairRequest.objects.filter(
                    asset_id=self.asset_id,
                    status__in=RepairRequest.OPEN_STATUSES,
                ).exists():
                    errors["asset"] = "This asset has an open repair request and cannot be assigned."

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        ref_year = self.assigned_date.year if self.assigned_date else timezone.now().year
        if self.assignment_number:
            return super().save(*args, **kwargs)
        if self.pk:
            self.assignment_number = f"ASN-{ref_year}-{self.pk:04d}"
            return super().save(*args, **kwargs)

        with transaction.atomic():
            self.assignment_number = f"ASN-{ref_year}-TMP-{uuid.uuid4().hex[:16]}"
            super().save(*args, **kwargs)
            final_num = f"ASN-{ref_year}-{self.pk:04d}"
            type(self).objects.filter(pk=self.pk).update(assignment_number=final_num)
            self.assignment_number = final_num

    def __str__(self):
        prefix = f"{self.assignment_number}: " if self.assignment_number else ""
        return f"{prefix}{self.asset.asset_tag} → {self.employee.employee_id}"