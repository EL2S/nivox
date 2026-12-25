from django.conf import settings
from django.db import models
from django.utils.text import slugify


def unique_slug(instance, source):
    """Create a readable unique slug from a title when none has been entered."""
    base = slugify(source)[:220] or "contenu"
    candidate = base
    suffix = 2
    manager = instance.__class__._default_manager
    matches = manager.filter(slug=candidate)
    if instance.pk:
        matches = matches.exclude(pk=instance.pk)
    while matches.exists():
        candidate = f"{base[:210]}-{suffix}"
        matches = manager.filter(slug=candidate)
        if instance.pk:
            matches = matches.exclude(pk=instance.pk)
        suffix += 1
    return candidate


class SiteSettings(models.Model):
    """The single source of truth for public NIVOX contact details."""
    phone_primary = models.CharField("Téléphone principal", max_length=32, blank=True)
    phone_secondary = models.CharField("Téléphone secondaire", max_length=32, blank=True)
    whatsapp_phone = models.CharField("WhatsApp professionnel", max_length=32, blank=True)
    email_general = models.EmailField("E-mail général", max_length=254, blank=True)
    email_commercial = models.EmailField("E-mail commercial", max_length=254, blank=True)
    email_support = models.EmailField("E-mail assistance", max_length=254, blank=True)
    updated_at = models.DateTimeField("Modifié le", auto_now=True)

    class Meta:
        verbose_name = "paramètres de contact"
        verbose_name_plural = "paramètres de contact"
        permissions = [
            ("manage_site_settings", "Peut gérer les paramètres et coordonnées du site"),
            ("view_panel_dashboard", "Peut accéder au tableau de bord NIVOX"),
        ]

    def save(self, *args, **kwargs):
        # The fixed primary key enforces the singleton convention at the model boundary.
        self.pk = 1
        super().save(*args, **kwargs)

    def __str__(self):
        return "Coordonnées NIVOX"

    @property
    def whatsapp_url(self):
        import re
        digits = re.sub(r"\D", "", self.whatsapp_phone or "")
        return f"https://wa.me/{digits}" if digits else ""

    @classmethod
    def get_solo(cls):
        settings_obj, _ = cls.objects.get_or_create(pk=1)
        return settings_obj


class ActivityLog(models.Model):
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="nivox_activity_logs", verbose_name="Utilisateur",
    )
    action = models.CharField("Action", max_length=80, db_index=True)
    object_type = models.CharField("Type d’élément", max_length=100, blank=True)
    object_id = models.CharField("Identifiant de l’élément", max_length=64, blank=True)
    description = models.CharField("Détail", max_length=255)
    created_at = models.DateTimeField("Date et heure", auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "activité du panel"
        verbose_name_plural = "historique des activités"

    def __str__(self):
        return f"{self.description} — {self.created_at:%Y-%m-%d %H:%M}"


class MediaDeletionRetry(models.Model):
    """Durable retry record for a file that storage could not delete after commit."""

    storage_key = models.CharField(max_length=64)
    storage_alias = models.CharField(max_length=100)
    file_name = models.CharField(max_length=512)
    attempts = models.PositiveIntegerField(default=1)
    last_error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("storage_key", "file_name"), name="uniq_media_cleanup_target"),
        ]
        ordering = ["created_at", "pk"]
        verbose_name = "suppression de média à reprendre"
        verbose_name_plural = "suppressions de médias à reprendre"

    def __str__(self):
        return f"Média à supprimer : {self.file_name}"
