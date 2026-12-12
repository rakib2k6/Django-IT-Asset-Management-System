import ipaddress
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from urllib.parse import urlencode

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.core.paginator import Paginator
from django.db import models
from django.db.models import Count, Q
from django.utils import timezone
from django.utils.dateparse import parse_date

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


def build_audit_querystring(params, exclude=("page",)):
    """Return URL-encoded non-empty GET filter params for pagination."""
    cleaned = {}
    for key, value in params.items():
        if key in exclude:
            continue
        if value is not None and str(value).strip() != "":
            cleaned[key] = str(value).strip()
    return urlencode(cleaned)


def get_filtered_audit_logs(params):
    """Filter, validate, and summarize AuditLog records using GET query parameters."""
    valid_actions = {choice[0] for choice in AuditLog.ACTION_CHOICES}
    validation_errors = []

    search_query = (params.get("q") or "").strip()
    selected_user = (params.get("user") or "").strip()
    selected_module = (params.get("module") or "").strip()
    selected_action = (params.get("action") or "").strip().upper()
    raw_from = (params.get("date_from") or "").strip()
    raw_to = (params.get("date_to") or "").strip()

    if selected_action and selected_action not in valid_actions:
        validation_errors.append("Invalid action filter ignored.")
        selected_action = ""

    parsed_user_id = None
    if selected_user and selected_user != "system":
        if selected_user.isdigit():
            parsed_user_id = int(selected_user)
        else:
            validation_errors.append("Invalid user filter ignored.")
            selected_user = ""

    date_from = parse_date(raw_from) if raw_from else None
    date_to = parse_date(raw_to) if raw_to else None
    has_date_error = False

    if raw_from and date_from is None:
        validation_errors.append(
            f"Invalid Start Date '{raw_from}'. Use YYYY-MM-DD format."
        )
        has_date_error = True
    if raw_to and date_to is None:
        validation_errors.append(
            f"Invalid End Date '{raw_to}'. Use YYYY-MM-DD format."
        )
        has_date_error = True
    if date_from and date_to and date_from > date_to:
        validation_errors.append("Start Date cannot be later than End Date.")
        has_date_error = True

    queryset = AuditLog.objects.select_related("user", "content_type").all()

    if has_date_error:
        queryset = queryset.none()
    else:
        if search_query:
            queryset = queryset.filter(
                Q(description__icontains=search_query)
                | Q(object_repr__icontains=search_query)
                | Q(user__username__icontains=search_query)
                | Q(module__icontains=search_query)
            )
        if selected_user == "system":
            queryset = queryset.filter(user__isnull=True)
        elif parsed_user_id is not None:
            queryset = queryset.filter(user_id=parsed_user_id)
        if selected_module:
            queryset = queryset.filter(module__iexact=selected_module)
        if selected_action:
            queryset = queryset.filter(action=selected_action)
        if date_from:
            start_dt = timezone.make_aware(
                datetime.combine(date_from, time.min),
                timezone.get_current_timezone(),
            )
            queryset = queryset.filter(created_at__gte=start_dt)
        if date_to:
            end_dt_exclusive = timezone.make_aware(
                datetime.combine(date_to + timedelta(days=1), time.min),
                timezone.get_current_timezone(),
            )
            queryset = queryset.filter(created_at__lt=end_dt_exclusive)

    queryset = queryset.order_by("-created_at", "-id")

    summary = queryset.aggregate(
        total=Count("id"),
        create_update=Count(
            "id",
            filter=Q(action__in=[AuditLog.ACTION_CREATE, AuditLog.ACTION_UPDATE]),
        ),
        delete=Count("id", filter=Q(action=AuditLog.ACTION_DELETE)),
    )

    User = get_user_model()
    actor_users = User.objects.filter(
        id__in=AuditLog.objects.exclude(user__isnull=True).values_list("user_id", flat=True)
    ).order_by("username")
    module_choices = list(
        AuditLog.objects.order_by("module")
        .values_list("module", flat=True)
        .distinct()
    )

    return {
        "queryset": queryset,
        "summary": summary,
        "search_query": search_query,
        "selected_user": selected_user,
        "selected_module": selected_module,
        "selected_action": selected_action,
        "date_from": raw_from,
        "date_to": raw_to,
        "validation_errors": validation_errors,
        "actor_users": actor_users,
        "module_choices": module_choices,
    }


def paginate_audit_logs(request, queryset, per_page=20):
    paginator = Paginator(queryset, per_page)
    return paginator.get_page(request.GET.get("page"))
