from django.contrib.auth.models import Group
from django.db.models.signals import post_migrate
from django.dispatch import receiver

from .decorators import ADMIN_GROUP_NAME, OPERATOR_GROUP_NAME


@receiver(post_migrate)
def ensure_role_groups(sender, **kwargs):
    Group.objects.get_or_create(name=ADMIN_GROUP_NAME)
    Group.objects.get_or_create(name=OPERATOR_GROUP_NAME)
