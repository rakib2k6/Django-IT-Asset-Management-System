from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, ProtectedError, Q
from django.shortcuts import get_object_or_404, redirect, render

from apps.activity_logs.models import AuditLog
from apps.activity_logs.services import (
    capture_model_snapshot,
    compute_field_changes,
    log_activity,
)

from .forms import VendorForm
from .models import Vendor

VENDOR_AUDIT_FIELDS = (
    "name",
    "vendor_code",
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
    vendors = Vendor.objects.all()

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
        messages.warning(request, "Invalid supplier status filter ignored.")
        selected_status = ""

    vendors = vendors.order_by("name")

    summary = Vendor.objects.aggregate(
        total=Count("id"),
        active=Count("id", filter=Q(is_active=True)),
        inactive=Count("id", filter=Q(is_active=False)),
    )

    paginator = Paginator(vendors, 15)
    page_obj = paginator.get_page(request.GET.get("page"))

    context = {
        "vendors": page_obj.object_list,
        "page_obj": page_obj,
        "summary": summary,
        "search_query": search_query,
        "selected_status": selected_status,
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
    return render(
        request,
        "vendors/vendor_detail.html",
        {
            "vendor": vendor,
        },
    )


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
