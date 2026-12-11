from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render, resolve_url

from .decorators import superadmin_required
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


class ITAMSLoginView(auth_views.LoginView):
    """Login view that redirects users to their first permitted module."""

    template_name = "accounts/login.html"
    redirect_authenticated_user = True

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


@superadmin_required
def user_create(request):
    if request.method == "POST":
        form = NormalUserCreateForm(request.POST)
        if form.is_valid():
            new_user = form.save()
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
        form = NormalUserUpdateForm(request.POST, instance=target_user)
        if form.is_valid():
            updated_user = form.save()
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
            target_user.is_active = target_active
            target_user.save(update_fields=["is_active"])
            verb = "activated" if target_active else "deactivated"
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
            form.save()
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
            form.save(target_user)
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
