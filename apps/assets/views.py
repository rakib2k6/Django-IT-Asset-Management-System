
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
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

    context = {
        "assets": assets,
        "total_assets": assets.count(),
        "categories": categories,
        "vendors": vendors,
        "search_query": search_query,
        "selected_status": selected_status,
        "selected_category": selected_category,
        "selected_vendor": selected_vendor,
        "status_choices": Asset.STATUS_CHOICES,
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
    asset = get_object_or_404(Asset, pk=pk)

    if request.method == "POST":
        before_snapshot = capture_model_snapshot(asset, ASSET_AUDIT_FIELDS)
        form = AssetForm(request.POST, instance=asset)

        if form.is_valid():
            with transaction.atomic():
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
    can_view_assignments = request.user.has_perm("assignments.view_assignment")

    warranties = (
        asset.warranties.select_related("warranty_provider").order_by("-end_date", "-created_at")
        if can_view_warranties
        else []
    )
    assignments = (
        asset.assignments.select_related("employee").order_by("-assigned_date", "-created_at")
        if can_view_assignments
        else []
    )

    return render(
        request,
        "assets/asset_detail.html",
        {
            "asset": asset,
            "can_view_warranties": can_view_warranties,
            "can_view_assignments": can_view_assignments,
            "warranties": warranties,
            "assignments": assignments,
        },
    )


