from django.contrib import admin
from .models import Assignment


@admin.register(Assignment)
class AssignmentAdmin(admin.ModelAdmin):

    list_display = (
        "employee",
        "asset",
        "assigned_date",
        "return_date",
    )

    list_filter = ("assigned_date", "return_date")

    search_fields = (
        "employee__employee_id",
        "employee__first_name",
        "asset__asset_tag",
        "asset__name",
    )

    ordering = ("-assigned_date",)