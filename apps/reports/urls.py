from django.urls import path

from . import views

app_name = "reports"

urlpatterns = [
    path("", views.report_dashboard, name="dashboard"),
    path("summary/", views.summary_report, name="summary"),
    path("employees/", views.employee_report, name="employee_report"),
    path("assets/", views.asset_report, name="asset_report"),
    path("assignments/", views.assignment_report, name="assignment_report"),
]
