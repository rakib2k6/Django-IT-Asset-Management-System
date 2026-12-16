
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.contenttypes.models import ContentType
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import ProtectedError, Q
from django.shortcuts import render, redirect, get_object_or_404

from apps.activity_logs.models import AuditLog
from apps.activity_logs.services import (
    capture_model_snapshot,
    compute_field_changes,
    log_activity,
)
from apps.vendors.models import Vendor
from apps.warranty_repairs.models import WarrantyClaim

from .forms import AssetForm
from .models import Asset, AssetCategory

ASSET_AUDIT_FIELDS = (
    "asset_tag",
    "name",
    "category",
    "purchase",
    "brand",
    "model_number",
    "serial_number",
    "purchase_price",
    "status",
    "description",
)


@login_required
@permission_required("assets.view_asset", raise_exception=True)
def asset_list(request):
    assets = Asset.objects.select_related("category", "purchase", "purchase__vendor").all()

    # Search
    search_query = request.GET.get("q", "").strip()

    if search_query:
        assets = assets.filter(
            Q(asset_tag__icontains=search_query) |
            Q(name__icontains=search_query) |
            Q(brand__icontains=search_query) |
            Q(model_number__icontains=search_query) |
            Q(serial_number__icontains=search_query) |
            Q(purchase__vendor__name__icontains=search_query) |
            Q(purchase__invoice_number__icontains=search_query)
        )

    # Status Filter
    selected_status = request.GET.get("status", "").strip()
    valid_statuses = {choice[0] for choice in Asset.STATUS_CHOICES}

    if selected_status:
        if selected_status in valid_statuses:
            assets = assets.filter(status=selected_status)
        else:
            messages.warning(request, "Invalid asset status filter ignored.")
            selected_status = ""

    # Category Filter
    selected_category = request.GET.get("category", "").strip()

    if selected_category:
        if selected_category.isdigit():
            assets = assets.filter(category_id=int(selected_category))
        else:
            messages.warning(request, "Invalid category filter ignored.")
            selected_category = ""

    # Supplier / Vendor Filter
    selected_vendor = request.GET.get("vendor", "").strip()
    if selected_vendor:
        if selected_vendor.isdigit():
            assets = assets.filter(purchase__vendor_id=int(selected_vendor))
        else:
            messages.warning(request, "Invalid supplier filter ignored.")
            selected_vendor = ""

    categories = AssetCategory.objects.all()
    vendors = Vendor.objects.order_by("name")

    paginator = Paginator(assets, 15)
    page_obj = paginator.get_page(request.GET.get("page"))

    query_params = {}
    for key in ("q", "status", "category", "vendor"):
        val = request.GET.get(key, "").strip()
        if val:
            query_params[key] = val

    context = {
        "assets": page_obj,
        "page_obj": page_obj,
        "total_assets": paginator.count,
        "categories": categories,
        "vendors": vendors,
        "search_query": search_query,
        "selected_status": selected_status,
        "selected_category": selected_category,
        "selected_vendor": selected_vendor,
        "status_choices": Asset.STATUS_CHOICES,
        "filter_querystring": urlencode(query_params),
    }

    return render(request, "assets/asset_list.html", context)


@login_required
@permission_required("assets.add_asset", raise_exception=True)
def asset_create(request):
    if request.method == "POST":
        form = AssetForm(request.POST)

        if form.is_valid():
            with transaction.atomic():
                asset = form.save()
                log_activity(
                    user=request.user,
                    action=AuditLog.ACTION_CREATE,
                    module="Asset",
                    instance=asset,
                    description=f"Created asset {asset.asset_tag} ({asset.name}).",
                    changes={
                        field: {"old": None, "new": value}
                        for field, value in capture_model_snapshot(
                            asset, ASSET_AUDIT_FIELDS
                        ).items()
                        if value not in (None, "")
                    },
                    request=request,
                )
            messages.success(request, f"Asset '{asset.asset_tag}' created successfully.")
            return redirect("asset_list")
    else:
        form = AssetForm()

    context = {
        "form": form,
        "title": "Add New Asset",
    }

    return render(request, "assets/asset_form.html", context)


@login_required
@permission_required("assets.change_asset", raise_exception=True)
def asset_update(request, pk):
    if request.method == "POST":
        with transaction.atomic():
            asset = get_object_or_404(Asset.objects.select_for_update(), pk=pk)
            before_snapshot = capture_model_snapshot(asset, ASSET_AUDIT_FIELDS)
            form = AssetForm(request.POST, instance=asset)

            if form.is_valid():
                updated = form.save()
                diff = compute_field_changes(
                    before_snapshot, updated, ASSET_AUDIT_FIELDS
                )
                log_activity(
                    user=request.user,
                    action=AuditLog.ACTION_UPDATE,
                    module="Asset",
                    instance=updated,
                    description=f"Updated asset {updated.asset_tag} ({updated.name}).",
                    changes=diff,
                    request=request,
                )
                messages.success(request, f"Asset '{updated.asset_tag}' updated successfully.")
                return redirect("asset_list")
    else:
        asset = get_object_or_404(Asset, pk=pk)
        form = AssetForm(instance=asset)

    context = {
        "form": form,
        "title": "Update Asset",
        "asset": asset,
    }

    return render(request, "assets/asset_form.html", context)


@login_required
@permission_required("assets.delete_asset", raise_exception=True)
def asset_delete(request, pk):
    asset = get_object_or_404(Asset, pk=pk)

    if request.method == "POST":
        asset_tag = asset.asset_tag
        asset_repr = str(asset)
        asset_pk = asset.pk
        deleted_snapshot = {
            field: {"old": value, "new": None}
            for field, value in capture_model_snapshot(
                asset, ASSET_AUDIT_FIELDS
            ).items()
            if value not in (None, "")
        }
        try:
            with transaction.atomic():
                asset.delete()
                log_activity(
                    user=request.user,
                    action=AuditLog.ACTION_DELETE,
                    module="Asset",
                    instance=asset,
                    object_id=asset_pk,
                    object_repr=asset_repr,
                    description=f"Deleted asset {asset_repr}.",
                    changes=deleted_snapshot,
                    request=request,
                )
        except ProtectedError:
            messages.error(
                request,
                f"Cannot delete asset '{asset_tag}' because assignment or maintenance history exists. Mark it as Retired instead.",
            )
            return redirect("asset_list")

        messages.success(request, f"Asset '{asset_tag}' deleted successfully.")
        return redirect("asset_list")

    context = {
        "asset": asset,
        "title": "Delete Asset",
    }

    return render(request, "assets/asset_confirm_delete.html", context)


@login_required
@permission_required("assets.view_asset", raise_exception=True)
def asset_detail(request, pk):
    asset = get_object_or_404(
        Asset.objects.select_related("category", "purchase", "purchase__vendor"),
        pk=pk,
    )
    can_view_warranties = request.user.has_perm("warranty_repairs.view_assetwarranty")
    can_view_claims = request.user.has_perm("warranty_repairs.view_warrantyclaim")
    can_view_repairs = request.user.has_perm("warranty_repairs.view_repairrequest")
    can_view_assignments = request.user.has_perm("assignments.view_assignment")
    can_view_maintenance = request.user.has_perm("maintenance.view_maintenancerecord")
    can_view_helpdesk = request.user.is_superuser or request.user.has_perm("helpdesk.view_supportticket")
    can_view_audit = request.user.has_perm("activity_logs.view_auditlog")

    warranties = (
        asset.warranties.select_related("warranty_provider").order_by("-end_date", "-created_at")
        if can_view_warranties
        else []
    )
    warranty_claims = (
        WarrantyClaim.objects.filter(warranty__asset=asset)
        .select_related("warranty", "vendor", "repair_request")
        .order_by("-claim_date", "-created_at")
        if can_view_claims
        else []
    )
    assignments = (
        asset.assignments.select_related("employee").order_by("-assigned_date", "-created_at")
        if can_view_assignments
        else []
    )
    tickets = (
        asset.support_tickets.select_related("employee", "assigned_to").order_by("-created_at")
        if can_view_helpdesk
        else []
    )
    repairs = (
        asset.repair_requests.select_related("repair_shop", "employee", "ticket").order_by(
            "-reported_date", "-created_at"
        )
        if can_view_repairs
        else []
    )
    maintenance_records = (
        asset.maintenance_records.select_related("repair_request", "created_by").order_by(
            "-reported_date", "-created_at"
        )
        if can_view_maintenance
        else []
    )

    status_logs = []
    if can_view_audit:
        asset_ct = ContentType.objects.get_for_model(Asset)
        status_logs = list(
            AuditLog.objects.filter(
                Q(content_type=asset_ct, object_id=asset.pk)
                | Q(
                    module__in=("Assignment", "Maintenance", "RepairRequest", "Warranty", "WarrantyClaim"),
                    object_repr__icontains=asset.asset_tag,
                )
                | Q(
                    module__in=("Assignment", "Maintenance", "RepairRequest", "Warranty", "WarrantyClaim"),
                    description__icontains=asset.asset_tag,
                )
            )
            .select_related("user")
            .order_by("-created_at")[:30]
        )

    return render(
        request,
        "assets/asset_detail.html",
        {
            "asset": asset,
            "can_view_warranties": can_view_warranties,
            "can_view_claims": can_view_claims,
            "can_view_repairs": can_view_repairs,
            "can_view_assignments": can_view_assignments,
            "can_view_maintenance": can_view_maintenance,
            "can_view_helpdesk": can_view_helpdesk,
            "can_view_audit": can_view_audit,
            "warranties": warranties,
            "warranty_claims": warranty_claims,
            "assignments": assignments,
            "tickets": tickets,
            "repairs": repairs,
            "maintenance_records": maintenance_records,
            "status_logs": status_logs,
        },
    )


