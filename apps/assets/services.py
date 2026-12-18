import re

from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Asset, AssetCategory


def generate_next_asset_tag(category):
    """Return the lowest unused <PREFIX>-NNN tag for an active AssetCategory."""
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

        seq = 1
        while True:
            if seq not in used_numbers:
                candidate = f"{prefix}-{seq:03d}"
                if candidate.lower() not in used_lower:
                    return candidate
            seq += 1

