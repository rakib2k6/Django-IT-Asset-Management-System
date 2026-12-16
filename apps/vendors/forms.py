from django import forms
from django.db.models import Q

from apps.assets.models import Asset

from .models import Purchase, Vendor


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
            "vendor_type",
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
                "placeholder": "Enter vendor / company name",
            }),
            "vendor_code": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "e.g. VND-001 (optional)",
            }),
            "vendor_type": forms.Select(attrs={"class": "form-select"}),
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
        self.fields["vendor_type"].label = "Vendor Type"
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


class PurchaseForm(forms.ModelForm):
    """Bootstrap 5 ModelForm for creating/editing supplier purchases and linking assets."""

    assets = forms.ModelMultipleChoiceField(
        queryset=Asset.objects.none(),
        required=False,
        label="Linked Assets (Optional)",
        help_text="Select unpurchased assets to associate with this purchase invoice.",
        widget=forms.SelectMultiple(attrs={
            "class": "form-select",
            "size": "6",
        }),
    )

    class Meta:
        model = Purchase
        fields = [
            "vendor",
            "invoice_number",
            "purchase_date",
            "total_amount",
            "notes",
        ]
        widgets = {
            "vendor": forms.Select(attrs={"class": "form-select"}),
            "invoice_number": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "e.g. INV-2026-001",
            }),
            "purchase_date": forms.DateInput(attrs={
                "class": "form-control",
                "type": "date",
            }),
            "total_amount": forms.NumberInput(attrs={
                "class": "form-control",
                "step": "0.01",
                "min": "0",
                "placeholder": "0.00 (optional)",
            }),
            "notes": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Purchase notes or warranty details (optional)",
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        supplier_q = Q(is_active=True, vendor_type__in=Vendor.SUPPLIER_TYPES)
        if self.instance and self.instance.pk:
            self.fields["vendor"].queryset = Vendor.objects.filter(
                supplier_q | Q(pk=self.instance.vendor_id)
            ).order_by("name")
            self.fields["assets"].queryset = Asset.objects.filter(
                Q(purchase__isnull=True) | Q(purchase=self.instance)
            ).select_related("category").order_by("asset_tag")
            if not self.is_bound:
                self.initial["assets"] = list(
                    self.instance.assets.values_list("pk", flat=True)
                )
        else:
            self.fields["vendor"].queryset = Vendor.objects.filter(
                supplier_q
            ).order_by("name")
            self.fields["assets"].queryset = Asset.objects.filter(
                purchase__isnull=True
            ).select_related("category").order_by("asset_tag")

    def clean_vendor(self):
        vendor = self.cleaned_data.get("vendor")
        if vendor:
            is_unchanged = bool(
                self.instance and self.instance.pk and vendor.pk == self.instance.vendor_id
            )
            if not vendor.is_active and not is_unchanged:
                raise forms.ValidationError("Cannot record a purchase for an inactive supplier.")
            if not vendor.is_supplier and not is_unchanged:
                raise forms.ValidationError(
                    "Selected vendor is a Repair Shop only. Choose an active Supplier for purchases."
                )
        return vendor

    def clean_invoice_number(self):
        invoice = (self.cleaned_data.get("invoice_number") or "").strip()
        if not invoice:
            raise forms.ValidationError("Invoice / reference number is required.")
        return invoice

    def clean_total_amount(self):
        amount = self.cleaned_data.get("total_amount")
        if amount is not None and amount < 0:
            raise forms.ValidationError("Total amount cannot be negative.")
        return amount

    def clean(self):
        cleaned_data = super().clean()
        vendor = cleaned_data.get("vendor")
        invoice_number = cleaned_data.get("invoice_number")
        if vendor and invoice_number:
            qs = Purchase.objects.filter(
                vendor=vendor,
                invoice_number__iexact=invoice_number,
            )
            if self.instance and self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                self.add_error(
                    "invoice_number",
                    f"Invoice '{invoice_number}' already exists for supplier '{vendor.name}'.",
                )
        return cleaned_data
