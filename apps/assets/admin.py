from django.contrib import admin

from apps.activity_logs.models import AuditLog
from apps.activity_logs.services import (
    capture_model_snapshot,
    compute_field_changes,
    log_activity,
)

from .models import Asset, AssetCategory

CATEGORY_AUDIT_FIELDS = ("name", "tag_prefix", "description", "is_active")


@admin.register(AssetCategory)
class AssetCategoryAdmin(admin.ModelAdmin):

    list_display = ("name", "tag_prefix", "is_active", "created_at", "updated_at")

    list_filter = ("is_active",)

    search_fields = ("name", "tag_prefix")

    def save_model(self, request, obj, form, change):
        before = (
            capture_model_snapshot(
                AssetCategory.objects.get(pk=obj.pk), CATEGORY_AUDIT_FIELDS
            )
            if change and obj.pk
            else {}
        )
        super().save_model(request, obj, form, change)
        if change:
            changes = compute_field_changes(before, obj, CATEGORY_AUDIT_FIELDS)
            log_activity(
                user=request.user,
                action=AuditLog.ACTION_UPDATE,
                module="Category",
                instance=obj,
                description=f"Updated asset category '{obj.name}'.",
                changes=changes,
                request=request,
            )
        else:
            log_activity(
                user=request.user,
                action=AuditLog.ACTION_CREATE,
                module="Category",
                instance=obj,
                description=f"Created asset category '{obj.name}'.",
                changes={
                    f: {"old": None, "new": v}
                    for f, v in capture_model_snapshot(obj, CATEGORY_AUDIT_FIELDS).items()
                    if v not in (None, "")
                },
                request=request,
            )

    def delete_model(self, request, obj):
        obj_pk = obj.pk
        obj_repr = str(obj)
        super().delete_model(request, obj)
        log_activity(
            user=request.user,
            action=AuditLog.ACTION_DELETE,
            module="Category",
            instance=obj,
            object_id=obj_pk,
            object_repr=obj_repr,
            description=f"Deleted asset category '{obj_repr}'.",
            request=request,
        )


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