from django.contrib import admin
from .models import AssetCategory, Asset


@admin.register(AssetCategory)
class AssetCategoryAdmin(admin.ModelAdmin):

    list_display = ("name", "created_at")

    search_fields = ("name",)


@admin.register(Asset)
class AssetAdmin(admin.ModelAdmin):

    list_display = (
        "asset_tag",
        "name",
        "category",
        "brand",
        "model_number",
        "status",
    )

    list_filter = ("category", "status", "brand")

    search_fields = (
        "asset_tag",
        "name",
        "serial_number",
        "brand",
        "model_number",
    )

    ordering = ("asset_tag",)