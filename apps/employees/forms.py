
from django import forms
from .models import Employee


class EmployeeForm(forms.ModelForm):

    class Meta:
        model = Employee

        fields = [
            "employee_id",
            "first_name",
            "last_name",
            "email",
            "phone",
            "department",
            "status",
        ]

        widgets = {
            "employee_id": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Employee ID",
            }),

            "first_name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter First Name",
            }),

            "last_name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Last Name",
            }),

            "email": forms.EmailInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Email Address",
            }),

            "phone": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Phone Number",
            }),

            "department": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Department",
            }),

            "status": forms.Select(attrs={
                "class": "form-control",
            }),
        }
