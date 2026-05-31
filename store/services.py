import secrets
import string

from django.contrib.auth.models import Group, User

from .models import RosterAccount


def clean_last_name_for_username(last_name):
    return "".join(char for char in last_name.lower() if char.isalnum())


def generate_random_password(length=10):
    characters = string.ascii_letters + string.digits + "!@#$%&"
    return "".join(secrets.choice(characters) for _ in range(length))


def get_next_roster_number(teacher):
    last_account = (
        RosterAccount.objects
        .filter(teacher=teacher)
        .order_by("-roster_number")
        .first()
    )

    if not last_account:
        return 1

    return last_account.roster_number + 1


def generate_unique_student_username(teacher, roster_number):
    base_username = clean_last_name_for_username(teacher.last_name)

    username = f"{base_username}{roster_number:02d}"

    if not User.objects.filter(username=username).exists():
        return username

    # Backup username pattern if two teachers have the same last name.
    return f"{base_username}{teacher.id}{roster_number:02d}"


def create_single_roster_account(teacher, roster_number=None):
    student_group, _ = Group.objects.get_or_create(name="Students")

    if roster_number is None:
        roster_number = get_next_roster_number(teacher)

    already_exists = RosterAccount.objects.filter(
        teacher=teacher,
        roster_number=roster_number
    ).exists()

    if already_exists:
        raise ValueError(f"Roster number {roster_number} already exists.")

    username = generate_unique_student_username(teacher, roster_number)
    raw_password = generate_random_password()

    user = User.objects.create_user(
        username=username,
        password=raw_password
    )

    user.groups.add(student_group)

    roster_account = RosterAccount.objects.create(
        teacher=teacher,
        user=user,
        roster_number=roster_number,
        username=username,
        initial_password=raw_password,
        ticket_balance=0,
        active=True
    )

    return roster_account


def create_missing_roster_accounts(teacher):
    for roster_number in range(1, teacher.roster_count + 1):
        already_exists = RosterAccount.objects.filter(
            teacher=teacher,
            roster_number=roster_number
        ).exists()

        if already_exists:
            continue

        create_single_roster_account(
            teacher=teacher,
            roster_number=roster_number
        )