import time

from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render, resolve_url

from apps.activity_logs.models import AuditLog
from apps.activity_logs.services import (
    capture_model_snapshot,
    compute_field_changes,
    log_activity,
)

from .decorators import superadmin_required
from .middleware import SESSION_LAST_ACTIVITY_KEY
from .forms import (
    NormalUserCreateForm,
    NormalUserSetPasswordForm,
    NormalUserUpdateForm,
    UserPermissionsForm,
)
from .models import User
from .permissions import (
    ACTION_COLUMNS,
    build_permission_matrix,
    get_user_landing_url,
    get_user_selected_permission_keys,
)


LOGIN_MAX_ATTEMPTS = 5
LOGIN_LOCKOUT_SECONDS = 15 * 60


def _get_client_ip(request):
    forwarded = (request.META.get("HTTP_X_FORWARDED_FOR") or "").split(",")[0].strip()
    return forwarded or request.META.get("REMOTE_ADDR", "unknown")


def _login_throttle_key(request):
    username = (request.POST.get("username") or "").strip().lower()
    ip = _get_client_ip(request)
    return f"itams:login_fail:{ip}:{username}"


class ITAMSLoginView(auth_views.LoginView):
    """Login view that enforces per-account/IP rate limiting and redirects to first permitted module."""

    template_name = "accounts/login.html"
    redirect_authenticated_user = True

    def post(self, request, *args, **kwargs):
        key = _login_throttle_key(request)
        attempts = cache.get(key, 0)
        if attempts >= LOGIN_MAX_ATTEMPTS:
            form = self.get_form()
            form.add_error(
                None,
                "Too many failed login attempts. Please wait 15 minutes before trying again.",
            )
            return self.render_to_response(self.get_context_data(form=form), status=429)
        return super().post(request, *args, **kwargs)

    def form_invalid(self, form):
        key = _login_throttle_key(self.request)
        cache.set(key, cache.get(key, 0) + 1, LOGIN_LOCKOUT_SECONDS)
        return super().form_invalid(form)

    def form_valid(self, form):
        cache.delete(_login_throttle_key(self.request))
        response = super().form_valid(form)
        self.request.session[SESSION_LAST_ACTIVITY_KEY] = int(time.time())
        return response

    def get_default_redirect_url(self):
        return resolve_url(get_user_landing_url(self.request.user))


@login_required
def home_redirect(request):
    return redirect(get_user_landing_url(request.user))


@login_required
def no_access(request):
    landing_url = get_user_landing_url(request.user)
    if landing_url != request.path:
        return redirect(landing_url)
    return render(request, "accounts/no_access.html")


@superadmin_required
def user_list(request):
    users = User.objects.filter(is_superuser=False).order_by("username")

    search_query = request.GET.get("q", "").strip()
    if search_query:
        users = users.filter(
            Q(username__icontains=search_query)
            | Q(email__icontains=search_query)
            | Q(first_name__icontains=search_query)
            | Q(last_name__icontains=search_query)
        )

    status_filter = request.GET.get("status", "")
    if status_filter == "active":
        users = users.filter(is_active=True)
    elif status_filter == "inactive":
        users = users.filter(is_active=False)

    stats = User.objects.filter(is_superuser=False).aggregate(
        total_users=Count("id"),
        active_users=Count("id", filter=Q(is_active=True)),
        inactive_users=Count("id", filter=Q(is_active=False)),
    )

    context = {
        "users": users,
        "filtered_count": users.count(),
        "total_users": stats["total_users"],
        "active_users": stats["active_users"],
        "inactive_users": stats["inactive_users"],
        "search_query": search_query,
        "status_filter": status_filter,
    }
    return render(request, "accounts/user_list.html", context)


USER_AUDIT_FIELDS = (
    "username",
    "email",
    "first_name",
    "last_name",
    "is_active",
)


@superadmin_required
def user_create(request):
    if request.method == "POST":
        form = NormalUserCreateForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                new_user = form.save()
                log_activity(
                    user=request.user,
                    action=AuditLog.ACTION_CREATE,
                    module="Accounts",
                    instance=new_user,
                    description=f"Created normal user '{new_user.username}'.",
                    changes={
                        field: {"old": None, "new": value}
                        for field, value in capture_model_snapshot(
                            new_user, USER_AUDIT_FIELDS
                        ).items()
                        if value not in (None, "")
                    },
                    request=request,
                )
            messages.success(
                request,
                f"User '{new_user.username}' created successfully. Assign module permissions below.",
            )
            return redirect("accounts:user_permissions", pk=new_user.pk)
    else:
        form = NormalUserCreateForm()

    context = {
        "form": form,
        "title": "Create Normal User",
        "submit_label": "Create User & Set Permissions",
        "is_create": True,
    }
    return render(request, "accounts/user_form.html", context)


@superadmin_required
def user_update(request, pk):
    target_user = get_object_or_404(User, pk=pk, is_superuser=False)

    if request.method == "POST":
        before_snapshot = capture_model_snapshot(target_user, USER_AUDIT_FIELDS)
        form = NormalUserUpdateForm(request.POST, instance=target_user)
        if form.is_valid():
            with transaction.atomic():
                updated_user = form.save()
                diff = compute_field_changes(
                    before_snapshot, updated_user, USER_AUDIT_FIELDS
                )
                log_activity(
                    user=request.user,
                    action=AuditLog.ACTION_UPDATE,
                    module="Accounts",
                    instance=updated_user,
                    description=f"Updated user profile for '{updated_user.username}'.",
                    changes=diff,
                    request=request,
                )
            messages.success(
                request,
                f"User '{updated_user.username}' updated successfully.",
            )
            return redirect("accounts:user_list")
    else:
        form = NormalUserUpdateForm(instance=target_user)

    context = {
        "form": form,
        "target_user": target_user,
        "title": f"Edit User: {target_user.username}",
        "submit_label": "Save Changes",
        "is_create": False,
    }
    return render(request, "accounts/user_form.html", context)


def _toggle_user_status(request, pk, target_active):
    target_user = get_object_or_404(User, pk=pk, is_superuser=False)
    action = "activate" if target_active else "deactivate"

    if request.method == "POST":
        if target_user.is_active != target_active:
            old_active = target_user.is_active
            with transaction.atomic():
                target_user.is_active = target_active
                target_user.save(update_fields=["is_active"])
                verb = "activated" if target_active else "deactivated"
                log_activity(
                    user=request.user,
                    action=AuditLog.ACTION_UPDATE,
                    module="Accounts",
                    instance=target_user,
                    description=f"User '{target_user.username}' was {verb}.",
                    changes={"is_active": {"old": old_active, "new": target_active}},
                    request=request,
                )
            messages.success(
                request,
                f"User '{target_user.username}' has been {verb}.",
            )
        else:
            state = "already active" if target_active else "already inactive"
            messages.info(request, f"User '{target_user.username}' is {state}.")
        return redirect("accounts:user_list")

    context = {
        "target_user": target_user,
        "action": action,
    }
    return render(request, "accounts/user_confirm_deactivate.html", context)


@superadmin_required
def user_deactivate(request, pk):
    return _toggle_user_status(request, pk, target_active=False)


@superadmin_required
def user_activate(request, pk):
    return _toggle_user_status(request, pk, target_active=True)


@superadmin_required
def user_password_reset(request, pk):
    target_user = get_object_or_404(User, pk=pk, is_superuser=False)

    if request.method == "POST":
        form = NormalUserSetPasswordForm(target_user, request.POST)
        if form.is_valid():
            with transaction.atomic():
                form.save()
                log_activity(
                    user=request.user,
                    action=AuditLog.ACTION_UPDATE,
                    module="Accounts",
                    instance=target_user,
                    description=f"Reset password for user '{target_user.username}'.",
                    changes={},
                    request=request,
                )
            messages.success(
                request,
                f"Password for '{target_user.username}' has been updated.",
            )
            return redirect("accounts:user_list")
    else:
        form = NormalUserSetPasswordForm(target_user)

    context = {
        "form": form,
        "target_user": target_user,
    }
    return render(request, "accounts/user_password_reset.html", context)


@superadmin_required
def user_permissions(request, pk):
    target_user = get_object_or_404(User, pk=pk, is_superuser=False)

    if request.method == "POST":
        form = UserPermissionsForm(request.POST, user=target_user)
        selected_keys = request.POST.getlist("permissions")
        if form.is_valid():
            before_perms = sorted(get_user_selected_permission_keys(target_user))
            with transaction.atomic():
                form.save(target_user)
                after_perms = sorted(get_user_selected_permission_keys(target_user))
                log_activity(
                    user=request.user,
                    action=AuditLog.ACTION_UPDATE,
                    module="Accounts",
                    instance=target_user,
                    description=f"Updated module permissions for user '{target_user.username}'.",
                    changes=(
                        {
                            "permissions": {
                                "old": ", ".join(before_perms) if before_perms else "None",
                                "new": ", ".join(after_perms) if after_perms else "None",
                            }
                        }
                        if before_perms != after_perms
                        else {}
                    ),
                    request=request,
                )
            messages.success(
                request,
                f"Permissions updated for '{target_user.username}'.",
            )
            return redirect("accounts:user_list")
    else:
        form = UserPermissionsForm(user=target_user)
        selected_keys = get_user_selected_permission_keys(target_user)

    context = {
        "form": form,
        "target_user": target_user,
        "action_columns": ACTION_COLUMNS,
        "permission_matrix": build_permission_matrix(selected_keys),
    }
    return render(request, "accounts/user_permissions.html", context)
