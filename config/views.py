
import logging
from datetime import timedelta

from django.shortcuts import render
from django.db.models import Count, Q, Sum
from django.utils import timezone

from apps.employees.models import Employee
from apps.assets.models import Asset
from apps.assignments.models import Assignment
from apps.warranty_repairs.models import AssetWarranty, RepairRequest, WarrantyClaim
from django.contrib.auth.decorators import login_required, permission_required

from django.db import connection
from django.http import JsonResponse

logger = logging.getLogger(__name__)
EXPIRING_SOON_DAYS = 30


def health_check(request):
    """Lightweight liveness/readiness endpoint verifying database connectivity."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        logger.exception("Health check database connectivity probe failed.")
        return JsonResponse({"status": "error", "database": "unreachable"}, status=503)
    return JsonResponse({"status": "ok", "database": "ok"}, status=200)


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
            filter=Q(status=Asset.STATUS_AVAILABLE)
        ),
        assigned_assets=Count(
            "id",
            filter=Q(status=Asset.STATUS_ASSIGNED)
        ),
        maintenance_assets=Count(
            "id",
            filter=Q(status=Asset.STATUS_MAINTENANCE)
        ),
        retired_assets=Count(
            "id",
            filter=Q(status=Asset.STATUS_RETIRED)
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

    today = timezone.localdate()

    # Assignment Statistics
    assignment_stats = Assignment.objects.aggregate(
        total_assignments=Count("id"),
        active_assignments=Count(
            "id",
            filter=Q(return_date__isnull=True)
        ),
        overdue_assignments=Count(
            "id",
            filter=Q(
                return_date__isnull=True,
                expected_return_date__isnull=False,
                expected_return_date__lt=today,
            ),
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

    in_30_days = today + timedelta(days=EXPIRING_SOON_DAYS)
    can_view_warranties = request.user.has_perm("warranty_repairs.view_assetwarranty")
    can_view_claims = request.user.has_perm("warranty_repairs.view_warrantyclaim")
    can_view_repairs = request.user.has_perm("warranty_repairs.view_repairrequest")

    warranty_kpis = None
    if can_view_warranties:
        warranty_kpis = AssetWarranty.objects.aggregate(
            active=Count("id", filter=Q(status=AssetWarranty.STATUS_ACTIVE, end_date__gte=today)),
            expiring_30=Count(
                "id",
                filter=Q(
                    status=AssetWarranty.STATUS_ACTIVE,
                    end_date__range=(today, in_30_days),
                ),
            ),
        )

    claim_kpis = None
    if can_view_claims:
        claim_kpis = WarrantyClaim.objects.aggregate(
            pending=Count("id", filter=Q(claim_status__in=WarrantyClaim.PENDING_STATUSES)),
        )

    repair_kpis = None
    if can_view_repairs:
        repair_kpis = RepairRequest.objects.aggregate(
            open_repairs=Count("id", filter=Q(status__in=RepairRequest.OPEN_STATUSES)),
            total_cost=Sum("actual_cost"),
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
        "overdue_assignments": assignment_stats["overdue_assignments"],
        "on_time_active_assignments": max(
            assignment_stats["active_assignments"] - assignment_stats["overdue_assignments"],
            0,
        ),
        "returned_assignments": assignment_stats["returned_assignments"],

        "recent_assignments": recent_assignments,
        "can_view_warranties": can_view_warranties,
        "can_view_claims": can_view_claims,
        "can_view_repairs": can_view_repairs,
        "warranty_kpis": warranty_kpis,
        "claim_kpis": claim_kpis,
        "repair_kpis": repair_kpis,
    }

    return render(request, "dashboard.html", context)
