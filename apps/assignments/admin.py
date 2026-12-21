from django.contrib import admin, messages
from django.core.exceptions import ValidationError

from .models import Assignment
from .services import sync_asset_status_after_admin_save


@admin.register(Assignment)
class AssignmentAdmin(admin.ModelAdmin):

    list_display = (
        "assignment_number",
        "employee",
        "asset",
        "assigned_date",
        "expected_return_date",
        "assign_condition",
        "return_date",
        "return_condition",
    )

    list_filter = (
        "assign_condition",
        "return_condition",
        "assigned_date",
        "return_date",
    )

    search_fields = (
        "assignment_number",
        "employee__employee_id",
        "employee__first_name",
        "asset__asset_tag",
        "asset__name",
    )

    readonly_fields = (
        "assignment_number",
        "assigned_by",
        "returned_by",
        "created_at",
        "updated_at",
    )

    ordering = ("-assigned_date", "-created_at")

    def save_model(self, request, obj, form, change):
        old_asset_id = form.initial.get("asset") if change else None
        if not change and not obj.assigned_by_id:
            obj.assigned_by = request.user
        if obj.return_date and not obj.returned_by_id:
            obj.returned_by = request.user
        if obj.return_date and not obj.return_condition:
            obj.return_condition = Assignment.CONDITION_GOOD
        if not obj.return_date and form.initial.get("return_date"):
            obj.return_date = form.initial.get("return_date")
        super().save_model(request, obj, form, change)
        sync_asset_status_after_admin_save(obj, old_asset_id=old_asset_id)

    def has_delete_permission(self, request, obj=None):
        if obj is not None and obj.return_date is not None:
            return False
        return super().has_delete_permission(request, obj)

    def delete_model(self, request, obj):
        from .services import delete_assignment_atomic

        try:
            delete_assignment_atomic(obj.pk, user=request.user, request=request)
        except ValidationError as exc:
            self.message_user(request, exc.messages[0], level=messages.ERROR)

    def delete_queryset(self, request, queryset):
        from .services import delete_assignment_atomic

        skipped = 0
        for obj in queryset:
            try:
                delete_assignment_atomic(obj.pk, user=request.user, request=request)
            except ValidationError:
                skipped += 1
        if skipped:
            self.message_user(
                request,
                f"Skipped {skipped} returned assignment record(s): returned history cannot be deleted.",
                level=messages.ERROR,
            )