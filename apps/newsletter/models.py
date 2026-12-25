import uuid

from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.utils import timezone


class NewsletterSubscriber(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Confirmation en attente"
        ACTIVE = "active", "Abonné"
        UNSUBSCRIBED = "unsubscribed", "Désabonné"

    email = models.EmailField("adresse e-mail", max_length=254, unique=True)
    status = models.CharField(
        "statut", max_length=16, choices=Status.choices, default=Status.ACTIVE,
        db_index=True,
    )
    date_subscribed = models.DateTimeField("inscrit le", null=True, blank=True)
    date_unsubscribed = models.DateTimeField("désabonné le", null=True, blank=True)
    token = models.UUIDField("jeton sécurisé", default=uuid.uuid4, unique=True, editable=False)
    created_at = models.DateTimeField("créé le", auto_now_add=True)
    updated_at = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        permissions = [
            ("manage_newsletter", "Peut gérer les abonnés à la newsletter"),
        ]
        verbose_name = "abonné à la newsletter"
        verbose_name_plural = "abonnés à la newsletter"

    def save(self, *args, **kwargs):
        self.email = (self.email or "").strip().lower()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.email

    def activate(self):
        now = timezone.now()
        self.status = self.Status.ACTIVE
        self.date_subscribed = now
        self.date_unsubscribed = None
        self.save(update_fields=("status", "date_subscribed", "date_unsubscribed", "updated_at"))

    def unsubscribe(self):
        if self.status == self.Status.ACTIVE:
            self.status = self.Status.UNSUBSCRIBED
            self.date_unsubscribed = timezone.now()
            self.save(update_fields=("status", "date_unsubscribed", "updated_at"))


class EditorialCampaign(models.Model):
    class Status(models.TextChoices):
        QUEUED = "queued", "En attente"
        SENDING = "sending", "En cours"
        SENT = "sent", "Envoyée"
        PARTIAL = "partial", "Partiellement envoyée"
        FAILED = "failed", "Échec"
        EMPTY = "empty", "Aucun destinataire actif"
        CANCELLED = "cancelled", "Annulée avant envoi"

    content_type = models.ForeignKey(ContentType, on_delete=models.PROTECT, related_name="newsletter_campaigns")
    object_id = models.PositiveBigIntegerField()
    content_kind = models.CharField("type de contenu", max_length=32)
    content_title = models.CharField("titre publié", max_length=180)
    summary = models.TextField("résumé envoyé", blank=True)
    public_url = models.URLField("adresse publique", max_length=1000)
    cover_url = models.URLField("image de couverture", max_length=1000, blank=True)
    available_at = models.DateTimeField("publication effective")
    status = models.CharField("statut", max_length=12, choices=Status.choices, default=Status.QUEUED, db_index=True)
    audience_ready = models.BooleanField(default=False)
    recipient_count = models.PositiveIntegerField("destinataires", default=0)
    sent_count = models.PositiveIntegerField("envoyés", default=0)
    failed_count = models.PositiveIntegerField("échecs", default=0)
    skipped_count = models.PositiveIntegerField("ignorés", default=0)
    last_error = models.TextField("dernière erreur", blank=True)
    created_at = models.DateTimeField("créée le", auto_now_add=True, db_index=True)
    started_at = models.DateTimeField("démarrée le", null=True, blank=True)
    finished_at = models.DateTimeField("terminée le", null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        constraints = [
            models.UniqueConstraint(fields=("content_type", "object_id"), name="uniq_editorial_content_campaign"),
        ]
        indexes = [models.Index(fields=("status", "available_at"), name="campaign_status_due_idx")]
        verbose_name = "notification éditoriale"
        verbose_name_plural = "notifications éditoriales"

    def __str__(self):
        return f"{self.content_kind} — {self.content_title}"


class NewsletterDelivery(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "À envoyer"
        SENDING = "sending", "En cours"
        SENT = "sent", "Envoyé"
        FAILED = "failed", "Échec"
        SKIPPED = "skipped", "Ignoré"

    campaign = models.ForeignKey(EditorialCampaign, on_delete=models.CASCADE, related_name="deliveries")
    subscriber = models.ForeignKey(
        NewsletterSubscriber, null=True, blank=True, on_delete=models.SET_NULL, related_name="editorial_deliveries"
    )
    recipient_email = models.EmailField("adresse destinataire", max_length=254)
    status = models.CharField("statut", max_length=12, choices=Status.choices, default=Status.PENDING, db_index=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    last_error = models.TextField(blank=True)
    attempted_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["pk"]
        constraints = [
            models.UniqueConstraint(fields=("campaign", "recipient_email"), name="uniq_campaign_recipient"),
        ]
        indexes = [models.Index(fields=("campaign", "status", "id"), name="delivery_campaign_status_idx")]
        verbose_name = "envoi de notification éditoriale"
        verbose_name_plural = "envois de notifications éditoriales"

    def __str__(self):
        return f"{self.campaign_id} — {self.recipient_email} ({self.get_status_display()})"
