
import uuid

from django.conf import settings
from django.db import models, transaction
from django.utils import timezone


class SupportTicket(models.Model):

    STATUS_OPEN = "open"
    STATUS_ASSIGNED = "assigned"
    STATUS_IN_PROGRESS = "in_progress"
    STATUS_PENDING = "pending"
    STATUS_RESOLVED = "resolved"
    STATUS_CLOSED = "closed"
    STATUS_REOPENED = "reopened"

    STATUS_CHOICES = [
        (STATUS_OPEN, "Open"),
        (STATUS_ASSIGNED, "Assigned"),
        (STATUS_IN_PROGRESS, "In Progress"),
        (STATUS_PENDING, "Pending"),
        (STATUS_RESOLVED, "Resolved"),
        (STATUS_CLOSED, "Closed"),
        (STATUS_REOPENED, "Reopened"),
    ]

    PRIORITY_CHOICES = [
        ("low", "Low"),
        ("medium", "Medium"),
        ("high", "High"),
        ("critical", "Critical"),
    ]

    CATEGORY_CHOICES = [
        ("hardware", "Hardware Problem"),
        ("software", "Software Installation"),
        ("network", "Network / Internet"),
        ("account", "Account Access"),
        ("other", "Other"),
    ]

    ticket_id = models.CharField(
        max_length=50,
        unique=True,
        editable=False,
        blank=True,
    )

    employee = models.ForeignKey(
        "employees.Employee",
        on_delete=models.PROTECT,
        related_name="support_tickets",
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_support_tickets",
    )

    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_support_tickets",
    )

    asset = models.ForeignKey(
        "assets.Asset",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="support_tickets",
    )

    category = models.CharField(
        max_length=20,
        choices=CATEGORY_CHOICES,
    )

    priority = models.CharField(
        max_length=10,
        choices=PRIORITY_CHOICES,
        default="medium",
    )

    title = models.CharField(max_length=200)
    description = models.TextField()

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_OPEN,
    )

    resolution_notes = models.TextField(blank=True)

    reopened_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    reopened_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reopened_support_tickets",
    )

    reopen_reason = models.TextField(
        blank=True,
    )

    

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        permissions = [
            ("assign_supportticket", "Can assign support tickets"),
            ("resolve_supportticket", "Can resolve support tickets"),
        ]

    def save(self, *args, **kwargs):

        # Existing ticket with an assigned ID
        if self.ticket_id:
            return super().save(*args, **kwargs)

        current_year = timezone.now().year

        # Repair an existing ticket with an empty ID
        if self.pk:
            self.ticket_id = f"TKT-{current_year}-{self.pk:04d}"
            return super().save(*args, **kwargs)

        # Create a new ticket with a temporary unique ID
        with transaction.atomic():

            self.ticket_id = (
                f"TKT-{current_year}-TMP-{uuid.uuid4().hex}"
            )

            super().save(*args, **kwargs)

            # Generate final ID using database Auto Increment ID
            final_ticket_id = (
                f"TKT-{current_year}-{self.pk:04d}"
            )

            type(self).objects.filter(pk=self.pk).update(
                ticket_id=final_ticket_id
            )

            self.ticket_id = final_ticket_id

    def __str__(self):
        return f"{self.ticket_id} - {self.title}"


class TicketComment(models.Model):

    ticket = models.ForeignKey(
        SupportTicket,
        on_delete=models.CASCADE,
        related_name="comments",
    )

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="helpdesk_comments",
    )

    comment = models.TextField()

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.ticket.ticket_id} - {self.author.username}"


def get_helpdesk_technicians():
    """Return active users eligible to handle Helpdesk tickets (Superusers or permitted Normal Users)."""
    from django.contrib.auth import get_user_model
    from django.db.models import Q

    User = get_user_model()
    helpdesk_codenames = (
        "change_supportticket",
        "assign_supportticket",
        "resolve_supportticket",
    )
    return (
        User.objects.filter(is_active=True)
        .filter(
            Q(is_superuser=True)
            | Q(
                user_permissions__content_type__app_label="helpdesk",
                user_permissions__codename__in=helpdesk_codenames,
            )
            | Q(
                groups__permissions__content_type__app_label="helpdesk",
                groups__permissions__codename__in=helpdesk_codenames,
            )
        )
        .distinct()
        .order_by("username")
    )
