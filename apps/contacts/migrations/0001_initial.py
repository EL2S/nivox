from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="ContactMessage",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("name", models.CharField(max_length=120, verbose_name="nom")),
                (
                    "email",
                    models.EmailField(max_length=254, verbose_name="adresse e-mail"),
                ),
                (
                    "organization",
                    models.CharField(
                        blank=True, max_length=160, verbose_name="organisation"
                    ),
                ),
                (
                    "phone",
                    models.CharField(blank=True, max_length=32, verbose_name="téléphone"),
                ),
                (
                    "subject",
                    models.CharField(
                        choices=[
                            ("website", "Site web ou application"),
                            ("communication", "Communication ou design"),
                            ("infrastructure", "Infrastructure ou sécurité"),
                            ("data", "IA, données ou formation"),
                            ("other", "Autre demande"),
                        ],
                        max_length=24,
                        verbose_name="objet",
                    ),
                ),
                ("message", models.TextField(max_length=5000, verbose_name="message")),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("new", "Nouveau"),
                            ("in_progress", "En cours"),
                            ("answered", "Répondu"),
                        ],
                        default="new",
                        max_length=16,
                        verbose_name="statut",
                    ),
                ),
                ("created_at", models.DateTimeField(db_index=True, auto_now_add=True, verbose_name="reçu le")),
            ],
            options={
                "verbose_name": "message de contact",
                "verbose_name_plural": "messages de contact",
                "ordering": ["-created_at"],
            },
        ),
    ]
