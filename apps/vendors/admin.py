from django.contrib import admin

from .models import Purchase, PurchaseItem, Vendor


class PurchaseItemInline(admin.TabularInline):
    model = PurchaseItem
    extra = 0
    fields = (
        "category",
        "product_name",
        "brand",
        "model_number",
        "supplier_product_code",
        "quantity",
        "unit_price",
    )


@admin.register(Vendor)
class VendorAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "vendor_code",
        "vendor_type",
        "contact_person",
        "email",
        "phone",
        "city",
        "is_active",
        "created_at",
    )
    list_filter = ("vendor_type", "is_active", "city")
    search_fields = ("name", "vendor_code", "contact_person", "email", "phone")
    ordering = ("name",)


@admin.register(Purchase)
class PurchaseAdmin(admin.ModelAdmin):
    list_display = (
        "purchase_reference",
        "invoice_number",
        "vendor",
        "purchase_date",
        "status",
        "total_amount",
        "recorded_by",
        "created_at",
    )
    list_filter = ("status", "vendor", "purchase_date")
    search_fields = (
        "purchase_reference",
        "invoice_number",
        "vendor__name",
        "vendor__vendor_code",
        "notes",
    )
    readonly_fields = ("purchase_reference", "recorded_by", "created_at", "updated_at")
    inlines = [PurchaseItemInline]
    ordering = ("-purchase_date", "-created_at")

    def save_model(self, request, obj, form, change):
        if not change and not obj.recorded_by_id:
            obj.recorded_by = request.user
        super().save_model(request, obj, form, change)
