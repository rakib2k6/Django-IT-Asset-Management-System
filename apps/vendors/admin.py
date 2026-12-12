from django.contrib import admin

from .models import Vendor


@admin.register(Vendor)
class VendorAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "vendor_code",
        "contact_person",
        "email",
        "phone",
        "city",
        "is_active",
        "created_at",
    )
    list_filter = ("is_active", "city")
    search_fields = ("name", "vendor_code", "contact_person", "email", "phone")
    ordering = ("name",)
