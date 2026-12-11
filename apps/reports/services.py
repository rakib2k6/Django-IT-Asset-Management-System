from urllib.parse import urlencode

from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum

from apps.assets.models import Asset, AssetCategory
from apps.assignments.models import Assignment
from apps.employees.models import Employee


def build_filter_querystring(params, exclude=("page",)):
    """Return URL-encoded non-empty query parameters preserving active filters."""
    filtered = {}
    for key, value in params.items():
        if key in exclude:
            continue
        if value is not None and str(value).strip() != "":
            filtered[key] = str(value).strip()
    return urlencode(filtered)


def paginate_queryset(request, queryset, per_page=15):
    """Paginate queryset using Django Paginator."""
    paginator = Paginator(queryset, per_page)
    return paginator.get_page(request.GET.get("page"))


def get_permitted_summary_data(user):
    """Build summary statistics and chart payloads strictly for permitted modules."""
    can_view_employees = user.has_perm("employees.view_employee")
    can_view_assets = user.has_perm("assets.view_asset")
    can_view_assignments = user.has_perm("assignments.view_assignment")

    data = {
        "can_view_employees": can_view_employees,
        "can_view_assets": can_view_assets,
        "can_view_assignments": can_view_assignments,
        "has_any_module_access": (
            can_view_employees or can_view_assets or can_view_assignments
        ),
        "employee_stats": None,
        "department_breakdown": [],
        "asset_stats": None,
        "category_breakdown": [],
        "assignment_stats": None,
        "chart_data": {},
    }

    if can_view_employees:
        employee_stats = Employee.objects.aggregate(
            total=Count("id"),
            active=Count("id", filter=Q(status="active")),
            inactive=Count("id", filter=Q(status="inactive")),
        )
        department_breakdown = list(
            Employee.objects.values("department")
            .annotate(
                total=Count("id"),
                active=Count("id", filter=Q(status="active")),
                inactive=Count("id", filter=Q(status="inactive")),
            )
            .order_by("department")
        )
        data["employee_stats"] = employee_stats
        data["department_breakdown"] = department_breakdown
        data["chart_data"]["employees"] = {
            "labels": ["Active", "Inactive"],
            "values": [employee_stats["active"], employee_stats["inactive"]],
        }
        data["chart_data"]["departments"] = {
            "labels": [row["department"] or "Unspecified" for row in department_breakdown],
            "values": [row["total"] for row in department_breakdown],
        }

    if can_view_assets:
        asset_stats = Asset.objects.aggregate(
            total=Count("id"),
            available=Count("id", filter=Q(status="available")),
            assigned=Count("id", filter=Q(status="assigned")),
            maintenance=Count("id", filter=Q(status="maintenance")),
            retired=Count("id", filter=Q(status="retired")),
            total_value=Sum("purchase_price"),
        )
        category_breakdown = list(
            AssetCategory.objects.annotate(
                total=Count("assets"),
                available=Count("assets", filter=Q(assets__status="available")),
                assigned=Count("assets", filter=Q(assets__status="assigned")),
                maintenance=Count("assets", filter=Q(assets__status="maintenance")),
                retired=Count("assets", filter=Q(assets__status="retired")),
            ).order_by("name")
        )
        data["asset_stats"] = asset_stats
        data["category_breakdown"] = category_breakdown
        data["chart_data"]["assets"] = {
            "labels": ["Available", "Assigned", "Maintenance", "Retired"],
            "values": [
                asset_stats["available"],
                asset_stats["assigned"],
                asset_stats["maintenance"],
                asset_stats["retired"],
            ],
        }
        data["chart_data"]["categories"] = {
            "labels": [cat.name for cat in category_breakdown],
            "values": [cat.total for cat in category_breakdown],
        }

    if can_view_assignments:
        assignment_stats = Assignment.objects.aggregate(
            total=Count("id"),
            active=Count("id", filter=Q(return_date__isnull=True)),
            returned=Count("id", filter=Q(return_date__isnull=False)),
        )
        data["assignment_stats"] = assignment_stats
        data["chart_data"]["assignments"] = {
            "labels": ["Active", "Returned"],
            "values": [assignment_stats["active"], assignment_stats["returned"]],
        }

    return data
