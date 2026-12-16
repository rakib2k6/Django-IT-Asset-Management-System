from django.urls import path

from . import views

app_name = "reports"

urlpatterns = [
    path("", views.report_dashboard, name="dashboard"),
    path("summary/", views.summary_report, name="summary"),
    path("employees/", views.employee_report, name="employee_report"),
    path("helpdesk/", views.helpdesk_report, name="helpdesk_report"),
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
    path("vendors/", views.vendor_report, name="vendor_report"),
    path(
        "vendors/export/csv/",
        views.vendor_report_export,
        {"export_format": "csv"},
        name="vendor_export_csv",
    ),
    path(
        "vendors/export/excel/",
        views.vendor_report_export,
        {"export_format": "excel"},
        name="vendor_export_excel",
    ),
    path(
        "vendors/export/pdf/",
        views.vendor_report_export,
        {"export_format": "pdf"},
        name="vendor_export_pdf",
    ),
    path("purchases/", views.purchase_report, name="purchase_report"),
    path(
        "purchases/export/csv/",
        views.purchase_report_export,
        {"export_format": "csv"},
        name="purchase_export_csv",
    ),
    path(
        "purchases/export/excel/",
        views.purchase_report_export,
        {"export_format": "excel"},
        name="purchase_export_excel",
    ),
    path(
        "purchases/export/pdf/",
        views.purchase_report_export,
        {"export_format": "pdf"},
        name="purchase_export_pdf",
    ),
    path("warranties/", views.warranty_report, name="warranty_report"),
    path(
        "warranties/export/csv/",
        views.warranty_report_export,
        {"export_format": "csv"},
        name="warranty_export_csv",
    ),
    path(
        "warranties/export/excel/",
        views.warranty_report_export,
        {"export_format": "excel"},
        name="warranty_export_excel",
    ),
    path(
        "warranties/export/pdf/",
        views.warranty_report_export,
        {"export_format": "pdf"},
        name="warranty_export_pdf",
    ),
    path("warranty-claims/", views.warranty_claim_report, name="warranty_claim_report"),
    path(
        "warranty-claims/export/csv/",
        views.warranty_claim_report_export,
        {"export_format": "csv"},
        name="warranty_claim_export_csv",
    ),
    path(
        "warranty-claims/export/excel/",
        views.warranty_claim_report_export,
        {"export_format": "excel"},
        name="warranty_claim_export_excel",
    ),
    path(
        "warranty-claims/export/pdf/",
        views.warranty_claim_report_export,
        {"export_format": "pdf"},
        name="warranty_claim_export_pdf",
    ),
    path("repairs/", views.repair_report, name="repair_report"),
    path(
        "repairs/export/csv/",
        views.repair_report_export,
        {"export_format": "csv"},
        name="repair_export_csv",
    ),
    path(
        "repairs/export/excel/",
        views.repair_report_export,
        {"export_format": "excel"},
        name="repair_export_excel",
    ),
    path(
        "repairs/export/pdf/",
        views.repair_report_export,
        {"export_format": "pdf"},
        name="repair_export_pdf",
    ),
]
