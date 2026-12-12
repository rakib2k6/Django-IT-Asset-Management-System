
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.db import transaction
from django.db.models import ProtectedError
from django.shortcuts import render, redirect, get_object_or_404

from apps.activity_logs.models import AuditLog
from apps.activity_logs.services import (
    capture_model_snapshot,
    compute_field_changes,
    log_activity,
)

from .forms import EmployeeForm
from .models import Employee

EMPLOYEE_AUDIT_FIELDS = (
    "employee_id",
    "first_name",
    "last_name",
    "email",
    "phone",
    "department",
    "status",
)


@login_required
@permission_required("employees.view_employee", raise_exception=True)
def employee_list(request):
    employees = Employee.objects.all()

    context = {
        "employees": employees,
    }

    return render(request, "employees/employee_list.html", context)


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
        before_snapshot = capture_model_snapshot(employee, EMPLOYEE_AUDIT_FIELDS)
        form = EmployeeForm(request.POST, instance=employee)

        if form.is_valid():
            with transaction.atomic():
                updated = form.save()
                diff = compute_field_changes(
                    before_snapshot, updated, EMPLOYEE_AUDIT_FIELDS
                )
                log_activity(
                    user=request.user,
                    action=AuditLog.ACTION_UPDATE,
                    module="Employee",
                    instance=updated,
                    description=f"Updated employee {updated.employee_id} ({updated.first_name} {updated.last_name}).",
                    changes=diff,
                    request=request,
                )
            messages.success(
                request,
                f"Employee '{updated.employee_id}' updated successfully.",
            )
            return redirect("employee_list")

    else:
        form = EmployeeForm(instance=employee)

    context = {
        "form": form,
        "title": "Update Employee",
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
