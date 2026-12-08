
from django.shortcuts import render

from apps.employees.models import Employee
from apps.assets.models import Asset
from apps.assignments.models import Assignment


def dashboard(request):

    total_employees = Employee.objects.count()

    total_assets = Asset.objects.count()

    available_assets = Asset.objects.filter(
        status="available"
    ).count()

    assigned_assets = Asset.objects.filter(
        status="assigned"
    ).count()

    maintenance_assets = Asset.objects.filter(
        status="maintenance"
    ).count()

    retired_assets = Asset.objects.filter(
        status="retired"
    ).count()

    recent_assignments = (
        Assignment.objects
        .select_related("employee", "asset")
        .order_by("-assigned_date", "-created_at")[:5]
    )

    context = {
        "total_employees": total_employees,
        "total_assets": total_assets,
        "available_assets": available_assets,
        "assigned_assets": assigned_assets,
        "maintenance_assets": maintenance_assets,
        "retired_assets": retired_assets,
        "recent_assignments": recent_assignments,
    }

    return render(request, "dashboard.html", context)
