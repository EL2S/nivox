from django.db import models


class ContactMessage(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "Nouveau"
        IN_PROGRESS = "in_progress", "En cours"
        ANSWERED = "answered", "Répondu"

    class Subject(models.TextChoices):
        WEBSITE = "website", "Site web ou application"
        COMMUNICATION = "communication", "Communication ou design"
        INFRASTRUCTURE = "infrastructure", "Infrastructure ou sécurité"
        DATA = "data", "IA, données ou formation"
        OTHER = "other", "Autre demande"

    name = models.CharField("nom", max_length=120)
    email = models.EmailField("adresse e-mail", max_length=254)
    organization = models.CharField("organisation", max_length=160, blank=True)
    phone = models.CharField("téléphone", max_length=32, blank=True)
    subject = models.CharField("objet", max_length=24, choices=Subject.choices)
    message = models.TextField("message", max_length=5000)
    status = models.CharField(
        "statut", max_length=16, choices=Status.choices, default=Status.NEW
    )
    created_at = models.DateTimeField("reçu le", auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "message de contact"
        verbose_name_plural = "messages de contact"
        permissions = [
            ("manage_contact_messages", "Peut consulter et traiter les demandes de contact"),
        ]

    def __str__(self):
        return f"{self.name} — {self.get_subject_display()} ({self.created_at:%Y-%m-%d})"
