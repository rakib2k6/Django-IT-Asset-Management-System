
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, ProtectedError, Q
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST

from apps.activity_logs.models import AuditLog
from apps.activity_logs.services import (
    capture_model_snapshot,
    compute_field_changes,
    log_activity,
)
from apps.vendors.models import Vendor
from apps.warranty_repairs.models import WarrantyClaim

from .forms import AssetCategoryForm, AssetForm
from .models import Asset, AssetCategory
from .services import generate_next_asset_tag

CATEGORY_AUDIT_FIELDS = (
    "name",
    "tag_prefix",
    "description",
    "is_active",
)

ASSET_AUDIT_FIELDS = (
    "asset_tag",
    "name",
    "category",
    "purchase",
    "purchase_item",
    "brand",
    "model_number",
    "serial_number",
    "has_serial_number",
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

    categories = AssetCategory.objects.order_by("name")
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
            try:
                with transaction.atomic():
                    selected_category = form.cleaned_data["category"]
                    AssetCategory.objects.select_for_update().get(pk=selected_category.pk)
                    if Asset.objects.filter(
                        asset_tag__iexact=form.cleaned_data["asset_tag"]
                    ).exists():
                        raise IntegrityError("duplicate_asset_tag")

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
            except IntegrityError:
                form.add_error(
                    "asset_tag",
                    "This asset tag or serial number already exists. Please generate a new tag or verify uniqueness.",
                )
            else:
                messages.success(request, f"Asset '{asset.asset_tag}' created successfully.")
                return redirect("asset_list")
    else:
        form = AssetForm()

    context = {
        "form": form,
        "title": "Add New Asset",
        "is_edit": False,
        "can_generate_tag": True,
    }

    return render(request, "assets/asset_form.html", context)


@login_required
@require_POST
def asset_generate_tag(request):
    """AJAX JSON endpoint to compute the next available tag for an active AssetCategory."""
    if not (
        request.user.is_superuser
        or request.user.has_perm("assets.add_asset")
        or request.user.has_perm("assets.change_asset")
    ):
        raise PermissionDenied("You do not have permission to generate asset tags.")

    category_id = (request.POST.get("category_id") or "").strip()
    if not category_id.isdigit():
        return JsonResponse(
            {"ok": False, "error": "Please select a valid category first."},
            status=400,
        )

    category = AssetCategory.objects.filter(pk=int(category_id)).first()
    if category is None:
        return JsonResponse(
            {"ok": False, "error": "Selected category does not exist."},
            status=400,
        )

    try:
        generated_tag = generate_next_asset_tag(category)
    except ValidationError as exc:
        return JsonResponse(
            {"ok": False, "error": " ".join(exc.messages)},
            status=400,
        )

    return JsonResponse(
        {
            "ok": True,
            "asset_tag": generated_tag,
            "prefix": category.tag_prefix,
        },
        status=200,
    )


@login_required
@permission_required("assets.change_asset", raise_exception=True)
def asset_update(request, pk):
    if request.method == "POST":
        try:
            with transaction.atomic():
                asset = get_object_or_404(Asset.objects.select_for_update(), pk=pk)
                before_snapshot = capture_model_snapshot(asset, ASSET_AUDIT_FIELDS)
                form = AssetForm(request.POST, instance=asset)

                if form.is_valid():
                    AssetCategory.objects.select_for_update().get(
                        pk=form.cleaned_data["category"].pk
                    )
                    if (
                        Asset.objects.filter(asset_tag__iexact=form.cleaned_data["asset_tag"])
                        .exclude(pk=asset.pk)
                        .exists()
                    ):
                        raise IntegrityError("duplicate_asset_tag")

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
        except IntegrityError:
            asset = get_object_or_404(Asset, pk=pk)
            form = AssetForm(request.POST, instance=asset)
            form.add_error(
                "asset_tag",
                "This asset tag or serial number already exists. Please enter unique values.",
            )
    else:
        asset = get_object_or_404(Asset, pk=pk)
        form = AssetForm(instance=asset)

    context = {
        "form": form,
        "title": "Update Asset",
        "asset": asset,
        "is_edit": True,
        "can_generate_tag": True,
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
        Asset.objects.select_related("category", "purchase", "purchase__vendor", "purchase_item"),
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
    active_assignment = (
        asset.assignments.filter(return_date__isnull=True)
        .select_related("employee")
        .first()
        if (can_view_assignments or request.user.has_perm("assignments.change_assignment"))
        else None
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
            "active_assignment": active_assignment,
            "tickets": tickets,
            "repairs": repairs,
            "maintenance_records": maintenance_records,
            "status_logs": status_logs,
        },
    )


def _create_category_with_audit(form, user, request=None, via_modal=False):
    """Create an active AssetCategory atomically and log one AuditLog entry."""
    with transaction.atomic():
        category = form.save(commit=False)
        category.is_active = True
        category.save()
        prefix = "Quick-created" if via_modal else "Created"
        log_activity(
            user=user,
            action=AuditLog.ACTION_CREATE,
            module="Category",
            instance=category,
            description=f"{prefix} asset category '{category.name}'.",
            changes={
                field: {"old": None, "new": value}
                for field, value in capture_model_snapshot(
                    category, CATEGORY_AUDIT_FIELDS
                ).items()
                if value not in (None, "")
            },
            request=request,
        )
        return category


@login_required
@permission_required("assets.view_assetcategory", raise_exception=True)
def category_list(request):
    categories_qs = AssetCategory.objects.annotate(
        asset_count=Count("assets")
    ).order_by("name")

    search_query = request.GET.get("q", "").strip()
    if search_query:
        categories_qs = categories_qs.filter(
            Q(name__icontains=search_query)
            | Q(tag_prefix__icontains=search_query)
            | Q(description__icontains=search_query)
        )

    selected_status = request.GET.get("status", "").strip().lower()
    if selected_status == "active":
        categories_qs = categories_qs.filter(is_active=True)
    elif selected_status == "inactive":
        categories_qs = categories_qs.filter(is_active=False)
    elif selected_status:
        messages.warning(request, "Invalid category status filter ignored.")
        selected_status = ""

    summary = AssetCategory.objects.aggregate(
        total=Count("id"),
        active=Count("id", filter=Q(is_active=True)),
        inactive=Count("id", filter=Q(is_active=False)),
    )

    paginator = Paginator(categories_qs, 15)
    page_obj = paginator.get_page(request.GET.get("page"))

    query_params = {}
    for key in ("q", "status"):
        val = request.GET.get(key, "").strip()
        if val:
            query_params[key] = val

    return render(
        request,
        "assets/category_list.html",
        {
            "categories": page_obj,
            "page_obj": page_obj,
            "total_filtered": paginator.count,
            "summary": summary,
            "search_query": search_query,
            "selected_status": selected_status,
            "filter_querystring": urlencode(query_params),
        },
    )


@login_required
@permission_required("assets.add_assetcategory", raise_exception=True)
def category_create(request):
    if request.method == "POST":
        form = AssetCategoryForm(request.POST)
        if form.is_valid():
            try:
                category = _create_category_with_audit(form, request.user, request=request)
            except IntegrityError:
                form.add_error("name", "An asset category with this name already exists.")
            else:
                messages.success(request, f"Category '{category.name}' created successfully.")
                return redirect("category_list")
    else:
        form = AssetCategoryForm()

    return render(
        request,
        "assets/category_form.html",
        {
            "form": form,
            "title": "Add Asset Category",
            "submit_label": "Save Category",
            "is_create": True,
        },
    )


@login_required
@permission_required("assets.add_assetcategory", raise_exception=True)
@require_POST
def category_quick_create(request):
    """AJAX JSON endpoint to create an active AssetCategory from the Asset form modal."""
    form = AssetCategoryForm(request.POST)
    if not form.is_valid():
        return JsonResponse(
            {
                "ok": False,
                "errors": {
                    field: [str(err) for err in errs]
                    for field, errs in form.errors.items()
                },
            },
            status=400,
        )

    try:
        category = _create_category_with_audit(
            form, request.user, request=request, via_modal=True
        )
    except IntegrityError:
        return JsonResponse(
            {
                "ok": False,
                "errors": {"name": ["An asset category with this name already exists."]},
            },
            status=400,
        )

    return JsonResponse(
        {
            "ok": True,
            "category": {
                "id": category.pk,
                "name": category.name,
                "tag_prefix": category.tag_prefix,
            },
        },
        status=201,
    )


@login_required
@permission_required("assets.change_assetcategory", raise_exception=True)
def category_update(request, pk):
    if request.method == "POST":
        try:
            with transaction.atomic():
                category = get_object_or_404(AssetCategory.objects.select_for_update(), pk=pk)
                before_snapshot = capture_model_snapshot(category, CATEGORY_AUDIT_FIELDS)
                form = AssetCategoryForm(request.POST, instance=category)

                if form.is_valid():
                    updated = form.save()
                    diff = compute_field_changes(
                        before_snapshot, updated, CATEGORY_AUDIT_FIELDS
                    )
                    log_activity(
                        user=request.user,
                        action=AuditLog.ACTION_UPDATE,
                        module="Category",
                        instance=updated,
                        description=f"Updated asset category '{updated.name}'.",
                        changes=diff,
                        request=request,
                    )
                    messages.success(request, f"Category '{updated.name}' updated successfully.")
                    return redirect("category_list")
        except IntegrityError:
            category = get_object_or_404(AssetCategory, pk=pk)
            form = AssetCategoryForm(request.POST, instance=category)
            form.add_error("name", "An asset category with this name already exists.")
    else:
        category = get_object_or_404(AssetCategory, pk=pk)
        form = AssetCategoryForm(instance=category)

    return render(
        request,
        "assets/category_form.html",
        {
            "form": form,
            "category": category,
            "title": f"Edit Category: {category.name}",
            "submit_label": "Save Changes",
            "is_create": False,
        },
    )


@login_required
@permission_required("assets.change_assetcategory", raise_exception=True)
def category_toggle_status(request, pk):
    category = get_object_or_404(AssetCategory, pk=pk)
    linked_asset_count = category.assets.count()
    action_word = "Deactivate" if category.is_active else "Activate"

    if request.method == "POST":
        with transaction.atomic():
            locked = get_object_or_404(AssetCategory.objects.select_for_update(), pk=pk)
            old_active = locked.is_active
            new_active = not old_active
            locked.is_active = new_active
            locked.save(update_fields=["is_active", "updated_at"])
            verb = "activated" if new_active else "deactivated"
            log_activity(
                user=request.user,
                action=AuditLog.ACTION_UPDATE,
                module="Category",
                instance=locked,
                description=f"Asset category '{locked.name}' was {verb}.",
                changes={"is_active": {"old": old_active, "new": new_active}},
                request=request,
            )
        messages.success(request, f"Category '{locked.name}' has been {verb}.")
        return redirect("category_list")

    return render(
        request,
        "assets/category_confirm_toggle_status.html",
        {
            "category": category,
            "linked_asset_count": linked_asset_count,
            "action_word": action_word,
        },
    )


