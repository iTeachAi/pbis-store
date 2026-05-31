from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import views
from .forms import TeacherPasswordResetForm


urlpatterns = [

    # Home Route
    path("", views.home, name="home"),

    # Teacher Routes
    path("teacher/register/", views.teacher_register, name="teacher_register"),
    path("teacher/login/", views.teacher_login, name="teacher_login"),
    path("teacher/dashboard/", views.teacher_dashboard, name="teacher_dashboard"),
    path("teacher/roster/", views.teacher_roster_sheet, name="teacher_roster_sheet"),
    path("teacher/tickets/", views.teacher_ticket_manager, name="teacher_ticket_manager"),
    path("teacher/add-student/", views.teacher_add_student, name="teacher_add_student"),
    path("teacher/delete-student/<int:account_id>/", views.teacher_delete_student, name="teacher_delete_student"),
    
    # Student Routes
    path("student/login/", views.student_login, name="student_login"),
    path("student/store/", views.student_store, name="student_store"),
    path("student/order-success/<int:order_id>/", views.order_success, name="order_success"),

    # Dashboard Routes
    path("dashboard/orders/", views.admin_order_dashboard, name="admin_order_dashboard"),
    path("dashboard/orders/archive/", views.archive_order_dashboard, name="archive_order_dashboard"),
    path("dashboard/archives/", views.archive_history, name="archive_history"),
    path("dashboard/archives/<int:archive_id>/", views.archive_detail, name="archive_detail"),
    path(
        "dashboard/teacher-admins/",
        views.admin_teacher_admins,
        name="admin_teacher_admins"
    ),
    # ----------------- Workflows ---------------------
    path("workflow/admin/workers/", views.admin_worker_dashboard, name="admin_worker_dashboard"),
    path("workflow/admin/packing/", views.admin_packing_dashboard, name="admin_packing_dashboard"),
    path("workflow/admin/delivery/", views.admin_delivery_dashboard, name="admin_delivery_dashboard"),
    path(
        "workflow/admin/fulfillment/",
        views.admin_fulfillment_overview,
        name="admin_fulfillment_overview"
    ),
    path(
        "workflow/admin/delivery-issues/",
        views.admin_delivery_issue_dashboard,
        name="admin_delivery_issue_dashboard"
    ),

    path(
        "workflow/admin/delivery-issues/<int:issue_id>/resolve/",
        views.admin_resolve_delivery_issue,
        name="admin_resolve_delivery_issue"
    ),
    path(
        "workflow/admin/workday/",
        views.admin_workday_dashboard,
        name="admin_workday_dashboard"
    ),

# ------------ Workers ----------------------

    path("worker/dashboard/", views.worker_dashboard, name="worker_dashboard"),
    path("worker/packing/", views.packer_dashboard, name="packer_dashboard"),
    path(
        "worker/packing/<int:assignment_id>/",
        views.packer_order_detail,
        name="packer_order_detail"
    ),
    path("worker/delivery/", views.delivery_dashboard, name="delivery_dashboard"),
    path(
        "worker/delivery/<int:assignment_id>/start/",
        views.delivery_start_assignment,
        name="delivery_start_assignment"
    ),
    path(
        "worker/delivery/<int:assignment_id>/order/<int:order_id>/confirm/",
        views.delivery_confirm_order,
        name="delivery_confirm_order"
    ),
    path(
        "worker/delivery/<int:assignment_id>/order/<int:order_id>/issue/",
        views.delivery_report_issue,
        name="delivery_report_issue"
    ),

    # Logout Route
    path("logout/", views.user_logout, name="logout"),
    
    
    # Password Reset Routes
    path(
        "teacher/password-reset/",
        auth_views.PasswordResetView.as_view(
            template_name="store/teacher_password_reset_form.html",
            email_template_name="store/teacher_password_reset_email.html",
            subject_template_name="store/teacher_password_reset_subject.txt",
            form_class=TeacherPasswordResetForm,
            success_url=reverse_lazy("teacher_password_reset_done"),
        ),
        name="teacher_password_reset",
    ),

    path(
        "teacher/password-reset/done/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="store/teacher_password_reset_done.html",
        ),
        name="teacher_password_reset_done",
    ),

    path(
        "teacher/password-reset-confirm/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="store/teacher_password_reset_confirm.html",
            success_url=reverse_lazy("teacher_password_reset_complete"),
        ),
        name="teacher_password_reset_confirm",
    ),

    path(
        "teacher/password-reset-complete/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="store/teacher_password_reset_complete.html",
        ),
        name="teacher_password_reset_complete",
    ),

]