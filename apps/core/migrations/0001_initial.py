from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(
            name="SiteSettings",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("phone_primary", models.CharField(blank=True, max_length=32, verbose_name="Téléphone principal")),
                ("phone_secondary", models.CharField(blank=True, max_length=32, verbose_name="Téléphone secondaire")),
                ("whatsapp_phone", models.CharField(blank=True, max_length=32, verbose_name="WhatsApp professionnel")),
                ("email_general", models.EmailField(blank=True, max_length=254, verbose_name="E-mail général")),
                ("email_commercial", models.EmailField(blank=True, max_length=254, verbose_name="E-mail commercial")),
                ("email_support", models.EmailField(blank=True, max_length=254, verbose_name="E-mail assistance")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Modifié le")),
            ],
            options={"verbose_name": "paramètres de contact", "verbose_name_plural": "paramètres de contact", "permissions": [("manage_site_settings", "Peut gérer les paramètres et coordonnées du site"), ("view_panel_dashboard", "Peut accéder au tableau de bord NIVOX")]},
        ),
        migrations.CreateModel(
            name="ActivityLog",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("action", models.CharField(db_index=True, max_length=80, verbose_name="Action")),
                ("object_type", models.CharField(blank=True, max_length=100, verbose_name="Type d’élément")),
                ("object_id", models.CharField(blank=True, max_length=64, verbose_name="Identifiant de l’élément")),
                ("description", models.CharField(max_length=255, verbose_name="Détail")),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True, verbose_name="Date et heure")),
                ("actor", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="nivox_activity_logs", to=settings.AUTH_USER_MODEL, verbose_name="Utilisateur")),
            ],
            options={"verbose_name": "activité du panel", "verbose_name_plural": "historique des activités", "ordering": ["-created_at"]},
        ),
    ]
