
import re

from django import forms
from django.db.models import Q

from apps.vendors.models import Purchase

from .models import Asset, AssetCategory


class AssetCategoryForm(forms.ModelForm):

    class Meta:
        model = AssetCategory
        fields = [
            "name",
            "tag_prefix",
            "description",
        ]

        widgets = {
            "name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Category Name (e.g. Projector)",
            }),

            "tag_prefix": forms.TextInput(attrs={
                "class": "form-control text-uppercase",
                "placeholder": "e.g. LAP, DES, PRO",
                "maxlength": "15",
            }),

            "description": forms.Textarea(attrs={
                "class": "form-control",
                "placeholder": "Enter Category Description",
                "rows": 3,
            }),
        }

    def clean_name(self):
        name = (self.cleaned_data.get("name") or "").strip()
        if not name:
            raise forms.ValidationError("Category name is required.")

        duplicate_qs = AssetCategory.objects.filter(name__iexact=name)
        if self.instance and self.instance.pk:
            duplicate_qs = duplicate_qs.exclude(pk=self.instance.pk)
        if duplicate_qs.exists():
            raise forms.ValidationError("An asset category with this name already exists.")

        return name

    def clean_tag_prefix(self):
        prefix = AssetCategory.normalize_prefix(self.cleaned_data.get("tag_prefix"))
        if not prefix:
            raise forms.ValidationError("Tag prefix is required.")
        if not re.fullmatch(r"[A-Z0-9]{1,15}", prefix):
            raise forms.ValidationError(
                "Tag prefix may contain only uppercase letters and numbers (1-15 characters)."
            )

        duplicate_qs = AssetCategory.objects.filter(tag_prefix__iexact=prefix)
        if self.instance and self.instance.pk:
            duplicate_qs = duplicate_qs.exclude(pk=self.instance.pk)
        if duplicate_qs.exists():
            raise forms.ValidationError("This tag prefix is already in use by another category.")

        return prefix


class AssetForm(forms.ModelForm):

    nsn = forms.BooleanField(
        required=False,
        label="NSN",
        help_text="Enable if this asset has No Serial Number.",
        widget=forms.CheckboxInput(attrs={
            "class": "form-check-input",
            "role": "switch",
        }),
    )

    class Meta:
        model = Asset

        fields = [
            "category",
            "name",
            "brand",
            "model_number",
            "serial_number",
            "asset_tag",
            "purchase",
            "purchase_price",
            "status",
            "description",
        ]

        widgets = {
            "category": forms.Select(attrs={
                "class": "form-select",
            }),

            "name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Asset Name",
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

            "asset_tag": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Asset Tag or click Generate",
            }),

            "purchase": forms.Select(attrs={
                "class": "form-select",
            }),

            "purchase_price": forms.NumberInput(attrs={
                "class": "form-control",
                "placeholder": "Enter Purchase Price",
                "step": "0.01",
                "min": "0",
            }),

            "status": forms.Select(attrs={
                "class": "form-select",
            }),

            "description": forms.Textarea(attrs={
                "class": "form-control",
                "placeholder": "Enter Asset Description",
                "rows": 3,
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._original_status = (
            self.instance.status if (self.instance and self.instance.pk) else None
        )
        category_q = Q(is_active=True)
        if self.instance and self.instance.pk and self.instance.category_id:
            category_q |= Q(pk=self.instance.category_id)
        self.fields["category"].queryset = (
            AssetCategory.objects.filter(category_q).order_by("name")
        )
        self.fields["purchase"].required = False
        self.fields["purchase"].empty_label = "— No Purchase / Legacy Asset —"
        purchase_q = ~Q(status=Purchase.STATUS_CANCELLED)
        if self.instance and self.instance.pk and self.instance.purchase_id:
            purchase_q |= Q(pk=self.instance.purchase_id)
        self.fields["purchase"].queryset = (
            Purchase.objects.filter(purchase_q)
            .select_related("vendor")
            .order_by("-purchase_date", "invoice_number")
        )
        if self.instance and self.instance.pk:
            self.fields["nsn"].initial = not self.instance.has_serial_number
            if not self.instance.has_serial_number:
                self.fields["serial_number"].widget.attrs["disabled"] = "disabled"
        else:
            self.fields["nsn"].initial = False

    def clean_status(self):
        new_status = self.cleaned_data.get("status")
        from apps.assignments.models import Assignment
        from apps.maintenance.models import MaintenanceRecord
        from apps.warranty_repairs.models import RepairRequest

        if not self.instance or not self.instance.pk:
            if new_status == "assigned":
                raise forms.ValidationError(
                    "Assigned status is managed automatically by the Assignment workflow."
                )
            return new_status

        has_active_assignment = Assignment.objects.filter(
            asset_id=self.instance.pk,
            return_date__isnull=True,
        ).exists()

        if new_status == "assigned" and not has_active_assignment:
            raise forms.ValidationError(
                "Assigned status is managed automatically by the Assignment workflow."
            )

        if new_status != self._original_status:
            if has_active_assignment:
                raise forms.ValidationError(
                    "Cannot change asset status while an active assignment exists. Return the assignment first."
                )
            if MaintenanceRecord.objects.filter(
                asset_id=self.instance.pk,
                status__in=MaintenanceRecord.OPEN_STATUSES,
            ).exists():
                raise forms.ValidationError(
                    "Cannot change asset status while an open maintenance record exists. Complete or cancel maintenance first."
                )
            if RepairRequest.objects.filter(
                asset_id=self.instance.pk,
                status__in=RepairRequest.OPEN_STATUSES,
            ).exists():
                raise forms.ValidationError(
                    "Cannot change asset status while an open repair request exists. Complete or cancel the repair first."
                )

        return new_status

    def clean_asset_tag(self):
        tag = (self.cleaned_data.get("asset_tag") or "").strip()
        if not tag:
            raise forms.ValidationError("Asset tag is required.")

        duplicate_qs = Asset.objects.filter(asset_tag__iexact=tag)
        if self.instance and self.instance.pk:
            duplicate_qs = duplicate_qs.exclude(pk=self.instance.pk)
        if duplicate_qs.exists():
            raise forms.ValidationError("An asset with this asset tag already exists.")

        return tag

    def clean_serial_number(self):
        # Convert blank input to NULL so multiple assets without a serial number do not collide on MySQL UNIQUE.
        if self.data.get(self.add_prefix("nsn")) in ("on", "true", "True", "1"):
            return None
        serial = (self.cleaned_data.get("serial_number") or "").strip()
        return serial or None

    def clean_purchase_price(self):
        price = self.cleaned_data.get("purchase_price")
        if price is not None and price < 0:
            raise forms.ValidationError("Purchase price cannot be negative.")
        return price

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("nsn"):
            cleaned["serial_number"] = None
            self.instance.has_serial_number = False
            self.instance.serial_number = None
        else:
            self.instance.has_serial_number = True

        purchase = cleaned.get("purchase")
        if purchase and purchase.status == Purchase.STATUS_CANCELLED and not (
            self.instance and self.instance.pk and self.instance.purchase_id == purchase.pk
        ):
            self.add_error("purchase", "Cannot link an asset to a cancelled purchase.")
        elif (
            self.instance
            and self.instance.pk
            and self.instance.purchase_item_id
            and (purchase is None or purchase.pk != self.instance.purchase_item.purchase_id)
        ):
            self.instance.purchase_item = None

        return cleaned

    def save(self, commit=True):
        asset = super().save(commit=False)
        is_nsn = bool(self.cleaned_data.get("nsn"))
        asset.has_serial_number = not is_nsn
        if is_nsn:
            asset.serial_number = None
        if commit:
            asset.save()
        return asset

