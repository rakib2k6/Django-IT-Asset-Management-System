from django.core.exceptions import ValidationError
from django.db import models


class AssetCategory(models.Model):

    name = models.CharField(
        max_length=100,
        unique=True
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

    def clean(self):
        cleaned_name = (self.name or "").strip()
        if not cleaned_name:
            raise ValidationError({"name": "Category name is required."})
        self.name = cleaned_name

        duplicate_qs = AssetCategory.objects.filter(name__iexact=cleaned_name)
        if self.pk:
            duplicate_qs = duplicate_qs.exclude(pk=self.pk)
        if duplicate_qs.exists():
            raise ValidationError(
                {"name": "An asset category with this name already exists."}
            )

    def __str__(self):
        return self.name

class Asset(models.Model):

    STATUS_CHOICES = [
        ("available", "Available"),
        ("assigned", "Assigned"),
        ("maintenance", "Maintenance"),
        ("retired", "Retired"),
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

    @property
    def vendor(self):
        return self.purchase.vendor if self.purchase_id else None

    def __str__(self):
        return f"{self.asset_tag} - {self.name}"