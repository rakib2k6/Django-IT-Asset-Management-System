from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.activity_logs.models import AuditLog
from apps.activity_logs.services import (
    capture_model_snapshot,
    compute_field_changes,
    log_activity,
)
from apps.assets.models import Asset
from apps.assets.services import can_asset_return_to_available
from apps.assignments.models import Assignment
from apps.maintenance.models import MaintenanceRecord

from .models import RepairRequest

REPAIR_AUDIT_FIELDS = (
    "repair_number",
    "asset",
    "employee",
    "ticket",
    "repair_type",
    "repair_shop",
    "priority",
    "assigned_technician",
    "warranty",
    "status",
    "reported_date",
    "started_date",
    "sent_date",
    "expected_return_date",
    "actual_return_date",
    "estimated_cost",
    "actual_cost",
    "diagnosis",
    "work_performed",
    "parts_used",
    "resolution_notes",
    "ready_for_use",
)

ALLOWED_INITIAL_REPAIR_STATUSES = (
    RepairRequest.STATUS_REQUESTED,
    RepairRequest.STATUS_DIAGNOSING,
)


def _sync_asset_for_repair(asset, repair, target_status, *, previous_status=None):
    """Synchronize Asset.status atomically when RepairRequest enters or leaves execution."""
    if target_status in RepairRequest.ACTIVE_EXECUTION_STATUSES:
        if asset.status == "retired":
            raise ValidationError({"asset": "Retired assets cannot enter repair execution."})

        if (
            Assignment.objects.filter(asset=asset, return_date__isnull=True).exists()
            or asset.status == "assigned"
        ):
            raise ValidationError({
                "asset": "This asset has an active assignment. Return the asset before starting or dispatching a repair."
            })

        other_active_repair = (
            RepairRequest.objects.filter(
                asset=asset,
                status__in=RepairRequest.ACTIVE_EXECUTION_STATUSES,
            )
            .exclude(pk=repair.pk)
            .exists()
        )
        if other_active_repair:
            raise ValidationError({
                "asset": "Another active repair request is already running for this asset."
            })

        other_active_maint = MaintenanceRecord.objects.filter(
            asset=asset,
            status="in_progress",
        ).exclude(repair_request_id=repair.pk).exists()
        if other_active_maint:
            raise ValidationError({
                "asset": "An in-progress maintenance record already exists for this asset."
            })

        if asset.status != "maintenance":
            asset.status = "maintenance"
            asset.save(update_fields=["status", "updated_at"])
        return

    if target_status in RepairRequest.CLOSED_STATUSES:
        if asset.status == "retired":
            return

        # Cancelling a repair that never entered active execution must not alter asset status.
        if (
            target_status == RepairRequest.STATUS_CANCELLED
            and previous_status is not None
            and previous_status not in RepairRequest.ACTIVE_EXECUTION_STATUSES
        ):
            return

        if asset.status == "maintenance" and can_asset_return_to_available(
            asset, exclude_repair_pk=repair.pk
        ):
            restore = (
                repair.previous_asset_status
                if repair.previous_asset_status == "available"
                else "available"
            )
            asset.status = restore
            asset.save(update_fields=["status", "updated_at"])


def create_repair_request_atomic(form, user, request=None):
    """Create a RepairRequest atomically, validating assignment/asset/duplicate eligibility."""
    with transaction.atomic():
        asset = Asset.objects.select_for_update().get(pk=form.cleaned_data["asset"].pk)
        repair = form.save(commit=False)
        repair.created_by = user

        if asset.status == "retired":
            raise ValidationError({"asset": "Retired assets cannot have repair requests created."})

        if repair.status not in ALLOWED_INITIAL_REPAIR_STATUSES:
            raise ValidationError({
                "status": "New repair requests must start in Requested or Diagnosing status."
            })

        if RepairRequest.objects.filter(
            asset=asset,
            status__in=RepairRequest.OPEN_STATUSES,
        ).exists():
            raise ValidationError({
                "asset": "An open repair request already exists for this asset."
            })

        if repair.status in RepairRequest.ACTIVE_EXECUTION_STATUSES:
            if (
                Assignment.objects.filter(asset=asset, return_date__isnull=True).exists()
                or asset.status == "assigned"
            ):
                raise ValidationError({
                    "asset": "This asset has an active assignment. Return the asset before starting or dispatching a repair."
                })
            if asset.status not in ("available", "maintenance"):
                raise ValidationError({"asset": "Only available assets can enter active repair execution."})

        repair.previous_asset_status = asset.status if asset.status == "available" else "available"

        today = timezone.localdate()
        if repair.status == RepairRequest.STATUS_IN_PROGRESS and not repair.started_date:
            repair.started_date = max(today, repair.reported_date)
        if repair.status == RepairRequest.STATUS_SENT_TO_SHOP and not repair.sent_date:
            repair.sent_date = max(today, repair.reported_date)

        old_asset_status = asset.get_status_display()
        repair.full_clean()
        repair.save()

        _sync_asset_for_repair(asset, repair, repair.status, previous_status=None)

        changes = {
            field: {"old": None, "new": value}
            for field, value in capture_model_snapshot(
                repair, REPAIR_AUDIT_FIELDS
            ).items()
            if value not in (None, "")
        }
        if old_asset_status != asset.get_status_display():
            changes["asset_status"] = {
                "old": old_asset_status,
                "new": asset.get_status_display(),
            }
        log_activity(
            user=user,
            action=AuditLog.ACTION_CREATE,
            module="RepairRequest",
            instance=repair,
            description=f"Created {repair.get_repair_type_display().lower()} repair {repair.repair_number} for {asset.asset_tag}.",
            changes=changes,
            request=request,
        )
        return repair


def update_repair_request_atomic(repair_pk, form, user, request=None):
    """Update an open RepairRequest atomically and synchronize Asset status."""
    with transaction.atomic():
        current = RepairRequest.objects.select_for_update().get(pk=repair_pk)
        asset = Asset.objects.select_for_update().get(pk=current.asset_id)

        if current.is_closed:
            raise ValidationError("Completed or cancelled repair requests cannot be modified.")

        previous_status = current.status
        before_snapshot = capture_model_snapshot(current, REPAIR_AUDIT_FIELDS)
        old_asset_status = asset.get_status_display()

        updated = form.save(commit=False)
        # Keep the linked asset immutable after creation.
        updated.asset_id = current.asset_id
        updated.previous_asset_status = current.previous_asset_status

        allowed = RepairRequest.ALLOWED_TRANSITIONS.get(previous_status, {previous_status})
        if updated.status not in allowed:
            raise ValidationError({
                "status": f"Cannot transition repair from {current.get_status_display()} to {updated.get_status_display()}."
            })

        if updated.status == RepairRequest.STATUS_COMPLETED:
            if MaintenanceRecord.objects.filter(
                repair_request=current,
                status__in=MaintenanceRecord.OPEN_STATUSES,
            ).exists():
                raise ValidationError(
                    "Complete or cancel all linked maintenance records before completing this repair request."
                )
            if not updated.ready_for_use:
                raise ValidationError({
                    "ready_for_use": "Confirm the asset is ready for use before completing this repair."
                })

        if updated.status in RepairRequest.OPEN_STATUSES and RepairRequest.objects.filter(
            asset=asset,
            status__in=RepairRequest.OPEN_STATUSES,
        ).exclude(pk=current.pk).exists():
            raise ValidationError({
                "asset": "Another open repair request already exists for this asset."
            })

        today = timezone.localdate()
        if updated.status == RepairRequest.STATUS_IN_PROGRESS and not updated.started_date:
            updated.started_date = max(today, updated.reported_date)
        if updated.status == RepairRequest.STATUS_SENT_TO_SHOP and not updated.sent_date:
            updated.sent_date = max(today, updated.reported_date)
        if (
            updated.status in (RepairRequest.STATUS_RETURNED_FROM_SHOP, RepairRequest.STATUS_COMPLETED)
            and updated.repair_type == RepairRequest.TYPE_EXTERNAL
            and updated.sent_date
            and not updated.actual_return_date
        ):
            updated.actual_return_date = max(today, updated.sent_date)

        _sync_asset_for_repair(asset, current, updated.status, previous_status=previous_status)
        updated.full_clean()
        updated.save()

        diff = compute_field_changes(
            before_snapshot, updated, REPAIR_AUDIT_FIELDS
        )
        if old_asset_status != asset.get_status_display():
            diff["asset_status"] = {
                "old": old_asset_status,
                "new": asset.get_status_display(),
            }
        log_activity(
            user=user,
            action=AuditLog.ACTION_UPDATE,
            module="RepairRequest",
            instance=updated,
            description=f"Updated repair {updated.repair_number} ({updated.get_status_display()}).",
            changes=diff,
            request=request,
        )
        return updated


def transition_repair_status_atomic(
    repair_pk,
    target_status,
    resolution_notes="",
    actual_cost=None,
    ready_for_use=None,
    diagnosis=None,
    work_performed=None,
    parts_used=None,
    user=None,
    request=None,
):
    """Transition a RepairRequest to target_status atomically and sync Asset status."""
    with transaction.atomic():
        current = RepairRequest.objects.select_for_update().get(pk=repair_pk)
        asset = Asset.objects.select_for_update().get(pk=current.asset_id)

        if current.is_closed:
            raise ValidationError("This repair request is already closed.")

        previous_status = current.status
        allowed = RepairRequest.ALLOWED_TRANSITIONS.get(previous_status, set())
        if target_status not in allowed or target_status == previous_status:
            raise ValidationError(
                f"Cannot transition repair from {current.get_status_display()} to {target_status}."
            )

        if current.repair_type == RepairRequest.TYPE_INTERNAL and target_status in (
            RepairRequest.STATUS_SENT_TO_SHOP,
            RepairRequest.STATUS_RETURNED_FROM_SHOP,
        ):
            raise ValidationError("Shop dispatch statuses apply only to External repairs.")

        if (
            current.repair_type == RepairRequest.TYPE_EXTERNAL
            and target_status == RepairRequest.STATUS_COMPLETED
            and previous_status == RepairRequest.STATUS_SENT_TO_SHOP
        ):
            raise ValidationError(
                "Mark the external repair as Returned from Repair Shop before completing it."
            )

        if target_status == RepairRequest.STATUS_COMPLETED:
            if MaintenanceRecord.objects.filter(
                repair_request=current,
                status__in=MaintenanceRecord.OPEN_STATUSES,
            ).exists():
                raise ValidationError(
                    "Complete or cancel all linked maintenance records before completing this repair request."
                )
            if ready_for_use is not None:
                current.ready_for_use = bool(ready_for_use)
            if not current.ready_for_use:
                raise ValidationError(
                    "Confirm the asset is ready for use before completing this repair."
                )

        before_snapshot = capture_model_snapshot(current, REPAIR_AUDIT_FIELDS)
        old_asset_status = asset.get_status_display()
        today = timezone.localdate()

        if target_status == RepairRequest.STATUS_IN_PROGRESS and not current.started_date:
            current.started_date = max(today, current.reported_date)
        if target_status == RepairRequest.STATUS_SENT_TO_SHOP and not current.sent_date:
            current.sent_date = max(today, current.reported_date)
        if (
            target_status in (RepairRequest.STATUS_RETURNED_FROM_SHOP, RepairRequest.STATUS_COMPLETED)
            and current.repair_type == RepairRequest.TYPE_EXTERNAL
            and current.sent_date
            and not current.actual_return_date
        ):
            current.actual_return_date = max(today, current.sent_date)

        if diagnosis is not None and diagnosis.strip():
            current.diagnosis = diagnosis.strip()
        if work_performed is not None and work_performed.strip():
            current.work_performed = work_performed.strip()
        if parts_used is not None and parts_used.strip():
            current.parts_used = parts_used.strip()
        if resolution_notes:
            current.resolution_notes = resolution_notes.strip()
        if actual_cost is not None:
            current.actual_cost = actual_cost

        _sync_asset_for_repair(asset, current, target_status, previous_status=previous_status)
        current.status = target_status
        current.full_clean()
        current.save()

        diff = compute_field_changes(
            before_snapshot, current, REPAIR_AUDIT_FIELDS
        )
        if old_asset_status != asset.get_status_display():
            diff["asset_status"] = {
                "old": old_asset_status,
                "new": asset.get_status_display(),
            }
        log_activity(
            user=user,
            action=AuditLog.ACTION_UPDATE,
            module="RepairRequest",
            instance=current,
            description=f"Marked repair {current.repair_number} as {current.get_status_display()}.",
            changes=diff,
            request=request,
        )
        return current
