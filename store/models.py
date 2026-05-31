from django.contrib.auth.models import User
from django.db import models
import uuid

GRADE_LEVEL_CHOICES = [
    ("6th", "6th Grade"),
    ("7th", "7th Grade"),
    ("8th", "8th Grade"),
]

HALL_CHOICES = [
    ("Green", "Green"),
    ("Orange", "Orange"),
]

TEACHER_ADMIN_ROLE_CHOICES = [
    ("none", "Teacher Only"),
    ("packaging_overseer", "Packaging Overseer"),
    ("delivery_overseer", "Delivery Overseer"),
    ("manager", "Manager"),
]

class TeacherProfile(models.Model):
    
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="teacher_profile",
        null=True,
        blank=True
    )
    

    access_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)

    last_name = models.CharField(max_length=100)
    email = models.EmailField(unique=True)

    grade_level = models.CharField(
        max_length=50,
        choices=GRADE_LEVEL_CHOICES
    )

    hall = models.CharField(
        max_length=100,
        choices=HALL_CHOICES
    )
    admin_role = models.CharField(
        max_length=40,
        choices=TEACHER_ADMIN_ROLE_CHOICES,
        default="none"
    )
    homeroom_name = models.CharField(max_length=100, blank=True)

    roster_count = models.PositiveIntegerField(
        help_text="Number of students on the teacher's homeroom roster."
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.last_name} - {self.grade_level} - {self.hall}"


class RosterAccount(models.Model):
    teacher = models.ForeignKey(
        TeacherProfile,
        on_delete=models.CASCADE,
        related_name="roster_accounts"
    )

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="roster_account"
    )

    roster_number = models.PositiveIntegerField()
    username = models.CharField(max_length=150, unique=True)

    initial_password = models.CharField(max_length=100)

    ticket_balance = models.PositiveIntegerField(default=0)

    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("teacher", "roster_number")
        ordering = ["teacher__last_name", "roster_number"]

    def __str__(self):
        return f"{self.username} - {self.ticket_balance} tickets"


class WorkerProfile(models.Model):
    WORK_STATUS_CHOICES = [
        ("available", "Available"),
        ("assigned", "Assigned"),
        ("working", "Working"),
        ("waiting", "Waiting"),
        ("issue_reported", "Issue Reported"),
        ("off_duty", "Off Duty"),
    ]

    roster_account = models.OneToOneField(
        RosterAccount,
        on_delete=models.CASCADE,
        related_name="worker_profile"
    )

    can_pack = models.BooleanField(default=False)
    can_deliver = models.BooleanField(default=False)
    active = models.BooleanField(default=True)

    work_status = models.CharField(
        max_length=30,
        choices=WORK_STATUS_CHOICES,
        default="available"
    )

    total_orders_packed = models.PositiveIntegerField(default=0)
    total_orders_delivered = models.PositiveIntegerField(default=0)

    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_active_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["roster_account__username"]

    def __str__(self):
        roles = []

        if self.can_pack:
            roles.append("Packer")

        if self.can_deliver:
            roles.append("Delivery")

        if not roles:
            roles.append("No Role")

        return f"{self.roster_account.username} - {', '.join(roles)}"
    

class PackingAssignment(models.Model):
    STATUS_CHOICES = [
        ("assigned", "Assigned"),
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
        ("issue_reported", "Issue Reported"),
        ("skipped", "Skipped"),
    ]

    order = models.ForeignKey(
        "Order",
        on_delete=models.CASCADE,
        related_name="packing_assignments"
    )

    packer = models.ForeignKey(
        WorkerProfile,
        on_delete=models.PROTECT,
        related_name="packing_assignments"
    )

    workday_session = models.ForeignKey(
        "WorkdaySession",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="packing_assignments"
    )
    

    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default="assigned"
    )

    packed_photo = models.ImageField(
        upload_to="packed_orders/",
        blank=True,
        null=True
    )



    notes = models.TextField(blank=True)

    assigned_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    item_checklist = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-assigned_at"]

    def __str__(self):
        return f"Order #{self.order.id} assigned to {self.packer.roster_account.username}"

class DeliveryAssignment(models.Model):
    STATUS_CHOICES = [
        ("assigned", "Assigned"),
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
        ("issue_reported", "Issue Reported"),
    ]

    delivery_worker = models.ForeignKey(
        WorkerProfile,
        on_delete=models.PROTECT,
        related_name="delivery_assignments"
    )

    grade_level = models.CharField(
        max_length=50,
        choices=GRADE_LEVEL_CHOICES
    )

    hall = models.CharField(
        max_length=100,
        choices=HALL_CHOICES
    )

    homeroom_teacher = models.ForeignKey(
        TeacherProfile,
        on_delete=models.PROTECT,
        related_name="delivery_assignments"
    )

    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default="assigned"
    )

    workday_session = models.ForeignKey(
        "WorkdaySession",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="delivery_assignments"
    )


    notes = models.TextField(blank=True)

    assigned_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-assigned_at"]

    def __str__(self):
        return (
            f"{self.delivery_worker.roster_account.username} → "
            f"{self.homeroom_teacher.last_name} Homeroom"
        )


class DeliveryConfirmation(models.Model):
    assignment = models.ForeignKey(
        DeliveryAssignment,
        on_delete=models.CASCADE,
        related_name="confirmations"
    )

    order = models.OneToOneField(
        "Order",
        on_delete=models.CASCADE,
        related_name="delivery_confirmation"
    )

    delivery_worker = models.ForeignKey(
        WorkerProfile,
        on_delete=models.PROTECT,
        related_name="delivery_confirmations"
    )

    confirmed_student_username = models.CharField(max_length=150)

    teacher_confirmed = models.BooleanField(default=False)
    student_confirmed = models.BooleanField(default=False)
    receipt_confirmed = models.BooleanField(default=False)

    notes = models.TextField(blank=True)

    delivered_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-delivered_at"]

    def __str__(self):
        return f"Delivered Order #{self.order.id} by {self.delivery_worker.roster_account.username}"


class DeliveryIssue(models.Model):
    ISSUE_TYPE_CHOICES = [
        ("missing_item", "Missing Item"),
        ("wrong_item", "Wrong Item"),
        ("teacher_unavailable", "Teacher Unavailable"),
        ("student_unavailable", "Student Unavailable"),
        ("student_dispute", "Student Says Order Is Incorrect"),
        ("damaged_item", "Damaged Item"),
        ("other", "Other"),
    ]

    STATUS_CHOICES = [
        ("open", "Open"),
        ("admin_reviewed", "Admin Reviewed"),
        ("resolved", "Resolved"),
        ("canceled", "Canceled"),
    ]

    assignment = models.ForeignKey(
        DeliveryAssignment,
        on_delete=models.CASCADE,
        related_name="delivery_issues"
    )

    order = models.ForeignKey(
        "Order",
        on_delete=models.CASCADE,
        related_name="delivery_issues"
    )

    reported_by = models.ForeignKey(
        WorkerProfile,
        on_delete=models.PROTECT,
        related_name="reported_delivery_issues"
    )

    workday_session = models.ForeignKey(
        "WorkdaySession",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="delivery_issues"
    )

    issue_type = models.CharField(
        max_length=50,
        choices=ISSUE_TYPE_CHOICES
    )

    description = models.TextField(
        help_text="Describe what happened during delivery."
    )

    admin_response = models.TextField(
        blank=True,
        help_text="Admin instructions for resolving the issue."
    )

    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default="open"
    )

    resolved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_delivery_issues"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_issue_type_display()} - Order #{self.order.id}"
    
class StoreCategory(models.Model):
    name = models.CharField(max_length=150)
    details = models.TextField(blank=True)
    image = models.ImageField(upload_to="store_categories/", blank=True, null=True)

    ticket_cost = models.PositiveIntegerField(default=1)

    active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name_plural = "Store Categories"

    def __str__(self):
        return f"{self.name} - {self.ticket_cost} tickets"

class StoreItem(models.Model):
    category = models.ForeignKey(
        StoreCategory,
        on_delete=models.PROTECT,
        related_name="items",
        null=True,
        blank=True
    )

    name = models.CharField(
        max_length=150,
        help_text="Example: Takis, Doritos, Snickers, Gatorade"
    )

    details = models.TextField(blank=True)
    image = models.ImageField(upload_to="store_items/", blank=True, null=True)

    # Legacy field. We are keeping this for now so older migrations do not break.
    # The app will use category.ticket_cost going forward.
    price = models.DecimalField(max_digits=8, decimal_places=2, default=0)

    inventory_count = models.PositiveIntegerField(default=0)
    active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def ticket_cost(self):
        if self.category:
            return self.category.ticket_cost
        return int(self.price)

    def __str__(self):
        if self.category:
            return f"{self.category.name} - {self.name}"
        return self.name

class OrderArchive(models.Model):
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="order_archives"
    )

    title = models.CharField(max_length=150)
    summary_data = models.JSONField(default=dict)

    total_orders = models.PositiveIntegerField(default=0)
    total_tickets_spent = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    pending_count = models.PositiveIntegerField(default=0)
    approved_count = models.PositiveIntegerField(default=0)
    packed_count = models.PositiveIntegerField(default=0)
    delivered_count = models.PositiveIntegerField(default=0)
    canceled_count = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

class WorkdaySession(models.Model):
    STATUS_CHOICES = [
        ("active", "Active"),
        ("completed", "Completed"),
        ("archived", "Archived"),
    ]

    title = models.CharField(max_length=150)

    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default="active"
    )

    started_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="started_workday_sessions"
    )

    ended_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ended_workday_sessions"
    )

    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)

    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-started_at"]

    def __str__(self):
        return self.title
    

class Order(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("approved", "Approved"),
        ("queued_packing", "Queued for Packing"),
        ("being_packed", "Being Packed"),
        ("packed", "Packed"),
        ("queued_delivery", "Queued for Delivery"),
        ("out_for_delivery", "Out for Delivery"),
        ("delivered", "Delivered"),
        ("issue_reported", "Issue Reported"),
        ("canceled", "Canceled"),
    ]

    roster_account = models.ForeignKey(
        RosterAccount,
        on_delete=models.PROTECT,
        related_name="orders"
    )

    teacher = models.ForeignKey(
        TeacherProfile,
        on_delete=models.PROTECT,
        related_name="orders"
    )

    workday_session = models.ForeignKey(
        "WorkdaySession",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="orders"
    )

    grade_level_snapshot = models.CharField(max_length=50)
    hall_snapshot = models.CharField(max_length=100)
    teacher_last_name_snapshot = models.CharField(max_length=100)

    tickets_refunded = models.BooleanField(default=False)
    refund_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    canceled_reason = models.TextField(blank=True)

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="pending"
    )

    total_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    synced_to_google_sheet = models.BooleanField(default=False)
    synced_to_airtable = models.BooleanField(default=False)

    is_archived = models.BooleanField(default=False)
    archived_at = models.DateTimeField(null=True, blank=True)

    archive_batch = models.ForeignKey(
        "OrderArchive",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="archived_orders"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if self.roster_account and self.teacher:
            self.grade_level_snapshot = self.teacher.grade_level
            self.hall_snapshot = self.teacher.hall
            self.teacher_last_name_snapshot = self.teacher.last_name

        super().save(*args, **kwargs)

    def __str__(self):
        return f"Order #{self.id} - {self.roster_account.username}"


class OrderItem(models.Model):
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="items"
    )

    store_item = models.ForeignKey(
        StoreItem,
        on_delete=models.PROTECT,
        related_name="order_items"
    )

    quantity = models.PositiveIntegerField(default=1)
    item_price_at_time_of_order = models.DecimalField(max_digits=8, decimal_places=2)

    def save(self, *args, **kwargs):
        if self.store_item:
            self.item_price_at_time_of_order = self.store_item.ticket_cost

        super().save(*args, **kwargs)
    @property
    def line_total(self):
        return self.quantity * self.item_price_at_time_of_order

    def __str__(self):
        return f"{self.quantity} x {self.store_item.name}"
    
