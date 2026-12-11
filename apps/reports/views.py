from django.contrib.auth.decorators import login_required, permission_required
from django.shortcuts import render

from .services import get_permitted_summary_data


@login_required
@permission_required("reports.view_reports", raise_exception=True)
def report_dashboard(request):
    context = get_permitted_summary_data(request.user)
    return render(request, "reports/report_dashboard.html", context)
