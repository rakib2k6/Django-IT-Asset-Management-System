from django.contrib import admin

from .models import AssetWarranty


@admin.register(AssetWarranty)
class AssetWarrantyAdmin(admin.ModelAdmin):
    list_display = (
        "asset",
        "warranty_number",
        "warranty_type",
        "warranty_provider",
        "start_date",
        "end_date",
        "status",
        "created_at",
    )
    list_filter = ("warranty_type", "status", "end_date")
    search_fields = (
        "asset__asset_tag",
        "asset__name",
        "warranty_number",
        "warranty_provider__name",
        "coverage_details",
    )
    readonly_fields = ("created_by", "created_at", "updated_at")
    ordering = ("-end_date", "-created_at")

    def save_model(self, request, obj, form, change):
        if not change and not obj.created_by_id:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)
