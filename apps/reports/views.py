from django.contrib.auth.decorators import login_required, permission_required
from django.shortcuts import render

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
