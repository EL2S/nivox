from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("portfolio", "0002_project_project_pub_date_idx"),
    ]

    operations = [
        migrations.AddField(
            model_name="project",
            name="media_type",
            field=models.CharField(choices=[("image", "Affiche / flyer"), ("video", "Vidéo")], default="image", max_length=12, verbose_name="format de la réalisation"),
        ),
        migrations.AddField(
            model_name="project",
            name="video_file",
            field=models.FileField(blank=True, upload_to="realisations/videos/%Y/%m/", verbose_name="fichier vidéo"),
        ),
        migrations.AddField(
            model_name="project",
            name="video_url",
            field=models.URLField(blank=True, max_length=500, verbose_name="lien vidéo YouTube ou Vimeo"),
        ),
        migrations.AddField(
            model_name="project",
            name="display_order",
            field=models.PositiveSmallIntegerField(default=0, help_text="Les valeurs les plus basses apparaissent en premier.", verbose_name="ordre dans la vitrine"),
        ),
    ]
