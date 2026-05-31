from .permissions import (
    can_manage_delivery_issues,
    can_manage_teacher_admins,
    can_manage_workers,
    can_view_archive_history,
    can_view_delivery_dashboard,
    can_view_django_admin,
    can_view_fulfillment_overview,
    can_view_order_dashboard,
    can_view_packing_dashboard,
    can_view_workday_dashboard,
    has_any_admin_access,
)


def admin_permissions(request):
    user = request.user

    return {
        "show_admin_navigation": has_any_admin_access(user),
        "can_view_order_dashboard": can_view_order_dashboard(user),
        "can_view_fulfillment_overview": can_view_fulfillment_overview(user),
        "can_view_packing_dashboard": can_view_packing_dashboard(user),
        "can_view_delivery_dashboard": can_view_delivery_dashboard(user),
        "can_view_workday_dashboard": can_view_workday_dashboard(user),
        "can_manage_workers": can_manage_workers(user),
        "can_manage_delivery_issues": can_manage_delivery_issues(user),
        "can_view_archive_history": can_view_archive_history(user),
        "can_manage_teacher_admins": can_manage_teacher_admins(user),
        "can_view_django_admin": can_view_django_admin(user),
    }