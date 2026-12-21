from datetime import timedelta
from urllib.parse import urlencode

from django.contrib.auth import get_user_model
from django.core.paginator import Paginator
from django.db.models import (
    CharField,
    Count,
    DecimalField,
    F,
    Func,
    OuterRef,
    Q,
    Subquery,
    Sum,
    Value,
)
from django.db.models.functions import Coalesce
from django.utils import timezone
from django.utils.dateparse import parse_date

from apps.assets.models import Asset, AssetCategory
from apps.assignments.models import Assignment
from apps.employees.models import Employee
from apps.helpdesk.models import SupportTicket, get_helpdesk_technicians
from apps.maintenance.models import MaintenanceRecord
from apps.vendors.models import Purchase, Vendor
from apps.warranty_repairs.models import AssetWarranty, RepairRequest, WarrantyClaim


User = get_user_model()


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
    can_view_vendors = user.has_perm("vendors.view_vendor")
    can_view_purchases = user.has_perm("vendors.view_purchase")
    can_view_helpdesk = user.has_perm("helpdesk.view_supportticket")
    can_view_maintenance = user.has_perm("maintenance.view_maintenancerecord")
    can_view_warranties = user.has_perm("warranty_repairs.view_assetwarranty")
    can_view_claims = user.has_perm("warranty_repairs.view_warrantyclaim")
    can_view_repairs = user.has_perm("warranty_repairs.view_repairrequest")

    data = {
        "can_view_employees": can_view_employees,
        "can_view_assets": can_view_assets,
        "can_view_assignments": can_view_assignments,
        "can_view_vendors": can_view_vendors,
        "can_view_purchases": can_view_purchases,
        "can_view_helpdesk": can_view_helpdesk,
        "can_view_maintenance": can_view_maintenance,
        "can_view_warranties": can_view_warranties,
        "can_view_claims": can_view_claims,
        "can_view_repairs": can_view_repairs,
        "has_any_module_access": (
            can_view_employees
            or can_view_assets
            or can_view_assignments
            or can_view_vendors
            or can_view_purchases
            or can_view_helpdesk
            or can_view_maintenance
            or can_view_warranties
            or can_view_claims
            or can_view_repairs
        ),
        "employee_stats": None,
        "department_breakdown": [],
        "asset_stats": None,
        "category_breakdown": [],
        "assignment_stats": None,
        "vendor_stats": None,
        "purchase_stats": None,
        "helpdesk_stats": None,
        "maintenance_stats": None,
        "warranty_stats": None,
        "claim_stats": None,
        "repair_stats": None,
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
            "values": [
                employee_stats["active"],
                employee_stats["inactive"],
            ],
        }

        data["chart_data"]["departments"] = {
            "labels": [
                row["department"] or "Unspecified"
                for row in department_breakdown
            ],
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
                available=Count(
                    "assets",
                    filter=Q(assets__status="available"),
                ),
                assigned=Count(
                    "assets",
                    filter=Q(assets__status="assigned"),
                ),
                maintenance=Count(
                    "assets",
                    filter=Q(assets__status="maintenance"),
                ),
                retired=Count(
                    "assets",
                    filter=Q(assets__status="retired"),
                ),
            ).order_by("name")
        )

        data["asset_stats"] = asset_stats
        data["category_breakdown"] = category_breakdown

        data["chart_data"]["assets"] = {
            "labels": [
                "Available",
                "Assigned",
                "Maintenance",
                "Retired",
            ],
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
            "values": [
                assignment_stats["active"],
                assignment_stats["returned"],
            ],
        }

    if can_view_vendors:
        data["vendor_stats"] = Vendor.objects.aggregate(
            total=Count("id"),
            active=Count("id", filter=Q(is_active=True)),
            inactive=Count("id", filter=Q(is_active=False)),
        )

    if can_view_purchases:
        data["purchase_stats"] = Purchase.objects.exclude(
            status=Purchase.STATUS_CANCELLED
        ).aggregate(
            total=Count("id"),
            total_spend=Sum("total_amount"),
        )

    if can_view_helpdesk:
        data["helpdesk_stats"] = SupportTicket.objects.aggregate(
            total=Count("id"),
            open_tickets=Count("id", filter=Q(status__in=[SupportTicket.STATUS_OPEN, SupportTicket.STATUS_ASSIGNED, SupportTicket.STATUS_IN_PROGRESS, SupportTicket.STATUS_PENDING, SupportTicket.STATUS_REOPENED])),
            resolved=Count("id", filter=Q(status__in=[SupportTicket.STATUS_RESOLVED, SupportTicket.STATUS_CLOSED])),
        )

    if can_view_maintenance:
        data["maintenance_stats"] = MaintenanceRecord.objects.aggregate(
            total=Count("id"),
            open_records=Count("id", filter=Q(status__in=MaintenanceRecord.OPEN_STATUSES)),
            completed=Count("id", filter=Q(status="completed")),
        )

    if can_view_warranties:
        today = timezone.localdate()
        data["warranty_stats"] = AssetWarranty.objects.aggregate(
            total=Count("id"),
            active=Count("id", filter=Q(status__in=[AssetWarranty.STATUS_ACTIVE, AssetWarranty.STATUS_CLAIMED], end_date__gte=today)),
            expiring_30=Count("id", filter=Q(status__in=[AssetWarranty.STATUS_ACTIVE, AssetWarranty.STATUS_CLAIMED], end_date__gte=today, end_date__lte=today + timedelta(days=30))),
        )

    if can_view_claims:
        data["claim_stats"] = WarrantyClaim.objects.aggregate(
            total=Count("id"),
            open_claims=Count("id", filter=~Q(claim_status__in=WarrantyClaim.CLOSED_STATUSES)),
        )

    if can_view_repairs:
        data["repair_stats"] = RepairRequest.objects.aggregate(
            total=Count("id"),
            open_repairs=Count("id", filter=Q(status__in=RepairRequest.OPEN_STATUSES)),
            completed=Count("id", filter=Q(status=RepairRequest.STATUS_COMPLETED)),
        )

    return data


def _parse_model_pk_filter(raw_value, model_cls, label, validation_errors):
    """Parse an integer primary key filter safely and fetch the related object."""
    cleaned = (raw_value or "").strip()

    if not cleaned:
        return "", None

    try:
        obj_id = int(cleaned)
    except ValueError:
        validation_errors.append(f"Invalid {label} filter ignored.")
        return "", None

    obj = model_cls.objects.filter(pk=obj_id).first()

    if obj is None:
        validation_errors.append(f"Selected {label} does not exist.")
        return "", None

    return str(obj_id), obj


def _parse_date_range(params, from_key, to_key, label, validation_errors):
    """Parse and validate a pair of YYYY-MM-DD GET date filter parameters."""
    raw_from = (params.get(from_key) or "").strip()
    raw_to = (params.get(to_key) or "").strip()

    from_date = None
    to_date = None
    has_range_error = False

    if raw_from:
        from_date = parse_date(raw_from)

        if from_date is None:
            validation_errors.append(
                f"Invalid {label} From date '{raw_from}'. "
                "Use YYYY-MM-DD format."
            )
            has_range_error = True

    if raw_to:
        to_date = parse_date(raw_to)

        if to_date is None:
            validation_errors.append(
                f"Invalid {label} To date '{raw_to}'. "
                "Use YYYY-MM-DD format."
            )
            has_range_error = True

    if from_date and to_date and from_date > to_date:
        validation_errors.append(
            f"{label} From date cannot be later than {label} To date."
        )
        has_range_error = True

    return (
        raw_from,
        raw_to,
        from_date,
        to_date,
        has_range_error,
    )


def get_employee_report_data(params):
    """Filter and summarize Employee records from GET parameters."""
    valid_report_types = {"all", "active", "inactive", "department"}
    valid_statuses = {
        choice[0] for choice in Employee.STATUS_CHOICES
    }

    raw_report_type = (
        params.get("report_type") or "all"
    ).strip().lower()

    validation_errors = []

    if raw_report_type not in valid_report_types:
        validation_errors.append(
            "Invalid employee report type selected; showing all employees."
        )
        report_type = "all"
    else:
        report_type = raw_report_type

    search_query = (params.get("q") or "").strip()

    if "status" in params:
        selected_status = (
            params.get("status") or ""
        ).strip().lower()
    elif report_type in ("active", "inactive"):
        selected_status = report_type
    else:
        selected_status = ""

    if selected_status and selected_status not in valid_statuses:
        validation_errors.append(
            "Invalid employee status filter ignored."
        )
        selected_status = ""

    selected_department = (
        params.get("department") or ""
    ).strip()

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
        queryset = queryset.filter(
            department__iexact=selected_department
        )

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


def get_assignment_report_data(params):
    """Filter and summarize Assignment records from GET parameters."""
    valid_report_types = {
        "all",
        "active",
        "overdue",
        "returned",
        "employee",
        "asset",
    }
    valid_statuses = {"active", "overdue", "returned"}
    validation_errors = []
    today = timezone.localdate()

    raw_report_type = (
        params.get("report_type") or "all"
    ).strip().lower()

    if raw_report_type not in valid_report_types:
        validation_errors.append(
            "Invalid assignment report type selected; showing all history."
        )
        report_type = "all"
    else:
        report_type = raw_report_type

    search_query = (params.get("q") or "").strip()

    if "status" in params:
        selected_status = (
            params.get("status") or ""
        ).strip().lower()
    elif report_type in valid_statuses:
        selected_status = report_type
    else:
        selected_status = ""

    if selected_status and selected_status not in valid_statuses:
        validation_errors.append(
            "Invalid assignment status filter ignored."
        )
        selected_status = ""

    selected_employee, selected_employee_obj = _parse_model_pk_filter(
        params.get("employee"),
        Employee,
        "employee",
        validation_errors,
    )

    selected_asset, selected_asset_obj = _parse_model_pk_filter(
        params.get("asset"),
        Asset,
        "asset",
        validation_errors,
    )

    (
        assigned_from_str,
        assigned_to_str,
        assigned_from,
        assigned_to,
        assigned_err,
    ) = _parse_date_range(
        params,
        "assigned_from",
        "assigned_to",
        "Assigned Date",
        validation_errors,
    )

    (
        return_from_str,
        return_to_str,
        return_from,
        return_to,
        return_err,
    ) = _parse_date_range(
        params,
        "return_from",
        "return_to",
        "Return Date",
        validation_errors,
    )

    queryset = Assignment.objects.select_related(
        "employee",
        "asset",
        "asset__category",
        "assigned_by",
        "returned_by",
    ).all()

    if assigned_err or return_err:
        queryset = queryset.none()
    else:
        if search_query:
            queryset = queryset.filter(
                Q(assignment_number__icontains=search_query)
                | Q(employee__employee_id__icontains=search_query)
                | Q(employee__first_name__icontains=search_query)
                | Q(employee__last_name__icontains=search_query)
                | Q(asset__asset_tag__icontains=search_query)
                | Q(asset__name__icontains=search_query)
            )

        if selected_status == "active":
            queryset = queryset.filter(return_date__isnull=True)
        elif selected_status == "overdue":
            queryset = queryset.filter(
                return_date__isnull=True,
                expected_return_date__isnull=False,
                expected_return_date__lt=today,
            )
        elif selected_status == "returned":
            queryset = queryset.filter(return_date__isnull=False)

        if selected_employee_obj:
            queryset = queryset.filter(
                employee=selected_employee_obj
            )

        if selected_asset_obj:
            queryset = queryset.filter(
                asset=selected_asset_obj
            )

        if assigned_from:
            queryset = queryset.filter(
                assigned_date__gte=assigned_from
            )

        if assigned_to:
            queryset = queryset.filter(
                assigned_date__lte=assigned_to
            )

        if return_from:
            queryset = queryset.filter(
                return_date__gte=return_from
            )

        if return_to:
            queryset = queryset.filter(
                return_date__lte=return_to
            )

    queryset = queryset.order_by("-assigned_date", "-created_at")

    overdue_q = Q(
        return_date__isnull=True,
        expected_return_date__isnull=False,
        expected_return_date__lt=today,
    )
    summary = queryset.aggregate(
        total=Count("id"),
        active=Count("id", filter=Q(return_date__isnull=True)),
        overdue=Count("id", filter=overdue_q),
        returned=Count("id", filter=Q(return_date__isnull=False)),
    )

    employee_breakdown = list(
        queryset.values(
            "employee__id",
            "employee__employee_id",
            "employee__first_name",
            "employee__last_name",
        )
        .annotate(
            total=Count("id"),
            active=Count("id", filter=Q(return_date__isnull=True)),
            overdue=Count("id", filter=overdue_q),
            returned=Count("id", filter=Q(return_date__isnull=False)),
        )
        .order_by("employee__employee_id")
    )

    asset_breakdown = list(
        queryset.values(
            "asset__id",
            "asset__asset_tag",
            "asset__name",
        )
        .annotate(
            total=Count("id"),
            active=Count("id", filter=Q(return_date__isnull=True)),
            overdue=Count("id", filter=overdue_q),
            returned=Count("id", filter=Q(return_date__isnull=False)),
        )
        .order_by("asset__asset_tag")
    )

    filter_summary = []

    if report_type != "all":
        filter_summary.append(f"View: {report_type.title()}")

    if search_query:
        filter_summary.append(f"Search: {search_query}")

    if selected_status:
        filter_summary.append(f"Status: {selected_status.title()}")

    if selected_employee_obj:
        filter_summary.append(
            f"Employee: {selected_employee_obj.employee_id}"
        )

    if selected_asset_obj:
        filter_summary.append(
            f"Asset: {selected_asset_obj.asset_tag}"
        )

    if assigned_from_str or assigned_to_str:
        filter_summary.append(
            f"Assigned: {assigned_from_str or '...'} "
            f"to {assigned_to_str or '...'}"
        )

    if return_from_str or return_to_str:
        filter_summary.append(
            f"Returned: {return_from_str or '...'} "
            f"to {return_to_str or '...'}"
        )

    return {
        "queryset": queryset,
        "report_type": report_type,
        "search_query": search_query,
        "selected_status": selected_status,
        "selected_employee": selected_employee,
        "selected_asset": selected_asset,
        "assigned_from": assigned_from_str,
        "assigned_to": assigned_to_str,
        "return_from": return_from_str,
        "return_to": return_to_str,
        "employees": Employee.objects.order_by("employee_id"),
        "assets": Asset.objects.order_by("asset_tag"),
        "summary": summary,
        "employee_breakdown": employee_breakdown,
        "asset_breakdown": asset_breakdown,
        "validation_errors": validation_errors,
        "filter_summary": filter_summary,
    }


def get_vendor_report_data(params):
    """Filter and summarize Vendor records with accurate purchase & asset counts."""
    validation_errors = []
    search_query = (params.get("q") or "").strip()
    selected_status = (params.get("status") or "").strip().lower()

    if selected_status and selected_status not in {"active", "inactive"}:
        validation_errors.append(
            "Invalid supplier status filter ignored."
        )
        selected_status = ""

    spend_subquery = (
        Purchase.objects.filter(vendor_id=OuterRef("pk"))
        .exclude(status=Purchase.STATUS_CANCELLED)
        .values("vendor_id")
        .annotate(total=Sum("total_amount"))
        .values("total")[:1]
    )

    queryset = Vendor.objects.annotate(
        purchase_count=Count("purchases", distinct=True),
        asset_count=Count("purchases__assets", distinct=True),
        total_spend=Coalesce(
            Subquery(
                spend_subquery,
                output_field=DecimalField(
                    max_digits=14,
                    decimal_places=2,
                ),
            ),
            0,
            output_field=DecimalField(
                max_digits=14,
                decimal_places=2,
            ),
        ),
    )

    if search_query:
        queryset = queryset.filter(
            Q(name__icontains=search_query)
            | Q(vendor_code__icontains=search_query)
            | Q(contact_person__icontains=search_query)
            | Q(email__icontains=search_query)
            | Q(phone__icontains=search_query)
        )

    if selected_status == "active":
        queryset = queryset.filter(is_active=True)
    elif selected_status == "inactive":
        queryset = queryset.filter(is_active=False)

    queryset = queryset.order_by("name")

    summary = queryset.aggregate(
        total=Count("id"),
        active=Count("id", filter=Q(is_active=True)),
        inactive=Count("id", filter=Q(is_active=False)),
    )

    filter_summary = []

    if search_query:
        filter_summary.append(f"Search: {search_query}")

    if selected_status:
        filter_summary.append(f"Status: {selected_status.title()}")

    return {
        "queryset": queryset,
        "search_query": search_query,
        "selected_status": selected_status,
        "summary": summary,
        "validation_errors": validation_errors,
        "filter_summary": filter_summary,
    }


def get_purchase_report_data(params):
    """Filter and summarize supplier Purchase history from GET parameters."""
    validation_errors = []
    search_query = (params.get("q") or "").strip()
    selected_status = (params.get("status") or "").strip().lower()

    valid_statuses = {choice[0] for choice in Purchase.STATUS_CHOICES}
    if selected_status and selected_status not in valid_statuses:
        validation_errors.append("Invalid purchase status filter ignored.")
        selected_status = ""

    selected_vendor, selected_vendor_obj = _parse_model_pk_filter(
        params.get("vendor"),
        Vendor,
        "supplier",
        validation_errors,
    )

    (
        date_from_str,
        date_to_str,
        date_from,
        date_to,
        has_date_err,
    ) = _parse_date_range(
        params,
        "date_from",
        "date_to",
        "Purchase Date",
        validation_errors,
    )

    queryset = (
        Purchase.objects.select_related("vendor", "recorded_by")
        .annotate(
            asset_count=Count("assets", distinct=True),
            item_count=Count("items", distinct=True),
        )
        .all()
    )

    if has_date_err:
        queryset = queryset.none()
    else:
        if search_query:
            queryset = queryset.filter(
                Q(purchase_reference__icontains=search_query)
                | Q(invoice_number__icontains=search_query)
                | Q(vendor__name__icontains=search_query)
                | Q(vendor__vendor_code__icontains=search_query)
                | Q(notes__icontains=search_query)
                | Q(items__product_name__icontains=search_query)
                | Q(items__brand__icontains=search_query)
                | Q(items__model_number__icontains=search_query)
            ).distinct()

        if selected_vendor_obj:
            queryset = queryset.filter(
                vendor=selected_vendor_obj
            )

        if selected_status:
            queryset = queryset.filter(status=selected_status)

        if date_from:
            queryset = queryset.filter(
                purchase_date__gte=date_from
            )

        if date_to:
            queryset = queryset.filter(
                purchase_date__lte=date_to
            )

    queryset = queryset.order_by("-purchase_date", "-created_at")

    summary = queryset.aggregate(
        total=Count("id", distinct=True),
        total_amount=Sum(
            "total_amount",
            filter=~Q(status=Purchase.STATUS_CANCELLED),
        ),
    )

    filter_summary = []

    if search_query:
        filter_summary.append(f"Search: {search_query}")

    if selected_vendor_obj:
        filter_summary.append(
            f"Supplier: {selected_vendor_obj.name}"
        )

    if selected_status:
        status_label = dict(Purchase.STATUS_CHOICES).get(
            selected_status, selected_status
        )
        filter_summary.append(f"Status: {status_label}")

    if date_from_str or date_to_str:
        filter_summary.append(
            f"Date: {date_from_str or '...'} "
            f"to {date_to_str or '...'}"
        )

    return {
        "queryset": queryset,
        "vendors": Vendor.objects.order_by("name"),
        "status_choices": Purchase.STATUS_CHOICES,
        "search_query": search_query,
        "selected_vendor": selected_vendor,
        "selected_status": selected_status,
        "date_from": date_from_str,
        "date_to": date_to_str,
        "summary": summary,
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

    valid_statuses = {
        choice[0] for choice in Asset.STATUS_CHOICES
    }

    validation_errors = []

    raw_report_type = (
        params.get("report_type") or "all"
    ).strip().lower()

    if raw_report_type not in valid_report_types:
        validation_errors.append(
            "Invalid asset report type selected; showing all assets."
        )
        report_type = "all"
    else:
        report_type = raw_report_type

    search_query = (params.get("q") or "").strip()

    if "status" in params:
        selected_status = (
            params.get("status") or ""
        ).strip().lower()
    elif report_type in valid_statuses:
        selected_status = report_type
    else:
        selected_status = ""

    if selected_status and selected_status not in valid_statuses:
        validation_errors.append(
            "Invalid asset status filter ignored."
        )
        selected_status = ""

    raw_category = (params.get("category") or "").strip()
    selected_category = ""
    selected_category_obj = None

    if raw_category:
        try:
            cat_id = int(raw_category)
        except ValueError:
            validation_errors.append(
                "Invalid category filter ignored."
            )
        else:
            selected_category_obj = (
                AssetCategory.objects.filter(pk=cat_id).first()
            )

            if selected_category_obj:
                selected_category = str(cat_id)
            else:
                validation_errors.append(
                    "Selected asset category does not exist."
                )

    selected_vendor, selected_vendor_obj = _parse_model_pk_filter(
        params.get("vendor"),
        Vendor,
        "supplier",
        validation_errors,
    )

    queryset = Asset.objects.select_related(
        "category",
        "purchase",
        "purchase__vendor",
    ).all()

    if search_query:
        queryset = queryset.filter(
            Q(asset_tag__icontains=search_query)
            | Q(name__icontains=search_query)
            | Q(brand__icontains=search_query)
            | Q(model_number__icontains=search_query)
            | Q(serial_number__icontains=search_query)
            | Q(purchase__vendor__name__icontains=search_query)
            | Q(purchase__invoice_number__icontains=search_query)
        )

    if selected_status:
        queryset = queryset.filter(status=selected_status)

    if selected_category_obj:
        queryset = queryset.filter(
            category=selected_category_obj
        )

    if selected_vendor_obj:
        queryset = queryset.filter(
            purchase__vendor=selected_vendor_obj
        )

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
        filter_summary.append(
            f"Category: {selected_category_obj.name}"
        )

    if selected_vendor_obj:
        filter_summary.append(
            f"Supplier: {selected_vendor_obj.name}"
        )

    return {
        "queryset": queryset,
        "report_type": report_type,
        "search_query": search_query,
        "selected_status": selected_status,
        "selected_category": selected_category,
        "selected_vendor": selected_vendor,
        "categories": categories,
        "vendors": Vendor.objects.order_by("name"),
        "status_choices": Asset.STATUS_CHOICES,
        "summary": summary,
        "category_breakdown": category_breakdown,
        "validation_errors": validation_errors,
        "filter_summary": filter_summary,
    }


def get_helpdesk_report_data(params):
    """Filter and summarize Helpdesk tickets for reporting."""
    validation_errors = []

    valid_statuses = {
        choice[0] for choice in SupportTicket.STATUS_CHOICES
    }

    valid_priorities = {
        choice[0] for choice in SupportTicket.PRIORITY_CHOICES
    }

    valid_categories = {
        choice[0] for choice in SupportTicket.CATEGORY_CHOICES
    }

    search_query = (params.get("q") or "").strip()
    selected_status = (params.get("status") or "").strip().lower()
    selected_priority = (params.get("priority") or "").strip().lower()
    selected_category = (params.get("category") or "").strip().lower()
    selected_technician = (params.get("technician") or "").strip()

    (
        date_from_str,
        date_to_str,
        date_from,
        date_to,
        date_error,
    ) = _parse_date_range(
        params,
        "date_from",
        "date_to",
        "Created Date",
        validation_errors,
    )

    if selected_status and selected_status not in valid_statuses:
        validation_errors.append(
            "Invalid ticket status filter ignored."
        )
        selected_status = ""

    if selected_priority and selected_priority not in valid_priorities:
        validation_errors.append(
            "Invalid ticket priority filter ignored."
        )
        selected_priority = ""

    if selected_category and selected_category not in valid_categories:
        validation_errors.append(
            "Invalid ticket category filter ignored."
        )
        selected_category = ""

    technician_obj = None

    if selected_technician:
        try:
            technician_id = int(selected_technician)

            technician_obj = get_helpdesk_technicians().filter(
                pk=technician_id,
            ).first()

            if technician_obj is None:
                validation_errors.append(
                    "Selected technician does not exist."
                )
                selected_technician = ""

        except ValueError:
            validation_errors.append(
                "Invalid technician filter ignored."
            )
            selected_technician = ""

    queryset = SupportTicket.objects.select_related(
        "employee",
        "assigned_to",
        "asset",
    )

    if date_error:
        queryset = queryset.none()
    else:
        if search_query:
            queryset = queryset.filter(
                Q(ticket_id__icontains=search_query)
                | Q(title__icontains=search_query)
                | Q(description__icontains=search_query)
                | Q(employee__employee_id__icontains=search_query)
                | Q(employee__first_name__icontains=search_query)
                | Q(employee__last_name__icontains=search_query)
            )

        if selected_status:
            queryset = queryset.filter(status=selected_status)

        if selected_priority:
            queryset = queryset.filter(priority=selected_priority)

        if selected_category:
            queryset = queryset.filter(category=selected_category)

        if technician_obj:
            queryset = queryset.filter(
                assigned_to=technician_obj
            )

        if date_from:
            queryset = queryset.filter(
                created_at__date__gte=date_from
            )

        if date_to:
            queryset = queryset.filter(
                created_at__date__lte=date_to
            )

    queryset = queryset.order_by("-created_at", "-id")

    summary = queryset.aggregate(
        total=Count("id"),
        open=Count("id", filter=Q(status="open")),
        assigned=Count("id", filter=Q(status="assigned")),
        in_progress=Count("id", filter=Q(status="in_progress")),
        pending=Count("id", filter=Q(status="pending")),
        resolved=Count("id", filter=Q(status="resolved")),
        closed=Count("id", filter=Q(status="closed")),
        unassigned=Count(
            "id",
            filter=Q(assigned_to__isnull=True),
        ),
    )

    priority_breakdown = list(
        queryset.values("priority")
        .annotate(total=Count("id"))
        .order_by("priority")
    )

    category_breakdown = list(
        queryset.values("category")
        .annotate(total=Count("id"))
        .order_by("category")
    )

    technician_breakdown = list(
        queryset.values(
            "assigned_to__id",
            "assigned_to__username",
            "assigned_to__first_name",
            "assigned_to__last_name",
        )
        .annotate(
            total=Count("id"),
            assigned=Count(
                "id",
                filter=Q(status="assigned"),
            ),
            in_progress=Count(
                "id",
                filter=Q(status="in_progress"),
            ),
            resolved=Count(
                "id",
                filter=Q(status="resolved"),
            ),
            closed=Count(
                "id",
                filter=Q(status="closed"),
            ),
        )
        .filter(assigned_to__isnull=False)
        .order_by("-total")
    )

    # MySQL DATE_FORMAT avoids timezone-table conversion used by TruncMonth.
    monthly_breakdown = list(
        queryset.annotate(
            month=Func(
                F("created_at"),
                Value("%Y-%m"),
                function="DATE_FORMAT",
                output_field=CharField(),
            )
        )
        .values("month")
        .annotate(total=Count("id"))
        .order_by("month")
    )

    filter_summary = []

    if search_query:
        filter_summary.append(f"Search: {search_query}")

    if selected_status:
        filter_summary.append(
            f"Status: {selected_status.title()}"
        )

    if selected_priority:
        filter_summary.append(
            f"Priority: {selected_priority.title()}"
        )

    if selected_category:
        filter_summary.append(
            f"Category: {selected_category.title()}"
        )

    if technician_obj:
        filter_summary.append(
            f"Technician: {technician_obj.username}"
        )

    if date_from_str or date_to_str:
        filter_summary.append(
            f"Created: {date_from_str or '...'} "
            f"to {date_to_str or '...'}"
        )

    return {
        "queryset": queryset,
        "summary": summary,
        "priority_breakdown": priority_breakdown,
        "category_breakdown": category_breakdown,
        "technician_breakdown": technician_breakdown,
        "monthly_breakdown": monthly_breakdown,
        "technicians": get_helpdesk_technicians(),
        "search_query": search_query,
        "selected_status": selected_status,
        "selected_priority": selected_priority,
        "selected_category": selected_category,
        "selected_technician": selected_technician,
        "date_from": date_from_str,
        "date_to": date_to_str,
        "status_choices": SupportTicket.STATUS_CHOICES,
        "priority_choices": SupportTicket.PRIORITY_CHOICES,
        "category_choices": SupportTicket.CATEGORY_CHOICES,
        "validation_errors": validation_errors,
        "filter_summary": filter_summary,
    }


def get_warranty_report_data(params):
    """Filter and summarize AssetWarranty overview & 30/60/90 day expiry report."""
    today = timezone.localdate()
    in_30 = today + timedelta(days=30)
    in_60 = today + timedelta(days=60)
    in_90 = today + timedelta(days=90)
    validation_errors = []

    search_query = (params.get("q") or "").strip()
    selected_status = (params.get("status") or "").strip().lower()
    selected_type = (params.get("warranty_type") or "").strip().lower()

    valid_statuses = {
        "active",
        "expiring_30",
        "expiring_60",
        "expiring_90",
        "expired",
        "claimed",
        "cancelled",
    }
    if selected_status and selected_status not in valid_statuses:
        validation_errors.append("Invalid warranty status filter ignored.")
        selected_status = ""

    valid_types = {c[0] for c in AssetWarranty.TYPE_CHOICES}
    if selected_type and selected_type not in valid_types:
        validation_errors.append("Invalid warranty type filter ignored.")
        selected_type = ""

    queryset = AssetWarranty.objects.select_related(
        "asset", "asset__category", "warranty_provider"
    ).all()

    if search_query:
        queryset = queryset.filter(
            Q(asset__asset_tag__icontains=search_query)
            | Q(asset__name__icontains=search_query)
            | Q(warranty_number__icontains=search_query)
            | Q(warranty_provider__name__icontains=search_query)
        )

    if selected_status == "active":
        queryset = queryset.filter(status=AssetWarranty.STATUS_ACTIVE, end_date__gte=today)
    elif selected_status == "expiring_30":
        queryset = queryset.filter(status=AssetWarranty.STATUS_ACTIVE, end_date__range=(today, in_30))
    elif selected_status == "expiring_60":
        queryset = queryset.filter(status=AssetWarranty.STATUS_ACTIVE, end_date__range=(today, in_60))
    elif selected_status == "expiring_90":
        queryset = queryset.filter(status=AssetWarranty.STATUS_ACTIVE, end_date__range=(today, in_90))
    elif selected_status == "expired":
        queryset = queryset.filter(
            Q(status=AssetWarranty.STATUS_EXPIRED)
            | Q(status=AssetWarranty.STATUS_ACTIVE, end_date__lt=today)
        )
    elif selected_status:
        queryset = queryset.filter(status=selected_status)

    if selected_type:
        queryset = queryset.filter(warranty_type=selected_type)

    queryset = queryset.order_by("end_date", "-created_at")

    summary = queryset.aggregate(
        total=Count("id"),
        active=Count("id", filter=Q(status=AssetWarranty.STATUS_ACTIVE, end_date__gte=today)),
        expiring_30=Count("id", filter=Q(status=AssetWarranty.STATUS_ACTIVE, end_date__range=(today, in_30))),
        expiring_60=Count("id", filter=Q(status=AssetWarranty.STATUS_ACTIVE, end_date__range=(today, in_60))),
        expiring_90=Count("id", filter=Q(status=AssetWarranty.STATUS_ACTIVE, end_date__range=(today, in_90))),
        expired=Count(
            "id",
            filter=Q(status=AssetWarranty.STATUS_EXPIRED)
            | Q(status=AssetWarranty.STATUS_ACTIVE, end_date__lt=today),
        ),
    )

    filter_summary = []
    if search_query:
        filter_summary.append(f"Search: {search_query}")
    if selected_status:
        filter_summary.append(f"Status: {selected_status.replace('_', ' ').title()}")
    if selected_type:
        filter_summary.append(f"Type: {selected_type.title()}")

    return {
        "queryset": queryset,
        "summary": summary,
        "type_choices": AssetWarranty.TYPE_CHOICES,
        "search_query": search_query,
        "selected_status": selected_status,
        "selected_type": selected_type,
        "validation_errors": validation_errors,
        "filter_summary": filter_summary,
    }


def get_warranty_claim_report_data(params):
    """Filter and summarize WarrantyClaim report data."""
    validation_errors = []
    search_query = (params.get("q") or "").strip()
    selected_status = (params.get("claim_status") or "").strip().lower()

    valid_statuses = {c[0] for c in WarrantyClaim.STATUS_CHOICES}
    if selected_status and selected_status not in valid_statuses:
        validation_errors.append("Invalid claim status filter ignored.")
        selected_status = ""

    date_from_str, date_to_str, date_from, date_to, has_date_err = _parse_date_range(
        params, "date_from", "date_to", "Claim Date", validation_errors
    )

    queryset = WarrantyClaim.objects.select_related(
        "warranty", "warranty__asset", "vendor", "repair_request"
    ).all()

    if has_date_err:
        queryset = queryset.none()
    else:
        if search_query:
            queryset = queryset.filter(
                Q(claim_number__icontains=search_query)
                | Q(warranty__asset__asset_tag__icontains=search_query)
                | Q(warranty__asset__name__icontains=search_query)
                | Q(vendor__name__icontains=search_query)
            )
        if selected_status:
            queryset = queryset.filter(claim_status=selected_status)
        if date_from:
            queryset = queryset.filter(claim_date__gte=date_from)
        if date_to:
            queryset = queryset.filter(claim_date__lte=date_to)

    queryset = queryset.order_by("-claim_date", "-created_at")

    summary = queryset.aggregate(
        total=Count("id"),
        pending=Count("id", filter=Q(claim_status__in=WarrantyClaim.PENDING_STATUSES)),
        approved=Count("id", filter=Q(claim_status__in=(WarrantyClaim.STATUS_APPROVED, WarrantyClaim.STATUS_COMPLETED))),
        rejected=Count("id", filter=Q(claim_status=WarrantyClaim.STATUS_REJECTED)),
        total_amount=Sum("claim_amount"),
    )

    filter_summary = []
    if search_query:
        filter_summary.append(f"Search: {search_query}")
    if selected_status:
        filter_summary.append(f"Status: {selected_status.replace('_', ' ').title()}")
    if date_from_str or date_to_str:
        filter_summary.append(f"Claim Date: {date_from_str or '...'} to {date_to_str or '...'}")

    return {
        "queryset": queryset,
        "summary": summary,
        "status_choices": WarrantyClaim.STATUS_CHOICES,
        "search_query": search_query,
        "selected_status": selected_status,
        "date_from": date_from_str,
        "date_to": date_to_str,
        "validation_errors": validation_errors,
        "filter_summary": filter_summary,
    }


def get_repair_report_data(params):
    """Filter and summarize RepairRequest overview, costs, shop performance, and asset downtime."""
    validation_errors = []
    search_query = (params.get("q") or "").strip()
    selected_status = (params.get("status") or "").strip().lower()
    selected_type = (params.get("repair_type") or "").strip().lower()

    valid_statuses = {c[0] for c in RepairRequest.STATUS_CHOICES}
    if selected_status and selected_status not in valid_statuses:
        validation_errors.append("Invalid repair status filter ignored.")
        selected_status = ""

    valid_types = {c[0] for c in RepairRequest.TYPE_CHOICES}
    if selected_type and selected_type not in valid_types:
        validation_errors.append("Invalid repair type filter ignored.")
        selected_type = ""

    selected_shop, selected_shop_obj = _parse_model_pk_filter(
        params.get("repair_shop"), Vendor, "repair shop", validation_errors
    )

    date_from_str, date_to_str, date_from, date_to, has_date_err = _parse_date_range(
        params, "date_from", "date_to", "Reported Date", validation_errors
    )

    queryset = RepairRequest.objects.select_related(
        "asset", "asset__category", "repair_shop", "employee", "ticket"
    ).all()

    if has_date_err:
        queryset = queryset.none()
    else:
        if search_query:
            queryset = queryset.filter(
                Q(repair_number__icontains=search_query)
                | Q(asset__asset_tag__icontains=search_query)
                | Q(asset__name__icontains=search_query)
                | Q(repair_shop__name__icontains=search_query)
                | Q(ticket__ticket_id__icontains=search_query)
            )
        if selected_status:
            queryset = queryset.filter(status=selected_status)
        if selected_type:
            queryset = queryset.filter(repair_type=selected_type)
        if selected_shop_obj:
            queryset = queryset.filter(repair_shop=selected_shop_obj)
        if date_from:
            queryset = queryset.filter(reported_date__gte=date_from)
        if date_to:
            queryset = queryset.filter(reported_date__lte=date_to)

    queryset = queryset.order_by("-reported_date", "-created_at")

    summary = queryset.aggregate(
        total=Count("id"),
        open_count=Count("id", filter=Q(status__in=RepairRequest.OPEN_STATUSES)),
        completed=Count("id", filter=Q(status=RepairRequest.STATUS_COMPLETED)),
        cancelled=Count("id", filter=Q(status=RepairRequest.STATUS_CANCELLED)),
        total_estimated_cost=Sum("estimated_cost"),
        total_actual_cost=Sum("actual_cost"),
    )

    asset_breakdown = list(
        queryset.values("asset__id", "asset__asset_tag", "asset__name")
        .annotate(
            repair_count=Count("id"),
            completed_count=Count("id", filter=Q(status=RepairRequest.STATUS_COMPLETED)),
            total_cost=Sum("actual_cost"),
        )
        .order_by("-repair_count", "asset__asset_tag")
    )

    shop_breakdown = list(
        queryset.filter(repair_shop__isnull=False)
        .values("repair_shop__id", "repair_shop__name")
        .annotate(
            total_repairs=Count("id"),
            open_repairs=Count("id", filter=Q(status__in=RepairRequest.OPEN_STATUSES)),
            completed_repairs=Count("id", filter=Q(status=RepairRequest.STATUS_COMPLETED)),
            total_cost=Sum("actual_cost"),
        )
        .order_by("-total_repairs", "repair_shop__name")
    )

    filter_summary = []
    if search_query:
        filter_summary.append(f"Search: {search_query}")
    if selected_type:
        filter_summary.append(f"Type: {selected_type.title()}")
    if selected_status:
        filter_summary.append(f"Status: {selected_status.replace('_', ' ').title()}")
    if selected_shop_obj:
        filter_summary.append(f"Repair Shop: {selected_shop_obj.name}")
    if date_from_str or date_to_str:
        filter_summary.append(f"Reported: {date_from_str or '...'} to {date_to_str or '...'}")

    return {
        "queryset": queryset,
        "summary": summary,
        "asset_breakdown": asset_breakdown,
        "shop_breakdown": shop_breakdown,
        "status_choices": RepairRequest.STATUS_CHOICES,
        "type_choices": RepairRequest.TYPE_CHOICES,
        "repair_shops": Vendor.objects.filter(
            Q(vendor_type__in=Vendor.REPAIR_SHOP_TYPES) | Q(repair_requests__isnull=False)
        )
        .distinct()
        .order_by("name"),
        "search_query": search_query,
        "selected_status": selected_status,
        "selected_type": selected_type,
        "selected_shop": selected_shop,
        "date_from": date_from_str,
        "date_to": date_to_str,
        "validation_errors": validation_errors,
        "filter_summary": filter_summary,
    }
