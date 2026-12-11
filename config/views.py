
from django.shortcuts import render
from django.db.models import Count, Q

from apps.employees.models import Employee
from apps.assets.models import Asset
from apps.assignments.models import Assignment
from django.contrib.auth.decorators import login_required, permission_required

@login_required
@permission_required("accounts.view_dashboard", raise_exception=True)
def dashboard(request):


    # Employee Statistics
    total_employees = Employee.objects.count()

    # Asset Statistics - Single Aggregate Query
    asset_stats = Asset.objects.aggregate(
        total_assets=Count("id"),
        available_assets=Count(
            "id",
            filter=Q(status="available")
        ),
        assigned_assets=Count(
            "id",
            filter=Q(status="assigned")
        ),
        maintenance_assets=Count(
            "id",
            filter=Q(status="maintenance")
        ),
        retired_assets=Count(
            "id",
            filter=Q(status="retired")
        ),
    )
    total_assets = asset_stats["total_assets"]

    if total_assets > 0:
        available_percentage = round(
            asset_stats["available_assets"] / total_assets * 100
        )
        assigned_percentage = round(
            asset_stats["assigned_assets"] / total_assets * 100
        )
        maintenance_percentage = round(
            asset_stats["maintenance_assets"] / total_assets * 100
        )
        retired_percentage = round(
            asset_stats["retired_assets"] / total_assets * 100
        )
    else:
        available_percentage = 0
        assigned_percentage = 0
        maintenance_percentage = 0
        retired_percentage = 0

    # Assignment Statistics
    assignment_stats = Assignment.objects.aggregate(
        total_assignments=Count("id"),
        active_assignments=Count(
            "id",
            filter=Q(return_date__isnull=True)
        ),
        returned_assignments=Count(
            "id",
            filter=Q(return_date__isnull=False)
        ),
    )

    # Recent Assignments
    recent_assignments = (
        Assignment.objects
        .select_related("employee", "asset")
        .order_by("-assigned_date", "-created_at")[:5]
    )

    context = {
        "total_employees": total_employees,

        "total_assets": asset_stats["total_assets"],
        "available_assets": asset_stats["available_assets"],
        "assigned_assets": asset_stats["assigned_assets"],
        "maintenance_assets": asset_stats["maintenance_assets"],
        "retired_assets": asset_stats["retired_assets"],
        "available_percentage": available_percentage,
        "assigned_percentage": assigned_percentage,
        "maintenance_percentage": maintenance_percentage,
        "retired_percentage": retired_percentage,
        "total_assignments": assignment_stats["total_assignments"],
        "active_assignments": assignment_stats["active_assignments"],
        "returned_assignments": assignment_stats["returned_assignments"],

        "recent_assignments": recent_assignments,
    }

    return render(request, "dashboard.html", context)
