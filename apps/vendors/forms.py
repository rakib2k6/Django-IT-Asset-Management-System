from django import forms

from .models import Vendor


def _parse_bool_status(value):
    return str(value).lower() in ("true", "1", "yes")


class VendorForm(forms.ModelForm):
    """Bootstrap 5 ModelForm for creating and updating Vendor records."""

    is_active = forms.TypedChoiceField(
        label="Supplier Status",
        choices=[
            ("True", "Active"),
            ("False", "Inactive"),
        ],
        coerce=_parse_bool_status,
        initial="True",
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    class Meta:
        model = Vendor
        fields = [
            "name",
            "vendor_code",
            "contact_person",
            "email",
            "phone",
            "alternate_phone",
            "website",
            "city",
            "address",
            "notes",
            "is_active",
        ]
        widgets = {
            "name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter supplier / company name",
            }),
            "vendor_code": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "e.g. VND-001 (optional)",
            }),
            "contact_person": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Primary contact name (optional)",
            }),
            "email": forms.EmailInput(attrs={
                "class": "form-control",
                "placeholder": "supplier@example.com (optional)",
            }),
            "phone": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Primary phone number (optional)",
            }),
            "alternate_phone": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Alternate phone (optional)",
            }),
            "website": forms.URLInput(attrs={
                "class": "form-control",
                "placeholder": "https://example.com (optional)",
            }),
            "city": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "City / location (optional)",
            }),
            "address": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 2,
                "placeholder": "Office address (optional)",
            }),
            "notes": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 2,
                "placeholder": "Additional vendor notes (optional)",
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.initial["is_active"] = "True" if self.instance.is_active else "False"

    def clean_name(self):
        name = (self.cleaned_data.get("name") or "").strip()
        if not name:
            raise forms.ValidationError("Supplier name is required.")
        return name

    def clean_vendor_code(self):
        code = (self.cleaned_data.get("vendor_code") or "").strip()
        if not code:
            return None
        qs = Vendor.objects.filter(vendor_code__iexact=code)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("A supplier with this vendor code already exists.")
        return code
