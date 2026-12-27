import re

from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Asset, AssetCategory


def generate_next_asset_tags(category, count=1):
    """Return the lowest `count` unused <PREFIX>-NNN tags for an active AssetCategory."""
    if category is None:
        raise ValidationError("Please select an asset category first.")
    if not category.is_active:
        raise ValidationError(
            f"Category '{category.name}' is inactive and cannot generate new asset tags."
        )

    prefix = AssetCategory.normalize_prefix(category.tag_prefix)
    if not prefix:
        raise ValidationError(
            f"Category '{category.name}' does not have a valid tag prefix configured."
        )

    target_count = max(1, int(count or 1))
    pattern = re.compile(rf"^{re.escape(prefix)}-(\d+)$", re.IGNORECASE)
    with transaction.atomic():
        # Serialize concurrent sequence calculations per category row.
        locked_category = AssetCategory.objects.select_for_update().get(pk=category.pk)
        if not locked_category.is_active:
            raise ValidationError(
                f"Category '{locked_category.name}' is inactive and cannot generate new asset tags."
            )

        existing_tags = list(
            Asset.objects.filter(asset_tag__istartswith=f"{prefix}-")
            .values_list("asset_tag", flat=True)
        )
        used_numbers = set()
        used_lower = set()
        for tag in existing_tags:
            cleaned = (tag or "").strip()
            used_lower.add(cleaned.lower())
            match = pattern.match(cleaned)
            if match:
                used_numbers.add(int(match.group(1)))

        results = []
        seq = 1
        while len(results) < target_count:
            if seq not in used_numbers:
                candidate = f"{prefix}-{seq:03d}"
                if candidate.lower() not in used_lower:
                    results.append(candidate)
                    used_numbers.add(seq)
                    used_lower.add(candidate.lower())
            seq += 1
        return results


def generate_next_asset_tag(category):
    """Return the lowest unused <PREFIX>-NNN tag for an active AssetCategory."""
    return generate_next_asset_tags(category, count=1)[0]


def can_asset_return_to_available(
    asset,
    *,
    exclude_assignment_pk=None,
    exclude_maintenance_pk=None,
    exclude_repair_pk=None,
):
    """Return True only when an asset has no active assignment, maintenance, repair, or retired hold."""
    if asset.status == Asset.STATUS_RETIRED:
        return False

    from apps.assignments.models import Assignment
    from apps.maintenance.models import MaintenanceRecord
    from apps.warranty_repairs.models import RepairRequest

    assignment_qs = Assignment.objects.filter(asset=asset, return_date__isnull=True)
    if exclude_assignment_pk is not None:
        assignment_qs = assignment_qs.exclude(pk=exclude_assignment_pk)
    if assignment_qs.exists():
        return False

    maint_qs = MaintenanceRecord.objects.filter(asset=asset, status="in_progress")
    if exclude_maintenance_pk is not None:
        maint_qs = maint_qs.exclude(pk=exclude_maintenance_pk)
    if maint_qs.exists():
        return False

    repair_qs = RepairRequest.objects.filter(
        asset=asset,
        status__in=RepairRequest.ACTIVE_EXECUTION_STATUSES,
    )
    if exclude_repair_pk is not None:
        repair_qs = repair_qs.exclude(pk=exclude_repair_pk)
    if repair_qs.exists():
        return False

    return True

