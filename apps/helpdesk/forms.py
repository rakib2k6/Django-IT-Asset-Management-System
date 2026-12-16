
from django import forms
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

    def __init__(self, *args, can_select_employee=False, **kwargs):
        super().__init__(*args, **kwargs)
        if can_select_employee:
            self.fields["employee"].queryset = Employee.objects.filter(
                status="active"
            ).order_by("employee_id")
            self.fields["employee"].empty_label = "Select affected employee"
        else:
            self.fields.pop("employee", None)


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
