from django.db import models


class Vendor(models.Model):
    """Represents an IT equipment supplier or vendor organization."""

    name = models.CharField(max_length=150)
    vendor_code = models.CharField(
        max_length=50,
        unique=True,
        blank=True,
        null=True,
    )
    contact_person = models.CharField(max_length=120, blank=True, null=True)
    email = models.EmailField(max_length=255, blank=True, null=True)
    phone = models.CharField(max_length=30, blank=True, null=True)
    alternate_phone = models.CharField(max_length=30, blank=True, null=True)
    website = models.URLField(max_length=255, blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    notes = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["is_active", "name"], name="idx_vendor_active_name"),
        ]

    def clean(self):
        if self.vendor_code is not None:
            cleaned = self.vendor_code.strip()
            self.vendor_code = cleaned or None

    def __str__(self):
        if self.vendor_code:
            return f"{self.vendor_code} - {self.name}"
        return self.name
