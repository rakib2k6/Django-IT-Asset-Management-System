import os
from datetime import timedelta
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, ProtectedError, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.activity_logs.models import AuditLog
from apps.activity_logs.services import (
    capture_model_snapshot,
    compute_field_changes,
    log_activity,
)
from apps.assets.models import Asset

from .forms import AssetWarrantyForm
from .models import AssetWarranty

WARRANTY_AUDIT_FIELDS = (
    "asset",
    "warranty_provider",
    "warranty_number",
    "warranty_type",
    "start_date",
    "end_date",
    "status",
    "coverage_details",
    "notes",
)


def _build_querystring(params, exclude=("page",)):
    cleaned = {}
    for key, value in params.items():
        if key in exclude:
            continue
        if value is not None and str(value).strip() != "":
            cleaned[key] = str(value).strip()
    return urlencode(cleaned)


@login_required
@permission_required("warranty_repairs.view_assetwarranty", raise_exception=True)
def warranty_list(request):
    today = timezone.localdate()
    in_30_days = today + timedelta(days=30)
    in_60_days = today + timedelta(days=60)
    in_90_days = today + timedelta(days=90)

    warranties = AssetWarranty.objects.select_related(
        "asset",
        "asset__category",
        "warranty_provider",
        "created_by",
    ).all()

    search_query = (request.GET.get("q") or "").strip()
    if search_query:
        warranties = warranties.filter(
            Q(asset__asset_tag__icontains=search_query)
            | Q(asset__name__icontains=search_query)
            | Q(warranty_number__icontains=search_query)
            | Q(warranty_provider__name__icontains=search_query)
            | Q(coverage_details__icontains=search_query)
        )

    selected_status = (request.GET.get("status") or "").strip().lower()
    valid_status_filters = {
        "active",
        "expiring_30",
        "expiring_60",
        "expiring_90",
        "expired",
        "claimed",
        "cancelled",
    }
    if selected_status:
        if selected_status not in valid_status_filters:
            messages.warning(request, "Invalid warranty status filter ignored.")
            selected_status = ""
        elif selected_status == "active":
            warranties = warranties.filter(
                status=AssetWarranty.STATUS_ACTIVE,
                end_date__gte=today,
            )
        elif selected_status == "expiring_30":
            warranties = warranties.filter(
                status=AssetWarranty.STATUS_ACTIVE,
                end_date__range=(today, in_30_days),
            )
        elif selected_status == "expiring_60":
            warranties = warranties.filter(
                status=AssetWarranty.STATUS_ACTIVE,
                end_date__range=(today, in_60_days),
            )
        elif selected_status == "expiring_90":
            warranties = warranties.filter(
                status=AssetWarranty.STATUS_ACTIVE,
                end_date__range=(today, in_90_days),
            )
        elif selected_status == "expired":
            warranties = warranties.filter(
                Q(status=AssetWarranty.STATUS_EXPIRED)
                | Q(status=AssetWarranty.STATUS_ACTIVE, end_date__lt=today)
            )
        else:
            warranties = warranties.filter(status=selected_status)

    selected_type = (request.GET.get("warranty_type") or "").strip().lower()
    valid_types = {c[0] for c in AssetWarranty.TYPE_CHOICES}
    if selected_type:
        if selected_type in valid_types:
            warranties = warranties.filter(warranty_type=selected_type)
        else:
            messages.warning(request, "Invalid warranty type filter ignored.")
            selected_type = ""

    selected_asset = (request.GET.get("asset") or "").strip()
    if selected_asset:
        if selected_asset.isdigit():
            warranties = warranties.filter(asset_id=int(selected_asset))
        else:
            messages.warning(request, "Invalid asset filter ignored.")
            selected_asset = ""

    warranties = warranties.order_by("end_date", "-created_at")

    summary = AssetWarranty.objects.aggregate(
        total=Count("id"),
        active=Count(
            "id",
            filter=Q(status=AssetWarranty.STATUS_ACTIVE, end_date__gte=today),
        ),
        expiring_soon=Count(
            "id",
            filter=Q(
                status=AssetWarranty.STATUS_ACTIVE,
                end_date__range=(today, in_30_days),
            ),
        ),
        expired=Count(
            "id",
            filter=Q(status=AssetWarranty.STATUS_EXPIRED)
            | Q(status=AssetWarranty.STATUS_ACTIVE, end_date__lt=today),
        ),
    )

    paginator = Paginator(warranties, 15)
    page_obj = paginator.get_page(request.GET.get("page"))

    context = {
        "warranties": page_obj.object_list,
        "page_obj": page_obj,
        "summary": summary,
        "assets": Asset.objects.order_by("asset_tag"),
        "type_choices": AssetWarranty.TYPE_CHOICES,
        "search_query": search_query,
        "selected_status": selected_status,
        "selected_type": selected_type,
        "selected_asset": selected_asset,
        "filter_querystring": _build_querystring(request.GET),
    }
    return render(request, "warranty_repairs/warranty_list.html", context)


@login_required
@permission_required("warranty_repairs.add_assetwarranty", raise_exception=True)
def warranty_create(request):
    initial = {}
    asset_param = request.GET.get("asset")
    if asset_param and asset_param.isdigit():
        asset_obj = Asset.objects.filter(pk=int(asset_param)).select_related(
            "purchase", "purchase__vendor"
        ).first()
        if asset_obj:
            initial["asset"] = asset_obj.pk
            if asset_obj.purchase_id:
                initial["warranty_provider"] = asset_obj.purchase.vendor_id
                initial["start_date"] = asset_obj.purchase.purchase_date

    if request.method == "POST":
        form = AssetWarrantyForm(request.POST, request.FILES)
        if form.is_valid():
            with transaction.atomic():
                warranty = form.save(commit=False)
                warranty.created_by = request.user
                warranty.save()
                changes = {
                    field: {"old": None, "new": value}
                    for field, value in capture_model_snapshot(
                        warranty, WARRANTY_AUDIT_FIELDS
                    ).items()
                    if value not in (None, "")
                }
                log_activity(
                    user=request.user,
                    action=AuditLog.ACTION_CREATE,
                    module="Warranty",
                    instance=warranty,
                    description=f"Registered warranty for asset {warranty.asset.asset_tag} ({warranty.get_warranty_type_display()}).",
                    changes=changes,
                    request=request,
                )
            messages.success(
                request,
                f"Warranty registered for asset '{warranty.asset.asset_tag}'.",
            )
            return redirect("warranty_repairs:warranty_detail", pk=warranty.pk)
    else:
        form = AssetWarrantyForm(initial=initial)

    return render(
        request,
        "warranty_repairs/warranty_form.html",
        {
            "form": form,
            "title": "Add Asset Warranty",
            "submit_label": "Save Warranty",
            "is_create": True,
        },
    )


@login_required
@permission_required("warranty_repairs.view_assetwarranty", raise_exception=True)
def warranty_detail(request, pk):
    warranty = get_object_or_404(
        AssetWarranty.objects.select_related(
            "asset",
            "asset__category",
            "warranty_provider",
            "created_by",
        ),
        pk=pk,
    )
    asset_warranties = (
        AssetWarranty.objects.filter(asset=warranty.asset)
        .select_related("warranty_provider")
        .order_by("-end_date", "-created_at")
    )
    return render(
        request,
        "warranty_repairs/warranty_detail.html",
        {
            "warranty": warranty,
            "asset_warranties": asset_warranties,
            "document_name": os.path.basename(warranty.document.name) if warranty.document else "",
        },
    )


@login_required
@permission_required("warranty_repairs.change_assetwarranty", raise_exception=True)
def warranty_update(request, pk):
    warranty = get_object_or_404(
        AssetWarranty.objects.select_related("asset", "warranty_provider"),
        pk=pk,
    )

    if request.method == "POST":
        before_snapshot = capture_model_snapshot(warranty, WARRANTY_AUDIT_FIELDS)
        form = AssetWarrantyForm(request.POST, request.FILES, instance=warranty)
        if form.is_valid():
            with transaction.atomic():
                updated = form.save()
                diff = compute_field_changes(
                    before_snapshot, updated, WARRANTY_AUDIT_FIELDS
                )
                log_activity(
                    user=request.user,
                    action=AuditLog.ACTION_UPDATE,
                    module="Warranty",
                    instance=updated,
                    description=f"Updated warranty for asset {updated.asset.asset_tag}.",
                    changes=diff,
                    request=request,
                )
            messages.success(
                request,
                f"Warranty for '{updated.asset.asset_tag}' updated successfully.",
            )
            return redirect("warranty_repairs:warranty_detail", pk=updated.pk)
    else:
        form = AssetWarrantyForm(instance=warranty)

    return render(
        request,
        "warranty_repairs/warranty_form.html",
        {
            "form": form,
            "warranty": warranty,
            "title": f"Edit Warranty: {warranty.asset.asset_tag}",
            "submit_label": "Save Changes",
            "is_create": False,
        },
    )


@login_required
@permission_required("warranty_repairs.delete_assetwarranty", raise_exception=True)
def warranty_delete(request, pk):
    warranty = get_object_or_404(
        AssetWarranty.objects.select_related("asset", "warranty_provider"),
        pk=pk,
    )

    if request.method == "POST":
        w_repr = str(warranty)
        w_pk = warranty.pk
        deleted_snapshot = {
            field: {"old": value, "new": None}
            for field, value in capture_model_snapshot(
                warranty, WARRANTY_AUDIT_FIELDS
            ).items()
            if value not in (None, "")
        }
        try:
            with transaction.atomic():
                warranty.delete()
                log_activity(
                    user=request.user,
                    action=AuditLog.ACTION_DELETE,
                    module="Warranty",
                    instance=warranty,
                    object_id=w_pk,
                    object_repr=w_repr,
                    description=f"Deleted warranty '{w_repr}'.",
                    changes=deleted_snapshot,
                    request=request,
                )
        except ProtectedError:
            messages.error(
                request,
                f"Cannot delete warranty '{w_repr}' because warranty claim records exist.",
            )
            return redirect("warranty_repairs:warranty_detail", pk=warranty.pk)

        messages.success(request, f"Warranty '{w_repr}' deleted successfully.")
        return redirect("warranty_repairs:warranty_list")

    return render(
        request,
        "warranty_repairs/warranty_confirm_delete.html",
        {"warranty": warranty},
    )


@login_required
@permission_required("warranty_repairs.view_assetwarranty", raise_exception=True)
def warranty_document_download(request, pk):
    warranty = get_object_or_404(AssetWarranty, pk=pk)
    if not warranty.document or not warranty.document.storage.exists(warranty.document.name):
        raise Http404("Warranty document not found.")

    filename = os.path.basename(warranty.document.name)
    return FileResponse(
        warranty.document.open("rb"),
        as_attachment=True,
        filename=filename,
    )
