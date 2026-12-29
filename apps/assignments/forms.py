
from django import forms
from django.db.models import Q
from django.utils import timezone

from apps.assets.models import Asset
from apps.employees.models import Employee
from apps.maintenance.models import MaintenanceRecord
from apps.warranty_repairs.models import RepairRequest

from .models import Assignment


def get_eligible_assets_queryset(*, include_asset_pk=None):
    """Return queryset of assets eligible for a new assignment (no active assignment/maintenance/repair)."""
    blocked_asset_ids = (
        set(
            Assignment.objects.filter(return_date__isnull=True).values_list(
                "asset_id", flat=True
            )
        )
        | set(
            MaintenanceRecord.objects.filter(
                status__in=MaintenanceRecord.OPEN_STATUSES
            ).values_list("asset_id", flat=True)
        )
        | set(
            RepairRequest.objects.filter(
                status__in=RepairRequest.OPEN_STATUSES
            ).values_list("asset_id", flat=True)
        )
    )
    eligible_q = Q(status="available") & ~Q(pk__in=blocked_asset_ids)
    if include_asset_pk:
        eligible_q |= Q(pk=include_asset_pk)
    return (
        Asset.objects.filter(eligible_q)
        .select_related("category")
        .order_by("asset_tag")
    )


def get_asset_assignment_block_reason(asset):
    """Return a clear error message explaining why an asset cannot be assigned, or None if eligible."""
    if Assignment.objects.filter(asset=asset, return_date__isnull=True).exists():
        return f"Asset '{asset.asset_tag}' is already assigned to another employee."
    if asset.status != "available":
        return (
            f"Asset '{asset.asset_tag}' cannot be assigned "
            f"(current status: {asset.get_status_display()})."
        )
    if MaintenanceRecord.objects.filter(
        asset=asset,
        status__in=MaintenanceRecord.OPEN_STATUSES,
    ).exists():
        return f"Asset '{asset.asset_tag}' has an open maintenance record and cannot be assigned."
    if RepairRequest.objects.filter(
        asset=asset,
        status__in=RepairRequest.OPEN_STATUSES,
    ).exists():
        return f"Asset '{asset.asset_tag}' has an open repair request and cannot be assigned."
    return None


class MultiAssetAssignmentForm(forms.Form):
    """Create one or more individual Assignment records for one active employee atomically."""

    employee = forms.ModelChoiceField(
        label="Employee",
        queryset=Employee.objects.none(),
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    assets = forms.ModelMultipleChoiceField(
        label="Assets to Assign",
        queryset=Asset.objects.none(),
        widget=forms.CheckboxSelectMultiple(),
        error_messages={
            "required": "Please select at least one available asset to assign.",
        },
    )
    assigned_date = forms.DateField(
        label="Assigned Date",
        widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}),
    )
    expected_return_date = forms.DateField(
        label="Expected Return Date (Optional)",
        required=False,
        widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}),
    )
    assign_condition = forms.ChoiceField(
        label="Assignment Condition",
        required=False,
        choices=Assignment.ASSIGN_CONDITION_CHOICES,
        initial=Assignment.CONDITION_GOOD,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    notes = forms.CharField(
        label="Assignment Notes",
        required=False,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Enter assignment notes or handover remarks",
            }
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["employee"].queryset = Employee.objects.filter(
            status="active"
        ).order_by("employee_id")
        # Allow any asset ID through initial queryset lookup so clean_assets can
        # produce a clear error naming the specific unavailable/restricted asset.
        self.fields["assets"].queryset = (
            Asset.objects.select_related("category").order_by("asset_tag")
        )
        self.eligible_assets = list(get_eligible_assets_queryset())
        if not self.is_bound:
            self.initial.setdefault("assigned_date", timezone.localdate())
            self.initial.setdefault("assign_condition", Assignment.CONDITION_GOOD)

    def clean_employee(self):
        employee = self.cleaned_data.get("employee")
        if employee and employee.status != "active":
            raise forms.ValidationError("Assets cannot be assigned to an inactive employee.")
        return employee

    def clean_assets(self):
        raw_assets = self.cleaned_data.get("assets")
        if not raw_assets:
            raise forms.ValidationError(
                "Please select at least one available asset to assign."
            )

        # Deduplicate while preserving order
        seen = set()
        unique_assets = []
        for asset in raw_assets:
            if asset.pk not in seen:
                seen.add(asset.pk)
                unique_assets.append(asset)

        errors = []
        for asset in unique_assets:
            reason = get_asset_assignment_block_reason(asset)
            if reason:
                errors.append(reason)
        if errors:
            raise forms.ValidationError(errors)

        return unique_assets

    def clean_assign_condition(self):
        val = (self.cleaned_data.get("assign_condition") or "").strip()
        return val or Assignment.CONDITION_GOOD

    def clean(self):
        cleaned_data = super().clean()
        assigned_date = cleaned_data.get("assigned_date")
        expected_return_date = cleaned_data.get("expected_return_date")
        if expected_return_date and assigned_date and expected_return_date < assigned_date:
            self.add_error(
                "expected_return_date",
                "Expected return date cannot be earlier than assigned date.",
            )
        return cleaned_data


class AssignmentForm(forms.ModelForm):

    class Meta:
        model = Assignment

        fields = [
            "employee",
            "asset",
            "assigned_date",
            "expected_return_date",
            "assign_condition",
            "notes",
        ]

        labels = {
            "assigned_date": "Assigned Date",
            "expected_return_date": "Expected Return Date (Optional)",
            "assign_condition": "Assignment Condition",
            "notes": "Assignment Notes",
        }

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

            "expected_return_date": forms.DateInput(attrs={
                "class": "form-control",
                "type": "date",
            }),

            "assign_condition": forms.Select(attrs={
                "class": "form-select",
            }),

            "notes": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Enter assignment notes or handover remarks",
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        is_edit = bool(self.instance and self.instance.pk)
        if is_edit and self.instance.employee_id:
            self.fields["employee"].queryset = Employee.objects.filter(
                Q(status="active") | Q(pk=self.instance.employee_id)
            ).order_by("employee_id")
        else:
            self.fields["employee"].queryset = Employee.objects.filter(
                status="active"
            ).order_by("employee_id")

        self.fields["expected_return_date"].required = False
        self.fields["assign_condition"].required = False
        if not is_edit:
            self.initial.setdefault("assign_condition", Assignment.CONDITION_GOOD)

        self.fields["asset"].queryset = get_eligible_assets_queryset(
            include_asset_pk=self.instance.asset_id if is_edit else None
        )

    def clean_assign_condition(self):
        val = (self.cleaned_data.get("assign_condition") or "").strip()
        if not val:
            if self.instance and self.instance.pk and self.instance.assign_condition:
                return self.instance.assign_condition
            return Assignment.CONDITION_GOOD
        return val

    def clean(self):
        cleaned_data = super().clean()

        employee = cleaned_data.get("employee")
        asset = cleaned_data.get("asset")
        assigned_date = cleaned_data.get("assigned_date")
        expected_return_date = cleaned_data.get("expected_return_date")
        assign_condition = cleaned_data.get("assign_condition")

        is_create = not (self.instance and self.instance.pk)
        is_returned_history = bool(
            self.instance and self.instance.pk and self.instance.return_date is not None
        )

        if expected_return_date and assigned_date and expected_return_date < assigned_date:
            self.add_error(
                "expected_return_date",
                "Expected return date cannot be earlier than assigned date.",
            )

        if is_returned_history:
            if employee and employee.pk != self.instance.employee_id:
                self.add_error(
                    "employee",
                    "Cannot change employee on an already-returned assignment record.",
                )
            if asset and asset.pk != self.instance.asset_id:
                self.add_error(
                    "asset",
                    "Cannot change the asset on an already-returned assignment record.",
                )
            if assigned_date and assigned_date != self.instance.assigned_date:
                self.add_error(
                    "assigned_date",
                    "Cannot change assigned date on an already-returned assignment record.",
                )
            if expected_return_date != self.instance.expected_return_date and "expected_return_date" in self.data:
                self.add_error(
                    "expected_return_date",
                    "Cannot change expected return date on an already-returned assignment record.",
                )
            if assign_condition and assign_condition != self.instance.assign_condition and "assign_condition" in self.data:
                self.add_error(
                    "assign_condition",
                    "Cannot change assignment condition on an already-returned assignment record.",
                )
            return cleaned_data

        if employee and employee.status != "active":
            if is_create or employee.pk != self.instance.employee_id:
                self.add_error(
                    "employee",
                    "Assets cannot be assigned to an inactive employee.",
                )

        if asset:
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
            elif (is_create or asset.pk != self.instance.asset_id) and asset.status != "available":
                self.add_error(
                    "asset",
                    "Only available assets can be assigned.",
                )
            elif asset.status in ("maintenance", "retired"):
                self.add_error(
                    "asset",
                    f"Cannot assign an asset with status {asset.get_status_display()}.",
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


class AssignmentReturnForm(forms.Form):
    """Form capturing return date, condition, notes, and damaged-asset follow-up."""

    FOLLOWUP_STATUS_ONLY = "status_only"
    FOLLOWUP_CREATE_MAINTENANCE = "create_maintenance"
    FOLLOWUP_CREATE_REPAIR = "create_repair"

    return_date = forms.DateField(
        label="Return Date",
        widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}),
    )
    return_condition = forms.ChoiceField(
        label="Return Condition",
        choices=Assignment.RETURN_CONDITION_CHOICES,
        initial=Assignment.CONDITION_GOOD,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    damaged_followup = forms.ChoiceField(
        label="Damaged Asset Follow-up",
        required=False,
        initial=FOLLOWUP_STATUS_ONLY,
        widget=forms.RadioSelect(attrs={"class": "form-check-input"}),
    )
    return_notes = forms.CharField(
        label="Return Notes",
        required=False,
        widget=forms.Textarea(attrs={
            "class": "form-control",
            "rows": 3,
            "placeholder": "Optional condition details, missing accessories, or damage notes",
        }),
    )

    def __init__(self, *args, assignment=None, user=None, **kwargs):
        self.assignment = assignment
        self.user = user
        super().__init__(*args, **kwargs)
        if not self.is_bound:
            self.initial.setdefault("return_date", timezone.localdate())
            self.initial.setdefault("return_condition", Assignment.CONDITION_GOOD)
            self.initial.setdefault("damaged_followup", self.FOLLOWUP_STATUS_ONLY)

        followup_choices = [
            (
                self.FOLLOWUP_STATUS_ONLY,
                "Mark Asset as Maintenance status only (record service later)",
            ),
        ]
        if user and (user.is_superuser or user.has_perm("maintenance.add_maintenancerecord")):
            followup_choices.append(
                (
                    self.FOLLOWUP_CREATE_MAINTENANCE,
                    "Mark as Maintenance & automatically open Maintenance Record",
                )
            )
        if user and (user.is_superuser or user.has_perm("warranty_repairs.add_repairrequest")):
            followup_choices.append(
                (
                    self.FOLLOWUP_CREATE_REPAIR,
                    "Mark as Maintenance & open Repair Request form",
                )
            )
        self.fields["damaged_followup"].choices = followup_choices

    def clean_return_date(self):
        ret_date = self.cleaned_data.get("return_date")
        if (
            ret_date
            and self.assignment
            and self.assignment.assigned_date
            and ret_date < self.assignment.assigned_date
        ):
            raise forms.ValidationError(
                f"Return date cannot be earlier than assigned date ({self.assignment.assigned_date:%Y-%m-%d})."
            )
        return ret_date

    def clean_return_notes(self):
        notes = (self.cleaned_data.get("return_notes") or "").strip()
        return notes or None

    def clean_damaged_followup(self):
        val = (self.cleaned_data.get("damaged_followup") or "").strip()
        return val or self.FOLLOWUP_STATUS_ONLY
