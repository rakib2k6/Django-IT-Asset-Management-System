from django.contrib import admin

from .models import AssetWarranty, RepairRequest, WarrantyClaim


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


@admin.register(WarrantyClaim)
class WarrantyClaimAdmin(admin.ModelAdmin):
    list_display = (
        "claim_number",
        "warranty",
        "repair_request",
        "vendor",
        "claim_date",
        "claim_status",
        "claim_amount",
        "resolved_date",
    )
    list_filter = ("claim_status", "claim_date")
    search_fields = (
        "claim_number",
        "warranty__asset__asset_tag",
        "warranty__warranty_number",
        "repair_request__repair_number",
        "vendor__name",
    )
    readonly_fields = ("claim_number", "created_by", "created_at", "updated_at")
    ordering = ("-claim_date", "-created_at")

    def save_model(self, request, obj, form, change):
        if not change and not obj.created_by_id:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(RepairRequest)
class RepairRequestAdmin(admin.ModelAdmin):
    list_display = (
        "repair_number",
        "asset",
        "repair_type",
        "priority",
        "assigned_technician",
        "repair_shop",
        "warranty",
        "status",
        "ready_for_use",
        "reported_date",
        "estimated_cost",
        "actual_cost",
    )
    list_filter = ("repair_type", "priority", "status", "ready_for_use", "reported_date")
    search_fields = (
        "repair_number",
        "asset__asset_tag",
        "asset__name",
        "repair_shop__name",
        "ticket__ticket_id",
        "problem_description",
    )
    readonly_fields = ("repair_number", "created_by", "created_at", "updated_at")
    ordering = ("-reported_date", "-created_at")

    def save_model(self, request, obj, form, change):
        if not change and not obj.created_by_id:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)
