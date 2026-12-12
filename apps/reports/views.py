from django.contrib.auth.decorators import login_required, permission_required
from django.http import Http404
from django.shortcuts import render

from apps.activity_logs.models import AuditLog
from apps.activity_logs.services import log_activity

from .exports import build_export_response
from .services import (
    build_filter_querystring,
    get_asset_report_data,
    get_assignment_report_data,
    get_employee_report_data,
    get_permitted_summary_data,
    paginate_queryset,
)


@login_required
@permission_required("reports.view_reports", raise_exception=True)
def report_dashboard(request):
    context = get_permitted_summary_data(request.user)
    return render(request, "reports/report_dashboard.html", context)


@login_required
@permission_required("reports.view_reports", raise_exception=True)
def summary_report(request):
    context = get_permitted_summary_data(request.user)
    return render(request, "reports/summary_report.html", context)


@login_required
@permission_required(["reports.view_reports", "employees.view_employee"], raise_exception=True)
def employee_report(request):
    report_data = get_employee_report_data(request.GET)
    page_obj = paginate_queryset(request, report_data["queryset"], per_page=15)
    filter_querystring = build_filter_querystring(request.GET)

    context = {
        **report_data,
        "page_obj": page_obj,
        "employees": page_obj.object_list,
        "filter_querystring": filter_querystring,
    }
    return render(request, "reports/employee_report.html", context)


@login_required
@permission_required(["reports.view_reports", "assets.view_asset"], raise_exception=True)
def asset_report(request):
    report_data = get_asset_report_data(request.GET)
    page_obj = paginate_queryset(request, report_data["queryset"], per_page=15)
    filter_querystring = build_filter_querystring(request.GET)

    context = {
        **report_data,
        "page_obj": page_obj,
        "assets": page_obj.object_list,
        "filter_querystring": filter_querystring,
    }
    return render(request, "reports/asset_report.html", context)


@login_required
@permission_required(["reports.view_reports", "assignments.view_assignment"], raise_exception=True)
def assignment_report(request):
    report_data = get_assignment_report_data(request.GET)
    page_obj = paginate_queryset(request, report_data["queryset"], per_page=15)
    filter_querystring = build_filter_querystring(request.GET)

    context = {
        **report_data,
        "page_obj": page_obj,
        "assignments": page_obj.object_list,
        "filter_querystring": filter_querystring,
    }
    return render(request, "reports/assignment_report.html", context)


def _validate_export_format(export_format):
    if export_format not in {"csv", "excel", "pdf"}:
        raise Http404("Unsupported export format.")


@login_required
@permission_required(["reports.view_reports", "employees.view_employee"], raise_exception=True)
def employee_report_export(request, export_format):
    _validate_export_format(export_format)
    report_data = get_employee_report_data(request.GET)
    headers = [
        "Employee ID",
        "First Name",
        "Last Name",
        "Email",
        "Phone",
        "Department",
        "Status",
        "Created At",
    ]
    rows = [
        [
            emp.employee_id,
            emp.first_name,
            emp.last_name,
            emp.email,
            emp.phone or "",
            emp.department,
            emp.get_status_display(),
            emp.created_at,
        ]
        for emp in report_data["queryset"]
    ]
    log_activity(
        user=request.user,
        action=AuditLog.ACTION_EXPORT,
        module="Report",
        object_repr=f"ITAMS Employee Report ({export_format.upper()})",
        description=f"Exported Employee Report as {export_format.upper()} ({len(rows)} rows).",
        changes={
            "format": {"old": None, "new": export_format.upper()},
            "rows": {"old": None, "new": len(rows)},
        },
        request=request,
    )
    return build_export_response(
        export_format=export_format,
        title="ITAMS Employee Report",
        filename_prefix="itams_employee_report",
        headers=headers,
        rows=rows,
        filter_summary=report_data["filter_summary"],
        sheet_name="Employee Report",
        pdf_col_widths=[12, 13, 13, 22, 13, 13, 9, 11],
    )


@login_required
@permission_required(["reports.view_reports", "assets.view_asset"], raise_exception=True)
def asset_report_export(request, export_format):
    _validate_export_format(export_format)
    report_data = get_asset_report_data(request.GET)
    headers = [
        "Asset Tag",
        "Asset Name",
        "Category",
        "Brand",
        "Model Number",
        "Serial Number",
        "Purchase Price",
        "Status",
        "Created At",
    ]
    rows = [
        [
            asset.asset_tag,
            asset.name,
            asset.category.name,
            asset.brand or "",
            asset.model_number or "",
            asset.serial_number or "",
            asset.purchase_price,
            asset.get_status_display(),
            asset.created_at,
        ]
        for asset in report_data["queryset"]
    ]
    log_activity(
        user=request.user,
        action=AuditLog.ACTION_EXPORT,
        module="Report",
        object_repr=f"ITAMS Asset Inventory Report ({export_format.upper()})",
        description=f"Exported Asset Inventory Report as {export_format.upper()} ({len(rows)} rows).",
        changes={
            "format": {"old": None, "new": export_format.upper()},
            "rows": {"old": None, "new": len(rows)},
        },
        request=request,
    )
    return build_export_response(
        export_format=export_format,
        title="ITAMS Asset Inventory Report",
        filename_prefix="itams_asset_report",
        headers=headers,
        rows=rows,
        filter_summary=report_data["filter_summary"],
        sheet_name="Asset Report",
        pdf_col_widths=[11, 16, 11, 10, 12, 13, 11, 10, 10],
    )


@login_required
@permission_required(["reports.view_reports", "assignments.view_assignment"], raise_exception=True)
def assignment_report_export(request, export_format):
    _validate_export_format(export_format)
    report_data = get_assignment_report_data(request.GET)
    headers = [
        "Employee ID",
        "Employee Name",
        "Asset Tag",
        "Asset Name",
        "Assigned Date",
        "Return Date",
        "Status",
        "Notes",
    ]
    rows = [
        [
            item.employee.employee_id,
            f"{item.employee.first_name} {item.employee.last_name}",
            item.asset.asset_tag,
            item.asset.name,
            item.assigned_date,
            item.return_date,
            "Returned" if item.return_date else "Active",
            item.notes or "",
        ]
        for item in report_data["queryset"]
    ]
    log_activity(
        user=request.user,
        action=AuditLog.ACTION_EXPORT,
        module="Report",
        object_repr=f"ITAMS Assignment Report ({export_format.upper()})",
        description=f"Exported Assignment Report as {export_format.upper()} ({len(rows)} rows).",
        changes={
            "format": {"old": None, "new": export_format.upper()},
            "rows": {"old": None, "new": len(rows)},
        },
        request=request,
    )
    return build_export_response(
        export_format=export_format,
        title="ITAMS Assignment Report",
        filename_prefix="itams_assignment_report",
        headers=headers,
        rows=rows,
        filter_summary=report_data["filter_summary"],
        sheet_name="Assignment Report",
        pdf_col_widths=[11, 16, 11, 16, 11, 11, 9, 20],
    )
