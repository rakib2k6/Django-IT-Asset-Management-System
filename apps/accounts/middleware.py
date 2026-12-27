import time

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.urls import reverse
from django.views.defaults import permission_denied

SESSION_LAST_ACTIVITY_KEY = "itams_last_activity"


class AdminAccessRestrictionMiddleware:
    """Block authenticated non-superusers from accessing Django Admin URLs."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        admin_prefix = reverse("admin:index")
        if request.path.startswith(admin_prefix) and request.user.is_authenticated:
            is_superadmin = (
                request.user.is_active
                and request.user.is_staff
                and request.user.is_superuser
            )
            if not is_superadmin:
                return permission_denied(
                    request,
                    PermissionDenied("Only Super Administrators can access Django Admin."),
                )
        return self.get_response(request)


class SessionInactivityMiddleware:
    """Expire authenticated sessions after SESSION_COOKIE_AGE seconds of inactivity."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated and request.path != reverse("accounts:logout"):
            now = int(time.time())
            last_activity = request.session.get(SESSION_LAST_ACTIVITY_KEY)
            timeout = settings.SESSION_COOKIE_AGE

            if isinstance(last_activity, (int, float)) and (now - last_activity) > timeout:
                logout(request)
                messages.warning(
                    request,
                    "Your session has expired due to inactivity. Please sign in again.",
                )
                if request.method == "GET":
                    return redirect_to_login(
                        request.get_full_path(), login_url=settings.LOGIN_URL
                    )
                return redirect(settings.LOGIN_URL)

            request.session[SESSION_LAST_ACTIVITY_KEY] = now

        return self.get_response(request)
