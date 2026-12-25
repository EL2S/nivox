import uuid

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
