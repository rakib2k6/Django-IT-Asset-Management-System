
from django import forms
from django.db.models import Q

from apps.employees.models import Employee
from apps.maintenance.models import MaintenanceRecord
from apps.warranty_repairs.models import RepairRequest

from .models import Assignment


class AssignmentForm(forms.ModelForm):

    class Meta:
        model = Assignment

        fields = [
            "employee",
            "asset",
            "assigned_date",
            "notes",
        ]

        widgets = {
            "employee": forms.Select(attrs={
                "class": "form-select",
            }),

            "asset": forms.Select(attrs={
                "class": "form-select",
            }),

            "assigned_date": forms.DateInput(attrs={
                "class": "form-control",
                "type": "date",
            }),

            "notes": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Enter assignment notes",
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk and self.instance.employee_id:
            self.fields["employee"].queryset = Employee.objects.filter(
                Q(status="active") | Q(pk=self.instance.employee_id)
            ).order_by("employee_id")
        else:
            self.fields["employee"].queryset = Employee.objects.filter(
                status="active"
            ).order_by("employee_id")

    def clean(self):
        cleaned_data = super().clean()

        employee = cleaned_data.get("employee")
        asset = cleaned_data.get("asset")

        is_create = not (self.instance and self.instance.pk)
        is_returned_history = bool(self.instance and self.instance.pk and self.instance.return_date is not None)

        if employee and employee.status != "active":
            if is_create or employee.pk != self.instance.employee_id:
                self.add_error(
                    "employee",
                    "Assets cannot be assigned to an inactive employee.",
                )

        if asset:
            if is_returned_history and asset.pk != self.instance.asset_id:
                self.add_error(
                    "asset",
                    "Cannot change the asset on an already-returned assignment record.",
                )

            if not is_returned_history:
                active_assignment = (
                    Assignment.objects.filter(
                        asset=asset,
                        return_date__isnull=True,
                    )
                    .exclude(pk=self.instance.pk)
                    .exists()
                )

                if active_assignment:
                    self.add_error(
                        "asset",
                        "This asset is already assigned to another employee.",
                    )

                if (is_create or asset.pk != self.instance.asset_id) and MaintenanceRecord.objects.filter(
                    asset=asset,
                    status__in=MaintenanceRecord.OPEN_STATUSES,
                ).exists():
                    self.add_error(
                        "asset",
                        "This asset has an open maintenance record and cannot be assigned.",
                    )

                if (is_create or asset.pk != self.instance.asset_id) and RepairRequest.objects.filter(
                    asset=asset,
                    status__in=RepairRequest.OPEN_STATUSES,
                ).exists():
                    self.add_error(
                        "asset",
                        "This asset has an open repair request and cannot be assigned.",
                    )

        return cleaned_data
