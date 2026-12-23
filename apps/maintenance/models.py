from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class MaintenanceRecord(models.Model):
    """Tracks repair, servicing, and preventive maintenance lifecycle for an IT asset."""

    TYPE_CHOICES = [
        ("repair", "Repair"),
        ("preventive", "Preventive Maintenance"),
        ("servicing", "Servicing"),
        ("upgrade", "Upgrade"),
        ("other", "Other"),
    ]

    PRIORITY_CHOICES = [
        ("low", "Low"),
        ("medium", "Medium"),
        ("high", "High"),
        ("critical", "Critical"),
    ]

    STATUS_CHOICES = [
        ("reported", "Reported"),
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    ]

    OPEN_STATUSES = ("reported", "in_progress")
    CLOSED_STATUSES = ("completed", "cancelled")

    ALLOWED_TRANSITIONS = {
        "reported": {"reported", "in_progress", "cancelled"},
        "in_progress": {"in_progress", "completed", "cancelled"},
        "completed": {"completed"},
        "cancelled": {"cancelled"},
    }

    asset = models.ForeignKey(
        "assets.Asset",
        on_delete=models.PROTECT,
        related_name="maintenance_records",
    )
    repair_request = models.ForeignKey(
        "warranty_repairs.RepairRequest",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="maintenance_records",
    )
    ticket = models.ForeignKey(
        "helpdesk.SupportTicket",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="maintenance_records",
    )
    issue_title = models.CharField(max_length=150)
    description = models.TextField()
    maintenance_type = models.CharField(
        max_length=20,
        choices=TYPE_CHOICES,
        default="repair",
    )
    priority = models.CharField(
        max_length=20,
        choices=PRIORITY_CHOICES,
        default="medium",
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="reported",
    )
    reported_date = models.DateField(default=timezone.localdate)
    start_date = models.DateField(blank=True, null=True)
    completion_date = models.DateField(blank=True, null=True)
    service_provider = models.CharField(max_length=150, blank=True, null=True)
    cost = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        blank=True,
        null=True,
    )
    resolution_notes = models.TextField(blank=True, null=True)
    previous_asset_status = models.CharField(
        max_length=20,
        blank=True,
        default="available",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_maintenance_records",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-reported_date", "-created_at"]

    def __str__(self):
        return f"{self.asset.asset_tag} - {self.issue_title} ({self.get_status_display()})"

    @property
    def is_open(self):
        return self.status in self.OPEN_STATUSES

    @property
    def is_closed(self):
        return self.status in self.CLOSED_STATUSES

    def clean(self):
        errors = {}
        if self.cost is not None and self.cost < 0:
            errors["cost"] = "Repair cost cannot be negative."

        if self.start_date and self.reported_date and self.start_date < self.reported_date:
            errors["start_date"] = "Start date cannot be earlier than reported date."

        if self.completion_date and self.reported_date and self.completion_date < self.reported_date:
            errors["completion_date"] = "Completion date cannot be earlier than reported date."

        if self.completion_date and self.start_date and self.completion_date < self.start_date:
            errors["completion_date"] = "Completion date cannot be earlier than start date."

        if self.completion_date and self.status != "completed":
            errors["completion_date"] = "Completion date can only be set when status is Completed."

        if (
            self.ticket_id
            and self.asset_id
            and self.ticket.asset_id
            and self.ticket.asset_id != self.asset_id
        ):
            errors["ticket"] = "Selected helpdesk ticket is linked to a different asset."

        if (
            self.repair_request_id
            and self.asset_id
            and self.repair_request.asset_id != self.asset_id
        ):
            errors["repair_request"] = "Selected repair request belongs to a different asset."

        if (
            self.ticket_id
            and self.repair_request_id
            and self.repair_request.ticket_id
            and self.repair_request.ticket_id != self.ticket_id
        ):
            errors["ticket"] = "Selected helpdesk ticket does not match the repair request's ticket."

        if self.asset_id and self.is_open:
            duplicate = (
                MaintenanceRecord.objects.filter(
                    asset_id=self.asset_id,
                    status__in=self.OPEN_STATUSES,
                )
                .exclude(pk=self.pk)
                .exists()
            )
            if duplicate:
                errors["asset"] = "An open maintenance record already exists for this asset."

        if errors:
            raise ValidationError(errors)
