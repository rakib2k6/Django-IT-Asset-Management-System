from django.contrib.auth.decorators import login_required, permission_required
from django.shortcuts import get_object_or_404, render

from .models import AuditLog
from .services import (
    build_audit_querystring,
    get_filtered_audit_logs,
    paginate_audit_logs,
)


@login_required
@permission_required("activity_logs.view_auditlog", raise_exception=True)
def activity_log_list(request):
    filter_data = get_filtered_audit_logs(request.GET)
    page_obj = paginate_audit_logs(request, filter_data["queryset"], per_page=20)
    filter_querystring = build_audit_querystring(request.GET)

    context = {
        **filter_data,
        "page_obj": page_obj,
        "logs": page_obj.object_list,
        "filter_querystring": filter_querystring,
        "action_choices": AuditLog.ACTION_CHOICES,
    }
    return render(request, "activity_logs/activity_log_list.html", context)


@login_required
@permission_required("activity_logs.view_auditlog", raise_exception=True)
def activity_log_detail(request, pk):
    log_entry = get_object_or_404(
        AuditLog.objects.select_related("user", "content_type"),
        pk=pk,
    )
    change_rows = []
    if isinstance(log_entry.changes, dict):
        for field_name, delta in log_entry.changes.items():
            label = str(field_name).replace("_", " ").title()
            if isinstance(delta, dict):
                change_rows.append({
                    "field": label,
                    "old": delta.get("old"),
                    "new": delta.get("new"),
                })
            else:
                change_rows.append({
                    "field": label,
                    "old": None,
                    "new": delta,
                })

    context = {
        "log": log_entry,
        "change_rows": change_rows,
    }
    return render(request, "activity_logs/activity_log_detail.html", context)
