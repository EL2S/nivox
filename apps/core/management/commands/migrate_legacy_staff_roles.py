from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.core.permissions import EDITOR


class Command(BaseCommand):
    help = "Attribue une seule fois le rôle éditorial aux anciens comptes staff sans rôle NIVOX."

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()
        editor_group = Group.objects.get(name=EDITOR)
        legacy_staff = User.objects.select_for_update().filter(
            is_active=True, is_staff=True, is_superuser=False, groups__isnull=True,
        ).distinct()
        count = 0
        for user in legacy_staff.iterator():
            user.groups.add(editor_group)
            count += 1
        self.stdout.write(self.style.SUCCESS(f"{count} ancien(s) compte(s) staff associé(s) au rôle éditorial."))
