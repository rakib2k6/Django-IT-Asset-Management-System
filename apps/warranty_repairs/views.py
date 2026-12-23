from decimal import Decimal, InvalidOperation
import os
from datetime import timedelta
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, ProtectedError, Q, Sum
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
from apps.helpdesk.models import SupportTicket
from apps.maintenance.models import MaintenanceRecord
from apps.vendors.models import Vendor

from .forms import (
    AssetWarrantyForm,
    RepairRequestForm,
    WarrantyClaimCreateForm,
    WarrantyClaimUpdateForm,
)
from .models import AssetWarranty, RepairRequest, WarrantyClaim
from .services import (
    REPAIR_AUDIT_FIELDS,
    create_repair_request_atomic,
    transition_repair_status_atomic,
    update_repair_request_atomic,
)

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

CLAIM_AUDIT_FIELDS = (
    "claim_number",
    "warranty",
    "repair_request",
    "vendor",
    "claim_date",
    "claim_status",
    "claim_amount",
    "resolved_date",
    "resolution_notes",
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
    claims = (
        warranty.claims.select_related("vendor", "created_by")
        .order_by("-claim_date", "-created_at")
        if request.user.has_perm("warranty_repairs.view_warrantyclaim")
        else []
    )
    return render(
        request,
        "warranty_repairs/warranty_detail.html",
        {
            "warranty": warranty,
            "asset_warranties": asset_warranties,
            "claims": claims,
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


# ==========================================================
# WARRANTY CLAIM MANAGEMENT (Sprint 3)
# ==========================================================


@login_required
@permission_required("warranty_repairs.view_warrantyclaim", raise_exception=True)
def claim_list(request):
    claims = WarrantyClaim.objects.select_related(
        "warranty",
        "warranty__asset",
        "vendor",
        "created_by",
    ).all()

    search_query = (request.GET.get("q") or "").strip()
    if search_query:
        claims = claims.filter(
            Q(claim_number__icontains=search_query)
            | Q(warranty__asset__asset_tag__icontains=search_query)
            | Q(warranty__asset__name__icontains=search_query)
            | Q(warranty__warranty_number__icontains=search_query)
            | Q(vendor__name__icontains=search_query)
        )

    selected_status = (request.GET.get("claim_status") or "").strip().lower()
    valid_statuses = {c[0] for c in WarrantyClaim.STATUS_CHOICES}
    if selected_status:
        if selected_status in valid_statuses:
            claims = claims.filter(claim_status=selected_status)
        else:
            messages.warning(request, "Invalid claim status filter ignored.")
            selected_status = ""

    selected_warranty = (request.GET.get("warranty") or "").strip()
    if selected_warranty:
        if selected_warranty.isdigit():
            claims = claims.filter(warranty_id=int(selected_warranty))
        else:
            messages.warning(request, "Invalid warranty filter ignored.")
            selected_warranty = ""

    claims = claims.order_by("-claim_date", "-created_at")

    summary = WarrantyClaim.objects.aggregate(
        total=Count("id"),
        pending=Count(
            "id",
            filter=Q(claim_status__in=WarrantyClaim.PENDING_STATUSES),
        ),
        approved=Count("id", filter=Q(claim_status=WarrantyClaim.STATUS_APPROVED)),
        completed=Count("id", filter=Q(claim_status=WarrantyClaim.STATUS_COMPLETED)),
        rejected=Count("id", filter=Q(claim_status=WarrantyClaim.STATUS_REJECTED)),
    )

    paginator = Paginator(claims, 15)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "warranty_repairs/claim_list.html",
        {
            "claims": page_obj.object_list,
            "page_obj": page_obj,
            "summary": summary,
            "status_choices": WarrantyClaim.STATUS_CHOICES,
            "search_query": search_query,
            "selected_status": selected_status,
            "selected_warranty": selected_warranty,
            "filter_querystring": _build_querystring(request.GET),
        },
    )


@login_required
@permission_required("warranty_repairs.add_warrantyclaim", raise_exception=True)
def claim_create(request):
    today = timezone.localdate()
    initial = {}
    prefilled_warranty = None
    prefilled_repair = None
    scoped_asset_id = None

    warranty_param = (request.GET.get("warranty") or "").strip()
    if warranty_param:
        if warranty_param.isdigit():
            w_obj = (
                AssetWarranty.objects.select_related("asset", "warranty_provider")
                .filter(pk=int(warranty_param))
                .first()
            )
            if w_obj:
                if w_obj.status == AssetWarranty.STATUS_CANCELLED or w_obj.effective_status == AssetWarranty.STATUS_EXPIRED:
                    messages.warning(
                        request,
                        "Selected warranty is expired or cancelled and cannot be claimed.",
                    )
                else:
                    prefilled_warranty = w_obj
                    scoped_asset_id = w_obj.asset_id
                    initial["warranty"] = w_obj.pk
                    if w_obj.warranty_provider_id:
                        initial["vendor"] = w_obj.warranty_provider_id
            else:
                messages.warning(request, "Requested warranty was not found.")
        else:
            messages.warning(request, "Invalid warranty parameter ignored.")

    repair_param = (request.GET.get("repair_request") or "").strip()
    if repair_param:
        if repair_param.isdigit():
            rep_obj = (
                RepairRequest.objects.select_related("asset", "warranty", "warranty__warranty_provider")
                .filter(pk=int(repair_param))
                .first()
            )
            if rep_obj:
                if prefilled_warranty and prefilled_warranty.asset_id != rep_obj.asset_id:
                    messages.warning(
                        request,
                        "Selected repair request belongs to a different asset than the selected warranty.",
                    )
                else:
                    prefilled_repair = rep_obj
                    scoped_asset_id = rep_obj.asset_id
                    initial["repair_request"] = rep_obj.pk
                    initial.setdefault("description", rep_obj.problem_description)
                    if rep_obj.estimated_cost is not None:
                        initial.setdefault("claim_amount", rep_obj.estimated_cost)
                    if not prefilled_warranty:
                        candidate_w = None
                        if (
                            rep_obj.warranty_id
                            and rep_obj.warranty.status in (AssetWarranty.STATUS_ACTIVE, AssetWarranty.STATUS_CLAIMED)
                            and rep_obj.warranty.end_date >= today
                        ):
                            candidate_w = rep_obj.warranty
                        else:
                            candidate_w = (
                                AssetWarranty.objects.filter(
                                    asset_id=rep_obj.asset_id,
                                    status__in=(AssetWarranty.STATUS_ACTIVE, AssetWarranty.STATUS_CLAIMED),
                                    end_date__gte=today,
                                )
                                .select_related("asset", "warranty_provider")
                                .order_by("-end_date", "-created_at")
                                .first()
                            )
                        if candidate_w:
                            prefilled_warranty = candidate_w
                            initial["warranty"] = candidate_w.pk
                            if candidate_w.warranty_provider_id:
                                initial["vendor"] = candidate_w.warranty_provider_id
            else:
                messages.warning(request, "Requested repair record was not found.")
        else:
            messages.warning(request, "Invalid repair request parameter ignored.")

    if request.method == "POST":
        form = WarrantyClaimCreateForm(request.POST)
        if form.is_valid():
            try:
                with transaction.atomic():
                    claim = form.save(commit=False)
                    if not claim.vendor_id and claim.warranty.warranty_provider_id:
                        claim.vendor = claim.warranty.warranty_provider
                    claim.created_by = request.user
                    claim.full_clean()
                    claim.save()
                    changes = {
                        field: {"old": None, "new": value}
                        for field, value in capture_model_snapshot(
                            claim, CLAIM_AUDIT_FIELDS
                        ).items()
                        if value not in (None, "")
                    }
                    log_activity(
                        user=request.user,
                        action=AuditLog.ACTION_CREATE,
                        module="WarrantyClaim",
                        instance=claim,
                        description=f"Filed warranty claim {claim.claim_number} for {claim.warranty.asset.asset_tag}.",
                        changes=changes,
                        request=request,
                    )
            except ValidationError as exc:
                if hasattr(exc, "message_dict"):
                    for field, msgs in exc.message_dict.items():
                        for msg in msgs:
                            form.add_error(field if field in form.fields else None, msg)
                else:
                    form.add_error(None, exc.messages)
            else:
                messages.success(
                    request,
                    f"Warranty claim {claim.claim_number} created successfully.",
                )
                return redirect("warranty_repairs:claim_detail", pk=claim.pk)
    else:
        form = WarrantyClaimCreateForm(initial=initial, asset_id=scoped_asset_id)

    return render(
        request,
        "warranty_repairs/claim_form.html",
        {
            "form": form,
            "title": "Create Warranty Claim",
            "submit_label": "Save Claim",
            "is_create": True,
            "prefilled_warranty": prefilled_warranty,
            "prefilled_repair": prefilled_repair,
        },
    )


@login_required
@permission_required("warranty_repairs.view_warrantyclaim", raise_exception=True)
def claim_detail(request, pk):
    claim = get_object_or_404(
        WarrantyClaim.objects.select_related(
            "warranty",
            "warranty__asset",
            "warranty__warranty_provider",
            "vendor",
            "created_by",
        ),
        pk=pk,
    )

    if request.method == "POST" and request.user.has_perm("warranty_repairs.change_warrantyclaim"):
        target_status = (request.POST.get("target_status") or "").strip().lower()
        notes_input = (request.POST.get("resolution_notes") or "").strip()
        allowed = WarrantyClaim.ALLOWED_TRANSITIONS.get(claim.claim_status, set())

        if target_status not in allowed or target_status == claim.claim_status:
            messages.error(request, "Invalid warranty claim status transition.")
        elif claim.is_closed:
            messages.error(request, "This warranty claim is already closed.")
        else:
            with transaction.atomic():
                locked_claim = WarrantyClaim.objects.select_for_update().get(pk=claim.pk)
                before_snapshot = capture_model_snapshot(locked_claim, CLAIM_AUDIT_FIELDS)
                locked_claim.claim_status = target_status
                if notes_input:
                    locked_claim.resolution_notes = notes_input
                if target_status in (
                    WarrantyClaim.STATUS_COMPLETED,
                    WarrantyClaim.STATUS_REJECTED,
                ) and not locked_claim.resolved_date:
                    locked_claim.resolved_date = max(
                        timezone.localdate(), locked_claim.claim_date
                    )
                locked_claim.full_clean()
                locked_claim.save()

                diff = compute_field_changes(
                    before_snapshot, locked_claim, CLAIM_AUDIT_FIELDS
                )
                log_activity(
                    user=request.user,
                    action=AuditLog.ACTION_UPDATE,
                    module="WarrantyClaim",
                    instance=locked_claim,
                    description=f"Updated claim {locked_claim.claim_number} status to {locked_claim.get_claim_status_display()}.",
                    changes=diff,
                    request=request,
                )
            messages.success(
                request,
                f"Claim {claim.claim_number} marked as {locked_claim.get_claim_status_display()}.",
            )
            return redirect("warranty_repairs:claim_detail", pk=claim.pk)

    allowed_targets = [
        (val, label)
        for val, label in WarrantyClaim.STATUS_CHOICES
        if val in WarrantyClaim.ALLOWED_TRANSITIONS.get(claim.claim_status, set())
        and val != claim.claim_status
    ]
    return render(
        request,
        "warranty_repairs/claim_detail.html",
        {
            "claim": claim,
            "allowed_targets": allowed_targets,
        },
    )


@login_required
@permission_required("warranty_repairs.change_warrantyclaim", raise_exception=True)
def claim_update(request, pk):
    claim = get_object_or_404(
        WarrantyClaim.objects.select_related("warranty", "warranty__asset", "vendor"),
        pk=pk,
    )
    if claim.is_closed:
        messages.error(
            request,
            f"Claim {claim.claim_number} is {claim.get_claim_status_display()} and cannot be edited.",
        )
        return redirect("warranty_repairs:claim_detail", pk=claim.pk)

    if request.method == "POST":
        before_snapshot = capture_model_snapshot(claim, CLAIM_AUDIT_FIELDS)
        form = WarrantyClaimUpdateForm(request.POST, instance=claim)
        if form.is_valid():
            with transaction.atomic():
                updated = form.save()
                diff = compute_field_changes(
                    before_snapshot, updated, CLAIM_AUDIT_FIELDS
                )
                log_activity(
                    user=request.user,
                    action=AuditLog.ACTION_UPDATE,
                    module="WarrantyClaim",
                    instance=updated,
                    description=f"Updated warranty claim {updated.claim_number}.",
                    changes=diff,
                    request=request,
                )
            messages.success(request, f"Warranty claim {updated.claim_number} updated.")
            return redirect("warranty_repairs:claim_detail", pk=updated.pk)
    else:
        form = WarrantyClaimUpdateForm(instance=claim)

    return render(
        request,
        "warranty_repairs/claim_form.html",
        {
            "form": form,
            "claim": claim,
            "title": f"Edit Claim: {claim.claim_number}",
            "submit_label": "Save Changes",
            "is_create": False,
        },
    )


# ==========================================================
# REPAIR MANAGEMENT & REPAIR HISTORY (Sprint 4)
# ==========================================================


@login_required
@permission_required("warranty_repairs.view_repairrequest", raise_exception=True)
def repair_list(request):
    repairs = RepairRequest.objects.select_related(
        "asset",
        "asset__category",
        "employee",
        "ticket",
        "repair_shop",
        "assigned_technician",
        "warranty",
        "created_by",
    ).all()

    search_query = (request.GET.get("q") or "").strip()
    if search_query:
        repairs = repairs.filter(
            Q(repair_number__icontains=search_query)
            | Q(asset__asset_tag__icontains=search_query)
            | Q(asset__name__icontains=search_query)
            | Q(repair_shop__name__icontains=search_query)
            | Q(ticket__ticket_id__icontains=search_query)
            | Q(problem_description__icontains=search_query)
        )

    selected_status = (request.GET.get("status") or "").strip().lower()
    valid_statuses = {c[0] for c in RepairRequest.STATUS_CHOICES}
    if selected_status:
        if selected_status in valid_statuses:
            repairs = repairs.filter(status=selected_status)
        else:
            messages.warning(request, "Invalid repair status filter ignored.")
            selected_status = ""

    selected_type = (request.GET.get("repair_type") or "").strip().lower()
    valid_types = {c[0] for c in RepairRequest.TYPE_CHOICES}
    if selected_type:
        if selected_type in valid_types:
            repairs = repairs.filter(repair_type=selected_type)
        else:
            messages.warning(request, "Invalid repair type filter ignored.")
            selected_type = ""

    selected_shop = (request.GET.get("repair_shop") or "").strip()
    if selected_shop:
        if selected_shop.isdigit():
            repairs = repairs.filter(repair_shop_id=int(selected_shop))
        else:
            messages.warning(request, "Invalid repair shop filter ignored.")
            selected_shop = ""

    repairs = repairs.order_by("-reported_date", "-created_at")

    summary = RepairRequest.objects.aggregate(
        total=Count("id"),
        open_count=Count("id", filter=Q(status__in=RepairRequest.OPEN_STATUSES)),
        completed=Count("id", filter=Q(status=RepairRequest.STATUS_COMPLETED)),
        cancelled=Count("id", filter=Q(status=RepairRequest.STATUS_CANCELLED)),
        total_actual_cost=Sum("actual_cost"),
    )

    paginator = Paginator(repairs, 15)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "warranty_repairs/repair_list.html",
        {
            "repairs": page_obj.object_list,
            "page_obj": page_obj,
            "summary": summary,
            "status_choices": RepairRequest.STATUS_CHOICES,
            "type_choices": RepairRequest.TYPE_CHOICES,
            "repair_shops": Vendor.objects.filter(
                vendor_type__in=Vendor.REPAIR_SHOP_TYPES
            ).order_by("name"),
            "search_query": search_query,
            "selected_status": selected_status,
            "selected_type": selected_type,
            "selected_shop": selected_shop,
            "filter_querystring": _build_querystring(request.GET),
        },
    )


@login_required
@permission_required("warranty_repairs.add_repairrequest", raise_exception=True)
def repair_create(request):
    today = timezone.localdate()
    initial = {}
    prefilled_asset = None
    prefilled_ticket = None
    prefilled_warranty = None
    active_warranties = []

    asset_param = (request.GET.get("asset") or "").strip()
    ticket_param = (request.GET.get("ticket") or "").strip()
    employee_param = (request.GET.get("employee") or "").strip()
    warranty_param = (request.GET.get("warranty") or "").strip()

    if asset_param:
        if asset_param.isdigit():
            prefilled_asset = Asset.objects.select_related("category").filter(pk=int(asset_param)).first()
            if prefilled_asset:
                initial["asset"] = prefilled_asset.pk
            else:
                messages.warning(request, "Requested asset was not found.")
        else:
            messages.warning(request, "Invalid asset parameter ignored.")

    if employee_param:
        if employee_param.isdigit():
            from apps.employees.models import Employee

            emp_obj = Employee.objects.filter(pk=int(employee_param)).first()
            if emp_obj:
                initial["employee"] = emp_obj.pk
            else:
                messages.warning(request, "Requested employee was not found.")
        else:
            messages.warning(request, "Invalid employee parameter ignored.")

    if ticket_param:
        if ticket_param.isdigit():
            ticket_obj = (
                SupportTicket.objects.select_related("asset", "asset__category", "employee")
                .filter(pk=int(ticket_param))
                .first()
            )
            if ticket_obj:
                if prefilled_asset and ticket_obj.asset_id and ticket_obj.asset_id != prefilled_asset.pk:
                    messages.warning(
                        request,
                        "Selected Helpdesk ticket belongs to a different asset and was not linked.",
                    )
                else:
                    prefilled_ticket = ticket_obj
                    initial["ticket"] = ticket_obj.pk
                    initial["employee"] = ticket_obj.employee_id
                    if ticket_obj.asset_id and not prefilled_asset:
                        prefilled_asset = ticket_obj.asset
                        initial["asset"] = ticket_obj.asset_id
                    if ticket_obj.priority in dict(RepairRequest.PRIORITY_CHOICES):
                        initial["priority"] = ticket_obj.priority
                    initial["problem_description"] = f"{ticket_obj.title}\n\n{ticket_obj.description}".strip()
            else:
                messages.warning(request, "Requested Helpdesk ticket was not found.")
        else:
            messages.warning(request, "Invalid ticket parameter ignored.")

    if prefilled_asset:
        active_warranties = list(
            AssetWarranty.objects.filter(
                asset_id=prefilled_asset.pk,
                status__in=(AssetWarranty.STATUS_ACTIVE, AssetWarranty.STATUS_CLAIMED),
                end_date__gte=today,
            )
            .select_related("warranty_provider")
            .order_by("-end_date", "-created_at")
        )

    if warranty_param:
        if warranty_param.isdigit():
            w_obj = (
                AssetWarranty.objects.select_related("asset", "warranty_provider")
                .filter(pk=int(warranty_param))
                .first()
            )
            if w_obj:
                if prefilled_asset and w_obj.asset_id != prefilled_asset.pk:
                    messages.warning(
                        request,
                        "Selected warranty belongs to a different asset and was not linked.",
                    )
                else:
                    prefilled_warranty = w_obj
                    initial["warranty"] = w_obj.pk
                    if not prefilled_asset:
                        prefilled_asset = w_obj.asset
                        initial["asset"] = w_obj.asset_id
                        active_warranties = list(
                            AssetWarranty.objects.filter(
                                asset_id=prefilled_asset.pk,
                                status__in=(AssetWarranty.STATUS_ACTIVE, AssetWarranty.STATUS_CLAIMED),
                                end_date__gte=today,
                            )
                            .select_related("warranty_provider")
                            .order_by("-end_date", "-created_at")
                        )
            else:
                messages.warning(request, "Requested warranty was not found.")
        else:
            messages.warning(request, "Invalid warranty parameter ignored.")
    elif active_warranties:
        prefilled_warranty = active_warranties[0]
        initial["warranty"] = prefilled_warranty.pk

    if request.method == "POST":
        form = RepairRequestForm(request.POST)
        if form.is_valid():
            try:
                repair = create_repair_request_atomic(
                    form, user=request.user, request=request
                )
            except ValidationError as exc:
                if hasattr(exc, "message_dict"):
                    for field, msgs in exc.message_dict.items():
                        for msg in msgs:
                            form.add_error(field if field in form.fields else None, msg)
                else:
                    form.add_error(None, exc.messages)
            else:
                messages.success(
                    request,
                    f"Repair request {repair.repair_number} created for '{repair.asset.asset_tag}'.",
                )
                return redirect("warranty_repairs:repair_detail", pk=repair.pk)
    else:
        form = RepairRequestForm(initial=initial)

    return render(
        request,
        "warranty_repairs/repair_form.html",
        {
            "form": form,
            "title": "Create Repair Request",
            "submit_label": "Save Repair Request",
            "is_create": True,
            "prefilled_asset": prefilled_asset,
            "prefilled_ticket": prefilled_ticket,
            "prefilled_warranty": prefilled_warranty,
            "active_warranties": active_warranties,
        },
    )


@login_required
@permission_required("warranty_repairs.view_repairrequest", raise_exception=True)
def repair_detail(request, pk):
    repair = get_object_or_404(
        RepairRequest.objects.select_related(
            "asset",
            "asset__category",
            "employee",
            "ticket",
            "repair_shop",
            "assigned_technician",
            "warranty",
            "created_by",
        ),
        pk=pk,
    )

    if request.method == "POST" and request.user.has_perm("warranty_repairs.change_repairrequest"):
        target_status = (request.POST.get("target_status") or "").strip().lower()
        notes_input = (request.POST.get("resolution_notes") or "").strip()
        diagnosis_input = request.POST.get("diagnosis")
        work_input = request.POST.get("work_performed")
        parts_input = request.POST.get("parts_used")
        ready_for_use_val = None
        if target_status == RepairRequest.STATUS_COMPLETED:
            ready_for_use_val = request.POST.get("ready_for_use") in ("1", "true", "on", "yes")
        raw_cost = (request.POST.get("actual_cost") or "").strip()
        parsed_cost = None
        cost_error = None
        if raw_cost:
            try:
                parsed_cost = Decimal(raw_cost)
                if parsed_cost < 0:
                    cost_error = "Actual cost cannot be negative."
            except (InvalidOperation, ValueError):
                cost_error = "Enter a valid numeric actual cost."

        if cost_error:
            messages.error(request, cost_error)
        else:
            try:
                updated = transition_repair_status_atomic(
                    repair.pk,
                    target_status,
                    resolution_notes=notes_input,
                    actual_cost=parsed_cost,
                    ready_for_use=ready_for_use_val,
                    diagnosis=diagnosis_input,
                    work_performed=work_input,
                    parts_used=parts_input,
                    user=request.user,
                    request=request,
                )
            except ValidationError as exc:
                messages.error(request, "; ".join(exc.messages))
            else:
                messages.success(
                    request,
                    f"Repair {updated.repair_number} marked as {updated.get_status_display()}.",
                )
                return redirect("warranty_repairs:repair_detail", pk=repair.pk)

    allowed_values = RepairRequest.ALLOWED_TRANSITIONS.get(repair.status, set())
    if repair.repair_type == RepairRequest.TYPE_INTERNAL:
        allowed_values = allowed_values - {
            RepairRequest.STATUS_SENT_TO_SHOP,
            RepairRequest.STATUS_RETURNED_FROM_SHOP,
        }
    allowed_targets = [
        (val, label)
        for val, label in RepairRequest.STATUS_CHOICES
        if val in allowed_values and val != repair.status
    ]
    linked_claims = (
        repair.warranty_claims.select_related("warranty", "vendor").order_by("-claim_date")
        if request.user.has_perm("warranty_repairs.view_warrantyclaim")
        else []
    )
    linked_maintenance = (
        repair.maintenance_records.select_related("created_by").order_by("-reported_date")
        if hasattr(repair, "maintenance_records") and request.user.has_perm("maintenance.view_maintenancerecord")
        else []
    )

    can_complete = any(val == RepairRequest.STATUS_COMPLETED for val, _ in allowed_targets)
    today = timezone.localdate()
    active_asset_warranties = (
        list(
            AssetWarranty.objects.filter(
                asset_id=repair.asset_id,
                status__in=(AssetWarranty.STATUS_ACTIVE, AssetWarranty.STATUS_CLAIMED),
                end_date__gte=today,
            )
            .select_related("warranty_provider")
            .order_by("-end_date", "-created_at")
        )
        if (
            request.user.has_perm("warranty_repairs.view_assetwarranty")
            or request.user.has_perm("warranty_repairs.add_warrantyclaim")
        )
        else []
    )
    claim_warranty = None
    if repair.warranty_id and repair.warranty.status in (AssetWarranty.STATUS_ACTIVE, AssetWarranty.STATUS_CLAIMED) and repair.warranty.end_date >= today:
        claim_warranty = repair.warranty
    elif active_asset_warranties:
        claim_warranty = active_asset_warranties[0]

    return render(
        request,
        "warranty_repairs/repair_detail.html",
        {
            "repair": repair,
            "allowed_targets": allowed_targets,
            "can_complete": can_complete,
            "linked_claims": linked_claims,
            "linked_maintenance": linked_maintenance,
            "active_asset_warranties": active_asset_warranties,
            "claim_warranty": claim_warranty,
        },
    )


@login_required
@permission_required("warranty_repairs.change_repairrequest", raise_exception=True)
def repair_update(request, pk):
    repair = get_object_or_404(
        RepairRequest.objects.select_related("asset", "repair_shop", "ticket"),
        pk=pk,
    )
    if repair.is_closed:
        messages.error(
            request,
            f"Repair {repair.repair_number} is {repair.get_status_display()} and cannot be edited.",
        )
        return redirect("warranty_repairs:repair_detail", pk=repair.pk)

    if request.method == "POST":
        form = RepairRequestForm(request.POST, instance=repair)
        if form.is_valid():
            try:
                updated = update_repair_request_atomic(
                    repair.pk, form, user=request.user, request=request
                )
            except ValidationError as exc:
                if hasattr(exc, "message_dict"):
                    for field, msgs in exc.message_dict.items():
                        for msg in msgs:
                            form.add_error(field if field in form.fields else None, msg)
                else:
                    form.add_error(None, exc.messages)
            else:
                messages.success(
                    request,
                    f"Repair request {updated.repair_number} updated successfully.",
                )
                return redirect("warranty_repairs:repair_detail", pk=updated.pk)
    else:
        form = RepairRequestForm(instance=repair)

    return render(
        request,
        "warranty_repairs/repair_form.html",
        {
            "form": form,
            "repair": repair,
            "title": f"Edit Repair: {repair.repair_number}",
            "submit_label": "Save Changes",
            "is_create": False,
        },
    )


@login_required
@permission_required("warranty_repairs.delete_repairrequest", raise_exception=True)
def repair_delete(request, pk):
    repair = get_object_or_404(
        RepairRequest.objects.select_related("asset", "repair_shop"),
        pk=pk,
    )

    if request.method == "POST":
        if repair.status in RepairRequest.ACTIVE_EXECUTION_STATUSES:
            messages.error(
                request,
                f"Cancel or complete active repair {repair.repair_number} before deleting.",
            )
            return redirect("warranty_repairs:repair_detail", pk=repair.pk)

        r_repr = str(repair)
        r_pk = repair.pk
        deleted_snapshot = {
            field: {"old": value, "new": None}
            for field, value in capture_model_snapshot(
                repair, REPAIR_AUDIT_FIELDS
            ).items()
            if value not in (None, "")
        }
        with transaction.atomic():
            repair.delete()
            log_activity(
                user=request.user,
                action=AuditLog.ACTION_DELETE,
                module="RepairRequest",
                instance=repair,
                object_id=r_pk,
                object_repr=r_repr,
                description=f"Deleted repair request '{r_repr}'.",
                changes=deleted_snapshot,
                request=request,
            )
        messages.success(request, f"Repair request '{r_repr}' deleted.")
        return redirect("warranty_repairs:repair_list")

    return render(
        request,
        "warranty_repairs/repair_confirm_delete.html",
        {"repair": repair},
    )


@login_required
@permission_required("warranty_repairs.view_repairrequest", raise_exception=True)
def repair_history(request):
    """Read-only unified Repair History derived dynamically from RepairRequest, MaintenanceRecord, and AuditLog."""
    from django.utils.dateparse import parse_date

    search_query = (request.GET.get("q") or "").strip()
    selected_asset = (request.GET.get("asset") or "").strip()
    selected_shop = (request.GET.get("repair_shop") or "").strip()
    selected_type = (request.GET.get("repair_type") or "").strip().lower()
    selected_status = (request.GET.get("status") or "").strip().lower()
    raw_from = (request.GET.get("date_from") or "").strip()
    raw_to = (request.GET.get("date_to") or "").strip()

    repairs = (
        RepairRequest.objects.select_related(
            "asset",
            "asset__category",
            "repair_shop",
            "assigned_technician",
            "warranty",
            "ticket",
            "employee",
        )
        .prefetch_related("warranty_claims")
        .order_by("-reported_date", "-created_at")
    )

    maintenance_records = (
        MaintenanceRecord.objects.select_related(
            "asset",
            "ticket",
            "repair_request",
            "created_by",
        ).order_by("-reported_date", "-created_at")
        if request.user.has_perm("maintenance.view_maintenancerecord")
        else MaintenanceRecord.objects.none()
    )

    audit_entries = (
        AuditLog.objects.filter(
            module__in=("RepairRequest", "Maintenance", "WarrantyClaim")
        )
        .select_related("user")
        .order_by("-created_at")[:25]
        if request.user.has_perm("activity_logs.view_auditlog")
        else []
    )

    if selected_asset:
        if selected_asset.isdigit():
            repairs = repairs.filter(asset_id=int(selected_asset))
            maintenance_records = maintenance_records.filter(asset_id=int(selected_asset))
        else:
            messages.warning(request, "Invalid asset filter ignored.")
            selected_asset = ""

    if selected_shop:
        if selected_shop.isdigit():
            repairs = repairs.filter(repair_shop_id=int(selected_shop))
        else:
            messages.warning(request, "Invalid repair shop filter ignored.")
            selected_shop = ""

    valid_types = {c[0] for c in RepairRequest.TYPE_CHOICES}
    if selected_type:
        if selected_type in valid_types:
            repairs = repairs.filter(repair_type=selected_type)
        else:
            messages.warning(request, "Invalid repair type filter ignored.")
            selected_type = ""

    valid_statuses = {c[0] for c in RepairRequest.STATUS_CHOICES}
    if selected_status:
        if selected_status in valid_statuses:
            repairs = repairs.filter(status=selected_status)
            maint_status_map = {
                RepairRequest.STATUS_IN_PROGRESS: "in_progress",
                RepairRequest.STATUS_COMPLETED: "completed",
                RepairRequest.STATUS_CANCELLED: "cancelled",
                RepairRequest.STATUS_REQUESTED: "reported",
            }
            if selected_status in maint_status_map:
                maintenance_records = maintenance_records.filter(
                    status=maint_status_map[selected_status]
                )
            else:
                maintenance_records = maintenance_records.none()
        else:
            messages.warning(request, "Invalid status filter ignored.")
            selected_status = ""

    date_from = parse_date(raw_from) if raw_from else None
    date_to = parse_date(raw_to) if raw_to else None
    has_date_err = False
    if raw_from and date_from is None:
        messages.warning(request, f"Invalid From Date '{raw_from}'. Use YYYY-MM-DD format.")
        has_date_err = True
    if raw_to and date_to is None:
        messages.warning(request, f"Invalid To Date '{raw_to}'. Use YYYY-MM-DD format.")
        has_date_err = True
    if date_from and date_to and date_from > date_to:
        messages.warning(request, "From Date cannot be later than To Date.")
        has_date_err = True

    if has_date_err:
        repairs = repairs.none()
        maintenance_records = maintenance_records.none()
    else:
        if date_from:
            repairs = repairs.filter(reported_date__gte=date_from)
            maintenance_records = maintenance_records.filter(reported_date__gte=date_from)
        if date_to:
            repairs = repairs.filter(reported_date__lte=date_to)
            maintenance_records = maintenance_records.filter(reported_date__lte=date_to)

    if search_query:
        repairs = repairs.filter(
            Q(repair_number__icontains=search_query)
            | Q(asset__asset_tag__icontains=search_query)
            | Q(asset__name__icontains=search_query)
            | Q(repair_shop__name__icontains=search_query)
            | Q(assigned_technician__username__icontains=search_query)
            | Q(ticket__ticket_id__icontains=search_query)
            | Q(problem_description__icontains=search_query)
            | Q(diagnosis__icontains=search_query)
            | Q(work_performed__icontains=search_query)
            | Q(resolution_notes__icontains=search_query)
        )
        maintenance_records = maintenance_records.filter(
            Q(asset__asset_tag__icontains=search_query)
            | Q(asset__name__icontains=search_query)
            | Q(ticket__ticket_id__icontains=search_query)
            | Q(issue_title__icontains=search_query)
            | Q(service_provider__icontains=search_query)
            | Q(resolution_notes__icontains=search_query)
        )

    repair_summary = repairs.aggregate(
        total=Count("id"),
        completed=Count("id", filter=Q(status=RepairRequest.STATUS_COMPLETED)),
        cancelled=Count("id", filter=Q(status=RepairRequest.STATUS_CANCELLED)),
        total_cost=Sum("actual_cost"),
    )

    repair_paginator = Paginator(repairs, 15)
    repair_page_obj = repair_paginator.get_page(request.GET.get("page"))

    maint_paginator = Paginator(maintenance_records, 15)
    maint_page_obj = maint_paginator.get_page(request.GET.get("m_page"))

    return render(
        request,
        "warranty_repairs/repair_history.html",
        {
            "repairs": repair_page_obj.object_list,
            "repair_page_obj": repair_page_obj,
            "repair_summary": repair_summary,
            "maintenance_records": maint_page_obj.object_list,
            "maint_page_obj": maint_page_obj,
            "audit_entries": audit_entries,
            "assets": Asset.objects.order_by("asset_tag"),
            "repair_shops": Vendor.objects.filter(
                Q(vendor_type__in=Vendor.REPAIR_SHOP_TYPES) | Q(repair_requests__isnull=False)
            )
            .distinct()
            .order_by("name"),
            "type_choices": RepairRequest.TYPE_CHOICES,
            "status_choices": RepairRequest.STATUS_CHOICES,
            "search_query": search_query,
            "selected_asset": selected_asset,
            "selected_shop": selected_shop,
            "selected_type": selected_type,
            "selected_status": selected_status,
            "date_from": raw_from if not has_date_err else "",
            "date_to": raw_to if not has_date_err else "",
            "filter_querystring": _build_querystring(request.GET, exclude=("page", "m_page")),
        },
    )


