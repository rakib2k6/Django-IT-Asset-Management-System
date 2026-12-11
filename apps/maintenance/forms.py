from django import forms
from django.utils import timezone

from apps.assets.models import Asset
from apps.assignments.models import Assignment

from .models import MaintenanceRecord


class MaintenanceCreateForm(forms.ModelForm):
    """Form for creating a new MaintenanceRecord with asset eligibility validation."""

    status = forms.ChoiceField(
        choices=[
            ("reported", "Reported"),
            ("in_progress", "In Progress"),
        ],
        initial="reported",
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    class Meta:
        model = MaintenanceRecord
        fields = [
            "asset",
            "issue_title",
            "description",
            "maintenance_type",
            "priority",
            "status",
            "reported_date",
            "start_date",
            "service_provider",
            "cost",
            "resolution_notes",
        ]
        widgets = {
            "asset": forms.Select(attrs={"class": "form-select"}),
            "issue_title": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Brief issue summary (e.g. Battery swelling, SSD failure)",
            }),
            "description": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Describe the issue, symptoms, or requested servicing...",
            }),
            "maintenance_type": forms.Select(attrs={"class": "form-select"}),
            "priority": forms.Select(attrs={"class": "form-select"}),
            "reported_date": forms.DateInput(attrs={
                "class": "form-control",
                "type": "date",
            }),
            "start_date": forms.DateInput(attrs={
                "class": "form-control",
                "type": "date",
            }),
            "service_provider": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Technician or vendor name (optional)",
            }),
            "cost": forms.NumberInput(attrs={
                "class": "form-control",
                "step": "0.01",
                "min": "0",
                "placeholder": "0.00 (optional)",
            }),
            "resolution_notes": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 2,
                "placeholder": "Initial diagnostics or notes (optional)",
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["asset"].queryset = Asset.objects.select_related("category").order_by("asset_tag")

    def clean_asset(self):
        asset = self.cleaned_data.get("asset")
        if not asset:
            return asset

        if asset.status == "retired":
            raise forms.ValidationError("Retired assets cannot enter maintenance.")

        if Assignment.objects.filter(asset=asset, return_date__isnull=True).exists() or asset.status == "assigned":
            raise forms.ValidationError(
                "This asset has an active assignment. Return the asset before placing it in maintenance."
            )

        if MaintenanceRecord.objects.filter(
            asset=asset,
            status__in=MaintenanceRecord.OPEN_STATUSES,
        ).exists():
            raise forms.ValidationError(
                "An open maintenance record already exists for this asset."
            )

        if asset.status != "available":
            raise forms.ValidationError(
                "Only available assets can enter maintenance."
            )

        return asset

    def clean_cost(self):
        cost = self.cleaned_data.get("cost")
        if cost is not None and cost < 0:
            raise forms.ValidationError("Repair cost cannot be negative.")
        return cost

    def clean(self):
        cleaned_data = super().clean()
        reported_date = cleaned_data.get("reported_date")
        start_date = cleaned_data.get("start_date")
        status = cleaned_data.get("status")

        if status == "in_progress" and not start_date:
            today = timezone.localdate()
            start_date = max(today, reported_date) if reported_date else today
            cleaned_data["start_date"] = start_date

        if start_date and reported_date and start_date < reported_date:
            self.add_error("start_date", "Start date cannot be earlier than reported date.")

        return cleaned_data


class MaintenanceUpdateForm(forms.ModelForm):
    """Form for updating an open MaintenanceRecord and performing valid status transitions."""

    class Meta:
        model = MaintenanceRecord
        fields = [
            "issue_title",
            "description",
            "maintenance_type",
            "priority",
            "status",
            "reported_date",
            "start_date",
            "completion_date",
            "service_provider",
            "cost",
            "resolution_notes",
        ]
        widgets = {
            "issue_title": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "maintenance_type": forms.Select(attrs={"class": "form-select"}),
            "priority": forms.Select(attrs={"class": "form-select"}),
            "status": forms.Select(attrs={"class": "form-select"}),
            "reported_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "start_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "completion_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "service_provider": forms.TextInput(attrs={"class": "form-control"}),
            "cost": forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "min": "0"}),
            "resolution_notes": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            allowed = MaintenanceRecord.ALLOWED_TRANSITIONS.get(
                self.instance.status,
                {self.instance.status},
            )
            self.fields["status"].choices = [
                choice
                for choice in MaintenanceRecord.STATUS_CHOICES
                if choice[0] in allowed
            ]

    def clean_cost(self):
        cost = self.cleaned_data.get("cost")
        if cost is not None and cost < 0:
            raise forms.ValidationError("Repair cost cannot be negative.")
        return cost

    def clean(self):
        cleaned_data = super().clean()
        if not self.instance or not self.instance.pk:
            return cleaned_data

        old_status = self.instance.status
        new_status = cleaned_data.get("status")
        reported_date = cleaned_data.get("reported_date")
        start_date = cleaned_data.get("start_date")
        completion_date = cleaned_data.get("completion_date")

        if self.instance.is_closed:
            raise forms.ValidationError(
                "Completed or cancelled maintenance records are closed history and cannot be modified."
            )

        allowed = MaintenanceRecord.ALLOWED_TRANSITIONS.get(old_status, {old_status})
        if new_status not in allowed:
            self.add_error(
                "status",
                f"Invalid status transition from {self.instance.get_status_display()} to {new_status}.",
            )

        if new_status == "in_progress" and not start_date:
            today = timezone.localdate()
            start_date = max(today, reported_date) if reported_date else today
            cleaned_data["start_date"] = start_date

        if new_status == "completed" and not completion_date:
            today = timezone.localdate()
            floor_date = max(
                (d for d in (reported_date, start_date) if d is not None),
                default=today,
            )
            completion_date = max(today, floor_date)
            cleaned_data["completion_date"] = completion_date

        if completion_date and new_status != "completed":
            self.add_error(
                "completion_date",
                "Completion date can only be set when status is Completed.",
            )

        if start_date and reported_date and start_date < reported_date:
            self.add_error("start_date", "Start date cannot be earlier than reported date.")

        if completion_date and reported_date and completion_date < reported_date:
            self.add_error("completion_date", "Completion date cannot be earlier than reported date.")

        if completion_date and start_date and completion_date < start_date:
            self.add_error("completion_date", "Completion date cannot be earlier than start date.")

        return cleaned_data
