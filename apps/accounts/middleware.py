from django.core.exceptions import PermissionDenied
from django.urls import reverse
from django.views.defaults import permission_denied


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
