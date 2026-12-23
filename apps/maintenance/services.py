from urllib.parse import urlencode

from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone
from django.utils.dateparse import parse_date

from apps.activity_logs.models import AuditLog
from apps.activity_logs.services import (
    capture_model_snapshot,
    compute_field_changes,
    log_activity,
)
from apps.assets.models import Asset
from apps.assets.services import can_asset_return_to_available
from apps.assignments.models import Assignment
from apps.warranty_repairs.models import RepairRequest

from .models import MaintenanceRecord

MAINTENANCE_AUDIT_FIELDS = (
    "asset",
    "repair_request",
    "ticket",
    "issue_title",
    "maintenance_type",
    "priority",
    "status",
    "reported_date",
    "start_date",
    "completion_date",
    "service_provider",
    "cost",
    "resolution_notes",
)


def build_maintenance_querystring(params, exclude=("page",)):
    """Return URL-encoded non-empty filter parameters for pagination links."""
    cleaned = {}
    for key, value in params.items():
        if key in exclude:
            continue
        if value is not None and str(value).strip() != "":
            cleaned[key] = str(value).strip()
    return urlencode(cleaned)


def get_filtered_maintenance_records(params):
    """Filter MaintenanceRecord queryset using validated GET query parameters."""
    valid_statuses = {c[0] for c in MaintenanceRecord.STATUS_CHOICES}
    valid_types = {c[0] for c in MaintenanceRecord.TYPE_CHOICES}
    valid_priorities = {c[0] for c in MaintenanceRecord.PRIORITY_CHOICES}
    validation_errors = []

    search_query = (params.get("q") or "").strip()
    selected_status = (params.get("status") or "").strip().lower()
    selected_type = (params.get("maintenance_type") or "").strip().lower()
    selected_priority = (params.get("priority") or "").strip().lower()
    selected_provider = (params.get("provider") or "").strip()
    raw_from = (params.get("date_from") or "").strip()
    raw_to = (params.get("date_to") or "").strip()

    if selected_status and selected_status not in valid_statuses:
        validation_errors.append("Invalid status filter ignored.")
        selected_status = ""

    if selected_type and selected_type not in valid_types:
        validation_errors.append("Invalid maintenance type filter ignored.")
        selected_type = ""

    if selected_priority and selected_priority not in valid_priorities:
        validation_errors.append("Invalid priority filter ignored.")
        selected_priority = ""

    date_from = parse_date(raw_from) if raw_from else None
    date_to = parse_date(raw_to) if raw_to else None
    has_date_error = False

    if raw_from and date_from is None:
        validation_errors.append(f"Invalid From Date '{raw_from}'. Use YYYY-MM-DD format.")
        has_date_error = True
    if raw_to and date_to is None:
        validation_errors.append(f"Invalid To Date '{raw_to}'. Use YYYY-MM-DD format.")
        has_date_error = True
    if date_from and date_to and date_from > date_to:
        validation_errors.append("From Date cannot be later than To Date.")
        has_date_error = True

    queryset = MaintenanceRecord.objects.select_related(
        "asset",
        "asset__category",
        "created_by",
    ).all()

    if has_date_error:
        queryset = queryset.none()
    else:
        if search_query:
            queryset = queryset.filter(
                Q(asset__asset_tag__icontains=search_query)
                | Q(asset__name__icontains=search_query)
                | Q(issue_title__icontains=search_query)
                | Q(service_provider__icontains=search_query)
            )
        if selected_status:
            queryset = queryset.filter(status=selected_status)
        if selected_type:
            queryset = queryset.filter(maintenance_type=selected_type)
        if selected_priority:
            queryset = queryset.filter(priority=selected_priority)
        if selected_provider:
            queryset = queryset.filter(service_provider__icontains=selected_provider)
        if date_from:
            queryset = queryset.filter(reported_date__gte=date_from)
        if date_to:
            queryset = queryset.filter(reported_date__lte=date_to)

    queryset = queryset.order_by("-reported_date", "-created_at")

    summary = queryset.aggregate(
        total=Count("id"),
        reported=Count("id", filter=Q(status="reported")),
        in_progress=Count("id", filter=Q(status="in_progress")),
        completed=Count("id", filter=Q(status="completed")),
        cancelled=Count("id", filter=Q(status="cancelled")),
        total_cost=Sum("cost"),
    )

    return {
        "queryset": queryset,
        "summary": summary,
        "search_query": search_query,
        "selected_status": selected_status,
        "selected_type": selected_type,
        "selected_priority": selected_priority,
        "selected_provider": selected_provider,
        "date_from": raw_from,
        "date_to": raw_to,
        "validation_errors": validation_errors,
    }


def paginate_maintenance(request, queryset, per_page=15):
    paginator = Paginator(queryset, per_page)
    return paginator.get_page(request.GET.get("page"))


def asset_has_pending_damaged_return(asset):
    """Return True if a maintenance-status asset came from an unresolved damaged return."""
    latest_damaged = (
        Assignment.objects.filter(
            asset=asset,
            return_date__isnull=False,
            return_condition=Assignment.CONDITION_DAMAGED,
        )
        .order_by("-updated_at", "-id")
        .first()
    )
    if not latest_damaged:
        return False
    has_newer_maint = MaintenanceRecord.objects.filter(
        asset=asset,
        created_at__gte=latest_damaged.updated_at,
    ).exists()
    has_newer_repair = RepairRequest.objects.filter(
        asset=asset,
        created_at__gte=latest_damaged.updated_at,
    ).exists()
    return not has_newer_maint and not has_newer_repair


def create_maintenance_record_atomic(form, user, request=None):
    """Create a MaintenanceRecord atomically while validating and syncing Asset status."""
    with transaction.atomic():
        asset = Asset.objects.select_for_update().get(pk=form.cleaned_data["asset"].pk)

        if asset.status == "retired":
            raise ValidationError({"asset": "Retired assets cannot enter maintenance."})

        if Assignment.objects.filter(asset=asset, return_date__isnull=True).exists() or asset.status == "assigned":
            raise ValidationError({
                "asset": "This asset has an active assignment. Return the asset before starting maintenance."
            })

        if MaintenanceRecord.objects.filter(
            asset=asset,
            status__in=MaintenanceRecord.OPEN_STATUSES,
        ).exists():
            raise ValidationError({
                "asset": "An open maintenance record already exists for this asset."
            })

        linked_repair = form.cleaned_data.get("repair_request")
        if linked_repair and linked_repair.asset_id != asset.pk:
            raise ValidationError({"repair_request": "Selected repair request belongs to a different asset."})

        linked_ticket = form.cleaned_data.get("ticket")
        if linked_ticket and linked_ticket.asset_id and linked_ticket.asset_id != asset.pk:
            raise ValidationError({"ticket": "Selected helpdesk ticket is linked to a different asset."})
        if (
            linked_ticket
            and linked_repair
            and linked_repair.ticket_id
            and linked_repair.ticket_id != linked_ticket.pk
        ):
            raise ValidationError({"ticket": "Selected helpdesk ticket does not match the repair request's ticket."})

        allows_existing_maint = bool(
            linked_repair
            and linked_repair.status in RepairRequest.ACTIVE_EXECUTION_STATUSES
            and asset.status == "maintenance"
        )
        allows_damaged_maintenance = bool(
            asset.status == "maintenance"
            and not RepairRequest.objects.filter(
                asset=asset,
                status__in=RepairRequest.OPEN_STATUSES,
            ).exists()
            and asset_has_pending_damaged_return(asset)
        )
        if asset.status not in ("available", "maintenance") or (
            asset.status == "maintenance" and not allows_existing_maint and not allows_damaged_maintenance
        ):
            raise ValidationError({"asset": "Only available assets can enter maintenance."})

        old_asset_status = asset.get_status_display()
        record = form.save(commit=False)
        record.previous_asset_status = (
            linked_repair.previous_asset_status
            if allows_existing_maint and linked_repair
            else "available"
        )
        record.created_by = user
        if record.status == "in_progress" and not record.start_date:
            record.start_date = timezone.localdate()
        record.full_clean()
        record.save()

        if record.status == "in_progress":
            asset.status = "maintenance"
            asset.save(update_fields=["status", "updated_at"])

        changes = {
            field: {"old": None, "new": value}
            for field, value in capture_model_snapshot(
                record, MAINTENANCE_AUDIT_FIELDS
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
            module="Maintenance",
            instance=record,
            description=f"Created maintenance ticket for {asset.asset_tag}: {record.issue_title}.",
            changes=changes,
            request=request,
        )

        return record


def _apply_status_to_asset(asset, current_record, new_status):
    """Synchronize Asset status cleanly for a validated MaintenanceRecord status transition."""
    if new_status == "in_progress":
        if asset.status == "retired":
            raise ValidationError("Retired assets cannot enter maintenance.")
        if Assignment.objects.filter(asset=asset, return_date__isnull=True).exists():
            raise ValidationError("Cannot start maintenance while asset has an active assignment.")
        asset.status = "maintenance"
        asset.save(update_fields=["status", "updated_at"])
        return

    if new_status == "completed":
        if asset.status == "retired":
            return
        has_active_assignment = Assignment.objects.filter(
            asset=asset, return_date__isnull=True
        ).exists()
        has_other_open = (
            MaintenanceRecord.objects.filter(
                asset=asset, status="in_progress"
            )
            .exclude(pk=current_record.pk)
            .exists()
        )
        has_active_repair = RepairRequest.objects.filter(
            asset=asset, status__in=RepairRequest.ACTIVE_EXECUTION_STATUSES
        ).exists()
        if not has_active_assignment and not has_other_open and not has_active_repair:
            if can_asset_return_to_available(asset, exclude_maintenance_pk=current_record.pk):
                asset.status = "available"
                asset.save(update_fields=["status", "updated_at"])
        return

    if new_status == "cancelled":
        if asset.status == "retired":
            return
        restore_status = (
            current_record.previous_asset_status
            if current_record.previous_asset_status == "available"
            else "available"
        )
        has_active_assignment = Assignment.objects.filter(
            asset=asset, return_date__isnull=True
        ).exists()
        has_other_open = (
            MaintenanceRecord.objects.filter(
                asset=asset, status="in_progress"
            )
            .exclude(pk=current_record.pk)
            .exists()
        )
        has_active_repair = RepairRequest.objects.filter(
            asset=asset, status__in=RepairRequest.ACTIVE_EXECUTION_STATUSES
        ).exists()
        if not has_active_assignment and not has_other_open and not has_active_repair and asset.status == "maintenance":
            if can_asset_return_to_available(asset, exclude_maintenance_pk=current_record.pk):
                asset.status = restore_status
                asset.save(update_fields=["status", "updated_at"])


def update_maintenance_record_atomic(record_pk, form, user=None, request=None):
    """Update an open MaintenanceRecord atomically and synchronize linked Asset status."""
    with transaction.atomic():
        current = MaintenanceRecord.objects.select_for_update().get(pk=record_pk)
        asset = Asset.objects.select_for_update().get(pk=current.asset_id)

        if current.is_closed:
            raise ValidationError("Completed or cancelled maintenance records cannot be modified.")

        before_snapshot = capture_model_snapshot(current, MAINTENANCE_AUDIT_FIELDS)
        old_asset_status = asset.get_status_display()

        new_status = form.cleaned_data["status"]
        allowed = MaintenanceRecord.ALLOWED_TRANSITIONS.get(current.status, {current.status})
        if new_status not in allowed:
            raise ValidationError(
                f"Invalid status transition from {current.get_status_display()} to {new_status}."
            )

        updated = form.save(commit=False)
        if new_status == "in_progress" and not updated.start_date:
            today = timezone.localdate()
            updated.start_date = max(today, updated.reported_date)
        if new_status == "completed" and not updated.completion_date:
            today = timezone.localdate()
            floor_date = max(
                d for d in (updated.reported_date, updated.start_date) if d is not None
            )
            updated.completion_date = max(today, floor_date)
        updated.full_clean()
        updated.save()

        _apply_status_to_asset(asset, current, new_status)

        diff = compute_field_changes(
            before_snapshot, updated, MAINTENANCE_AUDIT_FIELDS
        )
        if old_asset_status != asset.get_status_display():
            diff["asset_status"] = {
                "old": old_asset_status,
                "new": asset.get_status_display(),
            }
        log_activity(
            user=user,
            action=AuditLog.ACTION_UPDATE,
            module="Maintenance",
            instance=updated,
            description=f"Updated maintenance ticket for {asset.asset_tag} ({updated.get_status_display()}).",
            changes=diff,
            request=request,
        )
        return updated


def transition_maintenance_status_atomic(
    record_pk, target_status, resolution_notes=None, user=None, request=None
):
    """Transition an open MaintenanceRecord to target_status atomically."""
    with transaction.atomic():
        current = MaintenanceRecord.objects.select_for_update().get(pk=record_pk)
        asset = Asset.objects.select_for_update().get(pk=current.asset_id)

        if current.is_closed:
            raise ValidationError("This maintenance record is already closed.")

        before_snapshot = capture_model_snapshot(current, MAINTENANCE_AUDIT_FIELDS)
        old_asset_status = asset.get_status_display()

        allowed = MaintenanceRecord.ALLOWED_TRANSITIONS.get(current.status, set())
        if target_status not in allowed or target_status == current.status:
            raise ValidationError(
                f"Cannot transition from {current.get_status_display()} to {target_status}."
            )

        today = timezone.localdate()
        if target_status == "in_progress":
            if not current.start_date:
                current.start_date = max(today, current.reported_date)
        elif target_status == "completed":
            floor_date = max(
                d for d in (current.reported_date, current.start_date) if d is not None
            )
            if not current.completion_date:
                current.completion_date = max(today, floor_date)

        if resolution_notes is not None and resolution_notes.strip():
            current.resolution_notes = resolution_notes.strip()

        current.status = target_status
        current.full_clean()
        current.save()

        _apply_status_to_asset(asset, current, target_status)

        diff = compute_field_changes(
            before_snapshot, current, MAINTENANCE_AUDIT_FIELDS
        )
        if old_asset_status != asset.get_status_display():
            diff["asset_status"] = {
                "old": old_asset_status,
                "new": asset.get_status_display(),
            }
        log_activity(
            user=user,
            action=AuditLog.ACTION_UPDATE,
            module="Maintenance",
            instance=current,
            description=f"Marked maintenance for {asset.asset_tag} as {current.get_status_display()}.",
            changes=diff,
            request=request,
        )
        return current


def delete_maintenance_record_atomic(record_pk, user=None, request=None):
    """Delete a MaintenanceRecord and restore Asset status if it was actively in progress."""
    with transaction.atomic():
        current = MaintenanceRecord.objects.select_for_update().get(pk=record_pk)
        asset = Asset.objects.select_for_update().get(pk=current.asset_id)
        rec_pk = current.pk
        rec_repr = str(current)
        deleted_snapshot = {
            field: {"old": value, "new": None}
            for field, value in capture_model_snapshot(
                current, MAINTENANCE_AUDIT_FIELDS
            ).items()
            if value not in (None, "")
        }
        old_asset_status = asset.get_status_display()
        was_in_progress = current.status == "in_progress"
        current.delete()

        if was_in_progress and asset.status == "maintenance":
            if can_asset_return_to_available(asset):
                asset.status = "available"
                asset.save(update_fields=["status", "updated_at"])

        if old_asset_status != asset.get_status_display():
            deleted_snapshot["asset_status"] = {
                "old": old_asset_status,
                "new": asset.get_status_display(),
            }
        log_activity(
            user=user,
            action=AuditLog.ACTION_DELETE,
            module="Maintenance",
            instance=current,
            object_id=rec_pk,
            object_repr=rec_repr,
            description=f"Deleted maintenance record {rec_repr}.",
            changes=deleted_snapshot,
            request=request,
        )
