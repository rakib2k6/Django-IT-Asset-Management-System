
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import ProtectedError, Q
from django.shortcuts import render, redirect, get_object_or_404

from apps.activity_logs.models import AuditLog
from apps.activity_logs.services import (
    capture_model_snapshot,
    log_activity,
)

from .forms import EmployeeForm
from .models import Employee
from .services import EMPLOYEE_AUDIT_FIELDS, update_employee_atomic


@login_required
@permission_required("employees.view_employee", raise_exception=True)
def employee_list(request):
    employees_qs = Employee.objects.select_related("user").all()

    search_query = request.GET.get("q", "").strip()
    if search_query:
        employees_qs = employees_qs.filter(
            Q(employee_id__icontains=search_query)
            | Q(first_name__icontains=search_query)
            | Q(last_name__icontains=search_query)
            | Q(email__icontains=search_query)
            | Q(phone__icontains=search_query)
            | Q(department__icontains=search_query)
        )

    selected_status = request.GET.get("status", "").strip()
    valid_statuses = {choice[0] for choice in Employee.STATUS_CHOICES}
    if selected_status:
        if selected_status in valid_statuses:
            employees_qs = employees_qs.filter(status=selected_status)
        else:
            messages.warning(request, "Invalid employee status filter ignored.")
            selected_status = ""

    selected_department = request.GET.get("department", "").strip()
    if selected_department:
        employees_qs = employees_qs.filter(department__iexact=selected_department)

    departments = (
        Employee.objects.exclude(department="")
        .values_list("department", flat=True)
        .distinct()
        .order_by("department")
    )

    paginator = Paginator(employees_qs, 15)
    page_obj = paginator.get_page(request.GET.get("page"))

    query_params = {}
    for key in ("q", "status", "department"):
        val = request.GET.get(key, "").strip()
        if val:
            query_params[key] = val

    context = {
        "employees": page_obj,
        "page_obj": page_obj,
        "total_employees": paginator.count,
        "active_count": employees_qs.filter(status="active").count(),
        "departments": departments,
        "search_query": search_query,
        "selected_status": selected_status,
        "selected_department": selected_department,
        "status_choices": Employee.STATUS_CHOICES,
        "filter_querystring": urlencode(query_params),
    }

    return render(request, "employees/employee_list.html", context)


@login_required
@permission_required("employees.view_employee", raise_exception=True)
def employee_detail(request, pk):
    employee = get_object_or_404(Employee.objects.select_related("user"), pk=pk)

    can_view_assignments = (
        request.user.is_superuser
        or request.user.has_perm("assignments.view_assignment")
    )
    if can_view_assignments:
        assignments_qs = employee.assignments.select_related(
            "asset", "asset__category"
        ).order_by("-assigned_date", "-created_at")
        active_assignments_count = employee.assignments.filter(
            return_date__isnull=True
        ).count()
        returned_assignments_count = employee.assignments.filter(
            return_date__isnull=False
        ).count()
        total_assignments_count = active_assignments_count + returned_assignments_count
        assignments = list(assignments_qs)
    else:
        assignments = []
        active_assignments_count = 0
        returned_assignments_count = 0
        total_assignments_count = 0
    tickets = (
        employee.support_tickets.select_related("asset", "assigned_to").order_by(
            "-created_at"
        )
        if request.user.is_superuser or request.user.has_perm("helpdesk.view_supportticket")
        else []
    )
    repairs = (
        employee.repair_requests.select_related("asset", "repair_shop").order_by(
            "-reported_date", "-created_at"
        )
        if request.user.is_superuser or request.user.has_perm("warranty_repairs.view_repairrequest")
        else []
    )

    return render(
        request,
        "employees/employee_detail.html",
        {
            "employee": employee,
            "assignments": assignments,
            "active_assignments_count": active_assignments_count,
            "returned_assignments_count": returned_assignments_count,
            "total_assignments_count": total_assignments_count,
            "tickets": tickets,
            "repairs": repairs,
        },
    )


@login_required
@permission_required("employees.add_employee", raise_exception=True)
def employee_create(request):
    if request.method == "POST":
        form = EmployeeForm(request.POST)

        if form.is_valid():
            with transaction.atomic():
                employee = form.save()
                log_activity(
                    user=request.user,
                    action=AuditLog.ACTION_CREATE,
                    module="Employee",
                    instance=employee,
                    description=f"Created employee {employee.employee_id} ({employee.first_name} {employee.last_name}).",
                    changes={
                        field: {"old": None, "new": value}
                        for field, value in capture_model_snapshot(
                            employee, EMPLOYEE_AUDIT_FIELDS
                        ).items()
                        if value not in (None, "")
                    },
                    request=request,
                )
            messages.success(
                request,
                f"Employee '{employee.employee_id} - {employee.first_name} {employee.last_name}' added successfully.",
            )
            return redirect("employee_list")

    else:
        form = EmployeeForm()

    context = {
        "form": form,
        "title": "Add Employee",
    }

    return render(request, "employees/employee_form.html", context)


@login_required
@permission_required("employees.change_employee", raise_exception=True)
def employee_update(request, pk):
    employee = get_object_or_404(Employee, pk=pk)

    if request.method == "POST":
        form = EmployeeForm(request.POST, instance=employee)

        if form.is_valid():
            try:
                updated = update_employee_atomic(
                    employee.pk,
                    form,
                    user=request.user,
                    request=request,
                )
            except ValidationError as exc:
                for field, msgs in exc.message_dict.items():
                    for msg in msgs:
                        form.add_error(field if field in form.fields else None, msg)
            else:
                messages.success(
                    request,
                    f"Employee '{updated.employee_id}' updated successfully.",
                )
                return redirect("employee_list")

    else:
        form = EmployeeForm(instance=employee)

    active_holding_count = employee.assignments.filter(return_date__isnull=True).count()
    context = {
        "form": form,
        "title": "Update Employee",
        "employee": employee,
        "active_holding_count": active_holding_count,
    }

    return render(request, "employees/employee_form.html", context)


@login_required
@permission_required("employees.delete_employee", raise_exception=True)
def employee_delete(request, pk):
    employee = get_object_or_404(Employee, pk=pk)

    if request.method == "POST":
        emp_label = f"{employee.employee_id} - {employee.first_name} {employee.last_name}"
        emp_pk = employee.pk
        deleted_snapshot = {
            field: {"old": value, "new": None}
            for field, value in capture_model_snapshot(
                employee, EMPLOYEE_AUDIT_FIELDS
            ).items()
            if value not in (None, "")
        }
        try:
            with transaction.atomic():
                employee.delete()
                log_activity(
                    user=request.user,
                    action=AuditLog.ACTION_DELETE,
                    module="Employee",
                    instance=employee,
                    object_id=emp_pk,
                    object_repr=emp_label,
                    description=f"Deleted employee {emp_label}.",
                    changes=deleted_snapshot,
                    request=request,
                )
        except ProtectedError:
            messages.error(
                request,
                f"Cannot delete employee '{emp_label}' because asset assignment records exist. Set status to Inactive instead.",
            )
            return redirect("employee_list")

        messages.success(request, f"Employee '{emp_label}' deleted successfully.")
        return redirect("employee_list")

    context = {
        "employee": employee,
    }

    return render(request, "employees/employee_confirm_delete.html", context)
