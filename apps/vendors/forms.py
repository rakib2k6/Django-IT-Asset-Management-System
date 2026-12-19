import os
from decimal import Decimal

from django import forms
from django.db.models import Count, F, Q
from django.forms import BaseInlineFormSet, inlineformset_factory

from apps.assets.models import Asset, AssetCategory

from .models import Purchase, PurchaseItem, Vendor

ALLOWED_INVOICE_EXTENSIONS = (".pdf", ".png", ".jpg", ".jpeg")
MAX_INVOICE_FILE_BYTES = 5 * 1024 * 1024  # 5 MB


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
    """Bootstrap 5 ModelForm for supplier invoice header, charges, status, and attachment."""

    acknowledge_total_mismatch = forms.BooleanField(
        required=False,
        label="Confirm invoice total difference",
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )

    class Meta:
        model = Purchase
        fields = [
            "vendor",
            "invoice_number",
            "purchase_date",
            "status",
            "discount_amount",
            "tax_amount",
            "additional_charges",
            "supplier_invoice_total",
            "invoice_file",
            "notes",
        ]
        labels = {
            "vendor": "Vendor / Supplier",
            "invoice_number": "Supplier Invoice Number",
            "purchase_date": "Purchase Date",
            "status": "Purchase Status",
            "discount_amount": "Discount",
            "tax_amount": "Tax / VAT",
            "additional_charges": "Additional Charges",
            "supplier_invoice_total": "Supplier Invoice Total (Optional Check)",
            "invoice_file": "Invoice Attachment (Optional)",
            "notes": "Notes",
        }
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
            "status": forms.Select(attrs={"class": "form-select"}),
            "discount_amount": forms.NumberInput(attrs={
                "class": "form-control purchase-charge-input",
                "step": "0.01",
                "min": "0",
                "placeholder": "0.00",
            }),
            "tax_amount": forms.NumberInput(attrs={
                "class": "form-control purchase-charge-input",
                "step": "0.01",
                "min": "0",
                "placeholder": "0.00",
            }),
            "additional_charges": forms.NumberInput(attrs={
                "class": "form-control purchase-charge-input",
                "step": "0.01",
                "min": "0",
                "placeholder": "0.00",
            }),
            "supplier_invoice_total": forms.NumberInput(attrs={
                "class": "form-control",
                "step": "0.01",
                "min": "0",
                "placeholder": "Enter printed invoice total to verify (optional)",
            }),
            "invoice_file": forms.ClearableFileInput(attrs={
                "class": "form-control",
                "accept": ".pdf,.png,.jpg,.jpeg",
            }),
            "notes": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 2,
                "placeholder": "Purchase notes, warranty terms, or delivery remarks (optional)",
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        supplier_q = Q(is_active=True, vendor_type__in=Vendor.SUPPLIER_TYPES)
        if self.instance and self.instance.pk:
            self.fields["vendor"].queryset = Vendor.objects.filter(
                supplier_q | Q(pk=self.instance.vendor_id)
            ).order_by("name")
            if self.instance.has_registered_assets:
                self.fields["status"].choices = [
                    (Purchase.STATUS_RECEIVED, "Received"),
                ]
            else:
                self.fields["status"].choices = [
                    (Purchase.STATUS_DRAFT, "Draft"),
                    (Purchase.STATUS_RECEIVED, "Received"),
                ]
        else:
            self.fields["vendor"].queryset = Vendor.objects.filter(
                supplier_q
            ).order_by("name")
            self.fields["status"].choices = [
                (Purchase.STATUS_DRAFT, "Draft"),
                (Purchase.STATUS_RECEIVED, "Received"),
            ]
            self.initial.setdefault("status", Purchase.STATUS_RECEIVED)

        for charge_field in ("discount_amount", "tax_amount", "additional_charges"):
            self.fields[charge_field].required = False

        self.fields["invoice_file"].help_text = "Allowed: PDF, PNG, JPG (max 5 MB)."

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

    def clean_status(self):
        status = self.cleaned_data.get("status")
        allowed = {Purchase.STATUS_DRAFT, Purchase.STATUS_RECEIVED}
        if status not in allowed:
            raise forms.ValidationError("Invalid status selection. Use the Cancel action to cancel a purchase.")
        if (
            self.instance
            and self.instance.pk
            and self.instance.has_registered_assets
            and status != Purchase.STATUS_RECEIVED
        ):
            raise forms.ValidationError(
                "Cannot change status to Draft because assets are already registered from this purchase."
            )
        return status

    def _clean_non_negative_decimal(self, field_name, label):
        value = self.cleaned_data.get(field_name)
        if value is None:
            return Decimal("0.00")
        if value < 0:
            raise forms.ValidationError(f"{label} cannot be negative.")
        return value.quantize(Decimal("0.01"))

    def clean_discount_amount(self):
        return self._clean_non_negative_decimal("discount_amount", "Discount")

    def clean_tax_amount(self):
        return self._clean_non_negative_decimal("tax_amount", "Tax / VAT")

    def clean_additional_charges(self):
        return self._clean_non_negative_decimal("additional_charges", "Additional charges")

    def clean_supplier_invoice_total(self):
        val = self.cleaned_data.get("supplier_invoice_total")
        if val is not None:
            if val < 0:
                raise forms.ValidationError("Supplier invoice total cannot be negative.")
            return val.quantize(Decimal("0.01"))
        return None

    def clean_invoice_file(self):
        doc = self.cleaned_data.get("invoice_file")
        if not doc or not hasattr(doc, "size"):
            return doc
        ext = os.path.splitext(doc.name)[1].lower()
        if ext not in ALLOWED_INVOICE_EXTENSIONS:
            raise forms.ValidationError("Invalid file type. Allowed formats: PDF, PNG, JPG.")
        if doc.size > MAX_INVOICE_FILE_BYTES:
            raise forms.ValidationError("Invoice attachment cannot exceed 5 MB.")
        return doc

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


class PurchaseItemForm(forms.ModelForm):
    """Form representing one purchased product/model line item."""

    class Meta:
        model = PurchaseItem
        fields = [
            "category",
            "product_name",
            "brand",
            "model_number",
            "supplier_product_code",
            "quantity",
            "unit_price",
        ]
        widgets = {
            "category": forms.Select(attrs={"class": "form-select form-select-sm"}),
            "product_name": forms.TextInput(attrs={
                "class": "form-control form-control-sm",
                "placeholder": "e.g. Dell Latitude 5450",
            }),
            "brand": forms.TextInput(attrs={
                "class": "form-control form-control-sm",
                "placeholder": "Brand",
            }),
            "model_number": forms.TextInput(attrs={
                "class": "form-control form-control-sm",
                "placeholder": "Model",
            }),
            "supplier_product_code": forms.TextInput(attrs={
                "class": "form-control form-control-sm",
                "placeholder": "SKU / Code",
            }),
            "quantity": forms.NumberInput(attrs={
                "class": "form-control form-control-sm item-quantity text-end",
                "min": "1",
                "step": "1",
            }),
            "unit_price": forms.NumberInput(attrs={
                "class": "form-control form-control-sm item-unit-price text-end",
                "min": "0",
                "step": "0.01",
                "placeholder": "0.00",
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        category_q = Q(is_active=True)
        if self.instance and self.instance.pk and self.instance.category_id:
            category_q |= Q(pk=self.instance.category_id)
        self.fields["category"].queryset = AssetCategory.objects.filter(category_q).order_by("name")
        self.fields["category"].required = False
        self.fields["category"].empty_label = "— Optional —"

    def clean_product_name(self):
        name = (self.cleaned_data.get("product_name") or "").strip()
        if not name:
            raise forms.ValidationError("Product / item name is required.")
        return name

    def clean_quantity(self):
        qty = self.cleaned_data.get("quantity")
        if qty is None or qty < 1:
            raise forms.ValidationError("Quantity must be at least 1.")
        if self.instance and self.instance.pk:
            linked_count = self.instance.assets.count()
            if qty < linked_count:
                raise forms.ValidationError(
                    f"Cannot set quantity below {linked_count} already registered asset(s)."
                )
        return qty

    def clean_unit_price(self):
        price = self.cleaned_data.get("unit_price")
        if price is None or price < 0:
            raise forms.ValidationError("Unit price cannot be negative.")
        return price.quantize(Decimal("0.01"))


class BasePurchaseItemFormSet(BaseInlineFormSet):
    """Enforces at least one active item and protects items with registered assets."""

    def clean(self):
        super().clean()
        if any(self.errors):
            return

        active_items = 0
        for form in self.forms:
            if not getattr(form, "cleaned_data", None):
                continue
            is_deleted = form.cleaned_data.get("DELETE", False)
            if is_deleted:
                if form.instance and form.instance.pk and form.instance.assets.exists():
                    raise forms.ValidationError(
                        f"Cannot remove '{form.instance.product_name}' because assets are already registered from it."
                    )
                continue
            if form.cleaned_data.get("product_name"):
                active_items += 1

        if active_items < 1:
            raise forms.ValidationError("At least one valid purchase item row is required.")

    def get_subtotal(self):
        subtotal = Decimal("0.00")
        for form in self.forms:
            if not getattr(form, "cleaned_data", None) or form.cleaned_data.get("DELETE"):
                continue
            qty = form.cleaned_data.get("quantity")
            price = form.cleaned_data.get("unit_price")
            if qty is not None and price is not None:
                subtotal += Decimal(qty) * price
        return subtotal.quantize(Decimal("0.01"))


PurchaseItemFormSet = inlineformset_factory(
    Purchase,
    PurchaseItem,
    form=PurchaseItemForm,
    formset=BasePurchaseItemFormSet,
    extra=1,
    can_delete=True,
)

PurchaseItemEditFormSet = inlineformset_factory(
    Purchase,
    PurchaseItem,
    form=PurchaseItemForm,
    formset=BasePurchaseItemFormSet,
    extra=0,
    can_delete=True,
)


def validate_purchase_totals(purchase_form, item_formset):
    """Recalculate invoice subtotal & grand total and enforce mismatch acknowledgement."""
    if not purchase_form.is_valid() or not item_formset.is_valid():
        return None, None, False

    subtotal = item_formset.get_subtotal()
    discount = purchase_form.cleaned_data.get("discount_amount") or Decimal("0.00")
    tax = purchase_form.cleaned_data.get("tax_amount") or Decimal("0.00")
    additional = purchase_form.cleaned_data.get("additional_charges") or Decimal("0.00")
    grand_total = Purchase.compute_grand_total(subtotal, discount, tax, additional)

    if grand_total < 0:
        purchase_form.add_error(
            "discount_amount",
            "Discount cannot exceed subtotal plus tax and additional charges.",
        )
        return subtotal, grand_total, False

    supplier_total = purchase_form.cleaned_data.get("supplier_invoice_total")
    acknowledged = bool(purchase_form.cleaned_data.get("acknowledge_total_mismatch"))
    mismatch_warning = False
    if supplier_total is not None and supplier_total.quantize(Decimal("0.01")) != grand_total:
        mismatch_warning = True
        if not acknowledged:
            purchase_form.add_error(
                "supplier_invoice_total",
                f"Supplier invoice total ({supplier_total:.2f}) differs from calculated grand total ({grand_total:.2f}). "
                "Adjust the line items/charges or tick 'Confirm invoice total difference'.",
            )
            return subtotal, grand_total, True

    return subtotal, grand_total, mismatch_warning


class PurchaseItemAssetRegistrationRowForm(forms.Form):
    """Row form for registering an individual Asset directly from an eligible PurchaseItem."""

    include = forms.BooleanField(
        required=False,
        initial=True,
        label="Register",
        widget=forms.CheckboxInput(attrs={"class": "form-check-input register-row-toggle"}),
    )
    category = forms.ModelChoiceField(
        queryset=AssetCategory.objects.none(),
        required=False,
        widget=forms.Select(attrs={"class": "form-select form-select-sm row-category-select"}),
    )
    name = forms.CharField(
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control form-control-sm", "placeholder": "Asset Name"}),
    )
    brand = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control form-control-sm", "placeholder": "Brand"}),
    )
    model_number = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control form-control-sm", "placeholder": "Model"}),
    )
    serial_number = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control form-control-sm row-serial-input", "placeholder": "Serial Number"}),
    )
    nsn = forms.BooleanField(
        required=False,
        label="NSN",
        widget=forms.CheckboxInput(attrs={"class": "form-check-input row-nsn-toggle", "role": "switch"}),
    )
    asset_tag = forms.CharField(
        max_length=50,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control form-control-sm row-asset-tag-input", "placeholder": "e.g. LAP-001"}),
    )
    purchase_price = forms.DecimalField(
        max_digits=12,
        decimal_places=2,
        required=False,
        min_value=Decimal("0.00"),
        widget=forms.NumberInput(attrs={"class": "form-control form-control-sm text-end", "step": "0.01", "min": "0"}),
    )
    status = forms.ChoiceField(
        choices=[choice for choice in Asset.STATUS_CHOICES if choice[0] != "assigned"],
        initial="available",
        widget=forms.Select(attrs={"class": "form-select form-select-sm"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = AssetCategory.objects.filter(is_active=True).order_by("name")

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get("include"):
            return cleaned

        if not cleaned.get("category"):
            self.add_error("category", "Select an active category.")

        name = (cleaned.get("name") or "").strip()
        if not name:
            self.add_error("name", "Asset name is required.")
        cleaned["name"] = name

        tag = (cleaned.get("asset_tag") or "").strip()
        if not tag:
            self.add_error("asset_tag", "Asset tag is required.")
        elif Asset.objects.filter(asset_tag__iexact=tag).exists():
            self.add_error("asset_tag", f"Asset tag '{tag}' already exists.")
        cleaned["asset_tag"] = tag

        if cleaned.get("nsn"):
            cleaned["serial_number"] = None
        else:
            serial = (cleaned.get("serial_number") or "").strip() or None
            if serial and Asset.objects.filter(serial_number__iexact=serial).exists():
                self.add_error("serial_number", f"Serial number '{serial}' already exists.")
            cleaned["serial_number"] = serial

        cleaned["brand"] = (cleaned.get("brand") or "").strip() or None
        cleaned["model_number"] = (cleaned.get("model_number") or "").strip() or None
        return cleaned


class BaseAssetRegistrationFormSet(forms.BaseFormSet):
    """Validates cross-row uniqueness and remaining purchase item quantity capacity."""

    def __init__(self, *args, max_remaining=0, **kwargs):
        self.max_remaining = max_remaining
        super().__init__(*args, **kwargs)

    def clean(self):
        if any(self.errors):
            return

        selected_count = 0
        seen_tags = set()
        seen_serials = set()

        for form in self.forms:
            if not getattr(form, "cleaned_data", None) or not form.cleaned_data.get("include"):
                continue
            selected_count += 1

            tag = form.cleaned_data.get("asset_tag")
            if tag:
                key = tag.lower()
                if key in seen_tags:
                    form.add_error("asset_tag", f"Duplicate asset tag '{tag}' in this registration batch.")
                seen_tags.add(key)

            serial = form.cleaned_data.get("serial_number")
            if serial:
                skey = serial.lower()
                if skey in seen_serials:
                    form.add_error("serial_number", f"Duplicate serial number '{serial}' in this batch.")
                seen_serials.add(skey)

        if selected_count < 1:
            raise forms.ValidationError("Select at least one asset row to register.")

        if selected_count > self.max_remaining:
            raise forms.ValidationError(
                f"Cannot register {selected_count} assets. Only {self.max_remaining} unit(s) remain unlinked on this item."
            )
