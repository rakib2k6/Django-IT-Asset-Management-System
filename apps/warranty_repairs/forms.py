import os

from django import forms
from django.db.models import Q
from django.utils import timezone

from apps.assets.models import Asset
from apps.vendors.models import Vendor

from .models import AssetWarranty, WarrantyClaim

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


class WarrantyClaimCreateForm(forms.ModelForm):
    """Bootstrap 5 form for creating a WarrantyClaim against an eligible AssetWarranty."""

    claim_status = forms.ChoiceField(
        label="Initial Status",
        choices=[
            (WarrantyClaim.STATUS_DRAFT, "Draft"),
            (WarrantyClaim.STATUS_SUBMITTED, "Submitted"),
        ],
        initial=WarrantyClaim.STATUS_SUBMITTED,
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    class Meta:
        model = WarrantyClaim
        fields = [
            "warranty",
            "claim_date",
            "vendor",
            "claim_status",
            "claim_amount",
            "description",
            "resolution_notes",
        ]
        widgets = {
            "warranty": forms.Select(attrs={"class": "form-select"}),
            "claim_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "vendor": forms.Select(attrs={"class": "form-select"}),
            "claim_amount": forms.NumberInput(attrs={
                "class": "form-control",
                "step": "0.01",
                "min": "0",
                "placeholder": "0.00 (optional)",
            }),
            "description": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Describe the covered defect or claim reason...",
            }),
            "resolution_notes": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 2,
                "placeholder": "Claim submission reference or notes (optional)",
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        today = timezone.localdate()
        self.fields["warranty"].queryset = (
            AssetWarranty.objects.filter(
                status__in=(AssetWarranty.STATUS_ACTIVE, AssetWarranty.STATUS_CLAIMED),
                end_date__gte=today,
            )
            .select_related("asset", "warranty_provider")
            .order_by("asset__asset_tag", "-end_date")
        )
        self.fields["vendor"].queryset = Vendor.objects.filter(
            is_active=True
        ).order_by("name")
        self.fields["vendor"].required = False
        self.fields["vendor"].empty_label = "— Use Warranty Provider / Optional —"


class WarrantyClaimUpdateForm(forms.ModelForm):
    """Bootstrap 5 form for updating an open WarrantyClaim and its status."""

    class Meta:
        model = WarrantyClaim
        fields = [
            "claim_date",
            "vendor",
            "claim_status",
            "claim_amount",
            "description",
            "resolution_notes",
            "resolved_date",
        ]
        widgets = {
            "claim_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "vendor": forms.Select(attrs={"class": "form-select"}),
            "claim_status": forms.Select(attrs={"class": "form-select"}),
            "claim_amount": forms.NumberInput(attrs={
                "class": "form-control",
                "step": "0.01",
                "min": "0",
            }),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "resolution_notes": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "resolved_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            allowed = WarrantyClaim.ALLOWED_TRANSITIONS.get(
                self.instance.claim_status, {self.instance.claim_status}
            )
            self.fields["claim_status"].choices = [
                (val, label)
                for val, label in WarrantyClaim.STATUS_CHOICES
                if val in allowed
            ]
            vendor_q = Q(is_active=True)
            if self.instance.vendor_id:
                vendor_q |= Q(pk=self.instance.vendor_id)
            self.fields["vendor"].queryset = Vendor.objects.filter(vendor_q).order_by("name")
        self.fields["vendor"].required = False
        self.fields["vendor"].empty_label = "— Optional —"

    def clean_claim_status(self):
        new_status = self.cleaned_data.get("claim_status")
        if self.instance and self.instance.pk:
            allowed = WarrantyClaim.ALLOWED_TRANSITIONS.get(
                self.instance.claim_status, {self.instance.claim_status}
            )
            if new_status not in allowed:
                raise forms.ValidationError(
                    f"Cannot transition claim from {self.instance.get_claim_status_display()} to {new_status}."
                )
        return new_status

