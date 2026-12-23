from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import ValidationError
from django.db.models import Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from apps.assets.models import Asset
from apps.helpdesk.models import SupportTicket
from apps.warranty_repairs.models import RepairRequest

from .forms import MaintenanceCreateForm, MaintenanceUpdateForm
from .models import MaintenanceRecord
from .services import (
    build_maintenance_querystring,
    create_maintenance_record_atomic,
    delete_maintenance_record_atomic,
    get_filtered_maintenance_records,
    paginate_maintenance,
    transition_maintenance_status_atomic,
    update_maintenance_record_atomic,
)


@login_required
@permission_required("maintenance.view_maintenancerecord", raise_exception=True)
def maintenance_list(request):
    filter_data = get_filtered_maintenance_records(request.GET)
    page_obj = paginate_maintenance(request, filter_data["queryset"], per_page=15)
    filter_querystring = build_maintenance_querystring(request.GET)

    context = {
        **filter_data,
        "page_obj": page_obj,
        "records": page_obj.object_list,
        "filter_querystring": filter_querystring,
        "status_choices": MaintenanceRecord.STATUS_CHOICES,
        "type_choices": MaintenanceRecord.TYPE_CHOICES,
        "priority_choices": MaintenanceRecord.PRIORITY_CHOICES,
    }
    return render(request, "maintenance/maintenance_list.html", context)


@login_required
@permission_required("maintenance.add_maintenancerecord", raise_exception=True)
def maintenance_create(request):
    initial = {}
    prefilled_asset = None
    prefilled_ticket = None
    prefilled_repair = None

    asset_param = (request.GET.get("asset") or "").strip()
    if asset_param:
        if asset_param.isdigit():
            prefilled_asset = Asset.objects.select_related("category").filter(pk=int(asset_param)).first()
            if prefilled_asset:
                initial["asset"] = prefilled_asset.pk
            else:
                messages.warning(request, "Requested asset was not found.")
        else:
            messages.warning(request, "Invalid asset parameter ignored.")

    ticket_param = (request.GET.get("ticket") or "").strip()
    if ticket_param:
        if ticket_param.isdigit():
            prefilled_ticket = (
                SupportTicket.objects.select_related("asset", "asset__category", "employee")
                .filter(pk=int(ticket_param))
                .first()
            )
            if prefilled_ticket:
                if prefilled_asset and prefilled_ticket.asset_id and prefilled_ticket.asset_id != prefilled_asset.pk:
                    messages.warning(
                        request,
                        "Selected Helpdesk ticket belongs to a different asset and was not linked.",
                    )
                    prefilled_ticket = None
                else:
                    initial["ticket"] = prefilled_ticket.pk
                    if prefilled_ticket.asset_id and not prefilled_asset:
                        prefilled_asset = prefilled_ticket.asset
                        initial["asset"] = prefilled_ticket.asset_id
                    initial["issue_title"] = prefilled_ticket.title[:150]
                    initial["description"] = prefilled_ticket.description
                    if prefilled_ticket.priority in dict(MaintenanceRecord.PRIORITY_CHOICES):
                        initial["priority"] = prefilled_ticket.priority
            else:
                messages.warning(request, "Requested Helpdesk ticket was not found.")
        else:
            messages.warning(request, "Invalid ticket parameter ignored.")

    repair_param = (request.GET.get("repair_request") or "").strip()
    if repair_param:
        if repair_param.isdigit():
            repair_obj = (
                RepairRequest.objects.select_related("asset", "asset__category", "repair_shop", "ticket")
                .filter(pk=int(repair_param))
                .first()
            )
            if repair_obj:
                if prefilled_asset and repair_obj.asset_id != prefilled_asset.pk:
                    messages.warning(
                        request,
                        "Selected repair request belongs to a different asset and was not linked.",
                    )
                else:
                    prefilled_repair = repair_obj
                    prefilled_asset = repair_obj.asset
                    initial["repair_request"] = repair_obj.pk
                    initial["asset"] = repair_obj.asset_id
                    initial["issue_title"] = f"Repair {repair_obj.repair_number}"
                    initial["description"] = repair_obj.problem_description
                    if repair_obj.ticket_id and "ticket" not in initial:
                        prefilled_ticket = repair_obj.ticket
                        initial["ticket"] = repair_obj.ticket_id
                    if repair_obj.repair_shop_id:
                        initial["service_provider"] = repair_obj.repair_shop.name
            else:
                messages.warning(request, "Requested repair record was not found.")
        else:
            messages.warning(request, "Invalid repair request parameter ignored.")

    if request.method == "POST":
        form = MaintenanceCreateForm(request.POST)
        if form.is_valid():
            try:
                record = create_maintenance_record_atomic(form, request.user, request=request)
            except ValidationError as exc:
                for field, errs in exc.message_dict.items():
                    for msg in errs:
                        form.add_error(field if field in form.fields else None, msg)
            else:
                messages.success(
                    request,
                    f"Maintenance record created for '{record.asset.asset_tag}'.",
                )
                return redirect("maintenance:maintenance_detail", pk=record.pk)
    else:
        form = MaintenanceCreateForm(initial=initial)

    context = {
        "form": form,
        "title": "Record Asset Maintenance",
        "submit_label": "Save Maintenance Record",
        "is_create": True,
        "prefilled_asset": prefilled_asset,
        "prefilled_ticket": prefilled_ticket,
        "prefilled_repair": prefilled_repair,
    }
    return render(request, "maintenance/maintenance_form.html", context)


@login_required
@permission_required("maintenance.view_maintenancerecord", raise_exception=True)
def maintenance_detail(request, pk):
    record = get_object_or_404(
        MaintenanceRecord.objects.select_related(
            "asset", "asset__category", "ticket", "repair_request", "created_by"
        ),
        pk=pk,
    )
    allowed_next = [
        s
        for s in ("in_progress", "completed", "cancelled")
        if s != record.status and s in MaintenanceRecord.ALLOWED_TRANSITIONS.get(record.status, set())
    ]
    context = {
        "record": record,
        "allowed_next": allowed_next,
    }
    return render(request, "maintenance/maintenance_detail.html", context)


@login_required
@permission_required("maintenance.change_maintenancerecord", raise_exception=True)
def maintenance_update(request, pk):
    record = get_object_or_404(
        MaintenanceRecord.objects.select_related(
            "asset", "asset__category", "repair_request", "created_by"
        ),
        pk=pk,
    )

    if record.is_closed:
        messages.warning(
            request,
            "Completed or cancelled maintenance records are closed history and cannot be edited.",
        )
        return redirect("maintenance:maintenance_detail", pk=record.pk)

    if request.method == "POST":
        form = MaintenanceUpdateForm(request.POST, instance=record)
        if form.is_valid():
            try:
                updated = update_maintenance_record_atomic(
                    record.pk, form, user=request.user, request=request
                )
            except ValidationError as exc:
                for msg in exc.messages:
                    form.add_error(None, msg)
            else:
                messages.success(
                    request,
                    f"Maintenance record for '{updated.asset.asset_tag}' updated.",
                )
                return redirect("maintenance:maintenance_detail", pk=updated.pk)
    else:
        form = MaintenanceUpdateForm(instance=record)

    context = {
        "form": form,
        "record": record,
        "title": f"Update Maintenance: {record.asset.asset_tag}",
        "submit_label": "Save Changes",
        "is_create": False,
    }
    return render(request, "maintenance/maintenance_form.html", context)


@login_required
@permission_required("maintenance.change_maintenancerecord", raise_exception=True)
def maintenance_transition(request, pk, target_status):
    valid_targets = {"in_progress", "completed", "cancelled"}
    if target_status not in valid_targets:
        raise Http404("Invalid maintenance status target.")

    record = get_object_or_404(
        MaintenanceRecord.objects.select_related("asset", "asset__category"),
        pk=pk,
    )

    allowed = MaintenanceRecord.ALLOWED_TRANSITIONS.get(record.status, set())
    if record.is_closed or target_status not in allowed or target_status == record.status:
        messages.warning(
            request,
            f"Cannot change status from {record.get_status_display()} to {target_status.replace('_', ' ').title()}.",
        )
        return redirect("maintenance:maintenance_detail", pk=record.pk)

    if request.method == "POST":
        notes = request.POST.get("resolution_notes")
        try:
            updated = transition_maintenance_status_atomic(
                record.pk,
                target_status,
                resolution_notes=notes,
                user=request.user,
                request=request,
            )
        except ValidationError as exc:
            messages.error(request, "; ".join(exc.messages))
            return redirect("maintenance:maintenance_detail", pk=record.pk)

        messages.success(
            request,
            f"Maintenance for '{updated.asset.asset_tag}' marked as {updated.get_status_display()}.",
        )
        return redirect("maintenance:maintenance_detail", pk=updated.pk)

    target_labels = {
        "in_progress": "In Progress",
        "completed": "Completed",
        "cancelled": "Cancelled",
    }
    context = {
        "record": record,
        "target_status": target_status,
        "target_label": target_labels[target_status],
    }
    return render(request, "maintenance/maintenance_confirm_status.html", context)


@login_required
@permission_required("maintenance.delete_maintenancerecord", raise_exception=True)
def maintenance_delete(request, pk):
    record = get_object_or_404(
        MaintenanceRecord.objects.select_related("asset", "asset__category"),
        pk=pk,
    )

    if request.method == "POST":
        asset_tag = record.asset.asset_tag
        delete_maintenance_record_atomic(record.pk, user=request.user, request=request)
        messages.success(
            request,
            f"Maintenance record for '{asset_tag}' deleted.",
        )
        return redirect("maintenance:maintenance_list")

    context = {
        "record": record,
    }
    return render(request, "maintenance/maintenance_confirm_delete.html", context)


@login_required
@permission_required("maintenance.view_maintenancerecord", raise_exception=True)
def asset_maintenance_history(request, asset_id):
    asset = get_object_or_404(Asset.objects.select_related("category"), pk=asset_id)
    records = (
        MaintenanceRecord.objects.filter(asset=asset)
        .select_related("created_by")
        .order_by("-reported_date", "-created_at")
    )
    total_cost = records.aggregate(total=Sum("cost"))["total"]
    has_open_record = records.filter(status__in=MaintenanceRecord.OPEN_STATUSES).exists()

    context = {
        "asset": asset,
        "records": records,
        "total_records": records.count(),
        "total_cost": total_cost,
        "has_open_record": has_open_record,
    }
    return render(request, "maintenance/asset_maintenance_history.html", context)
