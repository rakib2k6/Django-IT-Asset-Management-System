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


def get_employee_report_data(params):
    """Filter and summarize Employee records from GET parameters."""
    valid_report_types = {"all", "active", "inactive", "department"}
    valid_statuses = {choice[0] for choice in Employee.STATUS_CHOICES}

    raw_report_type = (params.get("report_type") or "all").strip().lower()
    validation_errors = []

    if raw_report_type not in valid_report_types:
        validation_errors.append("Invalid employee report type selected; showing all employees.")
        report_type = "all"
    else:
        report_type = raw_report_type

    search_query = (params.get("q") or "").strip()
    if "status" in params:
        selected_status = (params.get("status") or "").strip().lower()
    elif report_type in ("active", "inactive"):
        selected_status = report_type
    else:
        selected_status = ""

    if selected_status and selected_status not in valid_statuses:
        validation_errors.append("Invalid employee status filter ignored.")
        selected_status = ""

    selected_department = (params.get("department") or "").strip()

    queryset = Employee.objects.all()

    if search_query:
        queryset = queryset.filter(
            Q(employee_id__icontains=search_query)
            | Q(first_name__icontains=search_query)
            | Q(last_name__icontains=search_query)
            | Q(email__icontains=search_query)
            | Q(phone__icontains=search_query)
        )

    if selected_status:
        queryset = queryset.filter(status=selected_status)

    if selected_department:
        queryset = queryset.filter(department__iexact=selected_department)

    queryset = queryset.order_by("employee_id")

    summary = queryset.aggregate(
        total=Count("id"),
        active=Count("id", filter=Q(status="active")),
        inactive=Count("id", filter=Q(status="inactive")),
    )
    department_breakdown = list(
        queryset.values("department")
        .annotate(
            total=Count("id"),
            active=Count("id", filter=Q(status="active")),
            inactive=Count("id", filter=Q(status="inactive")),
        )
        .order_by("department")
    )
    departments = list(
        Employee.objects.order_by("department")
        .values_list("department", flat=True)
        .distinct()
    )

    filter_summary = []
    if report_type != "all":
        filter_summary.append(f"View: {report_type.title()}")
    if search_query:
        filter_summary.append(f"Search: {search_query}")
    if selected_status:
        filter_summary.append(f"Status: {selected_status.title()}")
    if selected_department:
        filter_summary.append(f"Department: {selected_department}")

    return {
        "queryset": queryset,
        "report_type": report_type,
        "search_query": search_query,
        "selected_status": selected_status,
        "selected_department": selected_department,
        "departments": departments,
        "status_choices": Employee.STATUS_CHOICES,
        "summary": summary,
        "department_breakdown": department_breakdown,
        "validation_errors": validation_errors,
        "filter_summary": filter_summary,
    }


def get_asset_report_data(params):
    """Filter and summarize Asset records from GET parameters."""
    valid_report_types = {
        "all",
        "available",
        "assigned",
        "maintenance",
        "retired",
        "category",
    }
    valid_statuses = {choice[0] for choice in Asset.STATUS_CHOICES}
    validation_errors = []

    raw_report_type = (params.get("report_type") or "all").strip().lower()
    if raw_report_type not in valid_report_types:
        validation_errors.append("Invalid asset report type selected; showing all assets.")
        report_type = "all"
    else:
        report_type = raw_report_type

    search_query = (params.get("q") or "").strip()

    if "status" in params:
        selected_status = (params.get("status") or "").strip().lower()
    elif report_type in valid_statuses:
        selected_status = report_type
    else:
        selected_status = ""

    if selected_status and selected_status not in valid_statuses:
        validation_errors.append("Invalid asset status filter ignored.")
        selected_status = ""

    raw_category = (params.get("category") or "").strip()
    selected_category = ""
    selected_category_obj = None
    if raw_category:
        try:
            cat_id = int(raw_category)
        except ValueError:
            validation_errors.append("Invalid category filter ignored.")
        else:
            selected_category_obj = AssetCategory.objects.filter(pk=cat_id).first()
            if selected_category_obj:
                selected_category = str(cat_id)
            else:
                validation_errors.append("Selected asset category does not exist.")

    queryset = Asset.objects.select_related("category").all()

    if search_query:
        queryset = queryset.filter(
            Q(asset_tag__icontains=search_query)
            | Q(name__icontains=search_query)
            | Q(brand__icontains=search_query)
            | Q(model_number__icontains=search_query)
            | Q(serial_number__icontains=search_query)
        )

    if selected_status:
        queryset = queryset.filter(status=selected_status)

    if selected_category_obj:
        queryset = queryset.filter(category=selected_category_obj)

    queryset = queryset.order_by("asset_tag")

    summary = queryset.aggregate(
        total=Count("id"),
        available=Count("id", filter=Q(status="available")),
        assigned=Count("id", filter=Q(status="assigned")),
        maintenance=Count("id", filter=Q(status="maintenance")),
        retired=Count("id", filter=Q(status="retired")),
        total_value=Sum("purchase_price"),
    )
    category_breakdown = list(
        queryset.values("category__id", "category__name")
        .annotate(
            total=Count("id"),
            available=Count("id", filter=Q(status="available")),
            assigned=Count("id", filter=Q(status="assigned")),
            maintenance=Count("id", filter=Q(status="maintenance")),
            retired=Count("id", filter=Q(status="retired")),
            total_value=Sum("purchase_price"),
        )
        .order_by("category__name")
    )
    categories = AssetCategory.objects.order_by("name")

    filter_summary = []
    if report_type != "all":
        filter_summary.append(f"View: {report_type.title()}")
    if search_query:
        filter_summary.append(f"Search: {search_query}")
    if selected_status:
        filter_summary.append(f"Status: {selected_status.title()}")
    if selected_category_obj:
        filter_summary.append(f"Category: {selected_category_obj.name}")

    return {
        "queryset": queryset,
        "report_type": report_type,
        "search_query": search_query,
        "selected_status": selected_status,
        "selected_category": selected_category,
        "categories": categories,
        "status_choices": Asset.STATUS_CHOICES,
        "summary": summary,
        "category_breakdown": category_breakdown,
        "validation_errors": validation_errors,
        "filter_summary": filter_summary,
    }
