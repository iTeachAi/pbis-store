from django.contrib import admin
from django.db.models import Sum

from .models import (
    TeacherProfile,
    RosterAccount,
    WorkerProfile,
    WorkdaySession,
    PackingAssignment,
    DeliveryAssignment,
    DeliveryConfirmation,
    DeliveryIssue,
    StoreCategory,
    StoreItem,
    Order,
    OrderItem,
    OrderArchive,
)


class RosterAccountInline(admin.TabularInline):
    model = RosterAccount
    extra = 0
    can_delete = False

    readonly_fields = (
        "roster_number",
        "username",
        "initial_password",
        "active",
        "created_at",
    )

    fields = (
        "roster_number",
        "username",
        "initial_password",
        "ticket_balance",
        "active",
        "created_at",
    )


@admin.register(TeacherProfile)
class TeacherProfileAdmin(admin.ModelAdmin):
    list_display = (
        "last_name",
        "email",
        "grade_level",
        "hall",
        "homeroom_name",
        "roster_count",
        "created_at",
    )

    search_fields = (
        "last_name",
        "email",
        "grade_level",
        "hall",
        "homeroom_name",
    )

    list_filter = (
        "grade_level",
        "hall",
    )

    inlines = [RosterAccountInline]


@admin.register(RosterAccount)
class RosterAccountAdmin(admin.ModelAdmin):
    list_display = (
        "username",
        "teacher",
        "roster_number",
        "ticket_balance",
        "active",
        "created_at",
    )

    list_editable = (
        "ticket_balance",
        "active",
    )

    search_fields = (
        "username",
        "teacher__last_name",
        "teacher__email",
    )

    list_filter = (
        "teacher__grade_level",
        "teacher__hall",
        "active",
    )


@admin.register(WorkerProfile)
class WorkerProfileAdmin(admin.ModelAdmin):
    list_display = (
        "roster_account",
        "can_pack",
        "can_deliver",
        "active",
        "work_status",
        "total_orders_packed",
        "total_orders_delivered",
        "last_active_at",
        "created_at",
    )

    list_editable = (
        "can_pack",
        "can_deliver",
        "active",
        "work_status",
    )

    search_fields = (
        "roster_account__username",
        "roster_account__teacher__last_name",
    )

    list_filter = (
        "can_pack",
        "can_deliver",
        "active",
        "roster_account__teacher__grade_level",
        "roster_account__teacher__hall",
    )

@admin.register(PackingAssignment)
class PackingAssignmentAdmin(admin.ModelAdmin):
    list_display = (
        "order",
        "packer",
        "status",
        "assigned_at",
        "started_at",
        "completed_at",
    )

    search_fields = (
        "order__id",
        "packer__roster_account__username",
        "order__roster_account__username",
        "order__teacher_last_name_snapshot",
    )

    list_filter = (
        "status",
        "packer",
        "order__grade_level_snapshot",
        "order__hall_snapshot",
    )

    readonly_fields = (
        "assigned_at",
        "started_at",
        "completed_at",
    )
@admin.register(DeliveryAssignment)
class DeliveryAssignmentAdmin(admin.ModelAdmin):
    list_display = (
        "delivery_worker",
        "homeroom_teacher",
        "grade_level",
        "hall",
        "status",
        "assigned_at",
        "started_at",
        "completed_at",
    )

    search_fields = (
        "delivery_worker__roster_account__username",
        "homeroom_teacher__last_name",
        "grade_level",
        "hall",
    )

    list_filter = (
        "status",
        "grade_level",
        "hall",
    )

    readonly_fields = (
        "assigned_at",
        "started_at",
        "completed_at",
    )


@admin.register(DeliveryConfirmation)
class DeliveryConfirmationAdmin(admin.ModelAdmin):
    list_display = (
        "order",
        "delivery_worker",
        "confirmed_student_username",
        "teacher_confirmed",
        "student_confirmed",
        "receipt_confirmed",
        "delivered_at",
    )

    search_fields = (
        "order__id",
        "order__roster_account__username",
        "delivery_worker__roster_account__username",
        "confirmed_student_username",
    )

    list_filter = (
        "teacher_confirmed",
        "student_confirmed",
        "receipt_confirmed",
        "delivered_at",
    )

    readonly_fields = (
        "delivered_at",
    )

@admin.register(DeliveryIssue)
class DeliveryIssueAdmin(admin.ModelAdmin):
    list_display = (
        "order",
        "issue_type",
        "status",
        "reported_by",
        "resolved_by",
        "created_at",
        "resolved_at",
    )

    search_fields = (
        "order__id",
        "order__roster_account__username",
        "reported_by__roster_account__username",
        "description",
        "admin_response",
    )

    list_filter = (
        "issue_type",
        "status",
        "created_at",
        "resolved_at",
    )

    readonly_fields = (
        "created_at",
        "reviewed_at",
        "resolved_at",
    )

@admin.register(StoreItem)
class StoreItemAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "category",
        "category_ticket_cost",
        "inventory_count",
        "active",
        "created_at",
        "updated_at",
    )

    search_fields = (
        "name",
        "details",
        "category__name",
    )

    list_filter = (
        "category",
        "active",
    )

    fields = (
        "category",
        "name",
        "details",
        "image",
        "inventory_count",
        "active",
    )

    def category_ticket_cost(self, obj):
        return obj.ticket_cost

    category_ticket_cost.short_description = "Ticket Cost"

@admin.register(WorkdaySession)
class WorkdaySessionAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "status",
        "started_by",
        "ended_by",
        "started_at",
        "ended_at",
    )

    search_fields = (
        "title",
        "notes",
    )

    list_filter = (
        "status",
        "started_at",
        "ended_at",
    )

    readonly_fields = (
        "started_at",
        "ended_at",
    )




class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0

    readonly_fields = (
        "item_price_at_time_of_order",
        "line_total",
    )

    fields = (
        "store_item",
        "quantity",
        "item_price_at_time_of_order",
        "line_total",
    )


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "roster_account",
        "teacher_last_name_snapshot",
        "grade_level_snapshot",
        "hall_snapshot",
        "status",
        "total_price",
        "is_archived",
        "synced_to_google_sheet",
        "synced_to_airtable",
        "created_at",
    )

    search_fields = (
        "roster_account__username",
        "teacher__last_name",
        "teacher__email",
    )

    list_filter = (
        "status",
        "grade_level_snapshot",
        "hall_snapshot",
        "teacher_last_name_snapshot",
        "synced_to_google_sheet",
        "synced_to_airtable",
    )

    readonly_fields = (
        "grade_level_snapshot",
        "hall_snapshot",
        "teacher_last_name_snapshot",
        "created_at",
    )

    inlines = [OrderItemInline]

    @admin.register(OrderArchive)
    class OrderArchiveAdmin(admin.ModelAdmin):
        list_display = (
            "title",
            "total_orders",
            "total_tickets_spent",
            "pending_count",
            "approved_count",
            "packed_count",
            "delivered_count",
            "canceled_count",
            "created_by",
            "created_at",
        )

        readonly_fields = (
            "title",
            "summary_data",
            "total_orders",
            "total_tickets_spent",
            "pending_count",
            "approved_count",
            "packed_count",
            "delivered_count",
            "canceled_count",
            "created_by",
            "created_at",
        )


class StoreItemInline(admin.TabularInline):
    model = StoreItem
    extra = 1

    fields = (
        "name",
        "details",
        "image",
        "inventory_count",
        "active",
    )
@admin.register(StoreCategory)
class StoreCategoryAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "ticket_cost",
        "active",
        "sort_order",
        "created_at",
    )

    search_fields = (
        "name",
        "details",
    )

    list_filter = (
        "active",
    )

    inlines = [StoreItemInline]

