
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.db.models import ProtectedError
from django.shortcuts import render, redirect, get_object_or_404
from .models import Employee
from .forms import EmployeeForm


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
            employee = form.save()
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
            updated = form.save()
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
        try:
            employee.delete()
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
