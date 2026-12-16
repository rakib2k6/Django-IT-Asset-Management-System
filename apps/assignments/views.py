
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date

from apps.activity_logs.models import AuditLog
from apps.activity_logs.services import (
    capture_model_snapshot,
    compute_field_changes,
    log_activity,
)
from apps.assets.models import Asset
from apps.employees.models import Employee
from apps.maintenance.models import MaintenanceRecord
from apps.warranty_repairs.models import RepairRequest

from .forms import AssignmentForm
from .models import Assignment

ASSIGNMENT_AUDIT_FIELDS = (
    "employee",
    "asset",
    "assigned_date",
    "return_date",
    "notes",
)


@login_required
@permission_required("assignments.view_assignment", raise_exception=True)
def assignment_list(request):
    assignments = Assignment.objects.select_related(
        "employee", "asset"
    ).all()

    # Search
    search_query = request.GET.get("q", "").strip()

    if search_query:
        assignments = assignments.filter(
            Q(employee__employee_id__icontains=search_query)
            | Q(employee__first_name__icontains=search_query)
            | Q(employee__last_name__icontains=search_query)
            | Q(asset__asset_tag__icontains=search_query)
            | Q(asset__name__icontains=search_query)
        )

    # Status filter
    status_filter = request.GET.get("status", "")

    if status_filter == "active":
        assignments = assignments.filter(return_date__isnull=True)

    elif status_filter == "returned":
        assignments = assignments.filter(return_date__isnull=False)

    # Assigned date filter
    assigned_date_filter = request.GET.get("assigned_date", "").strip()

    if assigned_date_filter:
        parsed_assigned_date = parse_date(assigned_date_filter)
        if parsed_assigned_date is not None:
            assignments = assignments.filter(assigned_date=parsed_assigned_date)
        else:
            messages.warning(request, "Invalid Assigned Date filter ignored. Use YYYY-MM-DD format.")
            assigned_date_filter = ""

    paginator = Paginator(assignments, 15)
    page_obj = paginator.get_page(request.GET.get("page"))

    query_params = {}
    for key in ("q", "status", "assigned_date"):
        val = request.GET.get(key, "").strip()
        if val:
            query_params[key] = val

    context = {
        "assignments": page_obj,
        "page_obj": page_obj,
        "total_assignments": paginator.count,
        "search_query": search_query,
        "status_filter": status_filter,
        "assigned_date_filter": assigned_date_filter,
        "filter_querystring": urlencode(query_params),
    }

    return render(
        request,
        "assignments/assignment_list.html",
        context
    )


@login_required
@permission_required("assignments.add_assignment", raise_exception=True)
def assignment_create(request):
    if request.method == "POST":
        form = AssignmentForm(request.POST)

        if form.is_valid():
            # A new assignment must not have a return date.
            if form.cleaned_data.get("return_date"):
                form.add_error(
                    "return_date",
                    "Return date cannot be set when creating an assignment."
                )
            else:
                with transaction.atomic():
                    employee = get_object_or_404(
                        Employee.objects.select_for_update(),
                        pk=form.cleaned_data["employee"].pk,
                    )
                    asset = get_object_or_404(
                        Asset.objects.select_for_update(),
                        pk=form.cleaned_data["asset"].pk
                    )

                    active_assignment = Assignment.objects.filter(
                        asset=asset,
                        return_date__isnull=True
                    ).exists()

                    if employee.status != "active":
                        form.add_error(
                            "employee",
                            "Assets cannot be assigned to an inactive employee.",
                        )
                    elif active_assignment:
                        form.add_error(
                            "asset",
                            "This asset is already assigned."
                        )
                    elif asset.status != "available":
                        form.add_error(
                            "asset",
                            "Only available assets can be assigned."
                        )
                    elif MaintenanceRecord.objects.filter(
                        asset=asset,
                        status__in=MaintenanceRecord.OPEN_STATUSES,
                    ).exists():
                        form.add_error(
                            "asset",
                            "This asset has an open maintenance record and cannot be assigned."
                        )
                    elif RepairRequest.objects.filter(
                        asset=asset,
                        status__in=RepairRequest.OPEN_STATUSES,
                    ).exists():
                        form.add_error(
                            "asset",
                            "This asset has an open repair request and cannot be assigned."
                        )
                    else:
                        assignment = form.save(commit=False)
                        assignment.return_date = None
                        assignment.save()

                        old_asset_status = asset.get_status_display()
                        asset.status = "assigned"
                        asset.save(
                            update_fields=["status", "updated_at"]
                        )

                        changes = {
                            field: {"old": None, "new": value}
                            for field, value in capture_model_snapshot(
                                assignment, ASSIGNMENT_AUDIT_FIELDS
                            ).items()
                            if value not in (None, "")
                        }
                        changes["asset_status"] = {
                            "old": old_asset_status,
                            "new": asset.get_status_display(),
                        }
                        log_activity(
                            user=request.user,
                            action=AuditLog.ACTION_CREATE,
                            module="Assignment",
                            instance=assignment,
                            description=f"Assigned asset {asset.asset_tag} to {employee.employee_id} ({employee.first_name} {employee.last_name}).",
                            changes=changes,
                            request=request,
                        )

                        messages.success(
                            request,
                            f"Asset '{asset.asset_tag}' assigned to '{employee.employee_id}'.",
                        )
                        return redirect("assignment_list")

    else:
        form = AssignmentForm()

    context = {
        "form": form,
        "title": "Create New Assignment",
    }

    return render(
        request,
        "assignments/assignment_form.html",
        context
    )


@login_required
@permission_required("assignments.change_assignment", raise_exception=True)
def assignment_update(request, assignment_id):
    assignment = get_object_or_404(
        Assignment.objects.select_related("employee", "asset"),
        pk=assignment_id
    )

    if request.method == "POST":
        before_snapshot = capture_model_snapshot(assignment, ASSIGNMENT_AUDIT_FIELDS)
        form = AssignmentForm(request.POST, instance=assignment)

        if form.is_valid():
            new_asset_id = form.cleaned_data["asset"].pk
            old_asset_id = assignment.asset_id

            with transaction.atomic():
                locked_assets = {
                    asset.pk: asset
                    for asset in Asset.objects.select_for_update()
                    .filter(pk__in={old_asset_id, new_asset_id})
                    .order_by("pk")
                }

                current = Assignment.objects.select_for_update().get(
                    pk=assignment.pk
                )

                old_asset = locked_assets[old_asset_id]
                new_asset = locked_assets[new_asset_id]

                is_returned = current.return_date is not None

                if is_returned:
                    if new_asset_id != old_asset_id:
                        form.add_error(
                            "asset",
                            "Cannot change the asset on an already-returned assignment record.",
                        )
                else:
                    active_assignment = Assignment.objects.filter(
                        asset=new_asset,
                        return_date__isnull=True
                    ).exclude(pk=current.pk).exists()

                    if active_assignment:
                        form.add_error(
                            "asset",
                            "This asset is already assigned to another employee."
                        )

                    elif new_asset_id != old_asset_id and new_asset.status != "available":
                        form.add_error(
                            "asset",
                            "Only available assets can be assigned."
                        )
                    elif new_asset_id != old_asset_id and MaintenanceRecord.objects.filter(
                        asset=new_asset,
                        status__in=MaintenanceRecord.OPEN_STATUSES,
                    ).exists():
                        form.add_error(
                            "asset",
                            "This asset has an open maintenance record and cannot be assigned."
                        )
                    elif new_asset_id != old_asset_id and RepairRequest.objects.filter(
                        asset=new_asset,
                        status__in=RepairRequest.OPEN_STATUSES,
                    ).exists():
                        form.add_error(
                            "asset",
                            "This asset has an open repair request and cannot be assigned."
                        )

                if not form.errors:
                    updated = form.save()

                    if not is_returned:
                        # Update old asset status if the asset was changed on an active assignment.
                        if old_asset_id != new_asset_id:
                            if not Assignment.objects.filter(
                                asset=old_asset,
                                return_date__isnull=True
                            ).exists() and old_asset.status == "assigned":
                                old_asset.status = "available"
                                old_asset.save(update_fields=["status", "updated_at"])

                        new_asset.status = "assigned"
                        new_asset.save(update_fields=["status", "updated_at"])

                    diff = compute_field_changes(
                        before_snapshot, updated, ASSIGNMENT_AUDIT_FIELDS
                    )
                    log_activity(
                        user=request.user,
                        action=AuditLog.ACTION_UPDATE,
                        module="Assignment",
                        instance=updated,
                        description=f"Updated assignment for asset {updated.asset.asset_tag} ({updated.employee.employee_id}).",
                        changes=diff,
                        request=request,
                    )

                    messages.success(
                        request,
                        f"Assignment for '{new_asset.asset_tag}' updated successfully.",
                    )
                    return redirect("assignment_list")

    else:
        form = AssignmentForm(instance=assignment)

    context = {
        "form": form,
        "title": "Update Assignment",
        "assignment": assignment,
    }

    return render(
        request,
        "assignments/assignment_form.html",
        context
    )

@login_required
@permission_required("assignments.change_assignment", raise_exception=True)
def assignment_return(request, assignment_id):
    assignment = get_object_or_404(
        Assignment.objects.select_related("employee", "asset"),
        pk=assignment_id
    )

    if request.method == "POST":
        with transaction.atomic():
            asset = Asset.objects.select_for_update().get(
                pk=assignment.asset_id
            )

            current = Assignment.objects.select_for_update().get(
                pk=assignment.pk
            )

            if current.return_date is None:
                before_asset_status = asset.get_status_display()
                current.return_date = timezone.localdate()
                current.save(update_fields=["return_date", "updated_at"])

                # Check whether another active assignment exists
                other_active = Assignment.objects.filter(
                    asset=asset,
                    return_date__isnull=True
                ).exclude(pk=current.pk).exists()

                if other_active:
                    asset.status = "assigned"
                    asset.save(update_fields=["status", "updated_at"])
                elif asset.status == "assigned":
                    asset.status = "available"
                    asset.save(update_fields=["status", "updated_at"])

                return_changes = {
                    "return_date": {"old": None, "new": current.return_date},
                }
                if before_asset_status != asset.get_status_display():
                    return_changes["asset_status"] = {
                        "old": before_asset_status,
                        "new": asset.get_status_display(),
                    }
                log_activity(
                    user=request.user,
                    action=AuditLog.ACTION_RETURN,
                    module="Assignment",
                    instance=current,
                    description=f"Returned asset {asset.asset_tag} from {current.employee.employee_id} ({current.employee.first_name} {current.employee.last_name}).",
                    changes=return_changes,
                    request=request,
                )

                messages.success(
                    request,
                    f"Asset '{asset.asset_tag}' marked as returned.",
                )
            else:
                messages.info(request, "This assignment has already been returned.")

        return redirect("assignment_list")

    context = {
        "assignment": assignment,
    }

    return render(
        request,
        "assignments/assignment_confirm_return.html",
        context
    )


@login_required
@permission_required("assignments.delete_assignment", raise_exception=True)
def assignment_delete(request, assignment_id):
    assignment = get_object_or_404(
        Assignment.objects.select_related("employee", "asset"),
        pk=assignment_id,
    )

    if request.method == "POST":
        with transaction.atomic():
            asset = Asset.objects.select_for_update().get(pk=assignment.asset_id)
            current = Assignment.objects.select_for_update().get(pk=assignment.pk)
            assign_pk = current.pk
            assign_repr = str(current)
            deleted_snapshot = {
                field: {"old": value, "new": None}
                for field, value in capture_model_snapshot(
                    current, ASSIGNMENT_AUDIT_FIELDS
                ).items()
                if value not in (None, "")
            }
            was_active = current.return_date is None
            current.delete()

            if was_active:
                other_active = Assignment.objects.filter(
                    asset=asset,
                    return_date__isnull=True,
                ).exists()
                if not other_active and asset.status == "assigned":
                    asset.status = "available"
                    asset.save(update_fields=["status", "updated_at"])

            log_activity(
                user=request.user,
                action=AuditLog.ACTION_DELETE,
                module="Assignment",
                instance=current,
                object_id=assign_pk,
                object_repr=assign_repr,
                description=f"Deleted assignment {assign_repr}.",
                changes=deleted_snapshot,
                request=request,
            )

            messages.success(
                request,
                f"Assignment record for '{asset.asset_tag}' deleted.",
            )

        return redirect("assignment_list")

    context = {
        "assignment": assignment,
    }
    return render(
        request,
        "assignments/assignment_confirm_delete.html",
        context,
    )
