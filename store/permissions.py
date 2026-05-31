def get_teacher_admin_role(user):
    if not user.is_authenticated:
        return "none"

    if user.is_superuser:
        return "superuser"

    if hasattr(user, "teacher_profile"):
        return user.teacher_profile.admin_role

    return "none"


def is_superuser_user(user):
    return user.is_authenticated and user.is_superuser


def is_manager_or_superuser(user):
    role = get_teacher_admin_role(user)
    return role in ["superuser", "manager"]


def can_view_order_dashboard(user):
    role = get_teacher_admin_role(user)
    return role in [
        "superuser",
        "manager",
        "packaging_overseer",
        "delivery_overseer",
    ]


def can_view_fulfillment_overview(user):
    role = get_teacher_admin_role(user)
    return role in [
        "superuser",
        "manager",
        "packaging_overseer",
        "delivery_overseer",
    ]


def can_view_packing_dashboard(user):
    role = get_teacher_admin_role(user)
    return role in [
        "superuser",
        "manager",
        "packaging_overseer",
    ]


def can_view_delivery_dashboard(user):
    role = get_teacher_admin_role(user)
    return role in [
        "superuser",
        "manager",
        "delivery_overseer",
    ]


def can_view_workday_dashboard(user):
    role = get_teacher_admin_role(user)
    return role in [
        "superuser",
        "manager",
    ]


def can_manage_workers(user):
    role = get_teacher_admin_role(user)
    return role in [
        "superuser",
        "manager",
    ]


def can_manage_delivery_issues(user):
    role = get_teacher_admin_role(user)
    return role in [
        "superuser",
        "manager",
    ]


def can_view_archive_history(user):
    role = get_teacher_admin_role(user)
    return role in [
        "superuser",
        "manager",
    ]


def can_manage_teacher_admins(user):
    return is_superuser_user(user)


def can_view_django_admin(user):
    return user.is_authenticated and user.is_superuser


def has_any_admin_access(user):
    role = get_teacher_admin_role(user)
    return role in [
        "superuser",
        "manager",
        "packaging_overseer",
        "delivery_overseer",
    ]