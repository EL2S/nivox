from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("contacts", "0001_initial"),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="contactmessage",
            options={
                "ordering": ["-created_at"],
                "verbose_name": "message de contact",
                "verbose_name_plural": "messages de contact",
                "permissions": [
                    ("manage_contact_messages", "Peut consulter et traiter les demandes de contact"),
                ],
            },
        ),
    ]
