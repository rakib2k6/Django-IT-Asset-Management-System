from django.contrib import admin

from .models import MaintenanceRecord


@admin.register(MaintenanceRecord)
class MaintenanceRecordAdmin(admin.ModelAdmin):
    list_display = (
        "asset",
        "ticket",
        "repair_request",
        "issue_title",
        "maintenance_type",
        "priority",
        "status",
        "reported_date",
        "start_date",
        "completion_date",
        "cost",
        "created_by",
    )
    list_filter = ("status", "maintenance_type", "priority", "reported_date")
    search_fields = (
        "asset__asset_tag",
        "asset__name",
        "ticket__ticket_id",
        "repair_request__repair_number",
        "issue_title",
        "service_provider",
    )
    readonly_fields = ("created_by", "previous_asset_status", "created_at", "updated_at")
    ordering = ("-reported_date", "-created_at")

    def save_model(self, request, obj, form, change):
        if not change and not obj.created_by_id:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)
