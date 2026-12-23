
from django import forms
from apps.assets.models import Asset
from apps.employees.models import Employee
from .models import SupportTicket, TicketComment


class SupportTicketForm(forms.ModelForm):
    class Meta:
        model = SupportTicket
        fields = [
            "employee",
            "asset",
            "category",
            "priority",
            "title",
            "description",
        ]

        widgets = {
            "employee": forms.Select(attrs={
                "class": "form-select",
            }),
            "asset": forms.Select(attrs={
                "class": "form-select",
            }),
            "category": forms.Select(attrs={
                "class": "form-select",
            }),
            "priority": forms.Select(attrs={
                "class": "form-select",
            }),
            "title": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter issue title",
            }),
            "description": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 5,
                "placeholder": "Describe your issue in detail",
            }),
        }

    def __init__(self, *args, can_select_employee=False, user_employee=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.can_select_employee = can_select_employee
        self.user_employee = user_employee
        self.fields["asset"].required = False
        self.fields["asset"].empty_label = "— Optional Related Asset —"

        if can_select_employee:
            self.fields["employee"].queryset = Employee.objects.filter(
                status="active"
            ).order_by("employee_id")
            self.fields["employee"].empty_label = "Select affected employee"
            self.fields["asset"].queryset = Asset.objects.select_related(
                "category"
            ).order_by("asset_tag")
        else:
            self.fields.pop("employee", None)
            if user_employee is not None:
                self.fields["asset"].queryset = Asset.objects.filter(
                    assignments__employee=user_employee,
                    assignments__return_date__isnull=True,
                ).select_related("category").distinct().order_by("asset_tag")
                self.fields["asset"].help_text = (
                    "Only assets currently assigned to you can be selected."
                )
            else:
                self.fields["asset"].queryset = Asset.objects.none()

    def clean_asset(self):
        asset = self.cleaned_data.get("asset")
        if asset and not self.can_select_employee and self.user_employee is not None:
            is_assigned_to_user = asset.assignments.filter(
                employee=self.user_employee,
                return_date__isnull=True,
            ).exists()
            if not is_assigned_to_user:
                raise forms.ValidationError(
                    "You can only select an asset currently assigned to you."
                )
        return asset


class TicketCommentForm(forms.ModelForm):
    class Meta:
        model = TicketComment
        fields = ["comment"]

        widgets = {
            "comment": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Write your comment...",
            }),
        }
