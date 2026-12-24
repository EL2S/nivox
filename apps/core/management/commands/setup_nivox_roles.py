from django.core.management.base import BaseCommand

from apps.core.permissions import ensure_default_roles


class Command(BaseCommand):
    help = "Crée ou met à jour les groupes de rôles NIVOX et leurs permissions."

    def handle(self, *args, **options):
        ensure_default_roles()
        self.stdout.write(self.style.SUCCESS("Les rôles NIVOX sont prêts."))
