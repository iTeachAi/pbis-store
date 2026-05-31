from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.forms import AuthenticationForm
from decimal import Decimal
from django.db import transaction
from django.db.models import Count, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import TeacherRegistrationForm
from .models import (Order, 
                     OrderArchive, 
                     OrderItem, 
                     RosterAccount, 
                     StoreItem, 
                     TeacherProfile, 
                     WorkerProfile, 
                     WorkdaySession,
                     PackingAssignment, 
                     DeliveryAssignment, 
                     DeliveryConfirmation, 
                     DeliveryIssue,
)

from .permissions import (
    can_manage_delivery_issues,
    can_manage_teacher_admins,
    can_manage_workers,
    can_view_archive_history,
    can_view_delivery_dashboard,
    can_view_fulfillment_overview,
    can_view_order_dashboard,
    can_view_packing_dashboard,
    can_view_workday_dashboard,
)

from .services import create_missing_roster_accounts, create_single_roster_account

# ----------------------- Helper Functions ------------------------#

def is_staff_user(user):
    return user.is_authenticated and user.is_staff

def is_superuser(user):
    return user.is_authenticated and user.is_superuser

def get_active_worker_profile(user):
    if not user.is_authenticated:
        return None

    if not hasattr(user, "roster_account"):
        return None

    roster_account = user.roster_account

    if not roster_account.active:
        return None

    if not hasattr(roster_account, "worker_profile"):
        return None

    worker_profile = roster_account.worker_profile

    if not worker_profile.active:
        return None

    if not worker_profile.can_pack and not worker_profile.can_deliver:
        return None

    return worker_profile

def get_current_packing_assignment(worker_profile):
    return (
        PackingAssignment.objects
        .select_related(
            "order",
            "order__roster_account",
            "order__teacher",
            "packer",
        )
        .prefetch_related("order__items__store_item")
        .filter(
            packer=worker_profile,
            status__in=["assigned", "in_progress"]
        )
        .order_by("assigned_at")
        .first()
    )


def assign_next_packing_order(worker_profile):
    """
    Assigns the next queued packing order to this packer.
    A packer can only have one active packing assignment at a time.
    """

    if not worker_profile.can_pack or not worker_profile.active:
        return None

    current_assignment = get_current_packing_assignment(worker_profile)

    if current_assignment:
        return current_assignment

    with transaction.atomic():
        next_order = (
            Order.objects
            .select_for_update()
            .filter(
                is_archived=False,
                status="queued_packing",
            )
            .exclude(
                packing_assignments__status__in=[
                    "assigned",
                    "in_progress",
                    "completed",
                ]
            )
            .order_by("created_at")
            .first()
        )

        if not next_order:
            return None

        assignment = PackingAssignment.objects.create(
            order=next_order,
            packer=worker_profile,
            status="assigned",
            workday_session=next_order.workday_session or get_active_workday_session()
        )

        worker_profile.work_status = "assigned"
        worker_profile.save(update_fields=["work_status"])

        next_order.status = "being_packed"
        next_order.save(update_fields=["status"])

        return assignment

def get_current_delivery_assignment(worker_profile):
    return (
        DeliveryAssignment.objects
        .select_related(
            "delivery_worker",
            "delivery_worker__roster_account",
            "homeroom_teacher",
        )
        .filter(
            delivery_worker=worker_profile,
            status__in=["assigned", "in_progress"]
        )
        .order_by("assigned_at")
        .first()
    )


def get_delivery_orders_for_assignment(assignment):
    return (
        Order.objects
        .select_related("roster_account", "teacher")
        .prefetch_related("items__store_item", "items__store_item__category")
        .filter(
            is_archived=False,
            teacher=assignment.homeroom_teacher,
            status__in=["queued_delivery", "out_for_delivery"]
        )
        .order_by("roster_account__roster_number", "created_at")
    )


def complete_delivery_assignment_if_finished(assignment):
    remaining_orders = get_delivery_orders_for_assignment(assignment).count()

    if remaining_orders == 0 and assignment.status != "completed":
        assignment.status = "completed"
        assignment.completed_at = timezone.now()
        assignment.save(update_fields=["status", "completed_at"])
        return True

    return False


def home(request):
    return render(request, "store/home.html")


def teacher_register(request):
    if request.user.is_authenticated:
        if hasattr(request.user, "roster_account"):
            messages.error(request, "Students cannot access teacher registration.")
            return redirect("student_store")

        if hasattr(request.user, "teacher_profile"):
            return redirect("teacher_dashboard")

        if request.user.is_staff:
            return redirect("admin_order_dashboard")
        
    if request.method == "POST":
        form = TeacherRegistrationForm(request.POST)

        if form.is_valid():
            teacher = form.save()

            try:
                create_missing_roster_accounts(teacher)
                messages.success(
                    request,
                    "Teacher account and student accounts were created successfully."
                )
                return redirect("teacher_login")

            except Exception as error:
                messages.error(request, f"Account generation failed: {error}")

        else:
            messages.error(request, "Please correct the errors below.")

    else:
        form = TeacherRegistrationForm()

    return render(request, "store/teacher_register.html", {
        "form": form
    })


def teacher_login(request):
    if request.user.is_authenticated:
        return redirect("teacher_dashboard")

    form = AuthenticationForm(request, data=request.POST or None)

    if request.method == "POST":
        if form.is_valid():
            user = form.get_user()

            if hasattr(user, "teacher_profile"):
                login(request, user)
                return redirect("teacher_dashboard")

            messages.error(request, "This login is not connected to a teacher account.")
        else:
            messages.error(request, "Invalid email or password.")

    return render(request, "store/teacher_login.html", {
        "form": form
    })


def get_active_workday_session():
    return (
        WorkdaySession.objects
        .filter(status="active")
        .order_by("-started_at")
        .first()
    )


def get_or_create_active_workday_session(user):
    session = get_active_workday_session()

    if session:
        return session

    return WorkdaySession.objects.create(
        title=f"PBIS Store Workday - {timezone.now().strftime('%B %d, %Y')}",
        started_by=user,
        status="active"
    )


def get_order_next_action(order):
    next_actions = {
        "pending": "Needs admin approval",
        "approved": "Ready to queue for packing",
        "queued_packing": "Waiting for packer assignment",
        "being_packed": "Waiting for packer to upload photo",
        "packed": "Ready to queue for delivery",
        "queued_delivery": "Waiting for delivery assignment",
        "out_for_delivery": "Waiting for teacher/student confirmation",
        "issue_reported": "Needs admin response",
        "delivered": "Complete",
        "canceled": "Canceled",
    }

    return next_actions.get(order.status, "Review needed")


def refund_order_tickets(order, reason=""):
    if order.tickets_refunded:
        return False

    roster_account = order.roster_account
    refund_amount = order.total_price

    roster_account.ticket_balance += int(refund_amount)
    roster_account.save(update_fields=["ticket_balance"])

    order.tickets_refunded = True
    order.refund_amount = refund_amount
    order.canceled_reason = reason
    order.save(update_fields=[
        "tickets_refunded",
        "refund_amount",
        "canceled_reason",
    ])

    return True

# --------- End of Helper Functions ----------------#


@login_required
def teacher_dashboard(request):
    if not hasattr(request.user, "teacher_profile"):
        messages.error(request, "This page is only for teacher accounts.")
        return redirect("home")

    teacher = request.user.teacher_profile
    roster_accounts = teacher.roster_accounts.all().order_by("roster_number")

    return render(request, "store/teacher_dashboard.html", {
        "teacher": teacher,
        "roster_accounts": roster_accounts,
    })


@login_required
def teacher_ticket_manager(request):
    if not hasattr(request.user, "teacher_profile"):
        messages.error(request, "This page is only for teacher accounts.")
        return redirect("home")

    teacher = request.user.teacher_profile
    roster_accounts = teacher.roster_accounts.all().order_by("roster_number")

    if request.method == "POST":
        try:
            for account in roster_accounts:
                ticket_value = request.POST.get(f"tickets_{account.id}", "0")
                ticket_value = int(ticket_value)

                if ticket_value < 0:
                    raise ValueError("Ticket balance cannot be negative.")

                account.ticket_balance = ticket_value
                account.save(update_fields=["ticket_balance"])

            messages.success(request, "Ticket balances were updated successfully.")
            return redirect("teacher_ticket_manager")

        except ValueError:
            messages.error(request, "Please enter valid whole numbers for ticket balances.")

    return render(request, "store/teacher_ticket_manager.html", {
        "teacher": teacher,
        "roster_accounts": roster_accounts,
    })


@login_required
def teacher_roster_sheet(request):
    if not hasattr(request.user, "teacher_profile"):
        messages.error(request, "This page is only for teacher accounts.")
        return redirect("home")

    teacher = request.user.teacher_profile
    roster_accounts = teacher.roster_accounts.all().order_by("roster_number")

    return render(request, "store/teacher_roster_sheet.html", {
        "teacher": teacher,
        "roster_accounts": roster_accounts,
    })

@login_required
def teacher_add_student(request):
    if not hasattr(request.user, "teacher_profile"):
        messages.error(request, "This page is only for teacher accounts.")
        return redirect("home")

    if request.method != "POST":
        return redirect("teacher_dashboard")

    teacher = request.user.teacher_profile

    try:
        roster_account = create_single_roster_account(teacher)

        teacher.roster_count = teacher.roster_accounts.filter(active=True).count()
        teacher.save(update_fields=["roster_count"])

        messages.success(
            request,
            f"New student account created: {roster_account.username}"
        )

    except Exception as error:
        messages.error(request, f"Student account could not be created: {error}")

    return redirect("teacher_dashboard")


@login_required
def teacher_delete_student(request, account_id):
    if not hasattr(request.user, "teacher_profile"):
        messages.error(request, "This page is only for teacher accounts.")
        return redirect("home")

    if request.method != "POST":
        return redirect("teacher_dashboard")

    teacher = request.user.teacher_profile

    roster_account = get_object_or_404(
        RosterAccount,
        id=account_id,
        teacher=teacher
    )

    username = roster_account.username

    if roster_account.orders.exists():
        # Keep account for order history, but disable login/use.
        roster_account.active = False
        roster_account.user.is_active = False

        roster_account.save(update_fields=["active"])
        roster_account.user.save(update_fields=["is_active"])

        messages.success(
            request,
            f"{username} was removed from the active roster. Order history was preserved."
        )

    else:
        # Safe to fully delete if no order history exists.
        user = roster_account.user
        roster_account.delete()
        user.delete()

        messages.success(
            request,
            f"{username} was deleted from the roster."
        )

    teacher.roster_count = teacher.roster_accounts.filter(active=True).count()
    teacher.save(update_fields=["roster_count"])

    return redirect("teacher_dashboard")


def student_login(request):
    if request.user.is_authenticated:
        return redirect("student_store")

    form = AuthenticationForm(request, data=request.POST or None)

    if request.method == "POST":
        if form.is_valid():
            user = form.get_user()

            if hasattr(user, "roster_account") and user.roster_account.active:
                login(request, user)

                worker_profile = get_active_worker_profile(user)

                if worker_profile:
                    return redirect("worker_dashboard")

                return redirect("student_store")

            messages.error(request, "This student account is not active.")
        else:
            messages.error(request, "Invalid username or password.")

    return render(request, "store/student_login.html", {
        "form": form
    })


def user_logout(request):
    logout(request)
    return redirect("home")


@login_required
def student_store(request):
    if not hasattr(request.user, "roster_account"):
        messages.error(request, "This page is only for student roster accounts.")
        return redirect("home")

    roster_account = request.user.roster_account

    if not roster_account.active:
        messages.error(request, "This student account is not active.")
        return redirect("logout")

    store_items = (
        StoreItem.objects
        .filter(active=True, category__active=True, inventory_count__gt=0)
        .select_related("category")
        .order_by("category__sort_order", "category__name", "name")
    )

    if request.method == "POST":
        selected_items = []

        for item in store_items:
            quantity_raw = request.POST.get(f"quantity_{item.id}", "0")

            try:
                quantity = int(quantity_raw)
            except ValueError:
                quantity = 0

            if quantity > 0:
                selected_items.append((item.id, quantity))

        if not selected_items:
            messages.error(request, "Please select at least one item.")
            return redirect("student_store")

        try:
            with transaction.atomic():
                roster_account = RosterAccount.objects.select_for_update().get(
                    id=request.user.roster_account.id
                )

                if not roster_account.active:
                    raise ValueError("This student account is not active.")

                order_total = 0
                order_items_to_create = []

                for item_id, quantity in selected_items:
                    item = StoreItem.objects.select_for_update().get(
                        id=item_id,
                        active=True,
                        category__active=True
                    )

                    if item.inventory_count < quantity:
                        raise ValueError(
                            f"Not enough inventory for {item.name}. "
                            f"Available: {item.inventory_count}"
                        )

                    item_cost = int(item.ticket_cost)
                    line_total = item_cost * quantity
                    order_total += line_total

                    order_items_to_create.append((item, quantity, item_cost))

                if order_total > roster_account.ticket_balance:
                    raise ValueError(
                        f"You do not have enough tickets. "
                        f"Your balance is {roster_account.ticket_balance}, "
                        f"but this order costs {order_total}."
                    )

                order = Order.objects.create(
                    roster_account=roster_account,
                    teacher=roster_account.teacher,
                    total_price=order_total
                )

                for item, quantity, item_cost in order_items_to_create:
                    OrderItem.objects.create(
                        order=order,
                        store_item=item,
                        quantity=quantity,
                        item_price_at_time_of_order=item_cost
                    )

                    item.inventory_count -= quantity
                    item.save(update_fields=["inventory_count"])

                roster_account.ticket_balance -= order_total
                roster_account.save(update_fields=["ticket_balance"])

            return redirect("order_success", order_id=order.id)

        except Exception as error:
            messages.error(request, f"Order could not be completed: {error}")
            return redirect("student_store")

    return render(request, "store/student_store.html", {
        "roster_account": roster_account,
        "store_items": store_items,
    })

@login_required
def worker_dashboard(request):
    worker_profile = get_active_worker_profile(request.user)

    if not worker_profile:
        messages.error(request, "You do not have access to worker tools.")
        return redirect("student_store")

    worker_profile.last_active_at = timezone.now()
    worker_profile.save(update_fields=["last_active_at"])

    return render(request, "store/worker_dashboard.html", {
        "worker_profile": worker_profile,
    })

@login_required
def packer_dashboard(request):
    worker_profile = get_active_worker_profile(request.user)

    if not worker_profile or not worker_profile.can_pack:
        messages.error(request, "You do not have access to the packing tool.")
        return redirect("student_store")

    worker_profile.last_active_at = timezone.now()
    worker_profile.save(update_fields=["last_active_at"])

    assignment = get_current_packing_assignment(worker_profile)

    if not assignment:
        assignment = assign_next_packing_order(worker_profile)

    return render(request, "store/packer_dashboard.html", {
        "worker_profile": worker_profile,
        "assignment": assignment,
    })




@login_required
def packer_order_detail(request, assignment_id):
    worker_profile = get_active_worker_profile(request.user)

    if not worker_profile or not worker_profile.can_pack:
        messages.error(request, "You do not have access to the packing tool.")
        return redirect("student_store")

    assignment = get_object_or_404(
        PackingAssignment.objects.select_related(
            "order",
            "order__roster_account",
            "order__teacher",
            "packer",
            "packer__roster_account",
        ).prefetch_related("order__items__store_item"),
        id=assignment_id,
        packer=worker_profile,
        status__in=["assigned", "in_progress"]
    )

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "start":
            assignment.status = "in_progress"
            assignment.started_at = timezone.now()
            assignment.save(update_fields=["status", "started_at"])

            worker_profile.work_status = "working"
            worker_profile.save(update_fields=["work_status"])

            messages.success(request, "Order marked as in progress.")
            return redirect("packer_order_detail", assignment_id=assignment.id)

        if action == "complete":
            item_checklist = {}
            unchecked_items = []

            for order_item in assignment.order.items.all():
                field_name = f"item_checked_{order_item.id}"
                is_checked = request.POST.get(field_name) == "on"

                item_checklist[str(order_item.id)] = is_checked

                if not is_checked:
                    unchecked_items.append(order_item.store_item.name)

            if unchecked_items:
                messages.error(
                    request,
                    "Please check off every item before marking this order packed."
                )
                return redirect("packer_order_detail", assignment_id=assignment.id)
            
            packed_photo = request.FILES.get("packed_photo")
            notes = request.POST.get("notes", "").strip()
            worker_profile.work_status = "waiting"


            if not packed_photo and not assignment.packed_photo:
                messages.error(request, "A packed order photo is required before marking this order packed.")
                return redirect("packer_order_detail", assignment_id=assignment.id)

            if packed_photo:
                assignment.packed_photo = packed_photo

            assignment.notes = notes
            assignment.status = "completed"
            assignment.completed_at = timezone.now()
            assignment.save(update_fields=[
                "packed_photo",
                "notes",
                "status",
                "completed_at",
                "item_checklist",
            ])

            order = assignment.order
            order.status = "packed"
            order.save(update_fields=["status"])

            worker_profile.total_orders_packed += 1
            worker_profile.last_active_at = timezone.now()
            worker_profile.save(update_fields=[
                "total_orders_packed",
                "last_active_at",
                "work_status",
            ])

            next_assignment = assign_next_packing_order(worker_profile)

            if next_assignment:
                messages.success(
                    request,
                    f"Order #{order.id} marked packed. Your next order is ready."
                )
                return redirect("packer_order_detail", assignment_id=next_assignment.id)

            messages.success(
                request,
                f"Order #{order.id} marked packed. No more queued orders are available right now."
            )
            return redirect("packer_dashboard")

        if action == "issue":
            notes = request.POST.get("notes", "").strip()

            assignment.notes = notes
            assignment.status = "issue_reported"
            assignment.completed_at = timezone.now()
            assignment.save(update_fields=[
                "notes",
                "status",
                "completed_at",
            ])

            order = assignment.order
            order.status = "queued_packing"
            order.save(update_fields=["status"])

            messages.error(
                request,
                f"Issue reported for Order #{order.id}. The order was sent back to the packing queue."
            )

            return redirect("packer_dashboard")

    return render(request, "store/packer_order_detail.html", {
        "assignment": assignment,
        "worker_profile": worker_profile,
        "order": assignment.order,
    })

@login_required
def delivery_dashboard(request):
    worker_profile = get_active_worker_profile(request.user)

    if not worker_profile or not worker_profile.can_deliver:
        messages.error(request, "You do not have access to the delivery tool.")
        return redirect("student_store")

    worker_profile.last_active_at = timezone.now()
    worker_profile.save(update_fields=["last_active_at"])

    assignment = get_current_delivery_assignment(worker_profile)
    orders = []

    if assignment:
        complete_delivery_assignment_if_finished(assignment)
        assignment.refresh_from_db()
        orders = get_delivery_orders_for_assignment(assignment)

    return render(request, "store/delivery_dashboard.html", {
        "worker_profile": worker_profile,
        "assignment": assignment,
        "orders": orders,
    })


@login_required
def delivery_start_assignment(request, assignment_id):
    worker_profile = get_active_worker_profile(request.user)

    if not worker_profile or not worker_profile.can_deliver:
        messages.error(request, "You do not have access to the delivery tool.")
        return redirect("student_store")

    assignment = get_object_or_404(
        DeliveryAssignment,
        id=assignment_id,
        delivery_worker=worker_profile,
        status="assigned"
    )

    if request.method != "POST":
        return redirect("delivery_dashboard")

    assignment.status = "in_progress"
    assignment.started_at = timezone.now()
    assignment.save(update_fields=["status", "started_at"])

    Order.objects.filter(
        is_archived=False,
        status="queued_delivery",
        teacher=assignment.homeroom_teacher
    ).update(status="out_for_delivery")

    messages.success(
        request,
        f"Delivery route started for {assignment.homeroom_teacher.last_name} Homeroom."
    )

    return redirect("delivery_dashboard")


@login_required
def delivery_confirm_order(request, assignment_id, order_id):
    worker_profile = get_active_worker_profile(request.user)

    if not worker_profile or not worker_profile.can_deliver:
        messages.error(request, "You do not have access to the delivery tool.")
        return redirect("student_store")

    assignment = get_object_or_404(
        DeliveryAssignment,
        id=assignment_id,
        delivery_worker=worker_profile,
        status="in_progress"
    )

    order = get_object_or_404(
        Order.objects
        .select_related("roster_account", "teacher")
        .prefetch_related("items__store_item", "items__store_item__category"),
        id=order_id,
        teacher=assignment.homeroom_teacher,
        status="out_for_delivery",
        is_archived=False
    )

    if request.method == "POST":
        confirmed_student_username = request.POST.get(
            "confirmed_student_username",
            ""
        ).strip().lower()

        teacher_confirmed = request.POST.get("teacher_confirmed") == "on"
        student_confirmed = request.POST.get("student_confirmed") == "on"
        receipt_confirmed = request.POST.get("receipt_confirmed") == "on"
        notes = request.POST.get("notes", "").strip()

        expected_username = order.roster_account.username.lower()

        if confirmed_student_username != expected_username:
            messages.error(
                request,
                f"Student username does not match. Expected {order.roster_account.username}."
            )
            return redirect(
                "delivery_confirm_order",
                assignment_id=assignment.id,
                order_id=order.id
            )

        if not teacher_confirmed or not student_confirmed or not receipt_confirmed:
            messages.error(
                request,
                "Teacher confirmation, student confirmation, and receipt confirmation are all required."
            )
            return redirect(
                "delivery_confirm_order",
                assignment_id=assignment.id,
                order_id=order.id
            )

        with transaction.atomic():
            DeliveryConfirmation.objects.create(
                assignment=assignment,
                order=order,
                delivery_worker=worker_profile,
                confirmed_student_username=order.roster_account.username,
                teacher_confirmed=teacher_confirmed,
                student_confirmed=student_confirmed,
                receipt_confirmed=receipt_confirmed,
                notes=notes,
            )

            order.status = "delivered"
            order.save(update_fields=["status"])

            worker_profile.total_orders_delivered += 1
            worker_profile.last_active_at = timezone.now()
            worker_profile.save(update_fields=[
                "total_orders_delivered",
                "last_active_at",
            ])

        assignment_completed = complete_delivery_assignment_if_finished(assignment)

        if assignment_completed:
            messages.success(
                request,
                f"Order #{order.id} delivered. Homeroom delivery assignment completed."
            )
        else:
            messages.success(
                request,
                f"Order #{order.id} marked delivered."
            )

        return redirect("delivery_dashboard")

    return render(request, "store/delivery_confirm_order.html", {
        "assignment": assignment,
        "order": order,
        "worker_profile": worker_profile,
    })

@login_required
def order_success(request, order_id):
    order = get_object_or_404(Order, id=order_id)

    if not hasattr(request.user, "roster_account"):
        messages.error(request, "This page is only for student roster accounts.")
        return redirect("home")

    if order.roster_account != request.user.roster_account:
        messages.error(request, "You do not have permission to view this order.")
        return redirect("student_store")

    return render(request, "store/order_success.html", {
        "order": order
    })

@login_required
def delivery_report_issue(request, assignment_id, order_id):
    worker_profile = get_active_worker_profile(request.user)

    if not worker_profile or not worker_profile.can_deliver:
        messages.error(request, "You do not have access to the delivery tool.")
        return redirect("student_store")

    assignment = get_object_or_404(
        DeliveryAssignment,
        id=assignment_id,
        delivery_worker=worker_profile,
        status="in_progress"
    )

    order = get_object_or_404(
        Order.objects.select_related("roster_account", "teacher"),
        id=order_id,
        teacher=assignment.homeroom_teacher,
        status="out_for_delivery",
        is_archived=False
    )

    if request.method == "POST":
        issue_type = request.POST.get("issue_type")
        description = request.POST.get("description", "").strip()

        if not issue_type or not description:
            messages.error(request, "Please select an issue type and describe the issue.")
            return redirect(
                "delivery_report_issue",
                assignment_id=assignment.id,
                order_id=order.id
            )

        DeliveryIssue.objects.create(
            assignment=assignment,
            order=order,
            reported_by=worker_profile,
            issue_type=issue_type,
            description=description,
            status="open"
        )

        order.status = "issue_reported"
        order.save(update_fields=["status"])

        messages.success(
            request,
            f"Issue reported for Order #{order.id}. Admin has been notified."
        )

        return redirect("delivery_dashboard")

    return render(request, "store/delivery_report_issue.html", {
        "assignment": assignment,
        "order": order,
        "worker_profile": worker_profile,
        "issue_type_choices": DeliveryIssue.ISSUE_TYPE_CHOICES,
    })


@user_passes_test(can_view_order_dashboard, login_url="/admin/login/")
def admin_order_dashboard(request):
    orders = (
        Order.objects
        .filter(is_archived=False)
        .select_related("roster_account", "teacher")
        .prefetch_related("items__store_item")
        .all()
    )

    grade_level = request.GET.get("grade_level", "")
    hall = request.GET.get("hall", "")
    teacher = request.GET.get("teacher", "")
    status = request.GET.get("status", "")
    student = request.GET.get("student", "")
    search = request.GET.get("search", "")

    if grade_level:
        orders = orders.filter(grade_level_snapshot=grade_level)

    if hall:
        orders = orders.filter(hall_snapshot=hall)

    if teacher:
        orders = orders.filter(teacher_last_name_snapshot=teacher)

    if status:
        orders = orders.filter(status=status)

    if teacher and student:
        orders = orders.filter(roster_account_id=student)

    if search:
        orders = orders.filter(roster_account__username__icontains=search)

    if request.method == "POST":
        order_id = request.POST.get("order_id")
        new_status = request.POST.get("status")

        order = get_object_or_404(Order, id=order_id, is_archived=False)

        valid_statuses = [choice[0] for choice in Order.STATUS_CHOICES]

        if new_status in valid_statuses:
            order.status = new_status
            order.save(update_fields=["status"])
            messages.success(request, f"Order #{order.id} status updated.")
        else:
            messages.error(request, "Invalid order status.")

        return redirect("admin_order_dashboard")

    active_orders = Order.objects.filter(is_archived=False)

    total_orders = active_orders.count()
    pending_orders = active_orders.filter(status="pending").count()
    approved_orders = active_orders.filter(status="approved").count()
    packed_orders = active_orders.filter(status="packed").count()
    delivered_orders = active_orders.filter(status="delivered").count()
    canceled_orders = active_orders.filter(status="canceled").count()

    total_tickets_spent = active_orders.aggregate(
        total=Sum("total_price")
    )["total"] or 0

    grade_levels = (
        active_orders
        .exclude(grade_level_snapshot="")
        .values_list("grade_level_snapshot", flat=True)
        .distinct()
        .order_by("grade_level_snapshot")
    )

    halls = (
        active_orders
        .exclude(hall_snapshot="")
        .values_list("hall_snapshot", flat=True)
        .distinct()
        .order_by("hall_snapshot")
    )

    teachers = (
        active_orders
        .exclude(teacher_last_name_snapshot="")
        .values_list("teacher_last_name_snapshot", flat=True)
        .distinct()
        .order_by("teacher_last_name_snapshot")
    )

    students = RosterAccount.objects.none()

    if teacher:
        students = (
            RosterAccount.objects
            .filter(
                teacher__last_name=teacher,
                orders__is_archived=False
            )
            .distinct()
            .order_by("roster_number", "username")
        )

    return render(request, "store/admin_order_dashboard.html", {
        "orders": orders,
        "grade_levels": grade_levels,
        "halls": halls,
        "teachers": teachers,
        "students": students,
        "status_choices": Order.STATUS_CHOICES,

        "selected_grade_level": grade_level,
        "selected_hall": hall,
        "selected_teacher": teacher,
        "selected_status": status,
        "selected_student": student,
        "search": search,

        "total_orders": total_orders,
        "pending_orders": pending_orders,
        "approved_orders": approved_orders,
        "packed_orders": packed_orders,
        "delivered_orders": delivered_orders,
        "canceled_orders": canceled_orders,
        "total_tickets_spent": total_tickets_spent,
    })

@user_passes_test(can_manage_workers, login_url="/admin/login/")
def admin_worker_dashboard(request):
    search = request.GET.get("search", "").strip()
    searched_account = None

    if search:
        searched_account = (
            RosterAccount.objects
            .select_related("teacher")
            .filter(username__iexact=search)
            .first()
        )

    if request.method == "POST":
        action = request.POST.get("action")

        # Create or update worker from search result
        if action == "save_from_search":
            roster_account_id = request.POST.get("roster_account_id")
            can_pack = request.POST.get("can_pack") == "on"
            can_deliver = request.POST.get("can_deliver") == "on"
            active = request.POST.get("active") == "on"

            roster_account = get_object_or_404(
                RosterAccount,
                id=roster_account_id,
                active=True
            )

            worker_profile, created = WorkerProfile.objects.get_or_create(
                roster_account=roster_account
            )

            worker_profile.can_pack = can_pack
            worker_profile.can_deliver = can_deliver
            worker_profile.active = active
            worker_profile.save()

            messages.success(
                request,
                f"Worker privileges updated for {roster_account.username}."
            )

            return redirect("admin_worker_dashboard")

        # Edit existing worker from table
        if action == "update_worker":
            worker_id = request.POST.get("worker_id")
            can_pack = request.POST.get("can_pack") == "on"
            can_deliver = request.POST.get("can_deliver") == "on"
            active = request.POST.get("active") == "on"

            worker_profile = get_object_or_404(WorkerProfile, id=worker_id)

            worker_profile.can_pack = can_pack
            worker_profile.can_deliver = can_deliver
            worker_profile.active = active
            worker_profile.save(update_fields=[
                "can_pack",
                "can_deliver",
                "active",
                "updated_at",
            ])

            messages.success(
                request,
                f"Worker roles updated for {worker_profile.roster_account.username}."
            )

            return redirect("admin_worker_dashboard")

        # Remove worker access
        if action == "delete_worker":
            worker_id = request.POST.get("worker_id")
            worker_profile = get_object_or_404(WorkerProfile, id=worker_id)
            username = worker_profile.roster_account.username

            has_packing_history = worker_profile.packing_assignments.exists()
            has_delivery_history = worker_profile.delivery_assignments.exists()

            if has_packing_history or has_delivery_history:
                # Preserve history by deactivating instead of deleting.
                worker_profile.can_pack = False
                worker_profile.can_deliver = False
                worker_profile.active = False
                worker_profile.save(update_fields=[
                    "can_pack",
                    "can_deliver",
                    "active",
                    "updated_at",
                ])

                messages.success(
                    request,
                    f"{username} has fulfillment history, so worker access was deactivated instead of deleted."
                )
            else:
                worker_profile.delete()

                messages.success(
                    request,
                    f"Worker access removed for {username}."
                )

            return redirect("admin_worker_dashboard")

    all_workers = (
        WorkerProfile.objects
        .select_related("roster_account", "roster_account__teacher")
        .all()
        .order_by("roster_account__username")
    )

    packers = all_workers.filter(can_pack=True)
    delivery_workers = all_workers.filter(can_deliver=True)
    inactive_workers = all_workers.filter(active=False)

    return render(request, "store/admin_worker_dashboard.html", {
        "search": search,
        "searched_account": searched_account,
        "workers": all_workers,
        "packers": packers,
        "delivery_workers": delivery_workers,
        "inactive_workers": inactive_workers,
    })

@user_passes_test(can_view_packing_dashboard, login_url="/admin/login/")
def admin_packing_dashboard(request):
    if request.method == "POST":
        action = request.POST.get("action")

        if action == "queue_approved_orders":
            updated_count = (
                Order.objects
                .filter(
                    is_archived=False,
                    status="approved"
                )
                .update(
                    status="queued_packing",
                    workday_session=get_or_create_active_workday_session(request.user)
                )
            )

            messages.success(
                request,
                f"{updated_count} approved orders were added to the packing queue."
            )

            return redirect("admin_packing_dashboard")

        if action == "assign_packers":
            selected_packer_ids = request.POST.getlist("packer_ids")

            if not selected_packer_ids:
                messages.error(request, "Please select at least one packer.")
                return redirect("admin_packing_dashboard")

            assigned_count = 0

            for packer_id in selected_packer_ids:
                worker_profile = WorkerProfile.objects.filter(
                    id=packer_id,
                    can_pack=True,
                    active=True
                ).first()

                if worker_profile:
                    assignment = assign_next_packing_order(worker_profile)

                    if assignment:
                        assigned_count += 1

            messages.success(
                request,
                f"Packing assignments sent to {assigned_count} packer(s)."
            )

            return redirect("admin_packing_dashboard")

    approved_orders_count = Order.objects.filter(
        is_archived=False,
        status="approved"
    ).count()

    queued_orders_count = Order.objects.filter(
        is_archived=False,
        status="queued_packing"
    ).count()

    being_packed_count = Order.objects.filter(
        is_archived=False,
        status="being_packed"
    ).count()

    packed_count = Order.objects.filter(
        is_archived=False,
        status="packed"
    ).count()

    available_packers = (
        WorkerProfile.objects
        .select_related("roster_account", "roster_account__teacher")
        .filter(
            can_pack=True,
            active=True,
            roster_account__active=True
        )
        .order_by("roster_account__username")
    )

    active_assignments = (
        PackingAssignment.objects
        .select_related(
            "order",
            "order__roster_account",
            "packer",
            "packer__roster_account",
        )
        .filter(status__in=["assigned", "in_progress"])
        .order_by("assigned_at")
    )

    completed_assignments = (
        PackingAssignment.objects
        .select_related(
            "order",
            "order__roster_account",
            "packer",
            "packer__roster_account",
        )
        .filter(status="completed")
        .order_by("-completed_at")[:25]
    )

    queued_orders = (
        Order.objects
        .select_related("roster_account", "teacher")
        .filter(
            is_archived=False,
            status="queued_packing"
        )
        .order_by("created_at")
    )

    return render(request, "store/admin_packing_dashboard.html", {
        "approved_orders_count": approved_orders_count,
        "queued_orders_count": queued_orders_count,
        "being_packed_count": being_packed_count,
        "packed_count": packed_count,
        "available_packers": available_packers,
        "active_assignments": active_assignments,
        "completed_assignments": completed_assignments,
        "queued_orders": queued_orders,
    })

@user_passes_test(can_view_delivery_dashboard, login_url="/admin/login/")
def admin_delivery_dashboard(request):
    if request.method == "POST":
        action = request.POST.get("action")

        if action == "queue_packed_orders":
            updated_count = (
                Order.objects
                .filter(
                    is_archived=False,
                    status="packed"
                )
                .update(status="queued_delivery")
            )

            messages.success(
                request,
                f"{updated_count} packed orders were added to the delivery queue."
            )

            return redirect("admin_delivery_dashboard")

        if action == "assign_delivery_worker":
            delivery_worker_id = request.POST.get("delivery_worker_id")
            teacher_id = request.POST.get("teacher_id")

            delivery_worker = WorkerProfile.objects.filter(
                id=delivery_worker_id,
                can_deliver=True,
                active=True,
                roster_account__active=True
            ).first()

            if not delivery_worker:
                messages.error(request, "Please select a valid delivery worker.")
                return redirect("admin_delivery_dashboard")

            homeroom_teacher = TeacherProfile.objects.filter(id=teacher_id).first()

            if not homeroom_teacher:
                messages.error(request, "Please select a valid homeroom.")
                return redirect("admin_delivery_dashboard")

            worker_has_active_assignment = DeliveryAssignment.objects.filter(
                delivery_worker=delivery_worker,
                status__in=["assigned", "in_progress"]
            ).exists()

            if worker_has_active_assignment:
                messages.error(
                    request,
                    f"{delivery_worker.roster_account.username} already has an active delivery assignment."
                )
                return redirect("admin_delivery_dashboard")

            homeroom_has_active_assignment = DeliveryAssignment.objects.filter(
                homeroom_teacher=homeroom_teacher,
                status__in=["assigned", "in_progress"]
            ).exists()

            if homeroom_has_active_assignment:
                messages.error(
                    request,
                    f"{homeroom_teacher.last_name} Homeroom already has an active delivery assignment."
                )
                return redirect("admin_delivery_dashboard")

            queued_order_count = Order.objects.filter(
                is_archived=False,
                status="queued_delivery",
                teacher=homeroom_teacher
            ).count()

            if queued_order_count == 0:
                messages.error(
                    request,
                    f"No queued delivery orders found for {homeroom_teacher.last_name} Homeroom."
                )
                return redirect("admin_delivery_dashboard")

            DeliveryAssignment.objects.create(
                delivery_worker=delivery_worker,
                grade_level=homeroom_teacher.grade_level,
                hall=homeroom_teacher.hall,
                homeroom_teacher=homeroom_teacher,
                status="assigned"
            )

            messages.success(
                request,
                f"{delivery_worker.roster_account.username} was assigned to deliver "
                f"{queued_order_count} order(s) for {homeroom_teacher.last_name} Homeroom."
            )

            return redirect("admin_delivery_dashboard")

    packed_orders_count = Order.objects.filter(
        is_archived=False,
        status="packed"
    ).count()

    queued_delivery_count = Order.objects.filter(
        is_archived=False,
        status="queued_delivery"
    ).count()

    out_for_delivery_count = Order.objects.filter(
        is_archived=False,
        status="out_for_delivery"
    ).count()

    delivered_count = Order.objects.filter(
        is_archived=False,
        status="delivered"
    ).count()

    available_delivery_workers = (
        WorkerProfile.objects
        .select_related("roster_account", "roster_account__teacher")
        .filter(
            can_deliver=True,
            active=True,
            roster_account__active=True
        )
        .order_by("roster_account__username")
    )

    homerooms_with_queued_orders = (
        TeacherProfile.objects
        .filter(
            orders__is_archived=False,
            orders__status="queued_delivery"
        )
        .distinct()
        .order_by("grade_level", "hall", "last_name")
    )

    active_assignments = (
        DeliveryAssignment.objects
        .select_related(
            "delivery_worker",
            "delivery_worker__roster_account",
            "homeroom_teacher",
        )
        .filter(status__in=["assigned", "in_progress"])
        .order_by("assigned_at")
    )

    completed_assignments = (
        DeliveryAssignment.objects
        .select_related(
            "delivery_worker",
            "delivery_worker__roster_account",
            "homeroom_teacher",
        )
        .filter(status="completed")
        .order_by("-completed_at")[:25]
    )

    queued_orders = (
        Order.objects
        .select_related("roster_account", "teacher")
        .filter(
            is_archived=False,
            status="queued_delivery"
        )
        .order_by("grade_level_snapshot", "hall_snapshot", "teacher_last_name_snapshot")
    )

    return render(request, "store/admin_delivery_dashboard.html", {
        "packed_orders_count": packed_orders_count,
        "queued_delivery_count": queued_delivery_count,
        "out_for_delivery_count": out_for_delivery_count,
        "delivered_count": delivered_count,
        "available_delivery_workers": available_delivery_workers,
        "homerooms_with_queued_orders": homerooms_with_queued_orders,
        "active_assignments": active_assignments,
        "completed_assignments": completed_assignments,
        "queued_orders": queued_orders,
    })

@user_passes_test(can_manage_delivery_issues, login_url="/admin/login/")
def admin_delivery_issue_dashboard(request):
    open_issues = (
        DeliveryIssue.objects
        .select_related(
            "order",
            "order__roster_account",
            "order__teacher",
            "reported_by",
            "reported_by__roster_account",
        )
        .filter(status__in=["open", "admin_reviewed"])
        .order_by("created_at")
    )

    resolved_issues = (
        DeliveryIssue.objects
        .select_related(
            "order",
            "order__roster_account",
            "reported_by",
            "reported_by__roster_account",
            "resolved_by",
        )
        .filter(status__in=["resolved", "canceled"])
        .order_by("-resolved_at")[:25]
    )

    return render(request, "store/admin_delivery_issue_dashboard.html", {
        "open_issues": open_issues,
        "resolved_issues": resolved_issues,
    })

@user_passes_test(can_view_workday_dashboard, login_url="/admin/login/")
def admin_workday_dashboard(request):
    active_session = get_active_workday_session()

    if request.method == "POST":
        action = request.POST.get("action")

        # Start workday
        if action == "start_workday":
            if active_session:
                messages.error(request, "A workday session is already active.")
                return redirect("admin_workday_dashboard")

            title = request.POST.get("title", "").strip()

            if not title:
                title = f"PBIS Store Workday - {timezone.now().strftime('%B %d, %Y')}"

            WorkdaySession.objects.create(
                title=title,
                started_by=request.user,
                status="active"
            )

            messages.success(request, "Workday session started.")
            return redirect("admin_workday_dashboard")

        # End workday
        if action == "end_workday":
            if not active_session:
                messages.error(request, "There is no active workday session to end.")
                return redirect("admin_workday_dashboard")

            active_session.status = "completed"
            active_session.ended_by = request.user
            active_session.ended_at = timezone.now()
            active_session.save(update_fields=[
                "status",
                "ended_by",
                "ended_at",
            ])

            messages.success(request, "Workday session ended.")
            return redirect("admin_workday_dashboard")

        # Approve all pending orders
        if action == "approve_all_pending":
            current_session = get_or_create_active_workday_session(request.user)

            updated_count = (
                Order.objects
                .filter(is_archived=False, status="pending")
                .update(
                    status="approved",
                    workday_session=current_session
                )
            )

            messages.success(request, f"{updated_count} pending order(s) approved.")
            return redirect("admin_workday_dashboard")

        # Approve selected pending orders
        if action == "approve_selected_pending":
            selected_order_ids = request.POST.getlist("selected_orders")

            if not selected_order_ids:
                messages.error(request, "Please select at least one pending order.")
                return redirect("admin_workday_dashboard")

            current_session = get_or_create_active_workday_session(request.user)

            updated_count = (
                Order.objects
                .filter(
                    id__in=selected_order_ids,
                    is_archived=False,
                    status="pending"
                )
                .update(
                    status="approved",
                    workday_session=current_session
                )
            )

            messages.success(request, f"{updated_count} selected order(s) approved.")
            return redirect("admin_workday_dashboard")

        # Queue approved orders for packing
        if action == "queue_approved_for_packing":
            current_session = get_or_create_active_workday_session(request.user)

            updated_count = (
                Order.objects
                .filter(is_archived=False, status="approved")
                .update(
                    status="queued_packing",
                    workday_session=current_session
                )
            )

            messages.success(
                request,
                f"{updated_count} approved order(s) queued for packing."
            )
            return redirect("admin_workday_dashboard")

        # Send queued orders to available packers automatically
        if action == "send_orders_to_packers":
            available_packers = (
                WorkerProfile.objects
                .filter(
                    can_pack=True,
                    active=True,
                    roster_account__active=True,
                    work_status__in=["available", "waiting"]
                )
                .exclude(
                    packing_assignments__status__in=["assigned", "in_progress"]
                )
                .distinct()
                .order_by("roster_account__username")
            )

            assigned_count = 0

            for packer in available_packers:
                assignment = assign_next_packing_order(packer)

                if assignment:
                    assigned_count += 1

            messages.success(
                request,
                f"{assigned_count} packer(s) received a new order."
            )
            return redirect("admin_workday_dashboard")

        # Queue packed orders for delivery
        if action == "queue_packed_for_delivery":
            updated_count = (
                Order.objects
                .filter(is_archived=False, status="packed")
                .update(status="queued_delivery")
            )

            messages.success(
                request,
                f"{updated_count} packed order(s) queued for delivery."
            )
            return redirect("admin_workday_dashboard")

        # Assign delivery route
        if action == "assign_delivery_route":
            delivery_worker_id = request.POST.get("delivery_worker_id")
            teacher_id = request.POST.get("teacher_id")

            delivery_worker = WorkerProfile.objects.filter(
                id=delivery_worker_id,
                can_deliver=True,
                active=True,
                roster_account__active=True
            ).first()

            if not delivery_worker:
                messages.error(request, "Please select a valid delivery worker.")
                return redirect("admin_workday_dashboard")

            homeroom_teacher = TeacherProfile.objects.filter(id=teacher_id).first()

            if not homeroom_teacher:
                messages.error(request, "Please select a valid homeroom.")
                return redirect("admin_workday_dashboard")

            worker_has_active_assignment = DeliveryAssignment.objects.filter(
                delivery_worker=delivery_worker,
                status__in=["assigned", "in_progress"]
            ).exists()

            if worker_has_active_assignment:
                messages.error(
                    request,
                    f"{delivery_worker.roster_account.username} already has an active delivery assignment."
                )
                return redirect("admin_workday_dashboard")

            homeroom_has_active_assignment = DeliveryAssignment.objects.filter(
                homeroom_teacher=homeroom_teacher,
                status__in=["assigned", "in_progress"]
            ).exists()

            if homeroom_has_active_assignment:
                messages.error(
                    request,
                    f"{homeroom_teacher.last_name} Homeroom already has an active delivery assignment."
                )
                return redirect("admin_workday_dashboard")

            queued_order_count = Order.objects.filter(
                is_archived=False,
                status="queued_delivery",
                teacher=homeroom_teacher
            ).count()

            if queued_order_count == 0:
                messages.error(
                    request,
                    f"No queued delivery orders found for {homeroom_teacher.last_name} Homeroom."
                )
                return redirect("admin_workday_dashboard")

            current_session = get_or_create_active_workday_session(request.user)

            DeliveryAssignment.objects.create(
                delivery_worker=delivery_worker,
                grade_level=homeroom_teacher.grade_level,
                hall=homeroom_teacher.hall,
                homeroom_teacher=homeroom_teacher,
                status="assigned",
                workday_session=current_session
            )

            delivery_worker.work_status = "assigned"
            delivery_worker.save(update_fields=["work_status"])

            messages.success(
                request,
                f"{delivery_worker.roster_account.username} was assigned to "
                f"{homeroom_teacher.last_name} Homeroom."
            )
            return redirect("admin_workday_dashboard")

    active_orders = (
        Order.objects
        .filter(is_archived=False)
        .select_related("roster_account", "teacher")
        .prefetch_related("items__store_item", "items__store_item__category")
        .order_by("-created_at")
    )

    pending_orders = active_orders.filter(status="pending")
    open_issue_orders = active_orders.filter(status="issue_reported")

    order_status_counts = {
        "pending": active_orders.filter(status="pending").count(),
        "approved": active_orders.filter(status="approved").count(),
        "queued_packing": active_orders.filter(status="queued_packing").count(),
        "being_packed": active_orders.filter(status="being_packed").count(),
        "packed": active_orders.filter(status="packed").count(),
        "queued_delivery": active_orders.filter(status="queued_delivery").count(),
        "out_for_delivery": active_orders.filter(status="out_for_delivery").count(),
        "delivered": active_orders.filter(status="delivered").count(),
        "issue_reported": active_orders.filter(status="issue_reported").count(),
        "canceled": active_orders.filter(status="canceled").count(),
    }

    available_packers = (
        WorkerProfile.objects
        .select_related("roster_account", "roster_account__teacher")
        .filter(
            can_pack=True,
            active=True,
            roster_account__active=True,
            work_status__in=["available", "waiting"]
        )
        .exclude(
            packing_assignments__status__in=["assigned", "in_progress"]
        )
        .distinct()
        .order_by("roster_account__username")
    )

    active_packers = (
        WorkerProfile.objects
        .select_related("roster_account", "roster_account__teacher")
        .filter(can_pack=True, active=True)
        .order_by("roster_account__username")
    )

    available_delivery_workers = (
        WorkerProfile.objects
        .select_related("roster_account", "roster_account__teacher")
        .filter(
            can_deliver=True,
            active=True,
            roster_account__active=True,
            work_status__in=["available", "waiting"]
        )
        .order_by("roster_account__username")
    )

    active_delivery_workers = (
        WorkerProfile.objects
        .select_related("roster_account", "roster_account__teacher")
        .filter(can_deliver=True, active=True)
        .order_by("roster_account__username")
    )

    active_packing_assignments = (
        PackingAssignment.objects
        .select_related(
            "order",
            "order__roster_account",
            "packer",
            "packer__roster_account",
        )
        .filter(status__in=["assigned", "in_progress"])
        .order_by("assigned_at")
    )

    active_delivery_assignments = (
        DeliveryAssignment.objects
        .select_related(
            "delivery_worker",
            "delivery_worker__roster_account",
            "homeroom_teacher",
        )
        .filter(status__in=["assigned", "in_progress"])
        .order_by("assigned_at")
    )

    homerooms_with_queued_orders = (
        TeacherProfile.objects
        .filter(
            orders__is_archived=False,
            orders__status="queued_delivery"
        )
        .distinct()
        .order_by("grade_level", "hall", "last_name")
    )

    open_delivery_issues = (
        DeliveryIssue.objects
        .select_related(
            "order",
            "order__roster_account",
            "order__teacher",
            "reported_by",
            "reported_by__roster_account",
        )
        .filter(status__in=["open", "admin_reviewed"])
        .order_by("created_at")
    )

    low_inventory_items = (
        StoreItem.objects
        .filter(active=True, inventory_count__lte=5)
        .select_related("category")
        .order_by("inventory_count", "name")
    )

    return render(request, "store/admin_workday_dashboard.html", {
        "active_session": active_session,
        "pending_orders": pending_orders,
        "open_issue_orders": open_issue_orders,
        "order_status_counts": order_status_counts,
        "available_packers": available_packers,
        "active_packers": active_packers,
        "available_delivery_workers": available_delivery_workers,
        "active_delivery_workers": active_delivery_workers,
        "active_packing_assignments": active_packing_assignments,
        "active_delivery_assignments": active_delivery_assignments,
        "homerooms_with_queued_orders": homerooms_with_queued_orders,
        "open_delivery_issues": open_delivery_issues,
        "low_inventory_items": low_inventory_items,
    })


@user_passes_test(can_view_archive_history, login_url="/admin/login/")
def archive_order_dashboard(request):
    if request.method != "POST":
        return redirect("admin_order_dashboard")

    active_orders = (
        Order.objects
        .filter(is_archived=False)
        .select_related("roster_account", "teacher")
        .prefetch_related("items__store_item")
        .order_by("created_at")
    )

    if not active_orders.exists():
        messages.error(request, "There are no active orders to archive.")
        return redirect("admin_order_dashboard")

    now = timezone.now()

    total_orders = active_orders.count()
    pending_count = active_orders.filter(status="pending").count()
    approved_count = active_orders.filter(status="approved").count()
    packed_count = active_orders.filter(status="packed").count()
    delivered_count = active_orders.filter(status="delivered").count()
    canceled_count = active_orders.filter(status="canceled").count()

    total_tickets_spent = active_orders.aggregate(
        total=Sum("total_price")
    )["total"] or 0

    order_summary = []

    for order in active_orders:
        order_summary.append({
            "order_id": order.id,
            "student_username": order.roster_account.username,
            "student_remaining_tickets": order.roster_account.ticket_balance,
            "teacher": order.teacher_last_name_snapshot,
            "grade_level": order.grade_level_snapshot,
            "hall": order.hall_snapshot,
            "status": order.status,
            "status_display": order.get_status_display(),
            "total_tickets_spent": str(order.total_price),
            "created_at": order.created_at.isoformat(),
            "items": [
                {
                    "category_name": (
                        order_item.store_item.category.name
                        if order_item.store_item.category
                        else ""
                    ),
                    "item_name": order_item.store_item.name,
                    "quantity": order_item.quantity,
                    "ticket_cost": str(order_item.item_price_at_time_of_order),
                    "line_total": str(order_item.line_total),
                }
                for order_item in order.items.all()
            ],
            "workday_session": order.workday_session.title if order.workday_session else "",
            "tickets_refunded": order.tickets_refunded,
            "refund_amount": str(order.refund_amount),
            "canceled_reason": order.canceled_reason,
            "packing_assignments": [
                {
                    "packer": assignment.packer.roster_account.username,
                    "status": assignment.status,
                    "packed_photo_url": assignment.packed_photo.url if assignment.packed_photo else "",
                    "completed_at": assignment.completed_at.isoformat() if assignment.completed_at else "",
                    "item_checklist": assignment.item_checklist,
                    "notes": assignment.notes,
                }
                for assignment in order.packing_assignments.all()
            ],
            "delivery_confirmation": {
                "delivery_worker": order.delivery_confirmation.delivery_worker.roster_account.username
                if hasattr(order, "delivery_confirmation") else "",
                "teacher_confirmed": order.delivery_confirmation.teacher_confirmed
                if hasattr(order, "delivery_confirmation") else False,
                "student_confirmed": order.delivery_confirmation.student_confirmed
                if hasattr(order, "delivery_confirmation") else False,
                "receipt_confirmed": order.delivery_confirmation.receipt_confirmed
                if hasattr(order, "delivery_confirmation") else False,
                "delivered_at": order.delivery_confirmation.delivered_at.isoformat()
                if hasattr(order, "delivery_confirmation") else "",
            },
            "delivery_issues": [
                {
                    "issue_type": issue.get_issue_type_display(),
                    "status": issue.get_status_display(),
                    "description": issue.description,
                    "admin_response": issue.admin_response,
                    "reported_by": issue.reported_by.roster_account.username,
                    "created_at": issue.created_at.isoformat(),
                    "resolved_at": issue.resolved_at.isoformat() if issue.resolved_at else "",
                }
                for issue in order.delivery_issues.all()
            ],
        })

    summary_data = {
        "archived_at": now.isoformat(),
        "archived_by": request.user.username,
        "summary": {
            "total_orders": total_orders,
            "total_tickets_spent": str(total_tickets_spent),
            "pending_count": pending_count,
            "approved_count": approved_count,
            "packed_count": packed_count,
            "delivered_count": delivered_count,
            "canceled_count": canceled_count,
        },
        "orders": order_summary,
    }

    archive = OrderArchive.objects.create(
        created_by=request.user,
        title=f"Order Archive - {now.strftime('%B %d, %Y %I:%M %p')}",
        summary_data=summary_data,
        total_orders=total_orders,
        total_tickets_spent=total_tickets_spent,
        pending_count=pending_count,
        approved_count=approved_count,
        packed_count=packed_count,
        delivered_count=delivered_count,
        canceled_count=canceled_count,
    )

    active_orders.update(
        is_archived=True,
        archived_at=now,
        archive_batch=archive
    )

    messages.success(
        request,
        f"Dashboard archived successfully. {total_orders} orders were saved and the dashboard has been reset."
    )

    return redirect("admin_order_dashboard")

@user_passes_test(can_view_archive_history, login_url="/admin/login/")
def archive_history(request):
    archives = OrderArchive.objects.all()

    return render(request, "store/archive_history.html", {
        "archives": archives
    })


@user_passes_test(can_view_archive_history, login_url="/admin/login/")
def archive_detail(request, archive_id):
    archive = get_object_or_404(OrderArchive, id=archive_id)

    orders = archive.summary_data.get("orders", [])
    summary = archive.summary_data.get("summary", {})

    return render(request, "store/archive_detail.html", {
        "archive": archive,
        "orders": orders,
        "summary": summary,
    })


@user_passes_test(can_view_fulfillment_overview, login_url="/admin/login/")
def admin_fulfillment_overview(request):
    active_orders = Order.objects.filter(is_archived=False)

    order_status_counts = {
        "pending": active_orders.filter(status="pending").count(),
        "approved": active_orders.filter(status="approved").count(),
        "queued_packing": active_orders.filter(status="queued_packing").count(),
        "being_packed": active_orders.filter(status="being_packed").count(),
        "packed": active_orders.filter(status="packed").count(),
        "queued_delivery": active_orders.filter(status="queued_delivery").count(),
        "out_for_delivery": active_orders.filter(status="out_for_delivery").count(),
        "delivered": active_orders.filter(status="delivered").count(),
        "canceled": active_orders.filter(status="canceled").count(),
    }

    total_active_orders = active_orders.count()

    total_tickets_spent = active_orders.aggregate(
        total=Sum("total_price")
    )["total"] or 0

    active_packing_assignments = (
        PackingAssignment.objects
        .select_related(
            "order",
            "order__roster_account",
            "packer",
            "packer__roster_account",
        )
        .filter(status__in=["assigned", "in_progress"])
        .order_by("assigned_at")
    )

    active_delivery_assignments = (
        DeliveryAssignment.objects
        .select_related(
            "delivery_worker",
            "delivery_worker__roster_account",
            "homeroom_teacher",
        )
        .filter(status__in=["assigned", "in_progress"])
        .order_by("assigned_at")
    )

    recent_packed_assignments = (
        PackingAssignment.objects
        .select_related(
            "order",
            "order__roster_account",
            "packer",
            "packer__roster_account",
        )
        .filter(status="completed")
        .order_by("-completed_at")[:10]
    )

    recent_delivery_confirmations = (
        DeliveryConfirmation.objects
        .select_related(
            "order",
            "order__roster_account",
            "delivery_worker",
            "delivery_worker__roster_account",
        )
        .order_by("-delivered_at")[:10]
    )

    issue_packing_assignments = (
        PackingAssignment.objects
        .select_related(
            "order",
            "order__roster_account",
            "packer",
            "packer__roster_account",
        )
        .filter(status="issue_reported")
        .order_by("-completed_at")[:10]
    )

    worker_profiles = (
        WorkerProfile.objects
        .select_related("roster_account", "roster_account__teacher")
        .filter(active=True)
        .order_by("roster_account__username")
    )
    open_delivery_issues = (
        DeliveryIssue.objects
        .select_related(
            "order",
            "order__roster_account",
            "reported_by",
            "reported_by__roster_account",
        )
        .filter(status__in=["open", "admin_reviewed"])
        .order_by("created_at")[:10]
    )

    return render(request, "store/admin_fulfillment_overview.html", {
        "order_status_counts": order_status_counts,
        "total_active_orders": total_active_orders,
        "total_tickets_spent": total_tickets_spent,
        "active_packing_assignments": active_packing_assignments,
        "active_delivery_assignments": active_delivery_assignments,
        "recent_packed_assignments": recent_packed_assignments,
        "recent_delivery_confirmations": recent_delivery_confirmations,
        "issue_packing_assignments": issue_packing_assignments,
        "worker_profiles": worker_profiles,
        "open_delivery_issues": open_delivery_issues,
    })

@user_passes_test(can_manage_delivery_issues, login_url="/admin/login/")
def admin_resolve_delivery_issue(request, issue_id):
    issue = get_object_or_404(
        DeliveryIssue.objects.select_related(
            "order",
            "order__roster_account",
            "reported_by",
            "reported_by__roster_account",
        ),
        id=issue_id
    )

    if request.method != "POST":
        return redirect("admin_delivery_issue_dashboard")

    admin_response = request.POST.get("admin_response", "").strip()
    resolution_action = request.POST.get("resolution_action")

    if not admin_response:
        messages.error(request, "Please enter an admin response before resolving the issue.")
        return redirect("admin_delivery_issue_dashboard")

    issue.admin_response = admin_response
    issue.reviewed_at = timezone.now()
    issue.resolved_by = request.user

    order = issue.order

    if resolution_action == "return_to_delivery":
        issue.status = "resolved"
        issue.resolved_at = timezone.now()
        order.status = "out_for_delivery"
        order.save(update_fields=["status"])

        messages.success(
            request,
            f"Issue resolved. Order #{order.id} was returned to Out for Delivery."
        )

    elif resolution_action == "mark_delivered":
        issue.status = "resolved"
        issue.resolved_at = timezone.now()
        order.status = "delivered"
        order.save(update_fields=["status"])

        messages.success(
            request,
            f"Issue resolved. Order #{order.id} was marked Delivered."
        )

    elif resolution_action == "cancel_order":
        issue.status = "canceled"
        issue.resolved_at = timezone.now()
        order.status = "canceled"
        order.save(update_fields=["status"])

        messages.success(
            request,
            f"Issue resolved. Order #{order.id} was canceled."
        )

    else:
        issue.status = "admin_reviewed"
        messages.success(
            request,
            f"Admin response saved for Order #{order.id}."
        )

    issue.save(update_fields=[
        "admin_response",
        "status",
        "reviewed_at",
        "resolved_by",
        "resolved_at",
    ])

    return redirect("admin_delivery_issue_dashboard")

@user_passes_test(can_manage_teacher_admins, login_url="/admin/login/")
def admin_teacher_admins(request):
    search = request.GET.get("search", "").strip()

    teachers = (
        TeacherProfile.objects
        .select_related("user")
        .all()
        .order_by("last_name", "email")
    )

    if search:
        teachers = (
            TeacherProfile.objects
            .select_related("user")
            .filter(last_name__icontains=search)
            |
            TeacherProfile.objects
            .select_related("user")
            .filter(email__icontains=search)
        ).order_by("last_name", "email")

    if request.method == "POST":
        teacher_id = request.POST.get("teacher_id")
        admin_role = request.POST.get("admin_role", "none")

        valid_roles = [
            "none",
            "packaging_overseer",
            "delivery_overseer",
            "manager",
        ]

        if admin_role not in valid_roles:
            messages.error(request, "Invalid admin role selected.")
            return redirect("admin_teacher_admins")

        teacher = get_object_or_404(
            TeacherProfile.objects.select_related("user"),
            id=teacher_id
        )

        if not teacher.user:
            messages.error(
                request,
                f"{teacher.last_name} does not have a connected user account."
            )
            return redirect("admin_teacher_admins")

        if teacher.user.is_superuser:
            messages.error(
                request,
                "Superuser roles cannot be changed from this page."
            )
            return redirect("admin_teacher_admins")

        teacher.admin_role = admin_role
        teacher.save(update_fields=["admin_role"])

        # Staff status allows the user to be recognized as an elevated school user,
        # but custom views are controlled by admin_role permissions.
        teacher.user.is_staff = admin_role != "none"
        teacher.user.save(update_fields=["is_staff"])

        messages.success(
            request,
            f"{teacher.last_name} was updated to: {teacher.get_admin_role_display()}."
        )

        return redirect("admin_teacher_admins")

    return render(request, "store/admin_teacher_admins.html", {
        "teachers": teachers,
        "search": search,
    })