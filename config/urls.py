from django.contrib import admin
from django.urls import path, include

from . import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", views.health_check, name="health_check"),

    # Dashboard
    path("", views.dashboard, name="dashboard"),

    # Authentication
    path("accounts/", include("apps.accounts.urls")),

    # Management Modules
    path("employees/", include("apps.employees.urls")),
    path("assets/", include("apps.assets.urls")),
    path("assignments/", include("apps.assignments.urls")),
    path("reports/", include("apps.reports.urls")),
    path("maintenance/", include("apps.maintenance.urls")),
    path("vendors/", include("apps.vendors.urls")),
    path("activity-logs/", include("apps.activity_logs.urls")),
    path("helpdesk/", include("apps.helpdesk.urls")),
    path("warranty-repairs/", include("apps.warranty_repairs.urls")),
]
