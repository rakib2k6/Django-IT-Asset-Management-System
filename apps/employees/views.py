
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from .models import Employee
from .forms import EmployeeForm


@login_required
def employee_list(request):
    employees = Employee.objects.all()

    context = {
        "employees": employees,
    }

    return render(request, "employees/employee_list.html", context)


@login_required
def employee_create(request):
    if request.method == "POST":
        form = EmployeeForm(request.POST)

        if form.is_valid():
            form.save()
            return redirect("employee_list")

    else:
        form = EmployeeForm()

    context = {
        "form": form,
        "title": "Add Employee",
    }

    return render(request, "employees/employee_form.html", context)


@login_required
def employee_update(request, pk):
    employee = get_object_or_404(Employee, pk=pk)

    if request.method == "POST":
        form = EmployeeForm(request.POST, instance=employee)

        if form.is_valid():
            form.save()
            return redirect("employee_list")

    else:
        form = EmployeeForm(instance=employee)

    context = {
        "form": form,
        "title": "Update Employee",
    }

    return render(request, "employees/employee_form.html", context)


@login_required
def employee_delete(request, pk):
    employee = get_object_or_404(Employee, pk=pk)

    if request.method == "POST":
        employee.delete()
        return redirect("employee_list")

    context = {
        "employee": employee,
    }

    return render(request, "employees/employee_confirm_delete.html", context)
