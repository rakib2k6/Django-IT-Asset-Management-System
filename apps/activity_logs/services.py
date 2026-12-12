import ipaddress
from datetime import date, datetime
from decimal import Decimal

from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.utils import timezone

from .models import AuditLog

SENSITIVE_KEY_FRAGMENTS = (
    "password",
    "token",
    "secret",
    "api_key",
    "apikey",
    "session_key",
    "sessionid",
)


def _is_sensitive_key(key):
    lowered = str(key).strip().lower()
    return any(fragment in lowered for fragment in SENSITIVE_KEY_FRAGMENTS)


def normalize_json_value(value):
    """Convert Python/Django field values into JSON-serializable representations."""
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, Decimal):
        return f"{value:.2f}"
    if isinstance(value, datetime):
        if timezone.is_aware(value):
            return timezone.localtime(value).isoformat(timespec="seconds")
        return value.isoformat(timespec="seconds")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, models.Model):
        return str(value)
    return str(value)


def sanitize_changes_dict(changes):
    """Strip any sensitive keys and normalize nested old/new values for JSON storage."""
    if not isinstance(changes, dict):
        return {}

    cleaned = {}
    for field_name, delta in changes.items():
        if _is_sensitive_key(field_name):
            continue
        if isinstance(delta, dict):
            cleaned[str(field_name)] = {
                "old": normalize_json_value(delta.get("old")),
                "new": normalize_json_value(delta.get("new")),
            }
        else:
            cleaned[str(field_name)] = normalize_json_value(delta)
    return cleaned


def capture_model_snapshot(instance, allowed_fields):
    """Capture an allowlisted, human-readable field snapshot for a model instance."""
    snapshot = {}
    for field_name in allowed_fields:
        if _is_sensitive_key(field_name):
            continue
        display_fn = getattr(instance, f"get_{field_name}_display", None)
        if callable(display_fn):
            raw_val = display_fn()
        else:
            raw_val = getattr(instance, field_name, None)
        snapshot[field_name] = normalize_json_value(raw_val)
    return snapshot


def compute_field_changes(before_snapshot, after_instance, allowed_fields):
    """Return {field: {'old': ..., 'new': ...}} strictly for changed allowlisted fields."""
    after_snapshot = capture_model_snapshot(after_instance, allowed_fields)
    diff = {}
    for field_name in allowed_fields:
        if _is_sensitive_key(field_name):
            continue
        old_val = before_snapshot.get(field_name)
        new_val = after_snapshot.get(field_name)
        if old_val != new_val:
            diff[field_name] = {"old": old_val, "new": new_val}
    return diff


def extract_request_metadata(request):
    """Extract validated REMOTE_ADDR IP address and User-Agent from request safely."""
    if request is None:
        return None, None

    raw_ip = (request.META.get("REMOTE_ADDR") or "").strip()
    ip_address = None
    if raw_ip:
        try:
            ip_address = str(ipaddress.ip_address(raw_ip))
        except ValueError:
            ip_address = None

    raw_ua = (request.META.get("HTTP_USER_AGENT") or "").strip()
    user_agent = raw_ua[:500] if raw_ua else None
    return ip_address, user_agent


def log_activity(
    *,
    user=None,
    action,
    module,
    instance=None,
    object_id=None,
    object_repr=None,
    description="",
    changes=None,
    request=None,
):
    """Create an AuditLog entry safely inside the active database transaction."""
    valid_actions = {choice[0] for choice in AuditLog.ACTION_CHOICES}
    normalized_action = str(action).upper()
    if normalized_action not in valid_actions:
        normalized_action = AuditLog.ACTION_OTHER

    acting_user = (
        user
        if user is not None and getattr(user, "is_authenticated", False)
        else None
    )

    content_type = None
    resolved_object_id = object_id
    resolved_repr = (object_repr or "").strip()

    if instance is not None:
        if not resolved_repr:
            resolved_repr = str(instance)
        content_type = ContentType.objects.get_for_model(instance.__class__)
        if resolved_object_id is None and getattr(instance, "pk", None) is not None:
            resolved_object_id = instance.pk

    ip_address, user_agent = extract_request_metadata(request)
    safe_changes = sanitize_changes_dict(changes or {})

    return AuditLog.objects.create(
        user=acting_user,
        action=normalized_action,
        module=str(module)[:50],
        content_type=content_type,
        object_id=resolved_object_id,
        object_repr=resolved_repr[:255],
        description=description or "",
        changes=safe_changes,
        ip_address=ip_address,
        user_agent=user_agent,
    )
