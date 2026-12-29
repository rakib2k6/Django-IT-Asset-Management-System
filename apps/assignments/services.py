from django.core.exceptions import ValidationError
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from apps.activity_logs.models import AuditLog
from apps.activity_logs.services import (
    capture_model_snapshot,
    compute_field_changes,
    log_activity,
)
from apps.assets.models import Asset
from apps.employees.models import Employee
from apps.maintenance.forms import MaintenanceCreateForm
from apps.maintenance.models import MaintenanceRecord
from apps.maintenance.services import create_maintenance_record_atomic
from apps.warranty_repairs.models import RepairRequest

from .models import Assignment

ASSIGNMENT_AUDIT_FIELDS = (
    "assignment_number",
    "employee",
    "asset",
    "assigned_date",
    "expected_return_date",
    "assign_condition",
    "assigned_by",
    "return_date",
    "return_condition",
    "returned_by",
    "notes",
    "return_notes",
)


def _has_open_service_work(asset):
    """Return an error string if an asset has blocking open maintenance or repair work."""
    if MaintenanceRecord.objects.filter(
        asset=asset,
        status__in=MaintenanceRecord.OPEN_STATUSES,
    ).exists():
        return "This asset has an open maintenance record and cannot be assigned."
    if RepairRequest.objects.filter(
        asset=asset,
        status__in=RepairRequest.OPEN_STATUSES,
    ).exists():
        return "This asset has an open repair request and cannot be assigned."
    return None


def _asset_can_become_available(asset, *, exclude_assignment_pk=None):
    """Return True only when no active assignment or active repair/maintenance holds the asset."""
    other_active = (
        Assignment.objects.filter(asset=asset, return_date__isnull=True)
        .exclude(pk=exclude_assignment_pk)
        .exists()
    )
    if other_active:
        return False
    if MaintenanceRecord.objects.filter(asset=asset, status="in_progress").exists():
        return False
    if RepairRequest.objects.filter(
        asset=asset,
        status__in=RepairRequest.ACTIVE_EXECUTION_STATUSES,
    ).exists():
        return False
    return True


def create_multiple_assignments_atomic(
    *,
    employee_pk,
    asset_pks,
    assigned_date,
    expected_return_date=None,
    assign_condition=Assignment.CONDITION_GOOD,
    notes=None,
    user=None,
    request=None,
):
    """Atomically assign one or more assets to one active employee, creating one Assignment per asset.

    If any selected asset fails validation inside the database lock, the entire
    transaction is rolled back and no assignments are created.
    """
    unique_asset_pks = []
    seen = set()
    for pk in asset_pks:
        if pk not in seen:
            seen.add(pk)
            unique_asset_pks.append(pk)

    if not unique_asset_pks:
        raise ValidationError(
            {"assets": "Please select at least one available asset to assign."}
        )

    if expected_return_date and assigned_date and expected_return_date < assigned_date:
        raise ValidationError(
            {
                "expected_return_date": (
                    "Expected return date cannot be earlier than assigned date."
                )
            }
        )

    with transaction.atomic():
        employee = Employee.objects.select_for_update().get(pk=employee_pk)
        if employee.status != "active":
            raise ValidationError(
                {"employee": "Assets cannot be assigned to an inactive employee."}
            )

        # Lock all target assets in deterministic PK order to prevent deadlocks.
        locked_assets_map = {
            asset.pk: asset
            for asset in Asset.objects.select_for_update()
            .filter(pk__in=unique_asset_pks)
            .order_by("pk")
        }

        asset_errors = []
        ordered_assets = []
        for pk in unique_asset_pks:
            asset = locked_assets_map.get(pk)
            if asset is None:
                asset_errors.append(f"Asset with ID {pk} does not exist.")
                continue
            if Assignment.objects.filter(asset=asset, return_date__isnull=True).exists():
                asset_errors.append(
                    f"Asset '{asset.asset_tag}' is already assigned to another employee."
                )
            elif asset.status != "available":
                asset_errors.append(
                    f"Asset '{asset.asset_tag}' cannot be assigned "
                    f"(current status: {asset.get_status_display()})."
                )
            else:
                service_err = _has_open_service_work(asset)
                if service_err:
                    asset_errors.append(f"Asset '{asset.asset_tag}': {service_err}")
            ordered_assets.append(asset)

        if asset_errors:
            raise ValidationError({"assets": asset_errors})

        acting_user = (
            user if user is not None and getattr(user, "is_authenticated", False) else None
        )
        resolved_condition = assign_condition or Assignment.CONDITION_GOOD
        cleaned_notes = (notes or "").strip() or None

        created_assignments = []
        for asset in ordered_assets:
            assignment = Assignment(
                employee=employee,
                asset=asset,
                assigned_date=assigned_date,
                expected_return_date=expected_return_date,
                assign_condition=resolved_condition,
                assigned_by=acting_user,
                notes=cleaned_notes,
                return_date=None,
            )
            assignment.save()

            old_asset_status = asset.get_status_display()
            asset.status = "assigned"
            asset.save(update_fields=["status", "updated_at"])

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
                user=user,
                action=AuditLog.ACTION_CREATE,
                module="Assignment",
                instance=assignment,
                description=(
                    f"Assigned asset {asset.asset_tag} ({assignment.assignment_number}) to "
                    f"{employee.employee_id} ({employee.first_name} {employee.last_name})."
                ),
                changes=changes,
                request=request,
            )
            created_assignments.append(assignment)

        return created_assignments


def create_assignment_atomic(form, *, user, request=None):
    """Create an active assignment atomically, locking Employee and Asset and syncing Asset status."""
    with transaction.atomic():
        employee = Employee.objects.select_for_update().get(
            pk=form.cleaned_data["employee"].pk
        )
        asset = Asset.objects.select_for_update().get(
            pk=form.cleaned_data["asset"].pk
        )

        errors = {}
        if form.cleaned_data.get("return_date"):
            errors["return_date"] = "Return date cannot be set when creating an assignment."
        expected_ret = form.cleaned_data.get("expected_return_date")
        assigned_dt = form.cleaned_data.get("assigned_date")
        if expected_ret and assigned_dt and expected_ret < assigned_dt:
            errors["expected_return_date"] = (
                "Expected return date cannot be earlier than assigned date."
            )
        if employee.status != "active":
            errors["employee"] = "Assets cannot be assigned to an inactive employee."

        if Assignment.objects.filter(asset=asset, return_date__isnull=True).exists():
            errors["asset"] = "This asset is already assigned."
        elif asset.status != "available":
            errors["asset"] = "Only available assets can be assigned."
        else:
            service_err = _has_open_service_work(asset)
            if service_err:
                errors["asset"] = service_err

        if errors:
            raise ValidationError(errors)

        assignment = form.save(commit=False)
        assignment.employee = employee
        assignment.asset = asset
        assignment.assigned_by = (
            user if user is not None and getattr(user, "is_authenticated", False) else None
        )
        assignment.assign_condition = (
            form.cleaned_data.get("assign_condition") or Assignment.CONDITION_GOOD
        )
        assignment.return_date = None
        assignment.save()

        old_asset_status = asset.get_status_display()
        asset.status = "assigned"
        asset.save(update_fields=["status", "updated_at"])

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
            user=user,
            action=AuditLog.ACTION_CREATE,
            module="Assignment",
            instance=assignment,
            description=(
                f"Assigned asset {asset.asset_tag} ({assignment.assignment_number}) to "
                f"{employee.employee_id} ({employee.first_name} {employee.last_name})."
            ),
            changes=changes,
            request=request,
        )
        return assignment


def update_assignment_atomic(assignment_pk, form, *, user, request=None):
    """Update an assignment atomically while locking historical returned custody fields."""
    with transaction.atomic():
        current = Assignment.objects.select_for_update().get(pk=assignment_pk)
        new_employee_id = form.cleaned_data["employee"].pk
        new_asset_id = form.cleaned_data["asset"].pk
        old_employee_id = current.employee_id
        old_asset_id = current.asset_id

        locked_employees = {
            emp.pk: emp
            for emp in Employee.objects.select_for_update()
            .filter(pk__in={old_employee_id, new_employee_id})
            .order_by("pk")
        }
        locked_assets = {
            asset.pk: asset
            for asset in Asset.objects.select_for_update()
            .filter(pk__in={old_asset_id, new_asset_id})
            .order_by("pk")
        }

        old_asset = locked_assets[old_asset_id]
        new_asset = locked_assets[new_asset_id]
        new_employee = locked_employees[new_employee_id]
        before_snapshot = capture_model_snapshot(current, ASSIGNMENT_AUDIT_FIELDS)

        is_returned = current.return_date is not None
        errors = {}

        if is_returned:
            if new_employee_id != old_employee_id:
                errors["employee"] = "Cannot change employee on an already-returned assignment record."
            if new_asset_id != old_asset_id:
                errors["asset"] = "Cannot change the asset on an already-returned assignment record."
            if form.cleaned_data["assigned_date"] != current.assigned_date:
                errors["assigned_date"] = "Cannot change assigned date on an already-returned assignment record."
            if (
                "expected_return_date" in form.data
                and form.cleaned_data.get("expected_return_date") != current.expected_return_date
            ):
                errors["expected_return_date"] = (
                    "Cannot change expected return date on an already-returned assignment record."
                )
            if (
                "assign_condition" in form.data
                and form.cleaned_data.get("assign_condition") != current.assign_condition
            ):
                errors["assign_condition"] = (
                    "Cannot change assignment condition on an already-returned assignment record."
                )
        else:
            expected_ret = form.cleaned_data.get("expected_return_date")
            assigned_dt = form.cleaned_data.get("assigned_date")
            if expected_ret and assigned_dt and expected_ret < assigned_dt:
                errors["expected_return_date"] = (
                    "Expected return date cannot be earlier than assigned date."
                )
            if new_employee_id != old_employee_id and new_employee.status != "active":
                errors["employee"] = "Assets cannot be assigned to an inactive employee."

            active_conflict = (
                Assignment.objects.filter(asset=new_asset, return_date__isnull=True)
                .exclude(pk=current.pk)
                .exists()
            )
            if active_conflict:
                errors["asset"] = "This asset is already assigned to another employee."
            elif new_asset_id != old_asset_id:
                if new_asset.status != "available":
                    errors["asset"] = "Only available assets can be assigned."
                else:
                    service_err = _has_open_service_work(new_asset)
                    if service_err:
                        errors["asset"] = service_err
            elif new_asset.status in ("maintenance", "retired"):
                errors["asset"] = (
                    f"Cannot keep an active assignment while asset status is {new_asset.get_status_display()}."
                )

        if errors:
            raise ValidationError(errors)

        updated = form.save(commit=False)
        updated.assignment_number = current.assignment_number
        updated.assigned_by_id = current.assigned_by_id
        updated.returned_by_id = current.returned_by_id
        updated.return_condition = current.return_condition
        updated.return_notes = current.return_notes
        if is_returned:
            updated.employee_id = old_employee_id
            updated.asset_id = old_asset_id
            updated.assigned_date = current.assigned_date
            updated.expected_return_date = current.expected_return_date
            updated.assign_condition = current.assign_condition
            updated.return_date = current.return_date
        updated.save()

        extra_changes = {}
        if not is_returned:
            if old_asset_id != new_asset_id:
                if old_asset.status == "assigned" and _asset_can_become_available(
                    old_asset, exclude_assignment_pk=updated.pk
                ):
                    old_status_display = old_asset.get_status_display()
                    old_asset.status = "available"
                    old_asset.save(update_fields=["status", "updated_at"])
                    extra_changes["previous_asset_status"] = {
                        "old": old_status_display,
                        "new": old_asset.get_status_display(),
                    }

            if new_asset.status != "assigned":
                new_status_old = new_asset.get_status_display()
                new_asset.status = "assigned"
                new_asset.save(update_fields=["status", "updated_at"])
                extra_changes["asset_status"] = {
                    "old": new_status_old,
                    "new": new_asset.get_status_display(),
                }

        diff = compute_field_changes(
            before_snapshot, updated, ASSIGNMENT_AUDIT_FIELDS
        )
        diff.update(extra_changes)
        log_activity(
            user=user,
            action=AuditLog.ACTION_UPDATE,
            module="Assignment",
            instance=updated,
            description=(
                f"Updated assignment {updated.assignment_number} for asset {updated.asset.asset_tag} "
                f"({updated.employee.employee_id})."
            ),
            changes=diff,
            request=request,
        )
        return updated


def return_assignment_atomic(
    assignment_pk,
    *,
    user,
    return_date=None,
    return_condition=Assignment.CONDITION_GOOD,
    return_notes=None,
    damaged_followup="status_only",
    request=None,
):
    """Mark an active assignment as returned atomically and coordinate Asset / Maintenance lifecycle."""
    with transaction.atomic():
        current = (
            Assignment.objects.select_for_update()
            .select_related("employee", "asset")
            .get(pk=assignment_pk)
        )
        asset = Asset.objects.select_for_update().get(pk=current.asset_id)

        if current.return_date is not None:
            return current, False, {}

        resolved_date = return_date or timezone.localdate()
        if resolved_date < current.assigned_date:
            raise ValidationError(
                {"return_date": "Return date cannot be earlier than the assigned date."}
            )

        valid_conditions = {choice[0] for choice in Assignment.RETURN_CONDITION_CHOICES}
        if return_condition not in valid_conditions:
            raise ValidationError({"return_condition": "Invalid return condition selected."})

        cleaned_return_notes = (return_notes or "").strip() or None
        acting_user = (
            user if user is not None and getattr(user, "is_authenticated", False) else None
        )
        before_snapshot = capture_model_snapshot(current, ASSIGNMENT_AUDIT_FIELDS)
        before_asset_status = asset.get_status_display()

        current.return_date = resolved_date
        current.return_condition = return_condition
        current.returned_by = acting_user
        current.return_notes = cleaned_return_notes
        current.save(
            update_fields=[
                "return_date",
                "return_condition",
                "returned_by",
                "return_notes",
                "updated_at",
            ]
        )

        followup_info = {
            "maintenance_record": None,
            "repair_redirect_url": None,
            "warning": None,
        }

        if return_condition == Assignment.CONDITION_DAMAGED:
            if asset.status != "retired":
                open_maint = MaintenanceRecord.objects.filter(
                    asset=asset,
                    status__in=MaintenanceRecord.OPEN_STATUSES,
                ).first()
                open_repair = RepairRequest.objects.filter(
                    asset=asset,
                    status__in=RepairRequest.OPEN_STATUSES,
                ).first()

                can_create_maint = bool(
                    acting_user
                    and (
                        acting_user.is_superuser
                        or acting_user.has_perm("maintenance.add_maintenancerecord")
                    )
                )
                can_create_repair = bool(
                    acting_user
                    and (
                        acting_user.is_superuser
                        or acting_user.has_perm("warranty_repairs.add_repairrequest")
                    )
                )

                if open_maint or open_repair:
                    asset.status = "maintenance"
                    asset.save(update_fields=["status", "updated_at"])
                    if damaged_followup in ("create_maintenance", "create_repair"):
                        followup_info["warning"] = (
                            f"Asset '{asset.asset_tag}' already has an open "
                            f"{'maintenance record' if open_maint else 'repair request'}; "
                            "no duplicate record was created."
                        )
                elif damaged_followup == "create_maintenance" and can_create_maint:
                    created_maint = None
                    try:
                        with transaction.atomic():
                            asset.status = "available"
                            asset.save(update_fields=["status", "updated_at"])
                            maint_form = MaintenanceCreateForm(
                                data={
                                    "asset": asset.pk,
                                    "issue_title": f"Returned damaged ({current.assignment_number})",
                                    "description": (
                                        cleaned_return_notes
                                        or f"Asset {asset.asset_tag} returned in damaged condition by {current.employee}."
                                    ),
                                    "maintenance_type": "repair",
                                    "priority": "medium",
                                    "status": "in_progress",
                                    "reported_date": resolved_date.isoformat(),
                                    "start_date": resolved_date.isoformat(),
                                }
                            )
                            if maint_form.is_valid():
                                created_maint = create_maintenance_record_atomic(
                                    maint_form,
                                    acting_user,
                                    request=request,
                                )
                            else:
                                raise ValidationError(maint_form.errors.get_json_data())
                    except ValidationError:
                        asset.refresh_from_db()
                        asset.status = "maintenance"
                        asset.save(update_fields=["status", "updated_at"])
                        followup_info["warning"] = (
                            f"Asset '{asset.asset_tag}' was placed in Maintenance status, "
                            "but a Maintenance Record could not be auto-created. Please open Maintenance manually."
                        )
                    else:
                        asset.refresh_from_db()
                        followup_info["maintenance_record"] = created_maint
                else:
                    asset.status = "maintenance"
                    asset.save(update_fields=["status", "updated_at"])
                    if damaged_followup == "create_repair" and can_create_repair:
                        followup_info["repair_redirect_url"] = (
                            f"{reverse('warranty_repairs:repair_create')}"
                            f"?asset={asset.pk}&employee={current.employee_id}"
                        )
        else:
            if asset.status == "assigned":
                if _asset_can_become_available(asset, exclude_assignment_pk=current.pk):
                    asset.status = "available"
                    asset.save(update_fields=["status", "updated_at"])
            elif not _asset_can_become_available(asset, exclude_assignment_pk=current.pk):
                if (
                    Assignment.objects.filter(asset=asset, return_date__isnull=True)
                    .exclude(pk=current.pk)
                    .exists()
                ):
                    asset.status = "assigned"
                    asset.save(update_fields=["status", "updated_at"])

        return_changes = compute_field_changes(
            before_snapshot, current, ASSIGNMENT_AUDIT_FIELDS
        )
        if before_asset_status != asset.get_status_display():
            return_changes["asset_status"] = {
                "old": before_asset_status,
                "new": asset.get_status_display(),
            }
        log_activity(
            user=user,
            action=AuditLog.ACTION_RETURN,
            module="Assignment",
            instance=current,
            description=(
                f"Returned asset {asset.asset_tag} ({current.assignment_number}) from "
                f"{current.employee.employee_id} "
                f"({current.employee.first_name} {current.employee.last_name}) "
                f"in '{current.get_return_condition_display()}' condition."
            ),
            changes=return_changes,
            request=request,
        )
        return current, True, followup_info


def delete_assignment_atomic(
    assignment_pk,
    *,
    user,
    correction_reason=None,
    request=None,
):
    """Delete an active assignment as an administrative correction; block deleting returned history."""
    with transaction.atomic():
        current = (
            Assignment.objects.select_for_update()
            .select_related("employee", "asset")
            .get(pk=assignment_pk)
        )
        asset = Asset.objects.select_for_update().get(pk=current.asset_id)

        if current.return_date is not None:
            raise ValidationError(
                "Returned assignment history cannot be deleted. Historical custody records are preserved for audit traceability."
            )

        assign_pk = current.pk
        assign_repr = str(current)
        cleaned_reason = (correction_reason or "").strip()
        deleted_snapshot = {
            field: {"old": value, "new": None}
            for field, value in capture_model_snapshot(
                current, ASSIGNMENT_AUDIT_FIELDS
            ).items()
            if value not in (None, "")
        }
        if cleaned_reason:
            deleted_snapshot["correction_reason"] = {"old": None, "new": cleaned_reason}

        old_asset_status = asset.get_status_display()
        current.delete()

        if asset.status == "assigned" and _asset_can_become_available(asset):
            asset.status = "available"
            asset.save(update_fields=["status", "updated_at"])
            deleted_snapshot["asset_status"] = {
                "old": old_asset_status,
                "new": asset.get_status_display(),
            }

        desc = f"Deleted active assignment {assign_repr} (administrative correction)."
        if cleaned_reason:
            desc = f"{desc} Reason: {cleaned_reason}"

        log_activity(
            user=user,
            action=AuditLog.ACTION_DELETE,
            module="Assignment",
            instance=current,
            object_id=assign_pk,
            object_repr=assign_repr,
            description=desc,
            changes=deleted_snapshot,
            request=request,
        )
        return asset


def sync_asset_status_after_admin_save(assignment, *, old_asset_id=None):
    """Synchronize Asset.status when an Assignment is saved through Django Admin."""
    with transaction.atomic():
        if old_asset_id and old_asset_id != assignment.asset_id:
            old_asset = Asset.objects.select_for_update().get(pk=old_asset_id)
            if old_asset.status == "assigned" and _asset_can_become_available(
                old_asset, exclude_assignment_pk=assignment.pk
            ):
                old_asset.status = "available"
                old_asset.save(update_fields=["status", "updated_at"])

        asset = Asset.objects.select_for_update().get(pk=assignment.asset_id)
        if assignment.return_date is None:
            if asset.status != "assigned":
                asset.status = "assigned"
                asset.save(update_fields=["status", "updated_at"])
        elif assignment.return_condition == Assignment.CONDITION_DAMAGED:
            if asset.status != "retired":
                asset.status = "maintenance"
                asset.save(update_fields=["status", "updated_at"])
        elif asset.status == "assigned" and _asset_can_become_available(
            asset, exclude_assignment_pk=assignment.pk
        ):
            asset.status = "available"
            asset.save(update_fields=["status", "updated_at"])
