
from django import forms

from apps.vendors.models import Purchase

from .models import Asset, AssetCategory


class AssetCategoryForm(forms.ModelForm):

    class Meta:
        model = AssetCategory
        fields = [
            "name",
            "description",
        ]

        widgets = {
            "name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Category Name",
            }),

            "description": forms.Textarea(attrs={
                "class": "form-control",
                "placeholder": "Enter Category Description",
                "rows": 3,
            }),
        }

class AssetForm(forms.ModelForm):

    class Meta:
        model = Asset

        fields = [
            "asset_tag",
            "name",
            "category",
            "purchase",
            "brand",
            "model_number",
            "serial_number",
            "purchase_price",
            "status",
            "description",
        ]

        widgets = {
            "asset_tag": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Asset Tag",
            }),

            "name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Asset Name",
            }),

            "category": forms.Select(attrs={
                "class": "form-control",
            }),

            "purchase": forms.Select(attrs={
                "class": "form-select",
            }),

            "brand": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Brand",
            }),

            "model_number": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Model Number",
            }),

            "serial_number": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Serial Number",
            }),

            "purchase_price": forms.NumberInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Purchase Price",
                "step": "0.01",
                "min": "0",
            }),

            "status": forms.Select(attrs={
                "class": "form-control",
            }),

            "description": forms.Textarea(attrs={
                "class": "form-control",
                "placeholder": "Enter Asset Description",
                "rows": 3,
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["purchase"].required = False
        self.fields["purchase"].empty_label = "— No Purchase / Legacy Asset —"
        self.fields["purchase"].queryset = Purchase.objects.select_related("vendor").order_by(
            "-purchase_date", "invoice_number"
        )

    def clean_serial_number(self):
        # Convert blank input to NULL so multiple assets without a serial number do not collide on MySQL UNIQUE.
        serial = (self.cleaned_data.get("serial_number") or "").strip()
        return serial or None

    def clean_purchase_price(self):
        price = self.cleaned_data.get("purchase_price")
        if price is not None and price < 0:
            raise forms.ValidationError("Purchase price cannot be negative.")
        return price

