from django.contrib import admin
from .models import Employee


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):

    list_display = (
        "employee_id",
        "first_name",
        "last_name",
        "email",
        "department",
        "status",
    )

    list_filter = ("department", "status")

    search_fields = (
        "employee_id",
        "first_name",
        "last_name",
        "email",
    )

    ordering = ("employee_id",)