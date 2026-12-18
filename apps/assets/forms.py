
from django import forms
from django.db.models import Q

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
                "class": "form-select",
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
        self.fields["purchase"].queryset = Purchase.objects.select_related("vendor").order_by(
            "-purchase_date", "invoice_number"
        )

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

    def clean_serial_number(self):
        # Convert blank input to NULL so multiple assets without a serial number do not collide on MySQL UNIQUE.
        serial = (self.cleaned_data.get("serial_number") or "").strip()
        return serial or None

    def clean_purchase_price(self):
        price = self.cleaned_data.get("purchase_price")
        if price is not None and price < 0:
            raise forms.ValidationError("Purchase price cannot be negative.")
        return price

