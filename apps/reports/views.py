from django.contrib.auth.decorators import login_required, permission_required
from django.shortcuts import render


@login_required
@permission_required("reports.view_reports", raise_exception=True)
def report_dashboard(request):
    return render(request, "reports/report_dashboard.html")
