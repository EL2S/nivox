from django.apps import AppConfig


class NewsletterConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.newsletter"
    label = "newsletter"
    verbose_name = "Newsletter NIVOX"

    def ready(self):
        from . import editorial_notifications  # noqa: F401
