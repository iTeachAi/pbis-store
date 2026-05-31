from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import TeacherProfile
from .services import create_missing_roster_accounts


@receiver(post_save, sender=TeacherProfile)
def generate_roster_accounts_after_teacher_save(sender, instance, created, **kwargs):
    """
    After a teacher profile is created or updated,
    create any missing roster accounts.
    """
    create_missing_roster_accounts(instance)