import re

from django.core.exceptions import ValidationError
from django.db import models


DEFAULT_CATEGORY_PREFIX_MAP = {
    "laptop": "LAP",
    "desktop": "DES",
    "monitor": "MON",
    "printer": "PRN",
    "networking": "NET",
    "phone": "PHN",
    "projector": "PRO",
}


def build_default_tag_prefix(name, exclude_pk=None, taken_prefixes=None):
    """Derive a clean, unique uppercase alphanumeric tag prefix from a category name."""
    cleaned_name = (name or "").strip()
    lowered = cleaned_name.lower()

    if taken_prefixes is None:
        qs = AssetCategory.objects.exclude(tag_prefix="")
        if exclude_pk:
            qs = qs.exclude(pk=exclude_pk)
        taken = {p.upper() for p in qs.values_list("tag_prefix", flat=True) if p}
    else:
        taken = {p.upper() for p in taken_prefixes if p}

    candidates = []
    if lowered in DEFAULT_CATEGORY_PREFIX_MAP:
        candidates.append(DEFAULT_CATEGORY_PREFIX_MAP[lowered])

    words = re.findall(r"[A-Za-z0-9]+", cleaned_name.upper())
    joined = "".join(words)
    if len(words) >= 2:
        # e.g. "Networking Equipment" -> NEQ / NWE alongside NET
        candidates.append((words[0][0] + words[1][:2])[:15])
        candidates.append(("".join(w[0] for w in words[:3]))[:15])
    if joined:
        candidates.append(joined[:3])
        if len(joined) >= 4:
            candidates.append(joined[:4])

    for cand in candidates:
        if cand and cand not in taken:
            return cand

    base = (candidates[0] if candidates else "CAT")[:12]
    idx = 2
    while f"{base}{idx}" in taken:
        idx += 1
    return f"{base}{idx}"


class AssetCategory(models.Model):

    name = models.CharField(
        max_length=100,
        unique=True
    )

    tag_prefix = models.CharField(
        max_length=15,
        unique=True,
    )

    description = models.TextField(
        blank=True,
        null=True
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Asset Category"
        verbose_name_plural = "Asset Categories"

    @staticmethod
    def normalize_prefix(value):
        return re.sub(r"\s+", "", (value or "").strip()).upper()

    def clean(self):
        errors = {}
        cleaned_name = (self.name or "").strip()
        if not cleaned_name:
            errors["name"] = "Category name is required."
        else:
            self.name = cleaned_name
            duplicate_qs = AssetCategory.objects.filter(name__iexact=cleaned_name)
            if self.pk:
                duplicate_qs = duplicate_qs.exclude(pk=self.pk)
            if duplicate_qs.exists():
                errors["name"] = "An asset category with this name already exists."

        normalized_prefix = self.normalize_prefix(self.tag_prefix)
        if not normalized_prefix:
            errors["tag_prefix"] = "Tag prefix is required."
        elif not re.fullmatch(r"[A-Z0-9]{1,15}", normalized_prefix):
            errors["tag_prefix"] = (
                "Tag prefix may contain only uppercase letters and numbers (1-15 characters)."
            )
        else:
            self.tag_prefix = normalized_prefix
            prefix_dup_qs = AssetCategory.objects.filter(tag_prefix__iexact=normalized_prefix)
            if self.pk:
                prefix_dup_qs = prefix_dup_qs.exclude(pk=self.pk)
            if prefix_dup_qs.exists():
                errors["tag_prefix"] = "This tag prefix is already in use by another category."

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if not (self.tag_prefix or "").strip():
            self.tag_prefix = build_default_tag_prefix(self.name, exclude_pk=self.pk)
        else:
            self.tag_prefix = self.normalize_prefix(self.tag_prefix)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Asset(models.Model):

    STATUS_AVAILABLE = "available"
    STATUS_ASSIGNED = "assigned"
    STATUS_MAINTENANCE = "maintenance"
    STATUS_RETIRED = "retired"

    STATUS_CHOICES = [
        (STATUS_AVAILABLE, "Available"),
        (STATUS_ASSIGNED, "Assigned"),
        (STATUS_MAINTENANCE, "Maintenance"),
        (STATUS_RETIRED, "Retired"),
    ]

    asset_tag = models.CharField(
        max_length=50,
        unique=True
    )

    name = models.CharField(max_length=150)

    category = models.ForeignKey(
        AssetCategory,
        on_delete=models.PROTECT,
        related_name="assets"
    )

    brand = models.CharField(
        max_length=100,
        blank=True,
        null=True
    )

    model_number = models.CharField(
        max_length=100,
        blank=True,
        null=True
    )

    serial_number = models.CharField(
        max_length=100,
        unique=True,
        blank=True,
        null=True
    )

    has_serial_number = models.BooleanField(
        default=True,
        db_index=True,
    )

    purchase_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        blank=True,
        null=True
    )

    purchase = models.ForeignKey(
        "vendors.Purchase",
        on_delete=models.PROTECT,
        related_name="assets",
        blank=True,
        null=True,
    )

    purchase_item = models.ForeignKey(
        "vendors.PurchaseItem",
        on_delete=models.PROTECT,
        related_name="assets",
        blank=True,
        null=True,
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="available"
    )

    description = models.TextField(
        blank=True,
        null=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["asset_tag"]

    def clean(self):
        errors = {}
        cleaned_tag = (self.asset_tag or "").strip()
        if not cleaned_tag:
            errors["asset_tag"] = "Asset tag is required."
        else:
            self.asset_tag = cleaned_tag
            tag_dup_qs = Asset.objects.filter(asset_tag__iexact=cleaned_tag)
            if self.pk:
                tag_dup_qs = tag_dup_qs.exclude(pk=self.pk)
            if tag_dup_qs.exists():
                errors["asset_tag"] = "An asset with this asset tag already exists."

        if not self.has_serial_number:
            self.serial_number = None
        else:
            cleaned_serial = (self.serial_number or "").strip()
            self.serial_number = cleaned_serial or None

        if self.purchase_item_id:
            if self.purchase_item.purchase.status == "cancelled":
                errors["purchase_item"] = "Cannot link an asset to a cancelled purchase."
            elif self.purchase_id and self.purchase_id != self.purchase_item.purchase_id:
                errors["purchase_item"] = (
                    "Selected purchase item does not belong to the selected purchase invoice."
                )
            else:
                self.purchase = self.purchase_item.purchase
                existing_linked = (
                    Asset.objects.filter(purchase_item_id=self.purchase_item_id)
                    .exclude(pk=self.pk)
                    .count()
                )
                if existing_linked >= self.purchase_item.quantity:
                    errors["purchase_item"] = (
                        f"Purchase item '{self.purchase_item.product_name}' already has all "
                        f"{self.purchase_item.quantity} purchased unit(s) registered."
                    )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.purchase_item_id:
            self.purchase_id = self.purchase_item.purchase_id
        super().save(*args, **kwargs)

    @property
    def is_nsn(self):
        return not self.has_serial_number

    @property
    def vendor(self):
        return self.purchase.vendor if self.purchase_id else None

    def __str__(self):
        return f"{self.asset_tag} - {self.name}"