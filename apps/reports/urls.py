from django.urls import path

from . import views

app_name = "reports"

urlpatterns = [
    path("", views.report_dashboard, name="dashboard"),
    path("summary/", views.summary_report, name="summary"),
    path("employees/", views.employee_report, name="employee_report"),
    path(
        "employees/export/csv/",
        views.employee_report_export,
        {"export_format": "csv"},
        name="employee_export_csv",
    ),
    path(
        "employees/export/excel/",
        views.employee_report_export,
        {"export_format": "excel"},
        name="employee_export_excel",
    ),
    path(
        "employees/export/pdf/",
        views.employee_report_export,
        {"export_format": "pdf"},
        name="employee_export_pdf",
    ),
    path("assets/", views.asset_report, name="asset_report"),
    path(
        "assets/export/csv/",
        views.asset_report_export,
        {"export_format": "csv"},
        name="asset_export_csv",
    ),
    path(
        "assets/export/excel/",
        views.asset_report_export,
        {"export_format": "excel"},
        name="asset_export_excel",
    ),
    path(
        "assets/export/pdf/",
        views.asset_report_export,
        {"export_format": "pdf"},
        name="asset_export_pdf",
    ),
    path("assignments/", views.assignment_report, name="assignment_report"),
    path(
        "assignments/export/csv/",
        views.assignment_report_export,
        {"export_format": "csv"},
        name="assignment_export_csv",
    ),
    path(
        "assignments/export/excel/",
        views.assignment_report_export,
        {"export_format": "excel"},
        name="assignment_export_excel",
    ),
    path(
        "assignments/export/pdf/",
        views.assignment_report_export,
        {"export_format": "pdf"},
        name="assignment_export_pdf",
    ),
]
