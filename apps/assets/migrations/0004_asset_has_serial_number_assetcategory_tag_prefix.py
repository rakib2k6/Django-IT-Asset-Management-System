# Generated manually in sync with apps.assets.models for safe backfill of existing records.

import re

from django.db import migrations, models
from django.db.models import Q


DEFAULT_CATEGORY_PREFIX_MAP = {
    "laptop": "LAP",
    "desktop": "DES",
    "monitor": "MON",
    "printer": "PRN",
    "networking": "NET",
    "phone": "PHN",
    "projector": "PRO",
}


def _derive_unique_prefix(name, taken_prefixes):
    cleaned = (name or "").strip()
    lowered = cleaned.lower()
    candidates = []
    if lowered in DEFAULT_CATEGORY_PREFIX_MAP:
        candidates.append(DEFAULT_CATEGORY_PREFIX_MAP[lowered])

    words = re.findall(r"[A-Za-z0-9]+", cleaned.upper())
    joined = "".join(words)
    if len(words) >= 2:
        candidates.append((words[0][0] + words[1][:2])[:15])
        candidates.append(("".join(w[0] for w in words[:3]))[:15])
    if joined:
        candidates.append(joined[:3])
        if len(joined) >= 4:
            candidates.append(joined[:4])

    for cand in candidates:
        if cand and cand not in taken_prefixes:
            return cand

    base = (candidates[0] if candidates else "CAT")[:12]
    idx = 2
    while f"{base}{idx}" in taken_prefixes:
        idx += 1
    return f"{base}{idx}"


def backfill_category_prefixes_and_asset_nsn(apps, schema_editor):
    AssetCategory = apps.get_model("assets", "AssetCategory")
    Asset = apps.get_model("assets", "Asset")

    taken = set()
    # Assign exact preferred prefixes first so canonical names claim their exact codes.
    ordered_categories = sorted(
        AssetCategory.objects.all(),
        key=lambda c: (0 if (c.name or "").strip().lower() in DEFAULT_CATEGORY_PREFIX_MAP else 1, c.id),
    )
    for category in ordered_categories:
        prefix = _derive_unique_prefix(category.name, taken)
        taken.add(prefix.upper())
        AssetCategory.objects.filter(pk=category.pk).update(tag_prefix=prefix)

    Asset.objects.filter(Q(serial_number__isnull=True) | Q(serial_number="")).update(
        has_serial_number=False
    )


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("assets", "0003_alter_assetcategory_options_assetcategory_is_active_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="asset",
            name="has_serial_number",
            field=models.BooleanField(db_index=True, default=True),
        ),
        migrations.AddField(
            model_name="assetcategory",
            name="tag_prefix",
            field=models.CharField(blank=True, max_length=15, null=True),
        ),
        migrations.RunPython(backfill_category_prefixes_and_asset_nsn, noop_reverse),
        migrations.AlterField(
            model_name="assetcategory",
            name="tag_prefix",
            field=models.CharField(max_length=15, unique=True),
        ),
    ]
