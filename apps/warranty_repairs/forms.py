import os

from django import forms
from django.db.models import Q

from apps.assets.models import Asset
from apps.vendors.models import Vendor

from .models import AssetWarranty

ALLOWED_WARRANTY_DOC_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".doc", ".docx"}
MAX_WARRANTY_DOC_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB


class AssetWarrantyForm(forms.ModelForm):
    """Bootstrap 5 form for creating and updating AssetWarranty records."""

    class Meta:
        model = AssetWarranty
        fields = [
            "asset",
            "warranty_provider",
            "warranty_number",
            "warranty_type",
            "start_date",
            "end_date",
            "status",
            "coverage_details",
            "document",
            "notes",
        ]
        widgets = {
            "asset": forms.Select(attrs={"class": "form-select"}),
            "warranty_provider": forms.Select(attrs={"class": "form-select"}),
            "warranty_number": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "e.g. WRN-2026-001 (optional)",
            }),
            "warranty_type": forms.Select(attrs={"class": "form-select"}),
            "start_date": forms.DateInput(attrs={
                "class": "form-control",
                "type": "date",
            }),
            "end_date": forms.DateInput(attrs={
                "class": "form-control",
                "type": "date",
            }),
            "status": forms.Select(attrs={"class": "form-select"}),
            "coverage_details": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Parts, labor, on-site support, or exclusions...",
            }),
            "document": forms.ClearableFileInput(attrs={
                "class": "form-control",
                "accept": ".pdf,.png,.jpg,.jpeg,.doc,.docx",
            }),
            "notes": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 2,
                "placeholder": "Additional warranty notes (optional)",
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["asset"].queryset = Asset.objects.select_related("category").order_by("asset_tag")
        if self.instance and self.instance.pk and self.instance.warranty_provider_id:
            self.fields["warranty_provider"].queryset = Vendor.objects.filter(
                Q(is_active=True) | Q(pk=self.instance.warranty_provider_id)
            ).order_by("name")
        else:
            self.fields["warranty_provider"].queryset = Vendor.objects.filter(
                is_active=True
            ).order_by("name")
        self.fields["warranty_provider"].required = False
        self.fields["warranty_provider"].empty_label = "— Select Warranty Provider (Optional) —"
        self.fields["document"].help_text = "Allowed: PDF, PNG, JPG, DOC, DOCX (max 5 MB)."

    def clean_document(self):
        doc = self.cleaned_data.get("document")
        if not doc or not hasattr(doc, "size"):
            return doc
        ext = os.path.splitext(doc.name)[1].lower()
        if ext not in ALLOWED_WARRANTY_DOC_EXTENSIONS:
            raise forms.ValidationError(
                "Unsupported file format. Upload PDF, PNG, JPG, DOC, or DOCX."
            )
        if doc.size > MAX_WARRANTY_DOC_SIZE_BYTES:
            raise forms.ValidationError("Warranty document size cannot exceed 5 MB.")
        return doc
