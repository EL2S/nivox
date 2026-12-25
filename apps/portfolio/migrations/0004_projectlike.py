import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("portfolio", "0003_project_media_gallery"),
    ]

    operations = [
        migrations.CreateModel(
            name="ProjectLike",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("identity_key", models.CharField(editable=False, max_length=80, verbose_name="identifiant du visiteur")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="aimé le")),
                ("project", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="likes", to="portfolio.project", verbose_name="réalisation")),
                ("user", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="portfolio_likes", to=settings.AUTH_USER_MODEL, verbose_name="utilisateur")),
            ],
            options={
                "verbose_name": "like de réalisation",
                "verbose_name_plural": "likes des réalisations",
                "ordering": ["-created_at"],
            },
        ),
        migrations.AddConstraint(
            model_name="projectlike",
            constraint=models.UniqueConstraint(fields=("project", "identity_key"), name="uniq_project_like_identity"),
        ),
        migrations.AddIndex(
            model_name="projectlike",
            index=models.Index(fields=["project", "created_at"], name="project_like_date_idx"),
        ),
    ]
