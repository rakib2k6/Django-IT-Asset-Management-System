from django.db import transaction

from apps.activity_logs.models import AuditLog
from apps.activity_logs.services import (
    capture_model_snapshot,
    compute_field_changes,
    log_activity,
)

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


def update_employee_atomic(employee_pk, form, *, user=None, request=None):
    """Update an Employee under a row lock so deactivation cannot race with active assignments."""
    with transaction.atomic():
        locked = Employee.objects.select_for_update().get(pk=employee_pk)
        before_snapshot = capture_model_snapshot(locked, EMPLOYEE_AUDIT_FIELDS)

        for field in EMPLOYEE_AUDIT_FIELDS:
            if field in form.cleaned_data:
                setattr(locked, field, form.cleaned_data[field])

        locked.clean()
        locked.save()

        diff = compute_field_changes(
            before_snapshot, locked, EMPLOYEE_AUDIT_FIELDS
        )
        log_activity(
            user=user,
            action=AuditLog.ACTION_UPDATE,
            module="Employee",
            instance=locked,
            description=(
                f"Updated employee {locked.employee_id} "
                f"({locked.first_name} {locked.last_name})."
            ),
            changes=diff,
            request=request,
        )
        return locked
