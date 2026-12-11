
from django.contrib.auth.decorators import login_required, permission_required
from django.shortcuts import render, redirect, get_object_or_404
from django.db import transaction

from .models import Assignment
from .forms import AssignmentForm
from apps.assets.models import Asset
from apps.maintenance.models import MaintenanceRecord
from django.utils import timezone
from django.db.models import Q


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
    assigned_date_filter = request.GET.get("assigned_date", "")

    if assigned_date_filter:
        assignments = assignments.filter(
            assigned_date=assigned_date_filter
        )

    context = {
        "assignments": assignments,
        "total_assignments": assignments.count(),
        "search_query": search_query,
        "status_filter": status_filter,
        "assigned_date_filter": assigned_date_filter,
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
                    asset = get_object_or_404(
                        Asset.objects.select_for_update(),
                        pk=form.cleaned_data["asset"].pk
                    )

                    active_assignment = Assignment.objects.filter(
                        asset=asset,
                        return_date__isnull=True
                    ).exists()

                    if active_assignment:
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
                    else:
                        assignment = form.save(commit=False)
                        assignment.return_date = None
                        assignment.save()

                        asset.status = "assigned"
                        asset.save(
                            update_fields=["status", "updated_at"]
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

                new_return_date = form.cleaned_data.get("return_date")

                if new_return_date is None:
                    active_assignment = Assignment.objects.filter(
                        asset=new_asset,
                        return_date__isnull=True
                    ).exclude(pk=current.pk).exists()

                    if active_assignment:
                        form.add_error(
                            "asset",
                            "This asset is already assigned to another employee."
                        )

                    elif (
                        new_asset_id != old_asset_id
                        or current.return_date is not None
                    ) and new_asset.status != "available":
                        form.add_error(
                            "asset",
                            "Only available assets can be assigned."
                        )

                if form.is_valid():
                    form.save()

                    # Update old asset status if the asset was changed.
                    if old_asset_id != new_asset_id:
                        if not Assignment.objects.filter(
                            asset=old_asset,
                            return_date__isnull=True
                        ).exists():
                            if old_asset.status == "assigned":
                                old_asset.status = "available"
                                old_asset.save(
                                    update_fields=["status", "updated_at"]
                                )

                    # Update new asset status.
                    if new_return_date is None:
                        new_asset.status = "assigned"

                    elif not Assignment.objects.filter(
                        asset=new_asset,
                        return_date__isnull=True
                    ).exists():
                        if new_asset.status == "assigned":
                            new_asset.status = "available"

                    new_asset.save(
                        update_fields=["status", "updated_at"]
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
                current.return_date = timezone.localdate()
                current.save(update_fields=["return_date", "updated_at"])

                # Check whether another active assignment exists
                other_active = Assignment.objects.filter(
                    asset=asset,
                    return_date__isnull=True
                ).exclude(pk=current.pk).exists()

                if other_active:
                    asset.status = "assigned"
                else:
                    asset.status = "available"

                asset.save(update_fields=["status", "updated_at"])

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

        return redirect("assignment_list")

    context = {
        "assignment": assignment,
    }
    return render(
        request,
        "assignments/assignment_confirm_delete.html",
        context,
    )
