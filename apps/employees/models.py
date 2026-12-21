
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Employee(models.Model):

    STATUS_CHOICES = [
        ("active", "Active"),
        ("inactive", "Inactive"),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employee_profile",
    )

    employee_id = models.CharField(
        max_length=20,
        unique=True
    )

    first_name = models.CharField(max_length=100)

    last_name = models.CharField(max_length=100)

    email = models.EmailField(unique=True)

    phone = models.CharField(
        max_length=20,
        blank=True,
        null=True
    )

    department = models.CharField(max_length=100)

    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default="active"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["employee_id"]

    def clean(self):
        super().clean()
        if self.pk and self.status == "inactive":
            from apps.assignments.models import Assignment

            active_assignments = list(
                Assignment.objects.filter(
                    employee_id=self.pk,
                    return_date__isnull=True,
                )
                .select_related("asset")
                .order_by("assigned_date", "id")
            )
            if active_assignments:
                preview = [
                    f"{item.asset.asset_tag} ({item.asset.name})"
                    for item in active_assignments[:5]
                ]
                extra = len(active_assignments) - len(preview)
                asset_list = ", ".join(preview)
                if extra > 0:
                    asset_list = f"{asset_list}, and {extra} more"
                raise ValidationError(
                    {
                        "status": (
                            f"Cannot deactivate this employee while they hold active asset "
                            f"assignment(s): {asset_list}. Please process the asset return(s) first."
                        )
                    }
                )

    def __str__(self):
        return f"{self.employee_id} - {self.first_name} {self.last_name}"
