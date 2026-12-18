
from django.contrib.auth.models import Permission
from django.db.models import Q
from django.urls import reverse


ACTION_COLUMNS = [
    ("view", "View"),
    ("add", "Add"),
    ("edit", "Edit"),
    ("delete", "Delete"),
]


MODULE_PERMISSION_CONFIG = [
    {
        "key": "dashboard",
        "label": "Dashboard",
        "description": "View ITAMS dashboard overview and asset statistics.",
        "icon": "bi-speedometer2",
        "app_label": "accounts",
        "actions": {
            "view": "view_dashboard",
        },
    },
    {
        "key": "employees",
        "label": "Employees",
        "description": "View and manage employee directory records.",
        "icon": "bi-people",
        "app_label": "employees",
        "actions": {
            "view": "view_employee",
            "add": "add_employee",
            "edit": "change_employee",
            "delete": "delete_employee",
        },
    },
    {
        "key": "assets",
        "label": "Assets",
        "description": "View and manage IT asset inventory records.",
        "icon": "bi-laptop",
        "app_label": "assets",
        "actions": {
            "view": "view_asset",
            "add": "add_asset",
            "edit": "change_asset",
            "delete": "delete_asset",
        },
    },
    {
        "key": "asset_categories",
        "label": "Asset Categories",
        "description": "View, create, update, and activate/deactivate asset categories.",
        "icon": "bi-tags",
        "app_label": "assets",
        "actions": {
            "view": "view_assetcategory",
            "add": "add_assetcategory",
            "edit": "change_assetcategory",
        },
    },
    {
        "key": "assignments",
        "label": "Assignments",
        "description": "View, create, update, return, and delete asset assignments.",
        "icon": "bi-arrow-left-right",
        "app_label": "assignments",
        "actions": {
            "view": "view_assignment",
            "add": "add_assignment",
            "edit": "change_assignment",
            "delete": "delete_assignment",
        },
    },
    {
        "key": "maintenance",
        "label": "Maintenance",
        "description": "Record, track, and update IT asset repair and servicing records.",
        "icon": "bi-tools",
        "app_label": "maintenance",
        "actions": {
            "view": "view_maintenancerecord",
            "add": "add_maintenancerecord",
            "edit": "change_maintenancerecord",
            "delete": "delete_maintenancerecord",
        },
    },
    {
        "key": "asset_warranties",
        "label": "Warranty Management",
        "description": "Manage asset warranties, expiry dates, and coverage documents.",
        "icon": "bi-shield-check",
        "app_label": "warranty_repairs",
        "actions": {
            "view": "view_assetwarranty",
            "add": "add_assetwarranty",
            "edit": "change_assetwarranty",
            "delete": "delete_assetwarranty",
        },
    },
    {
        "key": "warranty_claims",
        "label": "Warranty Claims",
        "description": "File, review, approve, reject, and complete warranty claims.",
        "icon": "bi-file-earmark-medical",
        "app_label": "warranty_repairs",
        "actions": {
            "view": "view_warrantyclaim",
            "add": "add_warrantyclaim",
            "edit": "change_warrantyclaim",
        },
    },
    {
        "key": "repair_requests",
        "label": "Repair Management",
        "description": "Manage internal/external repairs, repair shop dispatches, and repair history.",
        "icon": "bi-wrench-adjustable",
        "app_label": "warranty_repairs",
        "actions": {
            "view": "view_repairrequest",
            "add": "add_repairrequest",
            "edit": "change_repairrequest",
            "delete": "delete_repairrequest",
        },
    },
    {
        "key": "vendors",
        "label": "Vendors / Suppliers",
        "description": "View, create, update, and manage IT equipment suppliers.",
        "icon": "bi-truck",
        "app_label": "vendors",
        "actions": {
            "view": "view_vendor",
            "add": "add_vendor",
            "edit": "change_vendor",
            "delete": "delete_vendor",
        },
    },
    {
        "key": "purchases",
        "label": "Supplier Purchases",
        "description": "View, record, update, and manage supplier purchase invoices.",
        "icon": "bi-receipt",
        "app_label": "vendors",
        "actions": {
            "view": "view_purchase",
            "add": "add_purchase",
            "edit": "change_purchase",
            "delete": "delete_purchase",
        },
    },
    {
        "key": "reports",
        "label": "Reports",
        "description": "Access Reports dashboard, module summaries, charts, and exports.",
        "icon": "bi-bar-chart-line",
        "app_label": "reports",
        "actions": {
            "view": "view_reports",
        },
    },
    {
        "key": "activity_logs",
        "label": "Activity Logs",
        "description": "View read-only audit trail and change history across ITAMS.",
        "icon": "bi-clock-history",
        "app_label": "activity_logs",
        "actions": {
            "view": "view_auditlog",
        },
    },
    {
        "key": "helpdesk",
        "label": "IT Helpdesk",
        "description": "Manage IT support tickets and service requests.",
        "icon": "bi-headset",
        "app_label": "helpdesk",
        "actions": {
            "view": "view_supportticket",
            "add": "add_supportticket",
            "edit": "change_supportticket",
            "delete": "delete_supportticket",
        },
    },
]


def get_allowed_permission_keys():
    """Return the ordered list of allowed app_label.codename keys."""
    keys = []

    for module in MODULE_PERMISSION_CONFIG:
        for action_key, _ in ACTION_COLUMNS:
            codename = module["actions"].get(action_key)

            if codename:
                keys.append(
                    f"{module['app_label']}.{codename}"
                )

    return keys


def get_allowed_permissions_map():
    """Map allowed permission keys to Permission objects."""
    query = Q()

    for module in MODULE_PERMISSION_CONFIG:
        codenames = list(module["actions"].values())

        query |= Q(
            content_type__app_label=module["app_label"],
            codename__in=codenames,
        )

    permissions = Permission.objects.select_related(
        "content_type"
    ).filter(query)

    return {
        f"{perm.content_type.app_label}.{perm.codename}": perm
        for perm in permissions
    }


def get_user_selected_permission_keys(user):
    """Return the allowed permissions currently assigned to a user."""
    allowed = set(get_allowed_permission_keys())

    assigned = {
        f"{perm.content_type.app_label}.{perm.codename}"
        for perm in user.user_permissions.select_related(
            "content_type"
        ).all()
    }

    return assigned & allowed


def build_permission_matrix(selected_keys):
    """Build template-ready module rows with action checkbox metadata."""
    selected_set = set(selected_keys)
    rows = []

    for module in MODULE_PERMISSION_CONFIG:
        cells = []

        for action_key, action_label in ACTION_COLUMNS:
            codename = module["actions"].get(action_key)

            if codename:
                perm_key = (
                    f"{module['app_label']}.{codename}"
                )

                cells.append({
                    "action_key": action_key,
                    "action_label": action_label,
                    "perm_key": perm_key,
                    "checked": perm_key in selected_set,
                    "available": True,
                })
            else:
                cells.append({
                    "action_key": action_key,
                    "action_label": action_label,
                    "perm_key": None,
                    "checked": False,
                    "available": False,
                })

        rows.append({
            "key": module["key"],
            "label": module["label"],
            "description": module["description"],
            "icon": module["icon"],
            "cells": cells,
        })

    return rows


def get_user_landing_url(user):
    """Return the first permitted module URL for a logged-in user."""

    if not user.is_authenticated:
        return reverse("accounts:login")

    if user.is_superuser or user.has_perm("accounts.view_dashboard"):
        return reverse("dashboard")

    if user.has_perm("employees.view_employee"):
        return reverse("employee_list")

    if user.has_perm("assets.view_asset"):
        return reverse("asset_list")

    if user.has_perm("assets.view_assetcategory"):
        return reverse("category_list")

    if user.has_perm("assignments.view_assignment"):
        return reverse("assignment_list")

    if user.has_perm("maintenance.view_maintenancerecord"):
        return reverse("maintenance:maintenance_list")

    if user.has_perm("warranty_repairs.view_assetwarranty"):
        return reverse("warranty_repairs:warranty_list")

    if user.has_perm("warranty_repairs.view_warrantyclaim"):
        return reverse("warranty_repairs:claim_list")

    if user.has_perm("warranty_repairs.view_repairrequest"):
        return reverse("warranty_repairs:repair_list")

    if user.has_perm("vendors.view_vendor"):
        return reverse("vendors:vendor_list")

    if user.has_perm("vendors.view_purchase"):
        return reverse("vendors:purchase_list")

    if user.has_perm("reports.view_reports"):
        return reverse("reports:dashboard")

    if user.has_perm("activity_logs.view_auditlog"):
        return reverse("activity_logs:list")

    if (
        user.has_perm("helpdesk.view_supportticket")
        or user.has_perm("helpdesk.add_supportticket")
    ):
        return reverse("helpdesk:ticket_list")

    return reverse("accounts:no_access")
