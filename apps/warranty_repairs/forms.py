import os

from django import forms
from django.db.models import Q
from django.utils import timezone

from apps.assets.models import Asset
from apps.employees.models import Employee
from apps.helpdesk.models import SupportTicket
from apps.vendors.models import Vendor

from .models import AssetWarranty, RepairRequest, WarrantyClaim, get_repair_technicians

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
            "repair_request",
            "claim_date",
            "vendor",
            "claim_status",
            "claim_amount",
            "description",
            "resolution_notes",
        ]
        widgets = {
            "warranty": forms.Select(attrs={"class": "form-select"}),
            "repair_request": forms.Select(attrs={"class": "form-select"}),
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

    def __init__(self, *args, asset_id=None, **kwargs):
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

        resolved_asset_id = asset_id
        if not resolved_asset_id:
            raw_warranty = self.data.get("warranty") if self.is_bound else self.initial.get("warranty")
            if raw_warranty and str(raw_warranty).isdigit():
                w_obj = AssetWarranty.objects.filter(pk=int(raw_warranty)).only("asset_id").first()
                if w_obj:
                    resolved_asset_id = w_obj.asset_id

        repair_qs = RepairRequest.objects.select_related("asset").order_by(
            "-reported_date", "-created_at"
        )
        if resolved_asset_id:
            repair_qs = repair_qs.filter(asset_id=resolved_asset_id)
        self.fields["repair_request"].queryset = repair_qs
        self.fields["repair_request"].required = False
        self.fields["repair_request"].empty_label = "— Optional Repair Request —"

    def clean(self):
        cleaned = super().clean()
        warranty = cleaned.get("warranty")
        repair_request = cleaned.get("repair_request")
        if warranty and repair_request and repair_request.asset_id != warranty.asset_id:
            self.add_error(
                "repair_request",
                "Selected repair request belongs to a different asset than the warranty.",
            )
        return cleaned


class WarrantyClaimUpdateForm(forms.ModelForm):
    """Bootstrap 5 form for updating an open WarrantyClaim and its status."""

    class Meta:
        model = WarrantyClaim
        fields = [
            "repair_request",
            "claim_date",
            "vendor",
            "claim_status",
            "claim_amount",
            "description",
            "resolution_notes",
            "resolved_date",
        ]
        widgets = {
            "repair_request": forms.Select(attrs={"class": "form-select"}),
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
        repair_qs = RepairRequest.objects.select_related("asset").order_by(
            "-reported_date", "-created_at"
        )
        if self.instance and self.instance.pk and self.instance.warranty_id:
            repair_qs = repair_qs.filter(asset_id=self.instance.warranty.asset_id)
        self.fields["repair_request"].queryset = repair_qs
        self.fields["repair_request"].required = False
        self.fields["repair_request"].empty_label = "— Optional Repair Request —"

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


class RepairRequestForm(forms.ModelForm):
    """Bootstrap 5 form for creating and updating internal/external RepairRequest records."""

    class Meta:
        model = RepairRequest
        fields = [
            "asset",
            "repair_type",
            "repair_shop",
            "priority",
            "assigned_technician",
            "warranty",
            "employee",
            "ticket",
            "status",
            "reported_date",
            "started_date",
            "sent_date",
            "expected_return_date",
            "actual_return_date",
            "estimated_cost",
            "actual_cost",
            "problem_description",
            "diagnosis",
            "work_performed",
            "parts_used",
            "resolution_notes",
            "ready_for_use",
        ]
        widgets = {
            "asset": forms.Select(attrs={"class": "form-select"}),
            "repair_type": forms.Select(attrs={"class": "form-select"}),
            "repair_shop": forms.Select(attrs={"class": "form-select"}),
            "priority": forms.Select(attrs={"class": "form-select"}),
            "assigned_technician": forms.Select(attrs={"class": "form-select"}),
            "warranty": forms.Select(attrs={"class": "form-select"}),
            "employee": forms.Select(attrs={"class": "form-select"}),
            "ticket": forms.Select(attrs={"class": "form-select"}),
            "status": forms.Select(attrs={"class": "form-select"}),
            "reported_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "started_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "sent_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "expected_return_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "actual_return_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "estimated_cost": forms.NumberInput(attrs={
                "class": "form-control",
                "step": "0.01",
                "min": "0",
                "placeholder": "0.00 (optional)",
            }),
            "actual_cost": forms.NumberInput(attrs={
                "class": "form-control",
                "step": "0.01",
                "min": "0",
                "placeholder": "0.00 (optional)",
            }),
            "problem_description": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Describe hardware defect or reported fault...",
            }),
            "diagnosis": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 2,
                "placeholder": "Technical diagnosis findings (optional)",
            }),
            "work_performed": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 2,
                "placeholder": "Actions taken during repair (optional)",
            }),
            "parts_used": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 2,
                "placeholder": "Replaced components or parts used (optional)",
            }),
            "resolution_notes": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Final testing and resolution notes (optional)",
            }),
            "ready_for_use": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }
        labels = {
            "ready_for_use": "Confirmed tested and ready for use",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        is_edit = bool(self.instance and self.instance.pk)

        if is_edit:
            self.fields["asset"].queryset = Asset.objects.filter(pk=self.instance.asset_id)
            self.fields["asset"].disabled = True
            self.fields["warranty"].queryset = (
                AssetWarranty.objects.filter(asset_id=self.instance.asset_id)
                .select_related("asset", "warranty_provider")
                .order_by("-end_date", "-created_at")
            )
        else:
            self.fields["asset"].queryset = Asset.objects.select_related("category").order_by("asset_tag")
            self.fields["warranty"].queryset = (
                AssetWarranty.objects.select_related("asset", "warranty_provider")
                .order_by("asset__asset_tag", "-end_date")
            )

        self.fields["warranty"].required = False
        self.fields["warranty"].empty_label = "— No Linked Warranty —"
        self.fields["priority"].required = False
        if not is_edit:
            self.initial.setdefault("priority", RepairRequest.PRIORITY_MEDIUM)

        shop_q = Q(is_active=True, vendor_type__in=Vendor.REPAIR_SHOP_TYPES)
        if is_edit and self.instance.repair_shop_id:
            shop_q |= Q(pk=self.instance.repair_shop_id)
        self.fields["repair_shop"].queryset = Vendor.objects.filter(shop_q).order_by("name")
        self.fields["repair_shop"].required = False
        self.fields["repair_shop"].empty_label = "— Required only for External repair —"

        tech_qs = get_repair_technicians()
        if is_edit and self.instance.assigned_technician_id:
            tech_ids = list(tech_qs.values_list("pk", flat=True))
            if self.instance.assigned_technician_id not in tech_ids:
                tech_ids.append(self.instance.assigned_technician_id)
            tech_qs = tech_qs.model.objects.filter(pk__in=tech_ids).order_by("username")
        self.fields["assigned_technician"].queryset = tech_qs
        self.fields["assigned_technician"].required = False
        self.fields["assigned_technician"].empty_label = "— Optional Internal Technician —"

        self.fields["employee"].queryset = Employee.objects.order_by("employee_id")
        self.fields["employee"].required = False
        self.fields["employee"].empty_label = "— Optional Affected Employee —"

        self.fields["ticket"].queryset = SupportTicket.objects.select_related(
            "employee", "asset"
        ).order_by("-created_at")
        self.fields["ticket"].required = False
        self.fields["ticket"].empty_label = "— Optional Helpdesk Ticket —"

        if is_edit:
            allowed = RepairRequest.ALLOWED_TRANSITIONS.get(
                self.instance.status, {self.instance.status}
            )
            if self.instance.repair_type == RepairRequest.TYPE_INTERNAL:
                allowed = allowed - {
                    RepairRequest.STATUS_SENT_TO_SHOP,
                    RepairRequest.STATUS_RETURNED_FROM_SHOP,
                }
            self.fields["status"].choices = [
                (val, label)
                for val, label in RepairRequest.STATUS_CHOICES
                if val in allowed
            ]
        else:
            self.fields["status"].choices = [
                (val, label)
                for val, label in RepairRequest.STATUS_CHOICES
                if val in (
                    RepairRequest.STATUS_REQUESTED,
                    RepairRequest.STATUS_DIAGNOSING,
                )
            ]

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get("priority"):
            cleaned["priority"] = RepairRequest.PRIORITY_MEDIUM
        asset = cleaned.get("asset") or (self.instance.asset if self.instance and self.instance.pk else None)
        repair_type = cleaned.get("repair_type")
        repair_shop = cleaned.get("repair_shop")
        warranty = cleaned.get("warranty")
        status = cleaned.get("status")
        ready_for_use = cleaned.get("ready_for_use")

        if asset and warranty and warranty.asset_id != asset.pk:
            self.add_error(
                "warranty",
                "Selected warranty belongs to a different asset.",
            )

        if repair_type == RepairRequest.TYPE_INTERNAL:
            cleaned["repair_shop"] = None
            if status in (
                RepairRequest.STATUS_SENT_TO_SHOP,
                RepairRequest.STATUS_RETURNED_FROM_SHOP,
            ):
                self.add_error(
                    "status",
                    "Sent to / Returned from Repair Shop statuses apply only to External repairs.",
                )
        elif repair_type == RepairRequest.TYPE_EXTERNAL:
            if not repair_shop:
                self.add_error(
                    "repair_shop",
                    "Please select an active Repair Shop for external repair.",
                )
            else:
                is_unchanged = bool(
                    self.instance and self.instance.pk and repair_shop.pk == self.instance.repair_shop_id
                )
                if not repair_shop.is_repair_shop:
                    self.add_error(
                        "repair_shop",
                        "Selected vendor is a Supplier only. Choose a Repair Shop.",
                    )
                elif not repair_shop.is_active and not is_unchanged:
                    self.add_error(
                        "repair_shop",
                        "Selected Repair Shop is inactive.",
                    )

        if status == RepairRequest.STATUS_COMPLETED and not ready_for_use:
            self.add_error(
                "ready_for_use",
                "Confirm the asset is ready for use before completing this repair.",
            )

        return cleaned


