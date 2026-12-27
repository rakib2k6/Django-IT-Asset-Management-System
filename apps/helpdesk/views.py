
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.dateparse import parse_date

from apps.employees.models import Employee
from apps.activity_logs.services import (
    capture_model_snapshot,
    compute_field_changes,
    log_activity,
)
from apps.maintenance.models import MaintenanceRecord
from apps.warranty_repairs.models import RepairRequest

from .models import SupportTicket, TicketComment, get_helpdesk_technicians
from .forms import SupportTicketForm, TicketCommentForm

HELPDESK_AUDIT_FIELDS = [
    "status",
    "assigned_to",
    "priority",
    "category",
    "asset",
    "resolution_notes",
    "reopen_reason",
]
MIN_REOPEN_REASON_LENGTH = 5


def can_manage_tickets(user):
    return (
        user.is_superuser
        or user.has_perm("helpdesk.change_supportticket")
        or user.has_perm("helpdesk.assign_supportticket")
        or user.has_perm("helpdesk.resolve_supportticket")
    )


def can_assign_tickets(user):
    return (
        user.is_superuser
        or user.has_perm("helpdesk.assign_supportticket")
        or user.has_perm("helpdesk.change_supportticket")
    )


def can_resolve_tickets(user):
    return (
        user.is_superuser
        or user.has_perm("helpdesk.resolve_supportticket")
        or user.has_perm("helpdesk.change_supportticket")
    )


def can_view_all_tickets(user):
    return (
        user.is_superuser
        or user.has_perm("helpdesk.view_supportticket")
        or can_manage_tickets(user)
    )


def get_allowed_status_transitions(status):
    """Return allowed next statuses for a ticket."""

    transitions = {
        SupportTicket.STATUS_OPEN: [
            SupportTicket.STATUS_ASSIGNED,
        ],
        SupportTicket.STATUS_ASSIGNED: [
            SupportTicket.STATUS_IN_PROGRESS,
        ],
        SupportTicket.STATUS_IN_PROGRESS: [
            SupportTicket.STATUS_PENDING,
            SupportTicket.STATUS_RESOLVED,
        ],
        SupportTicket.STATUS_PENDING: [
            SupportTicket.STATUS_IN_PROGRESS,
            SupportTicket.STATUS_RESOLVED,
        ],
        SupportTicket.STATUS_REOPENED: [
            SupportTicket.STATUS_ASSIGNED,
            SupportTicket.STATUS_IN_PROGRESS,
        ],
    }

    return transitions.get(status, [])


@login_required
def ticket_create(request):
    can_create_for_others = (
        request.user.is_superuser
        or request.user.has_perm("helpdesk.add_supportticket")
        or request.user.has_perm("helpdesk.change_supportticket")
    )
    try:
        own_employee = request.user.employee_profile
    except Employee.DoesNotExist:
        own_employee = None

    if not can_create_for_others and own_employee is None:
        raise PermissionDenied(
            "Your account does not have permission or an employee profile to create support tickets."
        )

    initial = {}
    if can_create_for_others and own_employee is not None:
        initial["employee"] = own_employee.pk

    if request.method == "POST":
        form = SupportTicketForm(
            request.POST,
            can_select_employee=can_create_for_others,
            user_employee=own_employee,
        )

        if form.is_valid():
            with transaction.atomic():
                ticket = form.save(commit=False)
                if not can_create_for_others:
                    ticket.employee = own_employee
                ticket.created_by = request.user
                ticket.save()

                log_activity(
                    user=request.user,
                    action="CREATE",
                    module="Helpdesk",
                    instance=ticket,
                    description=f"Created ticket {ticket.ticket_id} for {ticket.employee.employee_id}",
                    changes={
                        "status": {"old": None, "new": ticket.get_status_display()},
                        "priority": {"old": None, "new": ticket.get_priority_display()},
                        "category": {"old": None, "new": ticket.get_category_display()},
                        "employee": {"old": None, "new": str(ticket.employee)},
                    },
                    request=request,
                )

            messages.success(
                request,
                f"Ticket {ticket.ticket_id} created successfully."
            )

            return redirect(
                "helpdesk:ticket_detail",
                pk=ticket.pk
            )
    else:
        form = SupportTicketForm(
            initial=initial,
            can_select_employee=can_create_for_others,
            user_employee=own_employee,
        )

    return render(
        request,
        "helpdesk/ticket_form.html",
        {
            "form": form,
            "own_employee": own_employee,
            "can_select_employee": can_create_for_others,
        },
    )


@login_required
def ticket_list(request):
    tickets = SupportTicket.objects.select_related(
        "employee",
        "assigned_to",
        "asset",
    ).order_by("-created_at")

    is_manager = can_manage_tickets(request.user)
    can_view_all = can_view_all_tickets(request.user)

    # Employees without global Helpdesk permissions can only view their own tickets.
    if not can_view_all:
        try:
            employee = request.user.employee_profile
            tickets = tickets.filter(employee=employee)
        except Employee.DoesNotExist:
            raise PermissionDenied(
                "You do not have permission to view support tickets."
            )

    # Search and filter parameters.
    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "").strip()
    priority = request.GET.get("priority", "").strip()
    category = request.GET.get("category", "").strip()
    technician = request.GET.get("technician", "").strip()
    date_from = request.GET.get("date_from", "").strip()
    date_to = request.GET.get("date_to", "").strip()

    # Search.
    if query:
        tickets = tickets.filter(
            Q(ticket_id__icontains=query)
            | Q(title__icontains=query)
            | Q(description__icontains=query)
            | Q(employee__employee_id__icontains=query)
            | Q(employee__first_name__icontains=query)
            | Q(employee__last_name__icontains=query)
        )

    # Validate filters.
    valid_statuses = dict(SupportTicket.STATUS_CHOICES)
    valid_priorities = dict(SupportTicket.PRIORITY_CHOICES)
    valid_categories = dict(SupportTicket.CATEGORY_CHOICES)

    if status in valid_statuses:
        tickets = tickets.filter(status=status)
    else:
        status = ""

    if priority in valid_priorities:
        tickets = tickets.filter(priority=priority)
    else:
        priority = ""

    if category in valid_categories:
        tickets = tickets.filter(category=category)
    else:
        category = ""

    # Technician filter.
    if can_view_all and technician:
        if technician.isdigit():
            tickets = tickets.filter(
                assigned_to_id=int(technician)
            )
        else:
            technician = ""

    # Date filters.
    parsed_date_from = (
        parse_date(date_from) if date_from else None
    )
    parsed_date_to = (
        parse_date(date_to) if date_to else None
    )

    if parsed_date_from:
        tickets = tickets.filter(
            created_at__date__gte=parsed_date_from
        )
    else:
        date_from = ""

    if parsed_date_to:
        tickets = tickets.filter(
            created_at__date__lte=parsed_date_to
        )
    else:
        date_to = ""

    technicians = get_helpdesk_technicians()

    # Pagination.
    paginator = Paginator(tickets, 10)
    page_obj = paginator.get_page(
        request.GET.get("page")
    )

    context = {
        "tickets": page_obj,
        "page_obj": page_obj,
        "query": query,
        "selected_status": status,
        "selected_priority": priority,
        "selected_category": category,
        "selected_technician": technician,
        "date_from": date_from,
        "date_to": date_to,
        "status_choices": SupportTicket.STATUS_CHOICES,
        "priority_choices": SupportTicket.PRIORITY_CHOICES,
        "category_choices": SupportTicket.CATEGORY_CHOICES,
        "technicians": technicians,
        "can_manage": is_manager,
    }

    return render(
        request,
        "helpdesk/ticket_list.html",
        context
    )


@login_required
def ticket_detail(request, pk):
    ticket = get_object_or_404(
        SupportTicket.objects.select_related(
            "employee",
            "created_by",
            "assigned_to",
            "asset",
            "reopened_by",
        ),
        pk=pk,
    )

    is_manager = can_manage_tickets(request.user)
    can_view_all = can_view_all_tickets(request.user)
    can_assign = can_assign_tickets(request.user)
    can_resolve = can_resolve_tickets(request.user)

    try:
        employee = request.user.employee_profile
        is_owner = ticket.employee_id == employee.pk
    except Employee.DoesNotExist:
        is_owner = False

    # Superusers can perform employee confirmation actions.
    can_act_as_owner = is_owner or request.user.is_superuser

    # Access control.
    if not (can_view_all or is_owner):
        raise PermissionDenied(
            "You do not have permission to view this ticket."
        )

    if request.method == "POST":

        action = request.POST.get("action")

        # Add Comment.
        if action == "comment":
            if not (is_manager or is_owner):
                raise PermissionDenied(
                    "You do not have permission to comment on this ticket."
                )
            comment_form = TicketCommentForm(request.POST)

            if comment_form.is_valid():
                with transaction.atomic():
                    comment = comment_form.save(commit=False)
                    comment.ticket = ticket
                    comment.author = request.user
                    comment.save()

                    log_activity(
                        user=request.user,
                        action="OTHER",
                        module="Helpdesk",
                        instance=ticket,
                        description=(
                            f"Comment added to {ticket.ticket_id}"
                        ),
                        request=request,
                    )

                messages.success(
                    request,
                    "Comment added successfully."
                )

                return redirect(
                    "helpdesk:ticket_detail",
                    pk=pk
                )

            messages.error(
                request,
                "Please correct the comment form errors."
            )

        # Assign Technician.
        elif action == "assign":
            if not can_assign:
                raise PermissionDenied(
                    "You do not have permission to assign technicians to this ticket."
                )

            assigned_user_id = request.POST.get("assigned_to")

            assigned_user = get_object_or_404(
                get_helpdesk_technicians(),
                pk=assigned_user_id,
            )

            if ticket.status not in (
                SupportTicket.STATUS_OPEN,
                SupportTicket.STATUS_REOPENED,
            ):
                messages.error(
                    request,
                    "Technician assignment is not allowed "
                    "for the current ticket status."
                )
            else:
                before_snapshot = capture_model_snapshot(
                    ticket, HELPDESK_AUDIT_FIELDS
                )
                with transaction.atomic():
                    ticket.assigned_to = assigned_user
                    ticket.status = SupportTicket.STATUS_ASSIGNED
                    ticket.save()

                    log_activity(
                        user=request.user,
                        action="UPDATE",
                        module="Helpdesk",
                        instance=ticket,
                        description=(
                            f"Assigned {ticket.ticket_id} "
                            f"to {assigned_user.username}"
                        ),
                        changes=compute_field_changes(
                            before_snapshot, ticket, HELPDESK_AUDIT_FIELDS
                        ),
                        request=request,
                    )

                messages.success(
                    request,
                    "Technician assigned successfully."
                )

                return redirect(
                    "helpdesk:ticket_detail",
                    pk=pk
                )

        # Update Ticket Status.
        elif action == "status":
            if not is_manager:
                raise PermissionDenied(
                    "You do not have permission to update ticket status."
                )

            new_status = request.POST.get("status")

            resolution_notes = request.POST.get(
                "resolution_notes",
                ""
            ).strip()

            allowed_statuses = get_allowed_status_transitions(
                ticket.status
            )
            if not can_resolve:
                allowed_statuses = [
                    s for s in allowed_statuses if s != SupportTicket.STATUS_RESOLVED
                ]

            if new_status == SupportTicket.STATUS_RESOLVED and not can_resolve:
                raise PermissionDenied(
                    "You do not have permission to resolve support tickets."
                )

            if new_status not in allowed_statuses:
                messages.error(
                    request,
                    "Invalid status transition. "
                    "Please follow the allowed ticket workflow."
                )

            elif (
                new_status == SupportTicket.STATUS_RESOLVED
                and not resolution_notes
            ):
                messages.error(
                    request,
                    "Resolution notes are required before resolving a ticket."
                )

            elif (
                new_status == SupportTicket.STATUS_RESOLVED
                and (
                    ticket.repair_requests.filter(
                        status__in=RepairRequest.OPEN_STATUSES
                    ).exists()
                    or MaintenanceRecord.objects.filter(
                        Q(ticket=ticket) | Q(repair_request__ticket=ticket),
                        status__in=MaintenanceRecord.OPEN_STATUSES,
                    ).exists()
                )
            ):
                messages.error(
                    request,
                    "Complete or cancel all linked repair and maintenance work before resolving this ticket."
                )

            else:
                old_status = ticket.status
                before_snapshot = capture_model_snapshot(
                    ticket, HELPDESK_AUDIT_FIELDS
                )
                with transaction.atomic():
                    ticket.status = new_status

                    if new_status == SupportTicket.STATUS_RESOLVED:
                        ticket.resolution_notes = resolution_notes

                    ticket.save()

                    log_activity(
                        user=request.user,
                        action="UPDATE",
                        module="Helpdesk",
                        instance=ticket,
                        description=(
                            f"Updated {ticket.ticket_id} status "
                            f"from {old_status} to {new_status}"
                        ),
                        changes=compute_field_changes(
                            before_snapshot, ticket, HELPDESK_AUDIT_FIELDS
                        ),
                        request=request,
                    )

                messages.success(
                    request,
                    "Ticket status updated successfully."
                )

                return redirect(
                    "helpdesk:ticket_detail",
                    pk=pk
                )

        # Employee or Superuser closes resolved ticket.
        elif action == "close":
            if not can_act_as_owner:
                raise PermissionDenied(
                    "Only the ticket owner or Super Administrator can close this ticket."
                )

            if ticket.status == SupportTicket.STATUS_RESOLVED:
                before_snapshot = capture_model_snapshot(
                    ticket, HELPDESK_AUDIT_FIELDS
                )
                with transaction.atomic():
                    ticket.status = SupportTicket.STATUS_CLOSED
                    ticket.save()

                    log_activity(
                        user=request.user,
                        action="UPDATE",
                        module="Helpdesk",
                        instance=ticket,
                        description=(
                            f"Ticket {ticket.ticket_id} closed by "
                            f"{request.user.username}"
                        ),
                        changes=compute_field_changes(
                            before_snapshot, ticket, HELPDESK_AUDIT_FIELDS
                        ),
                        request=request,
                    )

                messages.success(
                    request,
                    "Ticket closed successfully."
                )

                return redirect(
                    "helpdesk:ticket_detail",
                    pk=pk
                )

            messages.error(
                request,
                "Only resolved tickets can be closed."
            )

        # Employee or Superuser reopens resolved or closed ticket.
        elif action == "reopen":
            if not can_act_as_owner:
                raise PermissionDenied(
                    "Only the ticket owner or Super Administrator can reopen this ticket."
                )

            reopen_reason = request.POST.get(
                "reopen_reason",
                ""
            ).strip()

            if ticket.status not in (
                SupportTicket.STATUS_RESOLVED,
                SupportTicket.STATUS_CLOSED,
            ):
                messages.error(
                    request,
                    "Only resolved or closed tickets can be reopened."
                )

            elif len(reopen_reason) < MIN_REOPEN_REASON_LENGTH:
                messages.error(
                    request,
                    f"Please provide a reopen reason "
                    f"with at least {MIN_REOPEN_REASON_LENGTH} characters."
                )

            else:
                old_status = ticket.status
                before_snapshot = capture_model_snapshot(
                    ticket, HELPDESK_AUDIT_FIELDS
                )
                with transaction.atomic():
                    ticket.status = SupportTicket.STATUS_REOPENED
                    ticket.reopened_at = timezone.now()
                    ticket.reopened_by = request.user
                    ticket.reopen_reason = reopen_reason

                    ticket.save()

                    log_activity(
                        user=request.user,
                        action="UPDATE",
                        module="Helpdesk",
                        instance=ticket,
                        description=(
                            f"Reopened {ticket.ticket_id} "
                            f"from {old_status}. "
                            f"Reason: {reopen_reason}"
                        ),
                        changes=compute_field_changes(
                            before_snapshot, ticket, HELPDESK_AUDIT_FIELDS
                        ),
                        request=request,
                    )

                messages.success(
                    request,
                    f"Ticket {ticket.ticket_id} reopened successfully."
                )

                return redirect(
                    "helpdesk:ticket_detail",
                    pk=pk
                )

        else:
            raise PermissionDenied(
                "You do not have permission to perform this action."
            )

    # Page context.
    comment_form = TicketCommentForm()

    technicians = get_helpdesk_technicians()

    # Employee owner or Superuser can close resolved tickets.
    can_close = (
        can_act_as_owner
        and ticket.status == SupportTicket.STATUS_RESOLVED
    )

    # Employee owner or Superuser can reopen resolved/closed tickets.
    can_reopen = (
        can_act_as_owner
        and ticket.status in (
            SupportTicket.STATUS_RESOLVED,
            SupportTicket.STATUS_CLOSED,
        )
    )

    allowed_status_values = (
        get_allowed_status_transitions(ticket.status)
        if is_manager
        else []
    )
    if not can_resolve:
        allowed_status_values = [
            s for s in allowed_status_values if s != SupportTicket.STATUS_RESOLVED
        ]

    allowed_status_choices = [
        (value, label)
        for value, label in SupportTicket.STATUS_CHOICES
        if value in allowed_status_values
    ]

    linked_repairs = (
        ticket.repair_requests.select_related("asset", "repair_shop").order_by(
            "-reported_date", "-created_at"
        )
        if is_manager or request.user.has_perm("warranty_repairs.view_repairrequest")
        else []
    )
    linked_maintenance = (
        MaintenanceRecord.objects.filter(
            Q(ticket=ticket) | Q(repair_request__ticket=ticket)
        )
        .select_related("asset", "repair_request", "created_by")
        .distinct()
        .order_by("-reported_date", "-created_at")
        if is_manager or request.user.has_perm("maintenance.view_maintenancerecord")
        else []
    )

    active_asset_assignment = None
    can_view_custodian = bool(
        ticket.asset_id and (is_manager or request.user.has_perm("assignments.view_assignment"))
    )
    if can_view_custodian:
        from apps.assignments.models import Assignment

        active_asset_assignment = (
            Assignment.objects.filter(asset_id=ticket.asset_id, return_date__isnull=True)
            .select_related("employee")
            .first()
        )

    return render(
        request,
        "helpdesk/ticket_detail.html",
        {
            "ticket": ticket,
            "comments": ticket.comments.select_related("author"),
            "comment_form": comment_form,
            "technicians": technicians,
            "can_manage": is_manager,
            "can_assign": can_assign,
            "can_resolve": can_resolve,
            "can_comment": is_manager or is_owner,
            "is_owner": is_owner,
            "can_close": can_close,
            "can_reopen": can_reopen,
            "status_choices": allowed_status_choices,
            "priority_choices": SupportTicket.PRIORITY_CHOICES,
            "linked_repairs": linked_repairs,
            "linked_maintenance": linked_maintenance,
            "can_view_custodian": can_view_custodian,
            "active_asset_assignment": active_asset_assignment,
        }
    )
