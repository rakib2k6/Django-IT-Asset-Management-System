from django.contrib.auth.signals import user_logged_in, user_logged_out
from django.dispatch import receiver

from .models import AuditLog
from .services import log_activity


@receiver(user_logged_in)
def log_user_login(sender, request, user, **kwargs):
    if user is None or not getattr(user, "is_authenticated", False):
        return
    log_activity(
        user=user,
        action=AuditLog.ACTION_LOGIN,
        module="Accounts",
        instance=user,
        description=f"User '{user.username}' signed in.",
        request=request,
    )


@receiver(user_logged_out)
def log_user_logout(sender, request, user, **kwargs):
    if user is None or not getattr(user, "is_authenticated", False):
        return
    log_activity(
        user=user,
        action=AuditLog.ACTION_LOGOUT,
        module="Accounts",
        instance=user,
        description=f"User '{user.username}' signed out.",
        request=request,
    )
