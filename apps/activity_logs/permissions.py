AUDIT_LOG_VIEW_PERMISSION = "activity_logs.view_auditlog"


def can_view_audit_logs(user):
    """Return True if the user is permitted to view the read-only audit trail."""
    return bool(
        user
        and user.is_authenticated
        and (user.is_superuser or user.has_perm(AUDIT_LOG_VIEW_PERMISSION))
    )
