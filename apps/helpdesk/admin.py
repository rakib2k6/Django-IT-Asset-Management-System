
from django.contrib import admin
from .models import SupportTicket, TicketComment


class TicketCommentInline(admin.TabularInline):
    model = TicketComment
    extra = 0
    readonly_fields = ("author", "created_at")


@admin.register(SupportTicket)
class SupportTicketAdmin(admin.ModelAdmin):
    list_display = (
        "ticket_id",
        "title",
        "employee",
        "category",
        "priority",
        "assigned_to",
        "status",
        "created_at",
    )

    list_filter = ("status", "priority", "category", "created_at")

    search_fields = (
        "ticket_id",
        "title",
        "employee__employee_id",
        "employee__first_name",
        "employee__last_name",
    )

    readonly_fields = ("ticket_id", "created_at", "updated_at")

    list_select_related = ("employee", "assigned_to", "asset")

    inlines = [TicketCommentInline]


@admin.register(TicketComment)
class TicketCommentAdmin(admin.ModelAdmin):
    list_display = ("ticket", "author", "created_at")
    search_fields = ("ticket__ticket_id", "comment", "author__username")
    readonly_fields = ("created_at",)

