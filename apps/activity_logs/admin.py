from django.contrib import admin

from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    """Strictly read-only Django Admin representation for audit logs."""

    list_display = (
        "created_at",
        "user",
        "action",
        "module",
        "object_repr",
        "ip_address",
    )
    list_filter = ("action", "module", "created_at")
    search_fields = ("object_repr", "description", "user__username", "ip_address")
    date_hierarchy = "created_at"
    ordering = ("-created_at", "-id")
    readonly_fields = (
        "user",
        "action",
        "module",
        "content_type",
        "object_id",
        "object_repr",
        "description",
        "changes",
        "ip_address",
        "user_agent",
        "created_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
