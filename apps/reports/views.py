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
    get_helpdesk_report_data,
    get_permitted_summary_data,
    get_purchase_report_data,
    get_repair_report_data,
    get_vendor_report_data,
    get_warranty_claim_report_data,
    get_warranty_report_data,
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
        "Supplier",
        "Invoice Number",
        "Created At",
    ]
    rows = [
        [
            asset.asset_tag,
            asset.name,
            asset.category.name,
            asset.brand or "",
            asset.model_number or "",
            asset.serial_number or ("NSN" if not asset.has_serial_number else ""),
            asset.purchase_price,
            asset.get_status_display(),
            asset.purchase.vendor.name if asset.purchase else "",
            asset.purchase.invoice_number if asset.purchase else "",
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
        pdf_col_widths=[9, 13, 9, 8, 9, 10, 9, 8, 12, 10, 9],
    )


@login_required
@permission_required(["reports.view_reports", "assignments.view_assignment"], raise_exception=True)
def assignment_report_export(request, export_format):
    _validate_export_format(export_format)
    report_data = get_assignment_report_data(request.GET)
    headers = [
        "Assignment #",
        "Employee ID",
        "Employee Name",
        "Asset Tag",
        "Asset Name",
        "Assigned Date",
        "Expected Return",
        "Return Date",
        "Assign Condition",
        "Return Condition",
        "Status",
        "Notes",
    ]
    rows = [
        [
            item.assignment_number or "",
            item.employee.employee_id,
            f"{item.employee.first_name} {item.employee.last_name}",
            item.asset.asset_tag,
            item.asset.name,
            item.assigned_date,
            item.expected_return_date,
            item.return_date,
            item.get_assign_condition_display(),
            item.get_return_condition_display() if item.return_condition else "",
            "Returned" if item.return_date else ("Overdue" if item.is_overdue else "Active"),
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
        pdf_col_widths=[10, 9, 13, 9, 12, 9, 9, 9, 8, 10, 7, 13],
    )


@login_required
@permission_required(["reports.view_reports", "vendors.view_vendor"], raise_exception=True)
def vendor_report(request):
    report_data = get_vendor_report_data(request.GET)
    page_obj = paginate_queryset(request, report_data["queryset"], per_page=15)
    filter_querystring = build_filter_querystring(request.GET)

    context = {
        **report_data,
        "page_obj": page_obj,
        "vendors": page_obj.object_list,
        "filter_querystring": filter_querystring,
    }
    return render(request, "reports/vendor_report.html", context)


@login_required
@permission_required(["reports.view_reports", "vendors.view_vendor"], raise_exception=True)
def vendor_report_export(request, export_format):
    _validate_export_format(export_format)
    report_data = get_vendor_report_data(request.GET)
    headers = [
        "Supplier Name",
        "Vendor Code",
        "Contact Person",
        "Email",
        "Phone",
        "City",
        "Status",
        "Purchases",
        "Assets",
        "Recorded Spend",
    ]
    rows = [
        [
            v.name,
            v.vendor_code or "",
            v.contact_person or "",
            v.email or "",
            v.phone or "",
            v.city or "",
            "Active" if v.is_active else "Inactive",
            v.purchase_count,
            v.asset_count,
            v.total_spend,
        ]
        for v in report_data["queryset"]
    ]
    log_activity(
        user=request.user,
        action=AuditLog.ACTION_EXPORT,
        module="Report",
        object_repr=f"ITAMS Vendor Directory Report ({export_format.upper()})",
        description=f"Exported Vendor Directory Report as {export_format.upper()} ({len(rows)} rows).",
        changes={
            "format": {"old": None, "new": export_format.upper()},
            "rows": {"old": None, "new": len(rows)},
        },
        request=request,
    )
    return build_export_response(
        export_format=export_format,
        title="ITAMS Vendor Directory Report",
        filename_prefix="itams_vendor_report",
        headers=headers,
        rows=rows,
        filter_summary=report_data["filter_summary"],
        sheet_name="Vendor Report",
        pdf_col_widths=[18, 11, 14, 18, 12, 11, 9, 9, 8, 12],
    )


@login_required
@permission_required(["reports.view_reports", "vendors.view_purchase"], raise_exception=True)
def purchase_report(request):
    report_data = get_purchase_report_data(request.GET)
    page_obj = paginate_queryset(request, report_data["queryset"], per_page=15)
    filter_querystring = build_filter_querystring(request.GET)

    context = {
        **report_data,
        "page_obj": page_obj,
        "purchases": page_obj.object_list,
        "filter_querystring": filter_querystring,
    }
    return render(request, "reports/purchase_report.html", context)


@login_required
@permission_required(["reports.view_reports", "vendors.view_purchase"], raise_exception=True)
def purchase_report_export(request, export_format):
    _validate_export_format(export_format)
    report_data = get_purchase_report_data(request.GET)
    headers = [
        "Purchase Ref",
        "Invoice Number",
        "Supplier",
        "Purchase Date",
        "Status",
        "Items",
        "Linked Assets",
        "Grand Total",
        "Recorded By",
        "Notes",
    ]
    rows = [
        [
            p.purchase_reference or "",
            p.invoice_number,
            p.vendor.name,
            p.purchase_date,
            p.get_status_display(),
            p.item_count,
            p.asset_count,
            p.total_amount,
            p.recorded_by.username if p.recorded_by else "",
            p.notes or "",
        ]
        for p in report_data["queryset"]
    ]
    log_activity(
        user=request.user,
        action=AuditLog.ACTION_EXPORT,
        module="Report",
        object_repr=f"ITAMS Supplier Purchase Report ({export_format.upper()})",
        description=f"Exported Supplier Purchase Report as {export_format.upper()} ({len(rows)} rows).",
        changes={
            "format": {"old": None, "new": export_format.upper()},
            "rows": {"old": None, "new": len(rows)},
        },
        request=request,
    )
    return build_export_response(
        export_format=export_format,
        title="ITAMS Supplier Purchase Report",
        filename_prefix="itams_purchase_report",
        headers=headers,
        rows=rows,
        filter_summary=report_data["filter_summary"],
        sheet_name="Purchase Report",
        pdf_col_widths=[13, 14, 17, 10, 9, 7, 8, 11, 10, 14],
    )
@login_required
@permission_required(
    ["reports.view_reports", "helpdesk.view_supportticket"],
    raise_exception=True,
)
def helpdesk_report(request):
    report_data = get_helpdesk_report_data(request.GET)

    page_obj = paginate_queryset(
        request,
        report_data["queryset"],
        per_page=15,
    )

    filter_querystring = build_filter_querystring(request.GET)

    context = {
        **report_data,
        "page_obj": page_obj,
        "tickets": page_obj.object_list,
        "filter_querystring": filter_querystring,
    }

    return render(
        request,
        "reports/helpdesk_report.html",
        context,
    )


@login_required
@permission_required(
    ["reports.view_reports", "helpdesk.view_supportticket"],
    raise_exception=True,
)
def helpdesk_report_export(request, export_format):
    _validate_export_format(export_format)
    report_data = get_helpdesk_report_data(request.GET)
    headers = [
        "Ticket ID",
        "Title",
        "Employee ID",
        "Employee Name",
        "Category",
        "Priority",
        "Technician",
        "Status",
        "Created At",
    ]
    rows = [
        [
            ticket.ticket_id,
            ticket.title,
            ticket.employee.employee_id,
            f"{ticket.employee.first_name} {ticket.employee.last_name}".strip(),
            ticket.get_category_display(),
            ticket.get_priority_display(),
            (
                ticket.assigned_to.get_full_name() or ticket.assigned_to.username
                if ticket.assigned_to
                else "Unassigned"
            ),
            ticket.get_status_display(),
            ticket.created_at,
        ]
        for ticket in report_data["queryset"]
    ]
    log_activity(
        user=request.user,
        action=AuditLog.ACTION_EXPORT,
        module="Report",
        object_repr=f"ITAMS Helpdesk Support Report ({export_format.upper()})",
        description=f"Exported Helpdesk Support Report as {export_format.upper()} ({len(rows)} rows).",
        changes={
            "format": {"old": None, "new": export_format.upper()},
            "rows": {"old": None, "new": len(rows)},
        },
        request=request,
    )
    return build_export_response(
        export_format=export_format,
        title="ITAMS Helpdesk Support Report",
        filename_prefix="itams_helpdesk_report",
        headers=headers,
        rows=rows,
        filter_summary=report_data["filter_summary"],
        sheet_name="Helpdesk Report",
        pdf_col_widths=[12, 22, 11, 14, 11, 9, 13, 10, 11],
    )


@login_required
@permission_required(
    ["reports.view_reports", "warranty_repairs.view_assetwarranty"],
    raise_exception=True,
)
def warranty_report(request):
    report_data = get_warranty_report_data(request.GET)
    page_obj = paginate_queryset(request, report_data["queryset"], per_page=15)
    filter_querystring = build_filter_querystring(request.GET)

    return render(
        request,
        "reports/warranty_report.html",
        {
            **report_data,
            "page_obj": page_obj,
            "warranties": page_obj.object_list,
            "filter_querystring": filter_querystring,
        },
    )


@login_required
@permission_required(
    ["reports.view_reports", "warranty_repairs.view_assetwarranty"],
    raise_exception=True,
)
def warranty_report_export(request, export_format):
    _validate_export_format(export_format)
    report_data = get_warranty_report_data(request.GET)
    headers = [
        "Asset Tag",
        "Asset Name",
        "Warranty Number",
        "Type",
        "Provider",
        "Start Date",
        "End Date",
        "Days Remaining",
        "Effective Status",
    ]
    rows = [
        [
            w.asset.asset_tag,
            w.asset.name,
            w.warranty_number or "",
            w.get_warranty_type_display(),
            w.warranty_provider.name if w.warranty_provider else "",
            w.start_date,
            w.end_date,
            w.days_remaining if w.days_remaining is not None else "",
            w.effective_status.title(),
        ]
        for w in report_data["queryset"]
    ]
    log_activity(
        user=request.user,
        action=AuditLog.ACTION_EXPORT,
        module="Report",
        object_repr=f"ITAMS Warranty Report ({export_format.upper()})",
        description=f"Exported Warranty Overview & Expiry Report as {export_format.upper()} ({len(rows)} rows).",
        changes={
            "format": {"old": None, "new": export_format.upper()},
            "rows": {"old": None, "new": len(rows)},
        },
        request=request,
    )
    return build_export_response(
        export_format=export_format,
        title="ITAMS Asset Warranty Overview & Expiry Report",
        filename_prefix="itams_warranty_report",
        headers=headers,
        rows=rows,
        filter_summary=report_data["filter_summary"],
        sheet_name="Warranty Report",
        pdf_col_widths=[12, 18, 13, 12, 16, 11, 11, 10, 11],
    )


@login_required
@permission_required(
    ["reports.view_reports", "warranty_repairs.view_warrantyclaim"],
    raise_exception=True,
)
def warranty_claim_report(request):
    report_data = get_warranty_claim_report_data(request.GET)
    page_obj = paginate_queryset(request, report_data["queryset"], per_page=15)
    filter_querystring = build_filter_querystring(request.GET)

    return render(
        request,
        "reports/warranty_claim_report.html",
        {
            **report_data,
            "page_obj": page_obj,
            "claims": page_obj.object_list,
            "filter_querystring": filter_querystring,
        },
    )


@login_required
@permission_required(
    ["reports.view_reports", "warranty_repairs.view_warrantyclaim"],
    raise_exception=True,
)
def warranty_claim_report_export(request, export_format):
    _validate_export_format(export_format)
    report_data = get_warranty_claim_report_data(request.GET)
    headers = [
        "Claim Number",
        "Asset Tag",
        "Asset Name",
        "Warranty Ref",
        "Vendor",
        "Claim Date",
        "Claim Amount",
        "Status",
        "Resolved Date",
    ]
    rows = [
        [
            c.claim_number,
            c.warranty.asset.asset_tag,
            c.warranty.asset.name,
            c.warranty.warranty_number or c.warranty.get_warranty_type_display(),
            c.vendor.name if c.vendor else "",
            c.claim_date,
            c.claim_amount,
            c.get_claim_status_display(),
            c.resolved_date,
        ]
        for c in report_data["queryset"]
    ]
    log_activity(
        user=request.user,
        action=AuditLog.ACTION_EXPORT,
        module="Report",
        object_repr=f"ITAMS Warranty Claims Report ({export_format.upper()})",
        description=f"Exported Warranty Claims Report as {export_format.upper()} ({len(rows)} rows).",
        changes={
            "format": {"old": None, "new": export_format.upper()},
            "rows": {"old": None, "new": len(rows)},
        },
        request=request,
    )
    return build_export_response(
        export_format=export_format,
        title="ITAMS Warranty Claims Report",
        filename_prefix="itams_warranty_claim_report",
        headers=headers,
        rows=rows,
        filter_summary=report_data["filter_summary"],
        sheet_name="Warranty Claims",
        pdf_col_widths=[14, 12, 18, 13, 15, 11, 11, 12, 11],
    )


@login_required
@permission_required(
    ["reports.view_reports", "warranty_repairs.view_repairrequest"],
    raise_exception=True,
)
def repair_report(request):
    report_data = get_repair_report_data(request.GET)
    page_obj = paginate_queryset(request, report_data["queryset"], per_page=15)
    filter_querystring = build_filter_querystring(request.GET)

    return render(
        request,
        "reports/repair_report.html",
        {
            **report_data,
            "page_obj": page_obj,
            "repairs": page_obj.object_list,
            "filter_querystring": filter_querystring,
        },
    )


@login_required
@permission_required(
    ["reports.view_reports", "warranty_repairs.view_repairrequest"],
    raise_exception=True,
)
def repair_report_export(request, export_format):
    _validate_export_format(export_format)
    report_data = get_repair_report_data(request.GET)
    headers = [
        "Repair Number",
        "Asset Tag",
        "Asset Name",
        "Repair Type",
        "Repair Shop",
        "Reported Date",
        "Actual Return",
        "Downtime (Days)",
        "Estimated Cost",
        "Actual Cost",
        "Status",
    ]
    rows = [
        [
            r.repair_number,
            r.asset.asset_tag,
            r.asset.name,
            r.get_repair_type_display(),
            r.repair_shop.name if r.repair_shop else "",
            r.reported_date,
            r.actual_return_date,
            r.downtime_days if r.downtime_days is not None else 0,
            r.estimated_cost,
            r.actual_cost,
            r.get_status_display(),
        ]
        for r in report_data["queryset"]
    ]
    log_activity(
        user=request.user,
        action=AuditLog.ACTION_EXPORT,
        module="Report",
        object_repr=f"ITAMS Repair & Downtime Report ({export_format.upper()})",
        description=f"Exported Repair & Shop Performance Report as {export_format.upper()} ({len(rows)} rows).",
        changes={
            "format": {"old": None, "new": export_format.upper()},
            "rows": {"old": None, "new": len(rows)},
        },
        request=request,
    )
    return build_export_response(
        export_format=export_format,
        title="ITAMS Repair Cost, Shop Performance & Downtime Report",
        filename_prefix="itams_repair_report",
        headers=headers,
        rows=rows,
        filter_summary=report_data["filter_summary"],
        sheet_name="Repair Report",
        pdf_col_widths=[12, 10, 14, 9, 13, 10, 10, 9, 10, 10, 11],
    )