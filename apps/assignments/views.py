
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_date

from apps.assets.models import AssetCategory
from apps.employees.models import Employee

from .forms import AssignmentForm, AssignmentReturnForm, MultiAssetAssignmentForm
from .models import Assignment
from .services import (
    create_assignment_atomic,
    create_multiple_assignments_atomic,
    delete_assignment_atomic,
    return_assignment_atomic,
    update_assignment_atomic,
)


def _attach_validation_errors(form, exc):
    if hasattr(exc, "message_dict"):
        for field, msgs in exc.message_dict.items():
            for msg in msgs:
                form.add_error(field if field in form.fields else None, msg)
    else:
        for msg in exc.messages:
            form.add_error(None, msg)


@login_required
@permission_required("assignments.view_assignment", raise_exception=True)
def assignment_list(request):
    assignments = Assignment.objects.select_related(
        "employee", "asset", "asset__category", "assigned_by", "returned_by"
    ).all()

    # Search
    search_query = request.GET.get("q", "").strip()

    if search_query:
        assignments = assignments.filter(
            Q(assignment_number__icontains=search_query)
            | Q(employee__employee_id__icontains=search_query)
            | Q(employee__first_name__icontains=search_query)
            | Q(employee__last_name__icontains=search_query)
            | Q(asset__asset_tag__icontains=search_query)
            | Q(asset__name__icontains=search_query)
        )

    # Status filter
    status_filter = request.GET.get("status", "")

    if status_filter == "active":
        assignments = assignments.filter(return_date__isnull=True)

    elif status_filter == "overdue":
        assignments = assignments.filter(
            return_date__isnull=True,
            expected_return_date__isnull=False,
            expected_return_date__lt=timezone.localdate(),
        )

    elif status_filter == "returned":
        assignments = assignments.filter(return_date__isnull=False)

    # Employee filter
    employee_filter = request.GET.get("employee", "").strip()
    if employee_filter:
        if employee_filter.isdigit():
            assignments = assignments.filter(employee_id=int(employee_filter))
        else:
            messages.warning(request, "Invalid Employee filter ignored.")
            employee_filter = ""

    # Asset Category filter
    category_filter = request.GET.get("category", "").strip()
    if category_filter:
        if category_filter.isdigit():
            assignments = assignments.filter(asset__category_id=int(category_filter))
        else:
            messages.warning(request, "Invalid Asset Category filter ignored.")
            category_filter = ""

    # Assigned date filter
    assigned_date_filter = request.GET.get("assigned_date", "").strip()

    if assigned_date_filter:
        parsed_assigned_date = parse_date(assigned_date_filter)
        if parsed_assigned_date is not None:
            assignments = assignments.filter(assigned_date=parsed_assigned_date)
        else:
            messages.warning(request, "Invalid Assigned Date filter ignored. Use YYYY-MM-DD format.")
            assigned_date_filter = ""

    # Return date filter
    return_date_filter = request.GET.get("return_date", "").strip()

    if return_date_filter:
        parsed_return_date = parse_date(return_date_filter)
        if parsed_return_date is not None:
            assignments = assignments.filter(return_date=parsed_return_date)
        else:
            messages.warning(request, "Invalid Return Date filter ignored. Use YYYY-MM-DD format.")
            return_date_filter = ""

    paginator = Paginator(assignments, 15)
    page_obj = paginator.get_page(request.GET.get("page"))

    query_params = {}
    for key in ("q", "status", "employee", "category", "assigned_date", "return_date"):
        val = request.GET.get(key, "").strip()
        if val:
            query_params[key] = val

    context = {
        "assignments": page_obj,
        "page_obj": page_obj,
        "total_assignments": paginator.count,
        "search_query": search_query,
        "status_filter": status_filter,
        "employee_filter": employee_filter,
        "category_filter": category_filter,
        "assigned_date_filter": assigned_date_filter,
        "return_date_filter": return_date_filter,
        "employees": Employee.objects.order_by("employee_id"),
        "categories": AssetCategory.objects.order_by("name"),
        "filter_querystring": urlencode(query_params),
    }

    return render(
        request,
        "assignments/assignment_list.html",
        context
    )


@login_required
@permission_required("assignments.view_assignment", raise_exception=True)
def assignment_detail(request, assignment_id):
    assignment = get_object_or_404(
        Assignment.objects.select_related(
            "employee",
            "asset",
            "asset__category",
            "assigned_by",
            "returned_by",
        ),
        pk=assignment_id,
    )
    return render(
        request,
        "assignments/assignment_detail.html",
        {
            "assignment": assignment,
        },
    )


@login_required
@permission_required("assignments.add_assignment", raise_exception=True)
def assignment_create(request):
    if request.method == "POST":
        post_data = request.POST.copy()
        # Backward compatibility: accept legacy single "asset" field alongside "assets"
        if "assets" not in post_data and post_data.get("asset"):
            post_data.setlist("assets", post_data.getlist("asset"))

        form = MultiAssetAssignmentForm(post_data)

        if form.is_valid():
            try:
                created_list = create_multiple_assignments_atomic(
                    employee_pk=form.cleaned_data["employee"].pk,
                    asset_pks=[a.pk for a in form.cleaned_data["assets"]],
                    assigned_date=form.cleaned_data["assigned_date"],
                    expected_return_date=form.cleaned_data.get("expected_return_date"),
                    assign_condition=form.cleaned_data.get("assign_condition")
                    or Assignment.CONDITION_GOOD,
                    notes=form.cleaned_data.get("notes"),
                    user=request.user,
                    request=request,
                )
            except ValidationError as exc:
                _attach_validation_errors(form, exc)
            else:
                if len(created_list) == 1:
                    assignment = created_list[0]
                    messages.success(
                        request,
                        f"Assignment {assignment.assignment_number}: Asset '{assignment.asset.asset_tag}' assigned to '{assignment.employee.employee_id}'.",
                    )
                else:
                    tags = ", ".join(a.asset.asset_tag for a in created_list)
                    emp_id = created_list[0].employee.employee_id
                    messages.success(
                        request,
                        f"Created {len(created_list)} assignments for '{emp_id}': {tags}.",
                    )
                return redirect("assignment_list")

        selected_asset_ids = {str(v) for v in post_data.getlist("assets")}
    else:
        initial = {}
        selected_asset_ids = set()
        asset_param = (request.GET.get("asset") or "").strip()
        employee_param = (request.GET.get("employee") or "").strip()
        if asset_param.isdigit():
            initial["assets"] = [int(asset_param)]
            selected_asset_ids.add(asset_param)
        if employee_param.isdigit():
            initial["employee"] = int(employee_param)
        form = MultiAssetAssignmentForm(initial=initial)

    context = {
        "form": form,
        "title": "Create New Assignment",
        "is_create": True,
        "eligible_assets": form.eligible_assets,
        "asset_categories": AssetCategory.objects.order_by("name"),
        "selected_asset_ids": selected_asset_ids,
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
        Assignment.objects.select_related("employee", "asset", "assigned_by", "returned_by"),
        pk=assignment_id
    )

    if request.method == "POST":
        form = AssignmentForm(request.POST, instance=assignment)

        if form.is_valid():
            try:
                updated = update_assignment_atomic(
                    assignment.pk,
                    form,
                    user=request.user,
                    request=request,
                )
            except ValidationError as exc:
                _attach_validation_errors(form, exc)
            else:
                messages.success(
                    request,
                    f"Assignment {updated.assignment_number} for '{updated.asset.asset_tag}' updated successfully.",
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
        Assignment.objects.select_related("employee", "asset", "assigned_by", "returned_by"),
        pk=assignment_id
    )

    if request.method == "POST":
        post_data = request.POST.copy()
        if "return_date" not in post_data and "return_condition" not in post_data:
            post_data["return_date"] = timezone.localdate().isoformat()
            post_data["return_condition"] = Assignment.CONDITION_GOOD

        form = AssignmentReturnForm(
            post_data,
            assignment=assignment,
            user=request.user,
        )
        if assignment.return_date is not None:
            messages.info(request, "This assignment has already been returned.")
            return redirect("assignment_list")

        if form.is_valid():
            try:
                current, was_returned, followup_info = return_assignment_atomic(
                    assignment.pk,
                    user=request.user,
                    return_date=form.cleaned_data["return_date"],
                    return_condition=form.cleaned_data["return_condition"],
                    return_notes=form.cleaned_data.get("return_notes"),
                    damaged_followup=form.cleaned_data.get("damaged_followup")
                    or AssignmentReturnForm.FOLLOWUP_STATUS_ONLY,
                    request=request,
                )
            except ValidationError as exc:
                _attach_validation_errors(form, exc)
            else:
                if not was_returned:
                    messages.info(request, "This assignment has already been returned.")
                    return redirect("assignment_list")

                if current.return_condition == Assignment.CONDITION_DAMAGED:
                    if followup_info.get("warning"):
                        messages.warning(request, followup_info["warning"])
                    if followup_info.get("maintenance_record"):
                        maint = followup_info["maintenance_record"]
                        messages.success(
                            request,
                            f"Asset '{current.asset.asset_tag}' returned as Damaged and Maintenance Record #{maint.pk} opened.",
                        )
                        return redirect("maintenance:maintenance_detail", pk=maint.pk)
                    if followup_info.get("repair_redirect_url"):
                        messages.warning(
                            request,
                            f"Asset '{current.asset.asset_tag}' returned as Damaged and placed in Maintenance. Complete the Repair Request below.",
                        )
                        return redirect(followup_info["repair_redirect_url"])
                    messages.warning(
                        request,
                        f"Asset '{current.asset.asset_tag}' returned in Damaged condition and placed in Maintenance status.",
                    )
                else:
                    messages.success(
                        request,
                        f"Asset '{current.asset.asset_tag}' ({current.assignment_number}) marked as returned ({current.get_return_condition_display()}).",
                    )
                return redirect("assignment_list")
    else:
        form = AssignmentReturnForm(assignment=assignment, user=request.user)

    context = {
        "assignment": assignment,
        "form": form,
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
        Assignment.objects.select_related(
            "employee", "asset", "assigned_by", "returned_by"
        ),
        pk=assignment_id,
    )

    if request.method == "POST":
        try:
            asset = delete_assignment_atomic(
                assignment.pk,
                user=request.user,
                correction_reason=request.POST.get("correction_reason"),
                request=request,
            )
        except ValidationError as exc:
            messages.error(request, exc.messages[0])
            return redirect("assignment_detail", assignment_id=assignment.pk)

        messages.success(
            request,
            f"Active assignment {assignment.assignment_number} for '{asset.asset_tag}' removed.",
        )
        return redirect("assignment_list")

    context = {
        "assignment": assignment,
        "is_returned": assignment.return_date is not None,
    }
    return render(
        request,
        "assignments/assignment_confirm_delete.html",
        context,
    )
