from getpass import getpass

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.validators import validate_email
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction

from apps.core.permissions import SUPER_ADMIN, ensure_default_roles


class Command(BaseCommand):
    help = "Crée le premier Super Administrateur NIVOX avec un mot de passe saisi de manière sécurisée."

    def add_arguments(self, parser):
        parser.add_argument("username")
        parser.add_argument("email")
        parser.add_argument("--first-name", default="")
        parser.add_argument("--last-name", default="")

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()
        if User.objects.filter(is_active=True, is_superuser=True).exists():
            raise CommandError("Un Super Administrateur actif existe déjà.")
        username = options["username"].strip()
        email = options["email"].strip()
        try:
            validate_email(email)
        except ValidationError as exc:
            raise CommandError("Adresse e-mail invalide.") from exc
        if User.objects.filter(username=username).exists():
            raise CommandError("Ce nom d’utilisateur existe déjà.")
        user = User(
            username=username,
            email=email,
            first_name=options["first_name"].strip(),
            last_name=options["last_name"].strip(),
            is_active=True,
            is_staff=True,
            is_superuser=True,
        )
        password = getpass("Mot de passe initial: ")
        confirmation = getpass("Confirmer le mot de passe: ")
        if password != confirmation:
            raise CommandError("Les mots de passe ne correspondent pas.")
        try:
            validate_password(password, user)
        except ValidationError as exc:
            raise CommandError(" ".join(exc.messages)) from exc
        user.set_password(password)
        user.save()
        ensure_default_roles()
        user.groups.add(Group.objects.get(name=SUPER_ADMIN))
        self.stdout.write(self.style.SUCCESS(f"Super Administrateur {username} créé."))
