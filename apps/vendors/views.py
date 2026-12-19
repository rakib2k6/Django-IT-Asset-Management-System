import os
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, ProtectedError, Q, Sum
from django.forms import formset_factory
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.dateparse import parse_date

from apps.activity_logs.models import AuditLog
from apps.activity_logs.services import (
    capture_model_snapshot,
    compute_field_changes,
    log_activity,
)
from apps.assets.models import Asset, AssetCategory
from apps.assets.services import generate_next_asset_tags
from apps.warranty_repairs.models import RepairRequest

from .forms import (
    BaseAssetRegistrationFormSet,
    PurchaseForm,
    PurchaseItemAssetRegistrationRowForm,
    PurchaseItemEditFormSet,
    PurchaseItemFormSet,
    VendorForm,
    validate_purchase_totals,
)
from .models import Purchase, PurchaseItem, Vendor

VENDOR_AUDIT_FIELDS = (
    "name",
    "vendor_code",
    "vendor_type",
    "contact_person",
    "email",
    "phone",
    "alternate_phone",
    "website",
    "city",
    "address",
    "notes",
    "is_active",
)

PURCHASE_AUDIT_FIELDS = (
    "vendor",
    "purchase_reference",
    "invoice_number",
    "purchase_date",
    "status",
    "subtotal",
    "discount_amount",
    "tax_amount",
    "additional_charges",
    "total_amount",
    "supplier_invoice_total",
    "notes",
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


def _build_querystring(params, exclude=("page",)):
    cleaned = {}
    for key, value in params.items():
        if key in exclude:
            continue
        if value is not None and str(value).strip() != "":
            cleaned[key] = str(value).strip()
    return urlencode(cleaned)


@login_required
@permission_required("vendors.view_vendor", raise_exception=True)
def vendor_list(request):
    vendors = Vendor.objects.annotate(
        asset_count=Count("purchases__assets", distinct=True),
        purchase_count=Count("purchases", distinct=True),
    )

    search_query = (request.GET.get("q") or "").strip()
    if search_query:
        vendors = vendors.filter(
            Q(name__icontains=search_query)
            | Q(vendor_code__icontains=search_query)
            | Q(contact_person__icontains=search_query)
            | Q(email__icontains=search_query)
            | Q(phone__icontains=search_query)
        )

    selected_status = (request.GET.get("status") or "").strip().lower()
    if selected_status == "active":
        vendors = vendors.filter(is_active=True)
    elif selected_status == "inactive":
        vendors = vendors.filter(is_active=False)
    elif selected_status:
        messages.warning(request, "Invalid vendor status filter ignored.")
        selected_status = ""

    valid_vendor_types = {choice[0] for choice in Vendor.VENDOR_TYPE_CHOICES}
    selected_vendor_type = (request.GET.get("vendor_type") or "").strip().lower()
    if selected_vendor_type:
        if selected_vendor_type in valid_vendor_types:
            vendors = vendors.filter(vendor_type=selected_vendor_type)
        else:
            messages.warning(request, "Invalid vendor type filter ignored.")
            selected_vendor_type = ""

    vendors = vendors.order_by("name")

    summary = Vendor.objects.aggregate(
        total=Count("id"),
        active=Count("id", filter=Q(is_active=True)),
        inactive=Count("id", filter=Q(is_active=False)),
        suppliers=Count("id", filter=Q(vendor_type__in=Vendor.SUPPLIER_TYPES)),
        repair_shops=Count("id", filter=Q(vendor_type__in=Vendor.REPAIR_SHOP_TYPES)),
    )

    paginator = Paginator(vendors, 15)
    page_obj = paginator.get_page(request.GET.get("page"))

    context = {
        "vendors": page_obj.object_list,
        "page_obj": page_obj,
        "summary": summary,
        "search_query": search_query,
        "selected_status": selected_status,
        "selected_vendor_type": selected_vendor_type,
        "vendor_type_choices": Vendor.VENDOR_TYPE_CHOICES,
        "filter_querystring": _build_querystring(request.GET),
    }
    return render(request, "vendors/vendor_list.html", context)


@login_required
@permission_required("vendors.add_vendor", raise_exception=True)
def vendor_create(request):
    if request.method == "POST":
        form = VendorForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                vendor = form.save()
                log_activity(
                    user=request.user,
                    action=AuditLog.ACTION_CREATE,
                    module="Vendor",
                    instance=vendor,
                    description=f"Created supplier '{vendor.name}'.",
                    changes={
                        field: {"old": None, "new": value}
                        for field, value in capture_model_snapshot(
                            vendor, VENDOR_AUDIT_FIELDS
                        ).items()
                        if value not in (None, "")
                    },
                    request=request,
                )
            messages.success(request, f"Supplier '{vendor.name}' added successfully.")
            return redirect("vendors:vendor_detail", pk=vendor.pk)
    else:
        form = VendorForm()

    return render(
        request,
        "vendors/vendor_form.html",
        {
            "form": form,
            "title": "Add Supplier / Vendor",
            "submit_label": "Save Supplier",
            "is_create": True,
        },
    )


@login_required
@permission_required("vendors.view_vendor", raise_exception=True)
def vendor_detail(request, pk):
    vendor = get_object_or_404(Vendor, pk=pk)

    can_view_purchases = request.user.has_perm("vendors.view_purchase")
    can_view_assets = request.user.has_perm("assets.view_asset")
    can_view_repairs = request.user.has_perm("warranty_repairs.view_repairrequest")

    purchases = []
    total_spend = None
    if can_view_purchases:
        purchases = list(
            vendor.purchases.select_related("recorded_by")
            .annotate(
                asset_count=Count("assets", distinct=True),
                item_count=Count("items", distinct=True),
            )
            .order_by("-purchase_date", "-created_at")
        )
        total_spend = vendor.purchases.exclude(
            status=Purchase.STATUS_CANCELLED
        ).aggregate(total=Sum("total_amount"))["total"]

    asset_page_obj = None
    asset_search = (request.GET.get("asset_q") or "").strip()
    asset_status = (request.GET.get("asset_status") or "").strip().lower()
    asset_category = (request.GET.get("asset_category") or "").strip()
    asset_count_total = 0

    if can_view_assets:
        assets_qs = Asset.objects.filter(purchase__vendor=vendor).select_related(
            "category", "purchase"
        )
        asset_count_total = assets_qs.count()

        valid_statuses = {c[0] for c in Asset.STATUS_CHOICES}
        if asset_status and asset_status not in valid_statuses:
            messages.warning(request, "Invalid asset status filter ignored.")
            asset_status = ""

        if asset_category and not asset_category.isdigit():
            messages.warning(request, "Invalid asset category filter ignored.")
            asset_category = ""

        if asset_search:
            assets_qs = assets_qs.filter(
                Q(asset_tag__icontains=asset_search)
                | Q(name__icontains=asset_search)
                | Q(brand__icontains=asset_search)
                | Q(model_number__icontains=asset_search)
                | Q(serial_number__icontains=asset_search)
                | Q(purchase__invoice_number__icontains=asset_search)
            )
        if asset_status:
            assets_qs = assets_qs.filter(status=asset_status)
        if asset_category:
            assets_qs = assets_qs.filter(category_id=int(asset_category))

        assets_qs = assets_qs.order_by("asset_tag")
        asset_paginator = Paginator(assets_qs, 10)
        asset_page_obj = asset_paginator.get_page(request.GET.get("page"))

    repair_requests = []
    if can_view_repairs and (vendor.is_repair_shop or vendor.repair_requests.exists()):
        repair_requests = list(
            vendor.repair_requests.select_related("asset").order_by(
                "-reported_date", "-created_at"
            )[:25]
        )

    context = {
        "vendor": vendor,
        "can_view_purchases": can_view_purchases,
        "can_view_assets": can_view_assets,
        "can_view_repairs": can_view_repairs,
        "repair_requests": repair_requests,
        "purchases": purchases,
        "total_spend": total_spend,
        "asset_page_obj": asset_page_obj,
        "supplier_assets": asset_page_obj.object_list if asset_page_obj else [],
        "asset_count_total": asset_count_total,
        "asset_search": asset_search,
        "asset_status": asset_status,
        "asset_category": asset_category,
        "asset_status_choices": Asset.STATUS_CHOICES,
        "asset_categories": AssetCategory.objects.order_by("name") if can_view_assets else [],
        "asset_filter_querystring": _build_querystring(request.GET),
    }
    return render(request, "vendors/vendor_detail.html", context)


@login_required
@permission_required("vendors.change_vendor", raise_exception=True)
def vendor_update(request, pk):
    vendor = get_object_or_404(Vendor, pk=pk)

    if request.method == "POST":
        before_snapshot = capture_model_snapshot(vendor, VENDOR_AUDIT_FIELDS)
        form = VendorForm(request.POST, instance=vendor)
        if form.is_valid():
            with transaction.atomic():
                updated = form.save()
                diff = compute_field_changes(
                    before_snapshot, updated, VENDOR_AUDIT_FIELDS
                )
                log_activity(
                    user=request.user,
                    action=AuditLog.ACTION_UPDATE,
                    module="Vendor",
                    instance=updated,
                    description=f"Updated supplier '{updated.name}'.",
                    changes=diff,
                    request=request,
                )
            messages.success(request, f"Supplier '{updated.name}' updated successfully.")
            return redirect("vendors:vendor_detail", pk=updated.pk)
    else:
        form = VendorForm(instance=vendor)

    return render(
        request,
        "vendors/vendor_form.html",
        {
            "form": form,
            "vendor": vendor,
            "title": f"Edit Supplier: {vendor.name}",
            "submit_label": "Save Changes",
            "is_create": False,
        },
    )


@login_required
@permission_required("vendors.change_vendor", raise_exception=True)
def vendor_toggle_status(request, pk):
    vendor = get_object_or_404(Vendor, pk=pk)
    action_word = "Deactivate" if vendor.is_active else "Activate"

    if request.method == "POST":
        old_active = vendor.is_active
        new_active = not old_active
        with transaction.atomic():
            vendor.is_active = new_active
            vendor.save(update_fields=["is_active", "updated_at"])
            verb = "activated" if new_active else "deactivated"
            log_activity(
                user=request.user,
                action=AuditLog.ACTION_UPDATE,
                module="Vendor",
                instance=vendor,
                description=f"Supplier '{vendor.name}' was {verb}.",
                changes={"is_active": {"old": old_active, "new": new_active}},
                request=request,
            )
        messages.success(request, f"Supplier '{vendor.name}' has been {verb}.")
        return redirect("vendors:vendor_detail", pk=vendor.pk)

    return render(
        request,
        "vendors/vendor_confirm_toggle_status.html",
        {
            "vendor": vendor,
            "action_word": action_word,
        },
    )


@login_required
@permission_required("vendors.delete_vendor", raise_exception=True)
def vendor_delete(request, pk):
    vendor = get_object_or_404(Vendor, pk=pk)

    if request.method == "POST":
        vendor_name = vendor.name
        vendor_repr = str(vendor)
        vendor_pk = vendor.pk
        deleted_snapshot = {
            field: {"old": value, "new": None}
            for field, value in capture_model_snapshot(
                vendor, VENDOR_AUDIT_FIELDS
            ).items()
            if value not in (None, "")
        }
        try:
            with transaction.atomic():
                vendor.delete()
                log_activity(
                    user=request.user,
                    action=AuditLog.ACTION_DELETE,
                    module="Vendor",
                    instance=vendor,
                    object_id=vendor_pk,
                    object_repr=vendor_repr,
                    description=f"Deleted supplier '{vendor_repr}'.",
                    changes=deleted_snapshot,
                    request=request,
                )
        except ProtectedError:
            messages.error(
                request,
                f"Cannot delete supplier '{vendor_name}' because purchase records exist. Deactivate the supplier instead.",
            )
            return redirect("vendors:vendor_detail", pk=vendor.pk)

        messages.success(request, f"Supplier '{vendor_name}' deleted successfully.")
        return redirect("vendors:vendor_list")

    return render(
        request,
        "vendors/vendor_confirm_delete.html",
        {
            "vendor": vendor,
        },
    )


@login_required
@permission_required("vendors.view_purchase", raise_exception=True)
def purchase_list(request):
    purchases = (
        Purchase.objects.select_related("vendor", "recorded_by")
        .annotate(
            asset_count=Count("assets", distinct=True),
            item_count=Count("items", distinct=True),
        )
        .all()
    )
    validation_errors = []

    search_query = (request.GET.get("q") or "").strip()
    selected_vendor = (request.GET.get("vendor") or "").strip()
    selected_status = (request.GET.get("status") or "").strip().lower()
    raw_from = (request.GET.get("date_from") or "").strip()
    raw_to = (request.GET.get("date_to") or "").strip()

    if selected_vendor and not selected_vendor.isdigit():
        validation_errors.append("Invalid supplier filter ignored.")
        selected_vendor = ""

    valid_statuses = {choice[0] for choice in Purchase.STATUS_CHOICES}
    if selected_status and selected_status not in valid_statuses:
        validation_errors.append("Invalid purchase status filter ignored.")
        selected_status = ""

    date_from = parse_date(raw_from) if raw_from else None
    date_to = parse_date(raw_to) if raw_to else None
    has_date_error = False

    if raw_from and date_from is None:
        validation_errors.append(f"Invalid From Date '{raw_from}'. Use YYYY-MM-DD format.")
        has_date_error = True
    if raw_to and date_to is None:
        validation_errors.append(f"Invalid To Date '{raw_to}'. Use YYYY-MM-DD format.")
        has_date_error = True
    if date_from and date_to and date_from > date_to:
        validation_errors.append("From Date cannot be later than To Date.")
        has_date_error = True

    if has_date_error:
        purchases = purchases.none()
    else:
        if search_query:
            purchases = purchases.filter(
                Q(purchase_reference__icontains=search_query)
                | Q(invoice_number__icontains=search_query)
                | Q(vendor__name__icontains=search_query)
                | Q(vendor__vendor_code__icontains=search_query)
                | Q(notes__icontains=search_query)
                | Q(items__product_name__icontains=search_query)
                | Q(items__brand__icontains=search_query)
                | Q(items__model_number__icontains=search_query)
            ).distinct()
        if selected_vendor:
            purchases = purchases.filter(vendor_id=int(selected_vendor))
        if selected_status:
            purchases = purchases.filter(status=selected_status)
        if date_from:
            purchases = purchases.filter(purchase_date__gte=date_from)
        if date_to:
            purchases = purchases.filter(purchase_date__lte=date_to)

    purchases = purchases.order_by("-purchase_date", "-created_at")

    summary = purchases.aggregate(
        total=Count("id", distinct=True),
        total_amount=Sum(
            "total_amount",
            filter=~Q(status=Purchase.STATUS_CANCELLED),
        ),
    )

    paginator = Paginator(purchases, 15)
    page_obj = paginator.get_page(request.GET.get("page"))

    context = {
        "purchases": page_obj.object_list,
        "page_obj": page_obj,
        "summary": summary,
        "vendors": Vendor.objects.filter(
            Q(vendor_type__in=Vendor.SUPPLIER_TYPES) | Q(purchases__isnull=False)
        )
        .distinct()
        .order_by("name"),
        "status_choices": Purchase.STATUS_CHOICES,
        "search_query": search_query,
        "selected_vendor": selected_vendor,
        "selected_status": selected_status,
        "date_from": raw_from,
        "date_to": raw_to,
        "validation_errors": validation_errors,
        "filter_querystring": _build_querystring(request.GET),
    }
    return render(request, "vendors/purchase_list.html", context)


def _render_purchase_form(request, *, form, item_formset, title, submit_label, is_create, purchase=None, mismatch_warning=False):
    return render(
        request,
        "vendors/purchase_form.html",
        {
            "form": form,
            "item_formset": item_formset,
            "purchase": purchase,
            "title": title,
            "submit_label": submit_label,
            "is_create": is_create,
            "mismatch_warning": mismatch_warning,
        },
    )


@login_required
@permission_required("vendors.add_purchase", raise_exception=True)
def purchase_create(request):
    initial = {}
    vendor_param = request.GET.get("vendor")
    if vendor_param and vendor_param.isdigit():
        initial["vendor"] = int(vendor_param)

    mismatch_warning = False
    if request.method == "POST":
        form = PurchaseForm(request.POST, request.FILES)
        item_formset = PurchaseItemFormSet(request.POST, prefix="items")
        subtotal, grand_total, mismatch_warning = validate_purchase_totals(form, item_formset)

        if form.is_valid() and item_formset.is_valid():
            with transaction.atomic():
                purchase = form.save(commit=False)
                purchase.recorded_by = request.user
                purchase.subtotal = subtotal
                purchase.total_amount = grand_total
                purchase.save()

                item_formset.instance = purchase
                saved_items = item_formset.save()
                purchase.recalculate_totals(save=True)

                changes = {
                    field: {"old": None, "new": value}
                    for field, value in capture_model_snapshot(
                        purchase, PURCHASE_AUDIT_FIELDS
                    ).items()
                    if value not in (None, "")
                }
                changes["items_count"] = {"old": 0, "new": len(saved_items)}
                log_activity(
                    user=request.user,
                    action=AuditLog.ACTION_CREATE,
                    module="Purchase",
                    instance=purchase,
                    description=(
                        f"Recorded purchase {purchase.purchase_reference} "
                        f"('{purchase.invoice_number}') from '{purchase.vendor.name}' "
                        f"with {len(saved_items)} item line(s)."
                    ),
                    changes=changes,
                    request=request,
                )

            messages.success(
                request,
                f"Purchase {purchase.purchase_reference} ('{purchase.invoice_number}') recorded successfully.",
            )
            return redirect("vendors:purchase_detail", pk=purchase.pk)
    else:
        form = PurchaseForm(initial=initial)
        item_formset = PurchaseItemFormSet(prefix="items")

    return _render_purchase_form(
        request,
        form=form,
        item_formset=item_formset,
        title="Record Supplier Purchase",
        submit_label="Save Purchase",
        is_create=True,
        mismatch_warning=mismatch_warning,
    )


@login_required
@permission_required("vendors.view_purchase", raise_exception=True)
def purchase_detail(request, pk):
    purchase = get_object_or_404(
        Purchase.objects.select_related("vendor", "recorded_by"),
        pk=pk,
    )
    can_view_assets = request.user.has_perm("assets.view_asset")
    can_register_assets = purchase.can_register_assets and request.user.has_perm("assets.add_asset")

    items = list(
        purchase.items.select_related("category")
        .annotate(registered_asset_count=Count("assets"))
        .prefetch_related("assets", "assets__category")
        .order_by("id")
    )
    linked_assets = (
        purchase.assets.select_related("category", "purchase_item").order_by("asset_tag")
        if can_view_assets
        else []
    )
    invoice_file_name = (
        os.path.basename(purchase.invoice_file.name) if purchase.invoice_file else ""
    )
    return render(
        request,
        "vendors/purchase_detail.html",
        {
            "purchase": purchase,
            "items": items,
            "can_view_assets": can_view_assets,
            "can_register_assets": can_register_assets,
            "linked_assets": linked_assets,
            "invoice_file_name": invoice_file_name,
        },
    )


@login_required
@permission_required("vendors.view_purchase", raise_exception=True)
def purchase_document_download(request, pk):
    purchase = get_object_or_404(Purchase, pk=pk)
    if not purchase.invoice_file or not purchase.invoice_file.storage.exists(
        purchase.invoice_file.name
    ):
        raise Http404("Invoice attachment not found.")

    filename = os.path.basename(purchase.invoice_file.name)
    return FileResponse(
        purchase.invoice_file.open("rb"),
        as_attachment=False,
        filename=filename,
    )


@login_required
@permission_required("vendors.change_purchase", raise_exception=True)
def purchase_update(request, pk):
    purchase = get_object_or_404(
        Purchase.objects.select_related("vendor", "recorded_by"),
        pk=pk,
    )
    if purchase.status == Purchase.STATUS_CANCELLED:
        messages.error(
            request,
            f"Purchase {purchase.purchase_reference} is cancelled and cannot be edited.",
        )
        return redirect("vendors:purchase_detail", pk=purchase.pk)

    item_formset_cls = (
        PurchaseItemEditFormSet if purchase.items.exists() else PurchaseItemFormSet
    )
    mismatch_warning = False
    if request.method == "POST":
        before_snapshot = capture_model_snapshot(purchase, PURCHASE_AUDIT_FIELDS)
        old_items_count = purchase.items.count()
        form = PurchaseForm(request.POST, request.FILES, instance=purchase)
        item_formset = item_formset_cls(
            request.POST,
            instance=purchase,
            prefix="items",
        )
        subtotal, grand_total, mismatch_warning = validate_purchase_totals(form, item_formset)

        if form.is_valid() and item_formset.is_valid():
            with transaction.atomic():
                Purchase.objects.select_for_update().get(pk=purchase.pk)
                updated = form.save(commit=False)
                updated.subtotal = subtotal
                updated.total_amount = grand_total
                updated.save()

                item_formset.save()
                updated.recalculate_totals(save=True)
                updated.refresh_from_db()

                new_items_count = updated.items.count()
                diff = compute_field_changes(
                    before_snapshot, updated, PURCHASE_AUDIT_FIELDS
                )
                if old_items_count != new_items_count:
                    diff["items_count"] = {"old": old_items_count, "new": new_items_count}

                log_activity(
                    user=request.user,
                    action=AuditLog.ACTION_UPDATE,
                    module="Purchase",
                    instance=updated,
                    description=(
                        f"Updated purchase {updated.purchase_reference} "
                        f"('{updated.invoice_number}', {updated.vendor.name})."
                    ),
                    changes=diff,
                    request=request,
                )

            messages.success(
                request,
                f"Purchase {updated.purchase_reference} ('{updated.invoice_number}') updated successfully.",
            )
            return redirect("vendors:purchase_detail", pk=updated.pk)
    else:
        form = PurchaseForm(instance=purchase)
        item_formset = item_formset_cls(instance=purchase, prefix="items")

    return _render_purchase_form(
        request,
        form=form,
        item_formset=item_formset,
        title=f"Edit Purchase: {purchase.purchase_reference or purchase.invoice_number}",
        submit_label="Save Changes",
        is_create=False,
        purchase=purchase,
        mismatch_warning=mismatch_warning,
    )


@login_required
@permission_required("vendors.change_purchase", raise_exception=True)
def purchase_cancel(request, pk):
    purchase = get_object_or_404(
        Purchase.objects.select_related("vendor"),
        pk=pk,
    )
    if purchase.status == Purchase.STATUS_CANCELLED:
        messages.info(request, f"Purchase {purchase.purchase_reference} is already cancelled.")
        return redirect("vendors:purchase_detail", pk=purchase.pk)

    if purchase.has_registered_assets:
        messages.error(
            request,
            f"Cannot cancel purchase {purchase.purchase_reference} because assets are already linked to it.",
        )
        return redirect("vendors:purchase_detail", pk=purchase.pk)

    if request.method == "POST":
        with transaction.atomic():
            locked = Purchase.objects.select_for_update().get(pk=purchase.pk)
            if locked.status == Purchase.STATUS_CANCELLED:
                return redirect("vendors:purchase_detail", pk=locked.pk)
            if locked.has_registered_assets:
                messages.error(
                    request,
                    f"Cannot cancel purchase {locked.purchase_reference} because assets are already linked to it.",
                )
                return redirect("vendors:purchase_detail", pk=locked.pk)

            old_status_display = locked.get_status_display()
            locked.status = Purchase.STATUS_CANCELLED
            locked.save(update_fields=["status", "updated_at"])
            log_activity(
                user=request.user,
                action=AuditLog.ACTION_UPDATE,
                module="Purchase",
                instance=locked,
                description=f"Cancelled purchase {locked.purchase_reference} ('{locked.invoice_number}').",
                changes={
                    "status": {
                        "old": old_status_display,
                        "new": locked.get_status_display(),
                    }
                },
                request=request,
            )

        messages.success(
            request,
            f"Purchase {purchase.purchase_reference} has been cancelled.",
        )
        return redirect("vendors:purchase_detail", pk=purchase.pk)

    return render(
        request,
        "vendors/purchase_confirm_cancel.html",
        {
            "purchase": purchase,
        },
    )


@login_required
@permission_required(["vendors.view_purchase", "assets.add_asset"], raise_exception=True)
def purchase_item_register_assets(request, item_pk):
    item = get_object_or_404(
        PurchaseItem.objects.select_related("purchase", "purchase__vendor", "category"),
        pk=item_pk,
    )
    purchase = item.purchase

    if purchase.status != Purchase.STATUS_RECEIVED:
        messages.error(
            request,
            f"Assets can only be registered when purchase {purchase.purchase_reference} has status 'Received'.",
        )
        return redirect("vendors:purchase_detail", pk=purchase.pk)

    remaining = item.remaining_quantity
    if remaining <= 0:
        messages.info(
            request,
            f"All {item.quantity} unit(s) for '{item.product_name}' are already registered.",
        )
        return redirect("vendors:purchase_detail", pk=purchase.pk)

    RegisterAssetFormSet = formset_factory(
        PurchaseItemAssetRegistrationRowForm,
        formset=BaseAssetRegistrationFormSet,
        extra=0,
    )

    if request.method == "POST":
        try:
            with transaction.atomic():
                locked_item = PurchaseItem.objects.select_for_update().select_related(
                    "purchase", "category"
                ).get(pk=item.pk)
                Purchase.objects.select_for_update().get(pk=locked_item.purchase_id)
                if locked_item.purchase.status != Purchase.STATUS_RECEIVED:
                    messages.error(
                        request,
                        "Assets can only be registered from a Received purchase.",
                    )
                    return redirect("vendors:purchase_detail", pk=locked_item.purchase_id)

                locked_remaining = max(0, locked_item.quantity - locked_item.assets.count())
                if locked_remaining <= 0:
                    messages.info(
                        request,
                        f"All {locked_item.quantity} unit(s) for '{locked_item.product_name}' are already registered.",
                    )
                    return redirect("vendors:purchase_detail", pk=locked_item.purchase_id)

                formset = RegisterAssetFormSet(
                    request.POST,
                    prefix="rows",
                    max_remaining=locked_remaining,
                )
                if formset.is_valid():
                    created_assets = []
                    for row_form in formset.forms:
                        cleaned = row_form.cleaned_data
                        if not cleaned.get("include"):
                            continue

                        selected_category = cleaned["category"]
                        AssetCategory.objects.select_for_update().get(pk=selected_category.pk)
                        if Asset.objects.filter(asset_tag__iexact=cleaned["asset_tag"]).exists():
                            raise IntegrityError("duplicate_asset_tag")

                        asset = Asset(
                            asset_tag=cleaned["asset_tag"],
                            name=cleaned["name"],
                            category=selected_category,
                            brand=cleaned.get("brand"),
                            model_number=cleaned.get("model_number"),
                            serial_number=cleaned.get("serial_number"),
                            has_serial_number=not bool(cleaned.get("nsn")),
                            purchase_price=cleaned.get("purchase_price"),
                            purchase=locked_item.purchase,
                            purchase_item=locked_item,
                            status=cleaned.get("status") or "available",
                        )
                        asset.full_clean()
                        asset.save()
                        created_assets.append(asset)

                        log_activity(
                            user=request.user,
                            action=AuditLog.ACTION_CREATE,
                            module="Asset",
                            instance=asset,
                            description=(
                                f"Registered asset {asset.asset_tag} ({asset.name}) "
                                f"from purchase {locked_item.purchase.purchase_reference} "
                                f"[{locked_item.product_name}]."
                            ),
                            changes={
                                field: {"old": None, "new": value}
                                for field, value in capture_model_snapshot(
                                    asset, ASSET_AUDIT_FIELDS
                                ).items()
                                if value not in (None, "")
                            },
                            request=request,
                        )

                    if created_assets:
                        tags_str = ", ".join(a.asset_tag for a in created_assets)
                        messages.success(
                            request,
                            f"Registered {len(created_assets)} asset(s) from '{locked_item.product_name}': {tags_str}.",
                        )
                        return redirect("vendors:purchase_detail", pk=locked_item.purchase_id)
        except IntegrityError:
            formset = RegisterAssetFormSet(
                request.POST,
                prefix="rows",
                max_remaining=remaining,
            )
            formset.is_valid()
            messages.error(
                request,
                "Could not register assets due to a duplicate Asset Tag or Serial Number. Please review the highlighted values.",
            )
        except ValidationError as exc:
            formset = RegisterAssetFormSet(
                request.POST,
                prefix="rows",
                max_remaining=remaining,
            )
            formset.is_valid()
            messages.error(request, " ".join(exc.messages))
    else:
        raw_count = (request.GET.get("count") or "").strip()
        row_count = int(raw_count) if raw_count.isdigit() else remaining
        row_count = max(1, min(row_count, remaining, 25))

        suggested_tags = [""] * row_count
        default_category = None
        if item.category and item.category.is_active:
            default_category = item.category
            try:
                suggested_tags = generate_next_asset_tags(item.category, count=row_count)
            except ValidationError:
                suggested_tags = [""] * row_count

        initial_rows = [
            {
                "include": True,
                "category": default_category.pk if default_category else None,
                "name": item.product_name,
                "brand": item.brand or "",
                "model_number": item.model_number or "",
                "serial_number": "",
                "nsn": False,
                "asset_tag": suggested_tags[idx],
                "purchase_price": item.unit_price,
                "status": "available",
            }
            for idx in range(row_count)
        ]
        formset = RegisterAssetFormSet(
            initial=initial_rows,
            prefix="rows",
            max_remaining=remaining,
        )

    return render(
        request,
        "vendors/purchase_item_register_assets.html",
        {
            "purchase": purchase,
            "item": item,
            "remaining": remaining,
            "formset": formset,
        },
    )


@login_required
@permission_required("vendors.delete_purchase", raise_exception=True)
def purchase_delete(request, pk):
    purchase = get_object_or_404(
        Purchase.objects.select_related("vendor"),
        pk=pk,
    )

    if request.method == "POST":
        inv = purchase.invoice_number
        pur_repr = str(purchase)
        pur_pk = purchase.pk
        deleted_snapshot = {
            field: {"old": value, "new": None}
            for field, value in capture_model_snapshot(
                purchase, PURCHASE_AUDIT_FIELDS
            ).items()
            if value not in (None, "")
        }
        try:
            with transaction.atomic():
                purchase.delete()
                log_activity(
                    user=request.user,
                    action=AuditLog.ACTION_DELETE,
                    module="Purchase",
                    instance=purchase,
                    object_id=pur_pk,
                    object_repr=pur_repr,
                    description=f"Deleted purchase '{pur_repr}'.",
                    changes=deleted_snapshot,
                    request=request,
                )
        except ProtectedError:
            messages.error(
                request,
                f"Cannot delete purchase '{inv}' because assets are still linked to it. Unlink assets first or preserve historical record.",
            )
            return redirect("vendors:purchase_detail", pk=purchase.pk)

        messages.success(request, f"Purchase '{inv}' deleted successfully.")
        return redirect("vendors:purchase_list")

    return render(
        request,
        "vendors/purchase_confirm_delete.html",
        {
            "purchase": purchase,
            "linked_count": purchase.assets.count(),
        },
    )
